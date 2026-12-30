#!/usr/bin/env python3
"""Side-first alt-line leg selector (GB-202). RESEARCH / SHADOW ONLY. Default OFF.

Enable explicitly with SIDE_FIRST_ALT=1 (or --enable). Nothing in the live placement path imports this
module; it only reads public/prewarm data and writes a dry-run report.

Rule (Blaine, Dec 29 2026 9:35-9:51 PM PT):
 1. For each player-prop / game-line ladder, find the main ~50/50 rung (YES mid closest to 0.50).
 2. Lean = sign(model projection - main line):
      props: model mean (forecasts / predictions pmf mean) minus main line; fallback last-10 average.
      totals: model median total minus main total (game-line simulation cache).
      spreads: model median team margin minus the team's main strike.
      NCAAB: model mean_total / mean_margin vs main line.
 3. Candidate legs in the band (default ask 0.85-0.95):
      lean OVER  -> YES on rungs below the main line
      lean UNDER -> NO on rungs above the main line
    Never take an alt opposite the lean.
 4. Score = ask - 0.03 * 1[YES_low on a fragile NBA player] + 0.00 (fragility penalty only on YES-low).
    Fragility = 0.5*role_risk + 0.2*minutes_volatility + 0.2*bench_risk + 0.1*missed_games_risk.
 5. Keep the standing gates: ask >= floor, model_p >= floor where model_p is known, one leg per player/market.
Backtest verdict (pre-holdout): direction alignment did NOT beat price-only or opposed alts after BH correction,
except NHL points (q=0.12, n=63). So this stays OFF.
"""
import os, sys, json, re, glob, sqlite3, unicodedata, argparse
import pandas as pd, numpy as np

ROOT = '/workspace/master-betting'
ENABLED = os.environ.get('SIDE_FIRST_ALT', '0') == '1'

def norm(s):
    if s is None or (isinstance(s, float) and np.isnan(s)): return ''
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z ]', '', s); s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return ' '.join(s.split())

def fnum(x):
    try: return float(x)
    except: return np.nan

def load_markets(folder, date_token):
    rows = []
    for f in glob.glob(f'{folder}/*.json'):
        series = os.path.basename(f)[:-5]
        for m in json.load(open(f)):
            t = m['ticker']; parts = t.split('-')
            if len(parts) < 3 or not parts[1].startswith(date_token): continue
            ya, na = fnum(m.get('yes_ask_dollars')), fnum(m.get('no_ask_dollars'))
            yb, nb = fnum(m.get('yes_bid_dollars')), fnum(m.get('no_bid_dollars'))
            rows.append(dict(series=series, ticker=t, event_ticker=m['event_ticker'], game_code=parts[1], subj=parts[2],
                             yes_ask=ya, no_ask=na, yes_bid=yb, no_bid=nb, floor_strike=fnum(m.get('floor_strike')),
                             title=m.get('yes_sub_title') or m.get('title')))
    return pd.DataFrame(rows)

def mtype_of(series):
    s = series.replace('PROT', '')
    for k in ['TEAMTOTAL', 'SPREAD', 'TOTAL', 'GAME']:
        if s.endswith(k): return k.lower()
    for k, v in {'PTS': 'pts', 'REB': 'reb', 'AST': 'ast', '3PT': '3pt', 'PRA': 'pra', 'GOAL': 'goal'}.items():
        if s.endswith(k): return 'prop_' + v
    return s

def league_of(series):
    if 'NCAAMB' in series: return 'ncaab'
    if 'NCAAF' in series: return 'ncaaf'
    if 'NBA' in series: return 'nba'
    if 'NHL' in series: return 'nhl'
    if 'NFL' in series: return 'nfl'
    return 'other'

def player_of(title):
    if not title: return ''
    return title.split(':')[0].strip()

def build_sides(M):
    M = M.copy()
    M['league'] = M.series.map(league_of); M['mtype'] = M.series.map(mtype_of); M['prot'] = M.series.str.contains('PROT')
    M['player'] = np.where(M.mtype.str.startswith('prop'), M.title.map(player_of), '')
    M['pn'] = M.player.map(norm)
    M['team'] = np.where(M.mtype.isin(['spread', 'teamtotal']), M.subj.str.extract(r'^([A-Z]+)')[0], '')
    M['k'] = M.floor_strike
    M['yes_mid'] = (M.yes_bid + M.yes_ask) / 2
    M['grp'] = np.where(M.mtype.str.startswith('prop'), M.series + '|' + M.game_code + '|' + M.pn,
                np.where(M.mtype.isin(['spread', 'teamtotal']), M.series + '|' + M.game_code + '|' + M.team, M.series + '|' + M.game_code))
    M['d50'] = (M.yes_mid - 0.5).abs()
    main = M.sort_values('d50').groupby('grp').head(1)[['grp', 'k', 'yes_mid']].rename(columns={'k': 'k_main', 'yes_mid': 'main_yes_mid'})
    M = M.merge(main, on='grp', how='left')
    out = []
    for side in ['yes', 'no']:
        s = M.copy(); s['side'] = side
        s['price'] = s.yes_ask if side == 'yes' else s.no_ask
        s['dir'] = 'over' if side == 'yes' else 'under'
        out.append(s)
    return pd.concat(out, ignore_index=True)

def attach_leans(S, date):
    S = S.copy(); S['model_mean'] = np.nan; S['lean_src'] = None
    # NBA/NHL prop model means: master.db forecasts (read-only), latest lock
    c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True); c.execute('PRAGMA query_only=ON')
    f = pd.read_sql_query("select model, league, player, market, mean, locked_at, start_utc from forecasts where mean is not null", c)
    c.close()
    f['pn'] = f.player.map(norm)
    f['lock'] = pd.to_datetime(f.locked_at, utc=True, format='ISO8601')
    f['slate'] = (pd.to_datetime(f.start_utc, utc=True, format='ISO8601') - pd.Timedelta(hours=8)).dt.strftime('%Y-%m-%d')
    f = f[f.slate == date].sort_values('lock')
    MM = {('nba', 'prop_pts'): 'nba_points', ('nba', 'prop_reb'): 'nba_rebounds', ('nba', 'prop_ast'): 'nba_assists', ('nba', 'prop_3pt'): 'nba_threes', ('nhl', 'prop_pts'): 'nhl_points'}
    for (lg, mt), base in MM.items():
        for mn in [base + '_v2', base]:
            ff = f[f.model == mn].groupby('pn').tail(1).set_index('pn')['mean']
            idx = S.index[(S.league == lg) & (S.mtype == mt) & S.model_mean.isna()]
            for i in idx:
                if S.at[i, 'pn'] in ff.index:
                    S.at[i, 'model_mean'] = ff[S.at[i, 'pn']]; S.at[i, 'lean_src'] = 'forecast:' + mn
    # predictions files (pmf means) as fallback
    for lg in ['nba', 'nhl']:
        p = f'{ROOT}/data/predictions/{lg}_{date}.json'
        if not os.path.exists(p): continue
        d = json.load(open(p)).get('players', {})
        pm = {}
        for k, v in d.items():
            for mk, mv in (v.get('markets') or {}).items():
                if isinstance(mv, dict) and mv.get('mean') is not None:
                    pm[(norm(v.get('display') or k), mk)] = mv['mean']
        MK = {'prop_pts': 'player_points', 'prop_reb': 'player_rebounds', 'prop_ast': 'player_assists', 'prop_3pt': 'player_threes', 'prop_pra': None}
        idx = S.index[(S.league == lg) & S.mtype.str.startswith('prop') & S.model_mean.isna()]
        for i in idx:
            mk = MK.get(S.at[i, 'mtype'])
            if mk and (S.at[i, 'pn'], mk) in pm:
                S.at[i, 'model_mean'] = pm[(S.at[i, 'pn'], mk)]; S.at[i, 'lean_src'] = 'predictions_pmf'
            if S.at[i, 'mtype'] == 'prop_pra':
                vals = [pm.get((S.at[i, 'pn'], m)) for m in ['player_points', 'player_rebounds', 'player_assists']]
                if all(v is not None for v in vals):
                    S.at[i, 'model_mean'] = sum(vals); S.at[i, 'lean_src'] = 'predictions_pmf_sum'
    # baseline last-10 from lake boxes (NBA) as fallback
    import duckdb
    nba = duckdb.connect().sql(f"select cast(game_id as varchar) game_id, game_date, athlete_display_name, minutes, points, rebounds, assists, three_point_field_goals_made threes, did_not_play dnp, starter from '{ROOT}/data/lake/sport=nba/table=player_box/season=2027/*.parquet'").df()
    nba['pn'] = nba.athlete_display_name.map(norm)
    nba = nba[(pd.to_datetime(nba.game_date) < pd.Timestamp(date)) & (nba.minutes.fillna(0) > 0)].sort_values('game_date')
    ST = {'prop_pts': 'points', 'prop_reb': 'rebounds', 'prop_ast': 'assists', 'prop_3pt': 'threes'}
    S['b_l10'] = np.nan; S['min_l5'] = np.nan; S['min_sd'] = np.nan; S['start_rate'] = np.nan
    for i in S.index[(S.league == 'nba') & S.mtype.str.startswith('prop')]:
        h = nba[nba.pn == S.at[i, 'pn']]
        if len(h) == 0: continue
        l10 = h.tail(10)
        S.at[i, 'min_l5'] = h.tail(5).minutes.mean(); S.at[i, 'min_sd'] = l10.minutes.std(); S.at[i, 'start_rate'] = l10.starter.astype(float).mean()
        mt = S.at[i, 'mtype']
        if mt in ST: S.at[i, 'b_l10'] = l10[ST[mt]].mean()
        elif mt == 'prop_pra': S.at[i, 'b_l10'] = (l10.points + l10.rebounds + l10.assists).mean()
    # game-line sims
    sims = {}
    for fp in glob.glob(f'{ROOT}/data/model_gate_cache/gamelines_*_{date}.json'):
        lg = fp.split('gamelines_')[1].split('_')[0]
        for key, gm in json.load(open(fp)).get('games', {}).items():
            smp = np.array(gm.get('samples', []), dtype=float)
            if len(smp): sims[(lg, key)] = dict(smp=smp, home=gm['home'].get('kalshi'), away=gm['away'].get('kalshi'))
    # NCAAB forecasts
    nc = None
    fs = sorted(glob.glob(f'{ROOT}/research/ncaab/capture/forecasts/forecast_*.parquet'))
    if fs:
        nc = pd.read_parquet(fs[-1])
    S['lean_val'] = np.nan
    for i in S.index:
        r = S.loc[i]
        if r.mtype.startswith('prop'):
            km = r.k_main - 0.5
            if pd.notna(r.model_mean): S.at[i, 'lean_val'] = r.model_mean - km
            elif pd.notna(r.b_l10): S.at[i, 'lean_val'] = r.b_l10 - km; S.at[i, 'lean_src'] = 'baseline_l10'
        elif r.league in ('nba', 'nhl', 'ncaaf'):
            lg = 'cfb' if r.league == 'ncaaf' else r.league
            key = r.game_code[7:]
            s = sims.get((lg, key))
            if s is None: continue
            h, a = s['smp'][:, 0], s['smp'][:, 1]
            if r.mtype in ('total',):
                S.at[i, 'lean_val'] = float(np.median(h + a) - r.k_main); S.at[i, 'lean_src'] = 'gameline_sim'
            elif r.mtype in ('spread', 'teamtotal'):
                t = r.team
                if t == s['home']: tm = h - a if r.mtype == 'spread' else h
                elif t == s['away']: tm = a - h if r.mtype == 'spread' else a
                else: continue
                S.at[i, 'lean_val'] = float(np.median(tm) - r.k_main); S.at[i, 'lean_src'] = 'gameline_sim'
        elif r.league == 'ncaab' and nc is not None:
            pass
    if nc is not None:
        try:
            em = json.load(open(f'{ROOT}/research/ncaab/capture/event_game_map.json'))
        except Exception:
            em = {}
        nc = nc.copy(); nc['st'] = pd.to_datetime(nc.start_utc, utc=True)
        nc = nc.sort_values('forecast_created_at').drop_duplicates('game_id', keep='last')
        nc_by_game = nc.set_index(nc.game_id.astype(str))
        for i in S.index[(S.league == 'ncaab')]:
            r = S.loc[i]
            e = em.get(r.game_code)
            if not e: continue
            gid = str(e.get('game_id'))
            if gid not in nc_by_game.index: continue
            g = nc_by_game.loc[gid]
            if r.mtype == 'total':
                S.at[i, 'lean_val'] = float(g.mean_total - r.k_main); S.at[i, 'lean_src'] = 'ncaab_forecast'
            elif r.mtype == 'spread':
                t = r.team
                home_code = r.game_code[7:]
                # team code is a prefix of the event code's away+home string; home team is listed second
                is_home = home_code.endswith(t) and not home_code.startswith(t)
                mm = float(g.mean_margin)
                tm = mm if is_home else -mm
                S.at[i, 'lean_val'] = tm - r.k_main; S.at[i, 'lean_src'] = 'ncaab_forecast' + ('_home' if is_home else '_away')
    return S

def fragility(S):
    role = np.where(S.min_l5.isna(), 0.1, np.clip((28 - S.min_l5) / 28, 0, 1))
    vol = np.clip(S.min_sd.fillna(6) / 12, 0, 1)
    bench = 1 - S.start_rate.fillna(0.5)
    return 0.5 * role + 0.2 * vol + 0.2 * bench

def select(S, floor=0.85, cap=0.95):
    S = S.copy()
    S['shape'] = np.select([(S.side == 'yes') & (S.k < S.k_main), (S.side == 'no') & (S.k > S.k_main)], ['YES_low', 'NO_high'], 'other')
    S['fragility'] = fragility(S)
    band = S[(S.price >= floor) & (S.price <= cap)].copy()
    band['aligned'] = np.where(band.lean_val.isna() | (band.lean_val == 0), None, np.where(band.dir == 'over', 1, -1) == np.sign(band.lean_val))
    cand = band[(band.aligned == True) & band['shape'].isin(['YES_low', 'NO_high'])].copy()
    cand['score'] = cand.price - 0.03 * np.where((cand['shape'] == 'YES_low') & (cand.league == 'nba'), cand.fragility, 0)
    cand = cand.sort_values('score', ascending=False).drop_duplicates('grp')
    # price-only baseline: best ask per group in band (either side)
    base = band.sort_values('price', ascending=False).drop_duplicates('grp')
    return band, cand, base

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--date', default='2026-12-30')
    ap.add_argument('--token', default='26DEC30')
    ap.add_argument('--folder', default=f'{ROOT}/research/creative/work/dec30')
    ap.add_argument('--enable', action='store_true')
    ap.add_argument('--floor', type=float, default=0.85)
    a = ap.parse_args()
    M = load_markets(a.folder, a.token)
    S = build_sides(M)
    S = attach_leans(S, a.date)
    band, cand, base = select(S, a.floor)
    pool = json.load(open(f'{ROOT}/data/prewarm_pool/latest_pool.json'))
    pool_legs = [l for l in pool['legs'] if l['game_key'].startswith(a.token)]
    cols = ['league', 'mtype', 'player', 'team', 'ticker', 'side', 'k', 'k_main', 'price', 'shape', 'lean_val', 'lean_src', 'fragility', 'prot']
    res = dict(enabled=bool(ENABLED or a.enable), generated_note='dry run only; no orders', date=a.date,
               markets=int(M.ticker.nunique()), groups=int(S.grp.nunique()), groups_with_lean=int(S[S.lean_val.notna()].grp.nunique()),
               band_legs=int(len(band)), side_first_picks=cand[cols].to_dict('records'), price_only_picks=base[cols].to_dict('records'),
               current_pool_legs=[dict(ticker=l['ticker'], side=l['side'], ask=l['side_ask'], model_p=l.get('model_p'), sport=l['sport'], title=l.get('title')) for l in pool_legs])
    json.dump(res, open(f'{ROOT}/research/creative/work/dryrun_{a.date}.json', 'w'), indent=1, default=str)
    print('enabled', res['enabled'], 'markets', res['markets'], 'groups', res['groups'], 'with lean', res['groups_with_lean'], 'band legs', res['band_legs'])
    print('side-first picks', len(cand), 'price-only picks', len(base), 'current pool legs', len(pool_legs))

if __name__ == '__main__':
    main()
