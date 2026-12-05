# Exact recombination with OR-Tools CP-SAT, no fixed order: union of the values of every known program of a puzzle
# (+ optional extra candidate values), every derivation a op b = r inside the union is an edge.
# x_v: value kept; y_e: edge used; o_v: position. y_e => x_a, x_b, o_r > o_a, o_r > o_b; x_v => OR(y_e into v);
# targets kept; minimize sum x. Hint = the current best program. Shorter results are re-scheduled and verified.
# usage: python cpsat_recomb.py SECS WORKERS id [id ...]   (writes improvements to work/cpsat_best.csv)
import sys, pickle, time, os
import types; _pd = types.ModuleType('pandas'); _pd.Index = type('Index', (), {}); _pd.Series = type('Series', (), {}); _pd.DataFrame = type('DataFrame', (), {}); sys.modules.setdefault('pandas', _pd)   # ortools imports pandas; Anaconda's pandas breaks on numpy 2
from ortools.sat.python import cp_model
sys.path.insert(0, '.'); sys.path.insert(0, 'tools/research')
from elf.sim import load_puzzles, load_submission, check, write_submission
from mcm_split import values
from mcm_pilot import alloc
from regsched import schedule


def edges_of(U, st, lim, xi):
    E = []
    for a in U:
        for b in U:
            for op in '+-*/':
                if op in '+*' and b < a: continue
                if op == '+': r = a + b
                elif op == '-': r = a - b if a > b else 0
                elif op == '*': r = a * b
                else: r = a // b if b > 1 and a % b == 0 else 0
                if r <= 0 or r > lim or r not in xi or r == a or r == b: continue
                E.append((op, a, b, r))
    return E


REGS = os.environ.get('CPSAT_REGS') == '1'


def solve(p, progs, best, secs, workers, accept=None, rounds=15, extra=None):
    st = set(p['start']); lim = p['limit']; T = set(p['targets']) - st
    U = set(st)
    for prog in progs: U.update(v for *_, v in values(p, prog))
    base = sorted(U)
    if extra: U.update(extra[0])   # extra = (new values, their edges (op, a, b, r)); edges None: all edges inside U
    if extra and extra[1] is None: base = sorted(U); extra = (extra[0], [])
    NS = sorted(U - st); xi = {v: i for i, v in enumerate(NS)}
    E = edges_of(base, st, lim, xi) + (list(extra[1]) if extra else [])
    m = cp_model.CpModel(); n = len(NS)
    x = [m.NewBoolVar('') for _ in NS]; o = [m.NewIntVar(1, n, '') for _ in NS]
    y = [m.NewBoolVar('') for _ in E]
    into = [[] for _ in NS]
    for e, (op, a, b, r) in enumerate(E):
        into[xi[r]].append(y[e])
        for s in {a, b}:
            if s in xi:
                m.AddImplication(y[e], x[xi[s]])
                m.Add(o[xi[r]] > o[xi[s]]).OnlyEnforceIf(y[e])
        m.AddImplication(y[e], x[xi[r]])
    for i in range(n): m.AddBoolOr(into[i] + [x[i].Not()])
    for t in T: m.Add(x[xi[t]] == 1)
    if REGS:
        # live interval of a kept value: [o_v, end_v), end_v >= o_r for every used edge reading v; at most R at once
        m.AddAllDifferent(o)
        end = [m.NewIntVar(2, n + 1, '') for _ in NS]
        sl = sorted(st); sid = {s: j for j, s in enumerate(sl)}
        send = [m.NewIntVar(0, n + 1, '') for _ in sl]
        for i in range(n): m.Add(end[i] >= o[i] + 1)
        for e, (op, a, b, r) in enumerate(E):
            for s in {a, b}:
                if s in xi: m.Add(end[xi[s]] >= o[xi[r]]).OnlyEnforceIf(y[e])
                else: m.Add(send[sid[s]] >= o[xi[r]]).OnlyEnforceIf(y[e])
        ivs = []
        for i in range(n):
            size = m.NewIntVar(1, n + 1, ''); m.Add(size == end[i] - o[i])
            ivs.append(m.NewOptionalIntervalVar(o[i], size, end[i], x[i], ''))
        for j in range(len(sl)):
            ivs.append(m.NewIntervalVar(0, send[j], send[j], ''))
        m.AddCumulative(ivs, [1] * len(ivs), p['registers'])
    m.Minimize(sum(x))
    # hint: the best program (kept values at their positions, the others after them)
    bv = [v for *_, v in values(p, best)]; pos = {}
    for j, v in enumerate(bv):
        if v not in st and v not in pos: pos[v] = len(pos) + 1
    nxt = len(pos)
    for i, v in enumerate(NS):
        if v not in pos: nxt += 1; pos[v] = nxt
        m.AddHint(x[i], 1 if pos[v] <= len(set(bv) - st) else 0); m.AddHint(o[i], pos[v])
    der = {}
    for op, a, b, v in values(p, best): der.setdefault(v, (op, a, b))
    for e, (op, a, b, r) in enumerate(E): m.AddHint(y[e], 1 if der.get(r) == (op, a, b) or (op in '+*' and der.get(r) == (op, b, a)) else 0)
    sv = cp_model.CpSolver(); sv.parameters.max_time_in_seconds = secs; sv.parameters.num_workers = workers
    info = dict(U=len(U), edges=len(E), rounds=0)
    for rnd in range(rounds):
        stt = sv.Solve(m); info.update(status=sv.StatusName(stt), bound=sv.BestObjectiveBound(), t=round(sv.WallTime()), rounds=rnd + 1)
        if stt not in (cp_model.OPTIMAL, cp_model.FEASIBLE): return None, info
        info['obj'] = sv.ObjectiveValue()
        keep = [v for i, v in enumerate(NS) if sv.Value(x[i])]
        use = {}
        for e, (op, a, b, r) in enumerate(E):
            if sv.Value(y[e]) and r not in use: use[r] = (op, a, b)
        keep.sort(key=lambda v: sv.Value(o[xi[v]]))
        ops = [(use[v][0], use[v][1], use[v][2], v) for v in keep]
        if accept is None or len(ops) >= len(best): return ops, info
        prog = accept(ops)
        if prog: info['prog'] = prog; return ops, info
        m.AddBoolOr([x[xi[v]].Not() for v in keep])   # no-good: this value set does not fit the registers
        m.ClearHints()
    return None, info

if __name__ == '__main__':
    secs, workers = float(sys.argv[1]), int(sys.argv[2])
    P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
    alts = pickle.load(open('work/alts.pkl', 'rb'))
    out = 'work/cpsat_best.csv'; found = load_submission(out) if os.path.exists(out) else {}
    for k in sys.argv[3:]:
        progs = [S[k]] + [q for q in alts.get(k, []) if q != S[k]]
        def accept(ops, p=P[k]):
            pr = alloc(p, ops)
            if pr and check(p, pr)[0]: return pr
            return schedule(p, {v: (op, a, b) for op, a, b, v in ops}, tries=300)
        ops, info = solve(P[k], progs, S[k], secs, workers, accept)
        prog = info.pop('prog', None)
        if prog is None and ops: prog = alloc(P[k], ops)
        ok = check(P[k], prog)[0] if prog else False
        print(k, 'programs', len(progs), 'best', len(S[k]), info, '-> program', len(prog) if prog else None, ok, flush=True)
        if ok and len(prog) < len(S[k]):
            found[k] = prog
            ids = sorted(set(found) | set(S)); full = {**S, **found}
            write_submission(out, full, ids)
            print('GAIN', k, len(S[k]), '->', len(prog), flush=True)
