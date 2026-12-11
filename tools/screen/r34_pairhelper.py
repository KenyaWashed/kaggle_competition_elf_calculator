# R34 joint pair re-derivation through a new shared helper: two nodes u, v (targets or intermediates) whose
# joint exclusive cone has >= 4 ops are rebuilt with 3 ops: h = a op b, u = h op x, v = h op y,
# a, b, x, y outside the joint cone and not descending from u or v (exact division only)
import sys, time
sys.path[:0] = ['.', 'tools/research', 'tools/screen']
from elf.sim import load_puzzles, load_submission
from mcm_split import values
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
LIMIT_T = float(sys.argv[1]) if len(sys.argv) > 1 else 1100
t0 = time.time(); hits = []; tested = 0
def pre(v, vals, lim):
    d = {}
    for x in vals:
        for h in (v - x, v + x, x - v, v // x if x > 1 and v % x == 0 else 0, v * x, x // v if v > 1 and x % v == 0 else 0):
            if 0 < h <= lim:
                L = d.setdefault(h, [])
                if len(L) < 4: L.append(x)
    return d
for pid in sorted(P):
    p = P[pid]; V = values(p, S[pid]); lim = p['limit']
    first = {}
    for op, a, b, v in V: first.setdefault(v, (op, a, b))
    starts = set(p['start']); T = set(p['targets'])
    allv = sorted(set(first) | starts)
    pair = {}
    for i, a in enumerate(allv):
        for b in allv[i:]:
            for w, f in ((a + b, (a, b)), (b - a, (b, a)), (a * b, (a, b)), (b // a if a > 1 and b % a == 0 else 0, (b, a))):
                if 0 < w <= lim: pair.setdefault(w, []).append(f)
    users = {}
    for v, (op, a, b) in first.items():
        for x in {a, b}: users.setdefault(x, set()).add(v)
    def excl_of(roots):
        ex = set(roots); grow = True
        while grow:
            grow = False
            for x in list(ex):
                for y in first[x][1:]:
                    if y not in ex and y in first and y not in starts and y not in T and users.get(y, set()) <= ex:
                        ex.add(y); grow = True
        return ex
    def desc_of(v):
        ds = set(); st = [v]
        while st:
            u = st.pop()
            for w in users.get(u, ()):
                if w not in ds: ds.add(w); st.append(w)
        return ds
    nodes = [v for v in first if v not in starts]
    D = {v: desc_of(v) for v in nodes}
    PRE = {v: pre(v, allv, lim) for v in nodes}
    for i, u in enumerate(nodes):
        for v in nodes[i + 1:]:
            if u in D[v] or v in D[u]: continue
            common = PRE[u].keys() & PRE[v].keys()
            if not common: continue
            ex = excl_of({u, v})
            if len(ex) < 4: continue
            bad = ex | D[u] | D[v]; tested += 1
            found = None
            for h in common:
                if h in bad: continue
                xu = next((x for x in PRE[u][h] if x not in bad), None); xv = next((x for x in PRE[v][h] if x not in bad), None)
                if xu is None or xv is None: continue
                if h in starts or (h in first and h not in bad): found = (h, 'existing', xu, xv); break
                for a, b in pair.get(h, ()):
                    if a not in bad and b not in bad: found = (h, (a, b), xu, xv); break
                if found: break
            if found: hits.append((pid, u, v, len(ex), found))
    if time.time() - t0 > LIMIT_T: print('timeout at', pid); break
print('tested', tested, 'hits', len(hits), 'time %.0fs' % (time.time() - t0))
for h in hits[:40]: print(h)
