#!/usr/bin/env python3
import collections, csv, hashlib, json, math, re, unicodedata
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression
R=Path('research/model_continuous/round_199')
out=json.loads((R/'results.json').read_text()); rows=[json.loads(x) for x in (R/'rows.jsonl').read_text().splitlines()]
with open('data/_guardian_backfill/2026-11-30_allsports/nfl/games.csv') as f: games={r['game_id']:r for r in csv.DictReader(f) if r['season']=='2026' and r['game_type']=='REG'}
with open('data/_guardian_backfill/2026-11-30_allsports/nfl/stats_player_week_2026.csv') as f: stats=[r for r in csv.DictReader(f) if r['season']=='2026' and r['season_type']=='REG']
source=[json.loads(x) for x in Path('research/model_continuous/round_194/legs.jsonl').read_text().splitlines()]
by_occ={(r.get('ticket'),r.get('ticker'),r.get('side'),r.get('ticket_date_pt')):r for r in source}
assert len(rows)==out['features']['sides']==out['scored']['sides']
assert len({(r['ticket_date_pt'],r['ticker'],r['side']) for r in rows})==len(rows)
for r in rows:
 s=by_occ[(r['ticket'],r['ticker'],r['side'],r['ticket_date_pt'])]
 assert s['status']=='graded' and (s['p'],s['ask'],s['hit'])==(r['p'],r['ask'],r['hit'])
 assert '26NOV29' not in r['ticker']
 game=games[r['event']]; team=r['team']; day=game['gameday']
 earlier=sorted((g for g in games.values() if team in (g['home_team'],g['away_team']) and g['gameday']<day),key=lambda x:x['gameday'])[-3:]
 assert [g['game_id'] for g in earlier]==r['prior_games']
 rests=[float(g['home_rest'] if g['home_team']==team else g['away_rest']) for g in earlier]
 assert rests==r['prior_rest'] and abs(sum(v<=5 for v in rests)/3-r['prior_short'])<1e-12
 col='carries' if r['ticker'].startswith('KXNFLRSHYDS-') else 'targets'
 relevant=[x for x in stats if x['game_id'] in r['prior_games'] and x['team']==team]
 clean=lambda s: re.sub('[^A-Z]','',unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().upper())
 code={'JAX':'JAC','LA':'LAR'}.get(team,team)
 label=re.sub(r'\d+$','',r['ticker'].split('-')[2][len(code):])
 ids={x['player_id'] for x in relevant if len(x['player_display_name'].split())>=2 and clean(x['player_display_name'].split()[0])[:1]+clean(''.join(x['player_display_name'].split()[1:]))==label}
 assert ids=={r['player_id']}
 own=sum(float(x[col]) for x in relevant if x['player_id']==r['player_id']); total=sum(float(x[col]) for x in relevant)
 assert own==r['usage'] and total==r['team_usage'] and abs(own/total-r['share'])<1e-12
 assert abs((r['share']-.2)*r['prior_short']-r['interaction'])<1e-12
 assert r['current_short']==int(float(game['home_rest'] if game['home_team']==team else game['away_rest'])<=5)
def design(r):
 p=min(.999,max(.001,r['p']))
 return [math.log(p/(1-p)),r['share']-.2,r['prior_short'],r['current_short']]
for game in {r['event'] for r in rows}:
 a=[r for r in rows if r['event']!=game];b=[r for r in rows if r['event']==game]
 assert len(a)>=20 and len({r['event'] for r in a})>=5 and len({r['hit'] for r in a})==2
 assert len({round(r['interaction'],12) for r in a})>1
 for k in ('additive','candidate'):
  x=[design(r)+([r['interaction']] if k=='candidate' else []) for r in a]
  z=[design(r)+([r['interaction']] if k=='candidate' else []) for r in b]
  m=LogisticRegression(C=.1,solver='lbfgs',max_iter=2000).fit(x,[r['hit'] for r in a])
  for r,p in zip(b,m.predict_proba(z)[:,1]):assert abs(r[k]-p)<1e-12
y=np.array([r['hit'] for r in rows]); vals={}
for k in ('p','ask','additive','candidate'):
 p=np.array([r[k] for r in rows]);q=np.clip(p,.001,.999)
 vals[k]=[(p-y)**2,-y*np.log(q)-(1-y)*np.log1p(-q)]
 for j,n in enumerate(('brier','logloss')):assert abs(float(vals[k][j].mean())-out['scores'][k][n])<1e-12
events=sorted({r['event'] for r in rows});groups=[np.array([i for i,r in enumerate(rows) if r['event']==e]) for e in events]
rng=np.random.default_rng(199);samples=rng.integers(0,len(events),size=(5000,len(events)))
intervals={}
for a,b in [('candidate','additive'),('candidate','ask'),('p','ask')]:
 intervals[a+'_minus_'+b]={}
 for j,n in enumerate(('brier','logloss')):
  d=vals[a][j]-vals[b][j]; bs=[float(np.mean(d[np.concatenate([groups[i] for i in s])])) for s in samples]
  intervals[a+'_minus_'+b][n]={'mean':float(d.mean()),'ci':list(map(float,np.quantile(bs,[.025,.975])))}
  if b=='additive':assert np.allclose(intervals[a+'_minus_'+b][n]['ci'],out['candidate_minus_additive_game_bootstrap_95'][n],atol=1e-12)
summary={'verified_sides':len(rows),'verified_games':len(events),'hits':int(y.sum()),'game_dates':dict(collections.Counter(r['game_date'] for r in rows)),
 'ticket_dates':dict(collections.Counter(r['ticket_date_pt'] for r in rows)), 'sides':dict(collections.Counter(r['side'] for r in rows)),
 'market':dict(collections.Counter(r['ticker'].split('-')[0] for r in rows)),
 'mean_p':float(np.mean([r['p'] for r in rows])),'mean_ask':float(np.mean([r['ask'] for r in rows])),
 'intervals':intervals,'rows_sha256':hashlib.sha256((R/'rows.jsonl').read_bytes()).hexdigest()}
(R/'verification.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
print(json.dumps(summary,sort_keys=True,indent=2))
