#!/usr/bin/env python3
"""Exposed expanding-date incumbent cap, Nov 6-27 only."""
import sys, json, gzip, hashlib, math
from pathlib import Path
from collections import Counter
import numpy as np
ROOT=Path(__file__).resolve().parents[5]
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob, load_params, PARAMS
OUT=Path(__file__).resolve().parent
BASE=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'
params=load_params()
assert params is not None
rows=[]; hashes={}; missing=[]; excluded=Counter()
for day in range(6,28):
    date=f'2026-11-{day:02d}'
    files=list((BASE/date).glob('leg_grades*.json.gz'))
    if not files:
        missing.append(date)
        if day>=19: raise RuntimeError(f'missing test date {date}')
        continue
    assert len(files)==1, (date,files)
    path=files[0]; hashes[str(path.relative_to(ROOT))]=hashlib.sha256(path.read_bytes()).hexdigest()
    with gzip.open(path,'rt') as f: source=json.load(f)
    seen=set()
    for r in source:
        key=(r.get('ticker'),r.get('side'))
        if key in seen: raise ValueError((date,key))
        seen.add(key)
        if not str(r.get('market','')).startswith('PROP:'):
            excluded['non_prop']+=1; continue
        if r.get('grade') not in ('win','loss'):
            excluded['non_binary']+=1; continue
        try: p,a=float(r['model_p']),float(r['ask'])
        except (KeyError,ValueError,TypeError): excluded['missing_probability']+=1; continue
        if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1):
            excluded['invalid_probability']+=1; continue
        ticker=str(r['ticker']).split('-')
        if len(ticker)<3: raise ValueError(r['ticker'])
        inc=cal_prob(p,a,r['league'],r['market'],params)
        if inc is None or not math.isfinite(inc): raise ValueError('incumbent missing')
        rows.append(dict(date=date, game=date+':'+ticker[1],sport=r['league'], market=r['market'],player=date+':'+ticker[1]+':'+ticker[2],p=p,ask=a,y=int(r['grade']=='win'),inc=float(inc)))


# Independent scalar loop checks every grid fit and scored high-tail prediction.
import json, math
R=json.loads((OUT/'results.json').read_text()); pred=[]
def objective(cap, training):
    z=0.0
    for r in training:
        q=min(max(min(r['inc'],cap),.001),.999); z-=math.log(q if r['y'] else 1-q)
    return z
def gridfit(training,center=None):
    best=math.inf; cap=None
    for i in range(500,1000):
        c=i/1000; v=objective(c,training)+(50*(c-center)**2 if center is not None else 0)
        if v<best-1e-10 or abs(v-best)<=1e-10: best=v; cap=c
    return cap
for day in range(19,28):
    date=f'2026-11-{day:02d}'; tr=[r for r in rows if r['date']<date and r['p']>.9]; c0=gridfit(tr)
    assert abs(c0-R['fits'][date]['pooled_incumbent_cap']['cap'])<1e-9
    for sport in {r['sport'] for r in rows if r['date']==date}:
        sub=[r for r in tr if r['sport']==sport]; cap=gridfit(sub,c0) if sub else c0
        assert abs(cap-R['fits'][date]['sport_caps'][sport]['cap'])<1e-9, (date,sport,cap)
        for r in rows:
            if r['date']==date and r['sport']==sport and r['p']>.9:
                t=r.copy();t['candidate']=min(r['inc'],cap);pred.append(t)
assert len(pred)==R['high']['n'] and sum(r['y'] for r in pred)==R['high']['wins']
for k in ('candidate','ask','inc'):
    name='incumbent' if k=='inc' else k
    loss=sum(-math.log(max(.001,min(.999,r[k])) if r['y'] else 1-max(.001,min(.999,r[k]))) for r in pred)/len(pred)
    assert abs(loss-R['high'][name]['logloss'])<1e-10
sel=[r for r in pred if r['candidate']>r['ask']+.07*r['ask']*(1-r['ask'])]
assert len(sel)==R['selected']['n'] and sum(r['y'] for r in sel)==R['selected']['wins']
for dataset,key in ((pred,'high'),(sel,'selected')):
    for shift in (0,.01):
        good=[r for r in dataset if r['ask']+shift<1]; cost=sum((r['ask']+shift)+math.ceil(100*.07*(r['ask']+shift)*(1-r['ask']-shift)-1e-12)/100 for r in good)
        assert abs(cost-R[key]['paper_'+str(shift)]['cost'])<1e-8
        assert abs(sum(r['y'] for r in good)-cost-R[key]['paper_'+str(shift)]['net'])<1e-8
prior=json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_1241/results.json').read_text())
assert R['input_hashes']==prior['input_hashes']
for key in ('raw','ask','incumbent'):
    assert abs(R['high'][key]['logloss']-prior['high'][key]['logloss'])<1e-12
print('PASS: source hashes, 9 pooled and sport grid fits, high-tail scores, selected and fee arithmetic; game identity and quote provenance not verified')
