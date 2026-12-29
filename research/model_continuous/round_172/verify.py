#!/usr/bin/env python3
import collections,decimal,gzip,json,math,pathlib
D=pathlib.Path(__file__).resolve().parent
source=json.load(gzip.open(D.parent/'round_25/cohort.json.gz','rt'))['legs']; saved=json.load(open(D/'marginal_cohort.json')); result=json.load(open(D/'marginal_results.json'))
by=collections.defaultdict(dict); originals={}
for x in source:
 assert x['date']<'2026-11-29'
 if x['series'] not in ['KXNBAAST','KXNBAPTS','KXNBAREB','KXNBAPRA']:continue
 bits=x['ticker'].split('-')
 if len(bits)!=4 or bits[0]!=x['series'] or not bits[-1].isdigit() or int(bits[-1])<1:continue
 if x['side'] not in ('yes','no') or x['y'] not in (0,1) or not all(isinstance(x[f],(int,float)) and math.isfinite(x[f]) and 0<x[f]<1 for f in ['p','ask']):continue
 k=(x['date'],x['game'],x['player'],int(bits[-1])); by[k].setdefault(x['series'],[]).append(x)
for k,g in by.items():
 if 'KXNBAPRA' not in g or len(g)<2 or any(len(v)!=1 for v in g.values()):continue
 for vals in g.values():
  x=vals[0]; key=(x['date'],x['ticker'],x['side']); assert key not in originals; originals[key]=x
assert len(originals)==len(saved)==result['n_legs']
for x in saved:
 o=originals.pop((x['date'],x['ticker'],x['side']))
 assert all(x[k]==o[k] for k in o)
 assert abs(x['p']-x['projected_side_p'])<1e-14
assert not originals
for k,g in by.items():
 if 'KXNBAPRA' not in g or len(g)<2 or any(len(v)!=1 for v in g.values()):continue
 v=lambda x: x['p'] if x['side']=='yes' else 1-x['p']
 a=v(g['KXNBAPRA'][0])
 assert all(v(g[c][0])<=a+1e-14 for c in g if c!='KXNBAPRA')
assert sum(1 for x in source if x['series'] in ('KXNBAPTS','KXNBAREB','KXNBAAST') and x['side']=='yes' for a in source if a['date']==x['date'] and a['game']==x['game'] and a['player']==x['player'] and a['series']=='KXNBAPRA' and a['side']=='no' and x['ticker'].split('-')[-1].isdigit() and a['ticker'].split('-')[-1].isdigit() and int(x['ticker'].split('-')[-1])>=int(a['ticker'].split('-')[-1]))==0
for name,k in [('recorded_model','p'),('recorded_ask','ask'),('projected_model','projected_side_p')]:
 vals=[x[k] for x in saved]; n=len(vals); ys=[x['y'] for x in saved]
 b=math.fsum((p-y)**2 for p,y in zip(vals,ys))/n
 l=math.fsum(-y*math.log(max(.001,min(.999,p)))-(1-y)*math.log(1-max(.001,min(.999,p))) for p,y in zip(vals,ys))/n
 assert abs(b-result[name]['brier'])<1e-12 and abs(l-result[name]['log_loss'])<1e-12
assert len({x['game'] for x in saved})==result['n_games'] and len({x['date'] for x in saved})==result['n_dates'] and sum(x['y'] for x in saved)==result['recorded_model']['hits']
print(json.dumps({'passed':True,'verified_legs':len(saved),'verified_groups':result['n_groups'],'no_impossible_pairs':True,'maximum_tolerance':1e-12},indent=2))
