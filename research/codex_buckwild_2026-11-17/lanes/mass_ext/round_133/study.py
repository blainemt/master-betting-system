#!/usr/bin/env python3
"""Pre-registered historical replay. No current-season input is opened."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
from pathlib import Path
from collections import defaultdict, Counter
import hashlib,json,subprocess,warnings
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
from scipy.stats import false_discovery_control
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning
P=Path(__file__).resolve().parent; ROOT=Path('/workspace/master-betting'); SRC=ROOT/'research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50'
pr=P/'PREREG.md'; rel=pr.relative_to(ROOT).as_posix(); commit='5d05ea6fb'
assert subprocess.check_output(['git','show',f'{commit}:{rel}'],cwd=ROOT)==pr.read_bytes()
seasons=['2022-23','2023-24','2024-25','2025-26']; manifest={x['season']:x['sha256'] for x in json.loads((SRC/'sources.json').read_text())}
out={'prereg_commit':commit,'source_checks':{},'executed_predictive_tests':0,'economic_tests':0,'authenticated_native_priced_cells':0,'family_slots':4}
def save(): (P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
zones = {
 'ATL':'America/New_York','BOS':'America/New_York','BKN':'America/New_York','BRK':'America/New_York',
 'CHA':'America/New_York','CLE':'America/New_York','DET':'America/New_York','IND':'America/New_York',
 'MIA':'America/New_York','NYK':'America/New_York','ORL':'America/New_York','PHI':'America/New_York',
 'TOR':'America/Toronto','WAS':'America/New_York',
 'CHI':'America/Chicago','DAL':'America/Chicago','HOU':'America/Chicago','MEM':'America/Chicago',
 'MIL':'America/Chicago','MIN':'America/Chicago','NOP':'America/Chicago','NO':'America/Chicago',
 'OKC':'America/Chicago','SAS':'America/Chicago','SAN':'America/Chicago',
 'DEN':'America/Denver','UTA':'America/Denver','UTAH':'America/Denver','PHX':'America/Phoenix','PHO':'America/Phoenix',
 'GSW':'America/Los_Angeles','GS':'America/Los_Angeles','LAC':'America/Los_Angeles','LAL':'America/Los_Angeles',
 'POR':'America/Los_Angeles','SAC':'America/Los_Angeles' }
def offset(team, date):
 if team not in zones: raise ValueError('unknown venue code: '+str(team))
 return date.to_pydatetime().replace(hour=12,tzinfo=ZoneInfo(zones[team])).utcoffset().total_seconds()/3600
rows=[]
for season in seasons:
 path=SRC/f'game_logs_{season}.parquet'; h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
 assert h.hexdigest()==manifest[season]
 d=pd.read_parquet(path,columns=['game_id','game_date','season','player_id','team','opponent','home','pts','minutes'])
 d.game_id=d.game_id.astype('string'); d.player_id=d.player_id.astype('string'); d['date']=pd.to_datetime(d.game_date,errors='coerce').dt.normalize(); d['m']=pd.to_numeric(d.minutes,errors='coerce'); d['p']=pd.to_numeric(d.pts,errors='coerce')
 invalid=(d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['date','player_id'],keep=False)|d[['game_id','player_id','team','opponent','home','date','m','p']].isna().any(axis=1)|~d.season.eq(season)|~d.game_id.str.fullmatch(r'002\d{7}',na=False)|~d.date.between(f'{season[:4]}-10-01',f'{int(season[:4])+1}-06-30')|~d.home.isin([0,1,False,True])|(d.m<=0)|(d.m>63)|(d.p<0)|(d.p!=np.floor(d.p)))
 badids=set(d.loc[invalid,'game_id'].dropna()); c=Counter(raw_rows=len(d),invalid_rows=int(invalid.sum())); games=[]
 for gid,g in d.groupby('game_id',sort=False):
  c['source_games']+=1; valid=gid not in badids and g.date.nunique()==1 and g.team.nunique()==2; sides=[]
  for team,q in g.groupby('team'):
   minutes=float(q.m.sum()); pts=float(q.p.sum())
   if len(q)<5 or q.home.nunique()!=1 or q.opponent.nunique()!=1 or not 230<=minutes<=280 or not 30<=pts<=200: valid=False
   sides.append({'team':team,'opp':q.opponent.iloc[0],'home':bool(q.home.iloc[0]),'pts':pts,'concentration':float(q.m.nlargest(5).sum()/minutes) if minutes>0 else 0})
  if len(sides)!=2:valid=False
  elif sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['pts']==sides[1]['pts']:valid=False
  if valid:
   for side in sides: offset(side['team'],g.date.iloc[0])
   games.append({'gid':str(gid),'date':g.date.iloc[0],'sides':sides})
  else:c['invalid_games']+=1
 bydate=defaultdict(list); history=defaultdict(list)
 for g in games: bydate[g['date']].append(g)
 for day in sorted(bydate):
  batch=bydate[day]; counts=Counter(s['team'] for g in batch for s in g['sides']); good=[g for g in batch if all(counts[s['team']]==1 for s in g['sides'])];c['ambiguous_games']+=len(batch)-len(good);c['valid_games']+=len(good)
  for g in good:
   home=next(s for s in g['sides'] if s['home']); away=next(s for s in g['sides'] if not s['home']); hh=history[home['team']]; ah=history[away['team']]
   if min(len(hh),len(ah))<10:continue
   if any(sum(int(v['home']) for v in hist[-10:]) < 2 or sum(not v['home'] for v in hist[-10:]) < 2 for hist in (hh,ah)):continue
   row={'gid':g['gid'],'date':str(day.date()),'season':season,'total':home['pts']+away['pts']}
   for tag,hist in [('h',hh),('a',ah)]:
    last=hist[-10:]; row[tag+'sc']=float(np.mean([v['pts'] for v in last]));row[tag+'allow']=float(np.mean([v['allow'] for v in last]));row[tag+'win']=float(np.mean([v['pts']>v['allow'] for v in last]));row[tag+'margin']=hist[-1]['pts']-hist[-1]['allow'];row[tag+'b2b']=int((day-hist[-1]['date']).days==1); venue=(tag=='h'); sub=[v for v in last if v['home']==venue]; row[tag+'venue_sc']=float(np.mean([v['pts'] for v in sub])-row[tag+'sc']);row[tag+'venue_allow']=float(np.mean([v['allow'] for v in sub])-row[tag+'allow']);row[tag+'dense4']=int(sum(0 < (day-v['date']).days <= 3 for v in hist)>=2);row[tag+'dense6']=int(sum(0 < (day-v['date']).days <= 5 for v in hist)>=3)
   for tag,hist in [('h',hh),('a',ah)]:
    row[tag+'jump']=int(abs(offset(home['team'],day)-offset(hist[-1]['venue'],hist[-1]['date']))>=2)
    row[tag+'inter']=row[tag+'dense4']*row[tag+'jump']
   rows.append(row)
  for g in good:
   for side,other in [(g['sides'][0],g['sides'][1]),(g['sides'][1],g['sides'][0])]:history[side['team']].append({'date':day,'pts':side['pts'],'allow':other['pts'],'conc':side['concentration'],'home':side['home'],'venue':side['team'] if side['home'] else other['team']})
 c=dict(c);c['invalid_games']=c.get('invalid_games',0);c['ambiguous_games']=c.get('ambiguous_games',0);c['exclusion_fraction']=1-c['valid_games']/c['source_games'];c['sha256']=h.hexdigest();out['source_checks'][season]=c
x=pd.DataFrame(rows);out['feature_rows']=len(x)
if x.empty:out['stop']='no eligible rows';save();raise SystemExit(0)
base=[s+v for s in ('h','a') for v in ('sc','allow','win','margin','b2b','dense4','jump')];challenger=base+['hinter','ainter'];train=x.season.isin(seasons[:2]); evaluate=x.season.isin(seasons[2:])
out['interaction_counts']={s:{k:int(x.loc[x.season.eq(s),k].sum()) for k in ['hdense4','adense4','hjump','ajump','hinter','ainter']} for s in seasons}
out['training_n']=int(train.sum());out['eligibility']={s:{'games':int(x.season.eq(s).sum()),'dates':int(x.loc[x.season.eq(s),'date'].nunique()),'high_classes':int((x.loc[x.season.eq(s),'total']>240.5).nunique()),'low_classes':int((x.loc[x.season.eq(s),'total']<210.5).nunique())} for s in seasons[2:]}
out['exclusion_gate_pass']=all(v['exclusion_fraction']<=.05 for v in out['source_checks'].values())
coverage=all(v['valid_games']>=1100 for v in out['source_checks'].values());eligible=all(v['games']>=200 and v['dates']>=30 and v['high_classes']==2 and v['low_classes']==2 for v in out['eligibility'].values());var=all(x.loc[train,col].nunique()>1 for col in challenger)
out['coverage_gate_pass']=coverage;out['eligibility_gate_pass']=eligible;out['discovery_variance_pass']=var
if not (coverage and eligible and var and out['exclusion_gate_pass']):out['stop']='prespecified source coverage, eligibility or variance gate failed before fitting';save();print(json.dumps(out,indent=2));raise SystemExit(0)
assert not x.gid.duplicated().any() and np.isfinite(x[challenger+['total']].to_numpy()).all()
def loss(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
def boot(delta,group,seed):
 _,idx=np.unique(group,return_inverse=True); sums=np.bincount(idx,weights=delta); counts=np.bincount(idx);rng=np.random.default_rng(seed); values=[]
 for _ in range(40):
  ix=rng.integers(0,len(sums),(250,len(sums)));values.extend((sums[ix].sum(axis=1)/counts[ix].sum(axis=1)).tolist())
 return [float(v) for v in np.quantile(values,[.025,.975])]
def signflip(delta,group,seed):
 _,idx=np.unique(group,return_inverse=True);sums=np.bincount(idx,weights=delta);rng=np.random.default_rng(seed); n=0
 for _ in range(80):n+=int((np.abs(rng.choice([-1,1],size=(250,len(sums)))@sums)>=abs(sums.sum())-1e-12).sum())
 return (n+1)/20001
parts={};pv=[]
for j,(label,threshold) in enumerate([('high',240.5),('low',210.5)]):
 y=(x.total.gt(threshold) if j==0 else x.total.lt(threshold)).astype(int)
 if y[train].nunique()!=2:out['stop']='training outcome degenerate';save();raise SystemExit(out['stop'])
 for k,penalty in enumerate(['l2']):
  name=label+('_ridge' if penalty else '_unpenalized'); preds=[]
  for features in (base,challenger):
   model=make_pipeline(StandardScaler(),LogisticRegression(C=1,penalty=penalty,solver='lbfgs',max_iter=2000,random_state=123))
   with warnings.catch_warnings(record=True) as caught:warnings.simplefilter('always');model.fit(x.loc[train,features],y[train])
   if any(issubclass(w.category,ConvergenceWarning) for w in caught):out['stop']='convergence warning';save();raise SystemExit(out['stop'])
   pred=model.predict_proba(x[features])[:,1];assert np.isfinite(pred).all() and ((pred>0)&(pred<1)).all();preds.append(pred)
  out['executed_predictive_tests']+=1;p0,p1=preds;sec={};seed=13300+2*(2*j+k)
  for period in seasons[2:]+['pooled']:
   mask=evaluate if period=='pooled' else x.season.eq(period);yy=y[mask].to_numpy();a=p0[mask];b=p1[mask];delta=loss(yy,a)-loss(yy,b);z=x.loc[mask]
   met={'n':len(z),'dates':int(z.date.nunique()),'observed':float(yy.mean()),'base_mean':float(a.mean()),'challenger_mean':float(b.mean()),'base_ll':float(loss(yy,a).mean()),'challenger_ll':float(loss(yy,b).mean()),'base_brier':float(np.mean((yy-a)**2)),'challenger_brier':float(np.mean((yy-b)**2)),'gain':float(delta.mean())}
   if period=='pooled':met['ci_game']=boot(delta,z.gid,seed);met['ci_date']=boot(delta,z.date,seed+1);pv.append(signflip(delta,z.date,13400+2*j+k))
   sec[period]=met
  parts[name]=sec;predout=x.loc[evaluate,['gid','date','season','total','hdense4','adense4','hjump','ajump','hinter','ainter']].copy();predout['y']=y[evaluate];predout['base']=p0[evaluate];predout['challenger']=p1[evaluate];predout.to_csv(P/f'predictions_{name}.csv.gz',index=False,compression={'method':'gzip','mtime':0})
p=np.array(pv+[1,1]);bh=false_discovery_control(p,method='bh');by=false_discovery_control(p,method='by')
for i,(name,r) in enumerate(parts.items()):r['p_two_sided']=pv[i];r['bh_q']=float(bh[i]);r['by_q']=float(by[i]);r['development_gate']=bool(out['exclusion_gate_pass'] and r[seasons[2]]['gain']>0 and r[seasons[3]]['gain']>0 and r['pooled']['ci_game'][0]>0 and r['pooled']['ci_date'][0]>0 and by[i]<=.1)
out['results']=parts;out['stop']=None;save();print(json.dumps(out,indent=2))
