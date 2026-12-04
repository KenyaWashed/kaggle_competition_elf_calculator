# Research log

Start point: public best 125,258 (2026-12-02). Leaderboard: 1st 123,123, 3rd 123,269. Goal: 120,000.
Scripts in `external/scratch_scripts/` (git-ignored), engines in `engines/`.

## R1 – Where is the slack? (counting bound, `infobound.py`)

Lower bound per puzzle: an instruction picks an op and two of ≤ 48 live values, so it carries at most
log2(4·m(m+1)/2) bits; the target set carries log2 C(limit, #targets) bits.

| family | puzzles | best | bound | slack | best / target | bound / target |
|---|---|---|---|---|---|---|
| independent | 242 | 44,593 | 28,352 | **16,241** | 6.55 | 4.16 |
| mixed | 226 | 31,224 | 25,536 | 5,688 | 5.03 | 4.12 |
| multiplicative | 147 | 10,965 | 12,012 | −1,047 | 2.82 | 3.09 |
| shared | 369 | 38,419 | 37,717 | 702 | 3.86 | 3.79 |
| tiny | 16 | 57 | 38 | 19 | | |

Shared / multiplicative are at or *below* the bound (targets have hidden structure that the programs already exploit).
All the theoretical room is in **independent** (and mixed). The bound is loose: a tree of k ops over a 48-value
pool reaches ~2^36 (k=4), ~2^44 (k=5), ~2^52 (k=6) values, so "one fresh tree per target" costs ≈ 5.7 for 46-bit
targets — the current programs (6.55 incl. setup) sit right at that tree limit. Beating it needs intermediates that
serve several targets at depth.

## R2 – Anatomy of best programs (`anatomy.py`, `cones.py`, `pressure.py`)

* independent: 5.55 helpers per target, 47 % of helpers have fan-out 1; targets are made by `+`/`−` (93 %).
* exclusive cone per target (values only that target needs): independent mean **3.06** (1: 1349, 2: 1470, 3: 1467,
  4: 1225, 5: 761, 6: 352, 7: 182) → sharing is already heavy.
* register pressure: 99 / 242 independent programs peak at 48 live values.

## R3 – Is the 48-register limit the bottleneck? **No.**

triwalk, 90 s, same 6 independent puzzles at peak 48, with 48 vs 64 registers: identical lengths on all 6.

## R4 – Value-set cone exchange (`engines/conex.cpp`, `conex_driver.py`). **No gain.**

Idea: delete a target's exclusive cone and re-find the target with fewer instructions, using *all* ~250 values of
the program as operands (public tries used only the 48 registers live at one position; triwalk only adds values
one step from the set). Exact meet-in-the-middle, depth ≤ 4, all tree shapes up to depth 3 and two depth-4 shapes.
Result on 15 independent puzzles (~40–60-bit targets): **0 hits** over every cone size (2–7), even at depth 1–3.
L1 of a 250-value pool is only ~72 k values (most products exceed the limit), far below the 2^40+ target space.
Conclusion: frontier programs are locally exact; gains need non-local restructuring.

## R5 – Compute

triwalk 30 s runs from the frontier: 0 gains in 66 runs; switched to 300 s heated runs (local 6 cores + Kaggle).

## R6 – Joint pair synthesis through a shared deep helper (`engines/pairx.cpp`). **No gain.**

For each target t: all h with t = h ∘ y, y a pool value or one-step value (pool = values outside cone helpers,
~130; one-step layer ~19 k) → ~15 k helpers per target, ~450 k per puzzle. Sorted and grouped by h.
* Raw collisions: 47 k per puzzle, but all trivial (h = t1 − t2, i.e. one target used as the other's operand).
* Non-trivial collisions after excluding targets as operands: **0** (2 independent puzzles, ~400 k preimages each).
  Expected: (450 k)² / 2 / 2^40 ≈ 0.1 per puzzle — matches.
* Scaling to y ∈ L2 (~15 M per target) gives ~112 representations t = h + y per target with h, y ∈ L2 and an
  expected ~0.4 cross-target collisions per puzzle, of which only pairs with cone sum ≥ 9 pay: ≈ 0.1 instruction
  per puzzle. Not worth the memory (L2 hash ≈ 240 MB per target pair).
Takeaway: at 40–60-bit targets, every "shared deep helper" construction needs search spaces of 2^70+ joint
combinations; exact MITM only reaches ~2^45. Gains must come from stochastic restructuring (annealing) and compute.

## R7 – Lineage diversity (in production)

`train.py --alts …` / `run_local.sh`: 1,742 alternative public programs (≤ best + 8) from frontier_20nov,
frontier_22nov, our_programs, public_frontier, public_day_ago; half of the runs start from one of them, and a lineage
that gets shorter keeps walking from its new state.

## R8 – Our gains vs the public frontier (2026-12-04)

Our own annealing (Kaggle CPU shards + local) took 125,258 → 125,232 (22 puzzles: mixed 13, independent 9,
shared 4). Harvesting 53 recent public notebooks gave 125,225 → **the public had found every one of our 22 gains**
(everyone anneals the same frontier with triwalk). Harvest + one extra public program: **125,224**.
Consequences: (1) harvest public outputs every 3 h (scheduler), (2) spend our compute on engines the public
uses less: Wang Jakie's strategies now get half of all runs (`train.py --wj-prob 0.5`), stats per engine in the log.

## Next ideas (not yet tested)

1. **Lineage diversity**: anneal from alternative public programs (frontier_20nov/22nov, public_day_ago, our_programs),
   not only from the current best — different basins.
2. **Bandit allocation** of compute: prior from `frontier_events.csv` (puzzles still moving), posterior from our gains.
3. **Joint pair synthesis** with a shared deep helper h: intersect the preimage sets {h : t1 = h ∘ y, y ∈ L2} and
   {h : t2 = h ∘ y, y ∈ L2} (18 M each → ~5 collisions per pair for 46-bit targets), then build h at depth ≤ 5.
   Expected ~0.2–0.5 instructions per target on independent if registers allow.
4. Restart-from-scratch constructive builds for independent puzzles with a designed pool (values spread over all
   scales), then anneal — new basins rather than polishing the public one.
