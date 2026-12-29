"""Preregistered offset logistic hypotheses and paired whole-game diagnostics."""
import os
for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS']:os.environ[k]='1'
import sys,json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.special import expit,logit
from scipy.optimize import minimize
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from engine.matchup.intensity import GROUPS
from scripts.matchup_E_eval import metrics
OUT=ROOT/'research/loop_runs/matchup_2026-10-30';SEED=103031

def bootstrap(a):
 if len(a)==0:return None
 a=np.asarray(a,dtype=float);rng=np.random.default_rng(SEED);samples=[]
 for start in range(0,5000,50):
  ix=rng.integers(0,len(a),(50,len(a)));s=a[ix].sum(axis=1);samples.append(s[:,:2]/s[:,2,None])
 z=np.concatenate(samples);s=a.sum(axis=0)
 return dict(brier_gain=float(s[0]/s[2]),ll_gain=float(s[1]/s[2]),brier_ci=np.quantile(z[:,0],[.025,.975]).tolist(),ll_ci=np.quantile(z[:,1],[.025,.975]).tolist(),draws=5000,games=len(a))

def gain(df,col):
 if not len(df):return None
 p=np.clip(df.p.to_numpy(),1e-6,1-1e-6);q=np.clip(df[col].to_numpy(),1e-6,1-1e-6);y=df.y.to_numpy()
 a=pd.DataFrame(dict(game=df.game.to_numpy(),b=(p-y)**2-(q-y)**2,l=-y*np.log(p)-(1-y)*np.log1p(-p)+y*np.log(q)+(1-y)*np.log1p(-q),n=1)).groupby('game')[['b','l','n']].sum().to_numpy();return bootstrap(a)

def fit(train,test,cols,fold,shuffle=False):
 assert (train.date<fold).all() and (test.cut>=fold).all()
 x=train[cols].to_numpy(float);xt=test[cols].to_numpy(float);scale=np.maximum(x.std(axis=0),.001);x=np.clip(x/scale,-10,10);xt=np.clip(xt/scale,-10,10)
 y=train.y.to_numpy().copy()
 if shuffle:np.random.default_rng(SEED).shuffle(y)
 p=np.clip(train.p.to_numpy(),.001,.999);off=logit(p);w=2**(-(pd.Timestamp(fold)-pd.to_datetime(train.date)).dt.days.to_numpy()/90)
 def objective(b):
  z=off+x@b;pr=expit(z);return float(np.sum(w*(np.logaddexp(0,z)-y*z))+20*b@b),x.T@(w*(pr-y))+40*b
 opt=minimize(objective,np.zeros(len(cols)),jac=True,method='L-BFGS-B',options={'maxiter':100})
 if not opt.success:raise RuntimeError(str(opt.message))
 return expit(logit(np.clip(test.p.to_numpy(),.001,.999))+np.clip(xt@opt.x,-.25,.25)),opt.x,scale

def predict(df,sport):
 fits=[];parts=[];sanity=[]
 first='2026-01-01' if sport in ['nba','nhl'] else '2025-07-01'
 for (cohort,stat,side),frame in df.groupby(['cohort','stat','side']):
  frame=frame.copy();frame['fold']=frame.cut.str[:7]+'-01'
  for fold,test in frame[frame.date>=first].groupby('fold',sort=True):
   train=frame[frame.date<fold]
   if cohort=='posted_saved_model':
    cutoff=pd.Timestamp(fold,tz='America/Los_Angeles')
    train=train.loc[train.graded_at.apply(lambda s:bool(isinstance(s,str) and s) and pd.Timestamp(s)<cutoff).astype(bool)]
   part=test.copy();n=len(train);ng=train.game.nunique()
   for group,cols in GROUPS.items():
    part[group]=part.p
    receipt=dict(cohort=cohort,stat=stat,side=side,fold=fold,group=group,n=n,games=int(ng),train_max_date=train.date.max() if n else None)
    if n<200 or ng<20:receipt['status']='blocked_insufficient_prior_real_training' if cohort=='posted_saved_model' else 'blocked_insufficient_training'
    else:
     q,b,scale=fit(train,test,cols,fold);part[group]=q;receipt.update(status='fit',coefficients=b.tolist(),scale=scale.tolist())
    fits.append(receipt)
   # First test fold only per stat/side: label permutation is a sanity diagnostic,
   # not a candidate or calibration claim; baseline prior-quality may be poor.
   if n>=200 and ng>=20 and not any(r['cohort']==cohort and r['stat']==stat and r['side']==side for r in sanity):
    q,b,scale=fit(train,test,GROUPS['combined'],fold,shuffle=True);tmp=test.copy();tmp['shuffle']=q
    sanity.append(dict(cohort=cohort,stat=stat,side=side,fold=fold,before=metrics(tmp,'p'),after=metrics(tmp,'shuffle'),mean_abs_logit_change=float(np.mean(abs(logit(q)-logit(np.clip(test.p.to_numpy(),.001,.999)))))))
   parts.append(part)
 return pd.concat(parts,ignore_index=True),fits,sanity

def selector(df,col,n):
 # Per-stat/side pool. Paired game clusters preserve all thresholds and dates.
 a=df.sort_values(['date','p','game','player','line'],ascending=[True,False,True,True,True]).groupby('date').head(n)
 b=df.sort_values(['date',col,'game','player','line'],ascending=[True,False,True,True,True]).groupby('date').head(n)
 sums={}
 for arm,z in enumerate([a,b]):
  for g,gg in z.groupby('game'):
   row=sums.setdefault(g,np.zeros(4));row[arm*2:arm*2+2]=[gg.y.sum(),len(gg)]
 ar=np.array(list(sums.values()));rng=np.random.default_rng(SEED);deltas=[]
 for _ in range(100):
  s=ar[rng.integers(0,len(ar),(50,len(ar)))].sum(axis=1);deltas.extend((s[:,2]/s[:,3]-s[:,0]/s[:,1]).tolist())
 ci=np.quantile(deltas,[.025,.975]).tolist()
 return dict(n=n,legs_before=len(a),legs_after=len(b),dates=int(a.date.nunique()),games=len(ar),hit_before=float(a.y.mean()),hit_after=float(b.y.mean()),hit_ci=ci,pass_noninferiority=ci[0]>=0,limitation='Diagnostic top-N marginal rows, not executable tickets; repeated player thresholds allowed in this ranking diagnostic; no selector promotion')

def evaluate(df):
 out={}
 for (cohort,stat,season),part in df.groupby(['cohort','stat','eval_season']):
  for name in GROUPS:
   affected=part[abs(part[name]-part.p)>1e-12];g=gain(affected,name);sides={}
   for side,z in part.groupby('side'):
    za=z[abs(z[name]-z.p)>1e-12]
    sides[side]=dict(before=metrics(z,'p'),after=metrics(z,name),affected_gain=gain(za,name),top10=selector(z,name,10),top20=selector(z,name,20),roles={})
    for rr,v in z.groupby('role'):
     sides[side]['roles'][rr]=dict(before=metrics(v,'p'),after=metrics(v,name),gain=gain(v,name))
   out[f'{cohort}/{stat}/{season}/{name}']=dict(n_rows=len(part),games=int(part.game.nunique()),dates=int(part.date.nunique()),first_date=part.date.min(),last_date=part.date.max(),affected_rows=len(affected),affected_games=int(affected.game.nunique()),affected_dates=int(affected.date.nunique()),gain=g,full_gain=gain(part,name),sides=sides,score_gate=bool(g and g['brier_ci'][0]>0 and g['ll_ci'][0]>0),decision='NO PROMOTION: pseudo baseline or uncertified saved-incumbent identity; multiple exploratory hypotheses; real training may be blocked')
   if cohort=='archived_real_counterfactual':
    market=part.copy();market['p']=market.market_p;out[f'{cohort}/{stat}/{season}/{name}']['vs_market']=gain(market,name)
 return out

def mean_effect(df,field):
 z=df[df[field].notna()].copy()
 if not len(z) or z.high.nunique()<2:return dict(n_rows=len(z),status='blocked_no_two_cohorts')
 sums=[]
 for g,a in z.groupby('game'):
  hi=a.high.to_numpy().astype(bool);v=a[field].to_numpy();sums.append([v[hi].sum(),hi.sum(),v[~hi].sum(),(~hi).sum()])
 a=np.array(sums,float);rng=np.random.default_rng(SEED);d=[]
 for _ in range(100):
  s=a[rng.integers(0,len(a),(50,len(a)))].sum(axis=1);ok=(s[:,1]>0)&(s[:,3]>0);d.extend((s[ok,0]/s[ok,1]-s[ok,2]/s[ok,3]).tolist())
 s=a.sum(axis=0);return dict(n_rows=len(z),games=len(a),dates=int(z.date.nunique()),high_n=int(s[1]),other_n=int(s[3]),high_mean=float(s[0]/s[1]),other_mean=float(s[2]/s[3]),high_minus_other=float(s[0]/s[1]-s[2]/s[3]),ci=np.quantile(d,[.025,.975]).tolist(),draws=5000,interpretation='Observational association, not causal effort; lagged player mean residual where named residual')

def mechanisms(sport):
 d=pd.read_pickle(OUT/f'G_{sport.upper()}_MECHANISMS.pkl.gz');first='2026-01-01' if sport in ['nba','nhl'] else '2025-07-01';d=d[d.date>=first];out={}
 for (stat,rr),z in d.groupby(['stat','role']):
  out[f'{stat}/{rr}']={field:mean_effect(z,field) for field in ['residual','minutes_residual','rate_residual']}
 g=pd.DataFrame(json.loads((OUT/f'G_{sport.upper()}_GAMES.json').read_text()));g=g[(g.date>=first)&g.completed].copy();g['blowout']=(abs(g.home_score-g.away_score)>={'nba':20,'nhl':4,'nfl':21,'cfb':28}[sport]).astype(float);g['total_residual']=g.home_score+g.away_score-g.market_total
 out['games']={field:mean_effect(g,field) for field in ['blowout','total_residual']+([x for x in ['pace_proxy','penalties','pim'] if x in g])}
 return out

def main(sport):
 df=pd.read_pickle(OUT/f'G_{sport.upper()}_FEATURES.pkl.gz');df['eval_season']=df.date.str[:4]
 # Football Jan belongs to prior season; tests start July2025.
 if sport in ['nfl','cfb']:df['eval_season']=(pd.to_datetime(df.date).dt.year-(pd.to_datetime(df.date).dt.month<7).astype(int)).astype(str)
 pred,fits,sanity=predict(df,sport);print(sport,'predicted',len(pred),flush=True);pred.to_pickle(OUT/f'G_{sport.upper()}_SCORED.pkl.gz')
 (OUT/f'G_{sport.upper()}_FITS.json').write_text(json.dumps(fits,indent=1,allow_nan=False));(OUT/f'G_{sport.upper()}_SANITY.json').write_text(json.dumps(sanity,indent=1,allow_nan=False))
 result=evaluate(pred);(OUT/f'G_{sport.upper()}_RESULTS.json').write_text(json.dumps(result,indent=1,allow_nan=False));m=mechanisms(sport);(OUT/f'G_{sport.upper()}_EFFECTS.json').write_text(json.dumps(m,indent=1,allow_nan=False));print(sport,'NO PROMOTION',len(result),'candidate/stat/season results',flush=True)
if __name__=='__main__':main(sys.argv[1])
