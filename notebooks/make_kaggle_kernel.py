"""Build a self-contained private Kaggle kernel (code embedded, no internet needed) and its metadata.

  python notebooks/make_kaggle_kernel.py --user <kaggle user> [--state <user>/<dataset>] [--hours 11.3]
  kaggle kernels push -p build/kaggle_kernel
"""
import argparse
import base64
import json
import os
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["train.py", "elf/__init__.py", "elf/sim.py", "engines/triwalk.cpp", "build_engines.sh", "data/priority.csv"] +     sorted("engines/wangjakie/" + f for f in os.listdir(os.path.join(ROOT, "engines", "wangjakie")) if f.endswith((".cpp", ".inc")))
SLUG = "santa26-elf-train"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True)
    ap.add_argument("--state", default="", help="dataset with best.csv from previous runs")
    ap.add_argument("--hours", type=float, default=11.3)
    ap.add_argument("--secs", type=float, default=30)
    ap.add_argument("--slug", default=SLUG)
    ap.add_argument("--shard", default="0/1", help="i/n: this kernel only anneals puzzles with index % n == i")
    ap.add_argument("--accel", choices=["cpu", "tpu"], default="cpu", help="tpu: TPU VM session, used for its many host CPU cores")
    ap.add_argument("--out", default=os.path.join(ROOT, "build/kaggle_kernel"))
    a = ap.parse_args()

    blob = {f: open(os.path.join(ROOT, f), encoding="utf-8").read() for f in FILES}
    payload = base64.b64encode(zlib.compress(json.dumps(blob).encode(), 9)).decode()

    cells = []

    def md(s):
        cells.append({"cell_type": "markdown", "metadata": {}, "source": s})

    def code(s):
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s})

    md("# Santa 2026 – Elf Calculator: training run\nAnneals the best known programs (engine `triwalk`, goodpjw2008, Apache-2.0) "
       "and keeps every strictly shorter, replay-verified program. Output: `best.csv`, `submission.csv`.")
    code(f"HOURS = {a.hours}\nSECS = {a.secs}\nSHARD = '{a.shard}'\nPAYLOAD = '{payload}'")
    code("""import os, glob, json, zlib, base64, subprocess, sys
W = '/kaggle/working'; SRC = '/tmp/elf'
for name, text in json.loads(zlib.decompress(base64.b64decode(PAYLOAD))).items():
    os.makedirs(os.path.dirname(f'{SRC}/{name}'), exist_ok=True)
    open(f'{SRC}/{name}', 'w').write(text)
os.makedirs(f'{SRC}/bin', exist_ok=True)
print(subprocess.run(['bash', f'{SRC}/build_engines.sh'], capture_output=True, text=True).stdout)
find = lambda n: sorted(glob.glob(f'/kaggle/input/**/{n}', recursive=True))
puzzles = sorted(find('puzzles.csv'), key=lambda h: not h.endswith('/santa-2026/puzzles.csv'))[0]
bases = find('best.csv') + find('best_programs.csv')
print(puzzles, bases, os.cpu_count())""")
    code("""cmd = [sys.executable, f'{SRC}/train.py', '--puzzles', puzzles, '--base', *bases, '--best', f'{W}/best.csv',
       '--submission', f'{W}/submission.csv', '--exe', f'{SRC}/bin/triwalk', '--jobs', str(os.cpu_count()),
       '--secs', str(SECS), '--hours', str(HOURS), '--shard', SHARD, '--wj-dir', f'{SRC}/bin']
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
for line in p.stdout: print(line, end='', flush=True)
print('exit', p.wait())""")
    code("""sys.path.insert(0, SRC)
from elf.sim import load_puzzles, load_submission, score
print('final score (replayed):', score(load_puzzles(puzzles), load_submission(f'{W}/submission.csv')))""")

    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                       "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
    os.makedirs(a.out, exist_ok=True)
    json.dump(nb, open(os.path.join(a.out, f"{a.slug}.ipynb"), "w", encoding="utf-8"))
    ds = ["asteriospanoras/santa-2026-elf-programs-and-experiments"] + ([a.state] if a.state else [])
    meta = {"id": f"{a.user}/{a.slug}", "title": a.slug, "code_file": f"{a.slug}.ipynb", "language": "python",
            "kernel_type": "notebook", "is_private": True, "enable_gpu": False, "enable_tpu": a.accel == "tpu",
            "enable_internet": a.accel == "tpu", "dataset_sources": ds, "competition_sources": ["santa-2026"],
            "kernel_sources": [], "model_sources": []}
    json.dump(meta, open(os.path.join(a.out, "kernel-metadata.json"), "w"), indent=1)
    print("written", a.out)


if __name__ == "__main__":
    main()
