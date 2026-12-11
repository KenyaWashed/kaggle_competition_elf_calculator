# R32 internal-node re-derivation: every non-target intermediate v whose exclusive cone (nodes used only
# toward v) >= 2 is rebuilt in 1 op from ANY value outside the cone and not descending from v (DAG reordered)
import sys, time
sys.path[:0] = ['.', 'tools/research', 'tools/screen']
from elf.sim import load_puzzles, load_submission
from mcm_split import values
from r31_ooo_one import one
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
t0 = time.time(); hits = []; tested = 0
for pid in sorted(P):
    p = P[pid]; V = values(p, S[pid]); lim = p['limit']
    first = {}
    for op, a, b, v in V: first.setdefault(v, (op, a, b))
    starts = set(p['start']); T = set(p['targets'])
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
        if len(excl) < 2: continue
        desc = set(); st = [v]
        while st:
            u = st.pop()
            for w in users.get(u, ()):
                if w not in desc: desc.add(w); st.append(w)
        W = (set(first) | starts) - excl - desc; tested += 1
        f = one(v, W, sorted(W), lim)
        if f: hits.append((pid, v, len(excl), f))
    if time.time() - t0 > 900: print('timeout at', pid); break
print('tested', tested, 'hits', len(hits), 'time %.0fs' % (time.time() - t0))
for h in hits[:40]: print(h)
