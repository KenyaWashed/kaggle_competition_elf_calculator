# fraction of targets built as (X*Y) +- c with X, Y in the 20-34-bit layer, per puzzle, vs cost residual
import sys, math, statistics as st; sys.path.insert(0, 'tools/screen')
from common import *
rows = []
for k in P:
    if FAM[k] not in ('independent', 'mixed'): continue
    p = P[k]; V = values(p, S[k]); der = {}
    for op, a, b, v in V: der.setdefault(v, (op, a, b))
    T = [t for t in set(p['targets']) if t not in set(p['start'])]
    def isprod(v):
        if v not in der: return False
        op, a, b = der[v]; return op == '*' and 20 <= a.bit_length() <= 34 and 20 <= b.bit_length() <= 34
    n = 0
    for t in T:
        op, a, b = der[t]
        if op in '+-' and (isprod(a) or isprod(b)): n += 1
        elif isprod(t): n += 1
    bits = st.mean(t.bit_length() for t in T)
    rows.append((k, FAM[k], n / len(T), len(S[k]) / len(T), bits, len(T)))
# residual of ops/T against target bits (linear fit per family)
for fam in ('independent', 'mixed'):
    R = [r for r in rows if r[1] == fam]
    xs = [r[4] for r in R]; ys = [r[3] for r in R]; mx, my = st.mean(xs), st.mean(ys)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs); a = my - b * mx
    big = [r for r in R if r[4] >= 50]
    hi = [r for r in big if r[2] >= 0.5]; lo = [r for r in big if r[2] < 0.5]
    res = lambda rr: st.mean(r[3] - (a + b * r[4]) for r in rr) if rr else float('nan')
    print(fam, 'fit ops/T = %.2f + %.3f*bits' % (a, b), '| >=50-bit puzzles:', len(big), 'leak-shaped', len(hi), 'resid %.2f' % res(hi), '| not', len(lo), 'resid %.2f' % res(lo),
          'ops in not-shaped', sum(len(S[r[0]]) for r in lo))
    lo.sort(key=lambda r: -(r[3] - (a + b * r[4])))
    print('  worst not-shaped:', [(r[0], round(r[2], 2), round(r[3], 2), round(r[4], 1)) for r in lo[:6]])
