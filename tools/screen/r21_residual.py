# R21: does residual over the bit-cost model predict where annealing still gains?
import sys, math; sys.path[:0] = ['tools/screen']
from common import *
from elf.sim import load_submission
from collections import defaultdict
old = load_submission(sys.argv[1] if len(sys.argv) > 1 else 'work/best_before_harvest.csv')
rows = []
for pid, p in P.items():
    f = FAM.get(pid); T = p['targets']
    bits = sum(math.log2(max(t, 2)) for t in T) / len(T)
    rows.append((f, pid, len(S[pid]), len(T), bits, len(old[pid]) - len(S[pid])))
for fam in sorted({r[0] for r in rows}):
    R = [r for r in rows if r[0] == fam and r[3] > 0]
    if len(R) < 20: continue
    # per-family linear fit ops/target ~ a + b*bits
    xs = [r[4] for r in R]; ys = [r[2] / r[3] for r in R]; n = len(R)
    mx, my = sum(xs) / n, sum(ys) / n
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / max(1e-9, sum((x - mx) ** 2 for x in xs)); a = my - b * mx
    res = sorted(((y - (a + b * x)) * r[3], r) for x, y, r in zip(xs, ys, R))
    q = n // 4; parts = [res[:q], res[q:2 * q], res[2 * q:3 * q], res[3 * q:]]
    print(fam, n, 'fit %.2f+%.3f*bits' % (a, b), 'gain by residual quartile (low->high):',
          [sum(r[5] for _, r in part) for part in parts], 'puzzles gaining:', [sum(r[5] > 0 for _, r in part) for part in parts])

def ranked(fam):
    R = [r for r in rows if r[0] == fam and r[3] > 0]
    xs = [r[4] for r in R]; ys = [r[2] / r[3] for r in R]; n = len(R); mx, my = sum(xs) / n, sum(ys) / n
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs); a = my - b * mx
    return [r[1] for _, r in sorted(((y - (a + b * x)) * r[3], r) for x, y, r in zip(xs, ys, R))]
if '--pick' in sys.argv:
    m, s = ranked('mixed'), ranked('shared')
    print('HIGH', *(m[-3:] + s[-3:])); print('LOW', *(m[:3] + s[:3]))
