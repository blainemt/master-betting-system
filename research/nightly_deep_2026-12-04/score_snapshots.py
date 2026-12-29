#!/usr/bin/env python3
"""Grade last tracker and closest-to-T30 logger snapshots; estimate ticket CLV read-only."""
import collections,json,sys,time,datetime as dt
from pathlib import Path
import numpy as np,pandas as pd,requests
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
S=R/'research/model_continuous/quote_time_log/log'; log=[]
for p in sorted(S.glob('snap_*.parquet')):
 f=pd.read_parquet(p);f=f[f.game_date_pt=='2026-12-03'].copy();
 if len(f):log.append(f)
f=pd.concat(log,ignore_index=True) if log else pd.DataFrame();f['snapshot']=pd.to_datetime(f.snapshot_ts_utc,utc=True);f['tip']=pd.to_datetime(f.game_start_utc,utc=True)
manifest={x['snapshot_id']:x for x in (json.loads(line) for line in (S/'manifest.jsonl').open())};f['runtime_s']=f.snapshot_id.map(lambda x:manifest.get(x,{}).get('runtime_s'));f['snapshot_complete']=f.snapshot+pd.to_timedelta(f.runtime_s,unit='s');f=f[f.snapshot_complete.notna()&(f.snapshot_complete<f.tip)]
tracker={}
for line in (R/'research/forward_tracker/log.jsonl').open():
 r=json.loads(line)
 try:
  t=pd.Timestamp(r['logged_at']);tip=pd.Timestamp(r['tip'])
  if r['tip'][:10]!='2026-12-03' or t>=tip or r.get('side') not in ('yes','no'):continue
  k=(r['ticker'],r['side'])
  if k not in tracker or t>pd.Timestamp(tracker[k]['logged_at']):tracker[k]=r
 except (KeyError,ValueError,TypeError):continue
u=f[f.minutes_to_tip.between(5,240)&f.pregame.fillna(False)].copy();u['distance']=(u.minutes_to_tip-30).abs();u=u.sort_values(['ticker','side','distance','snapshot'],ascending=[True,True,True,False]).drop_duplicates(['ticker','side']);u=u[u.ask_valid.fillna(False)&u.model_p_raw.notna()&(~u.serve_missing_p05_p95.fillna(True))&(u.model_age_min.fillna(-1)>=0)];
found=json.loads((R/'research/strategy_lab/exp180_leg_results.json').read_text())['legs']
if (O/'snapshot_results.json').exists():found.update(json.loads((O/'snapshot_results.json').read_text())['results'])
for line in (R/'research/forward_tracker/results.jsonl').open():
 x=json.loads(line);found.setdefault(x['ticker'],x)
tickers=sorted(({x['ticker'] for x in tracker.values()}|set(u.ticker))-set(found));errors=[];session=requests.Session();actual=0
for i in range(0,len(tickers),25):
 try:
  r=session.get('https://api.elections.kalshi.com/trade-api/v2/markets',params={'tickers':','.join(tickers[i:i+25]),'limit':1000},timeout=20);actual+=1
  if r.status_code in (403,429):errors.append([i,r.status_code,'STOP']);break
  r.raise_for_status()
  for m in r.json().get('markets',[]):found[m['ticker']]={k:m.get(k) for k in ('ticker','status','result','settlement_ts')}
 except Exception as e:errors.append([i,type(e).__name__])
 time.sleep(.15)
def make(rows,kind):
 out=[]
 for r in rows:
  m=found.get(r['ticker'],{}); result=m.get('result');side=r['side']
  if m.get('status') not in ('settled','finalized','determined') or result not in ('yes','no'):continue
  if kind=='tracker':p=r.get('cal_p');a=r.get('ask');game=r.get('game_id');sport=r.get('sport');market=r.get('market')
  else:p=r.get('model_p_raw');a=r.get('ask');game=r.get('game_key');sport=r.get('sport');market=r.get('market_type')
  if not isinstance(p,(int,float)) or not isinstance(a,(int,float)) or not 0<p<1 or not 0<a<1:continue
  out.append({'ticker':r['ticker'],'side':side,'game':str(game),'sport':str(sport).lower(),'market':market,'p':p,'ask':a,'y':int(result==side)})
 return out
tr=make(list(tracker.values()),'tracker');qr=make(u.to_dict('records'),'quote')
rng=np.random.default_rng(20261204)
def calc(rows):
 out={};gr=collections.defaultdict(list)
 for r in rows:gr[(r['sport'],r['market'])].append(r)
 for (sport,market),v in sorted(gr.items()):
  games=sorted({r['game'] for r in v});z=[]
  for g in games:
   x=[r for r in v if r['game']==g];y=np.array([r['y'] for r in x]);p=np.clip([r['p'] for r in x],.001,.999);a=np.clip([r['ask'] for r in x],.001,.999);z.append([len(x),sum((p-y)**2-(a-y)**2),sum(-y*np.log(p/a)-(1-y)*np.log((1-p)/(1-a)))])
  z=np.array(z);s=z.sum(0);ci=None
  if len(games)>1:
   b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);ci=np.quantile(b[:,1:]/b[:,0,None],[.025,.975],axis=0).T.tolist()
  out[sport+'|'+str(market)]={'n':len(v),'games':len(games),'hit':float(np.mean([r['y'] for r in v])),'mean_p':float(np.mean([r['p'] for r in v])),'mean_ask':float(np.mean([r['ask'] for r in v])),'brier_minus_ask':float(s[1]/s[0]),'ll_minus_ask':float(s[2]/s[0]),'game_ci95':ci}
 return out
# Actual combo fill time is required, not pool/log timestamp. Choose latest valid exact-side quote after fill before tip.
D=[json.loads(l) for l in (R/'data/real_kalshi_combos.jsonl').open()];final={x.get('ticker') for x in D if x.get('event')=='missed_legs_final_regrade' and x.get('graded_complete')};pairs=[]
for t in D:
 if not (t.get('ticker') in final and t.get('legs') and str(t.get('ts_pt',''))[:10]=='2026-12-03'):continue
 fills=t.get('fills') or [];times=[x.get('created_time') for x in fills if x.get('created_time')]
 if not times:continue
 try:placed=max(pd.Timestamp(x) for x in times)
 except (ValueError,TypeError):continue
 for l in t['legs']:
  ask=l.get('side_ask');k=l.get('ticker');side=l.get('side')
  if not isinstance(ask,(int,float)) or not 0<ask<1:continue
  q=f[(f.ticker==k)&(f.side==side)&(f.snapshot>placed)&(f.ask_valid.fillna(False))]
  if q.empty:continue
  q=q.sort_values('snapshot').iloc[-1]
  pairs.append({'ticket':t['ticker'],'ticker':k,'side':side,'placed_at':placed.isoformat(),'later_at':q.snapshot.isoformat(),'snapshot_completed_at':q.snapshot_complete.isoformat(),'tip':q.tip.isoformat(),'placed_ask':ask,'later_ask':float(q.ask),'change_cents':100*(float(q.ask)-ask)})
clv={'ticket_leg_occurrences':len(pairs),'unique_ticker_sides':len({(p['ticker'],p['side']) for p in pairs}),'mean_placed_ask':float(np.mean([p['placed_ask'] for p in pairs])) if pairs else None,'mean_later_ask':float(np.mean([p['later_ask'] for p in pairs])) if pairs else None,'mean_change_cents':float(np.mean([p['change_cents'] for p in pairs])) if pairs else None,'note':'Latest available logger side ask from a run starting strictly after combo fill and completing before scheduled tip, not necessarily closing price or an individual execution. Repeated leg occurrences retained; same-side quote exact match; run-level, not per-market, timestamps.'}
unique_pairs={}
for v in sorted(pairs,key=lambda r:r['placed_at']):unique_pairs.setdefault((v['ticker'],v['side']),v)
uv=list(unique_pairs.values());clv['unique_earliest_placement_mean_change_cents']=float(np.mean([r['change_cents'] for r in uv])) if uv else None;clv['unique_earliest_placement_mean_ask']=float(np.mean([r['placed_ask'] for r in uv])) if uv else None;clv['unique_earliest_placement_mean_later_ask']=float(np.mean([r['later_ask'] for r in uv])) if uv else None
out={'tracker':{'candidates':len(tracker),'graded':len(tr),'segments':calc(tr),'selection':'last pre-tip observation; selected filtered tracker, not a calibration prereg forecast'},'quote_logger':{'candidate_sides':len(u),'graded':len(qr),'segments':calc(qr),'selection':'one side snapshot in T-240..T-5 nearest T-30; model_p_raw; excluded serve cap missing; selected model availability and valid asks'},'clv':clv,'http_requests':actual,'request_errors':errors,'result_count':len(found),'results':found,'clv_pairs':pairs}
(O/'snapshot_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps({k:out[k] for k in ('tracker','quote_logger','clv','http_requests','request_errors')},indent=2))
