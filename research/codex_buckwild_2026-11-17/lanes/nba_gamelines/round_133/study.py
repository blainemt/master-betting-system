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
REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_133/PREREG.md'
assert subprocess.check_output(['git','show','0a18656a5:'+REG]) == (P/'PREREG.md').read_bytes()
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
out={'prereg_commit':'0a18656a5','source_hashes':{str(source.relative_to(ROOT)):sha(source)},'seasons':{},'planned_predictive_tests':2,'completed_predictive_tests':0,'planned_economic_cells':4,'completed_economic_cells':0}
records=[]
diagnostic=[]
first_valid={}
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
 origins=defaultdict(list) # parallel entries: (raw-origin set, adjusted-origin set)
 for date,batch in sorted(bydate.items()):
  team_counts=Counter(s['team'] for g in batch for s in g['sides'])
  for g in batch:
   if any(team_counts[s['team']]!=1 for s in g['sides']):g['why'].append('team_date_duplicate');counts['team_date_duplicate']+=1
   if g['why']:counts['excluded_games']+=1;continue
   counts['valid_games']+=1
   first_valid.setdefault(season,date)
   h=next(s for s in g['sides'] if s['home']); a=next(s for s in g['sides'] if not s['home'])
   hh=hist[h['team']][-10:];aa=hist[a['team']][-10:]
   if min(len(hh),len(aa))<10:counts['short_history']+=1;continue
   if not any(x is None for x in hh+aa):
    compression=int(sum((date-x[0]).days<=3 for x in hh[-3:])>=2)+int(sum((date-x[0]).days<=3 for x in aa[-3:])>=2)
    flags=[x[7] for x in hh+aa if x[6] is None]
    retained=int(not flags); warm=int(any(x[0] for x in flags)); gap=int(any(x[1] for x in flags))
    assert retained == int(all(x[6] is not None for x in hh+aa)) and (retained or warm or gap)
    inherited=set().union(*(v[1] for v in origins[h['team']][-10:]+origins[a['team']][-10:]))
    assert bool(inherited)==bool(gap)
    diagnostic.append(dict(season=season,date=str(date.date()),gid=g['gid'],retained=retained,warm=warm,gap=gap,elapsed=(date-first_valid[season]).days,compression=compression,source_ids='|'.join(sorted(inherited))))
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
     if side['team']!='nan':
      hist[side['team']].append(None)
      reasons=set(g['why']); cats=set()
      if 'final_score_mismatch' in reasons: cats.add('S')
      if reasons & {'missing_pbp','period_gap'}: cats.add('A')
      if reasons-{'final_score_mismatch','missing_pbp','period_gap'}: cats.add('O')
      assert cats
      raw=f"{g['gid']}~{str(g['date'].date())}~{side['team']}~{''.join(sorted(cats))}"
      origins[side['team']].append(({raw},set()))
   else:
    h=next(s for s in g['sides'] if s['home']);a=next(s for s in g['sides'] if not s['home'])
    pace=(h['poss']+a['poss'])/2
    def adjusted(opponent):
     recent=hist[opponent][-10:]
     flags=(len(recent)<5,any(x is None for x in recent))
     if any(flags): return None,flags
     return pace-np.mean([x[5] for x in recent]),flags
    hadj,hflags=adjusted(a['team']);aadj,aflags=adjusted(h['team'])
    horig=set().union(*(v[0] for v in origins[a['team']][-10:])); aorig=set().union(*(v[0] for v in origins[h['team']][-10:]))
    assert bool(horig)==bool(hflags[1]) and bool(aorig)==bool(aflags[1])
    origins[h['team']].append((set(),horig));origins[a['team']].append((set(),aorig))
    hist[h['team']].append((date,h['pts'],a['pts'],g['ot'],g['shape'],pace,hadj,hflags));hist[a['team']].append((date,a['pts'],h['pts'],g['ot'],g['shape'],pace,aadj,aflags))
 counts['valid_share']=counts['valid_games']/counts['union_games'];out['seasons'][season]=dict(counts)


D=pd.DataFrame(diagnostic)
old=pd.read_csv(P.parent/'round_132/attribution.csv.gz',dtype={'gid':str})
merged=D.merge(old,on=['gid','season','date'],suffixes=('','_old'),validate='one_to_one',how='outer',indicator=True)
assert merged['_merge'].eq('both').all()
for col in ['retained','warm','gap','elapsed','compression']: assert merged[col].eq(merged[col+'_old']).all(),col
prev=json.loads((P.parent/'round_132/results.json').read_text())
assert out['source_hashes']==prev['source_hashes']
for c in 'SAO': D[c]=D.source_ids.map(lambda z: int(any(c in item.rsplit('~',1)[-1] for item in z.split('|') if item)))
assert (D[['S','A','O']].max(axis=1)==D.gap).all()
def stats(d,seed):
 rng=np.random.default_rng(seed);delta=(d.S-d.A).to_numpy();n=len(d)
 _,ix=np.unique(d.date.to_numpy(),return_inverse=True); k=ix.max()+1
 count=np.bincount(ix,minlength=k);sums=np.bincount(ix,weights=delta,minlength=k)
 def boot(num,den):
  a=[]
  for _ in range(40):
   z=rng.integers(0,len(num),size=(250,len(num)));a.extend((num[z].sum(axis=1)/den[z].sum(axis=1)).tolist())
  return np.quantile(a,[.025,.975]).tolist()
 dc=boot(sums,count);gc=boot(delta,np.ones(n));ge=0
 for _ in range(80):
  sign=rng.choice([-1,1],size=(250,k));ge+=int((np.abs(sign@sums)>=abs(delta.sum())-1e-12).sum())
 sc=Counter()
 for line in d.source_ids:
  for x in filter(None,line.split('|')):sc[x]+=1
 combos=Counter(''.join(c for c in 'SAO' if row[c]) or 'none' for _,row in d.iterrows())
 vals=np.array(list(sc.values()),dtype=int)
 return {'n':n,'dates':int(k),'S':int(d.S.sum()),'A':int(d.A.sum()),'O':int(d.O.sum()),'gap':int(d.gap.sum()),'difference':float(delta.mean()),'date_ci':dc,'game_ci':gc,'p':(ge+1)/20001 if (d.S|d.A).any() else None,'categories':dict(combos),'origin_team_records':len(sc),'source_games':len({x.split('~')[0] for x in sc}),'targets_per_origin_team_record_quantiles':np.quantile(vals,[0,.5,.9,1]).tolist() if len(vals) else []}
out['cells']={}
for i,label in enumerate(['2022-23','2023-24','2024-25','2025-26','validation_pooled']):
 m=D.season.isin(['2024-25','2025-26']) if label=='validation_pooled' else D.season.eq(label)
 out['cells'][label]=stats(D.loc[m],133000+i)
p=[out['cells']['validation_pooled']['p'] or 1,1,1]
out.update({'planned_tests':3,'completed_diagnostic_tests':1,'completed_economic_tests':0,'p_values':p,'bh_q':false_discovery_control(p,method='bh').tolist(),'by_q':false_discovery_control(p,method='by').tolist()})
D.to_csv(P/'attribution.csv.gz',index=False,compression='gzip')
(P/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
print(json.dumps(out['cells'],indent=2)); print('p BH BY',p,out['bh_q'],out['by_q'])
