#!/usr/bin/env python3
"""Assemble high-probability historical and forward leg tables with official
NBA injury-report hazard features for GH-011.

Outputs:
  gh011_work/gh011_hist_hp_legs.parquet
  gh011_work/gh011_forward_legs.parquet
"""
import glob
import json
import os
import sys
from datetime import datetime

import numpy as np
import pandas as pd
from scipy.stats import norm, poisson

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, 'gh011_work')
ROOT = '/workspace/master-betting'
sys.path.insert(0, HERE)
from gh011_common import (TEAM_FULL_TO_ABBR, norm_name, norm_abbr, ET)  # noqa: E402

HP = 0.80


def poisson_lambda(m_main, q):
    m = np.asarray(m_main, dtype=int)
    q = np.clip(np.asarray(q, dtype=float), 1e-6, 1 - 1e-6)
    lo = np.full(len(q), 0.001)
    hi = np.full(len(q), 60.0)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        sf = poisson.sf(m - 1, mid)
        take_hi = sf >= q
        hi = np.where(take_hi, mid, hi)
        lo = np.where(take_hi, lo, mid)
    return 0.5 * (lo + hi)


def load_pid_names():
    m = {}
    for f in glob.glob(os.path.join(ROOT, 'data/nba_factors/athletes/*.json')):
        try:
            d = json.load(open(f))
            m[str(d['id'])] = d.get('displayName') or d.get('fullName')
        except Exception:
            pass
    return m


def build_prior_stat_table():
    """Strictly-prior mean/sd of stat per pid, keyed by pid+date+stat."""
    pf = pd.read_pickle(os.path.join(ROOT, 'data/nba_factors/player_features.pkl'))
    out = {}
    stat_cols = {'player_points': 'pts', 'player_rebounds': 'reb',
                 'player_assists': 'ast', 'player_threes': 'tpm'}
    pf = pf.sort_values(['pid', 'date'])
    for pid, g in pf.groupby('pid', sort=False):
        g = g.sort_values('date')
        dates = g['date'].values
        for market, col in stat_cols.items():
            vals = g[col].astype(float)
            m = vals.shift(1).rolling(30, min_periods=3).mean().values
            s = vals.shift(1).rolling(30, min_periods=3).std(ddof=1).values
            out[(str(pid), market)] = (dates, m, s)
    return out


def prior_stats_for(pid, market, date_str, prior_tbl):
    try:
        pid_key = str(int(float(pid)))
    except Exception:
        pid_key = str(pid)
    rec = prior_tbl.get((pid_key, market))
    if rec is None:
        return np.nan, np.nan
    dates, m, s = rec
    idx = np.where(dates < date_str)[0]
    if not len(idx):
        return np.nan, np.nan
    i = idx[-1]
    return float(m[i]) if np.isfinite(m[i]) else np.nan, float(s[i]) if np.isfinite(s[i]) else np.nan


def build_team_code_to_name():
    s = pd.read_parquet(os.path.join(WORK, 'gh011_injury_snapshots.parquet'), columns=['team'])
    official_names = set(s.team.dropna().unique())
    code_to_name = {}
    for nm in official_names:
        code = TEAM_FULL_TO_ABBR.get(nm)
        if code:
            code_to_name.setdefault(code, nm)
    return code_to_name


def build_player_team_lookup():
    """Map normalized player name -> official team full name."""
    lookup = {}
    # snapshots (all seasons; latest date wins)
    s = pd.read_parquet(os.path.join(WORK, 'gh011_injury_snapshots.parquet'),
                        columns=['game_date', 'player', 'team'])
    s['player_norm'] = s['player'].map(norm_name)
    s = s[s.team.notna() & (s.team != '')].sort_values('game_date')
    for p, g in s.groupby('player_norm'):
        lookup[p] = g.team.iloc[-1]
    # rosters Dec 2026
    for f in sorted(glob.glob(os.path.join(ROOT, 'data/raw/nba_v2/rosters/*/*.json'))):
        try:
            d = json.load(open(f))
            team = (d.get('team') or {}).get('displayName')
            if not team:
                continue
            for a in d.get('athletes', []):
                nm = norm_name(a.get('displayName') or a.get('fullName'))
                if nm:
                    lookup.setdefault(nm, team)
        except Exception:
            pass
    # historical player_features latest team
    pf = pd.read_pickle(os.path.join(ROOT, 'data/nba_factors/player_features.pkl'))
    pid_names = load_pid_names()
    code_to_name = build_team_code_to_name()
    pf = pf.sort_values('date')
    last_team = pf.groupby('pid')['team'].last().to_dict()
    for pid, code in last_team.items():
        nm = norm_name(pid_names.get(str(pid)))
        if nm and nm not in lookup:
            lookup[nm] = code_to_name.get(code, '')
    return lookup


def prepare_hazard(path_player, path_team):
    ph = pd.read_parquet(os.path.join(WORK, path_player))
    tl = pd.read_parquet(os.path.join(WORK, path_team))
    return ph, tl


def join_hazard(df, ph, tl, player_team_lookup, date_col='date'):
    df = df.copy()
    df['game_date'] = df[date_col].astype(str).str.slice(0, 10)
    df['player_norm'] = df['entity'].map(norm_name)
    if 'team_name' not in df.columns:
        df['team_name'] = df['player_norm'].map(player_team_lookup).fillna('')
    else:
        df['team_name'] = df['team_name'].fillna(df['player_norm'].map(player_team_lookup)).fillna('')
    # exact player-game feature join
    key = ['game_date', 'player_norm']
    cols = [c for c in ph.columns if c not in ('team_name', 'tip_utc')]
    df = df.merge(ph[cols], on=key, how='left')
    # defaults for players never listed
    df['status_at_freeze'] = df['status_at_freeze'].fillna('Not Listed')
    df['status_pre_tip'] = df['status_pre_tip'].fillna('Not Listed')
    fill0 = ['status_freeze_eq_pretip', 'any_change_after_freeze', 'n_changes_after_freeze',
             'late_out_after_freeze', 'late_to_out_final', 'late_out_from_q', 'late_out_from_d',
             'late_out_new', 'late_out_from_avail', 'late_upgrade_after_freeze',
             'late_qd_after_freeze', 'no_change_before_freeze']
    for c in fill0:
        df[c] = df[c].fillna(0).astype(int)
    df['hours_since_last_change_at_freeze'] = df['hours_since_last_change_at_freeze'].fillna(72.0)
    df['last_change_type_before_freeze'] = df['last_change_type_before_freeze'].fillna('none')
    df['first_out_min_before_tip'] = df['first_out_min_before_tip'].fillna(np.nan)
    # team load
    if 'team_name' in df.columns:
        tl2 = tl.copy()
        df = df.merge(tl2, on=['game_date', 'team_name'], how='left')
        for c in ['team_n_players', 'team_n_out_freeze', 'team_n_q_freeze', 'team_n_d_freeze',
                  'team_n_p_freeze', 'team_n_a_freeze', 'team_n_listed_freeze',
                  'team_n_late_out', 'team_n_late_out_q', 'team_n_late_upgrade',
                  'team_n_any_change']:
            if c in df.columns:
                df[c] = df[c].fillna(0)
    return df


def add_static_and_derived(df):
    df = df.copy()
    st = df['status_at_freeze'].astype(str)
    df['st_out_freeze'] = (st == 'Out').astype(int)
    df['st_q_freeze'] = (st == 'Questionable').astype(int)
    df['st_d_freeze'] = (st == 'Doubtful').astype(int)
    df['st_p_freeze'] = (st == 'Probable').astype(int)
    df['st_a_freeze'] = (st == 'Available').astype(int)
    df['st_nl_freeze'] = (st == 'Not Listed').astype(int)
    df['static_restricted'] = st.isin(['Out', 'Doubtful', 'Questionable']).astype(int)
    df['gtd_freeze'] = st.isin(['Questionable', 'Doubtful']).astype(int)
    df['is_yes'] = (df['side'].astype(str).str.upper() == 'YES').astype(int)
    df['log_hours_since_change'] = np.log1p(df['hours_since_last_change_at_freeze'].clip(0, 72))
    df['late_out_q_or_d'] = ((df['late_out_from_q'] == 1) | (df['late_out_from_d'] == 1)).astype(int)
    # team load normalized indicators
    df['team_has_late_out'] = (df['team_n_late_out'] > 0).astype(int)
    df['team_restricted_freeze'] = df['team_n_out_freeze'] + df['team_n_d_freeze'] + df['team_n_q_freeze']
    df['fee'] = np.ceil(7.0 * df['ask'] * (1.0 - df['ask'])) / 100.0
    m = df['market'].astype(str).str.lower()
    df['market_cat'] = np.select(
        [m.isin(['pts', 'points', 'player_points']),
         m.isin(['reb', 'rebounds', 'player_rebounds']),
         m.isin(['ast', 'assists', 'player_assists']),
         m.isin(['tpm', 'threes', 'player_threes'])],
        ['points', 'rebounds', 'assists', 'threes'], default='other')
    return df


def main():
    ph, tl = prepare_hazard('gh011_player_hazard.parquet', 'gh011_team_load.parquet')
    player_team_lookup = build_player_team_lookup()
    code_to_name = build_team_code_to_name()

    # ---- Historical played legs from fs_parlay_legs ----
    p = pd.read_parquet(os.path.join(HERE, 'fs_parlay_legs.parquet'),
                        columns=['sport', 'season', 'date', 'gid', 'entity', 'player_key',
                                 'market', 'side', 'line', 'alt_dist', 'ask', 'fair', 'hit',
                                 'price_source'])
    p = p[p.sport.eq('NBA')].copy()
    p = p[p.price_source.isin(['consensus_main', 'translated_main_fair'])]
    p = p[p.ask.notna() & p.hit.notna()]
    p['actual'] = np.nan
    p['played'] = 1
    p['team_name'] = ''
    p['source'] = 'played_parlay'
    hp_played = p[p.ask >= HP].copy()
    hp_played['player_norm'] = hp_played['entity'].map(norm_name)
    print('played high-prob legs', len(hp_played), 'of', len(p))
    # team + usage for played legs from fs_nba_base and player_features
    b = pd.read_parquet(os.path.join(HERE, 'fs_nba_base.parquet'),
                        columns=['gid', 'market', 'player', 'team', 'pid', 'starter_pf',
                                 'p_pf36', 'mean_stat', 'min_mean', 'n_prior'])
    b['player_norm'] = b['player'].map(norm_name)
    bm = b['market'].astype(str).str.lower()
    b['market_key'] = np.select(
        [bm.isin(['player_points', 'pts', 'points']),
         bm.isin(['player_rebounds', 'reb', 'rebounds']),
         bm.isin(['player_assists', 'ast', 'assists']),
         bm.isin(['player_threes', 'tpm', 'threes'])],
        ['points', 'rebounds', 'assists', 'threes'], default='other')
    b = b.drop_duplicates(['gid', 'market_key', 'player_norm'])
    hp_played['market_key'] = np.select(
        [hp_played.market.astype(str).str.lower().isin(['pts', 'points']),
         hp_played.market.astype(str).str.lower().isin(['reb', 'rebounds']),
         hp_played.market.astype(str).str.lower().isin(['ast', 'assists']),
         hp_played.market.astype(str).str.lower().isin(['tpm', 'threes'])],
        ['points', 'rebounds', 'assists', 'threes'], default='other')
    bmap = b.set_index(['gid', 'market_key', 'player_norm'])['team'].to_dict()
    hp_played['team_code'] = [bmap.get((g, m, n)) for g, m, n in
                              zip(hp_played.gid, hp_played.market_key, hp_played.player_norm)]
    binfo = b.rename(columns={'team': 'team_code_b', 'starter_pf': 'usage_starter',
                              'p_pf36': 'usage_p_pf36', 'mean_stat': 'usage_mean_stat',
                              'min_mean': 'usage_min_mean', 'n_prior': 'usage_n_prior'})
    binfo['market_key'] = b['market_key'].values if len(binfo) == len(b) else binfo['market']
    # rebuild binfo from b directly to keep market_key
    binfo = b.rename(columns={'team': 'team_code_b', 'starter_pf': 'usage_starter',
                              'p_pf36': 'usage_p_pf36', 'mean_stat': 'usage_mean_stat',
                              'min_mean': 'usage_min_mean', 'n_prior': 'usage_n_prior'})
    hp_played = hp_played.merge(binfo[['gid', 'market_key', 'player_norm', 'pid', 'team_code_b',
                                       'usage_starter', 'usage_p_pf36', 'usage_mean_stat',
                                       'usage_min_mean', 'usage_n_prior']],
                                on=['gid', 'market_key', 'player_norm'], how='left')
    hp_played['team_code'] = hp_played['team_code'].fillna(hp_played['team_code_b'])
    pf_all = pd.read_pickle(os.path.join(ROOT, 'data/nba_factors/player_features.pkl'))
    pf_use = pf_all[['gid', 'pid', 'star', 'min_ewm10', 'starter']].drop_duplicates(['gid', 'pid'])
    pf_use = pf_use.rename(columns={'star': 'usage_star', 'min_ewm10': 'usage_min_ewm10',
                                    'starter': 'usage_starter_pf'})
    hp_played = hp_played.merge(pf_use, on=['gid', 'pid'], how='left')
    hp_played['usage_star'] = hp_played['usage_star']
    hp_played['usage_min_ewm10'] = hp_played['usage_min_ewm10'].fillna(hp_played['usage_min_mean'])
    hp_played['usage_starter'] = hp_played['usage_starter'].fillna(hp_played['usage_starter_pf'])
    hp_played['pid'] = hp_played['pid'].astype(str)
    hp_played['team_name'] = hp_played.team_code.map(code_to_name).fillna(
        hp_played.player_norm.map(player_team_lookup)).fillna('')

    # ---- Historical DNP legs from odds_hist main lines, with translated alt legs ----
    leg = pd.read_parquet(os.path.join(WORK, 'gh011_hist_legs.parquet'))
    dnp_yes = leg[(leg.played == 0) & (leg.side == 'YES')].copy()
    print('DNP main lines', len(dnp_yes))
    prior_tbl = build_prior_stat_table()
    dnp_rows = []
    for r in dnp_yes.itertuples(index=False):
        mean_s, sd_s = prior_stats_for(r.pid, r.market, r.date_et, prior_tbl)
        p0 = float(r.p_fair)
        line = float(r.line)
        z0 = norm.ppf(np.clip(p0, 1e-4, 1 - 1e-4))
        # Main line YES/NO
        base_rec = dict(season=r.season, date=r.date_et, gid=r.gid, entity=r.player,
                        player_key=r.player_norm, market=r.market, actual=0.0, played=0,
                        team_code=r.team, team_name='', pid=str(r.pid),
                        usage_star=r.star, usage_min_ewm10=r.min_ewm10,
                        usage_starter=r.starter, usage_p_pf36=np.nan,
                        usage_mean_stat=mean_s, usage_min_mean=np.nan, usage_n_prior=np.nan)
        dnp_rows.append(dict(**base_rec, side='YES', line=line, alt_dist=0.0,
                             ask=float(r.ask_yes), fair=float(r.p_yes_fair), hit=0,
                             price_source='dnp_main_book', source='dnp_main'))
        dnp_rows.append(dict(**base_rec, side='NO', line=line, alt_dist=0.0,
                             ask=float(r.ask_no), fair=float(r.p_no_fair), hit=1,
                             price_source='dnp_main_book', source='dnp_main'))
        if not (np.isfinite(mean_s) and np.isfinite(sd_s) and sd_s > 0):
            continue
        sd_safe = float(sd_s)
        mu_norm = line + 0.5 + z0 * sd_safe
        lam = poisson_lambda([np.ceil(line)], [p0])[0] if r.stat == 'tpm' else np.nan
        for side, cs, sign in [('YES', range(1, 7), -1), ('NO', range(1, 9), 1)]:
            for c in cs:
                if side == 'YES':
                    alt_line = line - c
                    if alt_line < 0.5:
                        continue
                    p_norm = 1.0 - norm.cdf((alt_line + 0.5 - mu_norm) / sd_safe)
                    m_alt = int(np.ceil(alt_line))
                    p_pois = poisson.sf(m_alt - 1, lam if np.isfinite(lam) else 1.0)
                    p_imp = p_pois if r.stat == 'tpm' else p_norm
                    hit = 0  # actual = 0, over positive line loses
                else:
                    alt_line = line + c
                    p_norm = norm.cdf((alt_line + 0.5 - mu_norm) / sd_safe)
                    fl = int(np.floor(alt_line))
                    p_pois = 1.0 - poisson.sf(fl, lam if np.isfinite(lam) else 1.0)
                    p_imp = p_pois if r.stat == 'tpm' else p_norm
                    hit = 1  # under wins when actual = 0
                p_imp = float(np.clip(p_imp, 1e-6, 1 - 1e-6))
                dnp_rows.append(dict(**base_rec, side=side, line=float(alt_line),
                                     alt_dist=float(c), ask=p_imp, fair=p_imp, hit=hit,
                                     price_source='dnp_translated_alt', source='dnp_alt'))
    dnp_df = pd.DataFrame(dnp_rows)
    dnp_df['team_name'] = dnp_df.team_code.map(code_to_name).fillna(
        dnp_df.player_key.map(player_team_lookup)).fillna('')
    dnp_hp = dnp_df[dnp_df.ask >= HP].copy()
    print('DNP high-prob legs', len(dnp_hp), 'from rows', len(dnp_df))

    hist = pd.concat([hp_played, dnp_hp[hp_played.columns.intersection(dnp_hp.columns)]],
                     ignore_index=True) if True else hp_played
    # ensure columns aligned
    for c in hp_played.columns:
        if c not in hist.columns:
            hist[c] = np.nan
    hist = hist[[c for c in hp_played.columns]]
    hist = join_hazard(hist, ph, tl, player_team_lookup, date_col='date')
    hist = add_static_and_derived(hist)
    hist['high_prob'] = 1
    # actual for played as extra
    hist.to_parquet(os.path.join(WORK, 'gh011_hist_hp_legs.parquet'), index=False)
    print('saved hist hp legs', hist.shape)
    print(hist.groupby(['season', 'side']).agg(n=('hit', 'size'), hit=('hit', 'mean'),
                                                ask=('ask', 'mean')).to_string())
    print('hazard rates hist', hist.groupby('season')[['late_to_out_final', 'late_upgrade_after_freeze',
                                                       'st_q_freeze', 'st_out_freeze']].mean().to_string())
    print('bust rate by late_to_out_final', hist.groupby(['side', 'late_to_out_final']).hit.agg(['size', 'mean']).to_string())

    # ---- Forward legs (NBA real Kalshi asks) ----
    f = pd.read_parquet(os.path.join(HERE, 'fs_parlay_forward_legs.parquet'))
    f = f[f.sport.eq('NBA')].copy()
    f = f[f.ask.notna() & f.hit.notna()]
    f['team_name'] = ''
    f['played'] = 1
    f['source'] = 'forward_kalshi'
    f['price_source'] = 'kalshi_ask'
    # parse matchup from gid: YYMMMDD + away + home
    def parse_gid(g):
        g = str(g)
        rest = g[6:]
        if len(rest) == 6:
            return rest[:3] + '@' + rest[3:]
        return ''
    f['matchup'] = f.gid.map(parse_gid)
    f = join_hazard(f, ph, tl, player_team_lookup, date_col='date')
    f = add_static_and_derived(f)
    f['high_prob'] = (f.ask >= HP).astype(int)
    # usage tier for forward legs from player_features latest available (prior to Dec 2026)
    pf_all = pd.read_pickle(os.path.join(ROOT, 'data/nba_factors/player_features.pkl'))
    pid_names = load_pid_names()
    pf_all['player_norm'] = pf_all['pid'].map(lambda x: norm_name(pid_names.get(str(x))))
    pf_use = pf_all.sort_values('date').drop_duplicates('player_norm', keep='last')[
        ['player_norm', 'star', 'min_ewm10', 'starter', 'p_pf36']]
    pf_use = pf_use.rename(columns={'star': 'usage_star', 'min_ewm10': 'usage_min_ewm10',
                                    'starter': 'usage_starter', 'p_pf36': 'usage_p_pf36'})
    f = f.merge(pf_use, on='player_norm', how='left')
    f.to_parquet(os.path.join(WORK, 'gh011_forward_legs.parquet'), index=False)
    fhp = f[f.high_prob == 1]
    print('saved forward legs', f.shape, 'high-prob', len(fhp), 'dates', f.date.nunique())
    print(fhp.groupby('side').agg(n=('hit', 'size'), hit=('hit', 'mean'), ask=('ask', 'mean')).to_string())
    print('forward hazard rates', fhp[['late_to_out_final', 'late_upgrade_after_freeze',
                                       'st_q_freeze', 'st_out_freeze', 'team_n_late_out']].mean().to_dict())
    print('forward bust by late_to_out', fhp.groupby(['side', 'late_to_out_final']).hit.agg(['size', 'mean']).to_string())


if __name__ == '__main__':
    main()
