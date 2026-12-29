"""MR-32 step 2: fit (d,c) by group on 2023-24 (regime t2324, scored on 2025) and 2023-25 (regime t2325, frozen for 2026). No 2025/2026 arm scoring here.
Delta constants = in-sample gap on the TRAINING seasons only. Run from repo root."""
import sys,json,os; sys.path.insert(0,'research/model_continuous/nfl_dud_mixture_2026-12-04')
from nlib import *
from multiprocessing import Pool
T=train_frames()
REG={'t2324':[2023,2024],'t2325':[2023,2024,2025]}
MINN=400
def job(a):
    regime,mk,key,grp=a; d=T[mk]; d=d[d.season.isin(REG[regime] if key!='season' else [grp])]
    if key=='group': d=d[d.grp==grp]
    elif key=='fav': d=d[d.fav=='fav']
    r=r_for(d.line.values,mk,regime if key!='season' else 't2324')
    f=fit_dc(d.line.values,d.p.values,r,d.actual.values); f['grp']=grp; return (regime,mk,key,grp,f)
jobs=[]
for regime in REG:
    for mk in MKS:
        d=T[mk][T[mk].season.isin(REG[regime])]
        jobs.append((regime,mk,'all','ALL')); jobs.append((regime,mk,'fav','FAV'))
        for g,n in d.grp.value_counts().items():
            if n>=MINN: jobs.append((regime,mk,'group',g))
for mk in MKS:
    for s in (2023,2024,2025): jobs.append(('t2324',mk,'season',s))
with Pool(3) as p: res=p.map(job,jobs,chunksize=1)
OUT={reg:{mk:dict(groups={},all=None,fav=None,stab={}) for mk in MKS} for reg in REG}
for regime,mk,key,grp,f in res:
    if key=='group': OUT[regime][mk]['groups'][grp]=f
    elif key=='all': OUT[regime][mk]['all']=f
    elif key=='fav': OUT[regime][mk]['fav']=f
    else: OUT['t2324'][mk]['stab'][str(grp)]=f
# in-sample deltas (training seasons only)
for regime in REG:
    for mk in MKS:
        d=T[mk][T[mk].season.isin(REG[regime])]; P=OUT[regime][mk]
        L=build_legs(d,mk,regime,P)
        gm,nm=hitgap(L.pM.values,L.y.values); gp,npl=hitgap(L.pP.values,L.y.values)
        # fav-refit in-sample delta not needed: MIX_FAV uses delta_mix of market
        P['insample']=dict(gap_mix=gm,n_mix=nm,gap_plain=gp,n_plain=npl,delta_mix=in_sample_delta(gm),delta_plain=in_sample_delta(gp))
        print(regime,mk,'groups',{g:(round(v['d'],4),round(v['c'],3),v['n']) for g,v in P['groups'].items()},'all',(round(P['all']['d'],4),round(P['all']['c'],3)),'fav',(round(P['fav']['d'],4),round(P['fav']['c'],3)),'insample',{k:round(v,4) for k,v in P['insample'].items()},flush=True)
json.dump(OUT,open(D+'fit_params.json','w'),indent=1)
