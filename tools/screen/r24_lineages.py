# R24/R25: cross-lineage pool. Collect distinct public programs (harvest) within best+SLACK per puzzle, pick puzzles
# with the most lineages that differ from the best (value-set overlap), pickle {pid: [best, alt1, ...]}.
import sys, glob, pickle; sys.path.insert(0, 'tools/screen')
from common import *
from elf.sim import load_submission
slack, n = int(sys.argv[1]), int(sys.argv[2])
pool = {k: [] for k in P}
for f in glob.glob('external/harvest/**/*.csv', recursive=True):
    try: sub = load_submission(f)
    except Exception: continue
    for k, pr in sub.items():
        if k in P and len(pr) <= len(S[k]) + slack: pool[k].append(pr)
out = {}
for k in P:
    bv = set(values(P[k], S[k])); seen = []; cand = []
    for pr in pool[k]:
        try: v = frozenset(values(P[k], pr))
        except Exception: continue
        if v in seen or not check(P[k], pr)[0]: continue
        seen.append(v); ov = len(v & bv) / max(1, len(bv))
        if ov < 0.6: cand.append((ov, pr))
    if cand: out[k] = [S[k]] + [pr for _, pr in sorted(cand, key=lambda c: c[0])[:6]]
top = sorted(out, key=lambda k: -len(out[k]))[:n]
print('puzzles with other lineages', len(out), 'top', [(k, len(out[k]) - 1) for k in top])
pickle.dump({k: out[k] for k in top}, open('work/r24_pool.pkl', 'wb'))
