#!/usr/bin/env python3
"""Partial Dec 3 NHL paper grade, one immutable snapshot, public final scores."""
import gzip, json, math
from datetime import datetime, timezone
from pathlib import Path
import requests
P=Path(__file__).resolve().parent
S=P.parent/'2026-12-03_nhl_pricefree'
url='https://api-web.nhle.com/v1/score/2026-12-03'
response=requests.get(url,timeout=20); response.raise_for_status(); results=response.json()
rows=[json.loads(x) for x in (S/'predictions_2026-12-03.jsonl').read_text().splitlines()]
rows=[x for x in rows if x['game_date']=='2026-12-03' and x['known_at']<x['start_utc']]
assert len(rows)==len({x['game_id'] for x in rows})
hist=json.load(gzip.open(S/'games.json.gz','rt'))
hist=[x for x in hist if x['id']//1000000 in (2022,2023,2024,2025)]
baselines={'home_win_prob':sum(x['homeTeam']['score']>x['awayTeam']['score'] for x in hist)/len(hist), 'over_5_5_prob':sum(x['homeTeam']['score']+x['awayTeam']['score']>5.5 for x in hist)/len(hist), 'over_6_5_prob':sum(x['homeTeam']['score']+x['awayTeam']['score']>6.5 for x in hist)/len(hist)}
byid={x['id']:x for x in results['games']}
settled=[]; pending=[]
for r in rows:
 g=byid.get(r['game_id']);
 if not g or g['gameState'] not in ('OFF','FINAL'):
  pending.append({'game_id':r['game_id'],'state':g.get('gameState') if g else 'missing'}); continue
 assert r['home']==g['homeTeam']['abbrev'] and r['away']==g['awayTeam']['abbrev']
 hs,aws=g['homeTeam']['score'],g['awayTeam']['score']
 settled.append({'game_id':r['game_id'],'away':r['away'],'home':r['home'],'away_score':aws,'home_score':hs,'p':{k:r[k] for k in baselines},'y':{'home_win_prob':int(hs>aws),'over_5_5_prob':int(hs+aws>5.5),'over_6_5_prob':int(hs+aws>6.5)}})
def metric(p,y):
 return {'log_loss':sum(-v*math.log(q)-(1-v)*math.log(1-q) for q,v in zip(p,y))/len(y),'brier':sum((q-v)**2 for q,v in zip(p,y))/len(y)}
summary={}
for k,b in baselines.items():
 y=[x['y'][k] for x in settled]
 summary[k]={'n':len(y),'model':metric([x['p'][k] for x in settled],y),'baseline':metric([b]*len(y),y),'baseline_probability':b} if y else {'n':0}
output={'retrieved_at_utc':datetime.now(timezone.utc).isoformat(),'source':url,'forecast_date':'2026-12-03','snapshot_games':len(rows),'final_games':len(settled),'pending':pending,'prior_seasons_games':len(hist),'metrics':summary,'games':settled,'kalshi':'not available: no independently matched pre-tip capture located'}
(P/'nhl_partial_grade.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps({k:output[k] for k in ('retrieved_at_utc','snapshot_games','final_games','pending','metrics')},indent=2))
