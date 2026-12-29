import collections, datetime, hashlib, json, math, re, unicodedata
from pathlib import Path
import numpy as np
import pandas as pd
D=Path('research/model_continuous/round_207'); results=json.loads((D/'results.json').read_text());rows=[json.loads(x) for x in (D/'rows.jsonl').read_text().splitlines()];legs=json.loads(Path('research/strategy_lab/real_legs_graded.json').read_text());games=pd.read_parquet('research/ideas/data_dig/clean/nhl_games_2026-10-07_2026-11-30.parquet'); game_by_id={int(g.game_id):g for g in games.itertuples()}
def alias(s):return {'TB':'TBL','LA':'LAK','NJ':'NJD','SJ':'SJS','UTAH':'UTA'}.get(s,s)
def clean(s):return re.sub('[^A-Z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper())
def seconds(s):
 try:
  a,b=map(int,s.split(':'));return a*60+b if b in range(60) else None
 except (ValueError,TypeError,AttributeError):return None
archives=[]
for p in sorted(Path('research/codex_buckwild_2026-11-17/lanes/fc_signals_allsports/round_136').glob('nhl_*_play-by-play.json')):
 j=json.loads(p.read_text());
 if j['gameDate']<'2026-11-29' and j['gameState'] in ('OFF','FINAL'):archives.append(j)
assert len(archives)==results['counts']['archive_games'];assert len(rows)==results['counts']['eligible'];assert len({(r['date'],r['ticker'],r['side']) for r in rows})==len(rows)
for r in rows:
 raw=[z for z in legs if z.get('date')==r['date'] and z.get('ticker')==r['ticker'] and z.get('side')==r['side']]
 assert raw and all((z['p'],z['ask'],z['hit'])==(r['p'],r['ask'],r['hit']) for z in raw)
 _,event,player,rung=r['ticker'].split('-');target=datetime.datetime.strptime(event[:7],'%y%b%d').date().isoformat();g=game_by_id[r['game_id']]; assert g.game_date_local==target==r['game_date'] and g.state in ('OFF','FINAL'); assert {alias(g.home_abbr),alias(g.away_abbr)}=={r['team'],r['opponent']}
 matches=[]
 for j in archives:
  teams={j['homeTeam']['id']:alias(j['homeTeam']['abbrev']),j['awayTeam']['id']:alias(j['awayTeam']['abbrev'])}
  for p in j['rosterSpots']:
   if teams[p['teamId']]!=r['team']:continue
   ident=clean(p['firstName']['default'][:1]+p['lastName']['default']);num=str(p['sweaterNumber']);
   if player.endswith(ident+num) and player[:-(len(ident)+len(num))] in (r['team'],{'TBL':'TB','LAK':'LA','NJD':'NJ','SJS':'SJ','UTA':'UTAH'}.get(r['team'],r['team'])):matches.append(p['playerId'])
 assert set(matches)=={r['player_id']}
 pa=pq=oa=oq=0;used=[]
 for j in archives:
  if j['gameDate']>=target:continue
  teamids={j['homeTeam']['id']:alias(j['homeTeam']['abbrev']),j['awayTeam']['id']:alias(j['awayTeam']['abbrev'])};plays=sorted(j['plays'],key=lambda e:e['sortOrder']);gpa=goa=0
  for i,e in enumerate(plays):
   typ=e['typeDescKey'];d=e.get('details') or {}; owner=d.get('eventOwnerTeamId');pid=d.get('scoringPlayerId') if typ=='goal' else d.get('shootingPlayerId');t=seconds(e.get('timeInPeriod'));period=e.get('periodDescriptor',{}).get('number')
   if typ not in ('shot-on-goal','missed-shot','goal') or owner not in teamids or not isinstance(pid,int) or t is None or period is None:continue
   opponent=[team for id,team in teamids.items() if id!=owner][0]
   if pid==r['player_id']:pa+=1;gpa+=1
   if typ=='shot-on-goal' and opponent==r['opponent']:oa+=1;goa+=1
   if i==0:continue
   prev=plays[i-1];pd=prev.get('details') or {};pt=seconds(prev.get('timeInPeriod'))
   follow=prev['typeDescKey']=='shot-on-goal' and pd.get('eventOwnerTeamId')==owner and isinstance(pd.get('shootingPlayerId'),int) and pt is not None and period==prev.get('periodDescriptor',{}).get('number') and 0<=t-pt<=5
   if follow and pid==r['player_id']:pq+=1
   if follow and opponent==r['opponent']:oq+=1
  if gpa or goa:used.append(j['id'])
 assert [pa,pq,oa,oq,used]==[r['prior_player_attempts'],r['prior_player_quick'],r['prior_opponent_first'],r['prior_opponent_quick'],r['prior_game_ids']]
 assert pa>=3 and oa>=10
 x=((pq+1)/(pa+10)-.1)*((oq+1)/(oa+10)-.1);assert math.isclose(x,r['x'],abs_tol=1e-15)
 s=1 if r['side']=='yes' else -1
 assert math.isclose(r['plus'],max(.001,min(.999,r['p']+s*.05*x)),abs_tol=1e-15)
 assert math.isclose(r['minus'],max(.001,min(.999,r['p']-s*.05*x)),abs_tol=1e-15)
def loss(r,k,metric):
 p=r[k];y=r['hit'];q=max(.001,min(.999,p));return (p-y)**2 if metric=='brier' else -y*math.log(q)-(1-y)*math.log1p(-q)
for k,v in results['scores'].items():
 assert math.isclose(sum(r[k] for r in rows)/len(rows),v['mean'],abs_tol=1e-14)
 for metric in ('brier','log_loss'):assert math.isclose(sum(loss(r,k,metric) for r in rows)/len(rows),v[metric],abs_tol=1e-14)
assert sum(r['hit'] for r in rows)==results['hits']; assert len({r['game_id'] for r in rows})==results['games'];assert len({r['game_date'] for r in rows})==results['dates']
c=results['counts'];assert c['source_rows']==c['invalid_fields']+c['duplicates_removed']+c['unique_valid_groups'];assert c['unique_valid_groups']==c['missing_or_ambiguous_player']+c['insufficient_prior']+c['ambiguous_game_or_team']+c['eligible']
ids=sorted({r['game_id'] for r in rows});by={gid:[r for r in rows if r['game_id']==gid] for gid in ids};rng=np.random.default_rng(207); vals=collections.defaultdict(list)
for _ in range(5000):
 sample=[r for gid in rng.choice(ids,len(ids),replace=True) for r in by[gid]]
 for cand in ('p','plus','minus'):
  for ref in (('ask',) if cand=='p' else ('p','ask')):
   for metric in ('brier','log_loss'):vals[f'{cand}-{ref}-{metric}'].append(sum(loss(r,cand,metric)-loss(r,ref,metric) for r in sample)/len(sample))
ci={k:list(map(float,np.percentile(v,[2.5,97.5]))) for k,v in vals.items()}
for k,v in results.get('bootstrap_95',{}).items():assert np.allclose(v,ci[k],atol=1e-14,rtol=0)
for p,h in results['input_sha256'].items():assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h
print(json.dumps({'verified_rows':len(rows),'verified_inputs':len(results['input_sha256']),'verified_game_ids':len(ids),'hits':sum(r['hit'] for r in rows),'side_counts':dict(collections.Counter(r['side'] for r in rows)),'model_minus_ask':{m:results['scores']['p'][m]-results['scores']['ask'][m] for m in ('brier','log_loss')},'model_minus_ask_bootstrap_95':{m:ci['p-ask-'+m] for m in ('brier','log_loss')}},indent=2))
