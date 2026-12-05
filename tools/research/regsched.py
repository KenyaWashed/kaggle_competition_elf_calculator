# Register-pressure-aware list scheduling of a value DAG into at most `registers` live values.
# der: value -> (op, a, b). Greedy: among ready values prefer the one that frees most operands (last use),
# then the one whose users become ready soonest; random tie-breaks over many tries. Returns a register program or None.
import random, sys
sys.path.insert(0, '.')
from elf.sim import check


def schedule(p, der, tries=400, seed=0):
    st = set(p['start']); R = p['registers']; rng = random.Random(seed)
    vals = list(der)
    users = {v: [] for v in list(der) + list(st)}
    for v in vals:
        _, a, b = der[v]
        for d in {a, b}: users.setdefault(d, []).append(v)
    targets = set(p['targets'])
    for t in range(tries):
        remaining_uses = {v: len(set(users.get(v, []))) for v in list(der) + list(st)}
        done = set(st); live = {v for v in st if remaining_uses.get(v, 0) > 0}
        ready = [v for v in vals if der[v][1] in done and der[v][2] in done]
        readyset = set(ready); seq = []; ok = True
        noise = rng.random() * 2
        while len(seq) < len(vals):
            if not ready: ok = False; break
            best, bs = None, None
            for v in ready:
                _, a, b = der[v]
                frees = sum(1 for d in {a, b} if remaining_uses[d] == 1 and d in live)
                grow = (1 if remaining_uses.get(v, 0) > 0 else 0) - frees
                s = (grow, -sum(1 for u in users.get(v, []) if all(x in done or x == v for x in der[u][1:])), rng.random() * noise)
                if bs is None or s < bs: best, bs = v, s
            v = best; ready.remove(v); readyset.discard(v)
            _, a, b = der[v]
            for d in {a, b}:
                remaining_uses[d] -= 1
                if remaining_uses[d] == 0: live.discard(d)
            done.add(v); seq.append(v)
            if remaining_uses.get(v, 0) > 0: live.add(v)
            if len(live) > R: ok = False; break
            for u in users.get(v, []):
                if u not in done and u not in readyset and der[u][1] in done and der[u][2] in done:
                    ready.append(u); readyset.add(u)
        if not ok: continue
        prog = alloc_seq(p, der, seq)
        if prog and check(p, prog)[0]: return prog
    return None


def alloc_seq(p, der, seq):
    R = p['registers']; loc = {}
    last = {}
    for i, v in enumerate(seq):
        _, a, b = der[v]; last[a] = i; last[b] = i
    free = list(range(R - 1, -1, -1)); used = set()
    for i, v in enumerate(p['start']):
        if v in loc: continue
        loc[v] = i; free.remove(i)
        if v not in last: free.append(i)
    free.sort(reverse=True); prog = []
    for i, v in enumerate(seq):
        op, a, b = der[v]; ra, rb = loc[a], loc[b]
        for d in {a, b}:
            if last.get(d) == i: free.append(loc[d])
        if not free: return None
        free.sort(reverse=True); r = free.pop()
        prog.append([op, ra, rb, r]); loc[v] = r
        if last.get(v, -1) <= i: free.append(r)
    return prog
