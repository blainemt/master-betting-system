#!/usr/bin/env python3
"""Verify immutable capture, without opening target outcomes."""
import collections, hashlib, json, math
from datetime import datetime
from pathlib import Path
P=Path(__file__).resolve().parent
f=json.loads((P/'bootstrap_forecasts.json').read_text())
q=json.loads((P/'bootstrap_quotes.json').read_text())
m=json.loads((P/'frozen_model.json').read_text())
assert f['frozen_model_sha256']==hashlib.sha256((P/'frozen_model.json').read_bytes()).hexdigest()
assert f['capture_script_sha256']==hashlib.sha256((P/'capture.py').read_bytes()).hexdigest()
assert f['run']==q['run']
forecasts={r['game_id']:r for r in f['forecasts']}
assert len(forecasts)==len(f['forecasts'])==f['forecast_count']
counts=collections.Counter(r.get('reason','ok') for r in f['forecasts'])
seen=set()
for r in q['paired']:
    assert (r['ticker'],r['side']) not in seen; seen.add((r['ticker'],r['side']))
    source=forecasts[r['game_id']]; assert source['status']=='ok' and source['features']==r['features']
    at=lambda x: datetime.fromisoformat(x.replace('Z','+00:00'))
    assert at(r['forecast_at']) <= at(r['ask_at']) < at(r['start_utc'])
    assert 0<r['bid']<=r['ask']<1
    z=m['intercept']+sum(c*(r['features'][k]-mu)/sd for k,c,mu,sd in zip(m['columns'],m['coef'],m['mean'],m['sd']))
    p=1/(1+math.exp(-z)); assert abs(p-source['p_home'])<1e-12
    assert min(abs(r['model_p']-p),abs(r['model_p']-(1-p)))<1e-12
assert all(r['side']=='yes' for r in q['paired'])
print(json.dumps({'run':f['run'],'forecasts':len(forecasts),'forecast_status':dict(counts),'paired_sides':len(q['paired']),'paired_games':len({r['game_id'] for r in q['paired']}),'market_rows_received':q['n_markets'],'rejections':len(q['rejected']),'first_model_at':f['observed_at'],'first_ask_at':min(r['ask_at'] for r in q['paired']),'last_ask_at':max(r['ask_at'] for r in q['paired']),'earliest_paired_tip':min(r['start_utc'] for r in q['paired'])},indent=2))
