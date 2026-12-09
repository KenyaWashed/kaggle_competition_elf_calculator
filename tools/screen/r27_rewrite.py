# R27 pilot: algebraic rewrite pass on the value DAG (distributive factoring a*x±a*y -> a*(x±y), and
# (a±b)±(a∓c)-style cancellations) counting ops that can be saved (both inner values fan-out 1).
import sys, os, collections
ROOT = r"D:\Github\Elf_Calculator"; sys.path.insert(0, ROOT)
from elf.sim import load_puzzles, load_submission
P = load_puzzles(os.path.join(ROOT, "data", "puzzles.csv"))
B = load_submission(os.path.join(ROOT, "work", "best.csv"))
tot = collections.Counter(); hits = []
for pid, prog in B.items():
    pz = P[pid]; lim = pz["limit"]
    reg = [None]*pz["registers"]; nodes = []  # node: (op, a_node, b_node, value)
    cur = [None]*pz["registers"]
    for i, v in enumerate(pz["start"]): nodes.append(("s", None, None, v)); cur[i] = len(nodes)-1
    for op, i, j, d in prog:
        a, b = nodes[cur[i]][3], nodes[cur[j]][3]
        v = a+b if op == "+" else a-b if op == "-" else a*b if op == "*" else a//b
        nodes.append((op, cur[i], cur[j], v)); cur[d] = len(nodes)-1
    use = collections.Counter()
    for n in nodes:
        if n[0] != "s": use[n[1]] += 1; use[n[2]] += 1
    T = set(pz["targets"]); vals = set(n[3] for n in nodes)
    for k, n in enumerate(nodes):
        if n[0] not in "+-" : continue
        x, y = nodes[n[1]], nodes[n[2]]
        if x[0] == "*" and y[0] == "*" and use[n[1]] == 1 and use[n[2]] == 1 and x[3] not in T and y[3] not in T:
            for p in (x[1], x[2]):
                if p in (y[1], y[2]):
                    q1 = x[2] if p == x[1] else x[1]; q2 = y[2] if p == y[1] else y[1]
                    s = nodes[q1][3] + nodes[q2][3] if n[0] == "+" else nodes[q1][3] - nodes[q2][3]
                    if 0 < s <= lim: tot["mul-factor"] += 1; hits.append((pid, k)); break
        # (a+b) - (a+c) etc: shared summand
        if x[0] in "+-" and y[0] in "+-" and use[n[1]] == 1 and use[n[2]] == 1 and x[3] not in T and y[3] not in T:
            if set((x[1], x[2])) & set((y[1], y[2])): tot["add-shared"] += 1
        # x/y patterns: value already present elsewhere (duplicate computation)
    cnt = collections.Counter(n[3] for n in nodes)
    tot["dup-values"] += sum(c-1 for c in cnt.values() if c > 1)
print(dict(tot)); print(hits[:20])
# detail: linear combination check — n's value expressed with the shared summand cancelled
for pid, prog in B.items():
    pz = P[pid]; nodes = []; cur = [None]*pz["registers"]
    for i, v in enumerate(pz["start"]): nodes.append(("s", None, None, v)); cur[i] = len(nodes)-1
    for op, i, j, d in prog:
        a, b = nodes[cur[i]][3], nodes[cur[j]][3]
        v = a+b if op == "+" else a-b if op == "-" else a*b if op == "*" else a//b
        nodes.append((op, cur[i], cur[j], v)); cur[d] = len(nodes)-1
    use = collections.Counter()
    for n in nodes:
        if n[0] != "s": use[n[1]] += 1; use[n[2]] += 1
    T = set(pz["targets"])
    for k, n in enumerate(nodes):
        if n[0] not in "+-": continue
        x, y = nodes[n[1]], nodes[n[2]]
        if x[0] in "+-" and y[0] in "+-" and use[n[1]] == 1 and use[n[2]] == 1 and x[3] not in T and y[3] not in T and set((x[1], x[2])) & set((y[1], y[2])):
            print(pid, n[0], x[0], y[0], (x[1], x[2]), (y[1], y[2]), "target" if n[3] in T else "")
