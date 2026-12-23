#!/usr/bin/env python3
"""Enumeration-order bias of ramsey.ramsey's first witness (v0.1.0-preview).

Exhaustive, stdlib only, no randomness. Imports the engines from the
../preview-v0.1.0 worktree (tag v0.1.0-preview, commit 31a25e2).
Question: the engine returns the lexicographically first triangle-free
2-colouring in mask order (edge (0,1) fixed blue). Is that witness
typical of all witnesses, and does the difference matter downstream
when an agent reuses red_edges as a topology (connectivity / push-sum)?
"""
import json, sys
from itertools import combinations
from pathlib import Path
from statistics import mean

ENG = Path(__file__).resolve().parent.parent / "preview-v0.1.0" / "engines" / "six-engine-preview"
sys.path.insert(0, str(ENG))
from ramsey import ramsey          # noqa: E402
from connectivity import graph     # noqa: E402
from push_sum import push_sum      # noqa: E402

INITIAL = [0, 1, 4, 9, 16, 25]  # fixed label-attached values for push-sum


def edges_of(n):
    return list(combinations(range(n), 2))


def is_witness(n, mask):
    e = edges_of(n); idx = {x: i for i, x in enumerate(e)}
    for t in combinations(range(n), 3):
        tri = sum(1 << idx[x] for x in combinations(t, 2))
        if (mask & tri) in (0, tri):
            return False
    return True


def red_edges(n, mask):
    return [list(e) for i, e in enumerate(edges_of(n)) if mask >> i & 1]


def blue_edges(n, mask):
    return [list(e) for i, e in enumerate(edges_of(n)) if not (mask >> i & 1)]


def metrics(n, mask):
    red, blue = red_edges(n, mask), blue_edges(n, mask)
    rc = graph({"nodes": n, "edges": red})
    bc = graph({"nodes": n, "edges": blue})
    deg = [sum(1 for a, b in red if v in (a, b)) for v in range(n)]
    both = [[a, b] for a, b in red] + [[b, a] for a, b in red]
    ps = {s: push_sum({"initial": INITIAL[:n], "edges": both, "steps": s})["max_error"]
          for s in (5, 10, 20)}
    return {
        "red_count": len(red),
        "red_components": len(rc["component_sizes"]),
        "red_largest_fraction": rc["largest_component_fraction_original"],
        "blue_components": len(bc["component_sizes"]),
        "red_degree_min": min(deg), "red_degree_max": max(deg),
        "push_sum_max_error": ps,
    }


def pct_rank(values, x):
    """Fraction of values <= x (percentile position of x in the population)."""
    return sum(1 for v in values if v <= x) / len(values)


def extension_count(n, mask):
    """Ways to add vertex n (edges to 0..n-1, 2^n colourings) staying a witness."""
    e_old = edges_of(n); e_new = edges_of(n + 1)
    old_idx = {x: i for i, x in enumerate(e_old)}
    count = 0
    for add in range(1 << n):
        m = 0
        for i, e in enumerate(e_new):
            if e[1] < n:
                if mask >> old_idx[e] & 1:
                    m |= 1 << i
            elif add >> e[0] & 1:
                m |= 1 << i
        count += is_witness(n + 1, m)
    return count


def deletion_masks(n, mask):
    """Induced colouring after deleting each vertex, relabelled to 0..n-2."""
    out = []
    for drop in range(n):
        keep = [v for v in range(n) if v != drop]
        relabel = {v: i for i, v in enumerate(keep)}
        e_old = edges_of(n); idx = {x: i for i, x in enumerate(e_old)}
        m = 0
        for i, (a, b) in enumerate(edges_of(n - 1)):
            orig = tuple(sorted((keep[a], keep[b])))
            if mask >> idx[orig] & 1:
                m |= 1 << i
        out.append(m)
    return out


def main():
    report = {"engine_dir": str(ENG), "initial_values": INITIAL, "by_n": {}}
    for n in range(3, 7):
        eng = ramsey({"nodes": n})
        total = 1 << len(edges_of(n))
        # independent replay of the engine's enumeration order (step 2)
        examined = None; first = None
        for count, mask in enumerate(range(0, total, 2), 1):
            if is_witness(n, mask):
                examined, first = count, mask
                break
        if first is None:
            examined = total // 2
        assert examined == eng["colourings_examined"], (n, examined, eng)
        if first is not None:
            assert red_edges(n, first) == eng["red_edges"], (n, first, eng)
        witnesses_full = [m for m in range(total) if is_witness(n, m)]
        witnesses_half = [m for m in witnesses_full if not m & 1]
        row = {
            "engine": eng,
            "colourings_total": total,
            "half_space": total // 2,
            "examined_fraction_of_half_space": examined / (total // 2),
            "witnesses_full": len(witnesses_full),
            "witnesses_half_edge01_blue": len(witnesses_half),
        }
        if first is not None:
            fm = metrics(n, first)
            pop = [metrics(n, m) for m in witnesses_half]
            row["first_witness_mask"] = first
            row["first_witness_metrics"] = fm
            row["population_half"] = {
                k: {"mean": mean(p[k] for p in pop),
                    "min": min(p[k] for p in pop), "max": max(p[k] for p in pop),
                    "first_percentile_le": pct_rank([p[k] for p in pop], fm[k])}
                for k in ("red_count", "red_components", "red_largest_fraction",
                          "blue_components", "red_degree_min", "red_degree_max")
            }
            row["population_push_sum_max_error"] = {
                str(s): {"mean": mean(p["push_sum_max_error"][s] for p in pop),
                         "min": min(p["push_sum_max_error"][s] for p in pop),
                         "max": max(p["push_sum_max_error"][s] for p in pop),
                         "first": fm["push_sum_max_error"][s]}
                for s in (5, 10, 20)
            }
            ext = [extension_count(n, m) for m in witnesses_half]
            row["extensions_to_n_plus_1"] = {
                "first": extension_count(n, first),
                "population_mean": mean(ext), "population_min": min(ext),
                "population_max": max(ext),
                "first_percentile_le": pct_rank(ext, extension_count(n, first)),
            }
            if n > 3:
                dels = deletion_masks(n, first)
                prev_first = next(m for m in range(0, 1 << len(edges_of(n - 1)), 2)
                                  if is_witness(n - 1, m))
                row["deletions_of_first"] = {
                    "induced_masks": dels,
                    "all_witnesses": all(is_witness(n - 1, m) for m in dels),
                    "any_equals_first_witness_of_n_minus_1": prev_first in dels,
                    "first_witness_mask_n_minus_1": prev_first,
                }
        report["by_n"][str(n)] = row
        print(f"n={n} engine={eng}")
        print(f"  witnesses full={len(witnesses_full)} half={len(witnesses_half)} "
              f"examined={examined}/{total//2}")
        if first is not None:
            print(f"  first mask={first} metrics={json.dumps(fm)}")
            for k, v in row["population_half"].items():
                print(f"    {k}: pop mean={v['mean']:.3f} range=[{v['min']},{v['max']}] "
                      f"first_pct_le={v['first_percentile_le']:.3f}")
            print(f"  extensions: {row['extensions_to_n_plus_1']}")
            if "deletions_of_first" in row:
                print(f"  deletions: {row['deletions_of_first']}")
    out = Path(__file__).with_name("results.json")
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("wrote", out)


if __name__ == "__main__":
    main()
