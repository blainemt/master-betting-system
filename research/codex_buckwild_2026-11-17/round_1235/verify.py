#!/usr/bin/env python3
"""Independent event sampling, score-equation fit and result reconciliation."""
import hashlib, gzip, json, math, sys
from pathlib import Path
import numpy as np
from scipy.optimize import root
from scipy.special import expit,logit
P=Path(__file__).resolve().parent; R=P.parents[2]; sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob,load_params
out=json.loads((P/'results.json').read_text()); params=load_params()
assert out['engine_sha256']==hashlib.sha256((R/'engine/alt_ladder.py').read_bytes()).hexdigest()
assert out['parameters_sha256']==hashlib.sha256((R/'data/engine/alt_ladder_v1.json').read_bytes()).hexdigest()
assert out['protocol_sha256']==hashlib.sha256((P/'PREREG.md').read_bytes()).hexdigest()
pool={}; controls=[]
for rel,h in out['source_hashes'].items():
    path=R/rel; assert hashlib.sha256(path.read_bytes()).hexdigest()==h
    date=path.parent.name
    with gzip.open(path,'rt') as f: data=json.load(f)
    for x in data:
        if not str(x.get('market','')).startswith('PROP:') or x.get('grade') not in ('win','loss'):continue
        try:p=float(x['model_p']); a=float(x['ask'])
        except (ValueError,TypeError,KeyError):continue
        if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1):continue
        key=date+':'+x['ticker'].split('-')[1]
        z=(hashlib.sha256(f"1235|{date}|{x['ticker']}|{x['side']}".encode()).hexdigest(),x,date,key,p,a)
        if p>.9:
            if key not in pool or z[0]<pool[key][0]:pool[key]=z
        elif date>='2026-11-19' and .7<=p<=.9:controls.append(z)
selected=list(pool.values()); selected.sort(key=lambda x:(x[2],x[3]))
assert len({z[3] for z in selected})==len(selected)
y=[]; aa=[]; qq=[]; cc=[]; dates=[]; predicted_keys=[]; max_delta=0.
for day in range(19,28):
    date=f'2026-11-{day:02d}'; train=[z for z in selected if z[2]<date]; test=[z for z in selected if z[2]==date]
    def matrix(rs):
        a=np.clip([z[5] for z in rs],.001,.999); p=np.clip([z[4] for z in rs],.001,.999)
        return logit(a),np.column_stack((np.ones(len(rs)),logit(p)-logit(a))),np.array([int(z[1]['grade']=='win') for z in rs])
    off,X,yy=matrix(train)
    def grad(b):return X.T@(expit(off+X@b)-yy)+10*b
    sol=root(grad,[0.,0.],tol=1e-10)
    assert np.max(np.abs(grad(sol.x)))<1e-8
    f=out['fit_by_date'][date]; max_delta=max(max_delta,float(np.max(np.abs(sol.x-[f['a'],f['b']])))); assert len(train)==f['train_n'] and len(test)==f['test_n']
    toff,tX,ty=matrix(test); pp=expit(toff+tX@sol.x)
    for z,pv in zip(test,pp):
        _,x,d,key,p,a=z; y.append(int(x['grade']=='win')); aa.append(a); qq.append(pv); dates.append(d)
        cc.append(cal_prob(p,a,x['league'],x['market'],params)); predicted_keys.append((d,key,x['ticker'],x['side'],z[0]))
assert max_delta<2e-7
saved=sorted((x['date'],x['event'],x['ticker'],x['side'],x['rank']) for x in out['selected_keys'])
assert sorted(predicted_keys)==saved
Y=np.array(y); A=np.array(aa); Q=np.array(qq); C=np.array(cc)
def ll(p):return np.mean(-Y*np.log(np.clip(p,.001,.999))-(1-Y)*np.log1p(-np.clip(p,.001,.999)))
s=out['high_tail']; assert len(y)==s['n']==124 and sum(y)==s['wins']==105
for name,p in [('ask',A),('candidate',Q),('incumbent',C)]:
    assert abs(ll(p)-s['models'][name]['logloss'])<1e-9
    assert abs(np.mean((p-Y)**2)-s['models'][name]['brier'])<1e-9
cost=sum(float(a)+math.ceil(100*.07*float(a)*(1-float(a))-1e-12)/100 for a in A)
assert abs(cost-s['paper_0']['cost'])<1e-9
assert len(controls)==out['control_bands']['70_to_90']['n'] and sum(z[1]['grade']=='win' for z in controls)==out['control_bands']['70_to_90']['wins']
assert sum(v['n'] for v in out['sports'].values())==len(y)==sum(v['n'] for v in out['markets'].values())
(P/'verification.json').write_text(json.dumps({'status':'PASS','independent_score_equations_max_coefficient_delta':max_delta,'n':len(y),'wins':int(sum(y)),'unique_proxy_events':len(set(z[1] for z in saved)),'total_cost':cost,'controls_n':len(controls),'limitations':'Does not authenticate timestamps, true event identities, settlement rules, fees or fills.'},indent=2)+'\n')
print((P/'verification.json').read_text())
