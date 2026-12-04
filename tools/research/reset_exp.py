# Compare triwalk restart settings on the same puzzles. Usage: python3 reset_exp.py SECS
import sys, csv, random, subprocess, itertools
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from elf.sim import load_puzzles, load_submission, check
from train import encode, parse_results
SECS = int(sys.argv[1])
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/local_best.csv')
fam = {r['id']: r['fam'] for r in csv.DictReader(open('external/santa_pub/ds_tri/families.csv'))}
rnd = random.Random(5)
ids = rnd.sample(sorted([k for k in P if fam[k] == 'independent'], key=lambda k: -len(S[k]))[:60], 4) + \
      rnd.sample([k for k in P if fam[k] == 'mixed'], 2)
CF = {'A_reset5': '--cap 2 --T 0.2 --rb 0.85 --deep 0.4',
      'B_reset60': '--cap 2 --T 0.2 --rb 0.85 --deep 0.4 --reset 60',
      'C_cycles': '--rb 0.85 --deep 0.4 --pu0 0.02 --pu1 0.0005 --cycles 3',
      'D_hot': '--cap 3 --T 0.35 --rb 0.85 --deep 0.4 --reset 120'}
def job(a):
    name, k = a
    cmd = ['bin/triwalk', '--time', str(SECS), '--seed', '17'] + CF[name].split()
    r = subprocess.run(cmd, input=encode(k, P[k], S[k]), capture_output=True, text=True)
    best = len(S[k]); eq = 0
    for pid, prog in parse_results(r.stdout):
        if check(P[k], prog)[0]:
            best = min(best, len(prog))
    res = (name, k, fam[k], len(S[k]), best, r.stderr.strip().splitlines()[-1:] )
    print(*res, flush=True); return res
with ThreadPoolExecutor(6) as ex:
    out = list(ex.map(job, itertools.product(CF, ids)))
for n in CF:
    print(n, 'gain', sum(o[3] - o[4] for o in out if o[0] == n))
