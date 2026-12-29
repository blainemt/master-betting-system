#!/usr/bin/env python3
"""Build strictly pre-game physicality features for the NS-4 creative-angles prereg.
Implements research/ncaab/creative_angles/PREREG.md (Angle 1). Read-only on data/cbb. Paper only.
Output: phys_features.parquet (one row per game, seasons 2024-2027) beside this file.
"""
import re, json
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
SRC = ROOT / 'data/cbb'
MAJOR = {2, 4, 7, 8, 23}
N_ROLL, MIN_PRIOR_BOX = 5, 3
MIN_PRIOR_HEIGHT = 2
HEIGHT_MIN_COVER = 0.80

def parse_height(s):
    if not isinstance(s, str):
        return np.nan
    m = re.match(r"^\s*(\d+)'\s*(\d+)?", s)
    if not m:
        return np.nan
    return int(m.group(1)) * 12 + int(m.group(2) or 0)

def norm_id(x):
    return x.astype(str).str.replace(r'\.0$', '', regex=True)

def team_game_box():
    parts = []
    for s in range(2024, 2028):
        t = pd.read_parquet(SRC / f'team_box_{s}.parquet')
        t['season'] = s
        parts.append(t)
    b = pd.concat(parts, ignore_index=True)
    num = ['field_goals_attempted', 'offensive_rebounds', 'defensive_rebounds', 'total_rebounds', 'turnovers',
           'free_throws_attempted', 'fouls', 'three_point_field_goals_attempted', 'team_score', 'blocks']
    for c in num:
        b[c] = pd.to_numeric(b[c], errors='coerce')
    b['points_in_paint'] = pd.to_numeric(b['points_in_paint'], errors='coerce')
    opp = b[['game_id', 'team_id', 'offensive_rebounds', 'defensive_rebounds', 'total_rebounds', 'fouls', 'points_in_paint', 'team_score']].rename(
        columns={'team_id': 'opponent_team_id', 'offensive_rebounds': 'o_oreb', 'defensive_rebounds': 'o_dreb',
                 'total_rebounds': 'o_reb', 'fouls': 'o_fouls', 'points_in_paint': 'o_paint', 'team_score': 'o_score'})
    b['opponent_team_id'] = b['opponent_team_id'].astype(int)
    b = b.merge(opp, on=['game_id', 'opponent_team_id'], how='left')
    b['poss'] = b.field_goals_attempted - b.offensive_rebounds + b.turnovers + 0.475 * b.free_throws_attempted
    P = b.poss.replace(0, np.nan)
    b['oreb_rate'] = b.offensive_rebounds / (b.offensive_rebounds + b.o_dreb).replace(0, np.nan)
    b['dreb_rate'] = b.defensive_rebounds / (b.defensive_rebounds + b.o_oreb).replace(0, np.nan)
    b['reb_margin'] = (b.total_rebounds - b.o_reb) / P
    b['fta_rate'] = b.free_throws_attempted / b.field_goals_attempted.replace(0, np.nan)
    b['opp_foul_rate'] = b.o_fouls / P
    b['foul_rate'] = b.fouls / P
    b['two_share'] = (b.field_goals_attempted - b.three_point_field_goals_attempted) / b.field_goals_attempted.replace(0, np.nan)
    b['paint_share'] = b.points_in_paint / b.team_score.replace(0, np.nan)
    b['paint_allowed_share'] = b.o_paint / b.o_score.replace(0, np.nan)
    return b

STATS = ['oreb_rate', 'dreb_rate', 'reb_margin', 'fta_rate', 'opp_foul_rate', 'foul_rate', 'two_share', 'paint_share']

def height_minutes():
    """Per (season, game, team): total player minutes and minutes matched to a roster height, and minutes*height."""
    rows = []
    cover = {}
    for s in range(2024, 2028):
        p = pd.read_parquet(SRC / f'player_box_{s}.parquet', columns=['game_id', 'athlete_id', 'team_id', 'minutes'])
        p['minutes'] = pd.to_numeric(p.minutes, errors='coerce').fillna(0.0)
        rp = SRC / f'rosters_{s}.parquet'
        if rp.exists():
            r = pd.read_parquet(rp, columns=['athlete_id', 'height'])
            r['athlete_id'] = norm_id(r.athlete_id)
            r['h_in'] = r.height.map(parse_height)
            r = r.dropna(subset=['h_in']).drop_duplicates('athlete_id')
            p['athlete_id'] = norm_id(p.athlete_id)
            p = p.merge(r[['athlete_id', 'h_in']], on='athlete_id', how='left')
        else:
            p['h_in'] = np.nan
        p = p[p.minutes > 0].copy()
        p['m_h'] = np.where(p.h_in.notna(), p.minutes, 0.0)
        p['mh'] = (p.minutes * p.h_in).fillna(0.0)
        a = p.groupby(['game_id', 'team_id'])[['minutes', 'm_h', 'mh']].sum().reset_index()
        a['season'] = s
        cover[s] = float(a.m_h.sum() / a.minutes.sum()) if a.minutes.sum() else None
        rows.append(a)
    return pd.concat(rows, ignore_index=True), cover

def build():
    g = pd.read_parquet(SRC / 'games.parquet')
    g = g[g.season >= 2024].copy()
    g['start'] = pd.to_datetime(g.start_utc, utc=True)
    g = g.sort_values(['start', 'game_id'])
    b = team_game_box()
    hm, hcov = height_minutes()
    b = b.merge(hm.drop(columns=['season']), on=['game_id', 'team_id'], how='left')
    boxed = set(b.game_id.astype(int))
    box_by_game = {int(k): v for k, v in b.groupby('game_id')}
    hist = {}
    hh = {}  # season-to-date height minutes
    out = []
    for r in g.itertuples():
        row = {'game_id': int(r.game_id)}
        for side, tid in (('home', int(r.home_id)), ('away', int(r.away_id))):
            h = hist.get(tid, [])
            row[f'{side}_n_prior_box'] = len(h)
            last = h[-N_ROLL:]
            for st in STATS:
                row[f'{side}_{st}'] = float(np.nanmean([x[st] for x in last])) if len(h) >= MIN_PRIOR_BOX else np.nan
            key = (int(r.season), tid)
            m, m_h, mh, ng = hh.get(key, (0.0, 0.0, 0.0, 0))
            ok = ng >= MIN_PRIOR_HEIGHT and m > 0 and (m_h / m) >= HEIGHT_MIN_COVER
            row[f'{side}_height'] = (mh / m_h) if ok else np.nan
            row[f'{side}_height_cover'] = (m_h / m) if m > 0 else np.nan
        out.append(row)
        # AFTER the game: only boxed finals enter history
        gid = int(r.game_id)
        if bool(r.final) and gid in box_by_game:
            for rec in box_by_game[gid].itertuples():
                tid = int(rec.team_id)
                hist.setdefault(tid, []).append({st: getattr(rec, st) for st in STATS})
                key = (int(r.season), tid)
                m, m_h, mh, ng = hh.get(key, (0.0, 0.0, 0.0, 0))
                mins = rec.minutes if pd.notna(rec.minutes) else 0.0
                hh[key] = (m + mins, m_h + (rec.m_h if pd.notna(rec.m_h) else 0.0), mh + (rec.mh if pd.notna(rec.mh) else 0.0), ng + 1)
    f = pd.DataFrame(out)
    f = g[['game_id', 'season', 'start_utc', 'final', 'neutral', 'home_id', 'away_id', 'home_conference', 'away_conference',
           'home_score', 'away_score']].merge(f, on='game_id', how='left')
    H = lambda c: f['home_' + c]; A = lambda c: f['away_' + c]
    f['height_diff'] = H('height') - A('height')
    f['reb_mismatch'] = H('reb_margin') - A('reb_margin')
    f['oreb_mismatch'] = (H('oreb_rate') - A('dreb_rate')) - (A('oreb_rate') - H('dreb_rate'))
    f['ft_draw_mismatch'] = (H('fta_rate') + A('foul_rate')) - (A('fta_rate') + H('foul_rate'))
    f['interior_mismatch'] = H('paint_share') - A('paint_share')
    f['two_share_mismatch'] = H('two_share') - A('two_share')
    hc, ac = f.home_conference, f.away_conference
    hmaj, amaj = hc.isin(MAJOR), ac.isin(MAJOR)
    f['major_vs_nonmajor_signed'] = np.select([hmaj & ~amaj, amaj & ~hmaj], [1.0, -1.0], 0.0)
    f['one_major_mismatch'] = (hmaj & ~amaj) | (amaj & ~hmaj)
    maj_minus_other_h = np.where(f.major_vs_nonmajor_signed > 0, H('height') - A('height'), np.where(f.major_vs_nonmajor_signed < 0, A('height') - H('height'), 0.0))
    maj_minus_other_r = np.where(f.major_vs_nonmajor_signed > 0, H('reb_margin') - A('reb_margin'), np.where(f.major_vs_nonmajor_signed < 0, A('reb_margin') - H('reb_margin'), 0.0))
    f['major_x_height'] = f.major_vs_nonmajor_signed * maj_minus_other_h
    f['major_x_reb'] = f.major_vs_nonmajor_signed * maj_minus_other_r
    f['size_sum'] = H('height') + A('height')
    f['reb_sum'] = H('oreb_rate') + A('oreb_rate')
    f['fta_sum'] = H('fta_rate') + A('fta_rate') + H('foul_rate') + A('foul_rate')
    f['interior_sum'] = H('paint_share') + A('paint_share')
    return f, hcov

if __name__ == '__main__':
    f, hcov = build()
    f.to_parquet(OUT / 'phys_features.parquet', index=False)
    feats = ['height_diff', 'reb_mismatch', 'oreb_mismatch', 'ft_draw_mismatch', 'interior_mismatch', 'two_share_mismatch',
             'major_vs_nonmajor_signed', 'major_x_height', 'major_x_reb', 'size_sum', 'reb_sum', 'fta_sum', 'interior_sum']
    fin = f[f.final.astype(bool)]
    cov = {int(s): {c: round(float(d[c].notna().mean()), 3) for c in feats} | {'finals': int(len(d))} for s, d in fin.groupby('season')}
    rep = dict(height_minutes_cover_by_season={str(k): v for k, v in hcov.items()}, feature_coverage_finals=cov,
               one_major_mismatch_finals={int(s): int(d.one_major_mismatch.sum()) for s, d in fin.groupby('season')})
    (OUT / 'phys_features_coverage.json').write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))
