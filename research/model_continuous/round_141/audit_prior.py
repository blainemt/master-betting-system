#!/usr/bin/env python3
"""Independent exhaustive prior-date audit of saved historical replay records."""
import json
from pathlib import Path
import pandas as pd
import numpy as np

root = Path('research/model_continuous/round_141')
fields = ['pts', 'reb', 'ast', 'tpm']
rows = pd.read_csv('research/model_continuous/round_125/live_clock_rows.csv.gz', dtype={'gid':str, 'pid':str}, usecols=['gid','pid','date','market','prior_games','pregame_mean'])
# Repeated snapshots must agree on the frozen prior for the same player-game-market.
keys = ['gid','pid','date','market']
consistency = rows.groupby(keys, sort=False)[['prior_games','pregame_mean']].nunique()
repeated_inconsistent = int((consistency.max(axis=1) > 1).sum())
unit = rows.drop_duplicates(keys).copy()
panel = pd.read_pickle('data/nba_factors/player_features.pkl')[['gid','pid','date','min',*fields]].copy()
panel['gid'] = panel.gid.astype(str); panel['pid'] = panel.pid.astype(str)
panel = panel.dropna(subset=['date','min',*fields]); panel = panel[panel['min'] > 0].copy()
panel['date'] = pd.to_datetime(panel['date']).dt.strftime('%Y-%m-%d')
# Date-level sum then shift: every appearance on the target day is excluded, even if a player has two.
panel['appearances'] = 1
daily = panel.groupby(['pid','date'], as_index=False)[['appearances',*fields]].sum().sort_values(['pid','date'])
for col in ['appearances',*fields]:
    daily['prior_'+col] = daily.groupby('pid')[col].cumsum() - daily[col]
merged = unit.merge(daily[['pid','date','prior_appearances',*['prior_'+f for f in fields]]], on=['pid','date'], how='left', validate='many_to_one', indicator=True)
missing = int((merged['_merge'] != 'both').sum())
n_count = int((merged['prior_games'] != merged['prior_appearances']).sum())
means = np.zeros(len(merged))
for market in ('pts','reb','ast','tpm','pra'):
    mask = merged.market.eq(market).to_numpy()
    component = ['pts','reb','ast'] if market == 'pra' else [market]
    means[mask] = merged.loc[mask, ['prior_'+x for x in component]].sum(axis=1).to_numpy() / merged.loc[mask, 'prior_appearances'].to_numpy()
diff = np.abs(means - merged.pregame_mean.to_numpy())
tolerance = 1e-9
same_day = panel.groupby(['pid','date']).size()
out = {'method':'Aggregate panel by player and date; subtract whole current date from cumulative totals; compare each unique saved player-game-market prior count and mean.', 'snapshot_rows':len(rows), 'unique_player_game_markets':len(unit), 'games':int(unit.gid.nunique()), 'dates':int(unit.date.nunique()), 'same_date_player_groups_with_multiple_appearances':int((same_day>1).sum()), 'inconsistent_repeated_snapshot_priors':repeated_inconsistent, 'missing_player_dates':missing, 'prior_count_mismatches':n_count, 'mean_tolerance_absolute':tolerance, 'prior_mean_mismatches':int((diff>tolerance).sum()), 'max_absolute_mean_difference':float(np.nanmax(diff)), 'note':'Verification of archived panel arithmetic, not independent proof the source was available at each game time; sample selected on eventual appearance and reconciliation.'}
(root/'prior_audit.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
