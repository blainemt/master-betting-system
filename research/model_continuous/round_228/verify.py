#!/usr/bin/env python3
"""Cross-check published Blindspots scratch snapshot against this round's fit and results."""
import collections, hashlib, json, math, sys
from pathlib import Path
sys.path.insert(0,str(Path.cwd()))
from engine.alt_ladder import load_params, cal_prob
from scripts.placer_gate import MARGIN
from research.live_snipe.preplacement_check import kalshi_taker_fee
base=Path('research/model_continuous/round_228')
source=Path('/workspace/scratch/blindspots_2026-12-01/p9/legs.json')
raw=json.loads(source.read_text()); params=load_params()
fit=json.loads((base/'fit.json').read_text()); result=json.loads((base/'results.json').read_text())
parts={'train':[],'test':[]}
for r in raw:
 d=r['day']
 if not '2026-11-06'<=d<='2026-11-28': continue
 mk='GAME' if r['t'].split('-')[0] in ('KXNFLSPREAD','KXNFLTOTAL') else 'PROP'
 p,a=r['mp'],r['ask']; cp=cal_prob(p,a,r['lg'],mk,params)
 if cp is None or not 0<a<1: continue
 fee=kalshi_taker_fee(a,1)
 if cp<a+fee+MARGIN: continue
 cell=r['lg']+'|'+mk.lower()
 assert p < params['leg_prob'][cell].get('model_cap',.95)
 r=dict(r,cp=cp,fee=fee,cell=cell)
 parts['train' if d<'2026-11-21' else 'test'].append(r)
for cell,details in fit['fits'].items():
 rs=[r for r in parts['train'] if r['cell']==cell]
 num=math.fsum((r['mp']-r['ask'])*(r['y']-r['ask']) for r in rs)
 den=math.fsum((r['mp']-r['ask'])**2 for r in rs)
 assert len(rs)==details['n_train'] and math.isclose(max(0,min(1,num/den)),details['weight'],abs_tol=1e-12)
for name,rs in parts.items():
 summary=result[name]; n=len(rs)
 assert n==summary['n'] and sum(r['y'] for r in rs)==summary['hits']
 assert len({r['day']+'|'+str(r['ev']) for r in rs})==summary['games_event_keys']
 for label,key in [('ask','ask'),('p','mp'),('old','cp'),('y','y'),('fee','fee')]:
  assert math.isclose(math.fsum(r[key] for r in rs)/n,summary['mean'][label],abs_tol=1e-12)
 assert math.isclose(math.fsum(r['y']-r['ask']-r['fee'] for r in rs)/n,summary['paper_net_per_contract_dollars'],abs_tol=1e-12)
 assert all(fit['fits'][r['cell']]['weight']==0 for r in rs)
 assert summary['brier']['new']==summary['brier']['ask'] and summary['logloss']['new']==summary['logloss']['ask']
out={'independent_snapshot_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'gate_pass':{k:len(v) for k,v in parts.items()},'distinct_ticker_side':{k:len({(r['t'],r['side']) for r in v}) for k,v in parts.items()},'verified':'counts, hits, game keys, means, fees, original least squares fits, and candidate equals ask'}
(base/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
