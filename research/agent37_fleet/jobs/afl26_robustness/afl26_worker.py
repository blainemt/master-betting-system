#!/usr/bin/env python3
"""AFL-26: nested walk-forward combination search and permutation robustness, research only."""
import os,json,argparse,itertools,time,math
from pathlib import Path
import numpy as np,pandas as pd

IN=Path(os.environ.get('AGENT37_INPUT_DIR','.'));OUT=Path(os.environ.get('AGENT37_OUTPUT_DIR','.'))
OUT.mkdir(parents=True,exist_ok=True)
ap=argparse.ArgumentParser();ap.add_argument('--sport',required=True);a=ap.parse_args()
d=pd.read_parquet(IN/'legs.parquet')
assert (d.date<='2026-12-26').all()
d=d[d.sport.isin(['NBA','NFL','NHL'])].copy() if a.sport=='CORE' else d[d.sport==a.sport].copy()
d=d[~d.leg_type.eq('player_no')].sort_values(['date','game','ticker']).reset_index(drop=True)
rng=np.random.default_rng(26);start=time.time()

f={
'dominant':d.dominant.eq(1),
'underdog':d.dominant.eq(0),
'strong_favorite':d.team_open.ge(.6),
'close_spread':d.pre_spread.le(np.where(d.sport.eq('NBA'),6,np.where(d.sport.eq('NHL'),1.5,3.5))),
'player_yes':d.leg_type.eq('player_yes'),
'game_team':d.leg_type.eq('game_team'),
'total':d.leg_type.eq('game_total'),
'positive_steam':d.steam.gt(0),
'tight_quote':(d.ask-d.bid).le(.020001),
'early':d.lead_min.ge(60),
'late':d.lead_min.lt(60),
'starter':d.starter_rate10.ge(.8),
'stable':d.minutes_cv_last_10.le(.25),
'prior_floor':d.prior_10g_hit_rate.ge(.9),
'band85':d.ask.lt(.9),
'band90':d.ask.ge(.9),
}
rules={k:v.fillna(False).to_numpy(bool) for k,v in f.items()}
for x,y in itertools.combinations(list(f),2):
 rules[x+' & '+y]=rules[x]&rules[y]
names=list(rules)
M=np.stack([rules[n] for n in names],axis=1) if names else np.zeros((len(d),0),bool)
profit=d.profit.to_numpy();cost=d.cost.to_numpy();hit=d.hit.to_numpy()
dates=np.array(sorted(d.date.unique()))
cuts=[dates[int(len(dates)*q)] for q in [.3,.4,.5,.6,.7,.8,.9]]
selected=np.zeros(len(d),bool);folds=[]
for i,c in enumerate(cuts):
 end=cuts[i+1] if i+1<len(cuts) else '2026-12-27'
 tr=(d.date<c).to_numpy();te=((d.date>=c)&(d.date<end)).to_numpy()
 trdates=np.array(sorted(d.loc[tr,'date'].unique()))
 inner=trdates[max(1,int(len(trdates)*.7))]
 t1=tr&(d.date<inner).to_numpy();t2=tr&(d.date>=inner).to_numpy()
 def score(mask):
  z=M[mask].astype(float)
  n=z.sum(0);p=z.T@profit[mask];co=z.T@cost[mask]
  return n,np.divide(p,co,out=np.zeros_like(p),where=co>0)
 n1,r1=score(t1);n2,r2=score(t2)
 eligible=(n1>=40)&(n2>=20)&(r1>0)&(r2>0)
 sc=np.minimum(r1,r2)*np.minimum(n1+n2,300)/300
 chosen=np.where(eligible)[0]
 chosen=chosen[np.argsort(-sc[chosen])][:5]
 if len(chosen):selected[te]=M[np.ix_(te,chosen)].any(axis=1)
 folds.append(dict(start=str(c),end=str(end),chosen=[names[j] for j in chosen],test_selected=int(selected[te].sum())))

def summarize(mask,label):
 z=d.loc[mask]
 if len(z)==0:return dict(rule=label,n=0,roi=None,t=0.,p=1.)
 daily=z.groupby('date').agg(profit=('profit','sum'),cost=('cost','sum'),n=('hit','size'))
 roi=float(z.profit.sum()/z.cost.sum())
 mu=z.profit.mean()
 g=(z.profit-mu).groupby(z.date).sum().to_numpy()
 k=len(g);se=math.sqrt(k/(k-1)*np.square(g).sum())/len(z) if k>1 else 0
 t=float(mu/se) if se>0 else 0.
 B=10000
 boots=np.empty(B)
 pp=daily.profit.to_numpy();cc=daily.cost.to_numpy()
 for off in range(0,B,500):
  ix=rng.integers(0,k,size=(min(500,B-off),k))
  boots[off:off+len(ix)]=pp[ix].sum(1)/cc[ix].sum(1)
 return dict(rule=label,n=int(len(z)),games=int(z.game.nunique()),dates=int(k),hit=float(z.hit.mean()),
 ask=float(z.ask.mean()),roi=roi,profit_usd=float(z.profit.sum()),t=t,
 p=float(.5*math.erfc(t/math.sqrt(2))),ci_low=float(np.quantile(boots,.025)),ci_high=float(np.quantile(boots,.975)))

oos=(d.date>=cuts[0]).to_numpy()
rows=[summarize(selected,'nested_walk_forward_selected'),summarize(oos,'all_preferred_oos')]
for j,n in enumerate(names):
 rows.append(summarize(oos&M[:,j],n))

# Null test: shuffle selected membership within each date to preserve daily exposure.
obs=float(profit[selected].sum()/cost[selected].sum()) if selected.any() else 0.
null=[]
groups=[]
for date in np.unique(d.loc[selected,'date']):
 ix=np.where((d.date==date).to_numpy())[0]
 groups.append((ix,int(selected[ix].sum())))
for b in range(2000):
 pp=0.;cc=0.
 for ix,k in groups:
  pick=rng.choice(ix,size=k,replace=False)
  pp+=profit[pick].sum();cc+=cost[pick].sum()
 null.append(pp/cc if cc else 0.)
perm=float((1+np.sum(np.asarray(null)>=obs))/(1+len(null))) if selected.any() else 1.

ps=np.array([r['p'] for r in rows]);order=np.argsort(ps);q=np.ones(len(ps));prev=1.
for rank in range(len(ps)-1,-1,-1):
 j=order[rank];prev=min(prev,ps[j]*len(ps)/(rank+1));q[j]=prev
for r,v in zip(rows,q):
 r['bh_q']=float(v)
 r['paper_candidate']=bool(r['roi'] is not None and r['roi']>0 and r['n']>=50 and r.get('dates',0)>=5 and r['t']>=3 and v<=.05)

pd.DataFrame(rows).to_csv(OUT/'variants.csv',index=False)
with open(OUT/'multiple_testing_ledger.jsonl','w') as out:
 for r in rows:
  out.write(json.dumps(dict(study='AFL-26',sport=a.sport,**r))+chr(10))
res=dict(batch='AFL-26',sport=a.sport,rows=len(d),date_max=str(d.date.max()),research_only=True,
 selected=rows[0],baseline=rows[1],permutation_p=perm,folds=folds,
 variants=len(rows),paper_candidates=sum(r['paper_candidate'] for r in rows),runtime_s=time.time()-start,
 note='Historical dates previously examined; candidates require a new forward paper test.')
(OUT/'result.json').write_text(json.dumps(res,indent=2))
print(json.dumps({k:res[k] for k in ['batch','sport','rows','variants','paper_candidates','runtime_s']}),flush=True)
