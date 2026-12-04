# Pilot: do the factorizations t - c = X*Y of different targets share factors X (mid-size)?
import sys, collections
sys.path.insert(0, '.'); sys.path.insert(0, 'tools/research')
from sympy import divisors
from elf.sim import load_puzzles, load_submission
from mcm_split import values
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
for k in sys.argv[1:]:
    p = P[k]; V = values(p, S[k]); T = sorted(set(p['targets']))
    C = sorted({v for *_, v in V if v < 2**20} | set(p['start']))
    owner = collections.defaultdict(set)
    for ti, t in enumerate(T):
        for c in C:
            for n in (t - c, t + c):
                if n <= 1: continue
                for x in divisors(n):
                    if 2**12 <= x <= 2**38: owner[x].add(ti)
    shared = {x: s for x, s in owner.items() if len(s) >= 2}
    big = [x for x in shared if x >= 2**16]
    print(k, 'targets', len(T), 'C', len(C), 'mid divisors', len(owner), 'shared by >=2 targets', len(shared), 'of them >=2^16', len(big),
          'max share', max((len(s) for s in shared.values()), default=0), flush=True)
