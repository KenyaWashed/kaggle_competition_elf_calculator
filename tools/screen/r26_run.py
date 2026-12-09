# R26: anneal other public lineages (not the best) with triwalk.  R27: anneal with 64 registers, then fit to 48.
import sys, pickle; sys.path[:0] = ['.', 'tools/screen', 'tools/research']
from common import *
from concurrent.futures import ThreadPoolExecutor
mode, secs = sys.argv[1], sys.argv[2]; pool = pickle.load(open('work/r24_pool.pkl', 'rb'))
def tw(k, prog, seed, regs=None):
    pr = parseR(run(['bin/triwalk', '--time', secs, '--seed', str(seed)], encode(k, P[k], prog, regs)))
    if not pr: return None
    if regs and not check(P[k], pr)[0]:
        reg = [None] * regs; vs = []
        for i, v in enumerate(P[k]['start']): reg[i] = v
        for op, i, j, d in pr:
            a, b = reg[i], reg[j]; reg[d] = a + b if op == '+' else a - b if op == '-' else a * b if op == '*' else a // b; vs.append(reg[d])
        ops = derive(P[k], vs)
        pr = fit(P[k], ops) if ops else None
    return pr if pr and check(P[k], pr)[0] else None
for k, progs in pool.items():
    jobs = [(q, 1 + i) for i, q in enumerate(progs[1:])] if mode == 'A' else [(S[k], i) for i in range(1, 7)]
    with ThreadPoolExecutor(6) as ex: rs = list(ex.map(lambda j: tw(k, j[0], j[1], None if mode == 'A' else 64), jobs))
    ls = [len(r) if r else None for r in rs]; b = len(S[k]); g = min((r for r in rs if r), key=len, default=None)
    if g and len(g) < b: write_submission(f'work/r26{mode}_{k}.csv', {k: g}, [k])
    print(mode, k, 'best', b, ls, 'GAIN' if g and len(g) < b else '', flush=True)
