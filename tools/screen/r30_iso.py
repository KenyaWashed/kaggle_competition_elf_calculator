# R30 cross-puzzle affine isomorphism: is puzzle A's target set an image k*T_B (+c) of puzzle B's, or do they share starts so
# B's (shorter-per-target) program can be transplanted? Checks scale/shift signatures over all puzzle pairs.
import sys, math, collections
sys.path[:0] = ['.']
from elf.sim import load_puzzles, load_submission
from fractions import Fraction
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
def sig_scale(T):   # scale-invariant: ratios to min
    T = sorted(T); return tuple(Fraction(t, T[0]) for t in T)
def sig_shift(T):
    T = sorted(T); return tuple(t - T[0] for t in T)
def sig_affine(T):  # invariant under t -> k t + c: ratios of consecutive differences
    T = sorted(T); d = [b - a for a, b in zip(T, T[1:])]
    return tuple(Fraction(x, d[0]) for x in d) if d and d[0] else None
for name, f in [('scale', sig_scale), ('shift', sig_shift), ('affine', sig_affine)]:
    g = collections.defaultdict(list)
    for k, p in P.items():
        if len(p['targets']) >= 2: g[f(p['targets'])].append(k)
    hits = [v for v in g.values() if len(v) > 1]
    print(name, 'groups', len(hits), [(v, [len(S[x]) for x in v]) for v in hits[:5]])
# shared starts + target overlap
st = collections.defaultdict(list)
for k, p in P.items(): st[tuple(sorted(p['start']))].append(k)
same = [v for v in st.values() if len(v) > 1]
print('identical start sets', len(same), sum(len(v) for v in same))
ov = 0
for v in same:
    for i in range(len(v)):
        for j in range(i + 1, len(v)):
            a, b = set(P[v[i]]['targets']), set(P[v[j]]['targets'])
            if a & b: ov += 1; print('overlap', v[i], v[j], len(a & b), len(a), len(b))
print('pairs with target overlap', ov)
