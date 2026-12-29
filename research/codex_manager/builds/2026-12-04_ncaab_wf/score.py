#!/usr/bin/env python3
import pandas as pd,numpy as np,json,glob,itertools,math
from pathlib import Path
from scipy.special import ndtr
P=Path(__file__).resolve().parent; ROOT=P.parents[3]
d=pd.read_csv(P/'walkforward_games.csv')
assert d.game_id.is_unique and (pd.to_datetime(d.training_cutoff_utc,utc=True)<=pd.to_datetime(d.start_utc,utc=True)).all()
def summary(x,cols=('p_model','p_home_rate','p_elo')):
 y=x.y.to_numpy();out={'n':len(x)}
 for c in cols:
  p=np.clip(x[c].to_numpy(),1e-9,1-1e-9)
  out[c]={'ll':float(np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))),'brier':float(np.mean((p-y)**2))}
 return out

def reliability(x):
 out={}
 for lo in (.7,.8):
  s=x[(x.p_model>=lo)&(x.p_model<lo+.1)]
  out[f'{lo:.1f}-{lo+.1:.1f}']={'n':len(s),'mean_p':float(s.p_model.mean()) if len(s) else None,'hits':int(s.y.sum()),'rate':float(s.y.mean()) if len(s) else None}
 return out

def american(x):
 x=np.asarray(x,dtype=float);out=np.empty_like(x);neg=x<0;out[neg]=-x[neg]/(-x[neg]+100);out[~neg]=100/(x[~neg]+100);return out

def paired(x):
 y=x.y.to_numpy(); a=x.p_model.to_numpy(); b=x.p_market.to_numpy()
 loss=lambda p: -y*np.log(p)-(1-y)*np.log1p(-p)
 diffs=[loss(a)-loss(b),(a-y)**2-(b-y)**2]
 clusters=np.column_stack([pd.Series(z).groupby(x.day.reset_index(drop=True)).sum().to_numpy() for z in diffs])
 obs=np.abs(clusters.sum(axis=0));n=len(clusters)
 if n<=18:
  signs=np.array(list(itertools.product([-1,1],repeat=n)),dtype=float); vals=np.abs(signs@clusters);pv=(vals>=obs-1e-12).mean(axis=0)
 else:
  rng=np.random.default_rng(20261204);ex=np.zeros(2)
  for _ in range(100):
   signs=rng.choice([-1.,1.],size=(1000,n));ex+=(np.abs(signs@clusters)>=obs-1e-12).sum(axis=0)
  pv=(ex+1)/100001
 order=np.argsort(pv);adj=np.empty(2);running=0
 for rank,i in enumerate(order):running=max(running,(2-rank)*pv[i]);adj[i]=min(1,running)
 return {'date_clusters':n,'mean_ll_model_minus_market':float(np.mean(diffs[0])),'mean_brier_model_minus_market':float(np.mean(diffs[1])),'raw_p_ll':float(pv[0]),'raw_p_brier':float(pv[1]),'holm_p_ll':float(adj[0]),'holm_p_brier':float(adj[1]),'method':'two-sided date-cluster sign randomization; exact if <=18 dates, else 100000 draws seed 20261204'}
def market_stats(x):
 x=x.copy();x['p_market']=american(x.home_price)/(american(x.home_price)+american(x.away_price));x=x[(x.p_market>0)&(x.p_market<1)]
 if not len(x):return {'n':0}
 return {'scores':summary(x,('p_model','p_home_rate','p_elo','p_market')),'test':paired(x),'first':x.day.min(),'last':x.day.max()}
def spread_stats(x):
 x=x.copy();margin=x.home_score-x.away_score+x.line;push=margin==0; x=x[~push].copy();margin=margin[~push]
 if not len(x):return {'n':0,'pushes':int(push.sum())}
 y=(margin>0).astype(float);pred=x.mean_margin+x.line; win=(pred>0)==y.astype(bool)
 p=ndtr((x.mean_margin+x.line)/13.5)
 return {'n':len(x),'pushes':int(push.sum()),'correct_side':int(win.sum()),'accuracy':float(win.mean()),'home_cover_rate':float(y.mean()),'p_home_cover_brier':float(np.mean((p-y)**2)),'note':'fixed normal margin sd 13.5, continuity and zero/tie conditioning ignored; descriptive, no return calculation'}
results={'all':summary(d),'by_season':{str(s):summary(x) for s,x in d.groupby('season')},'reliability_home':reliability(d),'reliability_home_by_season':{str(s):reliability(x) for s,x in d.groupby('season')}}
m=pd.read_csv(P/'market_candidates.csv');m.game_id=m.game_id.astype(int)
x=m.merge(d,on='game_id',validate='many_to_one',suffixes=('_quote',''))
x=x[(x.home_quote==x.home)&(x.away_quote==x.away)].copy()
x['capture']=pd.to_datetime(x.fetched_at,utc=True);x['tip']=pd.to_datetime(x.start_utc,utc=True)
x=x[(x.capture<x.tip)&((x.tip-x.capture)<=pd.Timedelta(minutes=15))]
x=x.sort_values('capture').drop_duplicates(['game_id','market'],keep='last')
x.to_csv(P/'matched_pretip_quotes.csv',index=False)
ml=x[(x.market=='moneyline')&x.home_price.notna()&x.away_price.notna()&(abs(x.home_price)>=100)&(abs(x.away_price)>=100)]
sp=x[(x.market=='spread')&x.line.notna()]
results['primary_pretip_proxy']=market_stats(ml);results['spread_pretip_proxy']=spread_stats(sp)
# Independently selected archive provider's labeled close, fetched after the historical games. Sensitivity only.
cl=pd.read_parquet(P/'retrospective_closes_snapshot.parquet');cl=cl[cl.phase=='explicit_close'].copy();assert cl.game_id.is_unique
cl=cl.merge(d,on='game_id',validate='one_to_one',suffixes=('_source',''))
ml2=cl[cl.home_ml.notna()&cl.away_ml.notna()&(abs(cl.home_ml)>=100)&(abs(cl.away_ml)>=100)].rename(columns={'home_ml':'home_price','away_ml':'away_price'})
sp2=cl[cl.home_spread.notna()].rename(columns={'home_spread':'line'})
results['retrospective_labelled_close']=market_stats(ml2)
results['retrospective_labelled_close_by_season']={str(s):market_stats(v) for s,v in ml2.groupby('season')}
results['retrospective_spread']=spread_stats(sp2)
ml2.to_csv(P/'retrospective_moneyline_matches.csv',index=False)
# Grade the first genuinely pre-tip forecast per event, using the frozen input snapshot's final scores.
fore=[]
for p in sorted(glob.glob(str(ROOT/'research/ncaab/capture/forecasts/forecast_*.parquet'))):
 f=pd.read_parquet(p,columns=['game_id','start_utc','p_home_win','forecast_created_at'])
 f['source_file']=Path(p).name;fore.append(f)
f=pd.concat(fore,ignore_index=True);f['created']=pd.to_datetime(f.forecast_created_at,utc=True);f['tip']=pd.to_datetime(f.start_utc,utc=True)
f=f[f.created<f.tip].sort_values('created').drop_duplicates('game_id')
g=pd.read_parquet(P/'games_snapshot.parquet');g=g[g.final & g.home_score.notna() & g.away_score.notna() & (g.home_score!=g.away_score)]
f=f.merge(g[['game_id','home_score','away_score','home_display','away_display','game_day']],on='game_id',how='inner',validate='one_to_one')
f=f[f.tip<pd.Timestamp.now(tz='UTC')].copy();f['y']=(f.home_score>f.away_score).astype(int);f=f.rename(columns={'p_home_win':'p_model'})
f.to_csv(P/'capture_forward_grades.csv',index=False)
results['capture_forecast_grade']=summary(f,('p_model',)) if len(f) else {'n':0}
results['capture_forecast_grade']['first_day']=str(f.game_day.min()) if len(f) else None
results['capture_forecast_grade']['last_day']=str(f.game_day.max()) if len(f) else None
prev=pd.read_json(ROOT/'research/codex_manager/builds/2026-12-03_ncaab/forward_forecasts.jsonl',lines=True)
prev=prev.merge(g[['game_id','home_score','away_score']],on='game_id',how='inner')
results['dec3_build_grade']={'n':len(prev),'note':'No completed games matched' if not len(prev) else 'Matched completed forecasts; check timing individually'}
(P/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
print(json.dumps(results,indent=2))
