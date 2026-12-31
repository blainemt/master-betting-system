#!/usr/bin/env python3
"""GB200-029 R3 - independent 2025-season PBP validation of R3 frozen rules and R2 25 rules.

Uses nflfastR PBP 2025 (REG+POST, 285 games) with PRE-PLAY score_differential and
strictly causal play-order features (same definitions as R3 2026 panel).
Read-only inputs; writes only inside this work dir.
"""
import json, math, os
import numpy as np
import pandas as pd
from scipy.stats import beta

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = '/workspace/master-betting'
OUT = os.path.join(HERE, 'results')
import sys
sys.path.insert(0, HERE)
from r3_scan_discovery import evaluate, apply_spec  # noqa
from r3_redteam_r2 import parse_r2_rule, apply_r2  # noqa: E402

PBP25 = f'{ROOT}/research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet'
LAKE25 = f'{ROOT}/data/lake/sport=nfl/table=games/season=2025/part.parquet'


def ml_prob(ml):
    try:
        x = float(ml)
    except Exception:
        return np.nan
    if not np.isfinite(x):
        return np.nan
    return (-x) / (-x + 100.0) if x < 0 else 100.0 / (x + 100.0)


def build_panel():
    d = pd.read_parquet(PBP25)
    lg = pd.read_parquet(LAKE25)
    lg['gameday'] = lg['gameday'].astype(str)
    lg['home_team'] = lg['home_team'].astype(str)
    lg['away_team'] = lg['away_team'].astype(str)
    finals = lg.set_index('game_id')[['home_score', 'away_score']].to_dict('index')
    meta = lg.set_index('game_id')[['gameday', 'week']].to_dict('index')
    pre = {gid: dict(spread_line=r['spread_line'], total_line=r['total_line'],
                     div_game=r['div_game'], home_rest=r['home_rest'],
                     away_rest=r['away_rest'], roof=r['roof'],
                     home_moneyline=r['home_moneyline'], away_moneyline=r['away_moneyline'])
           for gid, r in lg.set_index('game_id').iterrows()}

    d = d[d['qtr'].notna() & d['game_seconds_remaining'].notna() &
          d['score_differential'].notna() & d['posteam'].notna()].copy()
    d['qtr'] = d['qtr'].astype(float)
    d = d[d['qtr'].between(1, 5)].copy()
    d['game_id'] = d['game_id'].astype(str)
    d['home_team'] = d['home_team'].astype(str)
    d['away_team'] = d['away_team'].astype(str)
    d = d.sort_values(['game_id', 'play_id'], kind='mergesort').reset_index(drop=True)
    d['sd'] = d['score_differential'].astype(float)
    d['sec'] = d['game_seconds_remaining'].astype(float)
    d['hm'] = np.where(d['posteam'] == d['home_team'], d['sd'], -d['sd'])
    d = d.drop_duplicates(['game_id', 'qtr', 'sec', 'hm'], keep='first').copy()

    frames = []
    for gid, g in d.groupby('game_id', sort=False):
        g = g.reset_index(drop=True)
        fin = finals.get(gid)
        if not fin:
            continue
        fh, fa = int(fin['home_score']), int(fin['away_score'])
        if fh == fa:
            continue
        n = len(g)
        sec = g['sec'].to_numpy(float)
        qtr = g['qtr'].to_numpy(float)
        hm = g['hm'].to_numpy(float)
        posteam = g['posteam'].to_numpy()
        home = g['home_team'].iloc[0]
        away = g['away_team'].iloc[0]
        leader = np.where(hm > 0, home, np.where(hm < 0, away, ''))
        margin = np.abs(hm)
        # events from consecutive finite hm rows
        ev_idx, ev_team, ev_sec, ev_pts, ev_qtr = [], [], [], [], []
        fin_idx = np.flatnonzero(np.isfinite(hm) & np.isfinite(sec))
        for a, b in zip(fin_idx[:-1], fin_idx[1:]):
            delta = hm[b] - hm[a]
            if delta > 0.5:
                ev_idx.append(int(b)); ev_team.append(home); ev_pts.append(delta); ev_sec.append(sec[b]); ev_qtr.append(qtr[b])
            elif delta < -0.5:
                ev_idx.append(int(b)); ev_team.append(away); ev_pts.append(-delta); ev_sec.append(sec[b]); ev_qtr.append(qtr[b])
        ev_idx = np.array(ev_idx, int) if ev_idx else np.array([], int)
        ev_team = np.array(ev_team, dtype=object)
        ev_sec = np.array(ev_sec, float) if ev_sec else np.array([], float)
        ev_pts = np.array(ev_pts, float) if ev_pts else np.array([], float)
        ev_qtr = np.array(ev_qtr, float) if ev_qtr else np.array([], float)
        u_idx, u_team, u_sec, u_pts, u_qtr = ev_idx.copy(), ev_team.copy(), ev_sec.copy(), ev_pts.copy(), ev_qtr.copy()
        # merge XP / 2pt into preceding same-team TD (same rule as 2026 R3 build)
        if len(ev_idx):
            keep = []
            k = 0
            while k < len(ev_idx):
                if (k + 1 < len(ev_idx) and ev_team[k] == ev_team[k + 1]
                        and ev_pts[k] >= 6 and ev_pts[k + 1] in (1.0, 2.0)
                        and 0 <= (ev_sec[k] - ev_sec[k + 1]) <= 60 and ev_qtr[k] == ev_qtr[k + 1]):
                    keep.append([ev_idx[k], ev_team[k], ev_sec[k], ev_pts[k] + ev_pts[k + 1], ev_qtr[k]])
                    k += 2
                else:
                    keep.append([ev_idx[k], ev_team[k], ev_sec[k], ev_pts[k], ev_qtr[k]])
                    k += 1
            ev_idx = np.array([e[0] for e in keep], int)
            ev_team = np.array([e[1] for e in keep], dtype=object)
            ev_sec = np.array([e[2] for e in keep], float)
            ev_pts = np.array([e[3] for e in keep], float)
            ev_qtr = np.array([e[4] for e in keep], float)

        # core history features
        abs_margin = np.abs(hm)
        cummin_h = np.minimum.accumulate(hm)
        cummin_a = np.minimum.accumulate(-hm)
        never_trained = np.where(hm >= 0, cummin_h >= 0, cummin_a >= 0)
        lead_fallen = np.maximum.accumulate(abs_margin) - abs_margin
        s = np.sign(hm)
        ff = s.copy(); cur = 0.0
        for i in range(n):
            if ff[i] != 0:
                cur = ff[i]
            else:
                ff[i] = cur
        flips = np.zeros(n, int); c = 0
        for i in range(1, n):
            if ff[i] != 0 and ff[i - 1] != 0 and ff[i] != ff[i - 1]:
                c += 1
            flips[i] = c
        secs_since_tie = np.full(n, 9999.0)
        last = -1
        for i in range(n):
            if hm[i] == 0:
                last = i
            if last >= 0:
                secs_since_tie[i] = sec[last] - sec[i]
        last_diff = np.zeros(n, int); cd = 0
        for i in range(n):
            if i > 0 and s[i] != s[i - 1]:
                cd = i - 1
            last_diff[i] = cd
        lead_age = sec[last_diff] - sec
        # half leader
        half_rows = np.flatnonzero((qtr == 2) & np.isfinite(hm))
        if len(half_rows):
            hm_half = hm[half_rows[-1]]
        else:
            q3 = np.flatnonzero((qtr >= 3) & np.isfinite(hm))
            hm_half = hm[q3[0]] if len(q3) else 0.0
        led_at_half = np.zeros(n, bool)
        if np.isfinite(hm_half) and hm_half != 0:
            for i in range(n):
                if qtr[i] >= 3 and np.isfinite(hm[i]) and hm[i] != 0:
                    led_at_half[i] = (hm_half > 0) == (hm[i] > 0)

        # strict causal event features
        since_leader = np.full(n, 9999.0)
        last_td = np.zeros(n, bool); last_fg = np.zeros(n, bool)
        last_by_leader = np.zeros(n, bool); last_known = np.zeros(n, bool)
        q4_opp_scoreless = np.zeros(n, bool)
        since_opp_strict = np.full(n, 9999.0); run600_strict = np.zeros(n)
        inter_flag = g['interception'].fillna(False).to_numpy(bool) if 'interception' in g.columns else np.zeros(n, bool)
        post_arr = g['posteam'].to_numpy()
        for i in range(n):
            L = leader[i]
            if not L:
                continue
            mask = ev_idx <= i
            if mask.any():
                sel = np.flatnonzero(mask)
                k = sel[np.argmax(ev_idx[sel])]
                last_known[i] = True
                last_td[i] = ev_pts[k] >= 6
                last_fg[i] = ev_pts[k] == 3
                last_by_leader[i] = ev_team[k] == L
                past_dt = sec[ev_idx[sel]] - sec[i]
                same_team = ev_team[sel] == L
                if same_team.any():
                    since_leader[i] = float(np.min(past_dt[same_team]))
            if qtr[i] >= 4:
                q4_opp_scoreless[i] = (not (mask & (ev_qtr == 4) & (ev_team != L)).any()) if mask.any() else True
            umask = u_idx <= i
            if umask.any():
                usel = np.flatnonzero(umask)
                pd_dt = sec[u_idx[usel]] - sec[i]
                same_t = u_team[usel] == L
                if (~same_t).any():
                    since_opp_strict[i] = float(np.min(pd_dt[~same_t]))
                win = (pd_dt >= 0) & (pd_dt <= 600)
                if win.any():
                    run600_strict[i] = float(np.sum(np.where(same_t[win], u_pts[usel][win], -u_pts[usel][win])))

        # play position
        post_valid = np.array([isinstance(x, str) and x != '' for x in posteam])
        has_ball = post_valid & (posteam == leader)
        opp_ball = post_valid & (posteam != leader) & (leader != '')
        down = g['down'].to_numpy(float) if 'down' in g.columns else np.full(n, np.nan)
        ytg = g['ydstogo'].to_numpy(float) if 'ydstogo' in g.columns else np.full(n, np.nan)
        yl = g['yardline_100'].to_numpy(float) if 'yardline_100' in g.columns else np.full(n, np.nan)
        leader_opp_terr = has_ball & np.isfinite(yl) & (yl <= 40)
        leader_redzone = has_ball & np.isfinite(yl) & (yl <= 20)
        leader_first = has_ball & (down == 1)
        leader_3rd_long = has_ball & (down >= 3) & (ytg >= 7)
        opp_fourth = opp_ball & (down == 4)
        opp_long = opp_ball & (down >= 3) & (ytg >= 7)
        opp_backed = opp_ball & np.isfinite(yl) & (yl >= 80)
        opp_redzone = opp_ball & np.isfinite(yl) & (yl <= 20)
        opp_first = opp_ball & (down == 1)

        # pace cushion
        off_types = {'pass', 'run', 'punt', 'field_goal', 'qb_kneel', 'qb_spike'}
        pt = g['play_type'].to_numpy()
        drive_num = np.zeros(n, int)
        cur_drive = 0; prev_team = None
        for i in range(n):
            tm = posteam[i]
            if pt[i] in off_types and isinstance(tm, str) and tm != '' and tm != prev_team:
                cur_drive += 1; prev_team = tm
            drive_num[i] = cur_drive
        elapsed = np.where(qtr <= 4, 3600.0 - np.clip(sec, 0, 3600),
                           3600.0 + (600.0 - np.minimum(sec, 600.0)))
        elapsed = np.maximum(elapsed, 1.0)
        avg_drive = elapsed / np.maximum(drive_num, 1)
        reg_clock = np.where(qtr <= 4, np.maximum(sec, 0.0), 0.0)
        pclock = np.where(qtr <= 4, np.maximum(0.0, sec - 900.0 * (4 - qtr)), np.maximum(0.0, sec))
        rem_half = np.where(qtr <= 2, np.maximum(0.0, sec - 1800.0), 0.0)
        est_poss = np.where(reg_clock > 0, np.ceil(reg_clock / np.maximum(avg_drive, 90.0)), np.nan)
        cushion_ok = np.where(reg_clock > 0, margin >= 7.0 * est_poss, False)
        cushion_strict = np.where(reg_clock > 0, margin >= 8.0 * est_poss, False)

        # rolling EPA backward
        epa = g['epa'].to_numpy(float) if 'epa' in g.columns else np.full(n, np.nan)
        epa_home = np.where((pt == 'pass') | (pt == 'run'), epa, np.nan)
        epa_home = np.where(posteam == home, epa_home, -epa_home)
        ss = pd.Series(epa_home)
        roll8 = ss.shift(1).rolling(8, min_periods=3).mean().to_numpy()
        roll12 = ss.shift(1).rolling(12, min_periods=4).mean().to_numpy()
        sgn = np.sign(hm)
        leader_epa8 = roll8 * np.where(sgn == 0, np.nan, sgn)
        leader_epa12 = roll12 * np.where(sgn == 0, np.nan, sgn)

        total = (g['posteam_score'].to_numpy(float) + g['defteam_score'].to_numpy(float)) \
            if 'posteam_score' in g.columns and 'defteam_score' in g.columns else np.full(n, np.nan)
        # outcome
        winner_home = fh > fa
        y = np.where(hm > 0, int(winner_home), np.where(hm < 0, int(not winner_home), -1))
        frames.append(pd.DataFrame(dict(
            game_id=gid, et_date=meta.get(gid, {}).get('gameday', str(g['game_date'].iloc[0])),
            week=int(meta.get(gid, {}).get('week', 0) or 0),
            season_type=g['season_type'].iloc[0] if 'season_type' in g.columns else 'REG',
            play_id=g['play_id'].to_numpy(), qtr=qtr, sec=sec, period_clock=pclock,
            reg_clock=reg_clock, rem_half=rem_half, margin=margin, leader=leader,
            leader_is_home=(hm > 0), leader_has_ball=has_ball,
            never_trained=never_trained, lead_fallen=lead_fallen, lead_changes=flips,
            secs_since_tie=secs_since_tie, lead_age=lead_age, y=y, total=total,
            since_leader=since_leader, last_score_td=last_td, last_score_fg=last_fg,
            last_score_by_leader=last_by_leader, last_score_known=last_known,
            q4_opp_scoreless=q4_opp_scoreless, led_at_half=led_at_half,
            since_opp_strict=since_opp_strict, run600_strict=run600_strict,
            leader_opp_terr=leader_opp_terr, leader_redzone=leader_redzone,
            leader_first=leader_first, leader_3rd_long=leader_3rd_long,
            opp_fourth=opp_fourth, opp_long=opp_long, opp_backed=opp_backed,
            opp_redzone=opp_redzone, opp_first=opp_first,
            cushion_ok=cushion_ok, cushion_strict=cushion_strict,
            leader_epa8=leader_epa8, leader_epa12=leader_epa12,
            home=home, away=away, final_home=fh, final_away=fa,
        )))
    val = pd.concat(frames, ignore_index=True)
    val = val[val['margin'] > 0].copy()
    val['since_opp'] = val['since_opp_strict']
    val['poss_rem120'] = np.ceil(np.where(val['reg_clock'] > 0, val['reg_clock'], val['sec']) / 120.0)
    val['poss_rem150'] = np.ceil(np.where(val['reg_clock'] > 0, val['reg_clock'], val['sec']) / 150.0)

    # pregame context from lake 2025
    pre_df = pd.DataFrame.from_dict(pre, orient='index')
    pre_df.index.name = 'game_id'
    val = val.merge(pre_df, left_on='game_id', right_index=True, how='left')
    # away side rest depends on leader side
    ph = val['home_moneyline'].map(ml_prob)
    pa = val['away_moneyline'].map(ml_prob)
    val['ml_prob_home'] = ph / (ph + pa)
    val['spread_abs'] = val['spread_line'].abs()
    hm_ml = val['home_moneyline'].to_numpy(float)
    aw_ml = val['away_moneyline'].to_numpy(float)
    lih = val['leader_is_home'].astype(bool).to_numpy()
    have_ml = np.isfinite(hm_ml) & np.isfinite(aw_ml)
    home_fav = np.zeros(len(val), bool)
    home_fav[have_ml] = hm_ml[have_ml] < aw_ml[have_ml]
    val['leader_is_fav'] = np.where(have_ml, np.where(lih, home_fav, ~home_fav), np.nan)
    val['leader_is_dog'] = np.where(have_ml, ~np.where(lih, home_fav, ~home_fav), np.nan)
    mlp = val['ml_prob_home'].to_numpy(float)
    val['leader_ml_prob'] = np.where(np.isfinite(mlp), np.where(lih, mlp, 1.0 - mlp), np.nan)
    val['covers_fav'] = (np.where(have_ml, np.where(lih, home_fav, ~home_fav), False).astype(bool) &
                         (val['margin'] > val['spread_abs']).to_numpy())
    val['div_game'] = val['div_game'].fillna(0).astype(int)
    lr = np.where(lih, val['home_rest'].to_numpy(float), val['away_rest'].to_numpy(float))
    orr = np.where(lih, val['away_rest'].to_numpy(float), val['home_rest'].to_numpy(float))
    val['rest_adv'] = lr > orr
    val['rest_ge3'] = (lr - orr) >= 3
    val['dome'] = val['roof'].isin(['dome', 'closed'])
    val['totline_le45'] = val['total_line'] <= 45
    val['totline_ge48'] = val['total_line'] >= 48
    val['over_total'] = val['total'] >= val['total_line']
    return val


def eval_rule_mask(mask, df):
    idx = np.flatnonzero(mask)
    n = len(idx)
    if n == 0:
        return dict(n=0, hits=0, hit=None, games=0, game_hits=0, game_hit=None, dates=0,
                    loss_games=[], losses=0, segments={})
    y = df['y'].to_numpy()[idx]
    hits = int(y.sum())
    gids = df['game_id'].to_numpy()[idx]
    first = {}
    for pos, g in enumerate(gids):
        if g not in first:
            first[g] = pos
    fpos = np.array(sorted(first.values()))
    gi = idx[fpos]
    gy = y[fpos]
    dates = len(np.unique(df['et_date'].to_numpy()[gi]))
    out = dict(n=n, hits=hits, hit=round(hits / n, 6), games=len(fpos),
               game_hits=int(gy.sum()), game_hit=round(float(gy.mean()), 6), dates=dates,
               losses=int((gy == 0).sum()))
    lg = []
    for pos in fpos:
        if y[pos] == 0:
            row = df.iloc[idx[pos]]
            lg.append(dict(game_id=str(row['game_id']), date=str(row['et_date']),
                           period=int(row['qtr']), sec=float(row['sec']),
                           margin=float(row['margin']),
                           final=f"{int(row['final_away'])}-{int(row['final_home'])}"))
    out['loss_games'] = lg[:10]
    # segment stats
    seg = {}
    st = df['season_type'].to_numpy() if 'season_type' in df.columns else None
    if st is not None:
        for sv in sorted(set(st[gi])):
            fm = idx[st[idx] == sv]
            fg = gi[st[gi] == sv]
            yy = df['y'].to_numpy()
            if len(fm):
                seg[sv] = dict(n=int(len(fm)), games=int(len(fg)),
                               hit=round(float(yy[fm].mean()), 6),
                               game_hit=(round(float(yy[fg].mean()), 6) if len(fg) else None))
    out['segments'] = seg
    return out


def main():
    val = build_panel()
    print('2025 validation panel:', val.shape, 'games', val.game_id.nunique(),
          'dates', val.et_date.nunique(), 'states', len(val))
    print('segments:', val.groupby('season_type')['game_id'].nunique().to_dict())
    val.to_parquet(f'{HERE}/panel_2025_val.parquet', index=False)

    # ---- R3 frozen rules
    frozen = json.load(open(f'{OUT}/r3_frozen_rules.json'))
    scored = json.load(open(f'{OUT}/r3_frozen_scored.json'))
    scored_map = {r['rule']: r for r in scored}
    r3_val = []
    for item in frozen:
        spec = item['spec']
        sp = dict(family=spec['family'], scope=spec['scope'],
                  conds=tuple(tuple(c) for c in spec['conds']),
                  subject=spec.get('subject', 'leader'), rule=spec['rule'])
        m = apply_spec(sp, val)
        res = eval_rule_mask(m, val)
        row = scored_map[spec['rule']]
        kind = spec['kind']
        bar = 0.80
        seg_ok = True
        for sv, sd in res['segments'].items():
            if sd['games'] >= 5 and (sd['hit'] < bar or (sd['game_hit'] is not None and sd['game_hit'] < bar)):
                seg_ok = False
        pbp_pass = bool(res['games'] >= 20 and res['hit'] is not None and res['hit'] >= bar
                        and res['game_hit'] is not None and res['game_hit'] >= bar and seg_ok)
        old_verdict = row['verdict']
        reason = row['verdict_reason']
        if kind == 'negctrl':
            verdict = 'INCONCLUSIVE'
            reason = 'negative control (diagnostic, never confirmable)'
        elif not pbp_pass:
            verdict = 'NOT CONFIRMED'
            reason = (reason + f" | NOT CONFIRMED: independent 2025-season PBP failed bar: "
                      f"state {res['hit']} game {res['game_hit']} games {res['games']} "
                      f"loss_games {res['losses']}")
        else:
            verdict = old_verdict
            reason = reason + f" | independent 2025-season PBP replicated (state {res['hit']}, game {res['game_hit']}, games {res['games']}, losses {res['losses']})"
        r3_val.append(dict(rule=spec['rule'], kind=kind, family=spec['family'],
                           old_verdict=old_verdict, verdict=verdict, reason=reason,
                           pbp2025=res, pbp_pass=pbp_pass))
        print(f"R3 {verdict:20s} {spec['rule']:58s} pbp n={res['n']} hit={res['hit']} g={res['games']} gh={res['game_hit']} pass={pbp_pass}")

    # ---- R2 25 rules (strict causal features)
    r2f = json.load(open(f'{ROOT}/research/freebuff_runs/00_FBQ-GB200-029-R2_work/results/r2_frozen_rules.json'))
    r2_val = []
    for item in r2f:
        rule = item['rule']
        spec = parse_r2_rule(rule)
        m = apply_r2(spec, val)
        res = eval_rule_mask(m, val)
        seg_ok = True
        for sv, sd in res['segments'].items():
            if sd['games'] >= 5 and (sd['hit'] < 0.80 or (sd['game_hit'] is not None and sd['game_hit'] < 0.80)):
                seg_ok = False
        pbp_pass = bool(res['games'] >= 20 and res['hit'] is not None and res['hit'] >= 0.80
                        and res['game_hit'] is not None and res['game_hit'] >= 0.80 and seg_ok)
        verdict = ('CONFIRMED (2025 PBP replicated)' if pbp_pass
                   else 'NOT CONFIRMED (2025 PBP validation failed)')
        r2_val.append(dict(rule=rule, family=item['family'], pbp2025=res,
                           pbp_pass=pbp_pass, verdict=verdict))
        print(f"R2 {verdict:38s} {rule:58s} pbp n={res['n']} hit={res['hit']} g={res['games']} gh={res['game_hit']} pass={pbp_pass}")

    out = dict(panel=dict(rows=int(len(val)), games=int(val.game_id.nunique()),
                          dates=int(val.et_date.nunique()),
                          segments=val.groupby('season_type')['game_id'].nunique().to_dict()),
               r3_rules=r3_val, r2_rules=r2_val)
    with open(f'{OUT}/r3_validation_2025.json', 'w') as f:
        json.dump(out, f, indent=1, default=str)


if __name__ == '__main__':
    main()
