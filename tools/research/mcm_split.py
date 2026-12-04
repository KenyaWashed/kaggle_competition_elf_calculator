# Split a program into the target layer (target ops + products feeding only target ops) and the constant set K.
import sys, csv
sys.path.insert(0, '.')
from elf.sim import load_puzzles, load_submission
def values(p, prog):
    reg = [None]*48
    for i, v in enumerate(p['start']): reg[i] = v
    out = []
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a+b if op == '+' else a-b if op == '-' else a*b if op == '*' else a//b
        out.append((op, a, b, v)); reg[d] = v
    return out
def split(p, prog):
    V = values(p, prog); T = set(p['targets']) - set(p['start'])
    first = {}
    for k, (op, a, b, v) in enumerate(V): first.setdefault(v, k)
    users = {}
    for k, (op, a, b, v) in enumerate(V):
        if first[v] != k: continue
        for x in {a, b}: users.setdefault(x, set()).add(v)
    layer = {v for v in T}
    for v in T:   # products / values feeding only targets
        op, a, b, _ = V[first[v]]
        for x in (a, b):
            if x in first and x not in T and V[first[x]][0] == '*' and users.get(x, set()) <= T:
                layer.add(x)
    K = set()
    for v in layer:
        op, a, b, _ = V[first[v]]
        for x in (a, b):
            if x not in layer and x not in p['start']: K.add(x)
    ops = [(V[first[v]][0], V[first[v]][1], V[first[v]][2], v) for v in sorted(layer, key=lambda v: first[v])]
    distinct = len({v for *_, v in V})
    return K, ops, len(prog) - len(layer)
if __name__ == '__main__':
    P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
    fam = {r['id']: r['fam'] for r in csv.DictReader(open('external/santa_pub/ds_tri/families.csv'))}
    for k in sys.argv[1:]:
        K, ops, kcost = split(P[k], S[k])
        print(k, fam[k], 'len', len(S[k]), 'targets', len(P[k]['targets']), 'layer', len(ops), '|K|', len(K), 'cost(K) now', kcost,
              'K bits', sorted(x.bit_length() for x in K)[::6])
