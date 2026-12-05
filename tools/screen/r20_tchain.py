import sys; sys.path[:0]=['tools/screen']
from common import *
from collections import Counter
c=Counter(); tot=Counter()
for pid,p in P.items():
    f=FAM.get(pid); T=set(p['targets']); r=list(p['start'])+[]
    reg=dict(); vals={}
    regs=[None]*p['registers']
    for i,v in enumerate(p['start']): regs[i]=v
    for op,a,b,d in S[pid]:
        x,y=regs[a],regs[b]
        v={'+':x+y,'-':x-y,'*':x*y,'/':x//y if y else 0}[op]
        if v in T:
            tot[f]+=1
            if x in T or y in T: c[f]+=1
        regs[d]=v
for f in tot: print(f, 'target ops',tot[f],'using another target as operand %.1f%%'%(100*c[f]/tot[f]))
