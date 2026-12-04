# Exclusive cone size (target included) of every target; list puzzles with cones >= 6.
import sys, collections
sys.path.insert(0, '.'); sys.path.insert(0, 'tools/research')
from elf.sim import load_puzzles, load_submission
from mcm_split import values
P = load_puzzles('data/puzzles.csv'); S = load_submission(sys.argv[1] if len(sys.argv) > 1 else 'work/best.csv')
hist = collections.Counter(); per = collections.Counter()
for k, p in P.items():
    V = values(p, S[k]); st = set(p['start']); der = {}
    for op, a, b, v in V:
        if v not in der and v not in st: der[v] = (a, b)
    T = [t for t in set(p['targets']) if t not in st]
    owner = collections.defaultdict(set)
    for t in T:
        stack, seen = [t], set()
        while stack:
            x = stack.pop()
            if x in seen or x in st: continue
            seen.add(x); owner[x].add(t); stack += list(der[x])
    cone = collections.Counter(next(iter(o)) for x, o in owner.items() if len(o) == 1)
    for t in T:
        c = cone[t]; hist[c] += 1
        if c >= 6: per[k] += c - 5
print(sorted(hist.items())); print('puzzles with cones >= 6:', len(per), 'sum(cone-5)', sum(per.values())); print(per.most_common(12))
