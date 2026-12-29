#!/usr/bin/env python3
"""Selected final tickets and IDEA-235; reusable final-leg receipts, no external writes."""
import json,sys,collections,hashlib,datetime as dt
from pathlib import Path
import numpy as np
from sklearn.isotonic import IsotonicRegression
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent;sys.path.insert(0,str(R))
from engine.alt_ladder import cal_prob
from models.serve_cap import serve_p_or_none
config=json.loads((R/'data/engine/alt_ladder_v1.json').read_text())
D=[json.loads(l) for l in (R/'data/real_kalshi_combos.jsonl').open()]
final={r.get('ticker'):r for r in D if r.get('event')=='missed_legs_final_regrade' and r.get('graded_complete') is True}
T={}
for r in D:
 t=r.get('ticker') or r.get('market_ticker');date=str(r.get('ts_pt') or r.get('placed_at') or '')[:10]
 if r.get('legs') and '2026-11-28'<=date<='2026-12-03' and t in final:T[t]=r
results=json.loads((R/'research/strategy_lab/exp180_leg_results.json').read_text())['legs']
rng=np.random.default_rng(20261204)
def sumstats(rows,cluster='game'):
 if not rows:return None
 n=len(rows); out={'n':n,'games':len({r['game'] for r in rows}),'dates':sorted({r['date'] for r in rows}),'hit':float(np.mean([r['y'] for r in rows]))}
 for k in ('ask','production','cal','cal_use','cal_cap'):
  valid=[r for r in rows if r.get(k) is not None and 0<=r[k]<=1]
  if not valid:continue
  y=np.array([r['y'] for r in valid]);p=np.clip(np.array([r[k] for r in valid]),.001,.999);a=np.clip(np.array([r['ask'] for r in valid]),.001,.999)
  b=(p-y)**2-(a-y)**2;ll=-y*np.log(p/a)-(1-y)*np.log((1-p)/(1-a));h=y-p
  ids=sorted(set(r[cluster] for r in valid)); z=np.array([[sum(r[cluster]==g for r in valid),sum(v for r,v in zip(valid,b) if r[cluster]==g),sum(v for r,v in zip(valid,ll) if r[cluster]==g),sum(v for r,v in zip(valid,h) if r[cluster]==g)] for g in ids]);ci=None
  if len(ids)>1:
   boot=z[rng.integers(0,len(ids),(10000,len(ids)))].sum(1);ci=np.quantile(boot[:,1:]/boot[:,0,None],[.025,.975],axis=0).T.tolist()
  out[k]={'n':len(valid),'games':len(ids),'hit':float(y.mean()),'mean_ask':float(a.mean()),'mean':float(p.mean()),'hit_minus_p':float(h.mean()),'brier_minus_ask':float(b.mean()),'logloss_minus_ask':float(ll.mean()),'ci95':ci,'cluster':cluster}
 return out
occ=[];skips=collections.Counter();tickets=[]
for key,r in sorted(T.items(),key=lambda v:str(v[1].get('ts_pt') or v[1].get('placed_at'))):
 date=str(r.get('ts_pt') or r.get('placed_at'))[:10];f=final[key];floor=r.get('model_floor',r.get('floor_test'));cp=[l.get('cal_p',l.get('p_adj')) for l in r['legs']];valid=[x for x in cp if isinstance(x,(int,float))];saturated=0
 for leg in r['legs']:
  try:saturated+=int(serve_p_or_none(leg['model_p']) is None)
  except (KeyError,ValueError,TypeError):saturated+=1
 replayed=[]
 for leg in r['legs']:
  try:
   a=next(leg[k] for k in ('side_ask','live_ask','ask') if isinstance(leg.get(k),(float,int)) and 0<leg[k]<1);raw=serve_p_or_none(leg['model_p']);sport=leg['sport'];market=leg.get('market') or leg['ticker'].split('-')[0]
   if raw is None:q=None
   elif sport=='cbb':q=leg.get('cal_p',leg.get('p_adj'))
   else:q=cal_prob(raw,a,sport,('GAME:' if any(x in market for x in ('SPREAD','TOTAL','GAME')) else 'PROP:')+market,config)
   replayed.append(q if isinstance(q,(int,float)) else None)
  except (KeyError,ValueError,TypeError,StopIteration):replayed.append(None)
 tickets.append({'ticker':key,'tag':r.get('tag'),'date':date,'floor':floor,'target':r.get('target_multiple'),'filled_multiple':r.get('filled_allin_mult'),'stake':f.get('stake'),'pnl':f.get('pnl'),'won':f.get('won'),'n_legs':len(r['legs']),'logged_cal_min':min(valid) if valid else None,'logged_cal_missing':len(cp)-len(valid),'logged_cal_below_floor':sum(x<floor for x in valid) if isinstance(floor,(int,float)) else None,'raw_serve_missing_count':saturated,'replayed_production_missing':sum(x is None for x in replayed),'replayed_production_below_floor':sum(x<floor for x in replayed if x is not None) if isinstance(floor,(int,float)) else None})
 for l in r['legs']:
  ticker=l.get('ticker');side=l.get('side');native=results.get(ticker,{})
  if native.get('status') not in ('finalized','settled') or native.get('result') not in ('yes','no') or side not in ('yes','no'):skips['nonbinary_or_unavailable']+=1;continue
  ask=next((l[k] for k in ('side_ask','live_ask','ask') if isinstance(l.get(k),(int,float)) and 0<l[k]<1),None)
  if ask is None:skips['no_side_ask']+=1;continue
  raw=l.get('model_p');cal=l.get('cal_p',l.get('p_adj'));cu=l.get('cal_use');sport=l.get('sport');market=l.get('market') or ticker.split('-')[0];game=ticker.split('-')[1]
  prod=None
  if isinstance(raw,(int,float)) and sport in ('nba','nhl','nfl'):
   try:prod=cal_prob(serve_p_or_none(raw),ask,sport,('GAME:' if any(z in market for z in ('SPREAD','TOTAL','GAME')) else 'PROP:')+market,config)
   except (TypeError,ValueError,KeyError):pass
  if sport=='cbb' and isinstance(cal,(int,float)):
   try:prod=cal if isinstance(raw,(int,float)) and serve_p_or_none(raw) is not None else None
   except ValueError:pass
  occ.append({'date':date,'ticker':ticker,'side':side,'game':game,'sport':sport,'market':market,'ask':ask,'cal':cal if isinstance(cal,(int,float)) else None,'cal_use':cu if isinstance(cu,(int,float)) else None,'cal_cap':min(cu,ask) if isinstance(cu,(int,float)) else None,'production':prod,'raw_p':raw,'y':int(native['result']==side),'floor':r.get('model_floor',r.get('floor_test')),'target':r.get('target_multiple'),'tag':r.get('tag'),'ticket':key})
unique={}
for r in occ:unique.setdefault((r['ticker'],r['side']),r)
rows=list(unique.values());d3=[r for r in rows if r['date']=='2026-12-03'];slots=[r for r in occ if r['date']=='2026-12-03'];td3=[r for r in tickets if r['date']=='2026-12-03']
def groups(rows,keys,cluster='game'):
 G=collections.defaultdict(list)
 for r in rows:G['|'.join(str(r[k]) for k in keys)].append(r)
 return {k:sumstats(v,cluster) for k,v in sorted(G.items())}
def band(p):
 if p is None:return 'missing'
 if p<.70:return '<.70'
 if p<.75:return '.70-.75'
 if p<.80:return '.75-.80'
 if p<.85:return '.80-.85'
 return '>=.85'
for r in rows:r['band']=band(r['cal'])
for r in occ:r['band']=band(r['cal'])
# Reproduce Exp 180's across-ticket average by ticker, even though our primary comparison uses earliest actual side quote.
agg=collections.defaultdict(list)
for r in occ:agg[(r['ticker'],r['side'])].append(r)
repro=[]
for k,x in agg.items():
 if not all(z['cal_use'] is not None for z in x):continue
 a=float(np.mean([z['ask'] for z in x]));cu=float(np.mean([z['cal_use'] for z in x]));repro.append({**x[0],'ask':a,'cal_use':cu,'cal_cap':min(cu,a)})
# Chronological exploratory isotonic using one selected ticker-side per dated game: Dec 1-2 train; Dec 3 check.
train=[r for r in rows if r['date'] in ('2026-12-01','2026-12-02') and r['cal'] is not None];test=[r for r in rows if r['date']=='2026-12-03' and r['cal'] is not None];iso={}
for field in ('cal','ask'):
 if train and test:
  reg=IsotonicRegression(out_of_bounds='clip',y_min=.001,y_max=.999).fit([r[field] for r in train],[r['y'] for r in train]);pred=reg.predict([r[field] for r in test]);y=np.array([r['y'] for r in test]);base=np.array([r[field] for r in test]);iso[field]={'train_n':len(train),'test_n':len(test),'train_dates':sorted({r['date'] for r in train}),'test_dates':sorted({r['date'] for r in test}),'x_thresholds':reg.X_thresholds_.tolist(),'y_thresholds':reg.y_thresholds_.tolist(),'test_brier':float(np.mean((pred-y)**2)),'baseline_brier':float(np.mean((base-y)**2)),'test_logloss':float(np.mean(-y*np.log(np.clip(pred,.001,.999))-(1-y)*np.log1p(-np.clip(pred,.001,.999)))),'baseline_logloss':float(np.mean(-y*np.log(np.clip(base,.001,.999))-(1-y)*np.log1p(-np.clip(base,.001,.999))))}
out={'tickets_dec03':{'n':len(td3),'all_in_cost':sum(float(t['stake'] or 0) for t in td3),'payout':sum(float((t['pnl'] or 0)+(t['stake'] or 0)) for t in td3),'net':sum(float(t['pnl'] or 0) for t in td3),'ticket_records':td3},'inventory':{'all_graded_complete_tickets':len(tickets),'ticket_dates':dict(collections.Counter(t['date'] for t in tickets)),'dec3_unique_sides':len(d3),'dec3_leg_occurrences':len(slots),'excluded':dict(skips),'prereg_note':'Selected actual tickets, not preregistered calibration forecasts. Reapplied current production for NBA/NHL/NFL. CBB uses its separately saved calibrated p only when raw model p passes serve cap, not a production cal_prob mapping. Model version and per-leg quote timestamp not independently authenticated.'},'dec03_unique_segments':groups(d3,['sport','market']),'dec03_floor_tag_occurrences':groups(slots,['floor']),'dec03_probability_bands_unique':groups(d3,['band']),'idea235':{'source_scope':'All located graded_complete correction tickets Nov 28-Dec 3; only Dec 1-3 corrections are present. Unique ticker-side, earliest receipt; explicit date bootstrap has only three dates. cal_cap=min(recorded cal_use, same-side ask), cal=recorded cal_p/p_adj; prior Nov28-30 tickets lack graded_complete correction records and are excluded.','all':sumstats(rows,'date'),'late_dec03_game_cluster':sumstats(d3,'game'),'by_family':groups(rows,['sport','market'],'date'),'by_band':groups(rows,['band'],'date'),'by_family_band':groups(rows,['sport','market','band'],'date'),'exp180_style_reproduction':sumstats(repro,'date'),'isotonic':iso},'graded_unique':rows}
grid={}
for fl in (.70,.75,.80,.85):
 for target in (50,100,250,500,1000):
  x=[r for r in td3 if r['floor']==fl and r['target']==target];grid[f'{fl:.2f}|{target}']={'tickets':len(x),'tags':[r['tag'] for r in x],'nominal_target_reached':sum(isinstance(r['filled_multiple'],(int,float)) and r['filled_multiple']>=target for r in x),'all_lost':all(r['won'] is False for r in x) if x else None,'details':[{k:r[k] for k in ('tag','filled_multiple','n_legs','logged_cal_min','logged_cal_missing','logged_cal_below_floor','raw_serve_missing_count','replayed_production_missing','replayed_production_below_floor')} for r in x]}
out['tickets_dec03']['grid']=grid
out['tickets_dec03']['roi']=out['tickets_dec03']['net']/out['tickets_dec03']['all_in_cost'] if out['tickets_dec03']['all_in_cost'] else None
(O/'ticket_results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps({'tickets':out['tickets_dec03'],'inventory':out['inventory'],'idea_all':out['idea235']['all'],'exp180':out['idea235']['exp180_style_reproduction'],'isotonic':iso},indent=2))
