# M21: target-drop relaxation. Anneal the puzzle without target t (its cone disappears, the rest can reorganise),
# then put t back with its old cone (ancestors of t in the best program). Gain if the result is shorter than best.
import sys, random; sys.path.insert(0, 'tools/screen')
from common import *

secs = float(sys.argv[1]); ntar = int(sys.argv[2]); ids = sys.argv[3:] or PILOT
from concurrent.futures import ThreadPoolExecutor
for k in ids:
    p = P[k]; best = len(S[k]); V = values(p, S[k]); der = {}
    for op, a, b, v in V: der.setdefault(v, (op, a, b))
    st = set(p['start']); T = [t for t in p['targets'] if t not in st]
    random.seed(1); pick = random.sample(T, min(ntar, len(T)))
    def one(t):
        q = dict(p); q['targets'] = [x for x in p['targets'] if x != t]
        o = run(['bin/triwalk', '--time', str(secs), '--seed', '3'], encode(k, q, S[k]))
        pr = parseR(o)
        if not pr: return (t, None, None)
        vq = [v for *_, v in values(q, pr)]
        anc, stack = set(), [t]
        while stack:
            v = stack.pop()
            if v in st or v in anc or v in vq: continue
            anc.add(v); op, a, b = der[v]; stack += [a, b]
        ops = derive(p, list(dict.fromkeys(vq + sorted(anc))))
        n = len(set(vq) | anc) if ops else None
        prog = fit(p, ops) if ops and len(ops) < best else None
        return (t, len(pr), n, len(prog) if prog else None)
    with ThreadPoolExecutor(6) as ex: res = list(ex.map(one, pick))
    print(k, FAM[k], 'best', best, [(r[1:]) for r in res], flush=True)
