# 100 candidate methods – staged screening (2026-12-05)

Stage 1 = screen on paper with numbers we already have (R1–R17, `work/fstats.py`), Stage 2 = small test (≤ 10 min,
1–3 puzzles), Stage 3 = deeper test (≤ 1 h), then full mode only on a gain.
Facts used by the screen (current best 125,179):

| family | puzzles | ops | targets | target bits | headroom limit/max target | ops / target | counting bound / target |
|---|---|---|---|---|---|---|---|
| independent | 242 | 44,568 | 28.1 | 46.6 | 1.0 bit | 6.55 | 4.16 |
| mixed | 226 | 31,180 | 27.4 | 48.2 | 0.9 bit | 5.03 | 4.12 |
| shared | 369 | 38,409 | 27.0 | 46.0 | 1.1 bit | 3.86 | 3.79 |
| multiplicative | 147 | 10,965 | 26.4 | 34.9 | 1.3 bit | 2.82 | 3.09 |
| tiny | 16 | 57 | 2.6 | 2.9 | | | |

Verdicts: **X** = already falsified (R#), **B** = ruled out by a counting/structure bound, **C** = cost far above the
possible gain, **D** = duplicate of production (public / ours already run it), **S** = selected for stage 2.

## A. Local exact re-optimisation of the current value set
1. Single-target cone exchange depth ≤ 4 – X (R4)
2. Cone exchange depth 5 (C2∘C2) – X (R14)
3. Cone exchange depth 6 (C2∘C3, 8 GB) – B (R14: 2^-5 hits per target)
4. Pair cone exchange (cones owned by 2 targets) – X (R6 pairx)
5. Shared deep helper for target pairs, y ∈ L1 – X (R6)
6. Shared deep helper, y ∈ L2 – B (R6: ~0.1 instr per puzzle)
7. Exact recombination of known programs (CP-SAT) – X (R15)
8. Fixed-order 0-1 MILP recombination – X (R15 / milp_all)
9. Common-subexpression injection, one op – X (R16)
10. CSE injection, two ops (w2 = w1 ∘ a) – B (R16 proved one-op optimal; two-op needs ≥ 3 consumers, rarer by 2^-12)
11. GPX recombination of annealing plateau states – X (R17)
12. Union-of-states CP-SAT – X (R17, bound 83)
13. **Cone exchange on plateau states** (conex on every value set the walk visits, other pools → other cones) – **S**
14. **Cone exchange with the union pool** (operands = all values of all alts, not only the best) – **S**
15. Register-constrained CP-SAT (cumulative) – X (R15, 25 min no gain)
16. Peephole superoptimisation of 3-instruction windows – D (subsumed by cone exchange)
17. Dead-value elimination / duplicate detection – D (every engine does it)
18. Re-derivation with division-only shapes – X (part of conex forms)

## B. Destroy-and-repair / large-neighbourhood search
19. **Ruin & recreate: delete k random target cones, re-insert by exact search, polish with triwalk** – **S**
20. Ruin by value scale (delete the 24–31-bit layer, rebuild) – C (rebuild needs MCM, R12 failed)
21. **Target-drop relaxation: anneal T \ {t}, then add t back** (does the subset program shrink by > cost(t)?) – **S**
22. Ruin by register window (delete a contiguous slice of the schedule) – D (wj compact_rotate)
23. Adaptive LNS with operator weights (Ropke & Pisinger) – C until a single operator wins (19/21 first)
24. **Kick moves: drop one shared value of fan-out ≥ 3, re-derive its users** (double-bridge analogue) – **S**
25. Path relinking between best and a far alt – X (R17 shows plateau states equivalent)
26. Iterated local search with random restarts from alts – D (R7 lineage diversity)

## C. Annealing / search-control variants
27. triwalk restart settings – X (R9)
28. **High temperature + wide uphill cap (T 0.6–1.0, cap 4–6)** – **S**
29. Parallel tempering across temperatures – C (needs 27/28 signal first)
30. Population annealing – C (same)
31. Tabu on removed values – D (triwalk marks)
32. Late-acceptance hill climbing – D (equivalent to cap)
33. Great deluge – D
34. Bandit allocation of compute per puzzle – D (scheduler / train.py)
35. 64 registers then compress – X (R3)
36. **Long single runs (30 min per puzzle)** – does compute alone still pay? – **S**
37. GPU/TPU-vectorised triwalk – C (branchy code, host CPUs used instead)
38. Wang Jakie engines with new seeds – D (production)

## D. Constructive / from-scratch synthesis
39. Sequential greedy builder (seqsyn) – X (R10, ~12 / target)
40. MCM / Hcub layer rebuild – X (R12)
41. Factor forms t = X·Y ± c – X (R13)
42. Target arborescence (t_j from t_i) – X (R13)
43. Boyar–Peralta SLP heuristic with exact distances – B (= seqsyn with a better rule; distance ≥ 3 not computable)
44. Paar's greedy CSE from scratch – B (needs bit-vector structure, targets are random integers)
45. Horner / base-B digit construction – B (≥ 2 ops per 6 bits → 16 per 46-bit target)
46. Signed-digit (NAF) chains – B (same)
47. Addition-chain / vectorial addition chains (Pippenger) – B (one-op 12–13 bits; ≥ 7 per target)
48. Lattice reduction (LLL) for small-coefficient target relations – B (residual 2^46/B^k still ≥ 2^22 for k = 4)
49. Chinese-remainder style constructions – B (no modulo op)
50. Overshoot-then-divide (t = (X·Y ± c)/d) – B (limit headroom only ~1 bit)
51. Product-of-sums designed lattice (leak structure) – X (R11–R13 failed to rebuild it)
52. Two-level MITM per target with a designed pool – B (R4 counts: L1 72 k, too small)
53. Exact IDDFS optimum for tiny puzzles – C (tiny total 57 ops; ≤ 1–3 to gain)
54. **Exact optimum (CP-SAT/IDDFS) for small multiplicative puzzles (≤ 12 ops)** – **S**
55. Random restarts from scratch + annealing – X (R10 shows start ≈ 2× worse; basins far)
56. Constructive with learned value distribution (sample pool from the leak's bit histogram) – C

## E. Structure exploitation per family
57. Multiplicative: hidden common factors (gcd of targets) – D (programs already below the counting bound)
58. Shared: hidden mid values via pairwise differences – D (at bound, slack 702)
59. **Mixed/independent: targets sharing large common factors of t ± c (factor-sharing graph)** – R13 found 155 shared divisors ≥ 2^16 in scored_0001 – **S** (exact cost of the shared-factor form, not per target)
60. Families' generator recovery – rejected by the user
61. Difference-set structure (t_i − t_j small) – B (targets random at 46 bits)
62. Ratio structure (t_i / t_j near small rationals) – B (same)
63. Bit-pattern structure – B (same)

## F. Register / scheduling
64. Pressure-aware rescheduling of CP-SAT value sets – X (R15 0051)
65. Rematerialisation (compute a value twice to free a register) – C (+1 op each, only for 0051-type cases)
66. Target streaming (targets only need to appear once) – D (engines already overwrite targets)
67. Optimal register allocation via ILP – D (schedule always found when the set fits)

## G. Recombination across sources
68. Harvest public notebooks every 3 h + daily broad – D (production, all recent gains)
69. Per-puzzle min over every dataset version – D (harvest)
70. Merge equal-length variants into alts – D (triwalk V output)

## H. Learning-guided search
71. Value network to rank candidates in triwalk – C (no labelled data, gain unclear)
72. Policy learned from leak programs – C (one leak program)
73. MCTS over instruction sequences – B (branching 4·48² per step)
74. AlphaDev-style RL – C
75. LLM-proposed rewrites – C

## I. Mathematical programming
76. Column generation over target "build recipes" – C (the pricing problem is the cone search, R4)
77. Lagrangian relaxation of sharing – C
78. Benders: pool master / target subproblems – C (subproblem = R4 search)
79. **Set-cover over per-target recipes with shared pool (ILP with recipes from conex on many pools)** – **S** (combines 13/14)
80. SAT encoding of a whole program, fixed length – B (48-bit arithmetic, 160+ steps)
81. SMT superoptimisation (bit-vectors) – B (same)

## J. Compute and operations
82. TPU host CPUs for triwalk – D (rtpu)
83. More Kaggle CPU shards – D (scheduler)
84. Laptop continuous run – D
85. Puzzle priority by "frontier still moving" – D
86. Seeds diversity by hashing puzzle id – D
87. Early stopping per puzzle – D
88. Time-per-puzzle sweep (30/90/300 s) – D (R5)
89. Per-family engine routing – D (stats per engine)
90. Restart from older frontiers (20 Nov) – D (R7)

## K. Other ideas
91. Negative-offset reuse (t = big − small with big shared) – D (triwalk triples cover it)
92. Use of start values only as multipliers – B
93. Exploit duplicate targets across puzzles – B (different start values)
94. Puzzle transfer (programs of similar puzzles as templates) – B (different starts)
95. Symmetry breaking in triwalk (canonical pairs) – C (speed only, ≤ 2×)
96. Incremental closure speed-ups – C (speed only)
97. **Exhaustive 2-swap neighbourhood (add 2 / drop 3) on the value set** – **S** (triwalk only does add 1 / drop ≥ 1)
98. Uphill tunnelling with exact repair – D (cap)
99. Re-targeting through division by start values – B (headroom 1 bit)
100. Shortest-path DP over registers – B

## Stage 2 selection (10)
13 conex on plateau states · 14 conex with union pool · 19 ruin & recreate · 21 target-drop relaxation ·
24 kick moves · 28 hot annealing · 36 long runs · 54 exact small multiplicative · 59 shared-factor forms ·
97 add-2/drop-3 moves. (79 waits for 13/14.)

## Stage 2 results (small tests, `tools/screen/`, pilot scored_0001/0051/0520 independent, scored_0750 shared)

| # | method | test | result |
|---|---|---|---|
| 13 | conex on plateau states (`m13_plateau_conex.py`) | triwalk `--dump 1`, 16–60 states/puzzle, conex depth ≤ 4 | 2 hits, both on +1 states, net = best (162, 99). **No gain** |
| 14 | conex with union pool | re-screened: union values are not free operands (each costs ≥ 1 op), = conex depth | **dropped (B)** |
| 21 | target-drop relaxation (`m21_target_drop.py`) | 6 targets × 4 puzzles, triwalk 45 s without t, put t back with its old cone | without t: −0…−4 (= its cone); with t back: ≥ best on all 24. **No gain** |
| 54 | exact optimum, small puzzles | re-screened: only 27 puzzles ≤ 20 ops, 257 ops in total | **dropped (C)** |
| 59 | shared-factor forms | re-screened: R13 greedy with shared X/Y = 249 vs 216 | **dropped (X)** |
| 97 | add-2 / drop-3 exact (`m97_add2.py`) | 400 one-op + 400 two-op candidates, CP-SAT 120 s | obj = best on all 4 (bounds 197/246/114/73). **No gain** |
| 19/24 | ruin & recreate / kick (`m19_ruin.py`) | drop 3 targets, triwalk 40 s, put cones back (kick = best + 0…+6), triwalk 120 s full | 6 kicks fitted 48 registers: **all returned to exactly best** (216, 162 ×3, 99 ×3); 6 kicks (0001, 0051) did not fit 48 registers. **No gain** – the best is the bottom of a deep funnel |
| 28 | hot annealing (`m28_36_anneal.py`) | T 0.7 cap 5, T 1.2 cap 8, 120 s × 2 seeds × 4 puzzles | 0 / 16 shorter. **No gain** |
| 36 | long runs | 600 s × 2 seeds × 4 puzzles | 0 / 8. **No gain** |
| C-big/rb/deep | triwalk's scale-biased, rebuild and deep moves on the 4 puzzles still moving (0645, 0712, 0397, 0154; `m_moving.py`) | 120 s × 2 seeds × 5 configs | 0 / 40. **No gain** |
| E (59 redo) | does the leak shape (t = X·Y ± c, X, Y 20–34 bits) predict cheaper programs? (`leakshape.py`) | regression ops/T = 0.47 + 0.129·bits (independent) | leak-shaped 6 puzzles resid +0.08, others +0.05: **no** – cost is set by target bits (~7.75 bits per op) |

Stage 2 verdict: 10 methods, 0 gains. Funnel evidence: every kick, relaxation, recombination and hot walk returns to
exactly the current best. Stage 3 picks the five closest to a signal: 97 (largest open CP-SAT gaps: 0750 bound 73,
0520 bound 114 → 25 min runs), 36 (1 h runs on the worst-residual puzzles 0848, 0917 and on 0645, 0001), 13 (the only
method with hits), 19 (bigger ruin), 28 (hot on moving puzzles).

## Stage 3 results (deeper, ≤ 1 h)

| # | test | result |
|---|---|---|
| 97 | CP-SAT add-2/drop-3, 1,500 s on 0750 and 0520 | obj = best (bounds 78, 122). No gain |
| 36 | triwalk 3,600 s on 0848, 0917, 0645, 0001 | 0 / 4 shorter |
| 19 | ruin 6 targets, 60 s relax, 240 s polish, mixed 0645/0712/0917/0594 | 4 fitted kicks → exactly best; 4 did not fit 48 registers |
| R19 | Diophantine shared multiplier (`r18_dioph.py`) | 0 / 0 / 12 hits (below chance) |

Stage 3 verdict: no method reached a gain, so none was scaled up.
