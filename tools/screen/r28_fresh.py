# R28: polish freshly harvested lineages (puzzles whose best changed since OLD) with triwalk (A) or wj strategies (B).
import sys, subprocess; sys.path[:0] = ['.', 'tools/screen']
from common import *
from elf.sim import load_submission
from train import wj_job, parse_wj
from concurrent.futures import ThreadPoolExecutor
mode, secs, old, n = sys.argv[1], float(sys.argv[2]), load_submission(sys.argv[3]), int(sys.argv[4])
ids = sorted((k for k in P if len(old[k]) > len(S[k])), key=lambda k: len(S[k]) - len(old[k]))[:n]
WJ = ['anneal', 'anneal_seeded', 'incremental_seeded', 'compact_rotate']
def one(k, j):
    if mode == 'A':
        pr = parseR(run(['bin/triwalk', '--time', str(secs), '--seed', str(j + 11)], encode(k, P[k], S[k])))
        return pr if pr and check(P[k], pr)[0] else None
    o = subprocess.run(['bin/wj_' + WJ[j % 4]], input='1\n' + wj_job(P[k], [S[k]], 1000, 50 + j), capture_output=True, text=True, timeout=secs * 4).stdout
    rs = [pr for pid, pr in parse_wj(o, k) if check(P[k], pr)[0]]
    return min(rs, key=len) if rs else None
for k in ids:
    with ThreadPoolExecutor(6) as ex: rs = list(ex.map(lambda j: one(k, j), range(6)))
    b = len(S[k]); g = min((r for r in rs if r), key=len, default=None)
    if g and len(g) < b: write_submission(f'work/r28{mode}_{k}.csv', {k: g}, [k])
    print(mode, k, FAM.get(k), 'old', len(old[k]), 'best', b, [len(r) if r else None for r in rs], 'GAIN' if g and len(g) < b else '', flush=True)
