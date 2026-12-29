#!/usr/bin/env python3
"""Fixed-origin NBA CDN provenance audit. Never touches 2026-27 or trading APIs."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'): os.environ[k]='1'
import gzip,hashlib,json,math,re,subprocess,urllib.request,urllib.error
from datetime import datetime, timezone
from pathlib import Path
from collections import Counter
import pandas as pd
from scipy.stats import binomtest, false_discovery_control
P=Path(__file__).resolve().parent; ROOT=P.parents[4]
REG='research/codex_buckwild_2026-11-17/lanes/nba_gamelines/round_134/PREREG.md'
assert subprocess.check_output(['git','show','0873277b2:'+REG])==(P/'PREREG.md').read_bytes()
d=pd.read_csv(P.parent/'round_133/attribution.csv.gz',dtype={'gid':str},keep_default_na=False)
d=d[d.season.isin(['2024-25','2025-26'])]
origins={}
for _,row in d.iterrows():
 for item in filter(None,row.source_ids.split('|')):
  gid,date,team,cats=item.split('~')
  o=origins.setdefault(gid,dict(gid=gid,date=date,season=row.season,cats=set(),teams=set(),targets=set()))
  assert o['date']==date and o['season']==row.season
  o['cats'].update(cats);o['teams'].add(team);o['targets'].add(row.gid)
assert len(origins)==9 and sum('A' in x['cats'] for x in origins.values())==7 and sum('S' in x['cats'] for x in origins.values())==2
pbp=pd.read_parquet(ROOT/'research/quirky_edges/data/nba_games_pbp.parquet',columns=['game_id','season','date','home','away','max_period']+[f'{s}_q{i}' for s in 'ha' for i in range(1,5)],filters=[('season','in',[2024,2025])])
pbp['gid']=pbp.game_id.map(lambda x:str(int(x)).zfill(10));pbp=pbp.set_index('gid');assert pbp.index.is_unique
boxes={}
for yr in (2024,2025):
 season=f'{yr}-{str(yr+1)[-2:]}'
 q=pd.read_parquet(P.parents[1]/'nba_sims'/f'round_50/game_logs_{season}.parquet',columns=['game_id','team','home','pts'])
 q.game_id=q.game_id.astype(str)
 boxes[season]={gid:g for gid,g in q[q.game_id.isin(origins)].groupby('game_id')}
def minutes(x):
 if not isinstance(x,str):raise ValueError('missing_minutes')
 m=re.fullmatch(r'PT(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?',x)
 if not m or (m.group(1) is None and m.group(2) is None):raise ValueError('unparsable_minutes')
 return int(m.group(1) or 0)+float(m.group(2) or 0)/60

def validate(data, o, v):
 g=data['game']; assert str(g['gameId'])==o['gid'],'game_id';assert int(g['gameStatus'])==3,'not_final'
 teams={s:g[s+'Team'] for s in ['home','away']}; expected={'home':v.home.replace('SAN','SAS'),'away':v.away.replace('SAN','SAS')}
 assert all(teams[s]['teamTricode'].replace('SAN','SAS')==expected[s] for s in teams),'teams'
 assert int(g['period'])==int(v.max_period),'period_count'
 out={}
 for s,t in teams.items():
  ps=[]
  for player in t['players']:
   st=player['statistics']; raw=st.get('minutes')
   if not raw: continue
   mm=minutes(raw)
   if mm==0: continue
   fields=['points','fieldGoalsAttempted','freeThrowsAttempted','reboundsOffensive','turnovers']
   assert all(isinstance(st.get(k),(int,float)) and math.isfinite(st[k]) and st[k]>=0 for k in fields),'bad_player_stats'
   ps.append((mm,st))
  assert len(ps)>=5,'too_few_players'
  score=sum(p['points'] for _,p in ps);totalminutes=sum(m for m,_ in ps)
  assert score==t['score'],'player_score_mismatch'
  assert abs(totalminutes-(240+25*(int(g['period'])-4)))<=2,'minutes_mismatch'
  out[s]={'team':expected[s],'official_score':t['score'],'players':len(ps),'minutes':round(totalminutes,3),'player_sums':{k:sum(st[k] for _,st in ps) for k in fields}}
 return out

rows=[];raw={}
for gid,o in sorted(origins.items()):
 v=pbp.loc[gid]; b=boxes[o['season']].get(gid)
 r={'gid':gid,'season':o['season'],'date':o['date'],'reason':''.join(sorted(o['cats'])),'teams':sorted(o['teams']),'affected_targets':len(o['targets']), 'max_period':int(v.max_period),'period_scores':{s:sum(float(v[f'{short}_q{i}']) for i in range(1,5)) for s,short in [('home','h'),('away','a')]},'url':f'https://cdn.nba.com/static/json/liveData/boxscore/boxscore_{gid}.json','fetch_at_utc':datetime.now(timezone.utc).isoformat()}
 if b is not None:r['box_scores']={s:float(b.loc[b.home.astype(bool)==(s=='home'),'pts'].sum()) for s in ('home','away')}
 req=urllib.request.Request(r['url'],headers={'User-Agent':'Mozilla/5.0','Accept':'application/json'})
 blob=None
 for attempt in range(2):
  try:
   with urllib.request.urlopen(req,timeout=8) as response:
    r['http_status']=response.status;r['headers']={k:response.headers.get(k) for k in ('Date','Last-Modified','ETag','Content-Type') if response.headers.get(k)};blob=response.read(2_000_001)
   break
  except urllib.error.HTTPError as e:
   r['http_status']=e.code;r['error']='HTTPError'
   if e.code!=429 and e.code<500:break
  except (urllib.error.URLError,TimeoutError,OSError) as e:r['error']=type(e).__name__
 r['attempts']=attempt+1;r['usable']=False
 if blob is not None:
  r['sha256']=hashlib.sha256(blob).hexdigest()
  if len(blob)>2_000_000:r['error']='response_too_large'
  else:
   try:
    data=json.loads(blob);raw[gid]=data;r['official']=validate(data,o,v);r['usable']=True
    if b is not None and int(v.max_period)==4:
     oo={s:r['official'][s]['official_score'] for s in ('home','away')};p=oo==r['period_scores'];bb=oo==r['box_scores'];r['agreement']='both' if p and bb else 'period_only' if p else 'player_box_only' if bb else 'neither'
    elif b is not None:r['agreement']='overtime_final_not_comparable_to_regulation'
   except (ValueError,AssertionError,KeyError,TypeError,OverflowError) as e:r['error']='validation:'+str(e)
 rows.append(r)
absent=[x for x in rows if 'A' in x['reason']];k=sum(x['usable'] for x in absent);retrieved=sum('sha256' in x for x in absent)
ci=binomtest(k,len(absent)).proportion_ci(confidence_level=.95,method='exact')
p=binomtest(k,len(absent),.5).pvalue if retrieved else None
pvals=[p if p is not None else 1.,1.,1.]
result={'prereg_commit':'0873277b2','generated_at_utc':datetime.now(timezone.utc).isoformat(),'rows':rows,'absent':{'n':len(absent),'usable':k,'retrieved':retrieved,'unretrieved':len(absent)-retrieved,'ci95_exact':[ci.low,ci.high],'p_two_sided_vs_half':p},'conflict':{'n':2,'usable':sum(x['usable'] for x in rows if 'S' in x['reason']),'agreement':dict(Counter(x.get('agreement','unresolved') for x in rows if 'S' in x['reason']))},'planned_hypotheses':3,'completed_hypothesis_tests':int(p is not None),'completed_economic_tests':0,'bh_q':false_discovery_control(pvals,method='bh').tolist(),'by_q':false_discovery_control(pvals,method='by').tolist(),'archival_availability':'unknown; current response is not a historical version','notes':'Selected dependent origins; confidence interval assumes independent Bernoulli games and does not measure prior adaptive research or shared source failures.'}
(P/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
if raw:
 with gzip.open(P/'official_responses.json.gz','wt',encoding='utf8') as f:json.dump(raw,f,separators=(',',':'))
print(json.dumps({'absent':result['absent'],'conflict':result['conflict'],'http':dict(Counter(str(x.get('http_status',x.get('error'))) for x in rows)),'bh':result['bh_q'],'by':result['by_q']},indent=2))
