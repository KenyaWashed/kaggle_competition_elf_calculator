# R18: shared multiplier by simultaneous Diophantine approximation. Two targets share M when
# t_i = q_i*M + r_i, t_j = q_j*M + r_j with q_i, q_j cheap (program values) and r_i, r_j < 2^RB (cheap layer range).
# Exists iff |t_j*q_i - t_i*q_j| is small; count such (target pair, q pair) and the expected count.
import sys, math, itertools; sys.path.insert(0, 'tools/screen')
from common import *
RB = int(sys.argv[1])
for k in sys.argv[2:]:
    p = P[k]; st = set(p['start']); T = sorted(set(p['targets']) - st)
    V = sorted({v for *_, v in values(p, S[k])} | st); Q = [v for v in V if 2 <= v < 2 ** 32 and v not in T]
    hits = 0; tried = 0; ex = 0.0
    for ti, tj in itertools.combinations(T, 2):
        for qi in Q:
            M = ti // qi
            if M < 2 ** RB: continue
            for qj in Q:
                tried += 1
                d = abs(tj * qi - ti * qj)          # = |qi*r_j - qj*r_i| for a common M
                if d < qi * 2 ** RB: hits += 1
                ex += min(1.0, 2 * qi * 2 ** RB / max(1, tj * qi))   # chance for random targets
    print(k, FAM[k], 'targets', len(T), 'q values', len(Q), 'pairs tried', tried, 'hits', hits, 'expected %.2f' % ex, flush=True)
