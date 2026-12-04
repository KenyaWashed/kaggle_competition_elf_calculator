# Structural fingerprint of a program: op mix, value-size histogram, target final forms, target reuse.
import sys, csv, collections
sys.path.insert(0, '.')
from elf.sim import load_puzzles, load_submission
def run(p, prog):
    reg = [None]*48
    for i, v in enumerate(p['start']): reg[i] = v
    vals = []
    for op, i, j, d in prog:
        a, b = reg[i], reg[j]
        v = a+b if op == '+' else a-b if op == '-' else a*b if op == '*' else a//b
        vals.append((op, a, b, v)); reg[d] = v
    return vals
def shape(p, prog):
    T = set(p['targets']); V = run(p, prog)
    ops = collections.Counter(o for o, *_ in V)
    bits = collections.Counter(min(v.bit_length()//8, 7) for *_, v in V)
    form = collections.Counter()
    produced = {}
    for o, a, b, v in V: produced.setdefault(v, (o, a, b))
    for t in T:
        if t not in produced: continue
        o, a, b = produced[t]
        big = lambda x: 'T' if x in T else ('P' if x in produced and produced[x][0] == '*' else 'v')
        form[o + big(a) + big(b)] += 1
    tuse = sum(1 for o, a, b, v in V if a in T or b in T)
    return dict(n=len(prog), ops=dict(ops), bits8=dict(sorted(bits.items())), forms=dict(form.most_common(6)), target_as_operand=tuse)
if __name__ == '__main__':
    P = load_puzzles('data/puzzles.csv')
    files = sys.argv[2:]
    for k in sys.argv[1].split(','):
        for f in files:
            S = load_submission(f)
            if k in S: print(k, f.split('/')[-1], shape(P[k], S[k]))
