import json, sys
cells = []
def md(s): cells.append({"cell_type":"markdown","metadata":{},"source":s})
def code(s): cells.append({"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":s})
md("""# Santa 2026 – Elf Calculator: auto-training notebook

Anneals the best known program of every puzzle and keeps every strictly shorter, replay-verified result.
It stops on its own when the time budget runs out, or (with Kaggle API secrets) as soon as our total would rank in the top `STOP_RANK` — then training continues by hand.

**Inputs to attach**
* competition `santa-2026`
* dataset `asteriospanoras/santa-2026-elf-programs-and-experiments` (public best programs, Apache-2.0)
* optional: your own dataset holding `best.csv` from the previous run (chaining)

**Optional secrets** (Add-ons → Secrets): `KAGGLE_USERNAME`, `KAGGLE_KEY` to enable the leaderboard stop rule.

Engine: `triwalk` by goodpjw2008 (Apache-2.0), see `engines/NOTICE.md`.""")
code("""HOURS     = 11.3      # Kaggle sessions stop at 12 h
SECS      = 30        # seconds per anneal run
STOP_RANK = 3         # stop when our total <= score of this leaderboard place (needs secrets); 0 = off
TEAM_NAME = ''        # our team name on the leaderboard, excluded from the comparison
REPO      = 'https://github.com/KenyaWashed/kaggle_competition_elf_calculator'""")
code("""import os, glob, subprocess, shutil, sys
W = '/kaggle/working'
def find(name):
    hits = sorted(glob.glob(f'/kaggle/input/**/{name}', recursive=True))
    return hits
# code: from the repo (internet on), else from an attached copy of the repo
src = f'{W}/elf_repo'
if not os.path.exists(src):
    r = subprocess.run(['git', 'clone', '--depth', '1', REPO, src], capture_output=True, text=True)
    if r.returncode:
        hit = find('train.py')
        assert hit, 'no internet and no attached copy of the repo: attach it as a dataset'
        shutil.copytree(os.path.dirname(hit[0]), src)
print(os.listdir(src))""")
code("""os.makedirs(f'{src}/bin', exist_ok=True)
subprocess.run(['g++', '-O3', '-march=native', '-std=c++20', '-o', f'{src}/bin/triwalk', f'{src}/engines/triwalk.cpp'], check=True)
puzzles = sorted(find('puzzles.csv'), key=lambda h: not h.endswith('/santa-2026/puzzles.csv'))[0]
bases = find('best_programs.csv') + find('best.csv') + find('submission.csv')
print('puzzles:', puzzles); print('bases:', bases)""")
code("""try:
    from kaggle_secrets import UserSecretsClient
    s = UserSecretsClient()
    os.environ['KAGGLE_USERNAME'] = s.get_secret('KAGGLE_USERNAME')
    os.environ['KAGGLE_KEY'] = s.get_secret('KAGGLE_KEY')
    print('kaggle secrets loaded: leaderboard stop rule on')
except Exception as e:
    print('no kaggle secrets: running for the full time budget', repr(e)[:100])""")
code("""cmd = [sys.executable, f'{src}/train.py', '--puzzles', puzzles, '--base', *bases,
       '--best', f'{W}/best.csv', '--submission', f'{W}/submission.csv', '--exe', f'{src}/bin/triwalk',
       '--jobs', str(os.cpu_count()), '--secs', str(SECS), '--hours', str(HOURS)]
if STOP_RANK: cmd += ['--stop-rank', str(STOP_RANK)]
if TEAM_NAME: cmd += ['--team', TEAM_NAME]
print(' '.join(cmd))
p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
for line in p.stdout: print(line, end='')
p.wait()""")
code("""sys.path.insert(0, src)
from elf.sim import load_puzzles, load_submission, score
print('final score (replayed):', score(load_puzzles(puzzles), load_submission(f'{W}/submission.csv')))
shutil.rmtree(src, ignore_errors=True)   # keep only best.csv / submission.csv as output""")
nb = {"cells":cells,"metadata":{"kernelspec":{"display_name":"Python 3","language":"python","name":"python3"},"language_info":{"name":"python"}},"nbformat":4,"nbformat_minor":5}
json.dump(nb, open(sys.argv[1],"w",encoding="utf-8"), indent=1, ensure_ascii=False)
