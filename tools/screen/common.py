# shared helpers for the METHODS.md stage-2 screens
import sys, os, csv, subprocess
sys.path[:0] = ['.', 'tools/research']
from elf.sim import load_puzzles, load_submission, check, write_submission
from mcm_split import values
from regsched import schedule
from mcm_pilot import alloc
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/best.csv')
FAM = {r['id']: r['fam'] for r in csv.DictReader(open('external/santa_pub/ds_tri/families.csv'))}
PILOT = ['scored_0001', 'scored_0051', 'scored_0520', 'scored_0750']   # independent x2, mixed, shared (see fstats)

def encode(pid, p, prog, regs=None):
    head = ["P", pid, len(p["start"]), *p["start"], len(p["targets"]), *p["targets"], p["limit"], regs or p["registers"], len(prog)]
    return " ".join(map(str, head)) + "\n" + "".join("%s %d %d %d\n" % tuple(x) for x in prog)

def derive(p, vals):
    """order a value set into derivations (op, a, b, v); None if not closed."""
    known = list(dict.fromkeys(p['start'])); K = set(known); rest = [v for v in vals if v not in K]; out = []
    lim = p['limit']
    while rest:
        nxt = []
        for v in rest:
            d = None
            for a in known:
                if v - a in K and v > a: d = ('+', a, v - a); break
                if v + a in K and v + a <= lim: d = ('-', v + a, a); break
                if a > v and a - v in K: d = ('-', a, a - v); break
                if a > 1 and v % a == 0 and v // a in K: d = ('*', a, v // a); break
                if a > 1 and v * a in K: d = ('/', v * a, a); break
                if v > 1 and a % v == 0 and a // v in K and a // v > 1: d = ('/', a, a // v); break
            if d: out.append((*d, v)); known.append(v); K.add(v)
            else: nxt.append(v)
        if len(nxt) == len(rest): return None
        rest = nxt
    return out

def ssa(p, ops):
    """value-level ops -> register program with one register per value (for engines that ignore the limit)."""
    reg = {v: i for i, v in enumerate(p['start'])}; prog = []
    for op, a, b, v in ops:
        if v in reg: continue
        reg[v] = len(reg); prog.append([op, reg[a], reg[b], reg[v]])
    return prog, len(reg)

def fit(p, ops):
    pr = alloc(p, ops)
    if pr and check(p, pr)[0]: return pr
    pr = schedule(p, {v: (op, a, b) for op, a, b, v in ops}, tries=300)
    return pr if pr and check(p, pr)[0] else None

def run(cmd, inp, timeout=None):
    return subprocess.run(cmd, input=inp, capture_output=True, text=True, timeout=timeout).stdout

def parseR(o):
    prog, cur = None, None
    for l in o.splitlines():
        f = l.split()
        if not f: continue
        if f[0] in ('R', 'V'): cur = []; prog = cur
        elif f[0] == 'S': cur = None
        elif cur is not None and len(f) == 4: cur.append([f[0], int(f[1]), int(f[2]), int(f[3])])
    return prog

