#!/usr/bin/env python3
"""Dec 1 calibration shadow coverage: earliest post-freeze valid YES quote per side."""
import json,datetime as dt,collections,time,hashlib,gzip
from pathlib import Path
import requests,numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
freeze=dt.datetime.fromisoformat('2026-12-01T01:09:00-08:00');pt=dt.timezone(dt.timedelta(hours=-8))
parse=lambda x:dt.datetime.fromisoformat(x.replace('Z','+00:00'))
fore={}
for line in (R/'research/cbb_track_2026-11-30/shadow/forecasts.jsonl').open():
 try:
  x=json.loads(line); t=parse(x['observed_at']); s=parse(x['start_utc'])
  if freeze<t<s:fore[(x['run_id'],x['game_id'])]=x
 except (ValueError,KeyError,TypeError):continue
rows={};counts=collections.Counter()
for line in (R/'research/cbb_track_2026-11-30/shadow/quotes.jsonl').open():
 try:
  x=json.loads(line); t=parse(x['observed_at']); s=parse(x['start_utc']);f=fore.get((x['run_id'],x['game_id']))
  if not (freeze<t<s and s.astimezone(pt).date().isoformat()=='2026-12-01' and x['side']=='yes' and f and parse(f['observed_at'])<=t and f['frozen_model_sha256']==x['frozen_model_sha256'] and x['model_p'] is not None and 0<x['yes_ask']<1 and 0<=x['model_p']<=1):continue
  k=(x['ticker'],x['side'])
  if k not in rows or t<parse(rows[k]['observed_at']):rows[k]=x
 except (ValueError,KeyError,TypeError):counts['invalid']+=1
found={};errors=[];session=requests.Session();cache=O/'cbb_prereg_receipts.json.gz'
if cache.exists():
 with gzip.open(cache,'rt') as f:found=json.load(f)['native_markets']
ts=sorted({x['ticker'] for x in rows.values()}-set(found))
for i in range(0,len(ts),25):
 try:
  res=session.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(ts[i:i+25]),'limit':1000},timeout=20);res.raise_for_status()
  for m in res.json().get('markets',[]):found[m['ticker']]={k:m.get(k) for k in ('ticker','status','result','settlement_ts')}
 except Exception as e:errors.append([i,type(e).__name__])
 time.sleep(.2)
fit=json.loads((R/'research/nightly_deep_2026-12-01/frozen_refits.json').read_text())['fits'];out=[]
for x in rows.values():
 m=found.get(x['ticker'],{});result=m.get('result');settle=m.get('settlement_ts')
 if m.get('status') not in ('settled','finalized') or result not in ('yes','no'):counts['not_binary_settled']+=1;continue
 if not settle or parse(settle)<=freeze:counts['missing_or_early_settlement_time']+=1;continue
 a=x['yes_ask'];p=x['model_p'];w=fit['cbb|'+x['family']]['w'];q=a+w*((a if p>=.95 else p)-a)
 out.append({'ticker':x['ticker'],'game':str(x['game_id']),'date':'2026-12-01','family':x['family'],'model':p,'ask':a,'candidate':q,'y':int(result=='yes'),'observed_at':x['observed_at'],'start_utc':x['start_utc'],'settlement_ts':settle})
rng=np.random.default_rng(20261201);segments={}
for fam in sorted({x['family'] for x in out}):
 v=[r for r in out if r['family']==fam];gs=sorted({r['game'] for r in v});z=[]
 for game in gs:
  d=[r for r in v if r['game']==game]; y=np.array([r['y'] for r in d]);p=np.clip([r['candidate'] for r in d],.001,.999);a=np.clip([r['ask'] for r in d],.001,.999)
  z.append([len(d),sum((p-y)**2-(a-y)**2),sum(-y*np.log(p/a)-(1-y)*np.log((1-p)/(1-a)))])
 z=np.array(z);t=z.sum(axis=0);bs=z[rng.integers(0,len(z),(10000,len(z)))].sum(axis=1);ci=np.quantile(bs[:,1:]/bs[:,0,None],[.025,.975],axis=0).T
 segments[fam]={'n':len(v),'games':len(gs),'dates':1,'candidate_minus_ask_brier':float(t[1]/t[0]),'candidate_minus_ask_ll':float(t[2]/t[0]),'game_ci95':ci.tolist()}
with gzip.open(O/'cbb_prereg_receipts.json.gz','wt') as f:json.dump({'source_quote_rows':list(rows.values()),'source_forecasts':[fore[k] for k in sorted({(x['run_id'],x['game_id']) for x in rows.values()})],'graded':out,'native_markets':found},f,separators=(',',':'))
r={'freeze':'fc32a0e91 2026-12-01T01:09:00-08:00','unique_quote_sides':len(rows),'unique_quote_games':len({x['game_id'] for x in rows.values()}),'returned':len(found),'counts':counts,'errors':errors,'segments':segments,'note':'Shadow forecast and quote records after freeze, before scheduled start. Date based CI unavailable (one date). Contract semantics and model issuance provenance need independent audit before promotion; no claimed fills.'};(O/'cbb_prereg_results.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
