#!/usr/bin/env python3
"""Shadow-run the existing CFB game model (models/v2/cfb/games.py + artifacts/games.pkl)
for bowl/CFP dates. Wrapper only: no tracked source edited. Writes ONE new file; refuses to overwrite.
Extra (not-yet-in-games.jsonl) scheduled games come from /tmp/bowlshadow/extra_games.json (ESPN summary+scoreboard)."""
import json, pickle, sys, datetime as dt, math
from collections import Counter
from pathlib import Path
ROOT = Path('/workspace/master-betting'); sys.path.insert(0, str(ROOT))
from models.v2.cfb.games import panel, odds, COLS
OUT = ROOT / 'data/predictions/cfb_games_bowls_shadow_2026-12-08.json'
if OUT.exists(): sys.exit(f'refusing to overwrite {OUT}')
games = [json.loads(s) for s in open(ROOT/'data/raw/cfb/games.jsonl') if s.strip()]
have = {g['event'] for g in games}
extra = [g for g in json.load(open('/tmp/bowlshadow/extra_games.json')) if g['event'] not in have]
allg = games + extra
with open(ROOT/'models/v2/cfb/artifacts/games.pkl','rb') as f: models = pickle.load(f)
rows = panel(allg)
names = {}
for e in json.load(open('/tmp/bowlshadow/board.json')):
    for t in e['competitions'][0]['competitors']: names[t['team']['id']] = t['team'].get('displayName')
ngames = Counter()
for g in allg:
    if g['completed']:
        for t in g['teams']: ngames[t['id']] += 1
byev = {g['event']: g for g in allg}
now = dt.datetime.now(dt.timezone.utc)
recs = []
for _, r in rows.iterrows():
    g = byev[r.event]
    if g['completed'] or g['date'] < '2026-12-12': continue
    od = odds(g)
    item = {'event_id': r.event, 'date_PT': r.date, 'kickoff': g['kickoff'], 'home_team_id': r.home_id, 'away_team_id': r.away_id,
            'home_name': names.get(r.home_id), 'away_name': names.get(r.away_id), 'neutral': bool(g['neutral']),
            'shadow': True, 'admitted_to_picks': False, 'market_only': True, 'not_admitted': True,
            'market': od, 'research_distributions': {}, 'inputs': {k: float(r[k]) for k in COLS},
            'history_games_in_panel': {'home': ngames[r.home_id], 'away': ngames[r.away_id]}}
    for target, obj in models.items():
        mean = float(obj['estimator'].predict(r.to_frame().T[COLS])[0]); sd = obj['sd']
        d = {'family': 'ridge_gaussian', 'mean': mean, 'sd': sd, 'train_max_date': obj['train_max_date'], 'research_only': True}
        if target == 'margin':  # margin = home - away
            d['p_home_win'] = 0.5*math.erfc(-(mean-0.0)/(sd*math.sqrt(2)))
        item['research_distributions'][target] = d
    recs.append(item)
payload = {'generated': now.isoformat(), 'league': 'cfb', 'run_tag': 'bowls_shadow_2026-12-08', 'model_version': 'cfb-c-games-research-v1 (artifacts/games.pkl, train_max_date per record)',
           'admitted_to_picks': False, 'shadow': True, 'status': 'SHADOW / NOT ADMITTED. Replay lost to Kalshi mid in every cell; do not promote. Model has no injury/opt-out/portal inputs.',
           'skipped_tbd_cfp_events': ['401874299','401874320','401874342','401874321','401874300','401874301'],
           'n_games': len(recs), 'games': recs}
tmp = OUT.with_suffix('.tmp'); tmp.write_text(json.dumps(payload, indent=1, allow_nan=False))
if OUT.exists(): sys.exit('target appeared; abort')
tmp.replace(OUT); print(OUT, len(recs))
