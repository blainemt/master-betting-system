#!/usr/bin/env python3
"""AFL-25 research only: walk-forward 85-95c pregame Kalshi legs and winning-side alts."""
import os, json, argparse, math, time
from pathlib import Path
import numpy as np, pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression

IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'))
OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.')); OUT.mkdir(parents=True,exist_ok=True)
ap=argparse.ArgumentParser(); ap.add_argument('--sport',default='NBA'); ap.add_argument('--smoke',action='store_true')
args=ap.parse_args()
MAX='2026-12-26'
d=pd.read_parquet(next(IN.rglob('legs.parquet')))
assert (d.date<=MAX).all(), 'date cutoff violation'
if args.sport=='CORE': d=d[d.sport.isin(['NBA','NFL','NHL'])].copy()
elif args.sport!='ALL': d=d[d.sport==args.sport].copy()
d=d.sort_values(['date','game','ticker','side']).reset_index(drop=True)
rng=np.random.default_rng(24)
started=time.time()

def masks(z):
 one=pd.Series(True,index=z.index)
 preferred=~z.leg_type.eq('player_no')
 close=z.pre_spread.le(np.where(z.sport.eq('NBA'),6,np.where(z.sport.eq('NHL'),1.5,3.5)))
 m={
 'all':one,
 'preferred_no_player_ceilings':preferred,
 'dominant':z.dominant.eq(1),
 'underdog':z.dominant.eq(0),
 'dominant_game':z.dominant.eq(1)&z.leg_type.eq('game_team'),
 'underdog_game':z.dominant.eq(0)&z.leg_type.eq('game_team'),
 'strong_dominant':z.team_open.ge(.65)&preferred,
 'dominant_player_floor':z.dominant.eq(1)&z.leg_type.eq('player_yes'),
 'role_locked_floor':z.leg_type.eq('player_yes')&z.starter_rate10.ge(.8)&z.prior_10g_hit_rate.ge(.8),
 'role_locked_close':z.leg_type.eq('player_yes')&z.starter_rate10.ge(.8)&close,
 'stable_minutes_floor':z.leg_type.eq('player_yes')&z.minutes_cv_last_10.le(.2)&z.floor_gap.ge(0),
 'close_game':close&preferred,
 'positive_steam':z.steam.gt(0)&preferred,
 'negative_steam':z.steam.lt(0)&preferred,
 'tight_quote':(z.ask-z.bid).le(.020001)&preferred,
 'early_entry':z.lead_min.ge(120)&preferred,
 'late_entry':z.lead_min.lt(30)&preferred,
 'rested':z.is_b2b.eq(0)&preferred,
 'no_injury_listed':z.injury_listed.eq(0)&preferred,
 'totals':z.leg_type.eq('game_total'),
 'player_yes':z.leg_type.eq('player_yes'),
 }
 for f in sorted(z.family.unique()):
  m['family_'+f]=z.family.eq(f)&preferred
 return {k:v.fillna(False).to_numpy(dtype=bool) for k,v in m.items()}

def clustered(z,col='profit'):
 if len(z)<2:return 0.,1.
 mu=z[col].mean()
 # Use the more conservative of game- and date-clustered errors.
 ts=[]
 for c in ['game','date']:
  g=(z[col]-mu).groupby(z[c]).sum().to_numpy()
  k=len(g)
  if k<2:return 0.,1.
  se=math.sqrt(k/(k-1)*np.square(g).sum())/len(z)
  ts.append(mu/se if se>0 else 0.)
 t=min(ts,key=abs)
 k=min(z.game.nunique(),z.date.nunique())
 p=float(stats.t.sf(t,max(k-1,1)))
 return float(t),p

def summarize(z):
 if len(z)==0:return dict(n=0,games=0,dates=0,hit=None,ask=None,roi=None,profit=0.,t=0.,p=1.)
 t,p=clustered(z)
 return dict(n=int(len(z)),games=int(z.game.nunique()),dates=int(z.date.nunique()),
 hit=float(z.hit.mean()),ask=float(z.ask.mean()),roi=float(z.profit.sum()/z.cost.sum()),
 profit=float(z.profit.sum()),t=t,p=p)

dates=np.array(sorted(d.date.unique()))
cuts=sorted(set([dates[int(len(dates)*q)] for q in [.4,.55,.7,.85]])) if len(dates)>=5 else []
folds=[]
for i,c in enumerate(cuts):
 end=cuts[i+1] if i+1<len(cuts) else '2026-12-27'
 folds.append((c,end))

bands={'85_95':(.85,.95),'85_90':(.85,.90),'90_95':(.90,.95)}
def bandmask(z,b):
 lo,hi=bands[b]
 if b=='85_90':return ((z.ask>=lo-1e-9)&(z.ask<hi-1e-9)).to_numpy()
 return ((z.ask>=lo-1e-9)&(z.ask<=hi+1e-9)).to_numpy()

allmask=masks(d)
rows=[]; selected_parts=[]; fixed={}
for b in bands:
 for name,mk in allmask.items():
  fixed[(b,name)]=mk&bandmask(d,b)

# Expanding walk-forward: choose rules using only dates before each fold.
fold_log=[]
for c,end in folds:
 trm=(d.date<c).to_numpy(); tem=((d.date>=c)&(d.date<end)).to_numpy()
 candidates=[]
 for key,mk in fixed.items():
  tr=d.loc[mk&trm]
  if len(tr)<40 or tr.game.nunique()<15:continue
  roi=float(tr.profit.sum()/tr.cost.sum())
  # Shrink small samples toward zero.
  score=roi*len(tr)/(len(tr)+100)
  candidates.append((score,key,len(tr),roi))
 candidates.sort(reverse=True,key=lambda x:x[0])
 chosen=[x for x in candidates[:3] if x[0]>0]
 union=np.zeros(len(d),dtype=bool)
 for _,key,_,_ in chosen:union|=fixed[key]
 part=d.loc[union&tem].copy();part['fold']=c
 selected_parts.append(part)
 fold_log.append(dict(start=c,end=end,train_n=int(trm.sum()),test_n=int(tem.sum()),
 chosen=[dict(band=k[0],rule=k[1],train_n=n,train_roi=r) for _,k,n,r in chosen],
 selected=summarize(part)))
 print('fold',c,end,'selected',len(part),flush=True)

oos=d.date.ge(cuts[0]).to_numpy() if cuts else np.zeros(len(d),bool)
for (b,name),mk in fixed.items():
 s=summarize(d.loc[mk&oos])
 rows.append(dict(kind='fixed_rule',band=b,rule=name,**s))

sel=pd.concat(selected_parts,ignore_index=True) if selected_parts else d.iloc[:0].copy()
rows.append(dict(kind='walk_forward_selected',band='85_95',rule='prior_folds_top3',**summarize(sel)))

# Walk-forward calibrated models anchored to market price.
features=['ask','bid','steam','pre_spread','starter_rate10','is_b2b','min_mean10','minutes_cv_last_10',
 'floor_gap','prior_10g_hit_rate','injury_listed','lead_min','team_open','dominant','dominance']
def X(z):
 x=z[features].astype(float).copy()
 for lt in ['game_team','game_total','player_yes','player_no']:x['lt_'+lt]=z.leg_type.eq(lt).astype(float)
 x['yes']=z.side.eq('yes').astype(float)
 return x.to_numpy()

preds={k:np.full(len(d),np.nan) for k in ['logistic','hgb']}
for c,end in folds:
 tr=d[d.date<c]; teidx=np.where(((d.date>=c)&(d.date<end)).to_numpy())[0]
 if len(tr)<100 or tr.hit.nunique()<2 or len(teidx)==0:continue
 xt=X(tr); xe=X(d.iloc[teidx])
 med=np.nanmedian(np.where(np.isfinite(xt),xt,np.nan),axis=0) if False else np.array([
   np.nanmedian(xt[:,j]) if np.isfinite(xt[:,j]).any() else 0. for j in range(xt.shape[1])])
 def fill(v):return np.where(np.isfinite(v),v,med)
 a,bv=fill(xt),fill(xe)
 mu=a.mean(0); sd=a.std(0);sd[sd<1e-8]=1
 lr=LogisticRegression(C=.1,max_iter=500)
 lr.fit((a-mu)/sd,tr.hit)
 preds['logistic'][teidx]=lr.predict_proba((bv-mu)/sd)[:,1]
 hg=HistGradientBoostingClassifier(max_iter=20 if args.smoke else 150,max_leaf_nodes=15,
   learning_rate=.05,l2_regularization=10,min_samples_leaf=50,random_state=24)
 hg.fit(a,tr.hit)
 preds['hgb'][teidx]=hg.predict_proba(bv)[:,1]
 print('model fold',c,flush=True)

calibration={}
for model,p in preds.items():
 valid=np.isfinite(p)
 if valid.any():
  calibration[model]=dict(n=int(valid.sum()),brier=float(np.mean((p[valid]-d.hit.to_numpy()[valid])**2)),
   market_brier=float(np.mean((d.ask.to_numpy()[valid]-d.hit.to_numpy()[valid])**2)))
 for b in bands:
  for threshold in [0.,.01,.02,.03,.05]:
   mk=valid&bandmask(d,b)&((p-d.cost.to_numpy())>=threshold)&(~d.leg_type.eq('player_no').to_numpy())
   rows.append(dict(kind='model',band=b,rule=f'{model}_edge_{threshold:.2f}',**summarize(d.loc[mk])))

# Cross-game tickets from out-of-sample predictions. RFQ ratios are empirical approximations.
RFQ={'small_ticket_empirical_0.862':.862,'december_median_0.629':.629,'stress_0.40':.40}
def build_tickets(z,k,score):
 tickets=[]
 for date,g in z.groupby('date',sort=True):
  g=g.assign(_score=score.loc[g.index]).sort_values('_score',ascending=False)
  g=g.drop_duplicates('game')
  arr=list(g.itertuples())
  for i in range(0,len(arr)-k+1,k):
   t=arr[i:i+k]
   tickets.append(dict(date=date,win=float(all(r.hit==1 for r in t)),
      fair_mult=float(1/np.prod([r.ask for r in t]))))
 return pd.DataFrame(tickets)

ticket_rows=[]
pools={}
base=d.loc[oos & ~d.leg_type.eq('player_no')].copy()
pools['all_preferred']=base
pools['dominant']=base[base.dominant.eq(1)]
pools['underdog']=base[base.dominant.eq(0)]
pools['walk_forward_selected']=sel
for model,p in preds.items():
 mk=np.isfinite(p)&((p-d.cost.to_numpy())>=0)&(~d.leg_type.eq('player_no').to_numpy())
 pools[model+'_positive']=d.loc[mk].copy()

for pool,z in pools.items():
 for b in ['85_95','90_95']:
  zz=z.loc[bandmask(z,b)].copy() if len(z) else z.copy()
  for k in [3,5,8,12]:
   if len(zz):
    if pool in ['logistic_positive','hgb_positive']:
     model=pool.split('_')[0]
     score=pd.Series(preds[model][zz.index.to_numpy()]-zz.cost.to_numpy(),index=zz.index)
    else:score=zz.ask
    t=build_tickets(zz,k,score)
   else:t=pd.DataFrame()
   for label,ratio in RFQ.items():
    row=dict(kind='ticket',band=b,rule=f'{pool}|{k}legs|{label}',pool=pool,legs=k,rfq_ratio=ratio,n=int(len(t)))
    if len(t):
     ret=t.win*t.fair_mult*ratio-1
     daily=ret.groupby(t.date).sum()
     # cluster by date
     mu=float(ret.mean()); gg=(ret-mu).groupby(t.date).sum().to_numpy(); nd=len(gg)
     se=math.sqrt(nd/(nd-1)*np.square(gg).sum())/len(ret) if nd>1 else 0
     tv=mu/se if se>0 else 0.
     boot=np.empty(5000 if not args.smoke else 50)
     sums=daily.to_numpy(); counts=t.groupby('date').size().to_numpy()
     for j in range(len(boot)):
      ix=rng.integers(0,nd,nd);boot[j]=sums[ix].sum()/counts[ix].sum()
     eq=np.cumsum(2.5*ret.to_numpy()); dd=np.maximum.accumulate(np.r_[0,eq])[1:]-eq
     row.update(hit=float(t.win.mean()),roi=mu,profit=float(2.5*ret.sum()),dates=int(nd),t=float(tv),
       p=float(stats.t.sf(tv,max(nd-1,1))) if nd>1 else 1.,
       ci_low=float(np.quantile(boot,.025)),ci_high=float(np.quantile(boot,.975)),max_drawdown_usd=float(dd.max()))
    else:row.update(hit=None,roi=None,profit=0.,dates=0,t=0.,p=1.)
    ticket_rows.append(row)
 print('tickets',pool,flush=True)

allrows=rows+ticket_rows
ps=np.array([r['p'] for r in allrows],float)
order=np.argsort(ps); q=np.empty(len(ps)); prev=1.
for rank in range(len(ps)-1,-1,-1):
 ix=order[rank];prev=min(prev,ps[ix]*len(ps)/(rank+1));q[ix]=prev
for r,v in zip(allrows,q):
 r['bh_q']=float(v)
 r['paper_candidate']=bool(r.get('roi') is not None and r['roi']>0 and r['n']>=50 and r['dates']>=5 and r['t']>=3 and v<=.05)

def clean(o):
 if isinstance(o,dict):return {str(k):clean(v) for k,v in o.items()}
 if isinstance(o,list):return [clean(v) for v in o]
 if isinstance(o,(np.integer,)):return int(o)
 if isinstance(o,(float,np.floating)):return float(o) if np.isfinite(o) else None
 return o

result=dict(batch='AFL-25',sport=args.sport,research_only=True,rows=len(d),
 date_min=str(d.date.min()) if len(d) else None,date_max=str(d.date.max()) if len(d) else None,
 cutoff=MAX,variants=len(allrows),paper_candidates=sum(r['paper_candidate'] for r in allrows),
 calibration=calibration,folds=fold_log,runtime_s=time.time()-started,
 notes=['Historical dates were examined by earlier research; not an untouched holdout.',
 'Single-leg ROI uses recorded Kalshi asks plus conservative rounded taker fee.',
 'Parlay ROI uses approximate all-in empirical RFQ ratios from DISC-002/003, not actual quotes for these tickets.',
 'Dominant side is determined from opening consensus only.',
 'Daily ticket construction is retrospective across the slate; quotes within a day may occur at different times.'])
pd.DataFrame(allrows).to_csv(OUT/'variants.csv',index=False)
(OUT/'result.json').write_text(json.dumps(clean(result),indent=2))
with open(OUT/'multiple_testing_ledger.jsonl','w') as f:
 for r in allrows:
  f.write(json.dumps(clean(dict(study='AFL-25',sport=args.sport,variant=f"{r['kind']}|{r['band']}|{r['rule']}",
   n=r['n'],roi=r.get('roi'),t=r['t'],p=r['p'],bh_q=r['bh_q'],status='paper_candidate' if r['paper_candidate'] else 'not_promoted')))+chr(10))
print(json.dumps(clean({k:result[k] for k in ['batch','sport','rows','date_max','variants','paper_candidates','runtime_s']})),flush=True)
