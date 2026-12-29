#!/usr/bin/env python3
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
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
assert commit.startswith('643ab6cae')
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

tr=d[d.season.isin(['2022-23','2023-24'])].copy(); v=d[d.season.isin(['2024-25','2025-26'])].copy()
cols=['minutes5','points5','appearances5']; mu=tr[cols].mean().to_numpy(); sd=tr[cols].std(ddof=0).to_numpy()
assert (sd>0).all() and tr.date.max()<v.date.min()
def fit(x,y): return LogisticRegression(C=1,solver='lbfgs',max_iter=2000).fit(x,y)
def ll(y,p):
 p=np.clip(p,1e-8,1-1e-8);return -y*np.log(p)-(1-y)*np.log1p(-p)
xt=(tr[cols].to_numpy()-mu)/sd; xv=(v[cols].to_numpy()-mu)/sd
active=1-tr.missing.to_numpy(); pm=fit(xt,active); sm=fit(xt[active==1],(tr.target.to_numpy()[active==1]>=20).astype(int))
for frame,x in ((tr,xt),(v,xv)):
 frame['p']=pm.predict_proba(x)[:,1];frame['s']=sm.predict_proba(x)[:,1]
def pair(df):
 left=df.sort_values(['season','gid','team']); n=left.groupby(['season','gid']).team.transform('nunique');left=left[n.eq(2)];g=left.groupby(['season','gid'],sort=False);a=g.nth(0).reset_index();b=g.nth(1).reset_index();z=a.merge(b,on=['season','gid'],suffixes=('1','2'),validate='one_to_one');assert (z.date1==z.date2).all() and (z.team1!=z.team2).all();return z
train=pair(tr);test=pair(v)
c=float(np.mean(((1-train.missing1)-train.p1)*((1-train.missing2)-train.p2)))
p1=test.p1.to_numpy();p2=test.p2.to_numpy();s1=test.s1.to_numpy();s2=test.s2.to_numpy();ind=p1*p2
lo=np.maximum(0,p1+p2-1)+1e-8;hi=np.minimum(p1,p2)-1e-8
assert np.all(lo<=hi);adj=np.clip(ind+c,lo,hi)
def groupci(num,den,groups,seed):
 _,ix=np.unique(groups,return_inverse=True);s=np.bincount(ix,weights=num);n=np.bincount(ix,weights=den);rng=np.random.default_rng(seed);out=[]
 for _ in range(50):
  ids=rng.integers(0,len(s),(100,len(s)));out.extend(s[ids].sum(1)/n[ids].sum(1))
 return [float(q) for q in np.quantile(out,[.025,.975])]
def flip(values,groups,seed):
 _,ix=np.unique(groups,return_inverse=True);s=np.bincount(ix,weights=values);rng=np.random.default_rng(seed);ext=0
 for _ in range(50):ext+=int((np.abs(rng.choice([-1,1],(200,len(s)))@s)>=abs(s.sum())-1e-12).sum())
 return (ext+1)/10001
def summary(y,p):
 return dict(n=len(y),hits=int(y.sum()),hit=float(y.mean()),forecast=float(p.mean()),ll=float(ll(y,p).mean()),brier=float(((y-p)**2).mean()),deciles=[dict(bin=i,n=int(m.sum()),pred=float(p[m].mean()),hit=float(y[m].mean())) for i in range(10) if (m:=((p>=i/10)&(p<((i+1)/10) if i<9 else p<=1))).any()])
rng=np.random.default_rng(12900); checks=[]
for i in rng.choice(len(test),20,replace=False):
 u=rng.random(100000);both=u<adj[i];only1=(u>=adj[i])&(u<p1[i]);only2=(u>=p1[i])&(u<p1[i]+p2[i]-adj[i]);ap1=both|only1;ap2=both|only2
 score=ap1&ap2&(rng.random(100000)<s1[i])&(rng.random(100000)<s2[i])
 for name,observed,expected in [('appearance',both.mean(),adj[i]),('score20',score.mean(),adj[i]*s1[i]*s2[i])]:
  tol=5*np.sqrt(expected*(1-expected)/100000)+.0001;checks.append(dict(row=int(i),endpoint=name,expected=float(expected),observed=float(observed),tolerance=float(tol),passed=bool(abs(observed-expected)<=tol)))
results=[]
for j,(name,y,b,a) in enumerate([('both_appear',((1-test.missing1)*(1-test.missing2)).to_numpy(),ind,adj),('both_20',((test.target1>=20)&(test.target2>=20)).to_numpy().astype(int),ind*s1*s2,adj*s1*s2)]):
 delta=ll(y,b)-ll(y,a); bd=(y-b)**2-(y-a)**2
 seasons={}
 for season in ('2024-25','2025-26'):
  m=test.season.eq(season).to_numpy();seasons[season]=dict(n=int(m.sum()),gain=float(delta[m].mean()),brier_gain=float(bd[m].mean()))
 results.append(dict(name=name,baseline=summary(y,b),challenger=summary(y,a),gain=float(delta.mean()),brier_gain=float(bd.mean()),game_ci=groupci(delta,np.ones(len(y)),test.gid,12910+j),date_ci=groupci(delta,np.ones(len(y)),test.date1,12920+j),p=flip(delta,test.gid,12930+j),seasons=seasons))
 test['y_'+name]=y;test['base_'+name]=b;test['chall_'+name]=a
arc=pd.read_csv(P.parent/'round_113/matched.csv',dtype={'gid':str,'pid1':str,'pid2':str}).rename(columns={'team1':'archive_team1','team2':'archive_team2'}); t=test[test.season.eq('2025-26')].copy();e=arc.merge(t,on='gid',validate='one_to_one');e=e[(e.date==e.date1)&((e.home==e.team1)&(e.away==e.team2)|(e.home==e.team2)&(e.away==e.team1))&(e.p1!=e.p2)&e.high_ask.between(0.000001,.999999)&e.low_ask.between(.000001,.999999)&(e.high_win+e.low_win==1)].copy()
identity=((e.team1==e.archive_team1)&(e.player1==e.pid1)&(e.team2==e.archive_team2)&(e.player2==e.pid2))|((e.team1==e.archive_team2)&(e.player1==e.pid2)&(e.team2==e.archive_team1)&(e.player2==e.pid1));e=e[identity].copy()
higher_home=np.where(e.team1.eq(e.home),e.p1>e.p2,e.p2>e.p1); econ=[]
for k,name in enumerate(('higher_availability','lower_availability')):
 h=higher_home if k==0 else ~higher_home;high=(h==e.high_selected_home.to_numpy());y=np.where(high,e.high_win,e.low_win).astype(int);q=np.where(high,e.high_ask,e.low_ask).astype(float);cost=q+.07*q*(1-q);profit=y-cost;ok=q+.01<1;q1=q[ok]+.01;cost1=q1+.07*q1*(1-q1)
 en=dict(name=name,n=len(y),dates=int(e.date.nunique()),wins=int(y.sum()),hit=float(y.mean()) if len(y) else None,ask=float(q.mean()) if len(y) else None,ask_ll=float(ll(y,q).mean()) if len(y) else None,ask_brier=float(((y-q)**2).mean()) if len(y) else None,roi=float(profit.sum()/cost.sum()) if len(y) else None,stress_n=int(ok.sum()),stress_roi=float((y[ok]-cost1).sum()/cost1.sum()) if ok.any() else None,p=1.,game_ci=None,date_ci=None)
 if len(y)>=10 and e.date.nunique()>=5:
  en['p']=flip(profit,e.gid,12940+k);en['game_ci']=groupci(profit,cost,e.gid,12950+k);en['date_ci']=groupci(profit,cost,e.date,12960+k)
 econ.append(en);e[name+'_win']=y;e[name+'_ask']=q
ps=np.array([z['p'] for z in results+econ]);order=np.argsort(ps);m=4
for label,factor in [('bh_q',1),('by_q',sum(1/i for i in range(1,m+1)))]:
 a=np.empty(m);a[order]=np.minimum(1,np.minimum.accumulate((ps[order]*m*factor/np.arange(1,m+1))[::-1])[::-1])
 for i,z in enumerate(results+econ):z[label]=float(a[i])
for z in results:z['developmental_lead']=bool(z['gain']>0 and z['brier_gain']>0 and z['game_ci'][0]>0 and z['date_ci'][0]>0 and all(s['gain']>0 for s in z['seasons'].values()) and z['by_q']<.05 and all(ch['passed'] for ch in checks))
test.to_csv(P/'predictions.csv.gz',index=False,compression='gzip');e[['date','gid','home','away','p1','p2','team1','team2','higher_availability_win','higher_availability_ask','lower_availability_win','lower_availability_ask']].to_csv(P/'economics.csv',index=False)
out=dict(prereg_commit=commit,audits=audits,discovery_games=len(train),discovery_dates=int(train.date1.nunique()),validation_games=len(test),validation_dates=int(test.date1.nunique()),missing_players=int(test.missing1.sum()+test.missing2.sum()),signed_residual_covariance=c,clipped_games=int(np.sum(np.abs(ind+c-adj)>1e-12)),results=results,economics=econ,checks=checks,planned_tests=4,source_archive_sha256=hashlib.sha256((P.parent/'round_113/matched.csv').read_bytes()).hexdigest())
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps({k:z for k,z in out.items() if k!='checks'},indent=2));print('simulation checks',sum(z['passed'] for z in checks),'/',len(checks))
