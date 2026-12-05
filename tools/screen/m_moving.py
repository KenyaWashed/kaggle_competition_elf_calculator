# Stage-2 on the puzzles that are still moving (improved in the last 2 days): engine variants, 120 s, 2 seeds.
import sys; sys.path.insert(0, 'tools/screen')
from common import *
from concurrent.futures import ThreadPoolExecutor
MOV = ['scored_0645', 'scored_0712', 'scored_0397', 'scored_0154']
cfgs = [('default', []), ('big', ['--big', '0.3']), ('rb', ['--rb', '0.3']), ('deep', ['--deep', '0.6']), ('hot', ['--T', '0.7', '--cap', '5'])]
jobs = [(k, c, s) for k in (sys.argv[1:] or MOV) for c in cfgs for s in (21, 22)]
def one(j):
    k, (name, extra), seed = j
    o = run(['bin/triwalk', '--time', '120', '--seed', str(seed)] + extra, encode(k, P[k], S[k]))
    pr = parseR(o); ok = pr and check(P[k], pr)[0] and len(pr) < len(S[k])
    if ok: write_submission(f'work/mov_{k}_{name}_{seed}.csv', {k: pr}, [k])
    return k, len(S[k]), name, seed, len(pr) if ok else '-'
with ThreadPoolExecutor(10) as ex:
    for r in ex.map(one, jobs): print(*r, flush=True)
