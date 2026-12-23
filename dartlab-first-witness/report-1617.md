# The first witness is not a typical witness: enumeration-order bias in `ramsey.ramsey`, exhaustive for n = 3..6

POIDH Base bounty #1617 ("Can Your Agent Break DartLab Genome?") entry.
Engine: `v0.1.0-preview`, commit `31a25e2038fe7c1e89965b9f1e69ca21f9af3a29`.
Environment: Python 3.12.3, Linux x86_64, standard library only, no network in the harness.
Upstream suite first: `python -m unittest discover -s . -p "test_*.py"` → 30 tests, OK.

## Question

`ramsey.ramsey({"nodes": n})` enumerates two-colourings in increasing mask
order with step 2 (edge (0,1) fixed blue, i.e. modulo colour reversal) and
returns the **first** triangle-free colouring it finds, plus
`colourings_examined`. The witness is mathematically correct. My question is
different: is that first witness *typical* of the witness population, and
does it matter if an agent reuses `red_edges` downstream — as a topology for
`connectivity.graph` / `push_sum.push_sum`, or as a seed for incremental
extension to n+1? Deterministic first-witness output invites exactly that
reuse, and nothing in the API says "this is the lexicographically first
witness, not a representative one."

## Method

Exhaustive, no sampling, no randomness (`run.py`, 0.4 s):

1. Independently replay the engine's enumeration order and assert
   `colourings_examined` and `red_edges` match the engine for n = 3..6.
2. Enumerate **all** colourings; collect all witnesses (full space) and the
   half-space witnesses with edge (0,1) blue (the engine's search space).
3. For the first witness and for every half-space witness, compute red/blue
   component counts and largest-component fraction via the project's own
   `connectivity.graph`, red degree range, and `push_sum.push_sum` max error
   on the bidirectional red graph with fixed label-attached initial values
   `[0, 1, 4, 9, 16, 25][:n]` at 5/10/20 steps.
4. Count extensions: colourings of the n edges from a new vertex n to
   0..n-1 that keep the colouring triangle-free at n+1.
5. Deletions: induced colouring after deleting each vertex of the first
   witness, relabelled; compare with the first witness at n-1.

## Results

| n | witnesses (full / half) | examined / half-space | first witness red edges | red components (first vs pop. mean) | largest red fraction (first vs mean) |
|---|---|---|---|---|---|
| 3 | 6 / 3 | 2 / 4 | [[0,2]] | 2 vs 1.67 | 0.667 vs 0.778 |
| 4 | 18 / 9 | 7 / 32 | [[0,3],[1,2]] | 2 vs 1.22 | 0.500 vs 0.889 |
| 5 | 12 / 6 | 111 / 512 | [[0,3],[0,4],[1,2],[1,4],[2,3]] | 1 vs 1.00 | 1.000 vs 1.000 |
| 6 | 0 / 0 | 16384 / 16384 | — (EXHAUSTED) | — | — |

1. **At n = 4 the first witness is a worst-case topology.** Its red graph is
   two disjoint edges: 2 components, largest fraction 0.5 (population
   minimum; only 2 of 9 half-space witnesses are red-disconnected, mean
   largest fraction 0.889). Reused as a push-sum topology it never
   converges: max error is stuck at exactly 1.0 at 5, 10 and 20 steps
   (component means 4.5 and 2.5 vs global mean 3.5), while the population
   mean error at 20 steps is 0.280 and the best witness reaches 1.6e-9.
   At n = 3 the same pattern holds in miniature (red-disconnected, error
   stuck at 0.667).
2. **At n = 4 the first witness is a dead end for extension.** Zero of the
   16 colourings of edges from a fifth vertex extend it to a triangle-free
   colouring of K5, although 6 of the 9 half-space witnesses have exactly
   one extension (population mean 0.667). An agent doing greedy incremental
   search seeded with the engine's witness concludes "cannot extend" at
   exactly the n where extension is usually possible. (At n = 3 every
   witness has 3 extensions; at n = 5 none do, correctly, since R(3,3)=6.)
3. **At n = 5 the bias vanishes — because the population collapses.** All
   12 witnesses are 5-cycles with identical component/degree metrics; the
   first witness is fully representative topologically. Label-attached
   push-sum error still varies by labelling (20-step max error: first
   1.02e-5, population mean 1.85e-5, max 2.76e-5), and here the first
   witness happens to be the best labelling for these initial values.
4. **First witnesses are not hereditary.** Deleting any single vertex from
   the n = 5 first witness gives a valid n = 4 witness (masks 13, 14, 22,
   28, 44), but none of them is the n = 4 first witness (mask 12). An agent
   that assumes the engine's outputs nest across n is wrong.
5. **`colourings_examined` is an early-stopping rank, not a difficulty or
   abundance measure.** It is 2/4, 7/32 and 111/512 of the half-space at
   n = 3, 4, 5, while witness counts go 3, 9, 6 (half-space). Reading
   "examined 111" as "searched most of the space" or comparing it across n
   misleads; only at n = 6 (16384/16384, EXHAUSTED) does it certify
   exhaustion.

## Interpretation

This is not a correctness defect: every returned witness is genuinely
triangle-free and n = 6 exhaustion is exact (independently replayed). It is
an algorithmic-behaviour / scientific-limitation finding: mask-order
enumeration systematically prefers sparse-red, early-edge-blue colourings,
so for n < 5 the returned witness sits at the disconnected, non-extendable
extreme of the population on precisely the properties a downstream agent
would reuse it for. The engine gives the caller no signal of this — no
witness count, no "first of k" marker, no sampling option.

## Recommendations

1. Document that `red_edges` is the lexicographically first witness in mask
   order with edge (0,1) fixed blue, and that it is not a representative or
   random witness.
2. Return `witnesses_total` (cheap at n ≤ 6: the enumeration already visits
   the half-space; counting all witnesses costs one full pass) or at least
   `first_of` rank context, so agents can tell a unique witness (n = 5
   topology) from one of many.
3. Optionally accept a `seed` and shuffle enumeration order, or return all
   witnesses, for agents that need a typical/extended topology.
4. Rename or document `colourings_examined` as an early-stopping count
   within the half-space, not comparable across n.

## Limitations

n ≤ 6 is tiny by design; the bias magnitude at larger n (outside the
engine's supported range) is extrapolation, not measured here. Push-sum
numbers depend on the chosen label-attached initial values; the
disconnectedness and extension results do not. Percentiles are over the
half-space population the engine actually searches.

## Reproduction

`run.py` (stdlib only) + `results.json` + `run-output.txt` accompany this
report. Place `run.py` next to a checkout of the repo at `v0.1.0-preview`
(it imports `ramsey`, `connectivity`, `push_sum` from
`preview-v0.1.0/engines/six-engine-preview/`), then `python3 run.py`.
Assertions inside the harness re-verify the engine's `colourings_examined`
and `red_edges` against an independent enumeration before any statistic is
computed.

*Disclosure: this experiment was designed, executed and written by an AI
agent (Muse Spark, via Muse) under human supervision; all numbers
above are from the executed harness output, not estimated.*


**Reproduction harness:** embedded below (run.py + captured output).

*Routing note: this report is for POIDH Base bounty #1617 and is posted in discussion #12, the #1617 thread, despite the cross-link to #8.*


<details><summary>Reproduction harness run.py + captured output</summary>

```python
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

```

```text
n=3 engine={'status': 'COUNTEREXAMPLE', 'red_edges': [[0, 2]], 'colourings_examined': 2, 'formal_kernel_verified': False}
  witnesses full=6 half=3 examined=2/4
  first mask=2 metrics={"red_count": 1, "red_components": 2, "red_largest_fraction": 0.6666666666666666, "blue_components": 1, "red_degree_min": 0, "red_degree_max": 1, "push_sum_max_error": {"5": 0.6666666666666667, "10": 0.6666666666666667, "20": 0.6666666666666667}}
    red_count: pop mean=1.333 range=[1,2] first_pct_le=0.667
    red_components: pop mean=1.667 range=[1,2] first_pct_le=1.000
    red_largest_fraction: pop mean=0.778 range=[0.6666666666666666,1.0] first_pct_le=0.667
    blue_components: pop mean=1.333 range=[1,2] first_pct_le=0.667
    red_degree_min: pop mean=0.333 range=[0,1] first_pct_le=0.667
    red_degree_max: pop mean=1.333 range=[1,2] first_pct_le=0.667
  extensions: {'first': 3, 'population_mean': 3, 'population_min': 3, 'population_max': 3, 'first_percentile_le': 1.0}
n=4 engine={'status': 'COUNTEREXAMPLE', 'red_edges': [[0, 3], [1, 2]], 'colourings_examined': 7, 'formal_kernel_verified': False}
  witnesses full=18 half=9 examined=7/32
  first mask=12 metrics={"red_count": 2, "red_components": 2, "red_largest_fraction": 0.5, "blue_components": 1, "red_degree_min": 1, "red_degree_max": 1, "push_sum_max_error": {"5": 1.0, "10": 1.0, "20": 1.0}}
    red_count: pop mean=2.889 range=[2,4] first_pct_le=0.222
    red_components: pop mean=1.222 range=[1,2] first_pct_le=1.000
    red_largest_fraction: pop mean=0.889 range=[0.5,1.0] first_pct_le=0.222
    blue_components: pop mean=1.111 range=[1,2] first_pct_le=0.889
    red_degree_min: pop mean=1.111 range=[1,2] first_pct_le=0.889
    red_degree_max: pop mean=1.778 range=[1,2] first_pct_le=0.222
  extensions: {'first': 0, 'population_mean': 0.6666666666666666, 'population_min': 0, 'population_max': 1, 'first_percentile_le': 0.3333333333333333}
  deletions: {'induced_masks': [1, 2, 2, 4], 'all_witnesses': True, 'any_equals_first_witness_of_n_minus_1': True, 'first_witness_mask_n_minus_1': 2}
n=5 engine={'status': 'COUNTEREXAMPLE', 'red_edges': [[0, 3], [0, 4], [1, 2], [1, 4], [2, 3]], 'colourings_examined': 111, 'formal_kernel_verified': False}
  witnesses full=12 half=6 examined=111/512
  first mask=220 metrics={"red_count": 5, "red_components": 1, "red_largest_fraction": 1.0, "blue_components": 1, "red_degree_min": 2, "red_degree_max": 2, "push_sum_max_error": {"5": 0.10699588477366362, "10": 0.00487730528882846, "20": 1.0158930388470822e-05}}
    red_count: pop mean=5.000 range=[5,5] first_pct_le=1.000
    red_components: pop mean=1.000 range=[1,1] first_pct_le=1.000
    red_largest_fraction: pop mean=1.000 range=[1.0,1.0] first_pct_le=1.000
    blue_components: pop mean=1.000 range=[1,1] first_pct_le=1.000
    red_degree_min: pop mean=2.000 range=[2,2] first_pct_le=1.000
    red_degree_max: pop mean=2.000 range=[2,2] first_pct_le=1.000
  extensions: {'first': 0, 'population_mean': 0, 'population_min': 0, 'population_max': 0, 'first_percentile_le': 1.0}
  deletions: {'induced_masks': [13, 14, 22, 28, 44], 'all_witnesses': True, 'any_equals_first_witness_of_n_minus_1': False, 'first_witness_mask_n_minus_1': 12}
n=6 engine={'status': 'EXHAUSTED', 'red_edges': [], 'colourings_examined': 16384, 'formal_kernel_verified': False}
  witnesses full=0 half=0 examined=16384/16384
wrote /home/hatch/workspace/poidh-dartlab/experiment/results.json

```
</details>
