# Stage 3, M36: one-hour triwalk runs (does raw compute still pay on polished puzzles?)
import sys; sys.path.insert(0, 'tools/screen')
from common import *
from concurrent.futures import ThreadPoolExecutor
ids = sys.argv[2:]; secs = sys.argv[1]
def one(k):
    pr = parseR(run(['bin/triwalk', '--time', secs, '--seed', '77'], encode(k, P[k], S[k])))
    ok = pr and check(P[k], pr)[0] and len(pr) < len(S[k])
    if ok: write_submission(f'work/s3long_{k}.csv', {k: pr}, [k])
    return k, len(S[k]), len(pr) if ok else '-'
with ThreadPoolExecutor(len(ids)) as ex:
    for r in ex.map(one, ids): print(*r, flush=True)
