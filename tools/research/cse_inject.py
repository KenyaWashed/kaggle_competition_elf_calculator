# R15: common-subexpression injection into exact recombination (Paar / Boyar-Peralta style).
# Pure recombination (cpsat_recomb.py) can only re-pick values that some known program already computes. Here we add
# NEW values w (not in any known program) that could serve >= 2 existing values at once (v = w op c, c in the union)
# and are themselves one op away from the union; CP-SAT then decides whether one new shared value replaces several.
# usage: python cse_inject.py SECS WORKERS K id [id ...]     (writes improvements to work/cse_best.csv)
import sys, os, pickle
sys.path.insert(0, '.'); sys.path.insert(0, 'tools/research')
from cpsat_recomb import solve, load_puzzles, load_submission, check, write_submission, alloc, schedule
from mcm_split import values


def edge(op, a, b, r):
    """canonical edge in the convention of edges_of (+,* ordered a <= b)."""
    if op in '+*' and b < a: a, b = b, a
    return (op, a, b, r)


def candidates(p, progs, K):
    st = set(p['start']); lim = p['limit']
    U = set(st)
    for prog in progs: U.update(v for *_, v in values(p, prog))
    Ul = sorted(U); NS = [v for v in Ul if v not in st]
    cons = {}
    def add(w, e):
        if 0 < w <= lim and w not in U and w != e[3]: cons.setdefault(w, []).append(e)
    for v in NS:
        for c in Ul:
            if c == v: continue
            add(v - c, edge('+', v - c, c, v))
            add(v + c, ('-', v + c, c, v))
            if c > v: add(c - v, ('-', c, c - v, v))
            if c > 1 and v % c == 0: add(v // c, edge('*', v // c, c, v))
            if c > 1: add(v * c, ('/', v * c, c, v))
            if v > 1 and c % v == 0 and c // v > 1: add(c // v, ('/', c, c // v, v))
    ranked = sorted((w for w, es in cons.items() if len({e[3] for e in es}) >= 2),
                    key=lambda w: -len({e[3] for e in cons[w]}))
    vals, E = [], []
    for w in ranked:
        prod = []
        for a in Ul:
            if a < w and w - a in U and a <= w - a: prod.append(('+', a, w - a, w))
            if w + a in U and w + a <= lim: prod.append(('-', w + a, a, w))
            if a > 1 and w % a == 0 and w // a in U and a <= w // a and w // a > 1: prod.append(('*', a, w // a, w))
            if a > 1 and w * a in U: prod.append(('/', w * a, a, w))
        if not prod: continue
        vals.append(w); E += prod + cons[w]
        if len(vals) >= K: break
    return vals, E, len(ranked)


if __name__ == '__main__':
    secs, workers, K = float(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
    P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
    alts = pickle.load(open('work/alts.pkl', 'rb'))
    out = 'work/cse_best.csv'; found = load_submission(out) if os.path.exists(out) else {}
    for k in sys.argv[4:]:
        progs = [S[k]] + [q for q in alts.get(k, []) if q != S[k]]
        vals, E, nc = candidates(P[k], progs, K)
        def accept(ops, p=P[k]):
            pr = alloc(p, ops)
            if pr and check(p, pr)[0]: return pr
            return schedule(p, {v: (op, a, b) for op, a, b, v in ops}, tries=300)
        ops, info = solve(P[k], progs, S[k], secs, workers, accept, rounds=5, extra=(vals, E))
        prog = info.pop('prog', None)
        ok = check(P[k], prog)[0] if prog else False
        new = len(set(v for *_, v in ops) & set(vals)) if ops else 0
        print(k, 'best', len(S[k]), 'shared-cands', nc, 'injected', len(vals), 'edges+', len(E), info,
              'new used', new, '-> program', len(prog) if prog else None, ok, flush=True)
        if ok and len(prog) < len(S[k]):
            found[k] = prog; full = {**S, **found}
            write_submission(out, full, sorted(full)); print('GAIN', k, len(S[k]), '->', len(prog), flush=True)
