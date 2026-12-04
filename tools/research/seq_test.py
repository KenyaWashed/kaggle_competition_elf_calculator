# seqsyn from-scratch builds vs the frontier. usage: seq_test.py SECS ACT ORDER ids...
import sys, subprocess
sys.path.insert(0, '.')
from elf.sim import load_puzzles, load_submission, check
from train import encode, parse_results
secs, act, order = sys.argv[1:4]
P = load_puzzles('data/puzzles.csv'); S = load_submission('work/local_best.csv')
for k in sys.argv[4:]:
    r = subprocess.run(['bin/seqsyn', '--time', secs, '--act', act, '--order', order, '--seed', '3'], input=encode(k, P[k], []), capture_output=True, text=True)
    outs = parse_results(r.stdout)
    for pid, prog in outs:
        print(k, 'seqsyn', len(prog), 'best', len(S[k]), 'targets', len(P[k]['targets']), check(P[k], prog), r.stderr.strip()[-60:], flush=True)
    if not outs: print(k, 'no output', r.stderr[-300:])
