import collections,hashlib,json,math,re,unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
R=Path('research/model_continuous/round_208'); rows=[json.loads(x) for x in (R/'rows.jsonl').read_text().splitlines()];results=json.loads((R/'results.json').read_text());src=json.loads(Path('research/strategy_lab/real_legs_graded.json').read_text())
def norm(s):return re.sub('[^A-Z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper())
def team(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
def seconds(s):
 s=str(s)
 if ':' in s:
  a,b=s.split(':');return int(a)*60+float(b)
 return float(s)
panel=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','team','date','min']].copy();panel.gid=panel.gid.astype(str);panel.pid=panel.pid.astype(str);panel.team=panel.team.map(team);panel.date=pd.to_datetime(panel.date).dt.strftime('%Y-%m-%d');panel['min']=pd.to_numeric(panel['min'],errors='coerce');panel=panel[(panel['min']>0)&(panel.date<'2026-11-29')]
bg={k:g for k,g in panel.groupby('gid')};cache={}
def quick(gid):
 if gid in cache:return cache[gid]
 j=json.loads(Path('data/nba_factors/summary_slim',gid+'.json').read_text());tm={str(c['id']):team(c['abbr']) for c in j['competitors']};teamcounts=collections.Counter();players=collections.Counter();roster=set(zip(bg[gid].pid,bg[gid].team))
 plays=j['plays']
 assert any(e.get('t')=='End Game' for e in plays)
 for i in range(1,len(plays)):
  a,b=plays[i-1:i+1];typ=(b.get('t') or '').lower();text=(b.get('x') or '').lower();side=tm.get(str(b.get('tm')))
  if a.get('t')!='Defensive Rebound' or side is None or tm.get(str(a.get('tm')))!=side or a.get('p')!=b.get('p'):continue
  if not 0<=seconds(a['c'])-seconds(b['c'])<=8:continue
  if not any(w in typ for w in ('shot','jumper','layup','dunk','hook')) or 'free throw' in text or not (' makes ' in text or ' misses ' in text):continue
  pid=str((b.get('ath') or [None])[0])
  if (pid,side) not in roster:continue
  players[pid]+=1;teamcounts[side]+=1
 cache[gid]=(players,teamcounts);return cache[gid]
all_source=collections.defaultdict(list)
for x in src:all_source[(x.get('ticker'),x.get('side'))].append(x)
assert len(rows)==results['counts']['included']==84
for r in rows:
 matches=[x for x in all_source[(r['ticker'],r['side'])] if all(x.get(k)==r[k] for k in ('p','ask','hit'))];assert matches
 _,event,subject,_=r['ticker'].split('-');assert event==r['game'];assert r['game_date']<'2026-11-29'
 a=json.loads(Path('data/nba_factors/athletes',r['player_id']+'.json').read_text())['displayName'].split()
 while len(a)>2 and norm(a[-1]) in ('JR','SR','II','III','IV','V'):a.pop()
 assert re.sub('[0-9]+$','',subject).endswith(norm(a[0][0]+''.join(a[1:])))
 for date,gid,minutes,n in r['player_history']:
  b=bg[gid];match=b[(b.pid==r['player_id'])&(b.team==r['team'])&(b.date==date)];assert len(match)==1 and date<r['game_date'] and math.isclose(float(match['min'].iloc[0]),minutes);assert quick(gid)[0][r['player_id']]==n
 for date,gid,n in r['opponent_history']:
  b=bg[gid];assert date<r['game_date'] and date==b.date.iloc[0] and r['opponent'] in set(b.team);assert quick(gid)[1][r['opponent']]==n
 expectedp=sorted([(x.date,x.gid,float(x['min'])) for _,x in panel[(panel.pid==r['player_id'])&(panel.team==r['team'])&(panel.date<r['game_date'])].iterrows() if x.gid in results['hashes'] or 'data/nba_factors/summary_slim/'+x.gid+'.json' in results['hashes']],reverse=True)[:20]
 assert [(x[0],x[1],x[2]) for x in r['player_history']]==expectedp
 player=sum(x[3] for x in r['player_history'])/sum(x[2] for x in r['player_history']);opp=sum(x[2] for x in r['opponent_history'])/len(r['opponent_history']);assert math.isclose(player,r['player_rate']) and math.isclose(opp,r['opponent_rate']) and math.isclose(player*opp,r['x'])
 sign=1 if r['side']=='yes' else -1
 assert math.isclose(r['plus'],max(.001,min(.999,r['p']+sign*.05*r['x']))) and math.isclose(r['minus'],max(.001,min(.999,r['p']-sign*.05*r['x'])))
for k,v in results['scores'].items():
 y=np.array([r['hit'] for r in rows]);p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);assert math.isclose(v['brier'],float(np.mean((p-y)**2))) and math.isclose(v['logloss'],float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q)))) and math.isclose(v['mean'],float(p.mean()))
ids=sorted({r['game'] for r in rows});rng=np.random.default_rng(208);idx={g:[i for i,r in enumerate(rows) if r['game']==g] for g in ids};dists=collections.defaultdict(list)
y=np.array([r['hit'] for r in rows]);loss={}
for k in ('p','ask','plus','minus'):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[(k,'brier')]=(p-y)**2;loss[(k,'logloss')]=-y*np.log(q)-(1-y)*np.log1p(-q)
for _ in range(5000):
 ii=np.concatenate([idx[g] for g in rng.choice(ids,size=len(ids),replace=True)])
 for c in ('p','plus','minus'):
  for ref in (('ask',) if c=='p' else ('p','ask')):
   for m in ('brier','logloss'):dists[f'{c}-{ref}-{m}'].append(float((loss[(c,m)][ii]-loss[(ref,m)][ii]).mean()))
for k,v in results['differences'].items():assert np.allclose(np.percentile(dists[k],[2.5,97.5]),v['ci95'])
raw={m:{'mean':float((loss[('p',m)]-loss[('ask',m)]).mean()),'ci95':list(map(float,np.percentile(dists[f'p-ask-{m}'],[2.5,97.5])))} for m in ('brier','logloss')}
assert len({r['game'] for r in rows})==results['games'] and len({r['game_date'] for r in rows})==results['dates'] and sum(r['hit'] for r in rows)==results['hits']
for path,digest in results['hashes'].items():
 h=hashlib.sha256(Path(path).read_bytes()).hexdigest();assert h==digest
out={'verified_rows':len(rows),'games':results['games'],'dates':results['dates'],'hits':results['hits'],'distinct_reconstructed_games':len(cache),'source_hashes_checked':len(results['hashes']),'raw_model_minus_ask':raw,'checks':'source match, athlete name, previous player history selection, sequence counts for each referenced game, feature and probability formula, losses and counts; no independent receipt times, quote sizes or game-team identity audit'}
(R/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
