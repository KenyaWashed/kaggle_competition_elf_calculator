"""Build one private Kaggle CPU kernel that runs gcg_driver.py (R38, slow cooling from rough starts) on a shard.

  python notebooks/make_gcg_kernel.py --user <kaggle user> --engine <folder with gcg.cpp> --shard 0/2 [--hours 11]
  kaggle kernels push -p build/santa26-elf-gcg0
Everything but puzzles.csv (competition source) is embedded: the engine (fleongg, Apache-2.0, with its license), our
driver, and our best programs of the shard's puzzles. No internet. Puzzles already in the run log are left out.
Outputs: best.csv (only the shard's puzzles; merged by the scheduler), gcg_runs.csv (one line per run).
"""
import argparse, base64, csv, glob, json, os, random, sys, zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from elf.sim import load_puzzles, load_submission  # noqa: E402

FILES = ["elf/__init__.py", "elf/sim.py", "train.py", "conex_driver.py", "gcg_driver.py", "engines/seqsyn.cpp"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--hours", type=float, default=11.0)
    ap.add_argument("--secs", type=int, default=600)
    ap.add_argument("--max-ratio", type=float, default=3.9)
    ap.add_argument("--min-len", type=int, default=40)
    ap.add_argument("--seed", type=int, default=100, help="shard i uses seed + i")
    ap.add_argument("--done", default=os.path.join(ROOT, "work/gcg_runs.csv"), help="leave out puzzles in this run log")
    ap.add_argument("--skip-next", type=int, default=0, help="also leave out the next N puzzles of the local driver (seed 1)")
    a = ap.parse_args()
    si, sn = map(int, a.shard.split("/"))
    slug = f"santa26-elf-gcg{si}"
    out = os.path.join(ROOT, "build", slug)
    P = load_puzzles(os.path.join(ROOT, "data/puzzles.csv"))
    best = load_submission(os.path.join(ROOT, "work/best.csv"))
    done = {r["id"] for r in csv.DictReader(open(a.done))} if os.path.exists(a.done) else set()
    ids = [k for k in P if a.min_len <= len(best[k]) < a.max_ratio * len(P[k]["targets"])]
    random.Random(1).shuffle(ids)   # same order as gcg_driver.py --seed 1
    ids = [k for k in ids if k not in done][a.skip_next:][si::sn]
    blob = {f: open(os.path.join(ROOT, f), encoding="utf-8").read() for f in FILES}
    for f in glob.glob(os.path.join(a.engine, "*")) + [os.path.join(a.engine, "..", "LICENSE")]:
        blob["gcg/" + os.path.basename(f)] = open(f, encoding="utf-8").read()
    blob["best.json"] = json.dumps({k: best[k] for k in ids})
    payload = base64.b64encode(zlib.compress(json.dumps(blob).encode(), 9)).decode()
    cells = []
    md = lambda s: cells.append({"cell_type": "markdown", "metadata": {}, "source": s})
    code = lambda s: cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s})
    md("# Santa 2026 – slow cooling from rough starts\nEngine `gcg` by fleongg (Apache-2.0), dataset "
       "`fleongg/santa-2026-slow-cooling-engine-and-programs`; starts and driver are ours. Every result is replayed.")
    code(f"HOURS = {a.hours}\nSECS = {a.secs}\nSEED = {a.seed + si}\nPAYLOAD = '{payload}'")
    code("""import os, sys, glob, json, zlib, base64, subprocess, csv
W = '/kaggle/working'; SRC = '/tmp/elf'
for name, text in json.loads(zlib.decompress(base64.b64decode(PAYLOAD))).items():
    os.makedirs(os.path.dirname(f'{SRC}/{name}'), exist_ok=True); open(f'{SRC}/{name}', 'w').write(text)
os.chdir(SRC); sys.path.insert(0, SRC); os.makedirs('bin', exist_ok=True)
from elf.sim import load_puzzles, check, write_submission
src = sorted(glob.glob('/kaggle/input/**/puzzles.csv', recursive=True), key=lambda h: not h.endswith('/santa-2026/puzzles.csv'))[0]
S = json.load(open('best.json')); csv.field_size_limit(10**9)
R = [r for r in csv.DictReader(open(src)) if r['id'] in S]
with open('puzzles.csv', 'w', newline='') as f:
    w = csv.DictWriter(f, R[0].keys()); w.writeheader(); w.writerows(R)
P = load_puzzles('puzzles.csv'); assert len(P) == len(S) and all(check(P[k], S[k])[0] for k in P)
write_submission(f'{W}/best.csv', S, sorted(P))
flags = open('/proc/cpuinfo').read(); arch = 'x86-64-v4' if 'avx512vl' in flags and 'avx512dq' in flags else 'x86-64-v3'
subprocess.run(['g++', '-O3', '-march=native', '-std=c++20', '-pthread', 'engines/seqsyn.cpp', '-o', 'bin/seqsyn'], check=True)
subprocess.run(['g++', '-O3', '-march=' + arch, '-std=c++20', '-pthread', 'gcg/gcg.cpp', '-o', 'bin/gcg'], check=True)
print(len(P), 'puzzles', sum(map(len, S.values())), 'instructions,', os.cpu_count(), 'cpus', arch, flush=True)""")
    code("""p = subprocess.Popen([sys.executable, '-u', 'gcg_driver.py', '--engine', 'gcg', '--puzzles', 'puzzles.csv', '--best', f'{W}/best.csv',
                      '--log', f'{W}/gcg_runs.csv', '--hours', str(HOURS), '--secs', str(SECS), '--jobs', str(os.cpu_count()),
                      '--max-ratio', '99', '--min-len', '0', '--seed', str(SEED)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
for line in p.stdout: print(line, end='', flush=True)
assert p.wait() == 0
print(open(f'{W}/gcg_runs.csv').read())""")
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                       "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
    os.makedirs(out, exist_ok=True)
    json.dump(nb, open(os.path.join(out, f"{slug}.ipynb"), "w", encoding="utf-8"))
    json.dump({"id": f"{a.user}/{slug}", "title": slug, "code_file": f"{slug}.ipynb", "language": "python",
               "kernel_type": "notebook", "is_private": True, "enable_gpu": False, "enable_tpu": False,
               "enable_internet": False, "dataset_sources": [], "competition_sources": ["santa-2026"],
               "kernel_sources": [], "model_sources": []}, open(os.path.join(out, "kernel-metadata.json"), "w"), indent=1)
    print("written", out, len(ids), "puzzles", len(payload) // 1024, "KB")


if __name__ == "__main__":
    main()
