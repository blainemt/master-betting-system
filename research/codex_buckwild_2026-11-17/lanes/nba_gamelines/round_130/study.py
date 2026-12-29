#!/usr/bin/env python3
"""Frozen four-season opponent-adjusted possession-shock replay with union game spine."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
from pathlib import Path
from collections import Counter,defaultdict
import hashlib,json,subprocess,sys
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit
from scipy.stats import false_discovery_control
P=Path(__file__).resolve().parent
ROOT=Path(__file__).resolve().parents[5]
REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_130/PREREG.md'
assert subprocess.check_output(['git','show','5a86c97b2:'+REG]) == (P/'PREREG.md').read_bytes()
source=ROOT/'research/quirky_edges/data/nba_games_pbp.parquet'
cols=['game_id','season','date','home','away','max_period']+[f'{side}_q{i}' for side in ('h','a') for i in range(1,5)]
pbp=pd.read_parquet(source,columns=cols,filters=[('season','in',[2022,2023,2024,2025])])
pbp['gid']=pbp.game_id.map(lambda x: str(int(x)).zfill(10))
pbp['date']=pd.to_datetime(pbp.date,errors='coerce').dt.normalize()
pbp=pbp[pbp.gid.str.match(r'^002\d{7}$')].copy()
pbp['home']=pbp.home.replace({'SAN':'SAS'});pbp['away']=pbp.away.replace({'SAN':'SAS'})
pbp_dup=set(pbp.loc[pbp.duplicated('gid',keep=False),'gid'])
pbp=pbp.set_index('gid',drop=False)
sha=lambda p: hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
out={'prereg_commit':'5a86c97b2','source_hashes':{str(source.relative_to(ROOT)):sha(source)},'seasons':{},'planned_predictive_tests':2,'completed_predictive_tests':0,'planned_economic_cells':4,'completed_economic_cells':0}
records=[]
for year in (2022,2023,2024,2025):
 season=f'{year}-{str(year+1)[-2:]}'
 path=ROOT/f'research/codex_buckwild_2026-11-17/lanes/nba_sims/round_50/game_logs_{season}.parquet'
 out['source_hashes'][str(path.relative_to(ROOT))]=sha(path)
 d=pd.read_parquet(path,columns=['game_id','game_date','season','player_id','team','opponent','home','pts','fga','fta','oreb','tov'])
 d['team']=d['team'].replace({'SAN':'SAS'}); d['opponent']=d['opponent'].replace({'SAN':'SAS'})
 d['game_date']=pd.to_datetime(d.game_date,errors='coerce').dt.normalize(); d['game_id']=d.game_id.astype(str)
 assert d.season.eq(season).all() and d.game_id.str.match(r'^002\d{7}$').all() and d.game_date.between(f'{year}-10-01',f'{year+1}-06-30').all()
 invalid_player=d.duplicated(['game_id','player_id'],keep=False)|d.duplicated(['game_date','player_id'],keep=False)|d[['player_id','team','opponent','home','pts','game_date']].isna().any(axis=1)|~np.isfinite(d.pts)|(d.pts<0)
 bad_players=set(d.loc[invalid_player,'game_id'])
 games=[]; counts=Counter(); counts['box_games']=int(d.game_id.nunique())
 for gid,g in d.groupby('game_id',sort=False):
  why=[]; sides=[]
  if gid in bad_players or g.team.nunique()!=2 or g.game_date.nunique()!=1: why.append('box_structure')
  for team,q in g.groupby('team'):
   if q[['fga','fta','oreb','tov']].isna().any().any() or not np.isfinite(q[['fga','fta','oreb','tov']].to_numpy()).all() or (q[['fga','fta','oreb','tov']].to_numpy()<0).any(): why.append('invalid_possessions')
   if len(q)<5 or q.home.nunique()!=1 or q.opponent.nunique()!=1 or not 30<=q.pts.sum()<=200: why.append('box_side')
   sides.append({'team':str(team),'opp':str(q.opponent.iloc[0]),'home':bool(q.home.iloc[0]),'pts':float(q.pts.sum()),'poss':float(q.fga.sum()+.44*q.fta.sum()-q.oreb.sum()+q.tov.sum())})
  if len(sides)!=2 or (len(sides)==2 and (sides[0]['opp']!=sides[1]['team'] or sides[1]['opp']!=sides[0]['team'] or sides[0]['home']==sides[1]['home'] or sides[0]['pts']==sides[1]['pts'])):why.append('box_pair')
  if gid in pbp_dup:why.append('duplicate_pbp_id')
  elif gid not in pbp.index:why.append('missing_pbp')
  else:
   v=pbp.loc[gid]
   if v.season!=year or v.date!=g.game_date.iloc[0]:why.append('season_date_mismatch')
   if len(sides)==2 and sides[0]['home']!=sides[1]['home']:
    h=next(x for x in sides if x['home']); a=next(x for x in sides if not x['home'])
    if h['team']!=v.home or a['team']!=v.away:why.append('team_mismatch')
    try:
     periods=float(v.max_period); q=np.array([v[f'{s}_q{i}'] for s in ('h','a') for i in range(1,5)],dtype=float)
     if not np.isfinite(periods) or periods!=int(periods) or not 4<=periods<=8 or not np.isfinite(q).all() or (q<0).any():why.append('invalid_period_scores')
     else:
      hs=float(q[:4].sum()); aus=float(q[4:].sum()); ot=periods>4
      if (hs==aus)!=ot:why.append('regulation_tie_mismatch')
      if (not ot and (h['pts']!=hs or a['pts']!=aus)) or (ot and (h['pts']<hs or a['pts']<aus or (h['pts']==hs and a['pts']==aus))):why.append('final_score_mismatch')
    except (TypeError,ValueError,OverflowError):why.append('invalid_period_scores')
   else:why.append('unusable_box_pair')
  for reason in set(why):counts[reason]+=1
  games.append({'gid':gid,'date':g.game_date.iloc[0],'sides':sides,'why':why,'ot':int(periods>4) if not why else None,'shape':float(q[0]+q[1]+q[4]+q[5]-q[2]-q[3]-q[6]-q[7]) if not why else None})
 # The period feed is an independent source of possible team-date appearances.
 # Invalid shared IDs mark both sources' plausible team/date histories as gaps.
 box_ids={g['gid'] for g in games}
 pp=pbp[(pbp.season==year)&pbp.date.between(f'{year}-10-01',f'{year+1}-06-30')]
 period_ids=set(pp.gid)
 counts['period_games']=len(period_ids);counts['union_games']=len(box_ids|period_ids)
 counts['period_only']=len(period_ids-box_ids);counts['box_only']=len(box_ids-period_ids)
 by_gid={g['gid']:g for g in games}
 markers=set()
 for _,v in pp.iterrows():
  g=by_gid.get(v.gid)
  if g is not None and not g['why']:continue
  existing={(g['date'],side['team']) for side in g['sides']} if g is not None else set()
  for team in (v.home,v.away):
   if isinstance(team,str) and team and (v.date,team) not in existing:
    markers.add((v.gid,v.date,team))
 for gid,date,team in sorted(markers):
  games.append({'gid':gid,'date':date,'sides':[{'team':team}],'why':['period_gap'],'ot':None,'shape':None})
 counts['period_gap_markers']=len(markers)
 # Unknown/unplaceable identities in the qualifying season invalidate coverage.
 counts['unplaceable_period_rows']=int(((pbp.season==year)&(~pbp.date.between(f'{year}-10-01',f'{year+1}-06-30')|pbp.home.isna()|pbp.away.isna())).sum())
 bydate=defaultdict(list)
 for g in games: bydate[g['date']].append(g)
 hist=defaultdict(list)
 for date,batch in sorted(bydate.items()):
  team_counts=Counter(s['team'] for g in batch for s in g['sides'])
  for g in batch:
   if any(team_counts[s['team']]!=1 for s in g['sides']):g['why'].append('team_date_duplicate');counts['team_date_duplicate']+=1
   if g['why']:counts['excluded_games']+=1;continue
   counts['valid_games']+=1
   h=next(s for s in g['sides'] if s['home']); a=next(s for s in g['sides'] if not s['home'])
   hh=hist[h['team']][-10:];aa=hist[a['team']][-10:]
   if min(len(hh),len(aa))<10:counts['short_history']+=1;continue
   if any(x is None or x[6] is None for x in hh+aa):counts['history_gaps']+=1;continue
   def features(v):
    b=int((date-v[-1][0]).days==1);o=sum(x[3] for x in v)
    return np.mean([x[1] for x in v]),np.mean([x[2] for x in v]),b,o,np.mean([x[6] for x in v[-3:]])-np.mean([x[6] for x in v])
   hs,hc,hb,ho,hi=features(hh); ass,ac,ab,ao,ai=features(aa)
   hl=int(sum((date-x[0]).days<=3 for x in hh[-3:])>=2);al=int(sum((date-x[0]).days<=3 for x in aa[-3:])>=2)
   records.append(dict(season=season,date=str(date.date()),gid=g['gid'],total=h['pts']+a['pts'],hs=hs/120,hc=hc/120,as_=ass/120,ac=ac/120,hb=hb,ab=ab,hl=hl,al=al,joint=(hi+ai)/100))
  for g in batch:
   if g['why']:
    for side in g['sides']:
     if side['team']!='nan': hist[side['team']].append(None)
   else:
    h=next(s for s in g['sides'] if s['home']);a=next(s for s in g['sides'] if not s['home'])
    pace=(h['poss']+a['poss'])/2
    def adjusted(opponent):
     recent=hist[opponent][-10:]
     if len(recent)<5 or any(x is None for x in recent): return None
     return pace-np.mean([x[5] for x in recent])
    hadj=adjusted(a['team']);aadj=adjusted(h['team'])
    hist[h['team']].append((date,h['pts'],a['pts'],g['ot'],g['shape'],pace,hadj));hist[a['team']].append((date,a['pts'],h['pts'],g['ot'],g['shape'],pace,aadj))
 counts['valid_share']=counts['valid_games']/counts['union_games'];out['seasons'][season]=dict(counts)
D=pd.DataFrame(records)
for season in out['seasons']:
 x=D[D.season.eq(season)]
 out['seasons'][season]['eligible_games']=len(x)
 out['seasons'][season]['shock_mean']=float(x.joint.mean())
out['quality_gate']=all(s['valid_games']>=1000 and s['valid_share']>=.95 and s['unplaceable_period_rows']==0 for s in out['seasons'].values()) and all(out['seasons'][s]['eligible_games']>=200 for s in ('2024-25','2025-26'))
if not out['quality_gate']:
 out['verdict']='NEEDS_FORWARD_DATA';(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');sys.exit(0)
assert D.gid.is_unique and np.isfinite(D.select_dtypes('number')).all().all()
train=D.season.isin(['2022-23','2023-24']).to_numpy();valid=~train
base=['hs','hc','as_','ac','hb','ab','hl','al']
raw=D[base].to_numpy();means=raw[train].mean(0);scales=raw[train].std(0);assert (scales>0).all()
scaled=(raw-means)/scales
X=np.column_stack([np.ones(len(D)),scaled]); assert np.linalg.matrix_rank(X[train])==X.shape[1]
projection=np.linalg.lstsq(X[train],D.joint.to_numpy()[train],rcond=None)[0]
residual=D.joint.to_numpy()-X@projection; resmean=residual[train].mean(); resscale=residual[train].std(); assert resscale>1e-8
Z=np.column_stack([X,(residual-resmean)/resscale]);out['residual_projection']=projection.tolist();out['residual_mean']=float(resmean);out['residual_sd']=float(resscale)
def fit(M,y):
 def obj(b):
  z=M@b;pen=np.r_[0.,np.full(M.shape[1]-1,.001)]
  return np.mean(np.logaddexp(0,z)-y*z)+np.sum(pen*b*b),M.T@(expit(z)-y)/len(y)+2*pen*b
 r=minimize(obj,np.zeros(M.shape[1]),jac=True,method='BFGS',options={'gtol':1e-9,'maxiter':3000});assert np.max(np.abs(obj(r.x)[1]))<1e-6,r.message
 return r.x

def ll(y,p):return -y*np.log(p)-(1-y)*np.log1p(-p)
def boot(v,g,seed):
 _,ix=np.unique(g,return_inverse=True);s=np.bincount(ix,weights=v);n=np.bincount(ix);rng=np.random.default_rng(seed);out=[]
 for _ in range(40):
  k=rng.integers(0,len(s),size=(250,len(s)));out.extend((s[k].sum(axis=1)/n[k].sum(axis=1)).tolist())
 return np.quantile(out,[.025,.975]).tolist()
def flip(v,g,seed):
 _,ix=np.unique(g,return_inverse=True);s=np.bincount(ix,weights=v);rng=np.random.default_rng(seed);more=0
 for _ in range(80):more+=int((np.abs(rng.choice([-1,1],size=(250,len(s)))@s)>=abs(s.sum())-1e-12).sum())
 return (more+1)/20001
out.update({'training_n':int(train.sum()),'cells':{},'family_slots':6,'economic_status':'unavailable: no independently custodied nonsealed sample'});ps=[]
for j,threshold in enumerate((210.5,240.5)):
 name=f'total_over_{threshold}';y=(D.total>threshold).to_numpy().astype(int)
 b=fit(X[train],y[train]);c=fit(Z[train],y[train]);p=np.clip(expit(X@b),.001,.999);q=np.clip(expit(Z@c),.001,.999);cell={'baseline_coef':b.tolist(),'challenger_coef':c.tolist(),'periods':{}}
 D[name+'_baseline']=p;D[name+'_challenger']=q
 for k,(label,mask) in enumerate([('2024-25',D.season.eq('2024-25').to_numpy()),('2025-26',D.season.eq('2025-26').to_numpy()),('pooled',valid)]):
  z=D.loc[mask];yy=y[mask];gain=ll(yy,p[mask])-ll(yy,q[mask]);seed=130000+j*100+k*3
  cell['periods'][label]={'n':int(mask.sum()),'dates':int(z.date.nunique()),'shock_mean':float(z.joint.mean()),'event_rate':float(yy.mean()),'baseline_mean':float(p[mask].mean()),'challenger_mean':float(q[mask].mean()),'baseline_ll':float(ll(yy,p[mask]).mean()),'challenger_ll':float(ll(yy,q[mask]).mean()),'baseline_brier':float(np.mean((yy-p[mask])**2)),'challenger_brier':float(np.mean((yy-q[mask])**2)),'gain':float(gain.mean()),'game_ci':boot(gain,z.gid.to_numpy(),seed),'date_ci':boot(gain,z.date.to_numpy(),seed+1),'p_date':flip(gain,z.date.to_numpy(),seed+2)}
 ps.append(cell['periods']['pooled']['p_date']);out['cells'][name]=cell
bh=false_discovery_control(ps+[1.]*4,method='bh');by=false_discovery_control(ps+[1.]*4,method='by')
for i,cell in enumerate(out['cells'].values()):
 cell['bh_q']=float(bh[i]);cell['by_q']=float(by[i]);v=cell['periods'];cell['pass']=bool(v['2024-25']['gain']>0 and v['2025-26']['gain']>0 and v['pooled']['game_ci'][0]>0 and v['pooled']['date_ci'][0]>0 and cell['by_q']<.05)
out['completed_predictive_tests']=2;out['model_features']=base;out['verdict']='DEVELOPMENT_LEAD_ONLY' if any(c['pass'] for c in out['cells'].values()) else 'NOT_GO'
D.to_csv(P/'feature_audit.csv.gz',index=False,compression='gzip');(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n');print(json.dumps(out,indent=2,allow_nan=False))
