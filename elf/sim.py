"""Exact replica of the Santa 2026 calculator rules: load puzzles, validate and score programs."""
import csv
import json
import sys

csv.field_size_limit(min(sys.maxsize, 2**31 - 1))

NREG = 48
MAX_INSTR = 4096
MAX_BYTES = 131072


def load_puzzles(path):
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["id"]] = dict(
                id=row["id"],
                start=[int(x) for x in json.loads(row["starting_values"])],
                targets=[int(x) for x in json.loads(row["targets"])],
                limit=int(row["value_limit"]),
                registers=int(row["registers"]),
                family=row.get("family"),
            )
    return out


def load_submission(path):
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["id"]] = json.loads(row["program"])
    return out


def write_submission(path, programs, ids):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "program"])
        for pid in ids:
            w.writerow([pid, json.dumps(programs[pid], separators=(",", ":"))])


def check(puzzle, program):
    """Return (ok, message). Mirrors the rules on the competition Data page."""
    if len(program) > MAX_INSTR:
        return False, "too many instructions"
    if len(json.dumps(program, separators=(",", ":")).encode()) > MAX_BYTES:
        return False, "program cell too large"
    nreg = puzzle.get("registers", NREG)
    lim = puzzle["limit"]
    reg = [None] * nreg
    for i, v in enumerate(puzzle["start"]):
        reg[i] = v
    need = set(puzzle["targets"]) - set(puzzle["start"])
    for k, ins in enumerate(program):
        if not (isinstance(ins, list) and len(ins) == 4):
            return False, f"step {k}: bad instruction"
        op, i, j, d = ins
        if op not in "+-*/" or len(op) != 1:
            return False, f"step {k}: bad op"
        for x in (i, j, d):
            if type(x) is not int or not 0 <= x < nreg:
                return False, f"step {k}: bad register"
        a, b = reg[i], reg[j]
        if a is None or b is None:
            return False, f"step {k}: undefined source"
        if op == "+":
            v = a + b
        elif op == "-":
            if a <= b:
                return False, f"step {k}: non-positive subtraction"
            v = a - b
        elif op == "*":
            v = a * b
        else:
            if a % b:
                return False, f"step {k}: inexact division"
            v = a // b
        if v > lim:
            return False, f"step {k}: value over limit"
        reg[d] = v
        need.discard(v)
    if need:
        return False, f"{len(need)} targets not produced"
    return True, "ok"


def score(puzzles, programs):
    tot = 0
    for pid, p in puzzles.items():
        ok, msg = check(p, programs[pid])
        if not ok:
            raise ValueError(f"{pid}: {msg}")
        tot += len(programs[pid])
    return tot
