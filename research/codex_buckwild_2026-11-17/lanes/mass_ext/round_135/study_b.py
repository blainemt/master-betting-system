#!/usr/bin/env python3
"""Pre-registered historical replay. No current-season input is opened."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
from pathlib import Path
from collections import defaultdict, Counter
import hashlib,json,subprocess,warnings
import sqlite3
import numpy as np, pandas as pd
from scipy.stats import false_discovery_control
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.exceptions import ConvergenceWarning
P=Path(__file__).resolve().parent; ROOT=Path('/workspace/master-betting'); SRC=ROOT/'research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50'
pr=P/'PREREG_2.md'; rel=pr.relative_to(ROOT).as_posix(); commit='11b838c99'
assert subprocess.check_output(['git','show',f'{commit}:{rel}'],cwd=ROOT)==pr.read_bytes()
seasons=['2022-23','2023-24','2024-25','2025-26']; manifest={x['season']:x['sha256'] for x in json.loads((SRC/'sources.json').read_text())}
out={'period_audit':{},'prereg_commit':commit,'source_checks':{},'executed_predictive_tests':0,'economic_tests':0,'authenticated_native_priced_cells':0,'family_slots':4}
def save(): (P/'results_b.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
alias={'SAN':'SAS','PHO':'PHX','NO':'NOP','GS':'GSW','BRK':'BKN','UTAH':'UTA'}
validteams=set('ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS'.split())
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
   sides.append({'team':team,'opp':q.opponent.iloc[0],'home':bool(q.home.iloc[0]),'pts':pts,'concentration':float(q.m.nlargest(5).sum()/minutes) if minutes>0 else 0,'minutes':minutes})
  if len(sides)!=2:valid=False
  elif sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['pts']==sides[1]['pts']:valid=False
  if valid:
   for side in sides:
    side['team']=alias.get(side['team'],side['team']);side['opp']=alias.get(side['opp'],side['opp'])
    assert side['team'] in validteams and side['opp'] in validteams
   classes=[0 if 230<=v['minutes']<=244 else 1 if 255<=v['minutes']<=269 else None for v in sides]
   ot=classes[0] if classes[0] is not None and classes[0]==classes[1] else None
   c['ot_unknown_games']+=int(ot is None);c['ot_games']+=int(ot==1);c['regulation_games']+=int(ot==0)
   games.append({'gid':str(gid),'date':g.date.iloc[0],'sides':sides,'ot':ot})
  else:c['invalid_games']+=1
 ref=pd.read_parquet(ROOT/'research/quirky_edges/data/nba_games_pbp.parquet',columns=['game_id','season','max_period'],filters=[('season','==',int(season[:4]))])
 ref['gid']=ref.game_id.astype(str).str.zfill(10); ref=ref.loc[ref.gid.str.fullmatch(r'002\d{7}')].copy()
 if ref.gid.duplicated().any():out['stop']='duplicate period-reference IDs';save();raise SystemExit(out['stop'])
 ref['max_period']=pd.to_numeric(ref.max_period,errors='coerce'); lookup=dict(zip(ref.gid,ref.max_period))
 audit=Counter(reference_games=len(ref),source_valid_games=len(games))
 for game in games:
  period=lookup.get(game['gid']); flag=game['ot']
  if period is None or pd.isna(period):audit['unmatched_or_missing']+=1;continue
  audit['matched']+=1
  if period not in (4,5):audit['other_periods']+=1;continue
  audit['denominator']+=1
  if flag is None:audit['unclassified']+=1;continue
  audit['classified']+=1
  if period==5 and flag==1:audit['tp']+=1
  elif period==5:audit['fn']+=1
  elif flag==1:audit['fp']+=1
  else:audit['tn']+=1
 for k in ('tp','fn','fp','tn','classified','unclassified','unmatched_or_missing','other_periods'):audit[k]+=0
 audit['coverage']=audit['classified']/audit['denominator'] if audit['denominator'] else 0
 audit['sensitivity']=audit['tp']/(audit['tp']+audit['fn']) if audit['tp']+audit['fn'] else 0
 audit['specificity']=audit['tn']/(audit['tn']+audit['fp']) if audit['tn']+audit['fp'] else 0
 audit['pass']=bool(audit['matched']>=1100 and audit['coverage']>=.95 and audit['sensitivity']>=.95 and audit['specificity']>=.95)
 out['period_audit'][season]=dict(audit)
 bydate=defaultdict(list); history=defaultdict(list)
 for g in games: bydate[g['date']].append(g)
 for day in sorted(bydate):
  batch=bydate[day]; counts=Counter(s['team'] for g in batch for s in g['sides']); good=[g for g in batch if all(counts[s['team']]==1 for s in g['sides'])];c['ambiguous_games']+=len(batch)-len(good);c['valid_games']+=len(good)
  for g in good:
   home=next(s for s in g['sides'] if s['home']); away=next(s for s in g['sides'] if not s['home']); hh=history[home['team']]; ah=history[away['team']]
   if min(len(hh),len(ah))<10:c['insufficient_history']+=1;continue
   if any(hist[-1]['ot'] is None for hist in (hh,ah)):c['unknown_prior_ot']+=1;continue
   row={'gid':g['gid'],'date':str(day.date()),'season':season,'total':home['pts']+away['pts']}
   for tag,hist in [('h',hh),('a',ah)]:
    last=hist[-10:]; row[tag+'sc']=float(np.mean([v['pts'] for v in last]));row[tag+'allow']=float(np.mean([v['allow'] for v in last]));row[tag+'win']=float(np.mean([v['pts']>v['allow'] for v in last]));row[tag+'margin']=hist[-1]['pts']-hist[-1]['allow'];row[tag+'b2b']=int((day-hist[-1]['date']).days==1);row[tag+'ot']=hist[-1]['ot'];row[tag+'ot_b2b']=row[tag+'ot']*row[tag+'b2b']
   rows.append(row)
  for g in good:
   for side,other in [(g['sides'][0],g['sides'][1]),(g['sides'][1],g['sides'][0])]:history[side['team']].append({'date':day,'pts':side['pts'],'allow':other['pts'],'conc':side['concentration'],'home':side['home'],'ot':g['ot']})
 c=dict(c);c['invalid_games']=c.get('invalid_games',0);c['ambiguous_games']=c.get('ambiguous_games',0);c['exclusion_fraction']=1-c['valid_games']/c['source_games'];c['sha256']=h.hexdigest();out['source_checks'][season]=c
if not all(v['pass'] for v in out['period_audit'].values()):
 out['stop']='period-reference gate failed before model fitting';save();print(json.dumps(out,indent=2));raise SystemExit(0)
x=pd.DataFrame(rows);out['feature_rows']=len(x)
if x.empty:out['stop']='no eligible rows';save();raise SystemExit(0)
base=[s+v for s in ('h','a') for v in ('sc','allow','win','margin','b2b','ot')];challenger=base+['hot_b2b','aot_b2b'];train=x.season.isin(seasons[:2]); evaluate=x.season.isin(seasons[2:])
out['training_n']=int(train.sum());out['eligibility']={s:{'games':int(x.season.eq(s).sum()),'dates':int(x.loc[x.season.eq(s),'date'].nunique()),'high_classes':int((x.loc[x.season.eq(s),'total']>240.5).nunique()),'low_classes':int((x.loc[x.season.eq(s),'total']<210.5).nunique()),'home_ot_b2b':int(x.loc[x.season.eq(s),'hot_b2b'].sum()),'away_ot_b2b':int(x.loc[x.season.eq(s),'aot_b2b'].sum())} for s in seasons}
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
  out['executed_predictive_tests']+=1;p0,p1=preds;sec={};seed=13600+2*j
  for period in seasons[2:]+['pooled']:
   mask=evaluate if period=='pooled' else x.season.eq(period);yy=y[mask].to_numpy();a=p0[mask];b=p1[mask];delta=loss(yy,a)-loss(yy,b);z=x.loc[mask]
   met={'n':len(z),'dates':int(z.date.nunique()),'observed':float(yy.mean()),'base_mean':float(a.mean()),'challenger_mean':float(b.mean()),'base_ll':float(loss(yy,a).mean()),'challenger_ll':float(loss(yy,b).mean()),'base_brier':float(np.mean((yy-a)**2)),'challenger_brier':float(np.mean((yy-b)**2)),'gain':float(delta.mean())}
   if period=='pooled':met['ci_game']=boot(delta,z.gid,seed);met['ci_date']=boot(delta,z.date,seed+1);pv.append(signflip(delta,z.date,13500+2*j))
   sec[period]=met
  parts[name]=sec;predout=x.loc[evaluate,['gid','date','season','total','hot','aot','hb2b','ab2b','hot_b2b','aot_b2b']].copy();predout['y']=y[evaluate];predout['base']=p0[evaluate];predout['challenger']=p1[evaluate];predout.to_csv(P/f'predictions_b_{name}.csv.gz',index=False,compression={'method':'gzip','mtime':0})
p=np.array(pv+[1,1]);bh=false_discovery_control(p,method='bh');by=false_discovery_control(p,method='by')
for i,(name,r) in enumerate(parts.items()):r['p_two_sided']=pv[i];r['bh_q']=float(bh[i]);r['by_q']=float(by[i]);r['development_gate']=bool(out['exclusion_gate_pass'] and r[seasons[2]]['gain']>0 and r[seasons[3]]['gain']>0 and r['pooled']['ci_game'][0]>0 and r['pooled']['ci_date'][0]>0 and by[i]<=.1)
out['results']=parts;out['stop']=None;save();print(json.dumps(out,indent=2))
