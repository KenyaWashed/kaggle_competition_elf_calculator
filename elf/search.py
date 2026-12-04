"""Numba core: meet-in-the-middle search for a short expression of a target from register values.

Layers (all deduplicated, values in (0, limit]):
  L0 = current register values R
  L1 = { a op b : a, b in R }                       (1 new instruction)
  L2 = { x op r, r op x, x op x : x in L1, r in R }  (2 new instructions)

A target t is found with k new instructions by peeling "forms": t = c (op) y with c taken from a
layer and y searched recursively. Form ids (c is the known operand, y the unknown one):
  0: c + y   1: c - y   2: y - c   3: c * y   4: c / y   5: y / c
A path is a list of rows (level, index, form); the last row has form -1 and is the innermost leaf.
"""
import numpy as np
from numba import njit

OPS = "+-*/"
GOLD = np.uint64(0x9E3779B97F4A7C15)


@njit(cache=True, inline="always")
def ap(op, a, b, L):
    if op == 0:
        v = a + b
    elif op == 1:
        if a <= b:
            return -1
        v = a - b
    elif op == 2:
        if a > L // b:
            return -1
        v = a * b
    else:
        if a % b != 0:
            return -1
        v = a // b
    if v > L:
        return -1
    return v


@njit(cache=True, inline="always")
def inv(t, c, f, L):
    if f == 0:
        return t - c if t > c else -1
    if f == 1:
        return c - t if c > t else -1
    if f == 2:
        return t + c if t <= L - c else -1
    if f == 3:
        return t // c if t % c == 0 else -1
    if f == 4:
        return c // t if c % t == 0 else -1
    return t * c if t <= L // c else -1


@njit(cache=True, inline="always")
def hslot(x, mask):
    return np.int64((np.uint64(x) * GOLD) >> np.uint64(20)) & mask


@njit(cache=True)
def hnew(n):
    cap = 16
    while cap < 2 * n + 2:
        cap *= 2
    return np.zeros(cap, np.int64), np.full(cap, -1, np.int32), cap - 1


@njit(cache=True, inline="always")
def hget(keys, vals, mask, x):
    if x <= 0:
        return -1
    i = hslot(x, mask)
    while True:
        k = keys[i]
        if k == x:
            return vals[i]
        if k == 0:
            return -1
        i = (i + 1) & mask


@njit(cache=True, inline="always")
def hput(keys, vals, mask, x, v):
    i = hslot(x, mask)
    while True:
        k = keys[i]
        if k == x:
            return False
        if k == 0:
            keys[i] = x
            vals[i] = v
            return True
        i = (i + 1) & mask


@njit(cache=True)
def build_layers(R, L):
    n = R.shape[0]
    k0, v0, m0 = hnew(n)
    for i in range(n):
        hput(k0, v0, m0, R[i], i)
    # L1
    cap1 = n * n * 4
    v1 = np.empty(cap1, np.int64)
    o1 = np.empty(cap1, np.int8)
    a1 = np.empty(cap1, np.int16)
    b1 = np.empty(cap1, np.int16)
    k1, x1, m1 = hnew(cap1)
    c1 = 0
    for i in range(n):
        for j in range(n):
            for op in range(4):
                if (op == 0 or op == 2) and j < i:
                    continue
                v = ap(op, R[i], R[j], L)
                if v <= 0 or hget(k0, v0, m0, v) >= 0:
                    continue
                if hput(k1, x1, m1, v, c1):
                    v1[c1] = v; o1[c1] = op; a1[c1] = i; b1[c1] = j
                    c1 += 1
    v1 = v1[:c1]; o1 = o1[:c1]; a1 = a1[:c1]; b1 = b1[:c1]
    # L2
    cap2 = c1 * (2 * n + 1) * 4 + 1
    v2 = np.empty(cap2, np.int64)
    s2 = np.empty(cap2, np.int32)   # L1 index
    o2 = np.empty(cap2, np.int8)
    r2 = np.empty(cap2, np.int16)   # R index, -1 = self (x op x)
    w2 = np.empty(cap2, np.int8)    # 0: x op r   1: r op x
    k2, x2, m2 = hnew(cap2)
    c2 = 0
    for s in range(c1):
        x = v1[s]
        for op in range(4):
            v = ap(op, x, x, L)
            if v > 0 and hget(k0, v0, m0, v) < 0 and hget(k1, x1, m1, v) < 0:
                if hput(k2, x2, m2, v, c2):
                    v2[c2] = v; s2[c2] = s; o2[c2] = op; r2[c2] = -1; w2[c2] = 0
                    c2 += 1
            for r in range(n):
                for w in range(2):
                    if w == 1 and (op == 0 or op == 2):
                        continue
                    if w == 0:
                        v = ap(op, x, R[r], L)
                    else:
                        v = ap(op, R[r], x, L)
                    if v <= 0 or hget(k0, v0, m0, v) >= 0 or hget(k1, x1, m1, v) >= 0:
                        continue
                    if hput(k2, x2, m2, v, c2):
                        v2[c2] = v; s2[c2] = s; o2[c2] = op; r2[c2] = r; w2[c2] = w
                        c2 += 1
    return (k0, v0, m0, v1, o1, a1, b1, k1, x1, m1,
            v2[:c2], s2[:c2], o2[:c2], r2[:c2], w2[:c2], k2, x2, m2)


@njit(cache=True)
def _inner3(y, R, v1, k1, x1, m1, k2, x2, m2, L, path, pos, use_r, use_s1):
    """Find y with 3 new instructions. Writes rows from path[pos]."""
    if use_r:
        for r in range(R.shape[0]):
            c = R[r]
            for f in range(6):
                z = inv(y, c, f, L)
                if z > 0:
                    q = hget(k2, x2, m2, z)
                    if q >= 0:
                        path[pos, 0] = 0; path[pos, 1] = r; path[pos, 2] = f
                        path[pos + 1, 0] = 2; path[pos + 1, 1] = q; path[pos + 1, 2] = -1
                        return True
    if use_s1:
        for s in range(v1.shape[0]):
            c = v1[s]
            for f in range(6):
                z = inv(y, c, f, L)
                if z > 0:
                    q = hget(k1, x1, m1, z)
                    if q >= 0:
                        path[pos, 0] = 1; path[pos, 1] = s; path[pos, 2] = f
                        path[pos + 1, 0] = 1; path[pos + 1, 1] = q; path[pos + 1, 2] = -1
                        return True
    return False


@njit(cache=True)
def _inner_s1_s2(y, v1, k2, x2, m2, L, path, pos):
    for s in range(v1.shape[0]):
        c = v1[s]
        for f in range(6):
            z = inv(y, c, f, L)
            if z > 0:
                q = hget(k2, x2, m2, z)
                if q >= 0:
                    path[pos, 0] = 1; path[pos, 1] = s; path[pos, 2] = f
                    path[pos + 1, 0] = 2; path[pos + 1, 1] = q; path[pos + 1, 2] = -1
                    return True
    return False


@njit(cache=True)
def search(t, kmin, kmax, R, L, lay, path):
    """Return the smallest k in [kmin, kmax] for which an expression was found (path filled), else -1."""
    (k0, x0, m0, v1, o1, a1, b1, k1, x1, m1, v2, s2, o2, r2, w2, k2, x2, m2) = lay
    n = R.shape[0]
    for k in range(kmin, kmax + 1):
        if k == 0:
            q = hget(k0, x0, m0, t)
            if q >= 0:
                path[0, 0] = 0; path[0, 1] = q; path[0, 2] = -1
                return 0
        elif k == 1:
            q = hget(k1, x1, m1, t)
            if q >= 0:
                path[0, 0] = 1; path[0, 1] = q; path[0, 2] = -1
                return 1
        elif k == 2:
            q = hget(k2, x2, m2, t)
            if q >= 0:
                path[0, 0] = 2; path[0, 1] = q; path[0, 2] = -1
                return 2
            # c from R, y from L1 (two independent L1 values combined): t = x op x'
            # is covered at k==3; here only chains, already in L2.
        elif k == 3:
            if _inner3(t, R, v1, k1, x1, m1, k2, x2, m2, L, path, 0, True, True):
                return 3
        elif k == 4:
            if _inner_s1_s2(t, v1, k2, x2, m2, L, path, 0):
                return 4
            for r in range(n):
                c = R[r]
                for f in range(6):
                    y = inv(t, c, f, L)
                    if y > 0 and _inner3(y, R, v1, k1, x1, m1, k2, x2, m2, L, path, 1, True, True):
                        path[0, 0] = 0; path[0, 1] = r; path[0, 2] = f
                        return 4
        elif k == 5:
            # L2 (op) L2
            for z in range(v2.shape[0]):
                c = v2[z]
                for f in range(6):
                    y = inv(t, c, f, L)
                    if y > 0:
                        q = hget(k2, x2, m2, y)
                        if q >= 0:
                            path[0, 0] = 2; path[0, 1] = z; path[0, 2] = f
                            path[1, 0] = 2; path[1, 1] = q; path[1, 2] = -1
                            return 5
            # R (op) [L1 (op) L2]
            for r in range(n):
                c = R[r]
                for f in range(6):
                    y = inv(t, c, f, L)
                    if y > 0 and _inner_s1_s2(y, v1, k2, x2, m2, L, path, 1):
                        path[0, 0] = 0; path[0, 1] = r; path[0, 2] = f
                        return 5
            # L1 (op) [R (op) L2]
            for s in range(v1.shape[0]):
                c = v1[s]
                for f in range(6):
                    y = inv(t, c, f, L)
                    if y > 0 and _inner3(y, R, v1, k1, x1, m1, k2, x2, m2, L, path, 1, True, False):
                        path[0, 0] = 1; path[0, 1] = s; path[0, 2] = f
                        return 5
            # R (op) [R (op) [R (op) L2]]  and R (op) [R (op) [L1 (op) L1]]
            for r in range(n):
                c = R[r]
                for f in range(6):
                    y = inv(t, c, f, L)
                    if y <= 0:
                        continue
                    for r2_ in range(n):
                        c2 = R[r2_]
                        for f2 in range(6):
                            y2 = inv(y, c2, f2, L)
                            if y2 > 0 and _inner3(y2, R, v1, k1, x1, m1, k2, x2, m2, L, path, 2, True, False):
                                path[0, 0] = 0; path[0, 1] = r; path[0, 2] = f
                                path[1, 0] = 0; path[1, 1] = r2_; path[1, 2] = f2
                                return 5
    return -1


@njit(cache=True)
def search_many(ts, kmax, R, L, lay):
    """Smallest k (<= kmax) for each target in ts, -1 when not found. Cheap screening helper."""
    path = np.zeros((8, 3), np.int64)
    out = np.full(ts.shape[0], -1, np.int64)
    for i in range(ts.shape[0]):
        out[i] = search(ts[i], 0, kmax, R, L, lay, path)
    return out


def realize(path, R, lay):
    """Turn a path into a list of steps (op, a_value, b_value, result_value)."""
    (_, _, _, v1, o1, a1, b1, _, _, _, v2, s2, o2, r2, w2, _, _, _) = lay
    steps = []

    def elem(level, idx):
        if level == 0:
            return int(R[idx])
        if level == 1:
            v = int(v1[idx])
            steps.append((OPS[o1[idx]], int(R[a1[idx]]), int(R[b1[idx]]), v))
            return v
        x = elem(1, int(s2[idx]))
        r = int(r2[idx])
        other = x if r < 0 else int(R[r])
        a, b = (x, other) if w2[idx] == 0 else (other, x)
        v = int(v2[idx])
        steps.append((OPS[o2[idx]], a, b, v))
        return v

    rows = []
    for row in path:
        rows.append((int(row[0]), int(row[1]), int(row[2])))
        if row[2] < 0:
            break
    cur = elem(rows[-1][0], rows[-1][1])
    for level, idx, f in reversed(rows[:-1]):
        c = elem(level, idx)
        if f == 0:
            st = ("+", c, cur, c + cur)
        elif f == 1:
            st = ("-", c, cur, c - cur)
        elif f == 2:
            st = ("-", cur, c, cur - c)
        elif f == 3:
            st = ("*", c, cur, c * cur)
        elif f == 4:
            st = ("/", c, cur, c // cur)
        else:
            st = ("/", cur, c, cur // c)
        steps.append(st)
        cur = st[3]
    # drop duplicate computations of the same value (e.g. an L1 element used twice)
    seen = set(int(x) for x in R)
    out = []
    for st in steps:
        if st[3] in seen:
            continue
        seen.add(st[3])
        out.append(st)
    return out
