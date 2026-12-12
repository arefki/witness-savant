# Witness

**Repository-scale answers where every citation has to survive local verification.**

Witness packs a complete selected source tree into **one SubQ Savant request** — no chunking, embeddings, or retrieval — then checks every file, line, and quote in the model's answer against the files on disk. A finding with an invented citation is rejected, not polished.

![Witness demo](demo.svg)

## Real demo: Go `encoding/json` v1 → v2

One streamed `subq-savant-1.4` request read the complete public Go 1.25.0 `encoding/json` source and test files (testdata excluded): implementation, v2, `jsontext`, options, examples, and tests.

- **95 files**, 1,638,438 source bytes
- **685,434 input tokens**, 10,241 output tokens, **695,675 total** (exact API usage)
- 6 findings returned; **5 accepted, 1 rejected**
- **11/12 citations** matched the exact local line; the finding containing the bad citation was thrown out

Accepted hazards include delimiter-insensitive field matching, invalid UTF-8 keys colliding after replacement, nil maps/slices changing wire format, byte arrays switching to base64, and recursive `string` tags. See [the verified report](examples/go-json-migration/report.md), [verified JSON](examples/go-json-migration/verified.json), and the [hash manifest](examples/go-json-migration/manifest.json).

Go is public and BSD-3-Clause: <https://github.com/golang/go>. No Go source is vendored here.

## How Savant is used

Savant does the core long-context work. Witness adds stable `FILE path` and line markers, asks a cross-file question in a single Responses API request, and requires JSON findings with evidence from at least two files. Streaming keeps multi-minute requests alive; reasoning effort is `low`, the documented fastest setting. Local code never retrieves context for the model — it only packs, redacts sensitive-looking lines, and verifies citations afterward.

That distinction matters: retrieval can find a relevant function, but migration hazards often live in the disagreement between implementation, options, examples, and differential tests spread across a tree.

## Run it

Python 3.11+, no dependencies. Use your own key:

```bash
export SUBQ_API_KEY="..."
python3 -m witness.cli ask /path/to/repo \
  --include src --include tests \
  --question "Where do implementation, tests, and docs disagree?" \
  --out out
```

Inspect a pack without calling the API with `pack` instead of `ask`. Re-check a saved response:

```bash
python3 -m witness.cli verify /path/to/repo --response out/response.json --out out
python3 -m unittest discover -s tests -v
```

## Limits, honestly

Citation verification proves the quoted lines exist; it does not prove every inference drawn from them. Read accepted findings before acting. The secret scanner is a seatbelt, not permission to upload private code. Very large trees can still hit API, rate, or connection limits, and model quality varies by question.

MIT licensed.
