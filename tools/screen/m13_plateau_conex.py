# M13: cone exchange on plateau states. Every equal-cost value set the walk visits has other pools, so other cones.
import sys; sys.path.insert(0, 'tools/screen')
from common import *
secs = float(sys.argv[1]); ids = sys.argv[2:] or PILOT
for k in ids:
    p = P[k]; best = len(S[k])
    o = run(['bin/triwalk_dump', '--time', str(secs), '--seed', '7', '--T', '0.35', '--reset', '30', '--dump', '1', '60'], encode(k, p, S[k]))
    sts = [[int(x) for x in l.split()[3:]] for l in o.splitlines() if l.startswith('S ')]; cost = [int(l.split()[2]) for l in o.splitlines() if l.startswith('S ')]
    blocks = []
    for v in sts:
        ops = derive(p, v)
        if ops: prog, n = ssa(p, ops); blocks.append(encode(k, p, prog, regs=n))
    c = run(['bin/conex', '--maxk', '4'], ''.join(blocks))
    hits = [l for l in c.splitlines() if l.startswith('C ')]
    sav = {}   # per state block order: conex prints E after each block
    bi = 0; best_net = 99
    for l in c.splitlines():
        if l.startswith('C '): f = l.split(); sv = int(f[4]) - int(f[3]); sav[bi] = sav.get(bi, 0) + sv
        if l.startswith('E '): bi += 1
    net = [cost[i] - s for i, s in sav.items()] if blocks else []
    print(k, FAM[k], 'best', best, 'states', len(sts), 'closed', len(blocks), 'conex hits', len(hits), 'best net cost', min(net) if net else None, flush=True)
