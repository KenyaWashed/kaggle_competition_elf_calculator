# R24: from-scratch lineage (seqsyn) followed by chained triwalk legs; does annealing close the gap to the best?
import sys; sys.path.insert(0, 'tools/screen')
from common import *
from concurrent.futures import ThreadPoolExecutor
ids = sys.argv[1].split(','); legs = int(sys.argv[2]); secs = sys.argv[3]
def one(j):
    k, sd = j; p = P[k]
    pr = parseR(run(['bin/seqsyn', '--time', '20', '--seed', str(sd)], encode(k, p, [])))
    if not pr or not check(p, pr)[0]: return k, sd, None, []
    hist = [len(pr)]
    for L in range(legs):
        q = parseR(run(['bin/triwalk', '--time', secs, '--seed', str(sd * 100 + L)], encode(k, p, pr)))
        if q and check(p, q)[0] and len(q) < len(pr): pr = q
        hist.append(len(pr))
    return k, sd, len(pr), hist
with ThreadPoolExecutor(6) as ex:
    for k, sd, n, h in ex.map(one, [(k, sd) for k in ids for sd in (1, 2, 3)]):
        print(k, 'seed', sd, 'best', len(S[k]), 'scratch->anneal', h, flush=True)
