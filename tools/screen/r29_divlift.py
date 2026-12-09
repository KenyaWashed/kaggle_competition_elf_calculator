# R29 exact-division target lifting: t = (a op b) / d with a, b, d outside t's exclusive cone (2 ops instead of |cone|+1)
import sys, time
sys.path[:0] = ['.', 'tools/research']
from elf.sim import load_puzzles, load_submission
from mcm_split import values
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
ids = sorted(P)[int(sys.argv[1]):int(sys.argv[2])] if len(sys.argv) > 2 else sorted(P)
t0 = time.time(); hits = []; tested = 0
for pid in ids:
    p = P[pid]; V = values(p, S[pid]); lim = p['limit']
    first = {}
    for k, (op, a, b, v) in enumerate(V): first.setdefault(v, (op, a, b))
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
    sys.setrecursionlimit(10000)
    for t in T - starts:
        if t not in first: continue
        excl = set(); st = [t]
        while st:
            v = st.pop()
            if v in excl: continue
            excl.add(v)
            op, a, b = first[v]
            for x in (a, b):
                if x not in starts and x not in T and x in first and R(x) == {t}: st.append(x)
        cost = len(excl)
        if cost < 3: continue
        tested += 1
        W = (set(first) | starts) - excl; Wl = sorted(W)
        found = None
        for d in Wl:
            if d < 2: continue
            X = t * d
            if X > lim: break
            for a in Wl:
                if X - a in W and X - a > 0: found = ('+', a, X - a, d); break
                if X + a in W: found = ('-', X + a, a, d); break
                if a > 1 and X % a == 0 and X // a in W: found = ('*', a, X // a, d); break
            if found: break
        if found: hits.append((pid, t, cost, found))
print('tested', tested, 'targets with cone>=3; hits', len(hits), 'time %.0fs' % (time.time() - t0))
for h in hits[:30]: print(h)
