# R31 out-of-order re-derivation: target t with exclusive cone >= 2 rebuilt in 1 op (or 2 ops if cone >= 3)
# from ANY value not in t's cone and not depending on t (values computed later allowed, DAG reordered)
import sys, time
sys.path[:0] = ['.', 'tools/research']
from elf.sim import load_puzzles, load_submission
from mcm_split import values
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
t0 = time.time(); hits = []; tested = 0; sys.setrecursionlimit(10000)
def one(y, W, Ws, lim):
    for a in Ws:
        if y - a in W and y - a > 0: return ('+', a, y - a)
        if y + a in W: return ('-', y + a, a)
        if a > 1 and y % a == 0 and y // a in W: return ('*', a, y // a)
        if a * y <= lim:
            for r in range(min(a, 64)):
                if a * y + r in W: return ('/', a * y + r, a)
    return None
for pid in sorted(P):
    p = P[pid]; V = values(p, S[pid]); lim = p['limit']
    first = {}
    for op, a, b, v in V: first.setdefault(v, (op, a, b))
    starts = set(p['start']); T = set(p['targets'])
    users = {}
    for v, (op, a, b) in first.items():
        for x in {a, b}: users.setdefault(x, set()).add(v)
    reach = {}
    def R(v):
        if v in reach: return reach[v]
        r = {v} if v in T else set()
        for u in users.get(v, ()): r |= R(u)
        reach[v] = r; return r
    for t in T - starts:
        if t not in first: continue
        excl = set(); st = [t]
        while st:
            v = st.pop()
            if v in excl: continue
            excl.add(v); op, a, b = first[v]
            for x in (a, b):
                if x not in starts and x not in T and x in first and R(x) == {t}: st.append(x)
        if len(excl) < 2: continue
        desc = set(); st = [t]
        while st:
            v = st.pop()
            for u in users.get(v, ()):
                if u not in desc: desc.add(u); st.append(u)
        W = (set(first) | starts) - excl - desc; Ws = sorted(W)
        tested += 1
        f = one(t, W, Ws, lim)
        if f: hits.append((pid, t, len(excl), 1, f)); continue
        if len(excl) >= 3 and len(Ws) <= 400:
            for c in Ws:
                for y in (t - c, t + c, c - t):
                    if 0 < y <= lim and y not in W and one(y, W, Ws, lim): hits.append((pid, t, len(excl), 2, c)); break
                else: continue
                break
    if time.time() - t0 > 900: print('timeout at', pid); break
print('tested', tested, 'hits', len(hits), 'time %.0fs' % (time.time() - t0))
for h in hits[:40]: print(h)
