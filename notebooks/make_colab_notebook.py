"""Build notebooks/santa26_colab_train.ipynb: anneal on Google Colab CPUs, sync results through Kaggle datasets.

The notebook needs Colab secrets KAGGLE_USERNAME and KAGGLE_KEY (key icon in the left sidebar). It downloads the
puzzles and our latest merged state (private dataset <user>/santa26-elf-state), anneals with every Colab core, and
every SYNC_MIN minutes publishes best.csv as a new version of the private dataset <user>/santa26-elf-colab, which
notebooks/scheduler.py merges on its next pass.

  python notebooks/make_colab_notebook.py
"""
import base64
import json
import os
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["train.py", "elf/__init__.py", "elf/sim.py", "engines/triwalk.cpp"]


def main():
    blob = {f: open(os.path.join(ROOT, f), encoding="utf-8").read() for f in FILES}
    payload = base64.b64encode(zlib.compress(json.dumps(blob).encode(), 9)).decode()
    cells = []

    def md(s):
        cells.append({"cell_type": "markdown", "metadata": {}, "source": s})

    def code(s):
        cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s})

    md("# Santa 2026 – Elf Calculator: Colab CPU training\n"
       "1. Add Colab secrets `KAGGLE_USERNAME` and `KAGGLE_KEY` (key icon on the left, enable notebook access).\n"
       "2. Runtime → Run all. Keep the tab open; it runs up to `HOURS` and syncs results to Kaggle every `SYNC_MIN` minutes.\n\n"
       "Engine: `triwalk` by goodpjw2008 (Apache-2.0).")
    code(f"HOURS = 11.5\nSECS = 300\nSYNC_MIN = 30\nPAYLOAD = '{payload}'")
    code("""import os, json, zlib, base64, subprocess, sys, time, shutil, threading
from google.colab import userdata
os.environ['KAGGLE_USERNAME'] = userdata.get('KAGGLE_USERNAME')
os.environ['KAGGLE_KEY'] = userdata.get('KAGGLE_KEY')
USER = os.environ['KAGGLE_USERNAME']
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-U', 'kaggle'], check=True)
SRC = '/content/elf'; W = '/content/work'
for name, text in json.loads(zlib.decompress(base64.b64decode(PAYLOAD))).items():
    os.makedirs(os.path.dirname(f'{SRC}/{name}'), exist_ok=True)
    open(f'{SRC}/{name}', 'w').write(text)
os.makedirs(f'{SRC}/bin', exist_ok=True); os.makedirs(W, exist_ok=True)
subprocess.run(['g++', '-O3', '-march=native', '-std=c++20', '-o', f'{SRC}/bin/triwalk', f'{SRC}/engines/triwalk.cpp'], check=True)
from kaggle.api.kaggle_api_extended import KaggleApi
api = KaggleApi(); api.authenticate()
api.competition_download_file('santa-2026', 'puzzles.csv', path=W, quiet=True)
if os.path.exists(f'{W}/puzzles.csv.zip'):
    import zipfile; zipfile.ZipFile(f'{W}/puzzles.csv.zip').extractall(W)
api.dataset_download_files(f'{USER}/santa26-elf-state', path=f'{W}/state', unzip=True, quiet=True)
print('cores:', os.cpu_count(), '| files:', os.listdir(W), os.listdir(f'{W}/state'))""")
    code("""SYNC = f'{W}/sync'
os.makedirs(SYNC, exist_ok=True)
json.dump({'title': 'santa26-elf-colab', 'id': f'{USER}/santa26-elf-colab', 'licenses': [{'name': 'CC0-1.0'}]},
          open(f'{SYNC}/dataset-metadata.json', 'w'))
def publish():
    if not os.path.exists(f'{W}/best.csv'): return
    shutil.copy(f'{W}/best.csv', f'{SYNC}/best.csv')
    try:
        try:
            api.dataset_status(f'{USER}/santa26-elf-colab')
            api.dataset_create_version(SYNC, version_notes=time.strftime('%H:%M'), quiet=True)
        except Exception:
            api.dataset_create_new(SYNC, public=False, quiet=True)
        print('[sync] best.csv published', flush=True)
    except Exception as e:
        print('[sync] failed', repr(e)[:150], flush=True)
stop = threading.Event()
def syncer():
    while not stop.wait(SYNC_MIN * 60): publish()
threading.Thread(target=syncer, daemon=True).start()
cmd = [sys.executable, f'{SRC}/train.py', '--puzzles', f'{W}/puzzles.csv', '--base', f'{W}/state/best.csv',
       '--best', f'{W}/best.csv', '--submission', f'{W}/submission.csv', '--exe', f'{SRC}/bin/triwalk',
       '--jobs', str(os.cpu_count()), '--secs', str(SECS), '--hours', str(HOURS)]
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
for line in p.stdout: print(line, end='', flush=True)
p.wait(); stop.set(); publish()""")
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "name": "python3"},
                                       "language_info": {"name": "python"}, "colab": {"provenance": []}},
          "nbformat": 4, "nbformat_minor": 0}
    out = os.path.join(ROOT, "notebooks", "santa26_colab_train.ipynb")
    json.dump(nb, open(out, "w", encoding="utf-8"))
    print("written", out)


if __name__ == "__main__":
    main()
