# Exact recombination: union of all values of every known program of a puzzle; every derivation a op b = v inside the
# union is an edge; MILP picks the smallest value subset that derives all targets (MTZ order constraints: no cycles).
# usage: python milp_recomb.py SECS id [id ...]
import sys, pickle, time
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix
sys.path.insert(0, '.'); sys.path.insert(0, 'tools/research')
from elf.sim import load_puzzles, load_submission, check
from mcm_split import values
from mcm_pilot import alloc


def solve_ranked(p, progs, secs, backbone):
    st = set(p['start']); lim = p['limit']; T = set(p['targets']) - st
    rank = {}
    order_lists = [backbone] + [q for q in progs if q is not backbone]
    for pi, prog in enumerate(order_lists):
        vs = [v for *_, v in values(p, prog)]; n = max(1, len(vs))
        for j, v in enumerate(vs):
            if v in st: continue
            r = j / n if pi else j / n - 1e-9
            if pi == 0: rank.setdefault(v, r)
            elif v not in rank: rank[v] = r + 1e-6 * pi
    NS = sorted(rank, key=rank.get); xi = {v: i for i, v in enumerate(NS)}
    def rk(v): return -1 if v in st else rank[v]
    U = list(st) + NS; edges = []
    for a in U:
        for b in U:
            for op in '+-*/':
                if op in '+*' and b < a: continue
                if op == '+': r = a + b
                elif op == '-': r = a - b if a > b else 0
                elif op == '*': r = a * b
                else: r = a // b if b > 1 and a % b == 0 else 0
                if r <= 0 or r > lim or r not in xi or r == a or r == b: continue
                if rk(a) < rank[r] and rk(b) < rank[r]: edges.append((op, a, b, r))
    nx, ne = len(NS), len(edges); nv = nx + ne
    rows, cols, vals, lo, hi = [], [], [], [], []
    def row(entries, l, h):
        r = len(lo)
        for c_, v in entries: rows.append(r); cols.append(c_); vals.append(v)
        lo.append(l); hi.append(h)
    into = [[] for _ in range(nx)]
    for e, (op, a, b, r) in enumerate(edges): into[xi[r]].append(e)
    for i in range(nx): row([(nx + e, 1) for e in into[i]] + [(i, -1)], 0, np.inf)
    for e, (op, a, b, r) in enumerate(edges):
        for s_ in {a, b}:
            if s_ in xi: row([(nx + e, 1), (xi[s_], -1)], -np.inf, 0)
    A = coo_matrix((vals, (rows, cols)), shape=(len(lo), nv)).tocsr()
    c = np.zeros(nv); c[:nx] = 1
    lb = np.zeros(nv); ub = np.ones(nv)
    for t in T: lb[xi[t]] = 1
    t0 = time.time()
    res = milp(c, constraints=LinearConstraint(A, lo, hi), integrality=np.ones(nv), bounds=Bounds(lb, ub), options=dict(time_limit=secs, disp=False))
    info = dict(U=len(U), edges=ne, t=round(time.time() - t0), msg=res.message[:30])
    if res.x is None: return None, info
    x = res.x; use = {}
    for e, (op, a, b, r) in enumerate(edges):
        if x[nx + e] > 0.5: use.setdefault(r, (op, a, b))
    ops = [(use[v][0], use[v][1], use[v][2], v) for v in NS if x[xi[v]] > 0.5]
    info['obj'] = len(ops); return ops, info


def solve(p, progs, secs, best_len):
    st = set(p['start']); lim = p['limit']; T = set(p['targets']) - st
    U = set(st)
    for prog in progs: U.update(v for *_, v in values(p, prog))
    U = sorted(U); NS = [v for v in U if v not in st]; xi = {v: i for i, v in enumerate(NS)}
    edges = []
    Ul = U
    for a in Ul:
        for b in Ul:
            for op in '+-*/':
                if op in '+*' and b < a: continue
                if op == '+': r = a + b
                elif op == '-': r = a - b if a > b else 0
                elif op == '*': r = a * b
                else: r = a // b if b > 1 and a % b == 0 else 0
                if r <= 0 or r > lim or r not in xi or r == a or r == b: continue
                edges.append((op, a, b, r))
    nx, ne = len(NS), len(edges); nv = nx + ne
    rows, cols, vals, lo, hi = [], [], [], [], []
    def row(entries, l, h):
        r = len(lo)
        for c, v in entries: rows.append(r); cols.append(c); vals.append(v)
        lo.append(l); hi.append(h)
    into = [[] for _ in range(nx)]
    for e, (op, a, b, r) in enumerate(edges): into[xi[r]].append(e)
    for i in range(nx): row([(nx + e, 1) for e in into[i]] + [(i, -1)], 0, np.inf)
    for e, (op, a, b, r) in enumerate(edges):
        for s_ in {a, b}:
            if s_ in xi: row([(nx + e, 1), (xi[s_], -1)], -np.inf, 0)
        row([(nx + e, 1), (xi[r], -1)], -np.inf, 0)
    c = np.zeros(nv); c[:nx] = 1; c[nx:] = 1e-4
    lb = np.zeros(nv); ub = np.ones(nv)
    for t in T: lb[xi[t]] = 1
    integ = np.ones(nv); t0 = time.time(); info = dict(U=len(U), edges=ne, cuts=0)
    while True:
        A = coo_matrix((vals, (rows, cols)), shape=(len(lo), nv)).tocsr()
        res = milp(c, constraints=LinearConstraint(A, lo, hi), integrality=integ, bounds=Bounds(lb, ub),
                   options=dict(time_limit=max(5, secs - (time.time() - t0)), disp=False))
        if res.x is None or time.time() - t0 > secs: info['status'] = res.message[:40]; return None, info
        x = res.x; use = {}
        for e, (op, a, b, r) in enumerate(edges):
            if x[nx + e] > 0.5: use.setdefault(r, []).append(e)
        # pick one derivation per value, find a cycle among chosen values
        chosen = [NS[i] for i in range(nx) if x[i] > 0.5]
        dep = {v: [s_ for s_ in (edges[use[v][0]][1], edges[use[v][0]][2]) if s_ in xi] for v in chosen}
        color, cyc = {}, None
        def dfs(v, path):
            nonlocal cyc
            color[v] = 1; path.append(v)
            for w in dep.get(v, []):
                if cyc: return
                if color.get(w) == 1: cyc = path[path.index(w):]; return
                if not color.get(w): dfs(w, path)
            path.pop(); color[v] = 2
        sys.setrecursionlimit(10000)
        for v in chosen:
            if not color.get(v) and not cyc: dfs(v, [])
        if not cyc:
            info.update(obj=len(chosen), t=round(time.time() - t0))
            order, seen = [], set()
            def topo(v):
                if v in seen or v not in xi: return
                seen.add(v)
                for w in dep[v]: topo(w)
                order.append(v)
            for v in chosen: topo(v)
            ops = [(edges[use[v][0]][0], edges[use[v][0]][1], edges[use[v][0]][2], v) for v in order]
            break
        # cut: the cycle's chosen edges cannot all be used together
        ce = [use[v][0] for v in cyc]
        row([(nx + e, 1) for e in ce], -np.inf, len(ce) - 1); info['cuts'] += 1
    return ops, info


if __name__ == '__main__':
    secs = float(sys.argv[1]); P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
    alts = pickle.load(open('work/alts.pkl', 'rb'))
    for k in sys.argv[2:]:
        progs = [S[k]] + [q for q in alts.get(k, []) if q != S[k]]
        best = None
        for bi, bb in enumerate(progs[:6]):
            ops, info = solve_ranked(P[k], progs, secs, bb)
            prog = alloc(P[k], ops) if ops else None
            ok = check(P[k], prog)[0] if prog else False
            print(k, 'backbone', bi, 'len', len(bb), info, '-> program', len(prog) if prog else None, ok, flush=True)
            if ok and (best is None or len(prog) < len(best)): best = prog
        print(k, 'programs', len(progs), 'best', len(S[k]), 'milp best', len(best) if best else None, flush=True)
