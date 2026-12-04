"""Greedy constructive solver: repeatedly build the cheapest uncovered target from current registers."""
import math
import random

import numpy as np

from .search import build_layers, realize, search, search_many

NREG = 48


class State:
    def __init__(self, puzzle, rng):
        self.L = puzzle["limit"]
        self.nreg = puzzle.get("registers", NREG)
        self.reg = [None] * self.nreg
        self.last = [0] * self.nreg
        self.clock = 0
        self.where = {}
        for i, v in enumerate(puzzle["start"]):
            self.reg[i] = v
            self.where.setdefault(v, i)
        self.prog = []
        self.need = set(puzzle["targets"]) - set(puzzle["start"])
        self.pinned = {}
        self.rng = rng

    def values(self):
        return np.array(sorted(self.where), dtype=np.int64)

    def touch(self, r):
        self.clock += 1
        self.last[r] = self.clock

    def pin(self, v):
        self.pinned[v] = self.pinned.get(v, 0) + 1

    def unpin(self, v):
        c = self.pinned[v] - 1
        if c:
            self.pinned[v] = c
        else:
            del self.pinned[v]

    def _dest(self, keep):
        best, bt = None, None
        for r in range(self.nreg):
            v = self.reg[r]
            if v is None:
                return r
            if v in keep or v in self.pinned:
                continue
            if self.where.get(v) != r:  # duplicate copy: free to overwrite
                return r
            if bt is None or self.last[r] < bt:
                best, bt = r, self.last[r]
        if best is None:
            raise RuntimeError("no free register")
        return best

    def run(self, steps):
        for k, (op, a, b, v) in enumerate(steps):
            if v in self.where:
                continue
            keep = {a, b}
            for (_, a2, b2, v2) in steps[k + 1:]:
                keep.add(a2); keep.add(b2)
            ia, ib = self.where[a], self.where[b]
            d = self._dest(keep)
            old = self.reg[d]
            if old is not None and self.where.get(old) == d:
                del self.where[old]
                for r in range(self.nreg):  # another copy may exist
                    if r != d and self.reg[r] == old:
                        self.where[old] = r
                        break
            self.reg[d] = v
            self.where[v] = d
            self.prog.append([op, ia, ib, d])
            self.touch(ia); self.touch(ib); self.touch(d)
            self.need.discard(v)


def _bits(v):
    return math.log2(v) if v > 0 else 0.0


def make_value(st, t, kmax, depth=0):
    """Ensure value t is in a register (exact search, else divmod decomposition)."""
    if t in st.where:
        return
    R = st.values()
    lay = build_layers(R, st.L)
    path = np.zeros((8, 3), np.int64)
    k = search(t, 0, kmax, R, st.L, lay, path)
    if k >= 0:
        st.run(realize(path, R, lay))
        return
    # decomposition t = q*m + r (or q*m - r) with m from registers or L1
    v1 = lay[3]
    cands = set(int(x) for x in R if 1 < x <= t)
    if len(v1):
        big = np.sort(v1[(v1 > 1) & (v1 <= t)])
        cands.update(int(x) for x in big[-64:])
        if len(big) > 64:
            cands.update(int(x) for x in st.rng.sample(list(big[:-64]), min(64, len(big) - 64)))
    if not cands:
        # only bigger values available: make t = m - d
        m = int(min(x for x in R if x > t))
        d = m - t
        make_value(st, d, kmax, depth + 1)
        st.run([("-", m, d, t)])
        return
    opts = []
    for m in cands:
        q, r = divmod(t, m)
        opts.append((m, q, r, 1))
        if r and (q + 1) * m <= st.L and q + 1 > 1:
            opts.append((m, q + 1, m - r, -1))
    vals = np.array(sorted({o[1] for o in opts} | {o[2] for o in opts if o[2] > 0}), dtype=np.int64)
    ks = search_many(vals, 2, R, st.L, lay)
    est = {int(v): (int(k) if k >= 0 else 3 + max(0.0, _bits(int(v)) - 10) / 11) for v, k in zip(vals, ks)}
    inR = set(int(x) for x in R)
    in1 = set(int(x) for x in v1)

    def cost(o):
        m, q, r, s = o
        c = 0 if m in inR else 1
        c += 0 if q == 1 else est[q] + 1
        c += 0 if r == 0 else est[r] + 1
        return c + st.rng.random() * 0.01

    m, q, r, s = min(opts, key=cost)
    if m not in inR:
        make_value(st, m, 1, depth + 1)
    st.pin(m)
    if q != 1:
        make_value(st, q, kmax, depth + 1)
        st.pin(q)
    if r:
        make_value(st, r, kmax, depth + 1)
    steps = []
    p = m
    if q != 1:
        p = q * m
        steps.append(("*", q, m, p))
    if r:
        steps.append(("+", p, r, t) if s > 0 else ("-", p, r, t))
    st.run(steps)
    st.unpin(m)
    if q != 1:
        st.unpin(q)


def solve(puzzle, seed=0, kmax=5, pick="random"):
    rng = random.Random(seed)
    st = State(puzzle, rng)
    path = np.zeros((8, 3), np.int64)
    while st.need:
        R = st.values()
        lay = build_layers(R, st.L)
        need = sorted(st.need)
        ts = np.array(need, dtype=np.int64)
        ks = search_many(ts, min(3, kmax), R, st.L, lay)
        found = [(int(k), t) for k, t in zip(ks, need) if k >= 0]
        if found:
            kbest = min(k for k, _ in found)
            choices = [t for k, t in found if k == kbest]
            t = rng.choice(choices)
            k = search(t, 0, kbest, R, st.L, lay, path)
            st.run(realize(path, R, lay))
            continue
        order = need[:]
        rng.shuffle(order)
        done = False
        for k in range(4, kmax + 1):
            for t in order:
                if search(t, k, k, R, st.L, lay, path) >= 0:
                    st.run(realize(path, R, lay))
                    done = True
                    break
            if done:
                break
        if done:
            continue
        # nothing within kmax: decompose the smallest remaining target
        t = need[0] if pick == "small" else rng.choice(need[: max(1, len(need) // 4)])
        make_value(st, t, kmax)
    return st.prog
