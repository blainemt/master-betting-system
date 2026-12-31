#!/usr/bin/env python3
"""GB200-029 R3 - build extended NFL live-state panel (read-only inputs, writes only in this work dir).

Starts from R2 panel_pbp.parquet (read-only) for core causal features, verifies the
merge against raw play-by-play, and adds R3 features:
  - pregame context from lake games (favorite/dog, ML prob, spread cover, rest, roof, total line)
  - pre-play play state from raw PBP (leader/opp territory, redzone, down/distance, 4th down, backed up)
  - score history: since_leader, last_score_td/fg/by_leader, q4_opp_scoreless, led_at_half
  - pace cushion: est remaining possessions from elapsed/drive pace, margin vs 7/8*est_poss
  - recent EPA: backward rolling mean EPA (last 8/12 offensive plays), leader perspective
Also writes the same pregame fields for the ESPN cross-source and holdout panels by ET
date + team abbreviations (never raw UTC slicing).
"""
import json, os, math
import numpy as np
import pandas as pd

ROOT = '/workspace/master-betting'
HERE = os.path.dirname(os.path.abspath(__file__))
R2 = f'{ROOT}/research/freebuff_runs/00_FBQ-GB200-029-R2_work'
PBP = f'{ROOT}/research/feature_mart/pbp/nfl_plays.parquet'
LAKE = f'{ROOT}/data/lake/sport=nfl/table=games/season=2026/part.parquet'


def ml_prob(ml):
    """American moneyline -> implied probability (raw, vig included)."""
    try:
        x = float(ml)
    except Exception:
        return np.nan
    if not np.isfinite(x):
        return np.nan
    if x < 0:
        return (-x) / (-x + 100.0)
    return 100.0 / (x + 100.0)


def pregame_frame():
    g = pd.read_parquet(LAKE).copy()
    home_fav = g['home_moneyline'] < g['away_moneyline']
    ph = g['home_moneyline'].map(ml_prob)
    pa = g['away_moneyline'].map(ml_prob)
    g['ml_prob_home'] = ph / (ph + pa)
    g['home_team'] = g['home_team'].astype(str)
    g['away_team'] = g['away_team'].astype(str)
    g['gameday'] = g['gameday'].astype(str)
    keep = ['game_id', 'gameday', 'week', 'home_team', 'away_team', 'spread_line', 'total_line',
            'div_game', 'home_rest', 'away_rest', 'roof', 'home_moneyline', 'away_moneyline',
            'ml_prob_home']
    return g[keep].copy()


def add_pregame(df, pg, key='game_id', home_col='home', away_col='away', date_col=None):
    """Attach pregame features. For pbp join on game_id; for ESPN join on (et_date, home, away)."""
    if key == 'game_id':
        out = df.merge(pg.drop(columns=['gameday', 'home_team', 'away_team', 'week', 'game_id']),
                       left_on='game_id', right_on='game_id', how='left') if False else df
        pg2 = pg.set_index('game_id')
        out = df.copy()
        cols = ['spread_line', 'total_line', 'div_game', 'home_rest', 'away_rest', 'roof',
                'home_moneyline', 'away_moneyline', 'ml_prob_home']
        for c in cols:
            out[c] = out[key].map(pg2[c])
    else:
        out = df.copy()
        alias = {'WSH': 'WAS', 'LAR': 'LA', 'JAC': 'JAX'}
        pg2 = pg.drop_duplicates(['gameday', 'home_team', 'away_team']).set_index(
            ['gameday', 'home_team', 'away_team'])
        hh = out[home_col].astype(str).replace(alias)
        aa = out[away_col].astype(str).replace(alias)
        idx = list(zip(out[date_col].astype(str), hh, aa))
        for c in ['spread_line', 'total_line', 'div_game', 'home_rest', 'away_rest', 'roof',
                  'home_moneyline', 'away_moneyline', 'ml_prob_home']:
            out[c] = pd.Series(idx, index=out.index).map(pg2[c])
    # derived
    out['spread_abs'] = out['spread_line'].abs()
    hm_ml = out['home_moneyline'].to_numpy(float)
    aw_ml = out['away_moneyline'].to_numpy(float)
    lih = out['leader_is_home'].astype(bool).to_numpy()
    have_ml = np.isfinite(hm_ml) & np.isfinite(aw_ml)
    home_fav = np.zeros(len(out), dtype=bool)
    home_fav[have_ml] = hm_ml[have_ml] < aw_ml[have_ml]
    lfav = np.where(have_ml, np.where(lih, home_fav, ~home_fav), np.nan)
    out['leader_is_fav'] = lfav
    out['leader_is_dog'] = np.where(have_ml, ~np.where(lih, home_fav, ~home_fav), np.nan)
    mlp = out['ml_prob_home'].to_numpy(float)
    out['leader_ml_prob'] = np.where(np.isfinite(mlp), np.where(lih, mlp, 1.0 - mlp), np.nan)
    out['covers_fav'] = (np.where(have_ml, np.where(lih, home_fav, ~home_fav), False).astype(bool) &
                         (out['margin'] > out['spread_abs']).to_numpy())
    out['div_game'] = out['div_game'].fillna(0).astype(int)
    lr = np.where(lih, out['home_rest'].to_numpy(float), out['away_rest'].to_numpy(float))
    orr = np.where(lih, out['away_rest'].to_numpy(float), out['home_rest'].to_numpy(float))
    out['leader_rest'] = lr
    out['opp_rest'] = orr
    out['rest_adv'] = (lr > orr)
    out['rest_ge3'] = ((lr - orr) >= 3)
    out['dome'] = out['roof'].isin(['dome', 'closed'])
    out['totline_le45'] = (out['total_line'] <= 45)
    out['totline_ge48'] = (out['total_line'] >= 48)
    out['over_total'] = (out['total'] >= out['total_line'])
    return out


def pbp_features():
    """Compute R3 pre-play features on raw PBP, keyed (game_id, play_id)."""
    raw = pd.read_parquet(PBP).copy()
    parts = raw['game_id'].str.split('_')
    raw['away_team'] = parts.str[2]
    raw['home_team'] = parts.str[3]
    raw = raw.sort_values(['game_id', 'play_id'], kind='mergesort').reset_index(drop=True)
    raw['sd'] = raw['score_differential'].astype(float)
    raw['sec'] = raw['game_seconds_remaining'].astype(float)
    raw['hm'] = np.where(raw['posteam'] == raw['home_team'], raw['sd'], -raw['sd'])
    raw['qtr_f'] = raw['qtr'].astype(float)

    out_rows = []
    for gid, g in raw.groupby('game_id', sort=False):
        g = g.reset_index(drop=True)
        n = len(g)
        sec = g['sec'].to_numpy(float)
        qtr = g['qtr_f'].to_numpy(float)
        hm = g['hm'].to_numpy(float)
        posteam = g['posteam'].to_numpy()
        home = g['home_team'].iloc[0]
        # leader at each row (NaN score rows dropped later)
        leader = np.where(hm > 0, home, np.where(hm < 0, g['away_team'].iloc[0], ''))
        margin = np.abs(hm)

        # scoring events from consecutive FINITE home_margin states (time-ordered).
        # STRICT CAUSALITY: event is keyed by play index b (the row whose observed score
        # already reflects the change); at state i only events with b <= i are known.
        ev_idx, ev_team, ev_sec, ev_pts, ev_qtr = [], [], [], [], []
        fin = np.flatnonzero(np.isfinite(hm) & np.isfinite(sec))
        for a, b in zip(fin[:-1], fin[1:]):
            d = hm[b] - hm[a]
            if d > 0.5:
                ev_idx.append(int(b)); ev_team.append(home); ev_pts.append(d)
                ev_sec.append(sec[b]); ev_qtr.append(qtr[b])
            elif d < -0.5:
                ev_idx.append(int(b)); ev_team.append(g['away_team'].iloc[0]); ev_pts.append(-d)
                ev_sec.append(sec[b]); ev_qtr.append(qtr[b])
        ev_idx = np.array(ev_idx, dtype=int) if ev_idx else np.array([], int)
        ev_team = np.array(ev_team, dtype=object)
        ev_sec = np.array(ev_sec, dtype=float) if ev_sec else np.array([], float)
        ev_pts = np.array(ev_pts, dtype=float) if ev_pts else np.array([], float)
        ev_qtr = np.array(ev_qtr, dtype=float) if ev_qtr else np.array([], float)
        # unmerged copies for strict R2-compat event features
        u_idx, u_team, u_sec, u_pts, u_qtr = ev_idx.copy(), ev_team.copy(), ev_sec.copy(), ev_pts.copy(), ev_qtr.copy()
        # merge a made extra point (1 pt) / 2-pt conversion (2 pts) into the preceding
        # same-team TD (>=6 pts within 60 game-seconds) so "last score was a TD" means
        # the scoring play, not the XP increment.
        if len(ev_idx):
            keep = []
            k = 0
            while k < len(ev_idx):
                if (k + 1 < len(ev_idx) and ev_team[k] == ev_team[k + 1]
                        and ev_pts[k] >= 6 and ev_pts[k + 1] in (1.0, 2.0)
                        and 0 <= (ev_sec[k] - ev_sec[k + 1]) <= 60 and ev_qtr[k] == ev_qtr[k + 1]):
                    e = [ev_idx[k], ev_team[k], ev_sec[k], ev_pts[k] + ev_pts[k + 1], ev_qtr[k]]
                    keep.append(e)
                    k += 2
                else:
                    keep.append([ev_idx[k], ev_team[k], ev_sec[k], ev_pts[k], ev_qtr[k]])
                    k += 1
            ev_idx = np.array([e[0] for e in keep], dtype=int)
            ev_team = np.array([e[1] for e in keep], dtype=object)
            ev_sec = np.array([e[2] for e in keep], dtype=float)
            ev_pts = np.array([e[3] for e in keep], dtype=float)
            ev_qtr = np.array([e[4] for e in keep], dtype=float)

        # strict causal interceptions: interception flag at play k is known only for k < i
        inter_flag = g['interception'].fillna(False).to_numpy(bool)
        post_arr = g['posteam'].to_numpy()

        # last score info, since_leader, q4 opponent scoreless (strictly causal)
        since_leader = np.full(n, 9999.0)
        last_td = np.zeros(n, dtype=bool)
        last_fg = np.zeros(n, dtype=bool)
        last_by_leader = np.zeros(n, dtype=bool)
        last_known = np.zeros(n, dtype=bool)
        q4_opp_scoreless = np.zeros(n, dtype=bool)
        since_opp_strict = np.full(n, 9999.0)
        run600_strict = np.zeros(n)
        opp_int180_strict = np.zeros(n, dtype=int)
        opp_int300_strict = np.zeros(n, dtype=int)
        for i in range(n):
            L = leader[i]
            if not L:
                continue
            mask = ev_idx <= i
            if mask.any():
                sel = np.flatnonzero(mask)
                k = sel[np.argmax(ev_idx[sel])]  # most recent event by play order
                last_known[i] = True
                last_td[i] = ev_pts[k] >= 6
                last_fg[i] = ev_pts[k] == 3
                last_by_leader[i] = ev_team[k] == L
                past_dt = sec[ev_idx[sel]] - sec[i]
                same_team = ev_team[sel] == L
                if same_team.any():
                    since_leader[i] = float(np.min(past_dt[same_team]))
            if qtr[i] >= 4:
                if mask.any():
                    opp_q4 = mask & (ev_qtr == 4) & (ev_team != L)
                    q4_opp_scoreless[i] = not opp_q4.any()
                else:
                    q4_opp_scoreless[i] = True
            # strict R2-compat features on unmerged score increments
            umask = u_idx <= i
            if umask.any():
                usel = np.flatnonzero(umask)
                pd_dt = sec[u_idx[usel]] - sec[i]
                same_t = u_team[usel] == L
                if (~same_t).any():
                    since_opp_strict[i] = float(np.min(pd_dt[~same_t]))
                win = (pd_dt >= 0) & (pd_dt <= 600)
                if win.any():
                    run600_strict[i] = float(np.sum(np.where(same_t[win], u_pts[usel][win],
                                                             -u_pts[usel][win])))
            # strictly earlier interceptions by the opponent
            if i > 0:
                prior = np.arange(0, i)
                prior = prior[inter_flag[prior]]
                for kk in prior:
                    tm = post_arr[kk]
                    if isinstance(tm, str) and tm != L:
                        dt = sec[kk] - sec[i]
                        if 0 <= dt <= 180:
                            opp_int180_strict[i] = 1
                        if 0 <= dt <= 300:
                            opp_int300_strict[i] = 1

        # led_at_half: only defined for states after halftime (qtr>=3)
        half_rows = np.flatnonzero((qtr == 2) & np.isfinite(hm))
        if len(half_rows):
            hm_half = hm[half_rows[-1]]
        else:
            q3_rows = np.flatnonzero((qtr >= 3) & np.isfinite(hm))
            hm_half = hm[q3_rows[0]] if len(q3_rows) else 0.0
        led_at_half = np.zeros(n, dtype=bool)
        if np.isfinite(hm_half) and hm_half != 0:
            for i in range(n):
                if qtr[i] >= 3 and np.isfinite(hm[i]) and hm[i] != 0:
                    led_at_half[i] = (hm_half > 0) == (hm[i] > 0)

        # pace: drives started from possession changes on offensive plays
        off_types = {'pass', 'run', 'punt', 'field_goal', 'qb_kneel', 'qb_spike'}
        pt = g['play_type'].to_numpy()
        drive_num = np.zeros(n, dtype=int)
        drive_start_sec = np.full(n, np.nan)
        cur_drive = 0
        prev_team = None
        start_sec = None
        for i in range(n):
            tm = posteam[i]
            if pt[i] in off_types and tm is not None and (isinstance(tm, str)) and tm != '':
                if tm != prev_team:
                    cur_drive += 1
                    start_sec = sec[i]
                    prev_team = tm
            drive_num[i] = cur_drive
            drive_start_sec[i] = start_sec if start_sec is not None else sec[i]
        elapsed = np.where(qtr <= 4, 3600.0 - sec, 3600.0 + (600.0 - np.minimum(sec, 600.0)))
        elapsed = np.maximum(elapsed, 1.0)
        avg_drive = elapsed / np.maximum(drive_num, 1)
        reg_clock = np.where(qtr <= 4, np.maximum(sec, 0.0), 0.0)
        est_poss = np.where(reg_clock > 0,
                            np.ceil(reg_clock / np.maximum(avg_drive, 90.0)), np.nan)
        cushion_ok = np.where(reg_clock > 0, margin >= 7.0 * est_poss, False)
        cushion_strict = np.where(reg_clock > 0, margin >= 8.0 * est_poss, False)

        # backward rolling EPA (home perspective), strictly previous offensive plays
        epa = g['epa'].to_numpy(float)
        epa_home = np.where(pt == 'pass', epa, np.where(pt == 'run', epa, np.nan))
        epa_home = np.where(posteam == home, epa_home, -epa_home)
        s = pd.Series(epa_home)
        roll8 = s.shift(1).rolling(8, min_periods=3).mean().to_numpy()
        roll12 = s.shift(1).rolling(12, min_periods=4).mean().to_numpy()
        sgn = np.sign(hm)
        leader_epa8 = roll8 * np.where(sgn == 0, np.nan, sgn)
        leader_epa12 = roll12 * np.where(sgn == 0, np.nan, sgn)

        # pre-play play state
        down = g['down'].to_numpy(float)
        ytg = g['ydstogo'].to_numpy(float)
        yl = g['yardline_100'].to_numpy(float)
        post_valid = np.array([isinstance(x, str) and x != '' for x in posteam])
        has_ball = post_valid & (posteam == leader)
        opp_ball = post_valid & (posteam != leader) & (leader != '')
        leader_opp_terr = has_ball & np.isfinite(yl) & (yl <= 40)
        leader_redzone = has_ball & np.isfinite(yl) & (yl <= 20)
        leader_first = has_ball & (down == 1)
        leader_3rd_long = has_ball & (down >= 3) & (ytg >= 7)
        opp_fourth = opp_ball & (down == 4)
        opp_long = opp_ball & (down >= 3) & (ytg >= 7)
        opp_backed = opp_ball & np.isfinite(yl) & (yl >= 80)
        opp_redzone = opp_ball & np.isfinite(yl) & (yl <= 20)
        opp_first = opp_ball & (down == 1)

        out_rows.append(pd.DataFrame(dict(
            game_id=gid, play_id=g['play_id'].to_numpy(),
            since_leader=since_leader, last_score_td=last_td, last_score_fg=last_fg,
            last_score_by_leader=last_by_leader, last_score_known=last_known,
            q4_opp_scoreless=q4_opp_scoreless, led_at_half=led_at_half,
            since_opp_strict=since_opp_strict, run600_strict=run600_strict,
            opp_int180_strict=opp_int180_strict, opp_int300_strict=opp_int300_strict,
            cushion_ok=cushion_ok, cushion_strict=cushion_strict,
            est_poss_left=est_poss, avg_drive_sec=avg_drive, drive_num=drive_num,
            leader_epa8=leader_epa8, leader_epa12=leader_epa12,
            leader_opp_terr=leader_opp_terr, leader_redzone=leader_redzone,
            leader_first=leader_first, leader_3rd_long=leader_3rd_long,
            opp_fourth=opp_fourth, opp_long=opp_long, opp_backed=opp_backed,
            opp_redzone=opp_redzone, opp_first=opp_first,
        )))
    return pd.concat(out_rows, ignore_index=True)


def main():
    panel = pd.read_parquet(f'{R2}/panel_pbp.parquet').copy()
    pg = pregame_frame()
    feat = pbp_features()
    print('panel', panel.shape, 'feat', feat.shape)
    panel = panel.merge(feat, on=['game_id', 'play_id'], how='left', validate='one_to_one')
    assert len(panel) == 29711
    panel = add_pregame(panel, pg, key='game_id')
    # sanity checks
    assert panel['y'].isin([0, 1]).all()
    assert panel['et_date'].notna().all()
    print('games', panel.game_id.nunique(), 'states', len(panel))
    print('pregame matched:', panel['spread_line'].notna().mean().round(4))
    print('feature non-null:', {c: round(float(panel[c].notna().mean()), 3) for c in
          ['leader_epa8', 'est_poss_left', 'leader_is_fav', 'since_leader', 'last_score_known']})
    print('feature true rate:', {c: round(float(panel[c].astype(float).mean()), 3) for c in
          ['cushion_ok', 'cushion_strict', 'led_at_half', 'opp_fourth', 'opp_long', 'leader_redzone']})
    panel.to_parquet(f'{HERE}/panel_pbp_r3.parquet', index=False)

    # ESPN cross-source + holdout panels: attach pregame features via ET date + teams
    for name, fn in [('espn_disc', f'{R2}/panel_espn_disc.parquet'),
                     ('espn_holdout', f'{R2}/panel_espn_holdout.parquet')]:
        e = pd.read_parquet(fn).copy()
        e = add_pregame(e, pg, key='teams', home_col='home_abbr', away_col='away_abbr',
                        date_col='et_date')
        if name == 'espn_disc':
            print('espn_disc pregame matched:', e['spread_line'].notna().mean().round(4))
        else:
            print('espn_holdout pregame matched:', e['spread_line'].notna().mean().round(4))
        e.to_parquet(f'{HERE}/panel_{name}_r3.parquet', index=False)

    with open(f'{HERE}/results/r3_build_summary.json', 'w') as f:
        json.dump(dict(panel_rows=int(len(panel)), games=int(panel.game_id.nunique()),
                       discovery_games=int(panel[panel.fold.isin([1, 2])].game_id.nunique()),
                       confirmation_games=int(panel[panel.fold == 3].game_id.nunique()),
                       pregame_matched=float(panel['spread_line'].notna().mean())), f, indent=1)


if __name__ == '__main__':
    main()
