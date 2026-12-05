# M19/M24: ruin & recreate (iterated local search with a structural kick). Drop R targets, anneal without them,
# put their old cones back (a valid program, best + d), then anneal the full puzzle from there: a new basin.
import sys, random; sys.path.insert(0, 'tools/screen')
from common import *
from concurrent.futures import ThreadPoolExecutor
R, s1, s2, trials = int(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]); ids = sys.argv[5:] or PILOT
def trial(arg):
    k, seed = arg; p = P[k]; best = len(S[k]); V = values(p, S[k]); der = {}
    for op, a, b, v in V: der.setdefault(v, (op, a, b))
    st = set(p['start']); T = [t for t in p['targets'] if t not in st]
    rnd = random.Random(seed); drop = rnd.sample(T, min(R, len(T)))
    q = dict(p); q['targets'] = [x for x in p['targets'] if x not in drop]
    pr = parseR(run(['bin/triwalk', '--time', str(s1), '--seed', str(seed)], encode(k, q, S[k])))
    if not pr: return k, seed, 'no-relax'
    vq = [v for *_, v in values(q, pr)]; have = set(vq) | st; add = []
    for t in drop:
        stack = [t]
        while stack:
            v = stack.pop()
            if v in have: continue
            have.add(v); add.append(v); op, a, b = der[v]; stack += [a, b]
    ops = derive(p, vq + add)
    kick = fit(p, ops) if ops else None
    if not kick: return k, seed, 'no-fit', len(pr), len(set(vq) | set(add))
    o = run(['bin/triwalk', '--time', str(s2), '--seed', str(seed + 100)], encode(k, p, kick))
    fin = parseR(o)
    return k, seed, 'relaxed', len(pr), 'kick', len(kick), 'final', len(fin) if fin else len(kick), 'best', best
jobs = [(k, s) for k in ids for s in range(1, trials + 1)]
with ThreadPoolExecutor(6) as ex:
    for r in ex.map(trial, jobs): print(*r, flush=True)
