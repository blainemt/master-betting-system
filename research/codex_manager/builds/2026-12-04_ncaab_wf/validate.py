#!/usr/bin/env python3
"""Cross-check custody, OOS boundaries, matching and score calculations."""
import json,math,hashlib
from pathlib import Path
import pandas as pd,numpy as np
P=Path(__file__).resolve().parent
g=pd.read_parquet(P/'games_snapshot.parquet');d=pd.read_csv(P/'walkforward_games.csv');f=pd.read_json(P/'forecasts_frozen.jsonl',lines=True);m=pd.read_csv(P/'matched_pretip_quotes.csv');r=json.loads((P/'results.json').read_text())
assert g.game_id.is_unique and d.game_id.is_unique and f.game_id.is_unique
assert set(d.season)=={2026,2027} and len(d)==r['all']['n']
assert (pd.to_datetime(d.training_cutoff_utc,utc=True)<=pd.to_datetime(d.start_utc,utc=True)).all()
assert (pd.to_datetime(f.created_at,utc=True)<pd.to_datetime(f.start_utc,utc=True)).all()
assert set(f.slate_pt.astype(str))=={'2026-12-04','2026-12-05'}
assert all(f.games_snapshot_sha256==hashlib.sha256((P/'games_snapshot.parquet').read_bytes()).hexdigest())
finals=g[g.final & g.home_score.notna() & g.away_score.notna()].copy()
assert (pd.to_datetime(finals.start_utc,utc=True)+pd.Timedelta(hours=6)<pd.to_datetime(f.created_at,utc=True).min()).all(), 'Frozen history must be available at creation time'
assert (pd.to_datetime(m.fetched_at,utc=True)<pd.to_datetime(m.start_utc,utc=True)).all()
assert ((pd.to_datetime(m.start_utc,utc=True)-pd.to_datetime(m.fetched_at,utc=True))<=pd.Timedelta(minutes=15)).all()
assert (m.home_quote==m.home).all() and (m.away_quote==m.away).all()
y=d.y.to_numpy();p=d.p_model.to_numpy();ll=np.mean(-y*np.log(p)-(1-y)*np.log1p(-p))
assert math.isclose(ll,r['all']['p_model']['ll'],abs_tol=1e-12)
assert all(d.groupby('day').training_games.nunique()==1)
print('PASS: input identity; pre-day ratings; frozen timestamp, slates and snapshot hash; market mapping and timing; independent loss calculation')
