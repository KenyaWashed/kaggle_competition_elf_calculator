# R35 re-association subset match: maximal single-fanout +/- (or */ ) trees are flattened to signed leaf
# multisets; any subset of >= 2 leaves whose signed sum (product) equals a value already available
# outside the tree and not descending from its root saves (subset size - 1) ops.
import sys, time, itertools
sys.path[:0] = ['.']
from elf.sim import load_puzzles, load_submission
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
t0 = time.time(); hits = []; ntrees = 0
for pid, p in P.items():
    prog = S[pid]; reg = [None]*p['registers']; vals = []; ops = []; T = set(p['targets'])
    for i, v in enumerate(p['start']): reg[i] = len(vals); vals.append(v); ops.append(None)
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]; x, y = vals[a], vals[b]
        v = x+y if op == '+' else x-y if op == '-' else x*y if op == '*' else x//y
        reg[d] = len(vals); vals.append(v); ops.append((op, a, b))
    n = len(vals); use = [0]*n; kids = [[] for _ in range(n)]
    for k, o in enumerate(ops):
        if o: use[o[1]] += 1; use[o[2]] += 1; kids[o[1]].append(k); kids[o[2]].append(k)
    first = {}
    for k in range(n): first.setdefault(vals[k], k)
    prot = {first[t] for t in T if t in first}
    def desc(r):
        s = {r}; st = [r]
        while st:
            u = st.pop()
            for c in kids[u]:
                if c not in s: s.add(c); st.append(c)
        return s
    for r in range(len(p['start']), n):
        op = ops[r][0]; add = op in '+-'
        par = [k for k in kids[r] if (ops[k][0] in '+-') == add]
        if use[r] == 1 and r not in prot and par: continue  # not a root
        leaves = []; internal = {r}
        def flat(u, sg):
            o = ops[u]
            if u != r and (o is None or (o[0] in '+-') != add or use[u] != 1 or u in prot):
                leaves.append((u, sg)); return
            internal.add(u)
            flat(o[1], sg)
            if add: flat(o[2], sg if o[0] == '+' else -sg)
            else: flat(o[2], sg if o[0] == '*' else -sg)
        flat(r, 1)
        if len(leaves) < 3 or len(leaves) > 14: continue
        ntrees += 1
        bad = desc(r) | internal
        avail = {}
        for k in range(n):
            if k not in bad: avail.setdefault(vals[k], k)
        for s in range(2, len(leaves)):
            for sub in itertools.combinations(leaves, s):
                if add: w = sum(sg*vals[u] for u, sg in sub)
                else:
                    num = 1; den = 1
                    for u, sg in sub:
                        if sg > 0: num *= vals[u]
                        else: den *= vals[u]
                    if num % den and den % num: continue
                    w = num//den if num % den == 0 else den//num
                if w == 0: continue
                k = avail.get(abs(w))
                if k is not None and k not in [u for u, _ in sub]:
                    hits.append((pid, r, s-1, len(leaves))); break
            else: continue
            break
print('trees', ntrees, 'hits', len(hits), 'saving', sum(h[2] for h in hits), '%.0fs' % (time.time()-t0))
for h in hits[:20]: print(h)
