#!/usr/bin/env python3
import collections, hashlib, json, math, re, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_210');results=json.loads((D/'results.json').read_text());rows=[json.loads(s) for s in (D/'rows.jsonl').read_text().splitlines()];source={(r['ticker'],r['side']):r for r in map(json.loads,Path('research/model_continuous/round_208/rows.jsonl').read_text().splitlines())};assert len(source)==84 and len(rows)==results['counts']['included']
for name,digest in results['input_sha256'].items():
 h=hashlib.sha256()
 with open(name,'rb') as f:
  for c in iter(lambda:f.read(1048576),b''):h.update(c)
 assert h.hexdigest()==digest,name
panel=pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','team']];panel.gid=panel.gid.astype(str);panel.pid=panel.pid.astype(str);panel.team=panel.team.replace({'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'})
needed={g for r in rows for g in r['prior_games']};roster={g:set(zip(z.pid,z.team)) for g,z in panel[panel.gid.isin(needed)].groupby('gid')};
def norm(s):return re.sub('[^A-Z]','',unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().upper())
def alias(s):return {'UTAH':'UTA','NO':'NOP','SA':'SAS','GS':'GSW','NY':'NYK','PHO':'PHX','WSH':'WAS'}.get(s,s)
inj=pd.read_parquet('research/ideas/data_dig/clean/nba_official_injury_reports_2026-10-21_2026-11-30.parquet');inj['when']=pd.to_datetime(inj.report_asof_et.str.replace(' ET','',regex=False),errors='coerce').dt.tz_localize('America/New_York',ambiguous='NaT',nonexistent='NaT').dt.tz_convert('UTC')
games=pd.read_parquet('research/ideas/data_dig/clean/nba_espn_games_2026-10-21_2026-11-30.parquet');games['start']=pd.to_datetime(games.date_utc,utc=True,errors='coerce');
cache={};attempts=collections.Counter();assists=collections.Counter()
for gid in sorted(needed):
 j=json.loads(Path(f'data/nba_factors/summary_slim/{gid}.json').read_text());tm={str(c['id']):alias(c['abbr']) for c in j['competitors']};at=collections.Counter();ass=collections.Counter()
 for e in j['plays']:
  typ=str(e.get('t') or '').lower();txt=str(e.get('x') or '').lower();ath=e.get('ath') or [];t=tm.get(str(e.get('tm')))
  if not t or not ath or (str(ath[0]),t) not in roster[gid] or 'free throw' in txt:continue
  if not any(a in typ for a in ['shot','jumper','layup','dunk','hook']) or not any(a in txt for a in [' makes ',' misses ',' blocks ']):continue
  scorer=str(ath[0]);at[(t,scorer)]+=1
  if ' makes ' in txt and ' assists)' in txt and len(ath)>=2 and (str(ath[1]),t) in roster[gid]:ass[(t,str(ath[1]),scorer)]+=1
 cache[gid]=(at,ass)
for r in rows:
 original=source[(r['ticker'],r['side'])]
 for k in ['game','game_date','team','opponent','player_id','p','ask','hit']:assert r[k]==original[k],k
 assert r['prior_games']==[str(h[1]) for h in original['player_history']] and all(h[0]<r['game_date'] for h in original['player_history'])
 gs=games[games.start==pd.Timestamp(r['start_utc'])];gs=gs[(gs.home_abbr.map(alias).isin([r['team'],r['opponent']])) & (gs.away_abbr.map(alias).isin([r['team'],r['opponent']]))];assert len(gs)==1
 g=gs.iloc[0];teamname=g.home_name if alias(g.home_abbr)==r['team'] else g.away_name; matchup=alias(g.away_abbr)+'@'+alias(g.home_abbr)
 def m(v):
  v=str(v).split('@');return alias(v[0].strip())+'@'+alias(v[1].strip()) if len(v)==2 else ''
 subset=inj[(inj.report_date==g.start.tz_convert('America/New_York').strftime('%Y-%m-%d')) & (inj.team==teamname) & (inj.when<=g.start-pd.Timedelta(hours=3)) & (inj.matchup.map(m)==matchup)]; assert not subset.empty
 last=subset.when.max();z=subset[subset.when==last]; assert last.isoformat()==r['report_utc'];assert sorted(set(str(x) for x in z.loc[z.status.str.lower().str.strip()=='out','player'].dropna()))==r['out_names'];assert sorted(set(z.filename.dropna().astype(str)))==r['report_files']
 players=set();a=collections.Counter();s=collections.Counter()
 for gid in r['prior_games']:
  players.update(pid for pid,tm in roster[gid] if tm==r['team']);at,ass=cache[gid]
  for (tm,p),n in at.items():
   if tm==r['team']:a[p]+=n
  for (tm,p,sc),n in ass.items():
   if tm==r['team'] and p==r['player_id']:s[sc]+=n
 nameindex=collections.defaultdict(list)
 for pid in players:
  path=Path(f'data/nba_factors/athletes/{pid}.json')
  if path.exists():nameindex[norm(json.loads(path.read_text()).get('displayName',''))].append(pid)
 matched={};unmatched=[];amb=[]
 for n in r['out_names']:
  bits=n.split(',',1);key=norm(bits[1]+' '+bits[0]) if len(bits)==2 else norm(n);ids=nameindex[key]
  if len(ids)==1:matched[n]=ids[0]
  elif len(ids)>1:amb.append(n)
  else:unmatched.append(n)
 assert matched==r['matched_out'] and unmatched==r['unmatched_out'] and amb==r['ambiguous_out']
 qualified={n:p for n,p in matched.items() if a[p]>=10 and p!=r['player_id']};assert qualified==r['qualifying_out'];assert dict(s)==r['assists_by_scorer']; assert {p:a[p] for p in sorted(set(matched.values()))}==r['attempts']
 den=sum(s.values());num=sum(s[p] for p in set(qualified.values()));assert den==r['assists_total'] and num==r['assists_to_qualifying'] and abs(num/den-r['x'])<1e-12
 sign=1 if r['side']=='yes' else -1
 assert abs(float(np.clip(r['p']+sign*.05*r['x'],.001,.999))-r['plus'])<1e-12 and abs(float(np.clip(r['p']-sign*.05*r['x'],.001,.999))-r['minus'])<1e-12
loss={};y=np.array([r['hit'] for r in rows]);games=sorted({r['game'] for r in rows})
for k in ['p','ask','plus','minus']:
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999);loss[k]={'brier':(p-y)**2,'logloss':-y*np.log(q)-(1-y)*np.log1p(-q)}
 assert abs(p.mean()-results['metrics'][k]['mean'])<1e-12
 for metric in loss[k]:assert abs(loss[k][metric].mean()-results['metrics'][k][metric])<1e-12
for key,v in results['paired'].items():
 a,b,m=key.split('-');delta=loss[a][m]-loss[b][m];assert abs(delta.mean()-v['mean'])<1e-12
 if len(games)>=10:
  ix=np.random.default_rng(210).integers(0,len(games),size=(5000,len(games)));clust=[np.flatnonzero(np.array([r['game']==g for r in rows])) for g in games];bs=np.array([delta[i].sum() for i in clust]);nn=np.array([len(i) for i in clust]);ci=np.percentile(bs[ix].sum(axis=1)/nn[ix].sum(axis=1),[2.5,97.5]);assert np.allclose(ci,v['ci95'],atol=1e-12)
assert len(games)==results['games'] and len({r['game_date'] for r in rows})==results['dates'] and sum(y)==results['hits'] and sum(r['x']>0 for r in rows)==results['nonzero']
output={'status':'pass','rows_checked':len(rows),'history_games_reconstructed':len(needed),'hashes_verified':len(results['input_sha256']),'reports_checked':len(rows),'nonzero':sum(r['x']>0 for r in rows),'limitations':'No independent verification of raw report PDF parsing, original forecast/ask, settlement, start-time revision or historical receipt time.'};(D/'verification.json').write_text(json.dumps(output,indent=2)+'\n');print(json.dumps(output,indent=2))
