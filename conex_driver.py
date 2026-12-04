"""Driver for engines/conex.cpp: apply value-set cone exchanges, re-schedule into 48 registers, keep shorter valid programs.

  python3 conex_driver.py --best work/best.csv --out work/conex_best.csv --jobs 6 [--ids scored_0001,...] [--maxk 4]
"""
import argparse
import heapq
import os
import random
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from elf.sim import check, load_puzzles, load_submission, write_submission  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OPF = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b, "/": lambda a, b: a // b}


def encode(pid, p, prog):
    head = ["P", pid, len(p["start"]), *p["start"], len(p["targets"]), *p["targets"], p["limit"], p["registers"], len(prog)]
    return " ".join(map(str, head)) + "\n" + "".join("%s %d %d %d\n" % tuple(x) for x in prog)


def parse(text):
    cands, cur = [], None
    for ln in text.split("\n"):
        f = ln.split()
        if not f:
            continue
        if f[0] == "C":
            cur = {"t": int(f[2]), "k": int(f[3]), "cs": int(f[4]), "X": [], "I": []}
            cands.append(cur)
        elif f[0] == "X" and cur is not None:
            cur["X"] = [int(x) for x in f[1:]]
        elif f[0] == "I" and cur is not None:
            cur["I"].append((f[1], int(f[2]), int(f[3]), int(f[4])))
    return cands


def to_dag(p, prog):
    """value -> (op, a, b) first derivation, creation order list."""
    reg = [None] * p["registers"]
    for i, v in enumerate(p["start"]):
        reg[i] = v
    der, order = {}, []
    starts = set(p["start"])
    for op, i, j, d in prog:
        v = OPF[op](reg[i], reg[j])
        if v not in der and v not in starts:
            der[v] = (op, reg[i], reg[j])
            order.append(v)
        reg[d] = v
    return der, order


def needed_values(p, der):
    starts = set(p["start"])
    need, st = set(), [t for t in p["targets"] if t not in starts]
    while st:
        x = st.pop()
        if x in need or x in starts:
            continue
        need.add(x)
        _, a, b = der[x]
        st += [a, b]
    return need


def schedule(p, der, prio, rng=None):
    """Topological order by priority, then register allocation. Returns program or None."""
    starts = set(p["start"])
    vals = list(der)
    users = {v: [] for v in vals}
    indeg = {}
    for v in vals:
        _, a, b = der[v]
        deps = {a, b} - starts
        indeg[v] = len(deps)
        for d in deps:
            users[d].append(v)
    jit = (lambda: rng.random() * 0.5) if rng else (lambda: 0.0)
    heap = [(prio[v] + jit(), v) for v in vals if indeg[v] == 0]
    heapq.heapify(heap)
    seq = []
    while heap:
        _, v = heapq.heappop(heap)
        seq.append(v)
        for u in users[v]:
            indeg[u] -= 1
            if indeg[u] == 0:
                heapq.heappush(heap, (prio[u] + jit(), u))
    if len(seq) != len(vals):
        return None
    last = {}
    for i, v in enumerate(seq):
        _, a, b = der[v]
        last[a] = i
        last[b] = i
    R = p["registers"]
    occ = [None] * R
    where = {}
    for i, v in enumerate(p["start"]):
        if v not in where:
            where[v] = i
            if last.get(v, -1) >= 0 and v in last:
                occ[i] = v
    prog = []
    for i, v in enumerate(seq):
        op, a, b = der[v]
        ra, rb = where[a], where[b]
        if last.get(a) == i:
            occ[ra] = None
        if last.get(b) == i:
            occ[rb] = None
        d = next((r for r in range(R) if occ[r] is None), None)
        if d is None:
            return None
        prog.append([op, ra, rb, d])
        where[v] = d
        if last.get(v, -1) > i:
            occ[d] = v
        # a start value overwritten: keep its mapping only while its register still holds it
        for s in list(where):
            if where[s] == d and s != v:
                del where[s]
    return prog


def apply_candidate(p, prog, cand, tries=12, seed=0):
    der, order = to_dag(p, prog)
    pos = {v: i for i, v in enumerate(order)}
    X = set(cand["X"])
    t = cand["t"]
    newder = {v: d for v, d in der.items() if v not in X}
    base = pos.get(t, len(order))
    for k, (op, a, b, c) in enumerate(cand["I"]):
        newder[c] = (op, a, b)
    need = needed_values(p, newder)
    newder = {v: newder[v] for v in need}
    rng = random.Random(seed)
    for attempt in range(tries):
        prio = {}
        for v in newder:
            prio[v] = pos.get(v, base) if v not in {c for *_, c in cand["I"]} else base - 0.5 + 0.01 * [c for *_, c in cand["I"]].index(v)
        if attempt == 1:  # chain as late as possible: just before the first user of t
            for v in prio:
                if v in {c for *_, c in cand["I"]}:
                    prio[v] = 1e9
        out = schedule(p, newder, prio, rng if attempt >= 2 else None)
        if out is not None and check(p, out)[0]:
            return out
    return None


def improve(args):
    pid, p, prog, exe, maxk, budget = args
    t_end = time.time() + budget
    best = prog
    rounds = 0
    while time.time() < t_end:
        r = subprocess.run([exe, "--maxk", str(maxk)], input=encode(pid, p, best), capture_output=True, text=True)
        cands = parse(r.stdout)
        cands.sort(key=lambda c: c["k"] - c["cs"])
        got = False
        for c in cands:
            new = apply_candidate(p, best, c)
            if new is not None and len(new) < len(best):
                best = new
                got = True
                break
        rounds += 1
        if not got:
            break
    return pid, best, len(prog) - len(best), rounds


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puzzles", default=os.path.join(HERE, "data/puzzles.csv"))
    ap.add_argument("--best", default=os.path.join(HERE, "work/best.csv"))
    ap.add_argument("--out", default=os.path.join(HERE, "work/conex_best.csv"))
    ap.add_argument("--exe", default=os.path.join(HERE, "bin/conex"))
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--maxk", type=int, default=4)
    ap.add_argument("--budget", type=float, default=600, help="seconds per puzzle")
    ap.add_argument("--ids", default="")
    a = ap.parse_args()
    P = load_puzzles(a.puzzles)
    S = load_submission(a.best)
    if os.path.exists(a.out):
        for k, v in load_submission(a.out).items():
            if k in S and len(v) < len(S[k]) and check(P[k], v)[0]:
                S[k] = v
    ids = [x for x in a.ids.split(",") if x] or sorted(P, key=lambda k: -len(S[k]))
    total0 = sum(len(S[k]) for k in P)
    gain = 0
    with ProcessPoolExecutor(a.jobs) as ex:
        for pid, prog, g, rounds in ex.map(improve, [(k, P[k], S[k], a.exe, a.maxk, a.budget) for k in ids]):
            if g > 0:
                S[pid] = prog
                gain += g
                write_submission(a.out, S, sorted(P))
            print(f"[{time.strftime('%H:%M:%S')}] {pid}: -{g} ({len(prog)}) rounds {rounds}   total gain {gain}", flush=True)
    write_submission(a.out, S, sorted(P))
    print("done, total", total0 - gain, "gain", gain)


if __name__ == "__main__":
    main()
