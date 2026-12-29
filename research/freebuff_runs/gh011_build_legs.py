#!/usr/bin/env python3
"""Build the historical NBA high-prob leg universe for GH-011 from read-only
data/odds_hist.db plus derived outcome/usage tables.

Output: gh011_work/gh011_hist_legs.parquet (one row per side YES/NO).
Read-only on all inputs; writes only under research/freebuff_runs/.
"""
import glob
import json
import os
import sqlite3
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'gh011_work')
ROOT = '/workspace/master-betting'
sys.path.insert(0, HERE)
from gh011_common import TEAM_FULL_TO_ABBR, norm_name, name_key  # noqa: E402


def american_implied(price):
    p = pd.to_numeric(price, errors='coerce')
    out = np.where(p > 0, 100.0 / (p + 100.0), -p / (-p + 100.0))
    out = np.where((p == 0) | p.isna() if hasattr(p, 'isna') else False, np.nan, out)
    return out


def load_pid_names():
    m = {}
    for f in glob.glob(os.path.join(ROOT, 'data/nba_factors/athletes/*.json')):
        try:
            d = json.load(open(f))
            pid = str(d['id'])
            name = d.get('displayName') or d.get('fullName')
            if name:
                m[pid] = name
        except Exception:
            pass
    return m


def main():
    os.makedirs(WORK, exist_ok=True)
    base = pd.read_parquet(os.path.join(HERE, 'fs_nba_base.parquet'))
    base_cols = ['gid', 'pid', 'date_et', 'season', 'market', 'stat', 'player', 'team', 'opp',
                 'line', 'actual', 'min_actual', 'mean_stat', 'min_mean', 'sd_stat', 'n_prior',
                 'starter_pf', 'p_pf36', 'arch_pf', 'posg_pf', 'home', 'rest_days', 'b2b']
    base_cols = [c for c in base_cols if c in base.columns]
    base = base[base_cols].copy()
    base['player_norm'] = base.player.map(norm_name)
    base['name_key'] = base.player.map(name_key)

    # Game map: date_et + home + away -> gid
    games = base[['gid', 'date_et', 'season', 'h', 'a']].drop_duplicates('gid') if 'h' in base.columns else None
    base_full = pd.read_parquet(os.path.join(HERE, 'fs_nba_base.parquet'),
                                columns=['gid', 'date_et', 'season', 'h', 'a'])
    games = base_full.drop_duplicates('gid').copy()
    games['h'] = games['h'].map(lambda x: x)
    game_key = {(r.date_et, r.h, r.a): r.gid for r in games.itertuples(index=False)}
    game_key2 = {(r.date_et, r.a, r.h): r.gid for r in games.itertuples(index=False)}
    gid_meta = games.set_index('gid')[['date_et', 'season']].to_dict('index')

    # Player-features with names and prior usage
    pf = pd.read_pickle(os.path.join(ROOT, 'data/nba_factors/player_features.pkl'))
    pid_names = load_pid_names()
    pf['player'] = pf.pid.map(pid_names)
    pf['player_norm'] = pf.player.map(norm_name)
    pf['name_key'] = pf.player.map(name_key)
    pf['stat_pts'] = pf['pts']
    pf['stat_reb'] = pf['reb']
    pf['stat_ast'] = pf['ast']
    pf['stat_tpm'] = pf['tpm']
    pf_small = pf[['gid', 'pid', 'team', 'player', 'player_norm', 'name_key', 'date', 'season',
                   'starter', 'min', 'pts', 'reb', 'ast', 'tpm', 'min_ewm10', 'star',
                   'n_prior', 'vacated_min', 'starter_now']].copy()
    pf_by_gid_name = {}
    for r in pf_small.itertuples(index=False):
        pf_by_gid_name[(r.gid, r.player_norm)] = r
    # Prior usage fallback by pid / name
    pf_sorted = pf_small.sort_values(['pid', 'date'])
    pid_prior = pf_sorted.groupby('pid')[['team', 'min_ewm10', 'star', 'starter', 'starter_now']].last()
    name_to_pid = {}
    for r in pf_small.drop_duplicates(['pid']).itertuples(index=False):
        if pd.notna(r.pid) and r.player_norm:
            name_to_pid[r.player_norm] = str(r.pid)
            name_to_pid.setdefault(r.name_key, str(r.pid))
    # also athletes map for players without any player_features row
    for pid, name in pid_names.items():
        nn = norm_name(name)
        name_to_pid.setdefault(nn, pid)
        name_to_pid.setdefault(name_key(name), pid)

    # fs_nba_base lookup by (gid, market, player_norm)
    base_idx = {}
    for r in base.itertuples(index=False):
        base_idx[(r.gid, r.market, r.player_norm)] = r

    # ---- odds_hist read-only ----
    con = sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro', uri=True)
    ev = pd.read_sql_query("select * from events where sport='basketball_nba'", con)
    pl = pd.read_sql_query("select * from prop_lines where sport='basketball_nba'", con)
    con.close()
    ev['commence_dt'] = pd.to_datetime(ev.commence_time, utc=True)
    ev['date_et'] = ev.commence_dt.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    ev['home_abbr'] = ev.home.map(TEAM_FULL_TO_ABBR)
    ev['away_abbr'] = ev.away.map(TEAM_FULL_TO_ABBR)
    ev['gid'] = [game_key.get((d, h, a)) or game_key2.get((d, h, a))
                 for d, h, a in zip(ev.date_et, ev.home_abbr, ev.away_abbr)]
    print('events', len(ev), 'mapped', ev.gid.notna().sum(), 'unmapped sample')
    print(ev[ev.gid.isna()][['date_et', 'home', 'away']].head().to_string())

    # assign gid to prop lines
    pl = pl.merge(ev[['event_id', 'commence_time', 'commence_dt', 'date_et', 'gid']],
                  on='event_id', how='left')
    # parse snapshot ts
    pl['snap_dt'] = pd.to_datetime(pl.snapshot_ts, utc=True)
    # keep only pregame snapshots
    pl = pl[pl.snap_dt <= pl.commence_dt].copy()
    pl['player_norm'] = pl.player.map(norm_name)
    # last snapshot per event-book-market-player (retain rows at max)
    mx = pl.groupby(['event_id', 'book', 'market', 'player_norm'])['snap_dt'].transform('max')
    last = pl[pl.snap_dt == mx].copy()
    # modal line per event-market-player across books' last snapshots
    line_counts = (last.groupby(['event_id', 'market', 'player_norm', 'line'])
                       .agg(n=('book', 'nunique')).reset_index()
                       .sort_values(['event_id', 'market', 'player_norm', 'n', 'line'],
                                    ascending=[True, True, True, False, True]))
    modal = line_counts.drop_duplicates(['event_id', 'market', 'player_norm'])[
        ['event_id', 'market', 'player_norm', 'line']]
    last = last.merge(modal, on=['event_id', 'market', 'player_norm', 'line'], how='inner')
    last['p_over_raw'] = american_implied(last.over_price)
    last['p_under_raw'] = american_implied(last.under_price)
    last = last[last.p_over_raw.between(0.01, 0.99) & last.p_under_raw.between(0.01, 0.99)].copy()
    last['vig_sum'] = last.p_over_raw + last.p_under_raw
    last['p_over_fair'] = last.p_over_raw / last.vig_sum
    last['vig'] = last.vig_sum - 1.0

    grp = last.groupby(['event_id', 'gid', 'date_et', 'market', 'player_norm', 'player', 'line'], as_index=False).agg(
        p_yes_fair=('p_over_fair', 'median'),
        ask_yes=('p_over_raw', 'min'),
        ask_no=('p_under_raw', 'min'),
        vig_med=('vig', 'median'),
        n_books=('book', 'nunique'),
        last_snap=('snap_dt', 'max'),
    )
    print('lines after book/modal filter', len(grp))
    grp = grp[grp.gid.notna()].copy()
    grp['season'] = grp.gid.map(lambda g: gid_meta.get(g, {}).get('season'))
    grp['p_no_fair'] = 1.0 - grp.p_yes_fair
    stat_map = {'player_points': 'pts', 'player_rebounds': 'reb', 'player_assists': 'ast',
                'player_threes': 'tpm'}
    grp['stat'] = grp.market.map(stat_map)

    # outcome/context join
    rows = []
    missing_n = 0
    played_n = 0
    dnp_n = 0
    for r in grp.itertuples(index=False):
        b = base_idx.get((r.gid, r.market, r.player_norm))
        if b is not None:
            actual = float(b.actual)
            min_act = float(b.min_actual)
            played = 1
            star = np.nan
            min_ewm10 = float(b.min_mean) if pd.notna(b.min_mean) else np.nan
            starter = float(b.starter_pf) if pd.notna(b.starter_pf) else np.nan
            pid = str(b.pid)
            team = b.team
            played_n += 1
        else:
            pfr = pf_by_gid_name.get((r.gid, r.player_norm))
            if pfr is None:
                # try name_key match within same gid
                cands = pf_small[(pf_small.gid == r.gid)]
                if len(cands):
                    ck = cands[cands.name_key == name_key(r.player)]
                    if len(ck):
                        pfr = ck.iloc[0]
            if pfr is not None:
                pd_row = pfr._asdict() if hasattr(pfr, '_asdict') else pfr.to_dict()
                stat_val = pd_row.get(r.stat)
                actual = float(stat_val) if pd.notna(stat_val) else 0.0
                min_val = pd_row.get('min')
                min_act = float(min_val) if pd.notna(min_val) else 0.0
                played = 1
                star = float(pd_row['star']) if pd.notna(pd_row.get('star')) else np.nan
                min_ewm10 = float(pd_row['min_ewm10']) if pd.notna(pd_row.get('min_ewm10')) else np.nan
                starter = float(pd_row['starter']) if pd.notna(pd_row.get('starter')) else np.nan
                pid = str(pd_row['pid'])
                team = pd_row.get('team')
                played_n += 1
            else:
                # DNP / unmatched: actual = 0 for player props with positive lines
                actual = 0.0
                min_act = 0.0
                played = 0
                dnp_n += 1
                pid = name_to_pid.get(r.player_norm) or name_to_pid.get(name_key(r.player))
                if pid is not None and pid in pid_prior.index:
                    pr = pid_prior.loc[pid]
                    star = float(pr.star) if pd.notna(pr.star) else np.nan
                    min_ewm10 = float(pr.min_ewm10) if pd.notna(pr.min_ewm10) else np.nan
                    starter = float(pr.starter_now) if pd.notna(pr.starter_now) else np.nan
                    team = pr.team if pd.notna(pr.team) else None
                else:
                    star = np.nan; min_ewm10 = np.nan; starter = np.nan
                    team = None
                    missing_n += 1
        hit_yes = int(actual > r.line)
        rows.append(dict(
            event_id=r.event_id, gid=r.gid, date_et=r.date_et, season=r.season,
            market=r.market, stat=r.stat, player=r.player, player_norm=r.player_norm,
            line=float(r.line), p_yes_fair=float(r.p_yes_fair), p_no_fair=float(r.p_no_fair),
            ask_yes=float(r.ask_yes), ask_no=float(r.ask_no), vig_med=float(r.vig_med),
            n_books=int(r.n_books), actual=actual, min_actual=min_act, played=int(played),
            pid=pid, team=team, star=star, min_ewm10=min_ewm10, starter=starter,
            hit_yes=hit_yes, bust_yes=1 - hit_yes, hit_no=1 - hit_yes, bust_no=hit_yes,
        ))
    legs = pd.DataFrame(rows)
    print(f'played={played_n} dnp={dnp_n} unmatched_no_usage={missing_n} total={len(legs)}')
    print('by season', legs.groupby('season').size().to_dict())
    print('played share by season', legs.groupby('season').played.mean().to_dict())

    # Side-level rows
    yes = legs.copy()
    yes['side'] = 'YES'
    yes['p_fair'] = yes.p_yes_fair
    yes['ask'] = yes.ask_yes
    yes['hit'] = yes.hit_yes
    yes['bust'] = yes.bust_yes
    no = legs.copy()
    no['side'] = 'NO'
    no['p_fair'] = no.p_no_fair
    no['ask'] = no.ask_no
    no['hit'] = no.hit_no
    no['bust'] = no.bust_no
    out = pd.concat([yes, no], ignore_index=True)
    out['pid'] = pd.to_numeric(out['pid'], errors='coerce')
    out['fee'] = np.ceil(7.0 * out.ask * (1.0 - out.ask)) / 100.0
    out['brier_ask'] = (out.ask - out.hit) ** 2
    out['roi_ask'] = np.where(out.hit == 1, (1.0 - out.ask - out.fee) / out.ask,
                              (-out.ask - out.fee) / out.ask)
    out.to_parquet(os.path.join(WORK, 'gh011_hist_legs.parquet'), index=False)
    print('saved hist legs', out.shape, 'high-prob (ask>=.8)', (out.ask >= 0.8).sum(),
          'high-prob (p_fair>=.8)', (out.p_fair >= 0.8).sum())
    print('played share high-prob ask>=.8', out.loc[out.ask >= 0.8, 'played'].mean())
    print(out.groupby(['side']).agg(n=('hit', 'size'), hit=('hit', 'mean'),
                                    ask=('ask', 'mean')).to_string())


if __name__ == '__main__':
    main()
