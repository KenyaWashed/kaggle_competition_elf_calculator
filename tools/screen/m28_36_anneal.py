# M28 hot annealing (T, cap) and M36 long single runs: does triwalk find anything from the current best?
import sys; sys.path.insert(0, 'tools/screen')
from common import *
from concurrent.futures import ThreadPoolExecutor
cfgs = [('default', 120, []), ('hot', 120, ['--T', '0.7', '--cap', '5']), ('hotter', 120, ['--T', '1.2', '--cap', '8']), ('long', 600, [])]
jobs = [(k, c, s) for k in (sys.argv[1:] or PILOT) for c in cfgs for s in (11, 12)]
def one(j):
    k, (name, secs, extra), seed = j
    o = run(['bin/triwalk', '--time', str(secs), '--seed', str(seed)] + extra, encode(k, P[k], S[k]))
    r = [l for l in o.splitlines() if l.startswith('R ')]
    return k, name, seed, r[0] if r else '-'
with ThreadPoolExecutor(5) as ex:
    for k, name, seed, r in ex.map(one, jobs): print(k, len(S[k]), name, seed, r, flush=True)
