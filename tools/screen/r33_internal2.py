# R33 internal-node 2-op re-derivation: intermediate v with exclusive cone >= 3 rebuilt as v = (a op b) op x,
# a, b, x any values outside v's cone and not descending from v (exact division only)
import sys, time
sys.path[:0] = ['.', 'tools/research', 'tools/screen']
from elf.sim import load_puzzles, load_submission
from mcm_split import values
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
t0 = time.time(); hits = []; tested = 0
for pid in sorted(P):
    p = P[pid]; V = values(p, S[pid]); lim = p['limit']
    first = {}
    for op, a, b, v in V: first.setdefault(v, (op, a, b))
    starts = set(p['start']); T = set(p['targets'])
    allv = sorted(set(first) | starts)
    pair = {}
    for i, a in enumerate(allv):
        for b in allv[i:]:
            for w, f in ((a + b, ('+', a, b)), (b - a, ('-', b, a)), (a * b, ('*', a, b)),
                         (b // a if a > 1 and b % a == 0 else 0, ('/', b, a))):
                if 0 < w <= lim:
                    L = pair.setdefault(w, [])
                    if len(L) < 12: L.append(f)
    users = {}
    for v, (op, a, b) in first.items():
        for x in {a, b}: users.setdefault(x, set()).add(v)
    for v in first:
        if v in T or v in starts: continue
        excl = {v}; grow = True
        while grow:
            grow = False
            for x in list(excl):
                for y in first[x][1:]:
                    if y not in excl and y in first and y not in starts and y not in T and users.get(y, set()) <= excl:
                        excl.add(y); grow = True
        if len(excl) < 3: continue
        desc = set(); st = [v]
        while st:
            u = st.pop()
            for w in users.get(u, ()):
                if w not in desc: desc.add(w); st.append(w)
        W = (set(first) | starts) - excl - desc; tested += 1
        found = None
        for x in W:
            for w, op2 in ((v - x, '+'), (v + x, '-'), (x - v, '-r'), (v // x if x > 1 and v % x == 0 else 0, '*'),
                           (v * x, '/'), (x // v if v > 1 and x % v == 0 else 0, '/r')):
                if not (0 < w <= lim): continue
                for f in pair.get(w, ()):
                    if f[1] in W and f[2] in W: found = (f, w, op2, x); break
                if found: break
            if found: break
        if found: hits.append((pid, v, len(excl), found))
    if time.time() - t0 > 1100: print('timeout at', pid); break
print('tested', tested, 'hits', len(hits), 'time %.0fs' % (time.time() - t0))
for h in hits[:40]: print(h)
