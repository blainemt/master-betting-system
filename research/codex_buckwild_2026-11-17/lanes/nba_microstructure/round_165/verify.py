#!/usr/bin/env python3
import sys,json,gzip,math
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[5]
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob,load_params
OUT=Path(__file__).resolve().parent
saved=json.loads((OUT/'results.json').read_text()); params=load_params(); data=[]
for day in range(6,28):
    date=f'2026-11-{day:02d}'
    paths=list((ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'/date).glob('leg_grades*.json.gz'))
    if not paths: continue
    assert len(paths)==1
    with gzip.open(paths[0],'rt') as f: source=json.load(f)
    for r in source:
        if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
        try: p,a=float(r['model_p']),float(r['ask'])
        except (KeyError,ValueError,TypeError): continue
        if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
        data.append((date,p,a,int(r['grade']=='win'),cal_prob(p,a,r['league'],r['market'],params),date+':'+r['ticker'].split('-')[1]))
def prob(p,a,w): return np.clip(p+w*np.minimum(1,np.maximum(0,(p-.9)/.05))*(a-p),.001,.999)
def loss(q,y):
    q=np.clip(q,.001,.999)
    return -np.mean(y*np.log(q)+(1-y)*np.log1p(-q))
def near(a,b): assert abs(a-b)<1e-9,(a,b)
alltest=[]; max_grid_regret=0.
for day in range(19,28):
    date=f'2026-11-{day:02d}'; tr=[r for r in data if r[0]<date and r[1]>.9]
    p=np.array([r[1] for r in tr]);a=np.array([r[2] for r in tr]);y=np.array([r[3] for r in tr]);w=saved['fits'][date]['weight']
    # Dense full-range grid provides an independent optimizer and checks global alternatives.
    grid=np.linspace(-1,2,30001); best=1e100; bestw=None
    for chunk in np.array_split(grid,301):
        q=np.clip(p[None,:]+chunk[:,None]*np.minimum(1,(p-.9)/.05)[None,:]*(a-p)[None,:],.001,.999)
        obj=-(y[None,:]*np.log(q)+(1-y[None,:])*np.log1p(-q)).mean(axis=1)
        k=int(np.argmin(obj))
        if obj[k]<best: best=float(obj[k]);bestw=float(chunk[k])
    fitted=loss(prob(p,a,w),y); max_grid_regret=max(max_grid_regret,fitted-best)
    assert fitted<=best+1e-8,(date,w,bestw,fitted,best)
    for r in data:
        if r[0]==date and r[1]>.9: alltest.append((*r,float(prob(r[1],r[2],w))))
assert len(alltest)==731 and sum(r[3] for r in alltest)==608 and len({r[5] for r in alltest})==124
y=np.array([r[3] for r in alltest]);a=np.array([r[2] for r in alltest]);c=np.array([r[6] for r in alltest]);inc=np.array([r[4] for r in alltest]);raw=np.array([r[1] for r in alltest]); high=saved['bands']['high']
for name,q in [('raw',raw),('ask',a),('incumbent',inc),('candidate',c)]:
    near(loss(q,y),high[name]['logloss']);near(float(np.mean((q-y)**2)),high[name]['brier']);near(float(np.mean(y-q)),high[name]['hit_minus_p'])
fee=np.ceil(100*.07*a*(1-a)-1e-12)/100
select=c>a+fee
near(float((y[select]-a[select]-fee[select]).sum()),saved['selected']['paper']['net'])
assert int(select.sum())==saved['selected']['paper']['n'] and int(y[select].sum())==saved['selected']['paper']['wins']
result={'passed':True,'high_n':len(y),'high_wins':int(y.sum()),'proxy_game_count':len({r[5] for r in alltest}),'selected_n':int(select.sum()),'maximum_grid_regret':max_grid_regret,'note':'Independent reconstruction and dense full-interval grid. Does not authenticate inputs, quote timing, settlement or fills.'}
(OUT/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
