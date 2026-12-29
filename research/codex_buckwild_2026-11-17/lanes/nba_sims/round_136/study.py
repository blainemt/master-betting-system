#!/usr/bin/env python3
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[k]='1'
from pathlib import Path
from collections import defaultdict, Counter
import hashlib, subprocess, json
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
P=Path(__file__).resolve().parent
ROOT=P.parents[4]
reg=P/'PREREG.md'
commit=subprocess.check_output(['git','log','-1','--format=%H','--',str(reg.relative_to(ROOT))],cwd=ROOT,text=True).strip()
assert commit.startswith('b79000740')
assert subprocess.check_output(['git','show',commit+':'+str(reg.relative_to(ROOT))],cwd=ROOT)==reg.read_bytes()
src=P.parent/'round_50'
manifest={x['season']:x['sha256'] for x in json.loads((src/'sources.json').read_text())}
allrows=[];audits={}
for season in ('2022-23','2023-24','2024-25','2025-26'):
 path=src/f'game_logs_{season}.parquet'; digest=hashlib.sha256(path.read_bytes()).hexdigest(); assert digest==manifest[season]
 cols=['game_id','game_date','season','player_id','team','opponent','home','minutes','pts','fga']
 d=pd.read_parquet(path,columns=cols); d.game_id=d.game_id.astype('string'); d.player_id=d.player_id.astype('string'); d.game_date=pd.to_datetime(d.game_date,errors='coerce').dt.normalize()
 raw=d.minutes.to_numpy(); sec=np.rint((raw-np.floor(raw))*100); d['converted']=np.floor(raw) if season in ('2022-23','2023-24') else np.floor(raw)+sec/60
 invalid=(d[cols].isna().any(axis=1)|~d.season.eq(season)|~d.game_id.str.fullmatch(r'002\d{7}',na=False)|~d.game_date.between(f'{season[:4]}-10-01',f'{int(season[:4])+1}-06-30')|~d.minutes.ge(0)|~d.pts.ge(0)|~d.fga.ge(0)|~d.home.isin([0,1,False,True])|d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['game_date','player_id'],keep=False))
 bad=set(d.loc[invalid,'game_id'].dropna()); games=[]
 for gid,g in d.groupby('game_id',sort=False):
  if gid in bad or g.game_date.nunique()!=1 or g.team.nunique()!=2: continue
  sides=[]
  for team,z in g.groupby('team',sort=False):
   if len(z)<5 or z.home.nunique()!=1 or z.opponent.nunique()!=1: break
   box={str(row.player_id):(float(row.converted),int(row.pts),int(row.fga)) for row in z.itertuples()}
   sides.append((team,z.opponent.iloc[0],bool(z.home.iloc[0]),box))
  if len(sides)!=2 or sides[0][1]!=sides[1][0] or sides[1][1]!=sides[0][0] or sides[0][2]==sides[1][2]: continue
  games.append((g.game_date.iloc[0],str(gid),sides))
 teamdates=defaultdict(list)
 for dt,gid,sides in games:
  for team,_,_,_ in sides: teamdates[(dt,team)].append(gid)
 dup={gid for ids in teamdates.values() if len(ids)>1 for gid in ids}
 hist=defaultdict(list); eligible=0
 for dt,gid,sides in sorted(games,key=lambda x:(x[0],x[1])):
  if gid in dup: continue
  for team,opponent,home,box in sides:
   h=hist[team]
   if len(h)>=5:
    prev=h[-5:];assert all(x[0]<dt for x in prev)
    mins=defaultdict(float); pts=defaultdict(float);apps=Counter()
    for _,b in prev:
     for player,(m,p,f) in b.items(): mins[player]+=m/5;pts[player]+=p/5;apps[player]+=1
    who=sorted(mins,key=lambda x:(-mins[x],x))[0]
    if apps[who]>=3:
     first=prev[:4]; count=Counter(); shots=Counter()
     for _,b in first:
      for player,(_,_,f) in b.items():
       if player!=who: count[player]+=1;shots[player]+=f
     vac=sum(shots[p]/4 for p in count if count[p]>=2 and p not in prev[-1][1])
     persist_count=Counter(); persist_shots=Counter()
     for _,b in prev[:3]:
      for player,(_,_,f) in b.items():
       if player!=who: persist_count[player]+=1;persist_shots[player]+=f
     persistent=sum(persist_shots[p]/3 for p in persist_count if persist_count[p]>=2 and p not in prev[-2][1] and p not in prev[-1][1])
     allrows.append(dict(season=season,date=dt.strftime('%Y-%m-%d'),gid=gid,team=team,player=who,minutes5=mins[who],points5=pts[who],vacated_fga=vac,persistent_fga=persistent,appearances5=apps[who],target=box.get(who,(0,0,0))[1],missing=int(who not in box)))
     eligible+=1
   h.append((dt,box))
 audits[season]=dict(sha256=digest,raw_rows=len(d),valid_games_before_teamdate=len(games),duplicate_teamdate_games=len(dup),eligible_team_games=eligible,raw_seconds_ge60=int(np.sum(sec>=60)))
d=pd.DataFrame(allrows);assert not d.duplicated(['season','gid','team']).any()

train=d[d.season.isin(['2022-23','2023-24'])].copy(); test=d[d.season.isin(['2024-25','2025-26'])].copy()
assert train.date.max()<test.date.min() and not train.empty and not test.empty
base=['minutes5','points5','appearances5','vacated_fga']; extra=base+['persistent_fga']
def fit_predict(cols):
 mu=train[cols].mean().to_numpy(); sd=train[cols].std(ddof=0).to_numpy(); assert (sd>0).all()
 x=(train[cols].to_numpy()-mu)/sd; xt=(test[cols].to_numpy()-mu)/sd
 active=1-train.missing.to_numpy()
 pm=LogisticRegression(C=1,solver='lbfgs',max_iter=2000).fit(x,active)
 sm=LogisticRegression(C=1,solver='lbfgs',max_iter=2000).fit(x[active==1],(train.target.to_numpy()[active==1]>=20).astype(int))
 pp=pm.predict_proba(xt)[:,1]; ps=sm.predict_proba(xt)[:,1]
 return pp,pp*ps,{'appearance_coef':pm.coef_[0].tolist(),'conditional_score_coef':sm.coef_[0].tolist()}
p0,s0,c0=fit_predict(base);p1,s1,c1=fit_predict(extra)
def loss(y,p):
 p=np.clip(p,1e-8,1-1e-8);return -y*np.log(p)-(1-y)*np.log1p(-p)
def intervals(values,groups,seed):
 _,ix=np.unique(np.asarray(groups),return_inverse=True); sums=np.bincount(ix,weights=values); counts=np.bincount(ix); rng=np.random.default_rng(seed); out=[]
 for _ in range(100):
  idx=rng.integers(0,len(sums),size=(100,len(sums))); out.extend(sums[idx].sum(1)/counts[idx].sum(1))
 return [float(v) for v in np.quantile(out,[.025,.975])]
def flip(values,groups,seed):
 _,ix=np.unique(np.asarray(groups),return_inverse=True); sums=np.bincount(ix,weights=values);rng=np.random.default_rng(seed); n=0
 for _ in range(100): n+=int((np.abs(rng.choice([-1,1],(200,len(sums)))@sums)>=abs(sums.sum())-1e-12).sum())
 return (1+n)/20001
def score(y,b,c,seed):
 y=np.asarray(y,dtype=int); lg=loss(y,b)-loss(y,c); bg=(y-b)**2-(y-c)**2
 dec=[]
 for i in range(10):
  for name,p in [('baseline',b),('challenger',c)]:
   m=(p>=i/10)&((p<(i+1)/10) if i<9 else (p<=1));
   if m.any(): dec.append({'arm':name,'decile':i,'n':int(m.sum()),'predicted':float(p[m].mean()),'observed':float(y[m].mean())})
 return {'n':len(y),'hits':int(y.sum()),'observed':float(y.mean()),'base_prediction':float(b.mean()),'challenger_prediction':float(c.mean()),'base_ll':float(loss(y,b).mean()),'challenger_ll':float(loss(y,c).mean()),'base_brier':float(np.mean((y-b)**2)),'challenger_brier':float(np.mean((y-c)**2)),'ll_gain':float(lg.mean()),'brier_gain':float(bg.mean()),'ll_game_ci':intervals(lg,test.gid,seed),'ll_date_ci':intervals(lg,test.date,seed+1),'brier_game_ci':intervals(bg,test.gid,seed+2),'p':flip(lg,test.gid,seed+3),'seasons':{s:{'n':int((m:=test.season.to_numpy()==s).sum()),'ll_gain':float(lg[m].mean()),'brier_gain':float(bg[m].mean())} for s in ('2024-25','2025-26')},'deciles':dec}
rows=[score(1-test.missing.to_numpy(),p0,p1,13610),score(test.target.ge(20).to_numpy(),s0,s1,13620)]
order=sorted(range(2),key=lambda i:rows[i]['p']); bh=by=1.
for rank in (2,1):
 i=order[rank-1];bh=min(bh,2*rows[i]['p']/rank);by=min(by,3*rows[i]['p']/rank);rows[i]['bh_q']=bh;rows[i]['by_q']=by
out={'prereg_commit':commit,'audits':audits,'split':{'train_rows':len(train),'train_games':int(train.gid.nunique()),'validation_rows':len(test),'validation_games':int(test.gid.nunique()),'validation_dates':int(test.date.nunique()),'nonzero_proxy_train':int(train.vacated_fga.gt(0).sum()),'nonzero_proxy_validation':int(test.vacated_fga.gt(0).sum()),'nonzero_persistent_train':int(train.persistent_fga.gt(0).sum()),'nonzero_persistent_validation':int(test.persistent_fga.gt(0).sum())},'coefficients':{'baseline':c0,'challenger':c1},'outcomes':dict(zip(['appearance','score20'],rows))}
test['p_appearance_base']=p0;test['p_appearance_challenger']=p1;test['p_20_base']=s0;test['p_20_challenger']=s1
test.to_csv(P/'predictions.csv.gz',index=False,compression='gzip');(P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='audits'},indent=2))
