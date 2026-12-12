#!/usr/bin/env python3
"""Witness: one-request repository reasoning with locally verified citations.

No chunking, no embeddings, no retrieval. The selected source tree is packed
with stable path/line markers and sent to SubQ Savant in one request. Every
citation in the model's JSON is then checked against the local files; claims
with invented paths, lines, or quotes are rejected instead of presented.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys, urllib.error, urllib.request
from pathlib import Path

TEXT = {".go", ".py", ".js", ".ts", ".tsx", ".rs", ".java", ".c", ".h", ".cpp",
        ".md", ".rst", ".txt", ".toml", ".yaml", ".yml", ".json"}
SKIP = {".git", "node_modules", "vendor", "testdata", "__pycache__", ".venv"}
SENSITIVE = re.compile(
    r"(BEGIN [A-Z ]*PRIVATE KEY|api[_-]?key\s*[:=]|secret\s*[:=]|password\s*[:=]|"
    r"passwd\s*[:=]|access[_-]?token\s*[:=]|authorization\s*:\s*bearer)", re.I)

def redact(line: str) -> str:
    return "[REDACTED sensitive-looking line]" if SENSITIVE.search(line) else line

def collect(root: Path, includes: list[str]) -> list[Path]:
    bases = [root / i for i in includes] if includes else [root]
    files = []
    for base in bases:
        for p in sorted(base.rglob("*")):
            if p.is_file() and p.suffix.lower() in TEXT and not (set(p.relative_to(root).parts) & SKIP):
                files.append(p)
    return sorted(set(files))

def pack(root: Path, includes: list[str]):
    chunks, manifest = [], []
    for p in collect(root, includes):
        rel = p.relative_to(root).as_posix()
        raw = p.read_bytes()
        try: text = raw.decode("utf-8")
        except UnicodeDecodeError: continue
        lines = text.splitlines()
        manifest.append({"path": rel, "sha256": hashlib.sha256(raw).hexdigest(),
                         "bytes": len(raw), "lines": len(lines)})
        chunks.append(f"\n===== FILE {rel} =====\n" + "\n".join(
            f"{i}: {redact(line)}" for i, line in enumerate(lines, 1)))
    return "".join(chunks), manifest

def build_prompt(question: str, corpus: str) -> str:
    return f"""You are Witness, a repository-scale investigator. The COMPLETE selected
source tree follows in this one request. There was no chunking or retrieval.

QUESTION
{question}

RULES
- Reason across the whole tree, especially implementation, tests, and comments/docs.
- Return JSON only, no markdown fence: {{"summary": str, "findings": [{{"title": str,
  "claim": str, "why_it_matters": str, "why_long_context": str, "confidence": 0.0,
  "evidence": [{{"path": str, "line": int, "quote": str}}]}}]}}
- Give 6 findings, each claim under 55 words. Prefer non-obvious cross-file behavior, edge cases,
  mismatches, and end-to-end paths over summaries of one function.
- Every finding needs evidence from at least two different files.
- A quote must be copied EXACTLY from the cited numbered line, without the line
  number. Keep quotes under 160 characters; choose a short exact line when possible.
- Never cite a REDACTED line. Do not invent files, lines, behavior, or numbers.
- If the evidence only supports a narrower claim, make the narrower claim.

SOURCE TREE
{corpus}
"""

def extract_text(body: dict) -> str:
    out = []
    for item in body.get("output", []) if isinstance(body, dict) else []:
        if isinstance(item, dict):
            for c in item.get("content", []) or []:
                if isinstance(c, dict) and c.get("text"): out.append(c["text"])
            if item.get("text"): out.append(item["text"])
    return "\n".join(out) or str(body.get("output_text", ""))

def parse_json(text: str) -> dict:
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try: return json.loads(text)
    except json.JSONDecodeError:
        a, b = text.find("{"), text.rfind("}")
        if a < 0 or b <= a: raise
        return json.loads(text[a:b + 1])

def norm(s: str) -> str: return re.sub(r"\s+", " ", s).strip()

def verify(root: Path, data: dict) -> dict:
    accepted, rejected = [], []
    for f in data.get("findings", []):
        checks = []
        for e in f.get("evidence", []):
            p, line, quote = root / str(e.get("path", "")), e.get("line"), str(e.get("quote", ""))
            ok, actual = False, ""
            # Citation paths must stay inside the audited tree.
            try: inside = p.resolve().is_relative_to(root.resolve())
            except Exception: inside = False
            if inside and p.is_file() and isinstance(line, int):
                lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
                if 1 <= line <= len(lines):
                    actual = lines[line - 1]
                    ok = bool(quote) and norm(quote) in norm(actual)
            checks.append({**e, "verified": ok, "actual_line": actual})
        item = {**f, "evidence": checks}
        (accepted if checks and all(c["verified"] for c in checks)
         and len({c.get("path") for c in checks}) >= 2 else rejected).append(item)
    return {"summary": data.get("summary", ""), "accepted": accepted, "rejected": rejected,
            "counts": {"accepted": len(accepted), "rejected": len(rejected),
                       "citations_verified": sum(c["verified"] for f in accepted + rejected for c in f["evidence"]),
                       "citations_total": sum(len(f["evidence"]) for f in accepted + rejected)}}

def parse_sse(lines):
    events=[]
    for raw in lines:
        line=raw.decode("utf-8","replace").strip() if isinstance(raw,bytes) else raw.strip()
        if line.startswith("data:"):
            data=line[5:].strip()
            if data and data != "[DONE]":
                try: events.append(json.loads(data))
                except json.JSONDecodeError: pass
    for e in reversed(events):
        if isinstance(e.get("response"),dict) and e["response"].get("output"): return e["response"]
    text="".join(e.get("delta","") for e in events if isinstance(e.get("delta"),str))
    return {"output_text":text,"events":len(events)}

def ask_savant(prompt: str) -> dict:
    key = os.environ.get("SUBQ_API_KEY")
    if not key: raise SystemExit("Set SUBQ_API_KEY in your environment first.")
    # Streaming keeps multi-minute long-context requests from dying on idle
    # connection limits; low reasoning is the documented fastest setting.
    req = urllib.request.Request("https://api.subq.ai/v1/responses", method="POST",
        data=json.dumps({"model":"subq-savant-1.4","input":prompt,"stream":True,
                         "reasoning":{"effort":"low"}}).encode(),
        headers={"Content-Type":"application/json","Authorization":f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            return {"status": r.status, "body": parse_sse(r)}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "body": e.read().decode("utf-8", "replace")[:2000]}

def main():
    ap = argparse.ArgumentParser(prog="witness")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("pack", "ask"):
        p = sub.add_parser(name); p.add_argument("root", type=Path)
        p.add_argument("--include", action="append", default=[])
        p.add_argument("--question", required=True); p.add_argument("--out", type=Path, required=True)
    p = sub.add_parser("verify"); p.add_argument("root", type=Path)
    p.add_argument("--response", type=Path, required=True); p.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
    if a.cmd in ("pack", "ask"):
        corpus, manifest = pack(a.root, a.include); prompt = build_prompt(a.question, corpus)
        (a.out / "manifest.json").write_text(json.dumps(
            {"root_name": a.root.name, "includes": a.include, "files": manifest,
             "file_count": len(manifest), "source_bytes": sum(x["bytes"] for x in manifest),
             "prompt_chars": len(prompt), "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest()},
            indent=2))
        (a.out / "prompt.txt").write_text(prompt)
        print(f"packed {len(manifest)} files, {len(prompt)} prompt chars")
        if a.cmd == "pack": return
        response = ask_savant(prompt)
        (a.out / "response.json").write_text(json.dumps(response, indent=2))
        print("HTTP", response["status"])
        if response["status"] != 200: raise SystemExit(1)
        a.response = a.out / "response.json"
    response = json.loads(a.response.read_text())
    body = response.get("body", response)
    result = verify(a.root, parse_json(extract_text(body)))
    result["usage"] = body.get("usage"); result["model"] = body.get("model")
    (a.out / "verified.json").write_text(json.dumps(result, indent=2))
    lines=["# Witness report","",result["summary"],"",
           f"Accepted {result['counts']['accepted']} findings; rejected {result['counts']['rejected']}. "
           f"Citations verified {result['counts']['citations_verified']}/{result['counts']['citations_total']}.",""]
    for f in result["accepted"]:
        lines += [f"## {f.get('title','Finding')}","",f.get("claim",""),"",
                  f"**Why it matters:** {f.get('why_it_matters','')}",""]
        lines += [f"- `{e['path']}:{e['line']}` — `{e['quote']}`" for e in f["evidence"]] + [""]
    if result["rejected"]:
        lines += ["## Rejected by local verification",""] + [f"- {f.get('title','')}" for f in result["rejected"]]
    (a.out / "report.md").write_text("\n".join(lines)+"\n")
    print(json.dumps(result["counts"], indent=2))

if __name__ == "__main__": main()
