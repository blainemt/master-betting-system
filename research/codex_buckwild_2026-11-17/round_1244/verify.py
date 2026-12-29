#!/usr/bin/env python3
"""Independently rebuild dated fits, selection and scalar scores."""
import gzip, hashlib, json, math, sys
from pathlib import Path
from collections import defaultdict
from scipy.optimize import minimize_scalar
ROOT=Path(__file__).resolve().parents[3]; HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from engine.alt_ladder import cal_prob,load_params
params=load_params(); result=json.loads((HERE/'results.json').read_text())
old=json.loads((ROOT/'research/codex_buckwild_2026-11-17/round_1238/results.json').read_text())
archive=ROOT/'data/paper_trial_2026-11-06_to_2026-12-05/days'; rows=[]
for day in range(6,28):
    date=f'2026-11-{day:02}'
    files=list((archive/date).glob('leg_grades*.json.gz'))
    if not files:
        assert day<19
        continue
    assert len(files)==1
    path=files[0]
    assert hashlib.sha256(path.read_bytes()).hexdigest()==result['input_hashes'][str(path.relative_to(ROOT))]
    with gzip.open(path,'rt') as f: source=json.load(f)
    seen=set()
    for r in source:
        key=(r.get('ticker'),r.get('side')); assert key not in seen; seen.add(key)
        if not str(r.get('market','')).startswith('PROP:') or r.get('grade') not in ('win','loss'): continue
        try: p=float(r['model_p']); a=float(r['ask'])
        except (KeyError,TypeError,ValueError): continue
        if not(math.isfinite(p) and 0<=p<=1 and math.isfinite(a) and 0<a<1): continue
        t=r['ticker']; part=t.split('-'); assert len(part)>=3
        incumbent=float(cal_prob(p,a,r['league'],r['market'],params))
        rows.append(dict(date=date,game=date+':'+part[1],ticker=t,side=r['side'],sport=r['league'],p=p,ask=a,inc=incumbent,y=int(r['grade']=='win')))
def nll(q,y):
    q=min(.999,max(.001,q))
    return -(y*math.log(q)+(1-y)*math.log1p(-q))
weights={}; errors=[]
for d in range(19,28):
    date=f'2026-11-{d:02}'
    for sport in ('nba','nfl','nhl'):
        train=[r for r in rows if r['date']<date and r['sport']==sport and r['p']>.9]
        def objective(w): return math.fsum(nll(r['ask']+w*(r['inc']-r['ask']),r['y']) for r in train)
        if not train or max((abs(r['inc']-r['ask']) for r in train),default=0)<1e-14:
            w=0.
        else:
            sol=minimize_scalar(objective,bounds=(0,1),method='bounded',options={'xatol':1e-13})
            w=min((0.,1.,float(sol.x)),key=objective)
        target=result['fits'][date]['sports'][sport]['weight']
        errors.append(abs(w-target)); assert abs(w-target)<2e-5,(date,sport,w,target)
        weights[date,sport]=w
for r in rows:
    if '2026-11-19'<=r['date']<='2026-11-27':
        w=weights[r['date'],r['sport']]
        r['candidate']=r['ask']+w*(r['inc']-r['ask']) if r['p']>.9 else r['inc']
high=[r for r in rows if '2026-11-19'<=r['date']<='2026-11-27' and r['p']>.9]
def fee(price): return math.ceil(100*.07*price*(1-price)-1e-12)/100
def limited(forecast,shift):
    candidates=sorted((r for r in high if r[forecast]>min(.99,r['ask']+shift)+fee(min(.99,r['ask']+shift))),key=lambda r:(r['ticker'],r['side']))
    selected={}
    for r in candidates: selected.setdefault(r['game'],r)
    return list(selected.values()),len(candidates)
def check(rs,forecast,shift,expected):
    assert len(rs)==expected['n'] and sum(r['y'] for r in rs)==expected['wins']
    assert len({r['game'] for r in rs})==expected['events_proxy']
    n=len(rs)
    for field,actual in {
      'cost':sum(min(.99,r['ask']+shift)+fee(min(.99,r['ask']+shift)) for r in rs),
      'logloss_prediction':sum(nll(r[forecast],r['y']) for r in rs)/n,
      'logloss_ask':sum(nll(r['ask'],r['y']) for r in rs)/n,
      'brier_prediction':sum((r[forecast]-r['y'])**2 for r in rs)/n,
      'brier_ask':sum((r['ask']-r['y'])**2 for r in rs)/n,
      'mean_prediction':sum(r[forecast] for r in rs)/n,
    }.items(): assert abs(actual-expected[field])<1e-7,(field,actual,expected[field])
    assert abs(expected['net']-(sum(r['y'] for r in rs)-expected['cost']))<1e-9
summary={}
for f in ('candidate','inc'):
    base,count=limited(f,0.); shifted,_=limited(f,.01); expected=result['event_limited'][f]
    check(base,f,0.,expected['at_ask']); check(base,f,.01,expected['same_rows_plus_cent']); check(shifted,f,.01,expected['reselected_plus_cent'])
    assert {(r['date'],r['game'],r['ticker'],r['side']) for r in base}=={(r['date'],r['game'],r['ticker'],r['side']) for r in expected['keys']}
    summary[f]={'eligible_before_event_limit':count,'unique_events':len(base),'wins':sum(r['y'] for r in base)}
assert len(high)==731 and sum(r['y'] for r in high)==608
assert summary['candidate']['eligible_before_event_limit']==old['fee_selection']['0.0']['candidate']['total']['n']==69
assert abs(result['fee_selection']['0.0']['candidate']['total']['cost']-old['fee_selection']['0.0']['candidate']['total']['cost'])<1e-9
assert result['input_hashes']==old['input_hashes']
for band in ('70_80','80_90','70_90'):
    for field in ('n','wins'): assert result['bands'][band][field]==old['bands'][band][field]
output={'status':'passed','independent_fit':'bounded scalar with endpoints, fresh archive read','max_weight_difference':max(errors),'high_rows':len(high),'high_wins':sum(r['y'] for r in high),'selections':summary,'sources_match_r1238':True,'limitations':'Does not authenticate quotes, event identity, fills, game timing or settlement.'}
(HERE/'verification.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps(output,indent=2))
