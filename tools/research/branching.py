# Pilot: targets as a graph; edge i->j = exact ops to derive t_j from t_i with a small pool B (cost 0, already paid),
# root edges = cost from B alone. Minimum spanning arborescence (Edmonds) -> total = |B ops| + branching cost.
import sys, csv, time, itertools
import networkx as nx
sys.path.insert(0, '.'); sys.path.insert(0, 'tools/research')
from elf.sim import load_puzzles, load_submission
from mcm_split import values
from factor_cost import ops, inv
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
fam = {r['id']: r['fam'] for r in csv.DictReader(open('external/santa_pub/ds_tri/families.csv'))}
bits = int(sys.argv[1])
for k in sys.argv[2:]:
    t0 = time.time(); p = P[k]; lim = p['limit']; V = values(p, S[k]); T = sorted(set(p['targets']) - set(p['start']))
    B = sorted({v for *_, v in V if v < 2**bits and v not in T} | set(p['start'])); Bs = set(B)
    C1 = set()
    for a in B:
        for b in B: C1.update(ops(a, b, lim))
    C1 -= Bs
    C2 = set()
    for a in B:
        for b in C1: C2.update(ops(a, b, lim))
    C2 -= C1 | Bs
    def lvl(v): return 0 if v in Bs else 1 if v in C1 else 2 if v in C2 else 9
    def rootcost(t):
        c = lvl(t)
        if c < 9: return max(c, 1)
        for x in B:
            if any(y in C2 for y in inv(t, x, lim)): return 3
        for x in C1:
            if any(y in C1 for y in inv(t, x, lim)): return 3
        return 6
    def edge(a, t):   # ops to make t from value a (a already built) and the pool
        best = 9
        for y in inv(t, a, lim): best = min(best, 1 + lvl(y))
        if best <= 2: return best
        for b in B:
            for z in ops(a, b, lim):
                for y in inv(t, z, lim): best = min(best, 2 + lvl(y))
        return best
    G = nx.DiGraph(); R = 'root'
    for j, t in enumerate(T): G.add_edge(R, j, weight=rootcost(t))
    for i, j in itertools.permutations(range(len(T)), 2):
        w = edge(T[i], T[j])
        if w < 6: G.add_edge(i, j, weight=w)
    A = nx.minimum_spanning_arborescence(G, attr='weight')
    tot = sum(d['weight'] for *_, d in A.edges(data=True))
    nB = sum(1 for v in B if v not in p['start'])
    print(k, fam[k], 'best', len(S[k]), 'targets', len(T), '| B', nB, '+ branching', tot, '=', nB + tot,
          '| root edges', sum(1 for u, v in A.edges() if u == R), f'{time.time()-t0:.0f}s', flush=True)
