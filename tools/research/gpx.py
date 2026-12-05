# R17: exact recombination of diverse annealing states (partition-crossover idea, Whitley's GPX for TSP).
# triwalk (--dump) runs several seeds from the best program and emits distinct near-best VALUE SETS (cost <= best + s);
# CP-SAT (cpsat_recomb.solve) then picks the fewest values from their union that still derive every target.
# usage (WSL, needs ortools): python3 tools/research/gpx.py SEEDS SECS SLACK CPSAT_SECS id [id ...]
import sys, os, subprocess, random
sys.path[:0] = ['.', 'tools/research']
from cpsat_recomb import solve, load_puzzles, load_submission, check, write_submission, alloc, schedule
sys.path.insert(0, '.'); from train import encode

def states(p, prog, seeds, secs, slack, T=0.35):
    inp = encode(p['id'], p, prog)
    procs = [subprocess.Popen(['bin/triwalk_dump', '--time', str(secs), '--seed', str(s), '--T', str(T), '--reset', '30', '--dump', str(slack), '400'],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) for s in seeds]
    out = []
    for pr in procs:
        o, _ = pr.communicate(inp)
        for line in o.splitlines():
            if line.startswith('S '):
                f = line.split(); out.append((int(f[2]), [int(x) for x in f[3:]]))
    return out

if __name__ == '__main__':
    nseed, secs, slack, csecs = int(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4])
    NPAIR, PSECS = int(os.environ.get('NPAIR', 30)), csecs
    P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
    out = 'work/gpx_best.csv'; found = load_submission(out) if os.path.exists(out) else {}
    for k in sys.argv[5:]:
        p = P[k]; st = states(p, S[k], range(1, nseed + 1), secs, slack)
        bestset = None
        vals = set(); 
        for c, v in st: vals.update(v)
        from mcm_split import values
        base = set(v for *_, v in values(p, S[k]))
        def accept(ops, p=p):
            pr = alloc(p, ops)
            if pr and check(p, pr)[0]: return pr
            return schedule(p, {v: (op, a, b) for op, a, b, v in ops}, tries=300)
        cs = sorted(c for c, _ in st)
        # GPX: recombine the best with one parent at a time (small union -> CP-SAT proves optimality), most different parents first
        par = sorted(st, key=lambda cv: -len(set(cv[1]) ^ base))[:NPAIR]
        ops, info, tried, opt = None, {}, 0, 0
        for c, v in par:
            ops, info = solve(p, [S[k]], S[k], PSECS, os.cpu_count(), accept, rounds=3, extra=(sorted(set(v) - base), None))
            tried += 1; opt += info.get('status') == 'OPTIMAL'
            if info.get('prog'): break
        info['pairs'] = tried; info['optimal'] = opt
        prog = info.pop('prog', None); ok = check(p, prog)[0] if prog else False
        print(k, 'best', len(S[k]), 'states', len(st), 'costs', cs[:3], '..', cs[-1:] , 'new vals', len(vals - base), info,
              '-> program', len(prog) if prog else None, ok, flush=True)
        if ok and len(prog) < len(S[k]):
            found[k] = prog; full = {**S, **found}; write_submission(out, full, sorted(full)); print('GAIN', k, len(S[k]), '->', len(prog), flush=True)
