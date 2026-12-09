"""R28 - exact IDDFS over value sets for small puzzles: is best length L optimal (search length < L)?

  python3 tools/screen/r28_exact_small.py [--maxops 7] [--budget 60]
Value-set search (registers ignored: <= 8 values << 48), prune: missing targets > remaining steps.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from elf.sim import load_puzzles, load_submission  # noqa: E402


def succ(vals, lim):
    out = set()
    vs = list(vals)
    for a in vs:
        for b in vs:
            for v in (a + b, a * b, a - b if a > b else 0, a // b if b and a % b == 0 else 0):
                if 0 < v <= lim and v not in vals:
                    out.add(v)
    return out


def solve(start, targets, lim, L, deadline):
    """Return a list of values (in order) reaching all targets in <= L steps, or None; raise TimeoutError."""
    seen = {}

    def rec(vals, missing, r, path):
        if not missing:
            return path
        if len(missing) > r or time.time() > deadline:
            if time.time() > deadline:
                raise TimeoutError
            return None
        key = frozenset(vals)
        if seen.get(key, -1) >= r:
            return None
        seen[key] = r
        cand = succ(vals, lim)
        if len(missing) == r:
            cand &= missing
        for v in sorted(cand, key=lambda x: x not in missing):
            res = rec(vals | {v}, missing - {v}, r - 1, path + [v])
            if res is not None:
                return res
        return None

    return rec(frozenset(start), frozenset(targets) - frozenset(start), L, [])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--maxops", type=int, default=7)
    ap.add_argument("--budget", type=float, default=60)
    a = ap.parse_args()
    P = load_puzzles("data/puzzles.csv")
    B = load_submission("work/best.csv")
    for pid in sorted(P, key=lambda k: len(B[k])):
        p, L = P[pid], len(B[pid])
        miss = len(set(p["targets"]) - set(p["start"]))
        if L > a.maxops or L <= miss:
            continue
        t0 = time.time()
        try:
            res = solve(p["start"], p["targets"], p["limit"], L - 1, t0 + a.budget)
            verdict = f"SHORTER {len(res)}: {res}" if res else "optimal"
        except TimeoutError:
            verdict = "timeout"
        print(f"{pid} best {L} targets {miss}: {verdict} ({time.time() - t0:.1f}s)", flush=True)


if __name__ == "__main__":
    main()
