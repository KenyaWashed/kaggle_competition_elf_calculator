# R21: write data/priority.csv, a sampling weight per puzzle for train.py (residual-guided allocation).
# mixed/shared: weight by residual quartile over the family's ops/target ~ bits fit (gains concentrate high);
# multiplicative and tiny: 0.2 (no gains in the last harvest); independent: 1 (no signal).
import sys, math; sys.path[:0] = ['tools/screen']
from common import P, S, FAM
Q = [0.5, 1.0, 1.5, 2.5]
w = {k: 1.0 for k in P}
for fam in ('mixed', 'shared'):
    R = [(k, len(S[k]), len(P[k]['targets']), sum(math.log2(max(t, 2)) for t in P[k]['targets']) / len(P[k]['targets']))
         for k in P if FAM.get(k) == fam and P[k]['targets']]
    xs = [r[3] for r in R]; ys = [r[1] / r[2] for r in R]; n = len(R); mx, my = sum(xs) / n, sum(ys) / n
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs); a = my - b * mx
    order = [r[0] for _, r in sorted(((y - (a + b * x)) * r[2], r) for x, y, r in zip(xs, ys, R))]
    for i, k in enumerate(order): w[k] = Q[min(3, 4 * i // n)]
for k in P:
    if FAM.get(k) in ('multiplicative', 'tiny'): w[k] = 0.2
with open('data/priority.csv', 'w', newline='') as f:
    f.write('id,weight\n'); f.writelines(f'{k},{w[k]}\n' for k in sorted(P))
from collections import Counter
print(Counter((FAM.get(k), w[k]) for k in P))
