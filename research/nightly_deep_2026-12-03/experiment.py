"""Frozen season-stage sigma diagnostic. Only writes to this directory."""
import hashlib,json
from pathlib import Path
import numpy as np,pandas as pd
from scipy.special import ndtr, ndtri
R=Path(__file__).resolve().parents[2];O=Path(__file__).resolve().parent
paths=[R/'data/cbb/games.parquet',R/'data/cbb/closing_lines.parquet',R/'research/cbb_track_2026-11-30/data/scored_contracts.parquet']
g=pd.read_parquet(paths[0]);g=g[g.final & g.season.isin([2024,2025,2026,2027])].copy();g['game_id']=g.game_id.astype(str);g['date']=pd.to_datetime(g.start_utc,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
t=[]
for side in ['home','away']:
 a=g[['game_id','season','date',side+'_id']].rename(columns={side+'_id':'team'}); t.append(a)
t=pd.concat(t,ignore_index=True);cnt=t.groupby(['season','team','date'],dropna=False).size().rename('daily').reset_index().sort_values(['season','team','date']);cnt['before']=cnt.groupby(['season','team'],dropna=False).daily.cumsum()-cnt.daily;t=t.merge(cnt,on=['season','team','date'],validate='many_to_one'); st=t.groupby('game_id').before.min();g['g']=g.game_id.map(st);g['x']=1/(1+g.g)
c=pd.read_parquet(paths[1]);c['game_id']=c.game_id.astype(str);c=c[c.phase=='explicit_close'].sort_values(['game_id','priority','book']).drop_duplicates('game_id');d=g.merge(c[['game_id','home_spread','total']],on='game_id',how='inner',validate='one_to_one');d['margin_resid']=d.home_score-d.away_score+d.home_spread;d['total_resid']=d.home_score+d.away_score-d.total
rng=np.random.default_rng(20261203)
def coeff(df,cl):
 z=df.assign(z=df.err**2,xz=df.x*df.err**2,x2=df.x**2).groupby(cl).agg(n=('x','size'),sx=('x','sum'),sx2=('x2','sum'),sy=('z','sum'),sxy=('xz','sum')).to_numpy(); n,sx,sx2,sy,sxy=z.sum(0);den=n*sx2-sx*sx; b=(n*sxy-sx*sy)/den;a=(sy-b*sx)/n
 B=z[rng.integers(0,len(z),(10000,len(z)))].sum(axis=1);n1,x,x2,y,xy=B.T; den1=n1*x2-x*x;bs=(n1*xy-x*y)/den1;bs=bs[np.isfinite(bs)];ci=np.quantile(bs,[.025,.975]);p=min(1.,2*min(np.mean(bs<=0),np.mean(bs>=0)))
 return {'n':len(df),'games':int(df.game_id.nunique()),'clusters':len(z),'a':float(a),'b':float(b),'fixed_variance':float(sy/n),'b_ci95':ci.tolist(),'b_two_sided_p':float(p)}
x=pd.read_parquet(paths[2]);x=x[(x.phase=='replay_2026')&x.family.isin(['spread','total'])&x.y.isin([0,1])&(x.bid>0)&(x.bid<=x.ask)&(x.ask<1)].copy();x['game_id']=x.game_id.astype(str);x=x.merge(g[['game_id','season','date','g','x']],on='game_id',how='inner',validate='many_to_one');x=x[(x.season==2027)&(x.date<='2026-11-27')].copy();x['distance']=(x.mid-.5).abs();x=x.sort_values(['family','game_id','distance','ticker']).drop_duplicates(['family','game_id'])
res={'source_sha256':{str(p.relative_to(R)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},'markets':{},'tests':{},'classification':'2027 prices and results exposed; retrospective forecast custody unproven; no promotion'}; predictions=[]
for family,col in [('spread','margin_resid'),('total','total_resid')]:
 train=d[d.season.isin([2024,2025,2026])].dropna(subset=[col,'x']).rename(columns={col:'err'}).copy();hold=d[d.season.eq(2027)&d.date.le('2026-11-27')].dropna(subset=[col,'x']).rename(columns={col:'err'}).copy();A=coeff(train,'game_id');Ag=coeff(train,'date');H=coeff(hold,'game_id');Hd=coeff(hold,'date');res['markets'][family]={'train_game':A,'train_date':Ag,'heldout_descriptive_game':H,'heldout_descriptive_date':Hd};res['tests'][family+'_squared_residual_coefficient']={'p_date':Hd['b_two_sided_p']}
 v=x[x.family.eq(family)].copy();fixed=np.sqrt(A['fixed_variance']);sigma=np.clip(np.sqrt(np.maximum(0,A['a']+A['b']*v.x.to_numpy())),8,40);p=np.clip(v.v2_model.to_numpy(),.001,.999);v['baseline']=p;v['sigma']=sigma;v['candidate']=np.clip(ndtr(ndtri(p)*fixed/sigma),.001,.999);predictions.append(v);y=v.y.to_numpy();q=v.candidate.to_numpy();market={}
 for compare in ('baseline','ask'):
  p0=np.clip(v[compare].to_numpy(),.001,.999)
  for metric in ('brier','ll'):
   delta=(q-y)**2-(p0-y)**2 if metric=='brier' else -y*np.log(q/p0)-(1-y)*np.log((1-q)/(1-p0));o={'mean':float(delta.mean()),'n':len(v),'games':int(v.game_id.nunique()),'dates':int(v.date.nunique())}
   for cl in ['game_id','date']:
    z=pd.DataFrame({'cl':v[cl].to_numpy(),'delta':delta}).groupby('cl').delta.agg(['sum','count']).to_numpy();b=z[rng.integers(0,len(z),(10000,len(z)))].sum(1);b=b[:,0]/b[:,1];o[cl+'_ci95']=np.quantile(b,[.025,.975]).tolist();o[cl+'_p']=float(min(1.,2*min(np.mean(b<=0),np.mean(b>=0))))
   res['tests'][family+'_'+compare+'_'+metric]={'p_date':o['date_p'],**o};market[compare+'_'+metric]=o
 sel=v[v.candidate>=v.ask+.04];fee=np.ceil(100*.07*sel.ask*(1-sel.ask)-1e-12)/100;cost=sel.ask+fee;res['markets'][family]['price']={'n':len(v),'games':int(v.game_id.nunique()),'dates':int(v.date.nunique()),'first':str(v.date.min()),'last':str(v.date.max()),'fixed_sigma':float(fixed),'selected':len(sel),'hits':int(sel.y.sum()),'roi_after_fee':float((sel.y-cost).sum()/cost.sum()) if len(sel) else None}
ks=sorted(res['tests'],key=lambda k:res['tests'][k]['p_date']);running=0
for rank,k in enumerate(ks):running=max(running,(len(ks)-rank)*res['tests'][k]['p_date']);res['tests'][k]['holm_p']=float(min(1,running))
pd.concat(predictions).to_csv(O/'experiment_predictions.csv',index=False);(O/'experiment_results.json').write_text(json.dumps(res,indent=2,allow_nan=False)+'\n');print(json.dumps(res,indent=2))
