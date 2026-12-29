#!/usr/bin/env python3
"""Equivalence check: original pandas cluster bootstrap (run_r017.py boot) vs numpy count bootstrap (run_r017_fast.py), B=1000, seed 17."""
import numpy as np, pandas as pd
df=pd.read_csv('rows_exposed.csv')
coh=df[(df.no_ask>=.60)&(df.no_ask<=.97)].copy().reset_index(drop=True)
B=1000
def pandas_boot(d,cluster,col):
    rng=np.random.default_rng(17); gs=d[cluster].unique(); idx={g:np.where(d[cluster].values==g)[0] for g in gs}; v=[]
    for _ in range(B):
        s=rng.choice(gs,len(gs)); ii=np.concatenate([idx[g] for g in s]); v.append(d[col].values[ii].mean())
    return np.percentile(v,[2.5,97.5])
def np_boot(d,cluster,col):
    u,c=np.unique(d[cluster].values,return_inverse=True); rng=np.random.default_rng(17)
    W=rng.multinomial(len(u),np.full(len(u),1/len(u)),size=B)
    n=np.bincount(c,minlength=len(u)); s=np.bincount(c,weights=d[col].values,minlength=len(u))
    return np.percentile((W@s)/(W@n),[2.5,97.5])
for f in ['NHL_AST_1','NHL_AST_2']:
    g=coh[coh.fam==f]
    for cl in ['gid','date']:
        print(f,cl,'pandas',np.round(pandas_boot(g,cl,'r')*100,2),'numpy',np.round(np_boot(g,cl,'r')*100,2))
