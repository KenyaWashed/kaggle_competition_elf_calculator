import sys; sys.path[:0]=['tools/screen']
from common import *
from collections import Counter
starts=Counter(); vals={}
for pid,p in P.items():
    starts[tuple(sorted(p['start']))]+=1
    try: vals[pid]=set(values(p,S[pid]))-set(p['start'])
    except Exception as e: pass
print('distinct start sets',len(starts),'top',starts.most_common(3))
occ=Counter()
for s in vals.values(): occ.update(s)
for pid in PILOT+['scored_0848','scored_0917']:
    p=P[pid]; T=set(p['targets'])
    sh=[v for v in vals[pid] if occ[v]>1]
    tt=[t for t in T if occ[t]>1]
    print(pid,FAM.get(pid),'vals',len(vals[pid]),'shared w/ other puzzles',len(sh),'targets seen elsewhere',len(tt))
