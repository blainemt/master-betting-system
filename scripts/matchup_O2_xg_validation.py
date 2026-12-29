"""Auxiliary held-later shot-quality validation; never betting promotion."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS','1')
import sys,json,math
from pathlib import Path
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
from matchup_O2_replay import read,paths,OUT
from engine.matchup.nhl_O2_features import XG,shots,ptday
import numpy as np

def main():
    saved=json.load(open(OUT/'O2_XG_FIT.json'));x=XG();x.total=saved['total'];x.max_date=saved['max_date']
    for k,v in saved['cells']:x.cells[tuple(k)]=v
    for k,v in saved['parents']:x.parents[tuple(k)]=v
    base=(x.total[0]+10)/(x.total[1]+100);records=defaultdict(list);bins=defaultdict(lambda:np.zeros((10,3)));sources=defaultdict(set);excluded=defaultdict(int)
    for p in paths('pbp'):
        d=read(p);day=ptday(d)
        if d.get('gameState') not in ('OFF','FINAL') or not ('2025-07-01'<=day<='2026-10-29'):continue
        season='2025-26' if day<'2026-07-01' else '2026-27';score=np.zeros(3);n=0
        for s in shots(d):
            prob=x.predict(s['key']);y=s['goal'];n+=1
            score[0]+=(base-y)**2-(prob-y)**2
            score[1]+=-y*math.log(base)-(1-y)*math.log1p(-base)+y*math.log(prob)+(1-y)*math.log1p(-prob)
            k=min(9,int(prob*10));bins[season][k]+=[1,prob,y]
        score[2]=n;records[season].append(score);sources[season].add(day)
        validplays=sum(e.get('typeDescKey') in ('goal','shot-on-goal') and e.get('periodDescriptor',{}).get('periodType')!='SO' for e in d.get('plays',[]))
        excluded[season]+=validplays-n
    report={}
    for season,rs in records.items():
        z=np.asarray(rs);rng=np.random.default_rng(103022);draws=[]
        for _ in range(50):
            ix=rng.integers(0,len(z),(100,len(z)));a=z[ix].sum(1);draws.append(a[:,:2]/a[:,2,None])
        v=np.concatenate(draws);b=bins[season];valid=b[:,0]>0
        report[season]=dict(n_shots=int(z[:,2].sum()),games=len(z),dates=len(sources[season]),excluded_unlocated_or_empty_net=excluded[season],gain={key:dict(gain=float(z[:,i].sum()/z[:,2].sum()),ci95=np.quantile(v[:,i],[.025,.975]).tolist()) for i,key in enumerate(('brier','ll'))},ece=float((abs(b[valid,1]-b[valid,2])).sum()/b[:,0].sum()),deciles=[dict(lo=i/10,hi=(i+1)/10,n=int(a[0]),pred=float(a[1]/a[0]) if a[0] else None,hit=float(a[2]/a[0]) if a[0] else None) for i,a in enumerate(b)])
        print('xG auxiliary',season,report[season]['n_shots'],report[season]['gain'],flush=True)
    (OUT/'O2_XG_VALIDATION.json').write_text(json.dumps(dict(results=report,fit_max=x.max_date,baseline=base,draws=5000,label='Located on-target shot model vs frozen train league goal rate; not current betting incumbent or all-attempt xG'),indent=2))
if __name__=='__main__':main()
