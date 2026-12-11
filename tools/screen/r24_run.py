# R24: exact recombination (CP-SAT) over the union of different lineages.  R25: wj seeded with multi-lineage tapes.
import sys, pickle, subprocess; sys.path[:0] = ['.', 'tools/screen', 'tools/research']
from common import *
from train import wj_job, parse_wj
mode, secs = sys.argv[1], float(sys.argv[2]); pool = pickle.load(open('work/r24_pool.pkl', 'rb'))
def acc(p):
    def f(ops):
        pr = alloc(p, ops)
        if pr and check(p, pr)[0]: return pr
        return schedule(p, {v: (op, a, b) for op, a, b, v in ops}, tries=300)
    return f
for k, progs in pool.items():
    p = P[k]; b = len(S[k]); got = None
    if mode == 'A':
        import cpsat_recomb as C
        ops, info = C.solve(p, progs, S[k], secs, int(__import__("os").environ.get("W", 6)), acc(p), rounds=5); got = info.pop('prog', None)
        extra = (info.get('status'), info.get('obj'), info.get('bound'))
    else:
        from concurrent.futures import ThreadPoolExecutor
        def one(j):
            strat = ['anneal_seeded', 'incremental_seeded'][j % 2]
            t = '1\n' + wj_job(p, progs[:1] + progs[1 + j % (len(progs) - 1):][:4], 1000, 1000 + j)
            o = subprocess.run(['bin/wj_' + strat], input=t, capture_output=True, text=True, timeout=secs * 3).stdout
            return [pr for pid, pr in parse_wj(o, k) if check(p, pr)[0]]
        with ThreadPoolExecutor(6) as ex: rs = [pr for r in ex.map(one, range(6)) for pr in r]
        got = min(rs, key=len) if rs else None; extra = len(rs)
    n = len(got) if got and check(p, got)[0] else None
    if n and n < b: write_submission(f'work/r24{mode}_{k}.csv', {k: got}, [k])
    print(mode, k, 'best', b, 'lineages', len(progs) - 1, '->', n, extra, 'GAIN' if n and n < b else '', flush=True)
