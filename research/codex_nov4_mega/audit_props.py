"""Inspect all exact production-PMF prop rungs, including failed value checks."""
from pathlib import Path
from collections import Counter
import json,sys,math
sys.dont_write_bytecode=True
ROOT=Path('/workspace/master-betting');BASE=ROOT/'research/codex_nov4_mega';sys.path.insert(0,str(ROOT))
from research.codex_nov4_kalshi.score import key,canon,calibrate
from research.codex_nov4_mega.score_mega import score
inputs=json.loads((BASE/'model_inputs.json').read_text());cal=inputs['data/iteration/cal_blend_v1.json']
players={s:{key(p['display']):p for p in inputs[f'data/predictions/{s}_2026-11-04.json']['players'].values()} for s in ('nba','nhl')}
rows=[]
for m in json.loads((BASE/'fresh_markets.json').read_text()):
 series=m['ticker'].split('-')[0];market=score.SERIES.get(series)
 if not market:continue
 sport='nba' if series.startswith('KXNBA') else 'nhl';name=m['title'].split(':')[0].strip();pl=players[sport].get(key(name))
 if not pl or market not in pl['markets']:continue
 mod=pl['markets'][market];raw=max(0.,min(1.,1-sum(mod['pmf'][:math.floor(m['floor_strike'])+1])))
 p=calibrate(raw,cal['platt'][f'over|{sport}']);ask=float(m.get('yes_ask_dollars') or 0)
 rows.append(dict(ticker=m['ticker'],player=name,team=canon(pl['team']),market=market,raw_p=raw,p=p,ask=ask,
  probability_floor_pass=p>=.85,price_pass=0<ask<=p,sample_n=mod.get('sample_n'),projected_minutes=pl.get('projected_minutes_adjusted'),
  role_pass=sport!='nba' or not pl.get('cold_start') and (mod.get('sample_n') or 0)>=25 and (pl.get('projected_minutes_adjusted') or 0)>=25))
rows.sort(key=lambda r:-r['p'])
d=dict(scored=len(rows),by_market=dict(Counter(r['market'] for r in rows)),at85=sum(r['probability_floor_pass'] for r in rows),
 value_and85=sum(r['probability_floor_pass'] and r['price_pass'] and r['role_pass'] for r in rows),rows=rows)
(BASE/'prop_audit.json').write_text(json.dumps(d,indent=2,allow_nan=False)+'\n');print({k:v for k,v in d.items() if k!='rows'})
