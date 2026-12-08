# R25: half-ruin constructive LNS. Keep the cones of a random half of the targets from the best program,
# rebuild the other half with seqsyn (kept values given as free start values), re-derive + fit, then triwalk legs.
import sys, random; sys.path.insert(0, 'tools/screen')
from common import *
from mcm_split import values
from concurrent.futures import ThreadPoolExecutor
ids = sys.argv[1].split(','); legs = int(sys.argv[2]); secs = sys.argv[3]; frac = float(sys.argv[4]) if len(sys.argv) > 4 else 0.5

def cones(p, prog):
    V = values(p, prog); first = {}
    for op, a, b, v in V: first.setdefault(v, (op, a, b))
    st = set(p['start']); memo = {}
    def cone(v):
        if v in st: return set()
        if v in memo: return memo[v]
        op, a, b = first[v]; c = {v} | cone(a) | cone(b); memo[v] = c; return c
    return first, cone

def one(j):
    k, sd = j; p = P[k]; best = S[k]; rnd = random.Random(sd)
    first, cone = cones(p, best)
    T = [t for t in p['targets'] if t not in p['start']]; rnd.shuffle(T)
    keepT = T[:int(len(T) * frac)]; kept = set().union(*[cone(t) for t in keepT]) if keepT else set()
    rest = [t for t in T if t not in kept]
    q = dict(p); q['start'] = list(p['start']) + sorted(set(keepT)); q['targets'] = rest; q['registers'] = 48
    o = run(['bin/seqsyn', '--time', '20', '--seed', str(sd)], encode(k, q, []))
    pr = parseR(o)
    if pr is None: return k, sd, None, ['seqsyn fail']
    reg = list(q['start']) + [None] * 400; newv = []
    for op, i, jj, d in pr:
        a, b = reg[i], reg[jj]; v = a + b if op == '+' else a - b if op == '-' else a * b if op == '*' else a // b
        reg[d] = v; newv.append(v)
    ops = derive(p, list(kept) + newv)
    if ops is None: return k, sd, None, ['derive fail']
    ops = [x for x in ops]
    cur = fit(p, ops); hist = [len(kept), len(ops), len(cur) if cur else None]
    if not cur: return k, sd, None, hist
    for L in range(legs):
        r = parseR(run(['bin/triwalk', '--time', secs, '--seed', str(sd * 100 + L)], encode(k, p, cur)))
        if r and check(p, r)[0] and len(r) < len(cur): cur = r
        hist.append(len(cur))
    return k, sd, len(cur), hist

with ThreadPoolExecutor(6) as ex:
    for k, sd, n, h in ex.map(one, [(k, sd) for k in ids for sd in (1, 2, 3)]):
        print(k, 'seed', sd, 'best', len(S[k]), 'kept,ops,fit,legs', h, flush=True)
