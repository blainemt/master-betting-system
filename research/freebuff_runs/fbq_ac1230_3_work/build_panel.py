#!/usr/bin/env python3
"""Build FBQ-AC1230-3 Dec-2026 and prior-season leg panels with game-state drivers.

Read-only on all inputs; writes only under research/freebuff_runs/fbq_ac1230_3_work/.
"""
import glob
import gzip
import json
import math
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/fbq_ac1230_3_work'
OUT.mkdir(parents=True, exist_ok=True)
BUNDLE = ROOT / 'research/freebuff_runs/fbq950_work'
FR = ROOT / 'research/freebuff_runs'
PIT = ROOT / 'research/main_line_75/datasets'

AUDIT = {}
MON = {'JAN': '01', 'FEB': '02', 'MAR': '03', 'APR': '04', 'MAY': '05', 'JUN': '06',
       'JUL': '07', 'AUG': '08', 'SEP': '09', 'OCT': '10', 'NOV': '11', 'DEC': '12'}


def _toi_min(s):
    try:
        if s is None:
            return np.nan
        parts = str(s).split(':')
        if len(parts) != 2:
            return np.nan
        return float(parts[0]) + float(parts[1]) / 60.0
    except Exception:
        return np.nan


def et_date_from_utc(s):
    try:
        t = pd.Timestamp(s)
        if t.tzinfo is None:
            t = t.tz_localize('UTC')
        return t.tz_convert('America/New_York').strftime('%Y-%m-%d')
    except Exception:
        return None


def parse_key_date_code(k):
    p = str(k).split('|')[-1]
    try:
        dt = '20' + p[:2] + '-' + MON[p[2:5]] + '-' + p[5:7]
        code = p[7:]
    except Exception:
        dt, code = None, ''
    return dt, code


def team_synonyms(sport):
    if sport == 'NFL':
        return {'LA': ['LAR', 'LA'], 'WAS': ['WSH', 'WAS'], 'JAX': ['JAC', 'JAX']}
    if sport == 'NHL':
        return {'LAK': ['LAK', 'LA'], 'NJD': ['NJD', 'NJ'], 'SJS': ['SJS', 'SJ'],
                'TBL': ['TBL', 'TB'], 'WSH': ['WSH', 'WAS'], 'VGK': ['VGK', 'VEG'],
                'UTA': ['UTA', 'UTAH']}
    return {}


def match_keys_to_games(df, game_df, sport):
    """Map game_key date+team code to game_id in game_df (same date, team synonyms)."""
    syn = team_synonyms(sport)
    by_dt = {str(dt): x for dt, x in game_df.groupby('game_date')}
    mapping = {}
    keys = df[['game_key']].drop_duplicates().copy()
    for _, r in keys.iterrows():
        dt, code = parse_key_date_code(r['game_key'])
        gg = by_dt.get(dt)
        if gg is None:
            continue
        cand = []
        for _, x in gg.iterrows():
            ha, aa = str(x['home_team']), str(x['away_team'])
            has = syn.get(ha, [ha])
            aas = syn.get(aa, [aa])
            if any(len(t) >= 2 and t in code for t in has) and any(len(t) >= 2 and t in code for t in aas):
                cand.append(str(x['game_id']))
        if len(set(cand)) == 1:
            mapping[r['game_key']] = cand[0]
    return mapping


def load_quotes_ticker_gid():
    q = str(BUNDLE / 'quotes_compact.parquet')
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1;")
    df = con.execute(
        f"""SELECT ticker, any_value(game_id) AS game_id
            FROM read_parquet('{q}')
            WHERE et_date BETWEEN '2026-12-03' AND '2026-12-27'
            GROUP BY ticker"""
    ).df()
    con.close()
    df['game_id'] = df['game_id'].astype('string')
    return df


def load_dec_legs():
    f = pd.read_parquet(FR / 'fbq945_work/f3_dec2026_legs.parquet')
    f['src'] = 'f3'
    f['market'] = f['market_type'].map({
        'prop_rebounds': 'reb', 'prop_assists': 'ast', 'prop_threes': 'tpm',
        'total': 'total', 'spread': 'spread', 'moneyline': 'moneyline',
    })
    f.loc[(f['sport'] == 'NHL') & (f['market_type'] == 'prop_points'), 'market'] = 'player_points'
    f.loc[(f['sport'] == 'NBA') & (f['market_type'] == 'prop_points'), 'market'] = 'pts'
    f['et_date'] = f['et_date'].astype(str).str[:10]
    f['game_key'] = f['game_key'].astype(str)
    f['main_flag'] = (pd.to_numeric(f['main_line_rank'], errors='coerce') == 1).astype('float')
    f3 = f[['ticker', 'side', 'sport', 'series', 'market_type', 'market', 'event_ticker',
            'game_key', 'line', 'player', 'team', 'injury_status', 'ask', 'bid', 'mid',
            'model_p', 'game_start_utc', 'minutes_to_tip', 'snapshot_ts_utc', 'main_line_rank',
            'result', 'hit', 'et_date', 'spread', 'main_flag', 'src']].copy()
    f3['side'] = f3['side'].astype(str).str.lower()
    f3['player'] = f3['player'].astype('string')
    f3['team'] = f3['team'].astype('string')
    f3['injury_status'] = f3['injury_status'].astype('string')

    e = pd.read_parquet(FR / 'fbq_fs_20261228_1733_0019_work/entry_panel.parquet')
    e['src'] = 'entry'
    e['market'] = e['market_type'].astype(str).str.lower()
    e['et_date'] = e['sd'].astype(str).str[:10]
    e['game_key'] = e['game_key'].astype(str)
    e['series'] = e['series'].astype(str)
    e['player'] = pd.Series([pd.NA] * len(e), dtype='string')
    e['injury_status'] = pd.Series([pd.NA] * len(e), dtype='string')
    e['event_ticker'] = e['game_key']
    e['game_start_utc'] = pd.NaT
    e['result'] = np.where(e['y'].notna(), np.where(e['y'] == 1, 'yes', 'no'), None)
    e['main_line_rank'] = np.where(e['is_main'].fillna(False), 1.0, 2.0)
    e['main_flag'] = e['is_main'].astype('float')
    line_num = pd.to_numeric(e['line_num'], errors='coerce')
    y_ser = pd.to_numeric(e['y'], errors='coerce')
    yes_ask = pd.to_numeric(e['yes_ask'], errors='coerce').fillna(pd.to_numeric(e['ask'], errors='coerce'))
    yes_bid = pd.to_numeric(e['yes_bid'], errors='coerce').fillna(pd.to_numeric(e['bid'], errors='coerce'))
    no_ask = pd.to_numeric(e['no_ask'], errors='coerce').fillna(1.0 - yes_bid)
    no_bid = pd.to_numeric(e['no_bid'], errors='coerce').fillna(1.0 - yes_ask)
    mp = pd.to_numeric(e['model_p_hist'], errors='coerce')
    common = dict(ticker=e['ticker'], sport=e['sport'], series=e['series'], market_type=e['market_type'],
                  market=e['market'], event_ticker=e['event_ticker'], game_key=e['game_key'],
                  line=line_num, player=e['player'], team=e['team'].astype('string'),
                  injury_status=e['injury_status'], game_start_utc=e['game_start_utc'],
                  minutes_to_tip=e['minutes_to_tip'], snapshot_ts_utc=e['snapshot_ts_utc'],
                  main_line_rank=e['main_line_rank'], et_date=e['et_date'], spread=e['spread'],
                  main_flag=e['main_flag'], src='entry')
    yes = pd.DataFrame(common)
    yes['side'] = 'yes'; yes['ask'] = yes_ask; yes['bid'] = yes_bid
    yes['mid'] = (yes_bid + yes_ask) / 2.0; yes['model_p'] = mp; yes['hit'] = y_ser
    yes['result'] = e['result']
    no = pd.DataFrame(common)
    no['side'] = 'no'; no['ask'] = no_ask; no['bid'] = no_bid
    no['mid'] = 1.0 - (yes_bid + yes_ask) / 2.0; no['model_p'] = 1.0 - mp
    no['hit'] = 1.0 - y_ser
    no['result'] = np.where(y_ser.notna(), np.where(y_ser == 0, 'yes', 'no'), None)
    ent = pd.concat([yes, no], ignore_index=True)

    legs = pd.concat([f3, ent], ignore_index=True)
    for c in ['mid', 'ask', 'bid', 'line', 'model_p', 'minutes_to_tip', 'spread', 'main_line_rank', 'hit']:
        legs[c] = pd.to_numeric(legs[c], errors='coerce')
    legs['mid'] = legs['mid'].fillna((legs['bid'] + legs['ask']) / 2.0)
    legs['_src_rank'] = legs['src'].map({'f3': 0, 'entry': 1})
    legs = legs.sort_values(['ticker', 'side', '_src_rank'])
    dup = legs.duplicated(['ticker', 'side'], keep='first')
    AUDIT['dedup_ticker_side_dropped'] = int(dup.sum())
    legs = legs[~dup].drop(columns=['_src_rank'])
    settle_bad = (~legs['hit'].isin([0.0, 1.0])) | (~legs['ask'].between(0.001, 0.999)) | (~legs['mid'].between(0.001, 0.999))
    AUDIT['dec_rows_before_settle_filter'] = int(len(legs))
    AUDIT['dec_dropped_unsettled_or_bad_price'] = int(settle_bad.sum())
    legs = legs[~settle_bad].copy()
    legs['hit'] = legs['hit'].astype('int8')
    for c in ['ask', 'bid', 'mid', 'model_p', 'line']:
        legs[c] = legs[c].astype('float32')
    return legs


def match_ncaab_missing(legs, tg):
    legs = legs.merge(tg, on='ticker', how='left')
    miss = (legs['sport'] == 'NCAAB') & (legs['game_id'].isna())
    AUDIT['dec_missing_gid_total_before_ncaab'] = int(legs['game_id'].isna().sum())
    AUDIT['dec_missing_gid_ncaab_before'] = int(miss.sum())
    keys = legs.loc[miss, ['game_key']].drop_duplicates().copy()
    if len(keys):
        c = pd.read_parquet(ROOT / 'data/cbb/games.parquet',
                            columns=['game_id', 'game_day', 'home_abbr', 'away_abbr'])
        c['sd'] = c['game_day'].astype(str).str[:10]
        parsed = keys['game_key'].map(parse_key_date_code)
        keys['dt'] = [x[0] for x in parsed]
        keys['code'] = [x[1] for x in parsed]
        hits = {}
        by_dt = {d: g for d, g in c.groupby('sd')}
        for _, row in keys.iterrows():
            g = by_dt.get(row['dt'])
            if g is None:
                continue
            cand = []
            for _, r in g.iterrows():
                ha, aa = str(r['home_abbr']), str(r['away_abbr'])
                if len(ha) >= 2 and len(aa) >= 2 and ha in row['code'] and aa in row['code']:
                    cand.append(str(r['game_id']))
            if len(set(cand)) == 1:
                hits[row['game_key']] = cand[0]
        keys['gid_fix'] = keys['game_key'].map(hits)
        legs = legs.merge(keys[['game_key', 'gid_fix']], on='game_key', how='left')
        setfix = legs['game_id'].isna() & legs['gid_fix'].notna()
        legs.loc[setfix, 'game_id'] = legs.loc[setfix, 'gid_fix']
        legs = legs.drop(columns=['gid_fix'])
        AUDIT['dec_ncaab_ticks_recovered'] = int(setfix.sum())
        AUDIT['dec_ncaab_keys_recovered'] = int(len(hits))
    legs['game_id'] = legs['game_id'].astype('string')
    return legs


def build_nhl_meta():
    pbp_rows = []
    for fn in sorted(glob.glob(str(ROOT / 'research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz'))):
        try:
            d = json.load(gzip.open(fn, 'rt'))
            gid = str(d.get('id'))
            ht = d.get('homeTeam') or {}
            at = d.get('awayTeam') or {}
            plays = d.get('plays', []) or []
            if not plays:
                continue
            maxp = max(int(e.get('period') or 0) for e in plays)
            pull = 0.0
            for e in plays:
                sc = str(e.get('situationCode') or '')
                if len(sc) >= 4 and (sc[0] == '0' or sc[-1] == '0'):
                    pull = 1.0
                    break
            pbp_rows.append(dict(
                game_id=gid, game_date=et_date_from_utc(d.get('startTimeUTC')),
                home_team=ht.get('abbrev'), away_team=at.get('abbrev'),
                home_score=ht.get('score'), away_score=at.get('score'),
                ot_pbp=1.0 if maxp >= 4 else 0.0, pull_pbp=pull, src_pbp=True,
            ))
        except Exception:
            continue
    pbp = pd.DataFrame(pbp_rows).drop_duplicates('game_id')

    raw_rows = []
    for fn in sorted(glob.glob(str(ROOT / 'data/raw/nhl_box/*.json'))):
        try:
            d = json.load(open(fn))
            gid = str(d.get('id'))
            ht = d.get('homeTeam') or {}
            at = d.get('awayTeam') or {}
            pb = d.get('playerByGameStats') or {}
            skater_sums = []
            pull = 0.0
            for side in ('awayTeam', 'homeTeam'):
                st = pb.get(side) or {}
                sm = 0.0
                for grp in ('forwards', 'defense'):
                    for pl in st.get(grp) or []:
                        tm = _toi_min(pl.get('toi'))
                        if math.isfinite(tm):
                            sm += tm
                skater_sums.append(sm)
                for gl in st.get('goalies') or []:
                    tm = _toi_min(gl.get('toi'))
                    if gl.get('starter') and math.isfinite(tm) and tm < 59.0:
                        pull = 1.0
            ot_proxy = np.nan
            if len(skater_sums) == 2 and max(skater_sums) > 0:
                ot_proxy = 1.0 if max(skater_sums) > 300.5 else 0.0
            raw_rows.append(dict(
                game_id=gid, game_date=et_date_from_utc(d.get('startTimeUTC')) or str(d.get('gameDate')),
                home_team=ht.get('abbrev'), away_team=at.get('abbrev'),
                home_score=ht.get('score'), away_score=at.get('score'),
                ot_raw=ot_proxy, pull_raw=pull, src_raw=True,
            ))
        except Exception:
            continue
    raw = pd.DataFrame(raw_rows).drop_duplicates('game_id')
    meta = pbp.merge(raw, on='game_id', how='outer', suffixes=('', '_r'))
    meta['game_date'] = meta['game_date'].fillna(meta['game_date_r'] if 'game_date_r' in meta else None)
    # if merge didn't overlap date col name (same name -> _r)
    for c in ['home_team', 'away_team', 'home_score', 'away_score']:
        if c + '_r' in meta.columns:
            meta[c] = meta[c].fillna(meta[c + '_r'])
    meta['ot_flag'] = meta['ot_pbp'].fillna(meta['ot_raw'])
    meta['goalie_pull'] = meta['pull_raw'].fillna(meta['pull_pbp'])
    AUDIT['nhl_meta_rows'] = int(len(meta))
    AUDIT['nhl_pbp_files'] = len(glob.glob(str(ROOT / 'research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz')))
    AUDIT['nhl_raw_box_files'] = len(glob.glob(str(ROOT / 'data/raw/nhl_box/*.json')))
    return meta[['game_id', 'game_date', 'home_team', 'away_team', 'home_score', 'away_score',
                 'ot_flag', 'goalie_pull']].copy()


def build_game_ctx(nhl_meta, main_lines):
    parts = []
    specs = [
        ('NBA', 'nba_games_pit.parquet'),
        ('NCAAB', 'ncaab_games_pit.parquet'),
        ('NFL', 'nfl_games_pit.parquet'),
        ('NHL', 'nhl_games_pit.parquet'),
    ]
    base_cols = ['game_id', 'game_date', 'home_team', 'away_team', 'home_score', 'away_score',
                 'actual_margin', 'actual_total', 'total_line', 'home_spread', 'home_ml', 'away_ml']
    for sport, fn in specs:
        d = pd.read_parquet(PIT / fn)
        d = d[[c for c in base_cols if c in d.columns]].copy()
        d['sport'] = sport
        d['game_id'] = d['game_id'].astype(str)
        d['game_date'] = d['game_date'].astype(str).str[:10]
        d['_prio'] = 0
        parts.append(d)
    g = pd.concat(parts, ignore_index=True)

    # --- NCAAB supplement from cbb games + closing_lines ---
    cbb = pd.read_parquet(ROOT / 'data/cbb/games.parquet',
                          columns=['game_id', 'game_day', 'home_abbr', 'away_abbr',
                                   'home_score', 'away_score', 'periods', 'regulation_periods'])
    cbb['game_id'] = cbb['game_id'].astype(str)
    cbb['game_date'] = cbb['game_day'].astype(str).str[:10]
    cl = pd.read_parquet(ROOT / 'data/cbb/closing_lines.parquet',
                         columns=['game_id', 'phase', 'home_spread', 'total'])
    cl = cl[cl['phase'] == 'explicit_close'].copy()
    cl['game_id'] = cl['game_id'].astype(str)
    cl = cl.groupby('game_id', as_index=False).agg(total_line=('total', 'median'), home_spread=('home_spread', 'median'))
    cbb_s = pd.DataFrame({
        'game_id': cbb['game_id'], 'game_date': cbb['game_date'],
        'home_team': cbb['home_abbr'], 'away_team': cbb['away_abbr'],
        'home_score': pd.to_numeric(cbb['home_score'], errors='coerce'),
        'away_score': pd.to_numeric(cbb['away_score'], errors='coerce'),
    })
    cbb_s = cbb_s.merge(cl, on='game_id', how='left')
    cbb_s['sport'] = 'NCAAB'
    cbb_s['actual_margin'] = cbb_s['home_score'] - cbb_s['away_score']
    cbb_s['actual_total'] = cbb_s['home_score'] + cbb_s['away_score']
    cbb_s['home_ml'] = np.nan; cbb_s['away_ml'] = np.nan
    cbb_s['_prio'] = 1
    existing = set(zip(g.loc[g['sport'] == 'NCAAB', 'sport'], g.loc[g['sport'] == 'NCAAB', 'game_id']))
    add = cbb_s[~cbb_s.apply(lambda r: (r['sport'], r['game_id']) in existing, axis=1)]
    g = pd.concat([g, add[g.columns]], ignore_index=True)

    # --- NBA supplement from creative box (scores) ---
    cb = pd.read_parquet(ROOT / 'research/creative/work/nba_box.parquet',
                         columns=['game_id', 'game_date', 'team', 'home_away', 'team_score', 'opponent_team_score'])
    cb['game_id'] = cb['game_id'].astype(str)
    cb['game_date'] = cb['game_date'].astype(str).str[:10]
    cb['ha'] = cb['home_away'].astype(str).str.lower().str[:1]
    home = cb[cb['ha'] == 'h'].groupby('game_id', as_index=False).first()[['game_id', 'game_date', 'team', 'team_score']]
    home = home.rename(columns={'team': 'home_team', 'team_score': 'home_score'})
    away = cb[cb['ha'] == 'a'].groupby('game_id', as_index=False).first()[['game_id', 'team', 'team_score']]
    away = away.rename(columns={'team': 'away_team', 'team_score': 'away_score'})
    nba_s = home.merge(away, on='game_id', how='inner')
    nba_s['home_score'] = pd.to_numeric(nba_s['home_score'], errors='coerce')
    nba_s['away_score'] = pd.to_numeric(nba_s['away_score'], errors='coerce')
    nba_s['actual_margin'] = nba_s['home_score'] - nba_s['away_score']
    nba_s['actual_total'] = nba_s['home_score'] + nba_s['away_score']
    nba_s['sport'] = 'NBA'; nba_s['total_line'] = np.nan; nba_s['home_spread'] = np.nan
    nba_s['home_ml'] = np.nan; nba_s['away_ml'] = np.nan; nba_s['_prio'] = 1
    existing = set(zip(g.loc[g['sport'] == 'NBA', 'sport'], g.loc[g['sport'] == 'NBA', 'game_id']))
    add = nba_s[~nba_s.apply(lambda r: (r['sport'], r['game_id']) in existing, axis=1)]
    g = pd.concat([g, add[g.columns]], ignore_index=True)

    # --- NHL supplement from nhl_meta ---
    nhl_s = nhl_meta.copy()
    nhl_s['sport'] = 'NHL'
    nhl_s['actual_margin'] = pd.to_numeric(nhl_s['home_score'], errors='coerce') - pd.to_numeric(nhl_s['away_score'], errors='coerce')
    nhl_s['actual_total'] = pd.to_numeric(nhl_s['home_score'], errors='coerce') + pd.to_numeric(nhl_s['away_score'], errors='coerce')
    nhl_s['total_line'] = np.nan; nhl_s['home_spread'] = np.nan
    nhl_s['home_ml'] = np.nan; nhl_s['away_ml'] = np.nan; nhl_s['_prio'] = 1
    existing = set(zip(g.loc[g['sport'] == 'NHL', 'sport'], g.loc[g['sport'] == 'NHL', 'game_id']))
    add = nhl_s[~nhl_s.apply(lambda r: (r['sport'], r['game_id']) in existing, axis=1)]
    g = pd.concat([g, add[g.columns]], ignore_index=True)

    # fill total_line/home_spread from Kalshi main lines where missing
    ml = main_lines.copy()
    ml['sport'] = ml['sport'].astype(str); ml['game_id'] = ml['game_id'].astype(str)
    g['sport'] = g['sport'].astype(str); g['game_id'] = g['game_id'].astype(str)
    g = g.merge(ml[['sport', 'game_id', 'kalshi_total_line', 'kalshi_spread_line']], on=['sport', 'game_id'], how='left')
    g['total_line'] = pd.to_numeric(g['total_line'], errors='coerce').fillna(g['kalshi_total_line'])
    g['home_spread'] = pd.to_numeric(g['home_spread'], errors='coerce').fillna(g['kalshi_spread_line'])

    for c in ['home_score', 'away_score', 'actual_margin', 'actual_total', 'total_line',
              'home_spread', 'home_ml', 'away_ml']:
        g[c] = pd.to_numeric(g[c], errors='coerce')
    g['margin_abs'] = g['actual_margin'].abs()
    g['margin_bucket'] = pd.cut(g['margin_abs'], bins=[-0.01, 3, 7, 14, 24, 1000],
                               labels=['0-3', '4-7', '8-14', '15-24', '25+']).astype('string')
    g['total_surprise'] = g['actual_total'] - g['total_line']
    g['total_bucket'] = pd.cut(g['total_surprise'], bins=[-1000, -8, -3, 3, 8, 1000],
                              labels=['<=-8', '-8..-3', '-3..3', '3..8', '>8']).astype('string')
    g['abs_spread'] = g['home_spread'].abs()
    g['ot_flag'] = np.nan
    g['goalie_pull'] = np.nan
    g['nba_starter_min_shortfall'] = np.nan
    g['nba_starter_min_sum_min'] = np.nan

    # OT maps
    cbb2 = pd.read_parquet(ROOT / 'data/cbb/games.parquet', columns=['game_id', 'periods', 'regulation_periods'])
    cbb2['game_id'] = cbb2['game_id'].astype(str)
    cbb2['ot'] = (pd.to_numeric(cbb2['periods'], errors='coerce') > pd.to_numeric(cbb2['regulation_periods'], errors='coerce')).astype(float)
    m = cbb2.groupby('game_id')['ot'].max()
    idx = g['sport'] == 'NCAAB'; g.loc[idx, 'ot_flag'] = g.loc[idx, 'game_id'].map(m).values

    nfl = pd.read_parquet(ROOT / 'research/game_sim/stage/nfl_games.parquet', columns=['game_id', 'overtime'])
    nfl['game_id'] = nfl['game_id'].astype(str)
    m = pd.to_numeric(nfl['overtime'], errors='coerce').groupby(nfl['game_id']).max()
    idx = g['sport'] == 'NFL'; g.loc[idx, 'ot_flag'] = g.loc[idx, 'game_id'].map(m).values

    nba_ot = {}
    p = ROOT / 'research/game_sim/stage/nba_2627_games.parquet'
    if p.exists():
        d = pd.read_parquet(p)
        for _, r in d.iterrows():
            try:
                qh = sum(float(r.get(f'q{i}_home', np.nan)) for i in range(1, 5))
                qa = sum(float(r.get(f'q{i}_away', np.nan)) for i in range(1, 5))
                nba_ot[str(r['gid'])] = 1.0 if (float(r['home_score']) > qh + 1e-6 or float(r['away_score']) > qa + 1e-6) else 0.0
            except Exception:
                pass
    for fn in sorted(glob.glob(str(ROOT / 'data/nba_factors/summary_slim/*.json'))):
        try:
            j = json.load(open(fn))
            gid = str(j.get('id'))
            if gid in nba_ot:
                continue
            maxp = 0
            for e in j.get('plays', []) or []:
                pp = e.get('p')
                if isinstance(pp, (int, float)) and pp > maxp:
                    maxp = pp
            if maxp > 0:
                nba_ot[gid] = 1.0 if maxp > 4 else 0.0
        except Exception:
            continue
    idx = g['sport'] == 'NBA'; g.loc[idx, 'ot_flag'] = g.loc[idx, 'game_id'].map(nba_ot).values

    idx = g['sport'] == 'NHL'
    gids = g.loc[idx, 'game_id']
    g.loc[idx, 'ot_flag'] = gids.map(nhl_meta.set_index('game_id')['ot_flag']).values
    g.loc[idx, 'goalie_pull'] = gids.map(nhl_meta.set_index('game_id')['goalie_pull']).values

    # NBA starter shortfall maps
    hist = pd.read_parquet(ROOT / 'research/runpod_gpu/batch16_build/data/fs_nba_base.parquet',
                           columns=['gid', 'team', 'min', 'starter_pf'])
    hist['gid'] = hist['gid'].astype(str); hist['min'] = pd.to_numeric(hist['min'], errors='coerce')
    hst = hist[pd.to_numeric(hist['starter_pf'], errors='coerce') == 1].groupby(['gid', 'team'], as_index=False)['min'].sum()
    hst['shortfall'] = (150.0 - hst['min']).clip(lower=0.0)
    hmax = hst.groupby('gid')['shortfall'].max(); hmin = hst.groupby('gid')['min'].min()
    cur = pd.read_parquet(ROOT / 'research/creative/work/nba_box.parquet',
                          columns=['game_id', 'team', 'starter', 'minutes'])
    cur['game_id'] = cur['game_id'].astype(str); cur['minutes'] = pd.to_numeric(cur['minutes'], errors='coerce')
    cst = cur[cur['starter'] == True].groupby(['game_id', 'team'], as_index=False)['minutes'].sum()
    cst['shortfall'] = (150.0 - cst['minutes']).clip(lower=0.0)
    cmax = cst.groupby('game_id')['shortfall'].max(); cmin = cst.groupby('game_id')['minutes'].min()
    idx = g['sport'] == 'NBA'
    gids = g.loc[idx, 'game_id']
    is_cur = g.loc[idx, 'game_date'] >= '2026-10-20'
    g.loc[idx, 'nba_starter_min_shortfall'] = np.where(is_cur, gids.map(cmax), gids.map(hmax))
    g.loc[idx, 'nba_starter_min_sum_min'] = np.where(is_cur, gids.map(cmin), gids.map(hmin))

    # drop supplement-only duplicates (favor pit _prio 0) and stray helper cols
    g = g.sort_values(['_prio']).drop_duplicates(['sport', 'game_id'], keep='first')
    g = g.drop(columns=['_prio', 'kalshi_total_line', 'kalshi_spread_line'], errors='ignore')
    AUDIT['game_ctx_rows'] = int(len(g))
    AUDIT['game_ctx_by_sport'] = g['sport'].value_counts().to_dict()
    for c in ['ot_flag', 'goalie_pull', 'nba_starter_min_shortfall', 'total_line']:
        AUDIT['game_ctx_cov_' + c] = float(g[c].notna().mean())
    return g


def load_prior_legs(g):
    p = str(FR / 'fs_parlay_legs.parquet')
    cols = [
        'sport', 'season', 'date', 'gid', 'market', 'side', 'line', 'ask', 'fair', 'hit',
        'price_source', 'actual', 'f_mean', 'f_sd', 'f_z', 'f_min_mean', 'f_min_sd', 'f_pct_min24',
        'f_prior_over', 'f_rest_days', 'f_b2b', 'f_three_in_four', 'f_pace', 'f_blowout',
        'f_blowout_rate', 'f_alt_line', 'f_prior_miss', 'f_line_vs_modal', 'f_ewm5_stat',
        'f_ewm5_usage', 'f_target_share', 'f_wopr', 'f_spread', 'f_total', 'f_implied',
        'f_abs_spread', 'f_toi', 'f_pp_toi', 'f_backup', 'f_close_tot', 'f_p_model', 'f_p_market',
        'f_early', 'f_is_conf', 'alt_dist', 'f_min_games', 'f_n_prior'
    ]
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1;")
    q = f"""SELECT {','.join(cols)}
            FROM read_parquet('{p}')
            WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
              AND hit IS NOT NULL AND side IN ('YES','NO') AND ask > 0 AND ask < 1"""
    d = con.execute(q).df()
    con.close()
    d['side'] = d['side'].astype(str).str.lower()
    d['market'] = d['market'].astype(str).str.lower()
    d['gid'] = d['gid'].astype(str)
    d['sport'] = d['sport'].astype(str)
    d['date'] = d['date'].astype(str).str[:10]
    d['game_id'] = d['gid']
    for c in cols:
        if c not in ('sport', 'season', 'date', 'gid', 'market', 'side', 'price_source', 'game_id'):
            d[c] = pd.to_numeric(d[c], errors='coerce')
    d['hit'] = d['hit'].astype('int8')
    d['main_flag'] = np.where(d['alt_dist'].notna(), (d['alt_dist'] == 0).astype(float), np.nan)
    d['price_p'] = d['fair']
    d['model_p'] = d['f_p_model']
    d['mid'] = d['fair']
    AUDIT['prior_rows'] = int(len(d))
    AUDIT['prior_by_sport'] = d['sport'].value_counts().to_dict()
    AUDIT['prior_by_source'] = d['price_source'].value_counts().to_dict()
    g2 = g.copy()
    g2['sport'] = g2['sport'].astype(str); g2['game_id'] = g2['game_id'].astype(str)
    d['sport'] = d['sport'].astype(str); d['game_id'] = d['game_id'].astype(str)
    driver_cols = ['sport', 'game_id', 'game_date', 'margin_abs', 'margin_bucket', 'total_line',
                   'actual_total', 'total_surprise', 'total_bucket', 'home_spread', 'abs_spread',
                   'ot_flag', 'goalie_pull', 'nba_starter_min_shortfall']
    d = d.merge(g2[driver_cols], on=['sport', 'game_id'], how='left')
    AUDIT['prior_game_match_rate'] = float(d['game_date'].notna().mean())
    AUDIT['prior_game_match_by_sport'] = d.groupby('sport')['game_date'].apply(lambda x: float(x.notna().mean())).to_dict()
    for col in ['ot_flag', 'goalie_pull', 'nba_starter_min_shortfall', 'margin_abs', 'total_surprise']:
        AUDIT['prior_cov_' + col] = float(d[col].notna().mean())
    d.to_parquet(OUT / 'prior_legs.parquet', index=False)
    return d


def main():
    print('loading quotes ticker map...')
    tg = load_quotes_ticker_gid()
    tg.to_parquet(OUT / 'ticker_gid_dec.parquet', index=False)
    print('dec legs...')
    legs = load_dec_legs()
    legs = match_ncaab_missing(legs, tg)
    print('nhl meta...')
    nhl_meta = build_nhl_meta()
    nhl_meta.to_parquet(OUT / 'nhl_meta.parquet', index=False)

    # Map NFL/NHL game_key -> native game ids
    for sport, gdf in [('NFL', None), ('NHL', nhl_meta)]:
        sub = legs[legs['sport'] == sport].copy()
        if sport == 'NFL':
            p = pd.read_parquet(PIT / 'nfl_games_pit.parquet', columns=['game_id', 'game_date', 'home_team', 'away_team'])
            p['game_id'] = p['game_id'].astype(str); p['game_date'] = p['game_date'].astype(str).str[:10]
            gdf = p
        else:
            gdf = gdf[['game_id', 'game_date', 'home_team', 'away_team']].copy()
            gdf['game_id'] = gdf['game_id'].astype(str); gdf['game_date'] = gdf['game_date'].astype(str).str[:10]
        mp = match_keys_to_games(sub, gdf, sport)
        mapped = sub['game_key'].map(mp)
        AUDIT[f'{sport}_key_match_rate'] = float(mapped.notna().mean())
        legs.loc[legs['sport'] == sport, 'game_id'] = mapped.values
    legs['game_id'] = legs['game_id'].astype('string')

    # Main Kalshi total/spread line by game for missing closing lines
    main_tot = legs[(legs['market'] == 'total') & (legs['main_flag'] == 1) & legs['game_id'].notna()].copy()
    mt = main_tot.groupby(['sport', 'game_id'], as_index=False)['line'].median().rename(columns={'line': 'kalshi_total_line'})
    main_spr = legs[(legs['market'] == 'spread') & (legs['main_flag'] == 1) & legs['game_id'].notna()].copy()
    ms = main_spr.groupby(['sport', 'game_id'], as_index=False)['line'].median().rename(columns={'line': 'kalshi_spread_line'})
    main_lines = mt.merge(ms, on=['sport', 'game_id'], how='outer')
    main_lines['sport'] = main_lines['sport'].astype(str); main_lines['game_id'] = main_lines['game_id'].astype(str)

    print('game ctx...')
    g = build_game_ctx(nhl_meta, main_lines)
    g.to_parquet(OUT / 'game_drivers.parquet', index=False)

    print('join dec...')
    g2 = g.copy()
    g2['sport'] = g2['sport'].astype(str); g2['game_id'] = g2['game_id'].astype(str)
    legs['sport'] = legs['sport'].astype(str); legs['game_id'] = legs['game_id'].astype(str)
    driver_cols = [c for c in g2.columns if c not in ('sport', 'game_id')]
    legs = legs.merge(g2[['sport', 'game_id'] + driver_cols], on=['sport', 'game_id'], how='left')
    AUDIT['dec_rows_before_gid_drop'] = int(len(legs))
    legs = legs[legs['game_id'].notna()].copy()
    AUDIT['dec_rows'] = int(len(legs))
    AUDIT['dec_dates'] = int(legs['et_date'].nunique())
    AUDIT['dec_tickers'] = int(legs['ticker'].nunique())
    AUDIT['dec_by_sport'] = legs['sport'].value_counts().to_dict()
    AUDIT['dec_by_src'] = legs['src'].value_counts().to_dict()
    AUDIT['dec_game_cov'] = float(legs['game_date'].notna().mean())
    AUDIT['dec_gid_same_et_date_rate'] = float((legs['et_date'].astype(str) == legs['game_date'].astype(str)).mean())
    for col in ['margin_abs', 'total_surprise', 'ot_flag', 'goalie_pull', 'nba_starter_min_shortfall']:
        AUDIT['dec_cov_' + col] = float(legs[col].notna().mean())
    AUDIT['dec_driver_cov_by_sport'] = legs.groupby('sport')[['margin_abs', 'total_surprise', 'ot_flag', 'goalie_pull', 'nba_starter_min_shortfall']].apply(lambda x: x.notna().mean().round(4).to_dict()).to_dict()
    AUDIT['dec_hit_rate'] = float(legs['hit'].mean())
    AUDIT['dec_ask_mean'] = float(legs['ask'].mean())
    AUDIT['dec_mid_hit_brier'] = float(np.nanmean((legs['mid'] - legs['hit']) ** 2))
    AUDIT['dec_model_hit_brier'] = float(np.nanmean((legs['model_p'] - legs['hit']) ** 2))
    legs.to_parquet(OUT / 'dec_legs.parquet', index=False)

    print('prior legs...')
    load_prior_legs(g)
    with open(OUT / 'build_audit.json', 'w') as f:
        json.dump(AUDIT, f, indent=2, default=str)
    print(json.dumps(AUDIT, indent=2, default=str))


if __name__ == '__main__':
    main()
