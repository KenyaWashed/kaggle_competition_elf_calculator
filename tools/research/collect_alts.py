# Collect every valid known program per puzzle (harvest outputs, public datasets, our files) into work/alts.pkl.
import sys, os, csv, glob, json, pickle, collections
sys.path.insert(0, '.')
from elf.sim import load_puzzles, load_submission, check
csv.field_size_limit(2**31 - 1)
P = load_puzzles('data/puzzles.csv'); B = load_submission('work/best.csv')
files = [f for pat in ('external/harvest/**/*.csv', 'external/santa_pub/**/*.csv', 'work/*.csv') for f in glob.glob(pat, recursive=True)]
alts = collections.defaultdict(dict)
for f in files:
    try:
        with open(f, newline='', encoding='utf-8') as fh:
            r = csv.DictReader(fh)
            if not r.fieldnames or 'id' not in r.fieldnames or 'program' not in r.fieldnames: continue
            for row in r:
                k = row['id']
                if k not in P: continue
                try: prog = json.loads(row['program'])
                except Exception: continue
                if not isinstance(prog, list) or len(prog) > len(B[k]) + 25: continue
                key = json.dumps(prog, separators=(',', ':'))
                if key in alts[k]: continue
                if check(P[k], prog)[0]: alts[k][key] = prog
    except Exception as e:
        print('skip', f, e)
out = {k: list(v.values()) for k, v in alts.items()}
pickle.dump(out, open('work/alts.pkl', 'wb'))
n = [len(v) for v in out.values()]
print('files', len(files), 'puzzles', len(out), 'programs', sum(n), 'median per puzzle', sorted(n)[len(n)//2])
