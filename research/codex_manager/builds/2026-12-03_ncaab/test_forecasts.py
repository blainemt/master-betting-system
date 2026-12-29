"""Paper-cohort temporal and forecast-integrity checks."""
import json, math
from datetime import datetime
from pathlib import Path
import pandas as pd
import predict
P=Path(__file__).resolve().parent

def test_history_cutoff():
    h=pd.read_parquet(P/'history_pre_2026-11-26.parquet')
    assert h.final.all() and (h.game_day < predict.HIST_CUTOFF).all()

def test_frozen_forecasts_and_reproduction():
    rows=[json.loads(x) for x in (P/'forward_forecasts.jsonl').read_text().splitlines()]
    assert rows and len({(r['model_id'],r['game_id']) for r in rows})==len(rows)
    again,_=predict.generate('2026-12-04',datetime.fromisoformat(rows[0]['known_at']))
    originals={r['game_id']:r for r in rows}
    assert {r['game_id'] for r in again}==set(originals)
    for r in again:
        original=originals[r['game_id']]
        assert original['known_at']<original['start_utc']
        assert math.isclose(original['home_win_prob'],r['home_win_prob'],abs_tol=1e-12)
        assert math.isclose(original['mean_total'],r['mean_total'],abs_tol=1e-12)
        assert 0<=r['home_win_prob']<=1
        assert abs(r['home_win_prob']+r['away_win_prob']-1)<1e-12
        over=r['p_over_by_total']; assert all(over[str(a)]>=over[str(b)] for a,b in zip((120.5,130.5,140.5,150.5,160.5),(130.5,140.5,150.5,160.5,170.5)))
        cover=r['p_home_cover_by_home_handicap']; assert all(cover[str(a)]<=cover[str(b)]+1e-12 for a,b in zip((-20.5,-10.5,-5.5,-0.5,0.5,5.5,10.5),(-10.5,-5.5,-0.5,0.5,5.5,10.5,20.5)))
