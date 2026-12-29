#!/usr/bin/env python3
"""Build leak-free coaching_pace (and companion factors) for the sealed NCAAB looks.

Reuses the frozen Nov 30 construction (research/cbb_alt_coeffs_2026-11-30/test_alt_coeffs.py:
rolling_team_stats, last-5 prior boxed games, >=2 prior per side). Two details verified by
reproduction against the frozen factor_frame.parquet:
  * team history carries across seasons but starts at season 2024 (2023 is not in the history);
  * inputs are data/cbb/games.parquet (current, includes Dec 2026 finals) because
    data/cbb/features.parquet stops at 2026-12-01. raw_margin (used only by form_l3) is taken
    from features.parquet where present.
Read-only on data/cbb. Output: factor_frame_ext.parquet beside this file.
"""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'research/cbb_alt_coeffs_2026-11-30'))
import test_alt_coeffs as T
OUT = Path(__file__).resolve().parent

def build(games, feats_raw):
    g = games[games.season >= 2024].copy()
    g['start_utc'] = pd.to_datetime(g.start_utc, utc=True)
    if 'margin' not in g.columns:
        g['margin'] = pd.to_numeric(g.home_score, errors='coerce') - pd.to_numeric(g.away_score, errors='coerce')
        g['total_points'] = pd.to_numeric(g.home_score, errors='coerce') + pd.to_numeric(g.away_score, errors='coerce')
    if 'raw_margin' not in g.columns:
        g = g.merge(feats_raw[['game_id', 'raw_margin']], on='game_id', how='left')
    boxes = T.load_boxes()
    boxes = boxes[boxes.season >= 2024]
    team = T.rolling_team_stats(g, boxes)
    fr = g.merge(team, on='game_id', how='left')
    fr['coaching_pace'] = fr.home_prior_tempo + fr.away_prior_tempo
    fr['coaching_foul_tendency'] = fr.home_fta_rate + fr.away_fta_rate
    fr['coaching_blowout_rest_total'] = fr.home_off_blowout + fr.away_off_blowout
    fr['coaching_blowout_rest_margin'] = fr.away_off_blowout - fr.home_off_blowout
    fr['form_l3'] = fr.home_form_l3 - fr.away_form_l3
    fr['matchup_three'] = fr.home_three_par * fr.away_three_pct_allowed + fr.away_three_par * fr.home_three_pct_allowed
    return fr

if __name__ == '__main__':
    games = pd.read_parquet(T.SRC / 'games.parquet')
    feats = pd.read_parquet(T.SRC / 'features.parquet')
    frozen = pd.read_parquet(ROOT / 'research/cbb_alt_coeffs_2026-11-30/factor_frame.parquet')
    cols = ['coaching_pace', 'coaching_foul_tendency', 'coaching_blowout_rest_total', 'form_l3', 'matchup_three']
    rep = {}
    for label, src in [('features_as_games', feats), ('games_parquet', games)]:
        fr = build(src, feats)
        j = frozen[['game_id', 'season'] + cols].merge(fr[['game_id'] + cols], on='game_id', suffixes=('_f', '_n'))
        rep[label] = {}
        for c in cols:
            a, b = j[c + '_f'], j[c + '_n']
            bad = (a.isna() != b.isna()) | ((a - b).abs() > 1e-9)
            rep[label][c] = dict(bad=int(bad.sum()), n=int(len(j)), by_season={str(k): int(v) for k, v in j[bad].season.value_counts().items()})
        if label == 'games_parquet':
            final = fr
    print(json.dumps(rep, indent=1))
    final.to_parquet(OUT / 'factor_frame_ext.parquet', index=False)
    s = final[final.season == 2027]
    print('2027 games', len(s), 'finals', int(s.final.astype(bool).sum()), 'finals with coaching_pace', int((s.final.astype(bool) & s.coaching_pace.notna()).sum()))
