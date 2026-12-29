#!/usr/bin/env python3
"""Bugs Dec 9 2026 (read-only check): NFL core.load() joins snap counts on (game_id, team, norm_name(full name)).
Players whose snap-count name differs from the nflverse display name (Kenneth vs Kenny Gainwell, Zonovan vs Bam Knight)
never match and core.py fillna(0) gives them snap=0 in every game. Reports misses before and after the proposed fallback
(match remaining rows on game_id+team+'F.Last' abbreviation when unique). Writes nothing. Exit 1 if any active row
misses after the fallback for the current season."""
import sys
from pathlib import Path
import pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'models/v2/nfl'))
import core  # noqa: E402


def abbrev(full):
    parts = str(full).replace('.', ' ').split()
    return (parts[0][0] + '.' + ' '.join(parts[1:])).lower() if len(parts) > 1 else str(full).lower()


def run(season):
    f = pd.read_csv(ROOT / f'data/raw/nfl_week_{season}.csv', low_memory=False)
    f = f[f.position.isin(['WR', 'TE', 'QB', 'RB']) & f.player_id.notna()].copy()
    f['namekey'] = f.player_display_name.map(core.norm_name)
    s = pd.read_csv(ROOT / f'data/raw/nfl_v2/snap_counts_{season}.csv')
    s['namekey'] = s.player.map(core.norm_name); s['abbr'] = s.player.map(abbrev)
    g = s.groupby(['game_id', 'team', 'namekey'], as_index=False).agg(snap=('offense_pct', 'max'), abbr=('abbr', 'first'))
    m = f.merge(g[['game_id', 'team', 'namekey', 'snap']], on=['game_id', 'team', 'namekey'], how='left')
    act = (m.targets.fillna(0) + m.carries.fillna(0) + m.attempts.fillna(0)) > 0
    before = int((act & m.snap.isna()).sum())
    # fallback: abbreviated name, only for snap rows not already matched and unique per (game, team, abbr)
    used = m.dropna(subset=['snap'])[['game_id', 'team', 'namekey']].drop_duplicates()
    left = g.merge(used, on=['game_id', 'team', 'namekey'], how='left', indicator=True)
    left = left[left._merge == 'left_only']
    left = left[~left.duplicated(['game_id', 'team', 'abbr'], keep=False)]
    m['abbr'] = m.player_name.map(lambda x: str(x).replace('.', '. ').replace('  ', ' ').lower().replace('. ', '.'))
    fb = m[m.snap.isna()].merge(left[['game_id', 'team', 'abbr', 'snap']].rename(columns={'snap': 'snap_fb'}), on=['game_id', 'team', 'abbr'], how='left')
    after = int((act[m.snap.isna()].values & fb.snap_fb.isna().values).sum())
    names = sorted(set(fb[fb.snap_fb.notna()].player_display_name))
    return len(m[act]), before, after, names


if __name__ == '__main__':
    bad = 0
    for season in range(2020, 2027):
        n, b, a, names = run(season)
        print(f'{season}: active rows {n}, snap missing->0 before {b}, after fallback {a}; recovered: {names[:12]}{" ..." if len(names) > 12 else ""}')
        bad = a if season == 2026 else bad
    sys.exit(1 if bad else 0)
