# M97 (+M10): add-2 / drop-3 moves, exactly. Candidates = values one op from the best set with >= MINC consumers,
# plus edges between candidates (w2 = w1 op c), so CP-SAT can add a 2-value chain that replaces >= 3 values.
import sys, os; sys.path.insert(0, 'tools/screen')
from common import *
from cse_inject import edge
from cpsat_recomb import solve
secs, K, minc = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]); ids = sys.argv[4:] or PILOT
for k in ids:
    p = P[k]; st = set(p['start']); lim = p['limit']
    U = set(st) | {v for *_, v in values(p, S[k])}; Ul = sorted(U)
    def consumers(vs, pool):
        cons = {}
        def add(w, e):
            if 0 < w <= lim and w not in U and w != e[3]: cons.setdefault(w, []).append(e)
        for v in vs:
            for c in pool:
                if c == v: continue
                add(v - c, edge('+', v - c, c, v)); add(v + c, ('-', v + c, c, v))
                if c > v: add(c - v, ('-', c, c - v, v))
                if c > 1 and v % c == 0: add(v // c, edge('*', v // c, c, v))
                if c > 1: add(v * c, ('/', v * c, c, v))
                if v > 1 and c % v == 0 and c // v > 1: add(c // v, ('/', c, c // v, v))
        return cons
    def producible(w):
        for a in Ul:
            if a < w and w - a in U: return True
            if w + a in U: return True
            if a > 1 and w % a == 0 and w // a in U: return True
            if a > 1 and w * a in U: return True
        return False
    cons = consumers([v for v in Ul if v not in st], Ul)
    rank = sorted((w for w, es in cons.items() if len({e[3] for e in es}) >= minc), key=lambda w: -len({e[3] for e in cons[w]}))
    C1 = [w for w in rank[:20 * K] if producible(w)][:K]; C1s = set(C1)
    # second level: w2 not in U, one op from U | C1 (with a C1 operand), consuming >= 1 existing value
    cons2 = consumers([v for v in Ul if v not in st], C1)
    C2 = [w for w, es in cons2.items() if w not in C1s and len({e[3] for e in es}) >= 2][:K]
    vals = sorted(set(C1) | set(C2))
    ops, info = solve(p, [S[k]], S[k], secs, os.cpu_count(), fit, rounds=3, extra=(vals, None))
    prog = info.pop('prog', None)
    print(k, FAM[k], 'best', len(S[k]), 'C1', len(C1), 'C2', len(C2), info, 'prog', len(prog) if prog else None, flush=True)
    if prog: write_submission(f'work/m97_{k}.csv', {k: prog}, [k])
