# R26: shared-pool Horner / mixed-radix constructor bound. Each target t = (..((x0*x1 ± y1)*x2 ± y2)..), x,y from a
# shared pool of m values (built once, >= m ops). Optimistic count: a 2-op step adds at most log2(2 m^2) bits.
# usage: python3 tools/screen/r26_horner.py id [id ...]
import sys, math; sys.path.insert(0, '.')
from elf.sim import load_puzzles, load_submission
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
for k in sys.argv[1:]:
    p = P[k]; T = [t for t in p['targets'] if t not in p['start']]
    best = None
    for m in range(4, 400):
        lb = math.log2(m); step = math.log2(2) + 2 * lb
        cost = m - len(p['start']) + sum(2 * max(0, math.ceil((t.bit_length() - 2 * lb) / step)) + 1 for t in T)
        if best is None or cost < best[0]: best = (cost, m)
    print(k, 'best', len(S[k]), 'horner optimistic', best)
