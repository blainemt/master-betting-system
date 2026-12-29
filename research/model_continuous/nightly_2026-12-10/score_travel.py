#!/usr/bin/env python3
"""Score frozen schedule model against final scores and timestamped same-run CBB shadow ladders."""
import collections,json,re,sys
from pathlib import Path
import numpy as np,pandas as pd
from scipy.stats import norm
R=Path('/workspace/master-betting');O=Path('/workspace/overnight_dec10');sys.path.insert(0,str(R));sys.path.insert(0,str(O))
from travel_fit import panel
import os
INTERCEPT=os.environ.get('WITH_INTERCEPT')=='1'
from research.cbb.market_anchor import implied_lines,anchored_side_p
from research.cbb.regular_cohort import bucket_obs,regular_table
F=json.loads((O/'frozen_travel.json').read_text()); feat=F['features']; games=panel([2027]);games['date']=pd.to_datetime(games.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d'); games=games[games.date<='2026-12-09'].copy()
for f in ('total','margin'):
 co=F['fits'][f];games['shift_'+f]=(co['intercept'] if INTERCEPT else 0.0)+sum((games[k]-F['feature_mean'][k])/F['feature_sd'][k]*v for k,v in co['coefficients_per_sd'].items())
games=games.set_index('game_id');cl=pd.read_parquet(R/'data/cbb/closing_lines.parquet');cl=cl[cl.season==2027].sort_values(['game_id','priority']).drop_duplicates('game_id');cl['game_id']=cl.game_id.astype(str); games=games.join(cl.set_index('game_id')[['total','home_spread']],how='left')
def calc_delta(d,col,unit):
 t=d.groupby(unit).agg(n=('delta','size'),s=('delta','sum'));n=t.n.to_numpy();s=t.s.to_numpy();v=s.sum()/n.sum();rng=np.random.default_rng(20261210);inds=rng.integers(0,len(n),(10000,len(n)));b=s[inds].sum(1)/n[inds].sum(1);return {'mean':float(v),'ci95':np.quantile(b,[.025,.975]).tolist(),'p':min(1.,float((2*min((b<=0).sum(),(b>=0).sum())+1)/(len(b)+1))),'clusters':len(n)}
out={'closing':{},'quotes':{},'exclusions':{}};tests=[]
for fam,y,ln,sh in [('total','total_result','total','shift_total'),('margin','margin_result','home_spread','shift_margin')]:
 d=games.dropna(subset=[y,ln,sh]).copy();d['resid']=d[y]-d[ln] if fam=='total' else d[y]+d[ln];d['delta']=(d.resid-d[sh])**2-d.resid**2;d['game']=d.index;res={'n':len(d),'dates':int(d.date.nunique()),'mean_residual':float(d.resid.mean()),'mean_shift':float(d[sh].mean()),'delta_mse_date':calc_delta(d,'delta','date'),'delta_mse_game':calc_delta(d,'delta','game')};out['closing'][fam]=res;tests.append((f'closing_{fam}',res['delta_mse_date']['p']))
# Record and group individual archived quote observations, only complete per-game runs.
fore={}
for l in (R/'research/cbb_track_2026-11-30/shadow/forecasts.jsonl').open():
 try:
  q=json.loads(l);k=(str(q['game_id']),q['run_id'])
  if k[0] in games.index and not q.get('dry_run'):fore[k]=q
 except (ValueError,KeyError):pass
runs=collections.defaultdict(list);skip=collections.Counter()
for l in (R/'research/cbb_track_2026-11-30/shadow/quotes.jsonl').open():
 try:
  q=json.loads(l);k=(str(q['game_id']),q['run_id'])
  if k not in fore or q.get('dry_run') or q.get('family') not in ('total','spread','winner'):continue
  obs=pd.Timestamp(q['observed_at']);start=pd.Timestamp(q['start_utc']);fo=fore[k]
  if pd.Timestamp(fo['observed_at'])>obs or obs>start-pd.Timedelta(minutes=30):continue
  if q.get('frozen_model_sha256')!=fo.get('frozen_model_sha256'):continue
  runs[k].append(q)
 except (ValueError,KeyError,TypeError):skip['invalid_quote']+=1
best={}
for k,L in runs.items():
 end=max(q['observed_at'] for q in L)
 if k[0] not in best or end>best[k[0]][0]:best[k[0]]=(end,k,L)
def normalize(x):return re.sub('[^a-z0-9]','',str(x).lower())
def direction(q,f):
 t=normalize(re.sub(r'\s+wins by.*$','',q['yes_sub_title'],flags=re.I)); h=normalize(f['home']);a=normalize(f['away'])
 hm=bool(t and h and (t==h or t in h or h in t));am=bool(t and a and (t==a or t in a or a in t))
 return 1 if hm and not am else -1 if am and not hm else None
rel=regular_table();rows=[]
for gid,(_,k,L) in best.items():
 f=fore[k];linelegs=[];dirs={}
 for q in L:
  fam=q['family'];dr=direction(q,f) if fam in ('spread','winner') else 1;dirs[q['ticker']]=dr
  if dr is None:continue
  linelegs.append(dict(game=gid,bet_side='yes',mkt={'total':'TOTAL','spread':'SPREAD','winner':'ML'}[fam],side=('home' if dr==1 else 'away') if fam!='total' else 'over',X=q.get('floor_strike'),yes_bid=q.get('yes_bid'),yes_ask=q.get('yes_ask')))
 lines=implied_lines(linelegs).get(gid,{});g=games.loc[gid]
 for q in L:
  fam=q['family'];dr=dirs[q['ticker']];x=q.get('floor_strike');p=q.get('model_p');ln=lines.get('total' if fam=='total' else 'home_margin')
  if fam not in ('total','spread'):continue
  if dr is None or ln is None or x is None or p is None or not 0<=p<=1:skip['missing_line_direction_or_model']+=1;continue
  if fam=='total' and not q.get('yes_sub_title','').lower().startswith('over'):skip['unrecognized_total']+=1;continue
  result=g.total_result if fam=='total' else dr*g.margin_result
  if result==x:skip['push']+=1;continue
  yes=int(result>x);mkt=fam.upper();side='over' if fam=='total' else ('home' if dr==1 else 'away');shift=g.shift_total if fam=='total' else g.shift_margin
  for s,y,pm in [('yes',yes,p),('no',1-yes,1-p)]:
   ask=q.get(s+'_ask');bid=q.get(s+'_bid')
   if not isinstance(ask,(int,float)) or not 0<ask<1 or bid is None or not 0<=bid<=ask:skip['invalid_side_price']+=1;continue
   cal,_=bucket_obs('synthetic_alt_'+fam,pm,rel)
   if cal is None:skip['missing_cal']+=1;continue
   args=dict(mkt=mkt,X=x,side=side,bet_side=s,model_p=pm)
   if fam=='total':a=anchored_side_p(**args,line_total=ln);b=anchored_side_p(**args,line_total=ln+shift/.9)
   else:a=anchored_side_p(**args,line_home_margin=ln);b=anchored_side_p(**args,line_home_margin=ln+shift)
   base=min(cal,a);treat=min(base,b);rows.append(dict(ticker=q['ticker'],game=gid,date=g.date,fam=fam,side=s,ask=ask,y=y,baseline=base,treatment=treat,cal=cal,model=pm,observed=q['observed_at'],ladder_completed=max(z['observed_at'] for z in L),start=q['start_utc']))
df=pd.DataFrame(rows);df.to_csv(O/('travel_quotes'+('_int' if INTERCEPT else '')+'.csv.gz'),index=False,compression='gzip');out['exclusions']=dict(skip);out['quote_ladder_games']=len(best)
def ll(y,p):
 p=np.clip(p,.001,.999);return -y*np.log(p)-(1-y)*np.log1p(-p)
for fam in ('total','spread'):
 d=df[df.fam==fam].copy();res={'n':len(d),'games':int(d.game.nunique()),'dates':int(d.date.nunique())}
 if len(d):
  for metric in ('brier','log_loss'):
   loss=lambda p:(p-d.y)**2 if metric=='brier' else ll(d.y,p)
   d['delta']=loss(d.treatment)-loss(d.baseline);res[metric]={'baseline':float(loss(d.baseline).mean()),'treatment':float(loss(d.treatment).mean()),'ask':float(loss(d.ask).mean()),'date':calc_delta(d,'delta','date'),'game':calc_delta(d,'delta','game')};tests.append((f'{fam}_{metric}',res[metric]['date']['p']))
  drop=d[(d.baseline>=.8)&(d.ask>=.825)&(d.treatment<.8)].copy();res['dropped']={'n':len(drop),'games':int(drop.game.nunique()),'hit':float(drop.y.mean()) if len(drop) else None,'fee_adjusted_return':float((drop.y-drop.ask-.07*drop.ask*(1-drop.ask)).mean()) if len(drop) else None}
 out['quotes'][fam]=res
# Holm family of six with missing tests = 1.
pmap=dict(tests);names=['closing_total','closing_margin','total_brier','total_log_loss','spread_brier','spread_log_loss'];o=sorted(range(len(names)),key=lambda i:pmap.get(names[i],1));adj={};m=0
for rank,i in enumerate(o):
 m=max(m,(len(names)-rank)*pmap.get(names[i],1));adj[names[i]]=min(1,m)
out['holm_p']=adj;out['family']=names;out['limitations']='Retrospective, historically settled; implied ladder is within one run but individual quotes may have changed by ladder completion; no proof of executable combo prices. No prospective issuance.'
(O/('travel_results'+('_int' if INTERCEPT else '')+'.json')).write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2))
