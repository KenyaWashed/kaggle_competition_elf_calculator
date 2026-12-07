# R23 benchmark: recovery from older (longer) programs, triwalk best-of-K proposal vs plain (K=1).
import sys; sys.path.insert(0, 'tools/screen')
from common import *
from elf.sim import load_submission
from concurrent.futures import ThreadPoolExecutor
old = load_submission(sys.argv[1]); secs = sys.argv[2]; ks = [int(x) for x in sys.argv[3].split(',')]; n = int(sys.argv[4])
ids = sorted((k for k in P if k in old and len(old[k]) - len(S[k]) >= 2), key=lambda k: len(S[k]) - len(old[k]))[:n]
jobs = [(k, K, sd) for k in ids for K in ks for sd in (1, 2, 3)]
def one(j):
    k, K, sd = j
    pr = parseR(run(['bin/triwalk_bk', '--time', secs, '--seed', str(sd), '--bestk', str(K)], encode(k, P[k], old[k])))
    return k, K, len(pr) if pr and check(P[k], pr)[0] else len(old[k])
with ThreadPoolExecutor(12) as ex: res = list(ex.map(one, jobs))
for k in ids: print(k, 'old', len(old[k]), 'best', len(S[k]), {K: [r[2] for r in res if r[0] == k and r[1] == K] for K in ks}, flush=True)
for K in ks: print('K', K, 'sum', sum(r[2] for r in res if r[1] == K))
