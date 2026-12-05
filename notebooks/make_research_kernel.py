"""Build the private Kaggle research kernel: exact CP-SAT recombination (tools/research/cpsat_recomb.py) over all
known programs of every puzzle, keeps strictly shorter replay-verified programs. Needs internet (pip install ortools).

  python notebooks/make_research_kernel.py --user <kaggle user> [--hours 11] [--secs 90]
  kaggle kernels push -p build/santa26-elf-research
Inputs: the state dataset (best.csv) and the alts dataset (alts.pkl: every valid known program per puzzle).
Outputs: best.csv / submission.csv (merged by the scheduler), research_log.csv (one line per puzzle tried).
"""
import argparse, base64, json, os, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["elf/__init__.py", "elf/sim.py", "tools/research/cpsat_recomb.py", "tools/research/mcm_split.py",
         "tools/research/mcm_pilot.py", "tools/research/regsched.py"]
SLUG = "santa26-elf-research"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True)
    ap.add_argument("--state", default="")
    ap.add_argument("--alts", default="")
    ap.add_argument("--hours", type=float, default=11.0)
    ap.add_argument("--secs", type=float, default=90)
    ap.add_argument("--slug", default=SLUG)
    ap.add_argument("--out", default="")
    ap.add_argument("--shard", default="0/1", help="i/n: only puzzles with index %% n == i")
    ap.add_argument("--accel", choices=["cpu", "tpu"], default="cpu", help="tpu: TPU VM, used for its many host CPU cores")
    a = ap.parse_args()
    out = a.out or os.path.join(ROOT, "build", a.slug)
    blob = {f: open(os.path.join(ROOT, f), encoding="utf-8").read() for f in FILES}
    payload = base64.b64encode(zlib.compress(json.dumps(blob).encode(), 9)).decode()
    cells = []
    md = lambda s: cells.append({"cell_type": "markdown", "metadata": {}, "source": s})
    code = lambda s: cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s})
    md("# Santa 2026 – exact recombination research run\nCP-SAT picks the smallest set of values, out of every known "
       "program of a puzzle, that still derives all targets; shorter programs are re-scheduled into 48 registers and replayed.")
    code(f"HOURS = {a.hours}\nSECS = {a.secs}\nSHARD = '{a.shard}'\nPAYLOAD = '{payload}'")
    code("""import os, sys, glob, json, zlib, base64, subprocess, time, pickle, random
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'ortools'], check=False)
W = '/kaggle/working'; SRC = '/tmp/elf'
for name, text in json.loads(zlib.decompress(base64.b64decode(PAYLOAD))).items():
    os.makedirs(os.path.dirname(f'{SRC}/{name}'), exist_ok=True); open(f'{SRC}/{name}', 'w').write(text)
os.chdir(SRC); sys.path[:0] = [SRC, SRC + '/tools/research']
find = lambda n: sorted(glob.glob(f'/kaggle/input/**/{n}', recursive=True))
puzzles = sorted(find('puzzles.csv'), key=lambda h: not h.endswith('/santa-2026/puzzles.csv'))[0]
from elf.sim import load_puzzles, load_submission, check, write_submission
import cpsat_recomb as C
P = load_puzzles(puzzles); S = {}
for f in find('best.csv'):
    for k, v in load_submission(f).items():
        if k in P and check(P[k], v)[0] and (k not in S or len(v) < len(S[k])): S[k] = v
alts = pickle.load(open(find('alts.pkl')[0], 'rb')) if find('alts.pkl') else {}
print('puzzles', len(P), 'best', sum(len(S[k]) for k in P), 'alts', sum(len(v) for v in alts.values()), 'cpus', os.cpu_count(), flush=True)""")
    code("""t_end = time.time() + HOURS * 3600; si, sn = map(int, SHARD.split('/'))
ids = [k for j, k in enumerate(sorted(P)) if j % sn == si]; random.shuffle(ids)
ids.sort(key=lambda k: -len(alts.get(k, [])))   # most alternative programs first: most room to recombine
log = open(f'{W}/research_log.csv', 'w'); log.write('utc,id,best,obj,bound,status,result\\n'); gain = 0
write_submission(f'{W}/best.csv', S, sorted(P)); write_submission(f'{W}/submission.csv', S, sorted(P))
for n, k in enumerate(ids):
    if time.time() > t_end: break
    progs = [S[k]] + [q for q in alts.get(k, []) if q != S[k]]
    def accept(ops, p=P[k]):
        pr = C.alloc(p, ops)
        if pr and check(p, pr)[0]: return pr
        return C.schedule(p, {v: (op, a, b) for op, a, b, v in ops}, tries=300)
    try:
        ops, info = C.solve(P[k], progs, S[k], SECS, os.cpu_count(), accept, rounds=5)
    except Exception as e:
        print(k, 'error', repr(e)[:100], flush=True); continue
    prog = info.pop('prog', None); res = 'same'
    if prog and check(P[k], prog)[0] and len(prog) < len(S[k]):
        gain += len(S[k]) - len(prog); res = f'GAIN {len(S[k])}->{len(prog)}'; S[k] = prog
        write_submission(f'{W}/best.csv', S, sorted(P)); write_submission(f'{W}/submission.csv', S, sorted(P))
    log.write(f"{time.strftime('%H:%M:%S')},{k},{len(S[k])},{info.get('obj')},{info.get('bound')},{info.get('status')},{res}\\n"); log.flush()
    print(n, k, len(S[k]), info, res, '| total gain', gain, '| score', sum(len(S[q]) for q in P), flush=True)
print('done, gain', gain, 'score', sum(len(S[q]) for q in P))""")
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                       "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
    os.makedirs(out, exist_ok=True)
    json.dump(nb, open(os.path.join(out, f"{a.slug}.ipynb"), "w", encoding="utf-8"))
    ds = [d for d in (a.state, a.alts) if d]
    meta = {"id": f"{a.user}/{a.slug}", "title": a.slug, "code_file": f"{a.slug}.ipynb", "language": "python",
            "kernel_type": "notebook", "is_private": True, "enable_gpu": False, "enable_tpu": a.accel == "tpu",
            "enable_internet": True, "dataset_sources": ds, "competition_sources": ["santa-2026"],
            "kernel_sources": [], "model_sources": []}
    json.dump(meta, open(os.path.join(out, "kernel-metadata.json"), "w"), indent=1)
    print("written", out)


if __name__ == "__main__":
    main()
