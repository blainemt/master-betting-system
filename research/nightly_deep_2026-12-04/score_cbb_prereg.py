#!/usr/bin/env python3
"""Dec 3 *increment only*, matching shadow inputs to old CBB candidates, not issued candidate forecasts."""
import json,datetime as dt,collections,time,gzip,hashlib
from pathlib import Path
import requests,numpy as np
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;pt=dt.timezone(dt.timedelta(hours=-8));parse=lambda x:dt.datetime.fromisoformat(x.replace('Z','+00:00'))
freezes={'2026-12-01':parse('2026-12-01T01:09:00-08:00'),'2026-12-02':parse('2026-12-02T01:30:17-08:00')};fore={}
for line in (R/'research/cbb_track_2026-11-30/shadow/forecasts.jsonl').open():
 try:
  x=json.loads(line);t=parse(x['observed_at']);s=parse(x['start_utc'])
  if s.astimezone(pt).date().isoformat()=='2026-12-03' and t<s:fore[(x['run_id'],str(x['game_id']))]=x
 except (ValueError,KeyError,TypeError):continue
byset={k:{} for k in freezes};skip=collections.Counter()
for line in (R/'research/cbb_track_2026-11-30/shadow/quotes.jsonl').open():
 try:
  x=json.loads(line);t=parse(x['observed_at']);s=parse(x['start_utc']);f=fore.get((x['run_id'],str(x['game_id'])))
  if s.astimezone(pt).date().isoformat()!='2026-12-03' or x['side']!='yes' or not f or parse(f['observed_at'])>t or f['frozen_model_sha256']!=x['frozen_model_sha256'] or x['model_p'] is None or not 0<x['yes_ask']<1 or not 0<=x['model_p']<=1:continue
  for k,freeze in freezes.items():
   if not freeze<t<s:continue
   key=(x['ticker'],x['side']);prev=byset[k].get(key)
   if prev is None or t<parse(prev['observed_at']):byset[k][key]=x
 except (ValueError,KeyError,TypeError):skip['invalid']+=1
found=json.loads((O/'snapshot_results.json').read_text())['results'];ts=sorted({x['ticker'] for rows in byset.values() for x in rows.values()}-set(found));session=requests.Session();errors=[];requests_n=0
for i in range(0,len(ts),25):
 try:
  z=session.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(ts[i:i+25]),'limit':1000},timeout=20);requests_n+=1
  if z.status_code in (403,429):errors.append([i,z.status_code,'STOP']);break
  z.raise_for_status()
  for m in z.json().get('markets',[]):found[m['ticker']]={k:m.get(k) for k in ('ticker','status','result','settlement_ts')}
 except Exception as e:errors.append([i,type(e).__name__])
 time.sleep(.15)
rng=np.random.default_rng(20261204);out={};allrows={}
for k,freeze in freezes.items():
 fit=json.loads((R/f'research/nightly_deep_{k}/frozen_refits.json').read_text())['fits'];rows=[];c=collections.Counter()
 for x in byset[k].values():
  m=found.get(x['ticker'],{});result=m.get('result');settle=m.get('settlement_ts') or m.get('close_time') or m.get('settled')
  if m.get('status') not in ('settled','finalized') or result not in ('yes','no'):c['not_binary_settled']+=1;continue
  if not settle or parse(settle)<=freeze:c['missing_or_early_settlement']+=1;continue
  a=x['yes_ask'];p=x['model_p'];w=fit['cbb|'+x['family']]['w'];q=a+w*((a if p>=.95 else p)-a);rows.append({'ticker':x['ticker'],'game':str(x['game_id']),'date':'2026-12-03','family':x['family'],'ask':a,'model':p,'candidate':q,'y':int(result=='yes'),'observed_at':x['observed_at'],'start_utc':x['start_utc'],'settlement_ts':settle})
 allrows[k]=rows;segments={}
 for fam in sorted({x['family'] for x in rows}):
  d=[r for r in rows if r['family']==fam];groups=sorted({r['game'] for r in d});z=[]
  for game in groups:
   rr=[r for r in d if r['game']==game];y=np.array([r['y'] for r in rr]);p=np.clip([r['candidate'] for r in rr],.001,.999);a=np.clip([r['ask'] for r in rr],.001,.999);z.append([len(rr),sum((p-y)**2-(a-y)**2),sum(-y*np.log(p/a)-(1-y)*np.log((1-p)/(1-a)))])
  z=np.array(z);s=z.sum(0);b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1) if len(z)>1 else None
  segments[fam]={'n':len(d),'games':len(groups),'dates':['2026-12-03'],'brier':float(s[1]/s[0]),'ll':float(s[2]/s[0]),'game_ci95':np.quantile(b[:,1:]/b[:,0,None],[.025,.975],axis=0).T.tolist() if b is not None else None,'date_ci95':None}
 out[k]={'pre_tip_input_sides':len(byset[k]),'skips':dict(c),'segments':segments,'issued_candidate_primary':0}
report={'sets':out,'request_n':requests_n,'errors':errors,'exclusions':dict(skip),'notes':'Only Dec 3 increment; old Dec 1/2 closed cumulative cohorts not re-scored. Shadow input timestamps and frozen coefficients do not establish independently issued candidate q; identities not independently audited. Distinct from sealed round 450 form-residual candidate.'}
with gzip.open(O/'cbb_prereg_receipts.json.gz','wt') as f:json.dump({'graded':allrows,'native_markets':found},f,separators=(',',':'))
(O/'cbb_prereg_results.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
