#!/usr/bin/env python3
"""GB200-029 R2 - build NFL live-state panels (read-only inputs, writes only in this work dir).

Panel A (primary): research/feature_mart/pbp/nfl_plays.parquet -> pre-play states with
  play-by-play history features (leader possession, wire-to-wire, time since opponent
  score, scoring run, opponent interception, model wp). ET slate date = pbp game_date
  (verified == lake gameday for 230/230 games; never raw UTC [:10] slicing).
Panel B (official holdout + cross-source): inputs/live_states_preholdout.jsonl (discovery
  dates) + research/live_game/capture/2026-12-28.jsonl (official holdout), ET date always
  converted from start_utc via America/New_York.
"""
import json, os, glob, math
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ET = ZoneInfo('America/New_York')
ROOT = '/workspace/master-betting'
HERE = os.path.dirname(os.path.abspath(__file__))
PBP = f'{ROOT}/research/feature_mart/pbp/nfl_plays.parquet'
LAKE = f'{ROOT}/data/lake/sport=nfl/table=games/season=2026/part.parquet'
LIVE_IN = f'{ROOT}/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
CAP = f'{ROOT}/research/live_game/capture'
HOLDOUT_START = '2026-12-28'


def parse_ts(s):
    return datetime.fromisoformat(str(s).replace('Z', '+00:00'))


def et_date(start_utc):
    return parse_ts(start_utc).astimezone(ET).strftime('%Y-%m-%d')


def period_axes(qtr, sec):
    qtr = np.asarray(qtr, dtype=float)
    sec = np.asarray(sec, dtype=float)
    pclock = np.where(qtr <= 4, np.maximum(0.0, sec - 900.0 * (4.0 - qtr)), np.maximum(0.0, sec))
    reg_clock = np.where(qtr <= 4, sec, 0.0)
    rem_half = np.where(qtr <= 2, np.maximum(0.0, sec - 1800.0), 0.0)
    return pclock, reg_clock, rem_half


def build_pbp():
    pb = pd.read_parquet(PBP)
    lg = pd.read_parquet(LAKE)
    lg = lg.set_index('game_id')
    # parse game_id -> away/home (season_week_AWAY_HOME)
    parts = pb['game_id'].str.split('_')
    pb['away_team'] = parts.str[2]
    pb['home_team'] = parts.str[3]

    pb = pb[pb['score_differential'].notna() & pb['posteam'].notna() & pb['qtr'].notna()]
    pb = pb.sort_values(['game_id', 'play_id'], kind='mergesort')
    # dedupe identical states within a game (same clock + score)
    pb['sd'] = pb['score_differential'].astype(float)
    pb['sec'] = pb['game_seconds_remaining'].astype(float)
    pb['home_margin'] = np.where(pb['posteam'] == pb['home_team'], pb['sd'], -pb['sd'])
    pb = pb.drop_duplicates(['game_id', 'qtr', 'sec', 'home_margin'], keep='first')

    rows = []
    for gid, g in pb.groupby('game_id', sort=False):
        away, home = g['away_team'].iloc[0], g['home_team'].iloc[0]
        if gid not in lg.index:
            continue
        rec = lg.loc[gid]
        if isinstance(rec, pd.DataFrame):
            rec = rec.iloc[0]
        hs, as_ = int(rec['home_score']), int(rec['away_score'])
        winner = home if hs > as_ else away
        hm = g['home_margin'].to_numpy(float)
        sec = g['sec'].to_numpy(float)
        qtr = g['qtr'].to_numpy(float)
        posteam = g['posteam'].to_numpy()
        sd = g['sd'].to_numpy(float)
        n = len(g)
        # subject side = current leader
        leader = np.where(sd > 0, posteam, np.where(sd < 0, g['defteam'].to_numpy(), ''))
        margin = np.abs(sd)
        # history is relative to the CURRENT leader side at each row
        abs_margin = np.abs(hm)
        cummin_home = np.minimum.accumulate(hm)
        cummin_away = np.minimum.accumulate(-hm)
        never_trained = np.where(hm >= 0, cummin_home >= 0, cummin_away >= 0)
        abs_peak = np.maximum.accumulate(abs_margin)
        lead_fallen = abs_peak - abs_margin
        # lead changes: sign of home margin, ties forward-fill previous leader sign
        s = np.sign(hm)
        ff = s.copy()
        cur = 0.0
        for i in range(n):
            if ff[i] != 0:
                cur = ff[i]
            else:
                ff[i] = cur
        flips = np.zeros(n, dtype=int)
        c = 0
        for i in range(1, n):
            if ff[i] != 0 and ff[i - 1] != 0 and ff[i] != ff[i - 1]:
                c += 1
            flips[i] = c
        # seconds since last tie
        tie_idx = np.where(hm == 0)[0]
        secs_since_tie = np.full(n, 9999.0)
        if len(tie_idx):
            last = -1
            for i in range(n):
                if hm[i] == 0:
                    last = i
                if last >= 0:
                    secs_since_tie[i] = sec[last] - sec[i]
        # scoring events from consecutive home_margin deltas
        ev_team, ev_sec, ev_pts, ev_int = [], [], [], []
        interception = g['interception'].fillna(False).to_numpy(bool)
        for i in range(1, n):
            d = hm[i] - hm[i - 1]
            if d > 0.5:
                ev_team.append(home); ev_pts.append(d); ev_sec.append(sec[i])
            elif d < -0.5:
                ev_team.append(away); ev_pts.append(-d); ev_sec.append(sec[i])
            if interception[i]:
                ev_int.append((posteam[i], sec[i]))
        ev_team = np.array(ev_team, dtype=object)
        ev_sec = np.array(ev_sec, dtype=float) if ev_sec else np.array([], dtype=float)
        ev_pts = np.array(ev_pts, dtype=float) if ev_pts else np.array([], dtype=float)
        since_opp = np.full(n, 9999.0)
        run600 = np.zeros(n)
        opp_int180 = np.zeros(n, dtype=int)
        opp_int300 = np.zeros(n, dtype=int)
        # lead age: seconds since the current sign run began (a tie breaks the run)
        last_diff = np.zeros(n, dtype=int)
        cd = 0
        for i in range(n):
            if i > 0 and s[i] != s[i - 1]:
                cd = i - 1
            last_diff[i] = cd
        lead_age = sec[last_diff] - sec

        def recent_delta(horizon):
            out = np.full(n, np.nan)
            for i in range(n):
                ref = None
                for j in range(i - 1, -1, -1):
                    if sec[j] >= sec[i] + horizon:
                        ref = hm[j]
                        break
                if ref is None:
                    ref = hm[0]
                sgn = 1.0 if hm[i] > 0 else (-1.0 if hm[i] < 0 else 0.0)
                if sgn != 0:
                    out[i] = sgn * (hm[i] - ref)
            return out

        recent180 = recent_delta(180)
        recent300 = recent_delta(300)
        for i in range(n):
            L = leader[i]
            if L:
                best = 9999.0
                for k in range(len(ev_team)):
                    if ev_sec[k] >= sec[i] and ev_team[k] != L:
                        best = min(best, ev_sec[k] - sec[i])
                since_opp[i] = best
                run = 0.0
                for k in range(len(ev_team)):
                    if sec[i] <= ev_sec[k] <= sec[i] + 600:
                        run += ev_pts[k] if ev_team[k] == L else -ev_pts[k]
                run600[i] = run
                for (t, s_) in ev_int:
                    if s_ >= sec[i] and t != L:
                        if s_ - sec[i] <= 180:
                            opp_int180[i] = 1
                        if s_ - sec[i] <= 300:
                            opp_int300[i] = 1
        wp = g['wp'].to_numpy(float)
        leader_wp = np.where(posteam == leader, wp, 1.0 - wp)
        leader_wp = np.where(np.isfinite(wp), leader_wp, np.nan)
        pclock, reg_clock, rem_half = period_axes(qtr, sec)
        y = (leader == winner).astype(int)
        pts = np.abs(np.diff(hm, prepend=hm[:1]))
        total = np.cumsum(pts)
        # leader never trailed excludes rows where leader empty (sd==0 already dropped)
        rows.append(pd.DataFrame(dict(
            game_id=gid, week=int(g['week'].iloc[0]), et_date=str(g['game_date'].iloc[0]),
            play_id=g['play_id'].to_numpy(), qtr=qtr, sec=sec, period_clock=pclock,
            reg_clock=reg_clock, rem_half=rem_half, margin=margin,
            home_margin=hm, leader=leader, leader_is_home=(hm > 0),
            leader_has_ball=(posteam == leader), leader_wp=leader_wp,
            never_trained=never_trained, lead_fallen=lead_fallen, lead_changes=flips,
            secs_since_tie=secs_since_tie, since_opp=since_opp, run600=run600,
            opp_int180=opp_int180, opp_int300=opp_int300, lead_age=lead_age, y=y,
            recent_delta_180=recent180, recent_delta_300=recent300,
            total=total, home=home, away=away, final_home=hs, final_away=as_,
        )))
    df = pd.concat(rows, ignore_index=True)
    df = df[df['margin'] > 0].copy()
    # period>=1 sanity, regulation+OT
    df = df[df['qtr'] >= 1]
    df['poss_rem120'] = np.ceil(np.where(df['reg_clock'] > 0, df['reg_clock'], df['sec']) / 120.0)
    df['poss_rem150'] = np.ceil(np.where(df['reg_clock'] > 0, df['reg_clock'], df['sec']) / 150.0)
    df['fold'] = np.where(df['week'] <= 6, 1, np.where(df['week'] <= 12, 2, 3))
    return df


def load_espn_states():
    """Return (discovery_df, holdout_df) with the same core feature names as the pbp panel."""
    finals, raw = {}, []

    def add(path, src):
        with open(path) as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                if d.get('league') != 'nfl':
                    continue
                e = str(d['event_id'])
                if d.get('is_final'):
                    hs, aw = d.get('home_score'), d.get('away_score')
                    if hs is not None and aw is not None and hs != aw:
                        finals[e] = (int(hs), int(aw))
                    continue
                if d.get('status') != 'in' or d.get('period') is None:
                    continue
                hs, aw = d.get('home_score'), d.get('away_score')
                if hs is None or aw is None or d.get('sec_remaining') is None:
                    continue
                r = dict(d); r['src'] = src
                raw.append(r)

    add(LIVE_IN, 'preholdout')
    for fn in sorted(glob.glob(f'{CAP}/2026-12-2[89].jsonl')):
        add(fn, os.path.basename(fn))

    seen, ded = set(), []
    for r in sorted(raw, key=lambda x: (str(x['event_id']), x['fetched_at'])):
        e = str(r['event_id'])
        key = (e, int(r['period']), float(r['sec_remaining']),
               int(r['home_score']), int(r['away_score']))
        if key in seen:
            continue
        seen.add(key)
        r['event_id'] = e
        r['et_date'] = et_date(r['start_utc'])
        ded.append(r)

    out = []
    for r in ded:
        e, ed = r['event_id'], r['et_date']
        per, sec = int(r['period']), float(r['sec_remaining'])
        mh = int(r['home_score']) - int(r['away_score'])
        if e not in finals:
            continue
        fh, fa = finals[e]
        if mh > 0:
            lead, y = 'home', (1 if fh > fa else 0)
        elif mh < 0:
            lead, y = 'away', (0 if fh > fa else 1)
        else:
            lead, y = '', -1
        pclock, reg_clock, rem_half = period_axes([per], [sec])
        out.append(dict(event_id=e, et_date=ed, fetched_at=r['fetched_at'], period=per,
                        sec=sec, period_clock=float(pclock[0]), reg_clock=float(reg_clock[0]),
                        rem_half=float(rem_half[0]), margin=abs(mh),
                        total=int(r['home_score']) + int(r['away_score']),
                        leader_is_home=(lead == 'home'), y=y, tie=(mh == 0),
                        espn_wp_home=(None if r.get('espn_wp_home') is None else float(r['espn_wp_home'])),
                        home_abbr=r.get('home_abbr') or '', away_abbr=r.get('away_abbr') or '',
                        src=r['src'], is_holdout=1 if ed >= HOLDOUT_START else 0))
    df = pd.DataFrame(out)
    # history features per event (ordered by fetched_at)
    feats = []
    for e, g in df.sort_values('fetched_at').groupby('event_id', sort=False):
        g = g.copy()
        hm = np.where(g['leader_is_home'].to_numpy(bool), g['margin'].to_numpy(float),
                      -g['margin'].to_numpy(float))
        sec = g['sec'].to_numpy(float)
        n = len(g)
        abs_margin = np.abs(hm)
        never_trained = np.where(hm >= 0,
                                 np.minimum.accumulate(hm) >= 0,
                                 np.minimum.accumulate(-hm) >= 0)
        lead_fallen = np.maximum.accumulate(abs_margin) - abs_margin
        s = np.sign(hm); ff = s.copy(); cur = 0.0
        for i in range(n):
            if ff[i] != 0:
                cur = ff[i]
            else:
                ff[i] = cur
        flips = np.zeros(n, dtype=int); c = 0
        for i in range(1, n):
            if ff[i] != 0 and ff[i - 1] != 0 and ff[i] != ff[i - 1]:
                c += 1
            flips[i] = c
        tie_idx = np.where(hm == 0)[0]
        sst = np.full(n, 9999.0)
        if len(tie_idx):
            last = -1
            for i in range(n):
                if hm[i] == 0:
                    last = i
                if last >= 0:
                    sst[i] = sec[last] - sec[i]
        ev_team, ev_sec, ev_pts = [], [], []
        for i in range(1, n):
            d = hm[i] - hm[i - 1]
            if abs(d) >= 1:
                ev_team.append('home' if d > 0 else 'away'); ev_pts.append(abs(d)); ev_sec.append(sec[i])
        ev_team = np.array(ev_team, dtype=object)
        ev_sec = np.array(ev_sec, dtype=float) if ev_sec else np.array([], float)
        ev_pts = np.array(ev_pts, dtype=float) if ev_pts else np.array([], float)
        since_opp = np.full(n, 9999.0); run600 = np.zeros(n)
        last_diff = np.zeros(n, dtype=int); cd = 0
        for i in range(n):
            if i > 0 and s[i] != s[i - 1]:
                cd = i - 1
            last_diff[i] = cd
        lead_age = sec[last_diff] - sec
        lead_side = np.where(hm > 0, 'home', np.where(hm < 0, 'away', 'tie'))
        for i in range(n):
            L = lead_side[i]
            if L == 'tie':
                continue
            best = 9999.0
            for k in range(len(ev_team)):
                if ev_sec[k] >= sec[i] and ev_team[k] != L:
                    best = min(best, ev_sec[k] - sec[i])
            since_opp[i] = best
            run = 0.0
            for k in range(len(ev_team)):
                if sec[i] <= ev_sec[k] <= sec[i] + 600:
                    run += ev_pts[k] if ev_team[k] == L else -ev_pts[k]
            run600[i] = run
        g['never_trained'] = never_trained
        g['lead_fallen'] = lead_fallen
        g['lead_changes'] = flips
        g['secs_since_tie'] = sst
        g['since_opp'] = since_opp
        g['run600'] = run600
        g['lead_age'] = lead_age
        g['opp_int180'] = -1       # not observable in the snapshot capture
        g['opp_int300'] = -1
        g['leader_has_ball'] = False  # not observable in the snapshot capture
        g['leader_wp'] = np.nan      # nflfastR wp not available; espn leader wp kept separately
        g['espn_leader_wp'] = np.where(g['leader_is_home'].to_numpy(bool),
                                       g['espn_wp_home'].fillna(np.nan),
                                       1.0 - g['espn_wp_home'].fillna(np.nan))
        g['poss_rem120'] = np.ceil(np.where(g['reg_clock'] > 0, g['reg_clock'], g['sec']) / 120.0)
        g['poss_rem150'] = np.ceil(np.where(g['reg_clock'] > 0, g['reg_clock'], g['sec']) / 150.0)
        feats.append(g)
    df = pd.concat(feats, ignore_index=True)
    df = df[df['margin'] > 0].copy()   # tied states excluded from analysis (kept for history above)
    df['game_id'] = df['event_id']
    df['week'] = 0
    disc = df[df['is_holdout'] == 0].copy()
    hold = df[df['is_holdout'] == 1].copy()
    return disc, hold


def main():
    pbp = build_pbp()
    pbp.to_parquet(f'{HERE}/panel_pbp.parquet', index=False)
    print('pbp states', len(pbp), 'games', pbp.game_id.nunique(),
          'dates', pbp.et_date.nunique(), 'weeks', sorted(pbp.week.unique()))
    print('  discovery wk1-12 games', pbp[pbp.fold == 1].game_id.nunique(),
          'states', int((pbp.fold == 1).sum()))
    print('  confirm   wk13-16 games', pbp[pbp.fold == 3].game_id.nunique(),
          'states', int((pbp.fold == 3).sum()))
    disc, hold = load_espn_states()
    disc.to_parquet(f'{HERE}/panel_espn_disc.parquet', index=False)
    hold.to_parquet(f'{HERE}/panel_espn_holdout.parquet', index=False)
    print('espn disc states', len(disc), 'events', disc.event_id.nunique(),
          'dates', sorted(disc.et_date.unique()))
    print('espn holdout states', len(hold), 'events', hold.event_id.nunique(),
          'dates', sorted(hold.et_date.unique()))


if __name__ == '__main__':
    main()
