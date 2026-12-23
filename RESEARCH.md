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

## R9 – triwalk restart settings (2026-12-04). **No gain.**

`--reset` (default 5 s: every 5 s the walk restarts from the best set) looked like the reason 300 s runs never leave the
frontier. 6 hard puzzles (4 independent, 2 mixed) × 400 s × {reset 5, reset 60, annealing cycles `--pu0 0.02 --cycles 3`,
hot `--T 0.35 --cap 3 --reset 120`}: **0 gains in all 24 runs**; laptop run before it: 431 runs, 0 gains; Kaggle shards 0.
The public frontier is a deep optimum for value-set annealing whatever the schedule. Annealing runs stopped (laptop,
Kaggle shards, TPU) until a new method passes its pilot.

## R10 – From-scratch sequential synthesis (`engines/seqsyn.cpp`). **Pilot failed.**

Targets built one by one from an LRU pool (≤ 40 live values) by exact MITM up to cost 6 (pool / C1 = pool∘pool /
C2 = pool∘C1), else "approximate then fix the residual". scored_0001: 406–411 vs best 216 (~12 per target).
Reason: with a 40-value pool C1 ≈ 1.9 k and C2 ≈ 90 k values (not ~1 M: overflow, duplicates, small magnitudes),
far too few for 48-bit targets; cost-6 hits need ~2^48 combinations. Pure per-target search cannot compete.

## R11 – What the leaked top-team programs do differently

Public jumps came from leaks (tkm2261 2026-11-23: +655; Ertuğrul Özer 2026-11-30: +1,288, mostly independent).
Fingerprint (`shape.py`) of scored_0051 before (279) / after (261): the 16–23-bit layer shrinks (48 → 23 values),
the 24–31-bit layer grows (50 → 102), 35 of them made as sums/differences of other 24–31-bit values; targets are
`P ± v` with `P = X·Y`, X, Y from that layer. So: an additive lattice of mid-scale constants, products of pairs,
small corrections. Building that layer is a Multiple Constant Multiplication (MCM) problem.

## R12 – MCM / Hcub re-synthesis of the constant layer (`engines/mcm.cpp`, `mcm_split.py`, `mcm_pilot.py`). **Pilot failed.**

Split every program into the target layer (target ops + products that only feed targets) and the constant set K the
layer reads. scored_0001: layer 54, |K| 76, the program spends 162 ops on K; scored_0018 (shared): |K| 47, 63 ops.
Hcub-style engine (exact distance 1/2 benefit, joint over all of K): shared 0018 → 71 ops (worse than 63);
independent 0001 → one build took > 10 min (hundreds of far steps), stopped.
Why it cannot win with K fixed: K of an independent program is ~76 random-looking 20–50-bit constants ≈ 2,300 bits;
an op carries ≤ ~13 bits, so ≥ ~170 ops are needed for an unstructured K, and the frontier already pays 162 because it
chose K *with* structure. Shift-add MCM works because shifts are free; here they cost an op. The only real freedom is
the choice of K itself (which factor pair / correction per target), i.e. exactly the space value-set annealing walks.

## R13 – Factor-based forms and target branching (`tools/research/factor_cost.py`, `branching.py`). **Pilots failed.**

* Factor sharing: in scored_0001, 155 divisors ≥ 2^16 of t ∓ c (c = small program values) are shared by 2–5 targets.
* Cheapest t = X·Y ± c per target by factoring t ∓ c (all divisors), exact cost of X, Y from the program's small pool
  B (< 2^20, 62 ops), C1 (6 k), C2 (665 k), cost 3/4 by MITM: per target 3–7, mostly 6; total 249 vs best 216; greedy
  with shared X/Y also 249 (the cheap forms of different targets do not share). Frontier marginal cost is 4.8 per target.
* Edmonds minimum arborescence over targets (edge = exact ops to derive t_j from t_i plus the small pool):
  shared 0018 157 vs 108, mixed 0915 199 vs 175. Targets are not derived from each other; they share hidden mid values.

## R14 – Depth-5 cone exchange (`engines/conex.cpp --maxk 5`). **Pilot failed.**

R4 stopped at 4 new instructions. Census (`cone_census.py`): 921 targets have an exclusive cone ≥ 6 (target included),
worth ≤ 1,229 instructions if each were rebuilt with 5. New shape t = X ∘ Y, X, Y ∈ C2 = pool ∘ (pool ∘ pool), MITM
over a sorted C2. C2 has only 4–13 M values (2^22–2^24), so C2∘C2 covers ~2^45–2^48, while the big-cone targets are
2^48–2^60 (48–51 bits: 205; 56–60 bits: 709). scored_0786 (8 targets, 2^58–2^60) and the three puzzles with the most
48–51-bit big-cone targets (13 targets): **0 hits**, as the count predicts. Depth 6 (C2∘C3) would need C3 ≈ 2^30 values
(~8 GB) for an expected ~2^-5 hits per target: not worth it.

## R15 – Exact recombination with CP-SAT (`tools/research/cpsat_recomb.py`, research kernels). **No gain.**

Union of every known program of a puzzle (alts.pkl, median 7 programs), every a ∘ b = r inside it is an edge;
CP-SAT picks the fewest values that still derive every target, with the best program as hint. 600 s × 8 workers on
scored_0391/0681/0826/0003/0520: obj = best on all five (bounds 144–179). scored_0018 proved optimal at 108.
scored_0051 reached 260 vs 261, but none of these value sets fits 48 registers (no-good loop: 270, bound 256).
Conclusion: our best programs are already locally optimal inside the union of known programs.

## R16 – Common-subexpression injection (Paar / Boyar–Peralta) into exact recombination (`tools/research/cse_inject.py`). **Pilot failed.**

Adds new values w (in no known program) that are one op from the value set and would serve ≥ 2 existing values
(v = w ∘ c); CP-SAT decides if one shared w replaces several. On the best program alone, 300 top candidates
(by number of values served): proved OPTIMAL = best on 7 of 8 puzzles (scored_0018/0520/0391/0681/0003/0100/0250);
scored_0750 99 (bound 95). With 2,000–3,000 candidates (and the full alts union) CP-SAT found nothing in 90–120 s.
Conclusion: the best programs have no single-op shared value left to exploit. Gains must come from changing
the value set deeper than one op (new pools, new target forms), not from local re-picking.

## R17 – Exact recombination of diverse annealing states (GPX-style, `tools/research/gpx.py`, `triwalk --dump`). **Pilot failed.**

Partition crossover (Whitley, GPX for TSP): triwalk `--dump s n` emits distinct value sets of cost ≤ best + s
seen along the walk (sampled every 97 accepted swaps, `--reset 30`); 10 seeds × 60 s give 450–1,800 states
(300–1,000 values not in the best). Union of all: CP-SAT too weak (scored_0520: obj 162, bound 83 in 240 s).
Pairwise (best × each of the 30 most different states, union ~120–215 values): **90/90 pairs proved OPTIMAL = best**
(scored_0520 162, scored_0391 183, scored_0750 99). The plateau states are equivalent rearrangements; no pair
of them holds a shorter combination. Consistent with R15/R16: the walk's neighbourhood is exhausted around the best.

## R18 – 100-method staged screen (`METHODS.md`, `tools/screen/`). **0 gains.**

100 methods screened on paper (R1–R17, `fstats.py`: limit headroom is only ~1 bit, so every overshoot-and-divide
idea is out); 10 small tests on 4 polished puzzles and 4 still-moving mixed puzzles; 5 deeper tests:
plateau-state cone exchange, target-drop relaxation, ruin & recreate (3 and 6 targets), exact add-2/drop-3
(CP-SAT 25 min: 0750 bound 78, 0520 bound 122, obj = best), hot / scale-biased / rebuild / deep triwalk,
1-hour runs on the worst-residual puzzles (0848, 0917, 0645, 0001). Every kick and relaxation returned to exactly
the current best. Cost model (`leakshape.py`): ops/target = 0.47 + 0.129·bits (independent), ~7.75 bits per
instruction, the same whether or not a program has the leak shape t = X·Y ± c.

## R19 – Shared multiplier by simultaneous Diophantine approximation (`tools/screen/r18_dioph.py`). **Pilot failed.**

Two targets share a big M when t_i = q_i·M + r_i, t_j = q_j·M + r_j with q from the program and r < 2^31, i.e.
|t_j·q_i − t_i·q_j| < q_i·2^31 (continued-fraction / LLL condition). Pairs of targets × pairs of program values
< 2^32: scored_0848 0 hits in 4.6 M, scored_0001 0 in 2.2 M, scored_0917 12 in 1.7 M (below chance), and each
hit would still need r_i, r_j (31 bits) built: no hidden shared multipliers to exploit.

## R20 – Cross-puzzle value library and target chaining (`tools/screen/r20_xpuzzle.py`, `r20_tchain.py`). **Pilot failed.**

Library: reuse intermediates of other puzzles' best programs. Start pairs are distinct in 959 of 1000 puzzles
(e.g. (7, 31)), no target appears in any other puzzle, and only 5–15 of a program's 100–260 values occur
elsewhere (all small): nothing to transplant. Chaining: targets built from another target are 7.6 % (independent),
5.1 % (mixed), 6.1 % (shared), 15.3 % (multiplicative). A forced sorted chain t_(i+1) = t_i ± δ_i only shortens δ
to ~41.8 bits (28 targets in 2^46.6), saving ~0.6 op per target while the chain step costs 1 op: a net loss, so
the annealer is right to avoid it. Production meanwhile: 125,179 → 125,158.

## R21 – Residual-guided compute allocation (`tools/screen/r21_residual.py`). **Signal, but pilot gave no gain.**

Fit ops/target = a + b·bits per family, rank puzzles by residual (ops above the fit), and see where the last
harvest (best_before_harvest → best) gained. Gain by residual quartile, low → high: mixed 1 / 10 / 11 / 17,
shared 0 / 2 / 3 / 6, independent 11 / 8 / 10 / 3 (no signal), multiplicative 0 everywhere. Light pilot: 300 s
triwalk (WSL, one seed) on the 6 highest-residual and 6 lowest-residual mixed/shared puzzles: 0 gains in both
groups. Production gains come from long Kaggle runs; a single 5-minute run is too small to tell them apart.
Applied (2026-12-06, user's choice): `data/priority.csv` (`tools/screen/r21_priority.py`) multiplies train.py's
sampling weight per puzzle: mixed/shared residual quartiles 0.5 / 1 / 1.5 / 2.5, multiplicative and tiny 0.2,
independent 1. Shipped in the annealing kernel payload; research kernels unchanged. Regenerate after big harvests.

## R22 – Parallel tempering over triwalk states (`tools/screen/r22_pt.py`). **Pilot failed.**

6 replicas (T 0.25–1.4, dump slack 0–8), 15 s legs; after each leg a replica moves to its latest dumped value set
(derived and fitted to 48 registers), then neighbours swap by the replica-exchange Metropolis rule. 40 rounds
(10 min, 6 cores) on scored_0001 / 0917 / 0750 / 0795: 216 / 195 / 99 / 171, all equal to the best. The hot
replicas never move far: they sit at best + 1 … 3 (0001: 218, 216, 219×4), so the exchange only shuffles states of
the same funnel. Together with R17/R18 this rules out "same moves, better schedule". Score 125,113 (all recent gains
come from the public-notebook harvest).

## R23 – Best-of-K proposals in triwalk (`triwalk --bestk K`, `tools/screen/r23_bestk.py`). **Pilot failed; key finding.**

Proposal change: sample K candidate values, enumerate each, walk the one with the most derivations (default K = 1,
production unchanged). Benchmark: recover the public improvements of the last harvests, starting from the older
programs (`best_before_harvest.csv`, 8 puzzles 4–8 ops longer than now), 60 s × 3 seeds: K = 1, 4, 8 all stay at
the old length (3,990 = 3,990 = 3,990); plain triwalk 20 s also 173 → 173 on scored_0645.
**Finding:** the public improvements are complete rewrites, not local moves. Old vs new value sets: 0645 kept 7 of
173, 0712 kept 4, 0397 kept 9, 0733 kept 0, independent puzzles 23–50; shared 0424 62. Annealing (ours and public)
only polishes a lineage; the gains come from new lineages built elsewhere. wj engines need a seed tape (no output from
scratch). Since the s0 shard (3 h, 1,587 runs, R21 weights) also gained 0, more polishing compute is worth ~nothing;
the lever is a from-scratch constructor that lands within a few % of the best, followed by annealing (next).
Score 125,081.

## R24 – From-scratch lineage + annealing (seqsyn → 6 × 150 s triwalk, `tools/screen/r24_scratch_anneal.py`). **Pilot failed.**

scored_0001 (best 216): 406–410 → 368–380; scored_0520 (best 162): 270–287 → 247–261, 3 seeds each, flat after 2 legs.
Annealing removes only ~10 % of a from-scratch program and stalls ~70 % above the best: a new lineage must be built
near-best by the constructor itself; annealing cannot bridge the gap. Score 125,064.

## R25 – Half-ruin constructive LNS (keep cones of 50 % targets, seqsyn rebuilds the rest, triwalk 4 × 120 s, `tools/screen/r25_halfruin.py`). **Pilot failed.**

Kept 128–169 values, repaired 233–417 ops (best 162 / 216); 5 of 6 did not fit 48 registers, the one that fit (0520) annealed 233 → 191.
Constructive repair of half the targets already costs ~1.5× their share: same gap as R24, only halved. Score 125,036.
## R26 – Shared-pool Horner / mixed-radix constructor (t = (x0·x1 ± y1)·x2 ± y2 …, x, y from one pool, `tools/screen/r26_horner.py`). **Pilot failed.**

Optimistic op count (2 ops add ≤ log2(2m²) bits, best pool size m): 0001 279 vs 216, 0051 335 vs 260, 0520 226 vs 162, 0750 176 vs 99.
Even the bound is 29–78 % above the best (~7 bits per op needed): no scale-up. Score 125,036.
## R24 / R25 – Cross-lineage exact recombination and multi-lineage seeded wj (`tools/screen/r24_*.py`). **Pilots failed.**

816 puzzles have public programs within best+3 sharing < 60 % of the best's values. 8 puzzles with 5–6 such lineages:
CP-SAT over the union (240 s) OPTIMAL = best on 7, FEASIBLE 103 (bound 102) on 0152; wj seeded with best + 4 other
lineages (6 runs × 240 s): all equal to the best.

## R26 / R27 – Annealing other public lineages; annealing with 64 registers then fitting to 48 (`tools/screen/r26_run.py`). **Pilots failed.**

8 puzzles, 240 s: other lineages reach the best length (ties on 0153, 0525, 0152, 0229, 0407, 0423) but never below;
64-register walks give exactly the best on all 8. TPU slot switched to annealing over all puzzles (`--tpu-mode anneal`).

## R29 – Wide cross-lineage CP-SAT (48 puzzles, lineages within best+5, 60 s, 12 workers). **0 gains.**

## Next ideas (not yet tested)

0. ~~MCM / Hcub re-synthesis of the mid layer~~ (R12, failed) (Voronenko & Püschel 2007): fix each target's final form t = X·Y ± c,
   collect the interface constants {X, Y, c}, rebuild them jointly with Hcub's benefit rule (pick the successor that
   lowers the summed distance of all remaining constants), with the freedom to swap X·Y for any factor pair of t − c.

1. **Lineage diversity**: anneal from alternative public programs (frontier_20nov/22nov, public_day_ago, our_programs),
   not only from the current best — different basins.
2. **Bandit allocation** of compute: prior from `frontier_events.csv` (puzzles still moving), posterior from our gains.
3. **Joint pair synthesis** with a shared deep helper h: intersect the preimage sets {h : t1 = h ∘ y, y ∈ L2} and
   {h : t2 = h ∘ y, y ∈ L2} (18 M each → ~5 collisions per pair for 46-bit targets), then build h at depth ≤ 5.
   Expected ~0.2–0.5 instructions per target on independent if registers allow.
4. Restart-from-scratch constructive builds for independent puzzles with a designed pool (values spread over all
   scales), then anneal — new basins rather than polishing the public one.
## R27 – Algebraic rewrite pass on the value DAG (distributive factoring a·x ± a·y → a·(x ± y), shared-summand cancellation, `tools/screen/r27_rewrite.py`). **Pilot failed.**

All 1,000 best programs: 0 factorable product pairs (both fan-out 1), 6 shared-summand pairs, none cancelling; 1 duplicate value.
Frontier programs are already algebraically clean, so local term rewriting gives 0. Harvest 2026-12-09: +87 (eldlabl0 61). Score 124,942.
## R28 – Exact IDDFS over value sets for small puzzles (`tools/screen/r28_exact_small.py`). **Pilot failed.**

All 11 puzzles ≤ 7 ops with helper slack (0485 … 0883) proved optimal at length L−1 in < 1 s (register-free relaxation).
16–17-op puzzles (0149, 0892, 0901, 0971): 60 s timeouts. Windows Python missing → no harvest this run. Score 124,942.
## R29 – Exact-division target lifting t = (a op b) / d, a, b, d outside t's exclusive cone (`tools/screen/r29_divlift.py`). **Pilot failed.**

All 1,000 best programs, 7,762 targets with exclusive cone ≥ 3 ops: 0 two-op division re-derivations (sanity: 506 equal-cost forms at cone 1).
Division lifting gives nothing; no Kaggle harvest this run (no Python with kaggle on Windows/WSL). Score 124,942.
## R30 – Cross-puzzle affine isomorphism / program transplant (target sets equal up to k·T + c, shared start sets, `tools/screen/r30_iso.py`). **Pilot failed.**

All 1,000 puzzles: 0 scale groups, 1 shift / 1 affine group (tiny puzzles 0365/0537/0600/0931, already optimal); 36 identical start sets, 1 pair with target overlap (2 values).
No transplantable structure across puzzles; no Kaggle harvest this run (no kaggle client). Score 124,921.
## R31 – Out-of-order re-derivation: target rebuilt in 1–2 ops from any value outside its cone and not depending on it, DAG reordered (`tools/screen/r31_ooo.py`). **Pilot failed.**

All 1,000 best programs, 14,124 targets with exclusive cone ≥ 2: 0 valid 1-op / 2-op re-derivations (2 hits were inexact divisions).
Frontier is closed under reordered short re-derivations. Harvest 2026-12-10: +81 (ghazarosbarseghyan91 58). Score 124,840.
## R32 – Internal-node re-derivation: non-target intermediate with exclusive cone ≥ 2 rebuilt in 1 op from any value outside its cone and not descending from it (`tools/screen/r32_internal.py`). **Pilot failed.**

All 1,000 best programs, 20,373 intermediates tested in 11 s: 12 hits, all inexact divisions → 0 valid.
Frontier is closed under 1-op internal re-derivations; no Kaggle harvest this run (no kaggle client). Score 124,840.
## R33 – Internal-node 2-op re-derivation: intermediate with exclusive cone ≥ 3 rebuilt as (a op b) op x, a, b, x outside its cone and not descending from it, exact division only (`tools/screen/r33_internal2.py`). **Pilot failed.**

All 1,000 best programs, 6,436 intermediates tested in 58 s: 0 hits.
Frontier is closed under 2-op internal re-derivations. Harvest 2026-12-11: +43 (sefacicek46 36). Score 124,797.
## R34 – Joint pair re-derivation through a new shared helper: two nodes u, v with joint exclusive cone ≥ 4 rebuilt as h = a op b, u = h op x, v = h op y, all operands outside the joint cone and not descending from u or v (`tools/screen/r34_pairhelper.py`). **Pilot failed.**

All 1,000 best programs, 2,104,335 node pairs tested in 368 s: 0 hits.
Frontier is closed under 3-op shared-helper pair rebuilds. Harvest 2026-12-11: +43 (sefacicek46 36). Score 124,797.
## R35 – Re-association subset match: maximal single-fanout +/− and ×/÷ trees flattened to signed leaves, any ≥ 2-leaf subset whose sum (product/quotient) equals a value available outside the tree and not descending from its root (`tools/screen/r35_reassoc.py`). **Pilot failed.**

All 1,000 best programs, 11,078 trees with 3–14 leaves screened in 4 s: 0 hits.
Frontier is closed under re-associated subset reuse; no Kaggle harvest this run (no kaggle client). Score 124,797.
## R36 – Balanced 3-op re-derivation: intermediate with exclusive cone ≥ 4 rebuilt as (a op b) op (c op d), all operands outside its cone and not descending from it, exact division only (`tools/screen/r36_balanced3.py`). **Pilot failed.**

All 1,000 best programs, 2,249 intermediates tested in 477 s: 0 hits.
Frontier is closed under balanced 3-op re-derivations; no Kaggle harvest this run (no kaggle client). Score 124,797.
## Harvest 2026-12-22 – the scheduler was losing gains; public datasets added

The cloud scheduler found 124,308 (12-19) and 124,175 (12-20) but dropped both: the state upload hit HTTP 429 and the tick died before
publishing; on 12-21 one NaN program cell aborted the harvest. GitHub starts the cron only every 3–7 h, so the "hour % 3, minute < 30" window
rarely matched either. Fixed in `notebooks/scheduler.py` / `harvest.py` (tests in `tests/`); harvest now also reads public datasets.
Scan (200 newest notebooks + 86 datasets, then 701 notebooks over 60 days, 308 of those downloads refused by 429): 124,321 → 124,141 → 124,140.
This equals the best public total seen in any notebook or dataset that day. Leaderboard: 119,119 / 119,366 / 119,482.
## R37 – Target-side meet in the middle, 5–6 new instructions (`engines/chainx.cpp`). **Pilot failed.**

R14 only tried t = C2 ∘ C2 and dismissed depth 6 because it "needs C3". Unwinding the target instead needs only C2:
(C2∘C1)∘V (5 ops) and (C2∘C1)∘C1, (C2∘C2)∘V, ((C2∘C1)∘V)∘V (6 ops). Hits spread evenly over the scales of the last lookup z, so testing
only |y − c| < 2^56 plus exact quotients makes the 6-op search take 10–30 s per target instead of hours (it re-finds an original 6-op tree).
Census at 124,321: no exclusive cone > 7; 195 targets with cone 7, 558 with cone 6.
5 ops: 101 targets of ≤ 50 bits with cone ≥ 6: 0 hits. 6 ops: 67 of the 195 cone-7 targets: 0 hits. Not scaled up.
## R38 – Slow cooling from rough starts (fleongg's `gcg`, Apache-2.0, dataset `fleongg/santa-2026-slow-cooling-engine-and-programs`). **Pilot: 1 gain.**

Four puzzles below 3.9 instructions per target for which someone published a length 1 shorter than ours; one 600 s run per start, s 1 → 0.01.
| puzzle | our best | rough start (seqsyn) → end | from our best → end |
|---|---|---|---|
| scored_0035 | 99 | 168 → **98** | 99 |
| scored_0176 | 97 | 162 → 97 | 97 |
| scored_0821 | 89 | 127 → 90 | 89 |
| scored_0757 | 118 | 194 → 125 | 118 |

R24's stall (~70 % above the best) was triwalk's schedule, not the starts: gcg closes the gap in 10 minutes on 3 of 4 (within 1 of the best).
Starting from our best gained nothing. 4 puzzles x 1 seed is a small sample. Class below 3.9 per target: 514 puzzles, 41,598 instructions. Score 124,139.

Wide run (`gcg_driver.py`, random puzzles out of the 393 with ≥ 40 instructions and < 3.9 per target, one 600 s single-thread run each from a rough start):
44 runs, 7.3 core-hours: **2 gains** (scored_0073 108 → 107, scored_0879 96 → 95), 22 ties, 9 runs one longer, 11 runs 3–28 longer.
About 1 instruction per 3.7 core-hours. All 5 puzzles below 80 instructions tied. Score 124,137.

Second batch, the next 44 puzzles: **1 gain** (scored_0604 104 → 103), 15 ties, 14 one longer, 14 runs 2–40 longer.
Both batches: 88 runs, 14.7 core-hours, 3 gains (3.4 %), about 1 instruction per 5 core-hours. Score 124,136.
The other 305 puzzles run on Kaggle (`notebooks/make_gcg_kernel.py`, private CPU kernel, started 2026-12-22).

Slower cooling, 2250 s instead of 600 s, new seeds, 12 random puzzles out of the 50 (≥ 80 instructions) that tied or missed by one:
**0 gains** in 7.5 core-hours. 2 runs went from one longer to a tie, 1 from a tie to one longer, 9 ended at the same length as the 600 s run.
Too few runs to rule it out, but no sign that slower cooling beats more puzzles. Ends repeating at our length suggest these are hard to beat with this engine.

Kaggle CPU kernel (4 CPUs, AVX2 build, 11 h): 256 of the other 305 puzzles, one 600 s run each: **0 gains**, 75 ties (29 %, against 42 % in our container),
65 one longer, 116 runs 2–41 longer. The AVX2 build is only about 7 % slower than AVX-512 in a 40 s side-by-side test here, so it does not explain the gap;
the speed of Kaggle's cores was not measured. All 600 s runs together: 344 runs, 57 core-hours, 3 gains (0.9 %), 1 instruction per 19 core-hours.
**Verdict: stop wide gcg runs.** The first batches' 3.4 % rested on 3 events. 49 puzzles were never run. Score 124,136.

## Harvest 2026-12-23: 124,136 → **123,882**

First scheduler run with the 429 fix (100 notebooks, 23 datasets, 0 failed downloads). The gain comes from the public notebook
`moranzavdi/santa-2026-o-engine-log`: 181 puzzles shorter than ours, 254 instructions, at most 4 on one puzzle. All 1,000 programs replayed valid.
