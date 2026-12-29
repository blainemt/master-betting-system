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
assert commit.startswith('d07b42f87')
assert subprocess.check_output(['git','show',commit+':'+str(reg.relative_to(ROOT))],cwd=ROOT)==reg.read_bytes()
src=P.parent/'round_50'
manifest={x['season']:x['sha256'] for x in json.loads((src/'sources.json').read_text())}
allrows=[];audits={}
for season in ('2022-23','2023-24','2024-25','2025-26'):
 path=src/f'game_logs_{season}.parquet'; digest=hashlib.sha256(path.read_bytes()).hexdigest(); assert digest==manifest[season]
 cols=['game_id','game_date','season','player_id','team','opponent','home','minutes','pts','fga']
 d=pd.read_parquet(path,columns=cols); d.game_id=d.game_id.astype('string'); d.player_id=d.player_id.astype('string'); d.game_date=pd.to_datetime(d.game_date,errors='coerce').dt.normalize()
 raw=d.minutes.to_numpy(); sec=np.rint((raw-np.floor(raw))*100); d['converted']=np.floor(raw)+sec/60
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
     allrows.append(dict(season=season,date=dt.strftime('%Y-%m-%d'),gid=gid,team=team,player=who,minutes5=mins[who],points5=pts[who],vacated_fga=vac,appearances5=apps[who],target=box.get(who,(0,0,0))[1],missing=int(who not in box)))
     eligible+=1
   h.append((dt,box))
 audits[season]=dict(sha256=digest,raw_rows=len(d),valid_games_before_teamdate=len(games),duplicate_teamdate_games=len(dup),eligible_team_games=eligible,raw_seconds_ge60=int(np.sum(sec>=60)))
d=pd.DataFrame(allrows);assert not d.duplicated(['season','gid','team']).any()

train=d[d.season.eq('2022-23')].copy(); cal=d[d.season.eq('2023-24')].copy(); test=d[d.season.isin(['2024-25','2025-26'])].copy()
assert train.date.max()<cal.date.min() and cal.date.max()<test.date.min()
cols=['minutes5','points5','appearances5']; mu=train[cols].mean().to_numpy(); sd=train[cols].std(ddof=0).to_numpy(); assert (sd>0).all()
def X(frame): return (frame[cols].to_numpy()-mu)/sd
def fit(x,y,c=1): return LogisticRegression(C=c,solver='lbfgs',max_iter=2000).fit(x,y)
def safe(p): return np.clip(p,1e-8,1-1e-8)
def logit(p):
 p=safe(p);return np.log(p/(1-p)).reshape(-1,1)
def loss(y,p):
 p=safe(p);return -y*np.log(p)-(1-y)*np.log1p(-p)
active=1-train.missing.to_numpy(); pm=fit(X(train),active); sm=fit(X(train)[active==1],(train.target.to_numpy()[active==1]>=20).astype(int))
pc=pm.predict_proba(X(cal))[:,1]; sc=sm.predict_proba(X(cal))[:,1]; ca=1-cal.missing.to_numpy()
pcfit=fit(logit(pc),ca,1e6); scfit=fit(logit(sc[ca==1]),(cal.target.to_numpy()[ca==1]>=20).astype(int),1e6)
test['p']=pm.predict_proba(X(test))[:,1]; test['s']=sm.predict_proba(X(test))[:,1]
test['p_cal']=pcfit.predict_proba(logit(test.p.to_numpy()))[:,1];test['s_cal']=scfit.predict_proba(logit(test.s.to_numpy()))[:,1]
test['base20']=test.p*test.s;test['cal20']=test.p_cal*test.s_cal
left=test.sort_values(['season','gid','team']);left=left[left.groupby(['season','gid']).team.transform('nunique').eq(2)]
g=left.groupby(['season','gid'],sort=False);a=g.nth(0).reset_index();b=g.nth(1).reset_index();pairs=a.merge(b,on=['season','gid'],suffixes=('1','2'),validate='one_to_one');pairs=pairs[pairs.player1.ne(pairs.player2)].copy(); assert (pairs.date1==pairs.date2).all()
def ci(values,groups,seed):
 _,ix=np.unique(np.asarray(groups),return_inverse=True); s=np.bincount(ix,weights=values);n=np.bincount(ix);rng=np.random.default_rng(seed);out=[]
 for _ in range(50):
  ids=rng.integers(0,len(s),(100,len(s)));out.extend(s[ids].sum(1)/n[ids].sum(1))
 return [float(x) for x in np.quantile(out,[.025,.975])]
def flip(values,groups,seed):
 _,ix=np.unique(np.asarray(groups),return_inverse=True);s=np.bincount(ix,weights=values);rng=np.random.default_rng(seed);ext=0
 for _ in range(50): ext+=int((np.abs(rng.choice([-1,1],(200,len(s)))@s)>=abs(s.sum())-1e-12).sum())
 return (ext+1)/10001
def summary(y,p):
 return {'n':len(y),'hits':int(y.sum()),'observed':float(y.mean()),'forecast':float(p.mean()),'ll':float(loss(y,p).mean()),'brier':float(np.mean((y-p)**2)),'deciles':[{'bin':i,'n':int(m.sum()),'forecast':float(p[m].mean()),'observed':float(y[m].mean())} for i in range(10) if (m:=((p>=i/10)&(p<((i+1)/10) if i<9 else p<=1))).any()]}
def evaluate(name,y,b,c,gid,dates,seasons,seed):
 y=np.asarray(y, dtype=int);b=np.asarray(b);c=np.asarray(c); gid=np.asarray(gid);dates=np.asarray(dates);seasons=np.asarray(seasons)
 llgain=loss(y,b)-loss(y,c);bgain=(y-b)**2-(y-c)**2
 return {'name':name,'base':summary(y,b),'challenger':summary(y,c),'ll_gain':float(llgain.mean()),'ll_game_ci':ci(llgain,gid,seed),'ll_date_ci':ci(llgain,dates,seed+1),'brier_gain':float(bgain.mean()),'brier_game_ci':ci(bgain,gid,seed+2),'brier_date_ci':ci(bgain,dates,seed+3),'p':flip(llgain,gid,seed+4),'seasons':{s:{'n':int((m:=seasons==s).sum()),'ll_gain':float(llgain[m].mean()),'brier_gain':float(bgain[m].mean())} for s in ['2024-25','2025-26']}}
rows=[]
rows.append(evaluate('player_appearance',1-test.missing,test.p,test.p_cal,test.gid,test.date,test.season,13010))
rows.append(evaluate('player_20',test.target.ge(20).astype(int),test.base20,test.cal20,test.gid,test.date,test.season,13020))
rows.append(evaluate('both_appear',(1-pairs.missing1)*(1-pairs.missing2),pairs.p1*pairs.p2,pairs.p_cal1*pairs.p_cal2,pairs.gid,pairs.date1,pairs.season,13030))
rows.append(evaluate('both_20',pairs.target1.ge(20)&pairs.target2.ge(20),pairs.base201*pairs.base202,pairs.cal201*pairs.cal202,pairs.gid,pairs.date1,pairs.season,13040))
pvals=np.array([x['p'] for x in rows]); order=np.argsort(pvals);m=len(rows);harmonic=sum(1/i for i in range(1,m+1));bh=np.ones(m);by=np.ones(m);prev=1.;prevby=1.
for rank in range(m,0,-1):
 idx=order[rank-1];prev=min(prev,pvals[idx]*m/rank);prevby=min(prevby,pvals[idx]*m*harmonic/rank);bh[idx]=prev;by[idx]=prevby
for i,r in enumerate(rows):
 r['bh_q']=float(bh[i]);r['by_q']=float(by[i])
rng=np.random.default_rng(13000);checks=[]
for i in rng.choice(len(pairs),20,replace=False):
 row=pairs.iloc[i]; a1=rng.random(100000)<row.p_cal1;a2=rng.random(100000)<row.p_cal2;s1=a1&(rng.random(100000)<row.s_cal1);s2=a2&(rng.random(100000)<row.s_cal2)
 for name,draw,p in [('appear1',a1,row.p_cal1),('appear2',a2,row.p_cal2),('score1',s1,row.cal201),('score2',s2,row.cal202),('both_appear',a1&a2,row.p_cal1*row.p_cal2),('both_score',s1&s2,row.cal201*row.cal202)]:
  observed=float(draw.mean());p=float(p);tol=float(5*np.sqrt(p*(1-p)/100000)+.0001);checks.append({'game':str(row.gid),'endpoint':name,'expected':p,'observed':observed,'tolerance':tol,'pass':abs(observed-p)<=tol})
result={'prereg_commit':commit,'audits':audits,'split':{'train_rows':len(train),'cal_rows':len(cal),'validation_rows':len(test),'validation_games':int(test.gid.nunique()),'paired_games':len(pairs),'dates':int(test.date.nunique())},'calibration':{'appearance_intercept':float(pcfit.intercept_[0]),'appearance_slope':float(pcfit.coef_[0,0]),'score_intercept':float(scfit.intercept_[0]),'score_slope':float(scfit.coef_[0,0])},'outcomes':rows,'simulation_checks':checks}
(P/'results.json').write_text(json.dumps(result,indent=2)+'\n')
test.to_csv(P/'predictions.csv.gz',index=False,compression='gzip')
print(json.dumps({'split':result['split'],'calibration':result['calibration'],'outcomes':[{k:v for k,v in z.items() if k not in ('base','challenger')} | {'base':{k:v for k,v in z['base'].items() if k!='deciles'},'challenger':{k:v for k,v in z['challenger'].items() if k!='deciles'}} for z in rows],'sim_checks_passed':sum(c['pass'] for c in checks),'sim_checks_total':len(checks)},indent=2))
