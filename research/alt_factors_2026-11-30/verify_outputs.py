#!/usr/bin/env python3
"""Reconcile study artifacts, eligibility and prior-data integrity without market outcome tests."""
import json
import sqlite3
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/alt_factors_2026-11-30'
r = json.loads((OUT / 'results.json').read_text())
t = pd.read_parquet(OUT / 'training_games.parquet')
h = pd.read_parquet(OUT / 'games_scored.parquet')
raw = pd.read_pickle(ROOT / 'data/nba_factors/team_games.pkl')
raw = raw[raw.season.isin([2023, 2024, 2025])].copy()
check = {'train_games': len(t), 'holdout_games': len(h), 'train_unique': bool(t.gid.is_unique), 'holdout_unique': bool(h.gid.is_unique),
         'duplicate_team_date': int(raw.duplicated(['team', 'date']).sum()),
         'holdout_excluded_dates': int(h.date_pt.isin(['2026-11-28', '2026-11-29']).sum()), 'holdout_null_outcomes': int(h[['margin', 'total']].isna().any(axis=1).sum()),
         'train_last_season_only': bool(str(t.h_date.max()) <= '2026-10-20')}
assert len(t) == r['train_games'] and len(h) == r['holdout_games']
assert check['duplicate_team_date'] == 0 and check['holdout_excluded_dates'] == 0
for split, frame, families in [('in_sample', t, ['F1', 'F2', 'F3', 'F4']), ('oos', h, ['F2'])]:
    for family in families:
        gains = []
        for outcome in ['margin', 'total']:
            y = frame[outcome].to_numpy(float)
            b = frame['B0_' + outcome].to_numpy(float)
            p = frame[family + '_' + outcome].to_numpy(float)
            rmse_gain = np.sqrt(np.mean((y - b) ** 2)) - np.sqrt(np.mean((y - p) ** 2))
            assert np.isclose(rmse_gain, r[split][family][outcome]['rmse_gain'])
            gains.append(((y - b) ** 2 - (y - p) ** 2) / (2 * r['scales_train']['B0'][outcome] ** 2))
        assert np.isclose(np.mean(gains), r[split][family]['joint']['logscore_gain'])
conn = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True)
query = '''SELECT p.id, p.leg_key, p.event_id, p.market, p.selection, p.line, p.venue_implied, p.shown_at,
           COALESCE(p.start_utc, e.start_utc) AS start_utc
           FROM pick_log p LEFT JOIN events e ON e.event_id = p.event_id
           WHERE p.league = 'nba' AND p.venue = 'Kalshi' AND p.market IN ('SPREAD', 'TOTAL')
           AND julianday(p.shown_at) <= julianday(COALESCE(p.start_utc, e.start_utc)) - 15.0 / 1440.0'''
p = pd.read_sql_query(query, conn)
conn.close()
p['shown_at'] = pd.to_datetime(p.shown_at, utc=True)
p = p.sort_values(['shown_at', 'id']).drop_duplicates('leg_key', keep='last')
p = p[(p.venue_implied > 0.03) & (p.venue_implied < 0.97)]
p = p.merge(h[['gid', 'tip']], left_on='event_id', right_on='gid', validate='many_to_one')
p['start_utc'] = pd.to_datetime(p.start_utc, utc=True)
p['tip'] = pd.to_datetime(p.tip, utc=True)
check['quote_start_disagreement_rows'] = int((p.start_utc != p.tip).sum())
check['quote_start_disagreement_games'] = int(p.loc[p.start_utc != p.tip, 'gid'].nunique())
check['selection_counts'] = {str(k): int(v) for k, v in p.selection.value_counts(dropna=False).items()}
check['missing_line_rows'] = int(p.line.isna().sum())
sizes = p.groupby('gid').size().to_numpy()
check['eligible_prices'] = {'n_ask': len(p), 'games': int(p.gid.nunique()), 'high_band_n': int((p.venue_implied >= 0.75).sum()),
                            'effective_n_kish_clusters': float(len(p) ** 2 / np.sum(sizes ** 2)),
                            'high_band_games': int(p.loc[p.venue_implied >= 0.75, 'gid'].nunique()),
                            'by_market': {str(key): {'n': len(v), 'games': int(v.gid.nunique())} for key, v in p.groupby('market')}}
check['all_score_reconciliations_pass'] = True
(OUT / 'verification.json').write_text(json.dumps(check, **{'indent': 2}))
print(json.dumps(check, **{'indent': 2}))
