# Pilot: rebuild the constant set K of each program with the Hcub-style engine, keep the target layer, compare.
import sys, subprocess, json
sys.path.insert(0, '.'); sys.path.insert(0, 'external/scratch_scripts')
from elf.sim import load_puzzles, load_submission, check
from mcm_split import split
def alloc(p, ops):
    """ops: (op, a, b, v) value-level in order -> register program or None."""
    start = p['start']; loc = {v: i for i, v in enumerate(start)}
    last = {}
    for k, (op, a, b, v) in enumerate(ops): last[a] = k; last[b] = k
    T = set(p['targets'])
    free = [r for r in range(p['registers'] - 1, len(start) - 1, -1)]
    for i, v in enumerate(start):
        if v not in last: free.append(i)
    prog, have = [], set(start)
    for k, (op, a, b, v) in enumerate(ops):
        if v in have: continue
        ra, rb = loc[a], loc[b]
        for x in {a, b}:
            if last.get(x) == k: free.append(loc[x])
        if not free: return None
        free.sort(reverse=True); d = free.pop()
        prog.append([op, ra, rb, d]); loc[v] = d; have.add(v)
        if last.get(v, -1) <= k: free.append(d)
    return prog
if __name__ == '__main__':
    secs = sys.argv[1]
    P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
    tot = 0
    for k in sys.argv[2:]:
        p = P[k]; K, layer, kcost = split(p, S[k])
        inp = f"{k} {p['limit']} {len(p['start'])} {' '.join(map(str, p['start']))} {len(K)} {' '.join(map(str, sorted(K)))}\n"
        r = subprocess.run(['bin/mcm', '--time', secs, '--sample', '8'], input=inp, capture_output=True, text=True)
        lines = r.stdout.split('\n')
        if not lines[0].startswith('M'): print(k, 'no result', r.stderr[-200:]); continue
        n = int(lines[0].split()[2]); steps = []
        for ln in lines[1:1 + n]:
            op, a, b, v = ln.split(); steps.append((op, int(a), int(b), int(v)))
        prog = alloc(p, steps + list(layer))
        ok = check(p, prog) if prog else (False, 'regs')
        print(k, 'K', len(K), 'cost(K) now', kcost, 'mcm', n, '| program', len(prog) if prog else None, 'best', len(S[k]), ok, r.stderr.strip(), flush=True)
