#!/usr/bin/env python3
"""Round 024 EXPLORATORY (not preregistered): is the CM/HY big-band edge within-game correlation?
Shuffle NO outcomes across games within (date, series, ask band) -> keeps every leg's marginal win rate, breaks same-game co-movement. Rerun CM/HY at 250/500/1000x."""
import numpy as np, pandas as pd, sys
sys.path.insert(0,'.')
import run_r024 as M
out=[]
for rep in range(3):
    rg=np.random.default_rng(900+rep)
    for b in ['CM','HY','HYA']:
        x=M.PF[b].copy(); x['ab']=pd.cut(x.no_ask,[.80,.84,.88,.92,.97],include_lowest=True)
        x['y']=x.groupby(['date','series','ab'],observed=True).y.transform(lambda v: rg.permutation(v.values))
        M.POOL[b]={(dt,g):(gg.no_ask.values.astype(float),gg.y.values.astype(int),gg.tier.values.astype(int),gg.cat.values.astype(int)) for (dt,g),gg in x.groupby(['date','gid'])}
    t,F=M.simulate((24,['CM','HY','HYA'],[250,500,1000]))
    for b in ['CM','HY','HYA']:
        for band in [250,500,1000]:
            s=t[(t.build==b)&(t.band==band)]
            if len(s)==0: continue
            Rv,rc=M.ratio(s,'hit','imp'); out.append((rep,b,band,len(s),int(s.hit.sum()),Rv,rc[0],rc[1]))
o=pd.DataFrame(out,columns=['rep','build','band','n','hits','R','lo','hi'])
txt='## EXPLORATORY within-game shuffle (marginals kept, same-game correlation broken), seed 24 draws, 3 shuffles\n'+o.to_string(index=False)+'\n\nmean R by build/band:\n'+o.groupby(['build','band']).R.mean().round(2).to_string()
print(txt); open('explore_shuffle.txt','w').write(txt+'\n')
