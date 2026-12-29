"""Reproducible local-data research. Run python3 own_research.py; no network calls."""
from pathlib import Path
import json, glob, math
import numpy as np
import pandas as pd
from scipy import stats, optimize
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import mean_absolute_error, r2_score, log_loss
ROOT=Path(__file__).resolve().parent
RAW=ROOT.parent.parent/'data'/'raw'
OUT=[]
def say(s=''): OUT.append(str(s)); print(s,flush=True)
def table(d):
 def fmt(x): return f'{x:.4f}' if isinstance(x,(float,np.floating)) else str(x)
 say('| '+' | '.join(map(str,d.columns))+' |\n| '+' | '.join(['---']*len(d.columns))+' |\n'+'\n'.join('| '+' | '.join(fmt(x) for x in row)+' |' for row in d.itertuples(index=False,name=None)))
def prior(s): return s.shift().expanding().mean()
def feats(d,keys,cols):
 g=d.groupby(keys,sort=False);d['n']=g.cumcount()
 for c in cols:
  d[c+'_std']=g[c].transform(prior)
  for k in [1,3,5,10]:d[c+'_l'+str(k)]=g[c].transform(lambda s:s.shift().rolling(k).mean())
  d[c+'_ewm']=g[c].transform(lambda s:s.shift().ewm(halflife=10).mean())
 return d

def ci(d,col,group):
 a=d[[col,group]].dropna();n=len(a)
 if n<2:return [n,np.nan,np.nan,np.nan]
 m=a[col].mean();v=a.assign(z=a[col]-m).groupby(group).z.sum();k=len(v)
 se=np.sqrt((v*v).sum()*k/(k-1))/n if k>1 else np.nan
 return [n,m,m-1.96*se,m+1.96*se]
def splits(d,col,cluster):
 rows=[]
 for c in ['rest','opp_rest']:
  if c not in d:continue
  for label,mask in [('B2B',d[c]==1),('rested',d[c]>=2)]:rows.append([c,label]+ci(d.loc[mask],col,cluster))
 return pd.DataFrame(rows,columns=['split','group','n','mean residual','CI low','CI high'])
def scores(y,p):
 p=np.clip(p,1e-6,1-1e-6);return [np.mean((y-p)**2),log_loss(y,p,labels=[0,1])]
def fitlin(tr,te,x,y):
 m=LinearRegression().fit(tr[x],tr[y]);p=m.predict(te[x]);return m,p

say('# Original local-data findings')
say('All reported values are computed by own_research.py. Predictors use strictly earlier observations; fitted parameters use the stated training partition. CIs are normal 95% intervals clustered by game (NFL by season-week where applicable), descriptive rather than causal. Hyperparameters are fixed before evaluation. Negative delta MAE means improvement. No sportsbook odds, actual lines, or profitability claims. See own_results.json and own_reliability.csv for machine-readable results.')
# NHL
s=pd.read_pickle(ROOT/'nhl_skaters.pkl').query('toi>0').sort_values(['pid','date']).reset_index(drop=True)
s=feats(s,['pid','season'],['sog','toi'])
g=s.groupby(['pid','season'])
s['cs']=g.sog.transform(lambda x:x.shift().cumsum());s['ct']=g.toi.transform(lambda x:x.shift().cumsum())
ps=s.groupby(['pid','season']).agg(s=('sog','sum'),t=('toi','sum')).reset_index();ps['season']=(ps.season.astype(int)+1).astype(str);ps['prev']=ps.s/ps.t
s=s.merge(ps[['pid','season','prev']],on=['pid','season'],how='left')
# Lag position aggregates by date, including earlier seasons. First observed day has no usable fallback.
p=s.groupby(['pos','date']).agg(a=('sog','sum'),b=('toi','sum')).reset_index().sort_values(['pos','date'])
p['pr']=p.groupby('pos').a.cumsum().groupby(p.pos).shift()/p.groupby('pos').b.cumsum().groupby(p.pos).shift()
s=s.merge(p[['pos','date','pr']],on=['pos','date'],how='left');s['mu']=(s.cs+150*s['prev'].fillna(s.pr))/(s.ct+150)*s.toi_l5
for k in [2,3]:s['hit'+str(k)]=s.groupby(['pid','season']).sog.transform(lambda z:(z>=k).astype(float).shift().rolling(10).mean())
e=s[s.n>=10].dropna(subset=['mu']).copy();e['res']=e.sog-e.mu
say('\n## 1. NHL back-to-back effects')
say('Skater baseline: prior-season/earlier-position SOG rate shrunk with 150 minutes, multiplied by prior L5 TOI; at least 10 same-season appearances. Team baseline: prior same-season mean SOG, at least 10 games. Goalie baseline: starter’s prior same-season mean saves, at least 10 starts; includes pulled/short starts. Team-rest flags, not individual days off. CIs cluster skaters by game.')
say(f'Skater evaluation n={len(e)}, MAE={mean_absolute_error(e.sog,e.mu):.4f}.');table(splits(e,'res','gid'))
t=s[['gid','date','season','team','opp','team_sog','opp_sog','rest','opp_rest']].drop_duplicates().sort_values(['team','date']).copy();t=feats(t,['team','season'],['team_sog','opp_sog']);t['res']=t.team_sog-t.team_sog_std
say('Team SOG:');table(splits(t[t.n>=10],'res','gid'))
go=pd.read_pickle(ROOT/'nhl_goalies.pkl').sort_values(['team','date']);go['switched']=go.pid!=go.groupby('team').pid.shift();go=go.sort_values(['pid','date']);go=feats(go,['pid','season'],['saves']);go['res']=go.saves-go.saves_std
say('Starting goalie saves:');table(splits(go[go.n>=10],'res','gid'))
b=go[go.rest==1];say(f'B2B goalie change: {b.switched.sum()}/{len(b)} = {b.switched.mean():.4%}.')
say('Conclusion/confidence: moderate for descriptive rest associations; low for causal fatigue. Model: retain team and opponent rest flags for validation; starter identity is required for goalie projections. Do not apply raw subgroup residuals as causal corrections.')
# season train test
tr=e[e.season=='2024'].copy();te=e[e.season.astype(int)>=2025].copy()
say('\n## 2. NHL count distribution and threshold calibration')
y=tr.sog.to_numpy();mu=tr.mu.to_numpy()
def nll(a):
 r=1/a;return -stats.nbinom.logpmf(y,r,r/(r+mu)).sum()
opt=optimize.minimize_scalar(nll,bounds=(1e-6,3),method='bounded');alpha=float(opt.x)
say(f'Train 2024 season n={len(tr)}; holdout later seasons n={len(te)}. NB2 variance=mu+alpha*mu²; maximum-likelihood alpha={alpha:.6f}; training Pearson squared residual/mean={np.mean((y-mu)**2/mu):.4f}. Dispersion is fitted only on train; mean stays fixed.')
rows=[];reli=[]
for k in [2,3]:
 yy=(te.sog>=k).astype(int).to_numpy();m=te.mu.to_numpy()
 probs={'Poisson':stats.poisson.sf(k-1,m),'NB':stats.nbinom.sf(k-1,1/alpha,1/(1+alpha*m)),'L10 empirical':te['hit'+str(k)].to_numpy()}
 for name,pp in probs.items():
  rows.append([k,name,len(yy)]+scores(yy,pp))
  z=pd.DataFrame({'p':pp,'y':yy});z['decile']=pd.qcut(z.p.rank(method='first'),10,labels=False)+1
  a=z.groupby('decile').agg(n=('y','size'),pred=('p','mean'),observed=('y','mean')).reset_index();a['threshold']=k;a['method']=name;reli.append(a)
table(pd.DataFrame(rows,columns=['SOG >=','method','n','Brier','log loss']))
rr=pd.concat(reli);rr.to_csv(ROOT/'own_reliability.csv',index=False)
say('Reliability by equal-count decile (ties split deterministically; L10 probabilities clipped only for scoring):');table(rr[['threshold','method','decile','n','pred','observed']])
say('Conclusion/confidence: moderate. Prefer the held-out probability model with lower Brier/log loss, rather than treating a last-10 hit fraction as a fair price. Positive NB dispersion can reflect mean-model error as well as intrinsic overdispersion.')
say('\n## 3. NHL opponent shots allowed')
# Prior opponent allowed vs prior league allowed; 10 team-games shrinkage.
t=t.sort_values(['date','team']);daily=t.groupby('date').opp_sog.agg(['sum','count']);daily['league']=daily['sum'].cumsum().shift()/daily['count'].cumsum().shift();t=t.merge(daily[['league']],on='date')
t['allow']=(t.opp_sog_std*t.n+10*t.league)/(t.n+10);z=t[['gid','team','allow','league','n']].rename(columns={'team':'opp','n':'opp_n'})
x=e.merge(z,on=['gid','opp']);x=x[(x.opp_n>=10)&x.allow.notna()].copy();x['ratio']=x.allow/x.league
tr=x[x.season=='2024'];te=x[x.season.astype(int)>=2025]
# Poisson likelihood coefficient with offset; multiplicative mu * ratio^beta.
f=lambda b:np.mean(tr.mu*np.power(tr.ratio,b)-tr.sog*np.log(tr.mu*np.power(tr.ratio,b)))
beta=optimize.minimize_scalar(f,bounds=(-3,3),method='bounded').x
base=mean_absolute_error(te.sog,te.mu);adj=mean_absolute_error(te.sog,te.mu*te.ratio**beta);nhl_opp_metrics={'train_n':len(tr),'test_n':len(te),'base_mae':base,'adjusted_mae':adj,'beta':float(beta)}
say(f'Fit 2024 n={len(tr)}, test later n={len(te)}. Opponent prior allowed shrunk by 10 team games to earlier-date league mean. Poisson-offset fitted exponent beta={beta:.4f}; test baseline MAE={base:.4f}, adjusted={adj:.4f}, delta={adj-base:.4f}.')
say('Conclusion/confidence: moderate; a single season boundary limits replication. Model candidate: mu_adjusted=mu*(opponent_shrunk_allowed/prior_league_mean)^beta; deploy only if held-out gain is material and repeats.')
# NBA load
rows=[];teamgames=[];availability={}
for f in sorted(RAW.glob('nba_box/*.json')):
 d=json.load(open(f));date=pd.Timestamp(d['date']).tz_convert('America/New_York').date();season=date.year if date.month>=7 else date.year-1
 teams=d.get('players',[])
 if len(teams)!=2:continue
 for j,team in enumerate(teams):
  tid=team['team']['id'];opp=teams[1-j]['team']['id'];gid=str(d['id']);teamgames.append((gid,date,season,tid,opp));av={}
  for block in team.get('statistics',[]):
   for a in block.get('athletes',[]):
    if not a.get('athlete',{}).get('id'):continue
    pid=a['athlete']['id'];ss=a.get('stats',[]);reason=str(a.get('reason',''));played=False
    if ss:
     try:mn=float(ss[0]) if ':' not in ss[0] else float(ss[0].split(':')[0])+float(ss[0].split(':')[1])/60
     except (ValueError,TypeError):mn=0
     played=mn>0
    av[pid]=('played' if played else 'injury' if a.get('didNotPlay') and any(x in reason.lower() for x in ['injur','ill','sore','ankle','knee','back','hamstring','rest','concussion','personal','health','foot','calf','wrist','hip','achilles','shoulder','groin','quadricep','not with team']) else 'other')
    if not played:continue
    try:
     pts,reb,ast,to=map(float,[ss[1],ss[5],ss[6],ss[7]]);fga=float(ss[2].split('-')[1]);fta=float(ss[4].split('-')[1])
    except (ValueError,IndexError):continue
    pos=a['athlete'].get('position',{}).get('abbreviation','?')
    rows.append(dict(gid=gid,date=pd.Timestamp(date),season=season,team=tid,opp=opp,pid=pid,name=a['athlete'].get('displayName',pid),minutes=mn,points=pts,rebounds=reb,assists=ast,PRA=pts+reb+ast,FGA=fga,usage=fga+.44*fta+to,starter=float(a.get('starter',False)),role='guard' if 'G' in pos else 'big' if ('F' in pos or 'C' in pos) else 'unknown'))
  availability[(gid,tid)]=av
nba=pd.DataFrame(rows).drop_duplicates(['gid','pid']).sort_values(['pid','date']);tg=pd.DataFrame(teamgames,columns=['gid','date','season','team','opp']).drop_duplicates(['gid','team']);tg.date=pd.to_datetime(tg.date);tg=tg.sort_values(['team','date']);tg['rest']=tg.groupby('team').date.diff().dt.days
nba=nba.merge(tg[['gid','team','rest']],on=['gid','team']).sort_values(['pid','date']);nba=feats(nba,['pid','season'],['minutes','points','rebounds','assists','PRA','FGA','usage','starter'])
# minute rate uses cumulative sums, not mean per-game ratios
for c in ['points','rebounds','assists','PRA']:
 nba[c+'_rate']=nba.groupby(['pid','season'])[c].transform(lambda z:z.shift().cumsum())/nba.groupby(['pid','season']).minutes.transform(lambda z:z.shift().cumsum())*nba.minutes_l5
n=nba[nba.n>=10].copy()
say('\n## 4. NBA recency and last-10 hit claims')
say(f'Played means nonempty stats and positive minutes; ignored active flag. Local Eastern game date. {len(nba)} player-games loaded; {len(n)} eligible with at least 10 same-season appearances. Evaluation is sequential without fitted weights; includes all provided games (no reliable REG/playoff marker). Rate predictor = prior cumulative production / prior cumulative minutes × prior L5 minutes, conditional on playing.')
r=[]
for c in ['points','rebounds','assists','PRA']:
 for f in ['l5','l10','std','ewm','rate']:r.append([c,f,len(n),mean_absolute_error(n[c],n[c+'_'+f])])
nba_mae=pd.DataFrame(r,columns=['stat','predictor','n','MAE']);table(nba_mae);nba_mae.to_csv(ROOT/'own_nba_mae.csv',index=False)
# Each historical hit tested vs THAT upcoming game's pregame line, not its old line.
for c in ['points','rebounds','assists','PRA']:
 nba[c+'_line']=np.floor(nba[c+'_std'])+.5
 nba[c+'_hit']=np.nan
 for _,q in nba.groupby(['pid','season'],sort=False):
  ix=q.index.to_numpy();v=q[c].to_numpy();ln=q[c+'_line'].to_numpy();h=np.full(len(q),np.nan)
  for i in range(10,len(q)):h[i]=np.mean(v[i-10:i]>ln[i])
  nba.loc[ix,c+'_hit']=h
n=nba[nba.n>=10].copy();cut=pd.Timestamp('2026-02-01');r=[]
for c in ['points','rebounds','assists','PRA']:
 a=n.copy();a['over']=(a[c]>a[c+'_line']).astype(int);a['mean']=a[c+'_std'];a['gap']=a['mean']-a[c+'_line'];a['hit']=a[c+'_hit'];a['minute']=a.minutes_l5
 tr=a[a.date<cut];te=a[a.date>=cut]
 for label,xx in [('mean',['mean','gap','minute']),('mean+hit',['mean','gap','minute','hit'])]:
  m=LogisticRegression(C=1e3,max_iter=2000).fit(tr[xx],tr.over);pp=m.predict_proba(te[xx])[:,1];r.append([c,label,len(tr),len(te),*scores(te.over,pp),float(m.coef_[0][-1]) if label=='mean+hit' else np.nan])
 high=te[te.hit>=.7];say(f'{c}: test L10 >=70% n={len(high)}, actual over rate={high.over.mean():.4f}.')
nba_hits=pd.DataFrame(r,columns=['stat','model','train n','test n','Brier','log loss','hit coefficient']);table(nba_hits);nba_hits.to_csv(ROOT/'own_nba_hits.csv',index=False)
say('Lines are floor(prior mean)+0.5 (nearest half-integer), recomputed before each game; L10 hits use this upcoming line. Logistic train before 2026-02-01, test on/after; controls prior mean, mean-minus-line and L5 minutes. Conclusion/confidence: moderate for forecast rankings, low for simulated-line betting claims. Model: use the MAE winner per stat; treat hit rate only as a candidate incremental feature, never a standalone 70% probability.')
say('\n## 5. NBA usage redistribution')
say('Pregame roster proxy: players seen for this team within 30 days, with at least 10 earlier team-season appearances, excluding anyone subsequently seen on another team. Top two ranked by prior mean minutes × prior mean (FGA+0.44 FTA+TOV). Absence = entirely missing from box, or listed DNP with injury/rest/personal-type reason. Other DNPs are not classified as injuries. This is retrospective availability, not timestamped injury news. Baseline = own prior team-season per-appearance mean; historical starter fraction >=0.5 defines role, never current-game starter status. Guard vs big uses recorded position. Trades and long injuries remain potential roster-proxy errors.')
state={};lastteam={};events=[];team_events=[];eventid=0
lookup={k:q for k,q in nba.groupby(['gid','team'],sort=False)}
for day,daygames in tg.sort_values('date').groupby('date',sort=True):
 updates=[]
 for row in daygames.itertuples():
  key=(row.season,row.team);st=state.get(key,{})
  cand={pid:v for pid,v in st.items() if v['n']>=10 and (day-v['date']).days<=30 and lastteam.get(pid)==row.team}
  cur=lookup.get((row.gid,row.team),pd.DataFrame());av=availability[(row.gid,row.team)]
  if len(cand)>=5:
   top=sorted(cand,key=lambda pid:cand[pid]['minutes']/cand[pid]['n']*cand[pid]['usage']/cand[pid]['n'],reverse=True)[:2]
   absent=[pid for pid in top if av.get(pid,'missing') in ['injury','missing']]
   if absent:
    eventid+=1;af=sum(cand[p]['FGA']/cand[p]['n'] for p in absent);ap=sum(cand[p]['points']/cand[p]['n'] for p in absent)
    remain={p:v for p,v in cand.items() if p not in absent};totalusage=sum(v['usage']/v['n'] for v in remain.values());start_f=0;netf=0;netp=0;expected_start=0
    for pid,v in remain.items():
     actual=cur[cur.pid==pid];played=len(actual)>0;start=v['starter']/v['n']>=.5
     delta={c:(float(actual.iloc[0][c]) if played else 0)-v[c]/v['n'] for c in ['minutes','FGA','points']};share=(v['usage']/v['n'])/totalusage
     events.append(dict(event=eventid,gid=row.gid,pid=pid,role='starter' if start else 'bench',position=v['role'],played=played,absFGA=af,absPts=ap,share=share,expectedFGA=af*share,**delta));netf+=delta['FGA'];netp+=delta['points']
     if start:start_f+=delta['FGA'];expected_start+=share
    team_events.append(dict(event=eventid,gid=row.gid,absFGA=af,absPts=ap,netFGA=netf,netPts=netp,starterFGA=start_f,expectedStarter=expected_start,absent=len(absent)))
  updates.append((key,row.team,cur))
 # Update after all games of date: no same-day information.
 for key,team,cur in updates:
  st=state.setdefault(key,{})
  for a in cur.itertuples():
   v=st.setdefault(a.pid,dict(n=0,date=a.date,role=a.role,**{c:0. for c in ['minutes','FGA','points','usage','starter']}));v['n']+=1;v['date']=a.date;v['role']=a.role
   for c in ['minutes','FGA','points','usage','starter']:v[c]+=getattr(a,c)
   lastteam[a.pid]=team
u=pd.DataFrame(events);ue=pd.DataFrame(team_events)
say(f'Absence team-events={len(ue)}, affected eligible teammate rows={len(u)}, participating rows={int(u.played.sum())}, missing top-player slots={int(ue.absent.sum())}.')
for label,frame in [('Participants only',u[u.played]),('Roster proxy including nonparticipants as zero',u)]:
 say(label);r=[]
 for cols in [['role'],['position']]:
  for name,z in frame.groupby(cols):
   for c in ['minutes','FGA','points']:r.append([str(name),c,*ci(z,c,'gid')])
 table(pd.DataFrame(r,columns=['role','change','n','mean','CI low','CI high']))
say(f'Eligible-roster net FGA gain / absent baseline FGA={ue.netFGA.sum()/ue.absFGA.sum():.4f}; points={ue.netPts.sum()/ue.absPts.sum():.4f}. Remaining historical starters absorb {ue.starterFGA.sum()/ue.absFGA.sum():.4f} of absent FGA, and {ue.starterFGA.sum()/ue.netFGA.sum():.4f} of observed net FGA gain. Usage-proportional expected starter fraction (absent-FGA weighted)={np.average(ue.expectedStarter,weights=ue.absFGA):.4f}.')
slope=(u.expectedFGA*u.FGA).sum()/(u.expectedFGA**2).sum();say(f'Usage-proportional check: through-origin slope of actual FGA change on absent FGA × prior remaining usage share={slope:.4f}; proportional-model MAE={mean_absolute_error(u.FGA,u.expectedFGA):.4f}, zero-change MAE={np.mean(abs(u.FGA)):.4f}.')
say('Conclusion/confidence: low. This is an observational roster-proxy study; net absorption is not a conserved causal allocation and can be negative or exceed total lost production. Baselines exclude absent games and new/low-history teammates. Model: use confirmed pregame absences plus separate minutes and per-minute usage adjustments; do not hard-code proportional redistribution from this estimate.')
say('\n## 6. NBA back-to-back minutes and points')
say('Prior own same-season mean residual, at least 10 previous appearances; conditional on playing. CIs cluster by game. Excludes zero-minute DNPs, so this does not measure rest-related probability of sitting out.')
for c in ['minutes','points']:
 n['res']=n[c]-n[c+'_std'];say(c);table(splits(n,'res','gid'))
say('Conclusion/confidence: moderate for descriptive participating-player effects, low for causal fatigue. Model: separate participation/availability prediction from minutes given participation; validate rest as a feature in each.')
# NFL
say('\n## 7. NFL usage versus production')
f=pd.concat([pd.read_csv(p,low_memory=False) for p in sorted(RAW.glob('nfl_week_*.csv'))],ignore_index=True)
teamcol='team' if 'team' in f else 'recent_team'
f=f[f.season_type=='REG'].copy();f['team']=f[teamcol];f=f.drop_duplicates(['player_id','season','week'])
# Team passing attempts is observed QB attempts summed per team-week; only prior games used for prediction.
tt=f.groupby(['season','week','team']).agg(attempts=('attempts','sum')).reset_index().sort_values(['season','team','week']);tt['att_std']=tt.groupby(['season','team']).attempts.transform(prior);tt['att_l3']=tt.groupby(['season','team']).attempts.transform(lambda z:z.shift().rolling(3).mean())
f=f.merge(tt,on=['season','week','team'],suffixes=('','_team'))
f=f[f.position.isin(['WR','TE','RB'])].copy()
for c in ['targets','receiving_yards','target_share']:f[c]=pd.to_numeric(f[c],errors='coerce').fillna(0)
f=f.sort_values(['player_id','season','week']);f=feats(f,['player_id','season'],['targets','receiving_yards','target_share'])
f['share_att_std']=f.target_share_std*f.att_std;f['share_att_l3']=f.target_share_l3*f.att_l3
cols=['targets_l1','targets_l3','targets_std','receiving_yards_l1','receiving_yards_l3','receiving_yards_std','share_att_std','share_att_l3']
f=f[(f.n>=3)&f[cols].notna().all(axis=1)].copy();train=f[f.season.between(2020,2023)];test=f[f.season.between(2024,2025)]
say(f'REG only. Train 2020–2023 n={len(train)}, test 2024–2025 n={len(test)}. At least 3 earlier same-season recorded appearances; L1/L3 refer to appearances, not necessarily adjacent calendar weeks. Conditional on appearing in weekly stats; missing player-weeks are not imputed zeros. Team pass proxy is prior team mean QB pass attempts. Fit a separate affine calibration for each feature, position, and target using training only; uncalibrated same-unit baselines are also shown. No 2026 outcomes enter evaluation.')
r=[];models={}
for pos in ['WR','TE','RB']:
 tr=train[train.position==pos];te=test[test.position==pos]
 for target in ['targets','receiving_yards']:
  for col in cols:
   model,pred=fitlin(tr,te,[col],target);r.append([pos,target,col,len(te),mean_absolute_error(te[target],pred),r2_score(te[target],pred),model.coef_[0]])
  # common richer player-only baseline for DvP
  model,pred=fitlin(tr,te,['targets_l3','targets_std','receiving_yards_std','share_att_std'],target);models[(pos,target)]=model
result=pd.DataFrame(r,columns=['position','outcome','feature','test n','MAE','R2','slope']);table(result)
r=[]
for pos in ['WR','TE','RB']:
 te=test[test.position==pos]
 for target in ['targets','receiving_yards']:
  for col in ([target+'_l1',target+'_l3',target+'_std']+(['share_att_std','share_att_l3'] if target=='targets' else [])):
   r.append([pos,target,col,len(te),mean_absolute_error(te[target],te[col]),r2_score(te[target],te[col])])
say('Uncalibrated same-unit forecasts:');table(pd.DataFrame(r,columns=['position','outcome','feature','n','MAE','R2']))
say('Conclusion/confidence: moderate, with two held-out seasons. “Usage beats production” is a testable comparison of calibrated target-volume versus past-yard features, not an assumption. Model: choose by held-out position-specific MAE and R²; retain production if target-only signals do not beat it.')
say('\n## 8. NFL defense versus position')
# Build allowed totals before filtering eligible players; zero allowed position-games included.
allf=pd.concat([pd.read_csv(p,low_memory=False) for p in sorted(RAW.glob('nfl_week_*.csv'))],ignore_index=True);allf=allf[allf.season_type=='REG'].drop_duplicates(['player_id','season','week']);allf['team']=allf[teamcol]
schedule=allf[['season','week','team','opponent_team']].drop_duplicates()
allowed=allf[allf.position.isin(['WR','TE','RB'])].groupby(['season','week','opponent_team','position']).receiving_yards.sum().reset_index().rename(columns={'opponent_team':'defense','receiving_yards':'allowed'})
grid=schedule[['season','week','team']].rename(columns={'team':'defense'}).merge(pd.DataFrame({'position':['WR','TE','RB']}),how='cross').merge(allowed,how='left').fillna({'allowed':0}).sort_values(['season','week','defense','position'])
grid['prior_sum']=grid.groupby(['season','defense','position']).allowed.transform(lambda z:z.shift().cumsum());grid['games']=grid.groupby(['season','defense','position']).cumcount()
league=grid.groupby(['season','week','position']).allowed.agg(['sum','count']).reset_index().sort_values(['season','position','week']);league['league']=league.groupby(['season','position'])['sum'].transform(lambda z:z.cumsum().shift())/league.groupby(['season','position'])['count'].transform(lambda z:z.cumsum().shift())
grid=grid.merge(league[['season','week','position','league']],on=['season','week','position']);grid['dvp']=(grid.prior_sum.fillna(0)+8*grid.league)/(grid.games+8)-grid.league
f=f.merge(grid[['season','week','position','defense','dvp']],left_on=['season','week','position','opponent_team'],right_on=['season','week','position','defense'],how='left').dropna(subset=['dvp']);xx=['targets_l3','targets_std','receiving_yards_std','share_att_std'];r=[]
for pos in ['WR','TE','RB']:
 tr=f[(f.position==pos)&f.season.between(2020,2023)];te=f[(f.position==pos)&f.season.between(2024,2025)]
 m,p=fitlin(tr,te,xx,'receiving_yards');m2,p2=fitlin(tr,te,xx+['dvp'],'receiving_yards');base=mean_absolute_error(te.receiving_yards,p);adj=mean_absolute_error(te.receiving_yards,p2)
 z=te.assign(delta=np.abs(te.receiving_yards-p2)-np.abs(te.receiving_yards-p),cluster=te.season.astype(str)+'-'+te.week.astype(str));r.append([pos,len(tr),len(te),m2.coef_[-1],base,adj,adj-base,*ci(z,'delta','cluster')[2:]])
table(pd.DataFrame(r,columns=['position','train n','test n','DvP coefficient','base MAE','DvP MAE','delta MAE','delta CI low','delta CI high']))
say('Opponent prior same-season total receiving yards allowed per position-game, including zero-position games, shrunk by 8 defense games to league positional mean from strictly earlier weeks. Feature is shrunk allowed minus prior league mean; coefficient units are player yards per extra positional yard allowed. Additive OLS, all coefficients trained 2020–2023; holdout 2024–2025. Delta CIs cluster by season-week. Baseline uses L3 targets, STD targets, STD receiving yards and STD target-share × prior team attempts.')
say('Conclusion/confidence: moderate for this incremental test; low for universal opponent multipliers. Model: retain DvP only for positions with negative holdout delta supported by its CI; otherwise default its coefficient to zero. No current-week opponent outcomes or full-season defensive ranks are used.')
# Persist full output and compact structured outputs.
(ROOT/'OWN_DETAILS.md').write_text('\n\n'.join(OUT)+'\n')
result.to_json(ROOT/'own_nfl_metrics.json',orient='records',indent=2)
(ROOT/'own_results.json').write_text(json.dumps({'nhl_alpha':alpha,'nhl_opponent':nhl_opp_metrics,'nba_absence_events':len(ue),'nba_absence_rows':len(u)},indent=2))
u.to_csv(ROOT/'own_nba_absences.csv',index=False)
pd.DataFrame(r,columns=['position','train n','test n','DvP coefficient','base MAE','DvP MAE','delta MAE','delta CI low','delta CI high']).to_csv(ROOT/'own_nfl_dvp.csv',index=False)
print('Saved OWN_DETAILS.md',flush=True)
