#!/usr/bin/env python3
"""Rebuild form_l3 (hot streaks) and fatigue_travel for December 2026 games, leak-free.

form_l3 needs raw_margin of prior games. data/cbb/features.parquet stops at 2026-12-01, which left
December form incomplete. research/ncaab/capture/forecast_scratch/features.parquet is the frozen
model's own feature build (forecast loop, copies of data/cbb inputs) and covers December; its
raw_margin/raw_total match data/cbb/features.parquet exactly on all 26,842 overlapping games.
fatigue_travel uses the frozen Nov 30 construction (fit_eval.build_travel on schedules + gazetteer).
Read-only on data/cbb. Output: factor_frame_form_travel.parquet.
"""
import sys, json
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'research/cbb_alt_coeffs_2026-11-30'))
sys.path.insert(0, str(ROOT / 'research/cbb_track_2026-11-30'))
import test_alt_coeffs as T
from fit_eval import build_travel, load_gazetteer, load_schedules
from build_factors import build

SCRATCH = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'research/ncaab/capture/forecast_scratch/features.parquet'
games = pd.read_parquet(T.SRC / 'games.parquet')
feats_old = pd.read_parquet(T.SRC / 'features.parquet', columns=['game_id', 'raw_margin', 'raw_total'])
scr = pd.read_parquet(SCRATCH, columns=['game_id', 'raw_margin', 'raw_total'])
ov = feats_old.merge(scr, on='game_id', suffixes=('_o', '_s'))
rep = {'scratch_vs_frozen_features_overlap': int(len(ov))}
for c in ['raw_margin', 'raw_total']:
    rep[c + '_mismatch'] = int(((ov[c + '_o'].isna() != ov[c + '_s'].isna()) | ((ov[c + '_o'] - ov[c + '_s']).abs() > 1e-6)).sum())

fr = build(games, scr[['game_id', 'raw_margin']])
# travel
gaz, _ = load_gazetteer()
sched = load_schedules()
travel_map, geo_cov, city_cov = build_travel(games, sched, gaz)
trav = pd.DataFrame.from_dict(travel_map, orient='index'); trav.index.name = 'game_id'; trav = trav.reset_index()
trav['game_id'] = trav.game_id.astype(int)
tcols = [c for c in trav.columns if 'travel' in c]
rep['travel_cols'] = tcols
fr = fr.merge(trav[['game_id'] + [c for c in ['home_travel_miles', 'away_travel_miles'] if c in trav.columns]], on='game_id', how='left')
fr['fatigue_travel'] = pd.to_numeric(fr.away_travel_miles, errors='coerce') - pd.to_numeric(fr.home_travel_miles, errors='coerce')

frozen = pd.read_parquet(ROOT / 'research/cbb_alt_coeffs_2026-11-30/factor_frame.parquet')
for c in ['form_l3', 'fatigue_travel', 'coaching_pace']:
    j = frozen[['game_id', 'season', c]].merge(fr[['game_id', c]], on='game_id', suffixes=('_f', '_n'))
    a, b = j[c + '_f'], j[c + '_n']
    bad = (a.isna() != b.isna()) | ((a - b).abs() > 1e-9)
    rep['repro_' + c] = dict(bad=int(bad.sum()), n=int(len(j)), frozen_na=int(a.isna().sum()), new_na=int(b.isna().sum()),
                             bad_by_season={str(k): int(v) for k, v in j[bad].season.value_counts().items()})
fr.to_parquet(HERE / 'factor_frame_form_travel.parquet', index=False)
s = fr[fr.season == 2027].copy()
s['pt'] = pd.to_datetime(s.start_utc, utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
cov = s[(s.pt >= '2026-12-01') & (s.pt <= '2026-12-16')].groupby('pt').agg(
    n=('game_id', 'size'), fin=('final', 'sum'), raw=('raw_margin', lambda x: int(x.notna().sum())),
    form=('form_l3', lambda x: int(x.notna().sum())), travel=('fatigue_travel', lambda x: int(x.notna().sum())))
rep['coverage_dec'] = cov.reset_index().to_dict('records')
print(json.dumps(rep, indent=1, default=str))
(HERE / 'form_travel_build_check.json').write_text(json.dumps(rep, indent=1, default=str))
