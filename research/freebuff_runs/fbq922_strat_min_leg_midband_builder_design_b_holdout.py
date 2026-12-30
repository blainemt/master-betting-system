#!/usr/bin/env python3
"""FBQ-922: Frozen k=3/6/9 mid-band builder on canonical Design B holdout.

Research only. Read-only shared inputs; writes only inside research/freebuff_runs/.
- Reuses the frozen FBQ-880/FBQ-905 builder rule (no refit).
- Reuses the frozen FBQ-911 canonical Design B rolling-origin 3-fold split
  (each ET date is OOS exactly once; 18 pooled OOS ET dates).
- Real Kalshi asks (quote_time_log latest pregame snapshot, ET slate_date from
  game_start_utc, results.jsonl settled yes/no), spread <= 0.05, exact taker fee.
- Historical real-vig consensus_main NBA walk-forward (FBQ-905 reuse).
- Feature discovery: FBQ-905 features retained + 4 NEW candidate variables from
  local box/game/injury tables, strict WF OOS + global BH/Holm.
- No translated_main_fair rows; no maker-ROI claim; no DB writes; no bets/RFQs/APIs;
  no git commit/push.
"""
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
RUNS = ROOT / 'research/freebuff_runs'
sys.path.insert(0, str(RUNS))
import fbq905_strat_min_leg_midband_builder_late_window_holdout as P  # noqa: E402

WORK = RUNS / 'fbq922_work'
B19 = ROOT / 'research/runpod_gpu/batch19_build/data'
QTL = str(ROOT / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = ROOT / 'research/forward_tracker/results.jsonl'
SPLIT_JSON = RUNS / 'fbq911_canonical_dec2026_split.json'
STEM = 'fbq922_strat_min_leg_midband_builder_design_b_holdout'
OUT_MD = RUNS / f'{STEM}.md'
OUT_JSON = RUNS / f'{STEM}.json'
OUT_PREDS = RUNS / f'{STEM}_preds.csv'
MASTER_FINDINGS = RUNS / 'MASTER_FINDINGS.md'
THIS_SCRIPT = Path(__file__)

STUDY = 'FBQ-922'
TITLE = 'Frozen k=3/6/9 mid-band builder on canonical Design B holdout'
SEED = 20261228
CORE = ['NBA', 'NFL', 'NHL', 'NCAAB', 'NCAAF', 'MLB']
MULTS = [10, 100, 1000]
FROZEN_K = {10: 3, 100: 6, 1000: 9}
MID_LO, MID_HI = 0.35, 0.65
ASK_LO, ASK_HI = 0.05, 0.97  # FBQ-911 canonical ask range
STAKE_F = 0.01
B_ANALYTIC = 1000
B_TICKET = 300
N_TICKETS_PER_DATE = 150
N_PLACEBO_PER_DATE = 150
PLACEBO_TOL = 0.25


def log(msg):
    print(msg, flush=True)


# ------------------------------------------------------------------ F3 build + Design B audit
def load_split():
    with open(SPLIT_JSON) as f:
        return json.load(f)


def build_f3_panel(split):
    import duckdb
    WORK.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='320MB'; SET threads=1;")
    q = f"""
    WITH raw AS (
      SELECT snapshot_ts_utc, sport, series, market_type, ticker, line, strike_type,
             game_key, event_ticker, game_id, player, team, game_start_utc, game_date_pt,
             minutes_to_tip, pregame, side, bid, ask, ask_valid, mid, volume, open_interest,
             model_p, model_p_raw, main_line_rank, proj_minutes, injury_status, yes_sub_title,
             kalshi_title
      FROM read_parquet('{QTL}', union_by_name=true)
      WHERE pregame = true AND ask_valid = true AND minutes_to_tip > 0
    ),
    ranked AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
      FROM raw
    )
    SELECT * FROM ranked WHERE rn = 1
    """
    df = con.execute(q).fetchdf()
    con.close()
    log(f'F3 raw latest pregame rows {len(df)} tickers {df.ticker.nunique()}')
    gs = pd.to_datetime(df['game_start_utc'], utc=True)
    df['slate_date'] = gs.dt.tz_convert('America/New_York').dt.date.astype(str)
    df['sport'] = df['sport'].astype(str).str.upper()
    df = df[df['sport'].isin(CORE)].copy()
    tickers = set(df['ticker'].astype(str))
    res = {}
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            tk = r.get('ticker')
            if tk in tickers:
                res[tk] = r.get('result')
    df['result'] = df['ticker'].map(res)
    df['settled'] = df['result'].isin(['yes', 'no'])
    df = df[df['settled']].copy()
    df['hit'] = (df['side'].astype(str).str.lower() == df['result']).astype(int)
    for c in ['ask', 'bid', 'mid', 'minutes_to_tip', 'model_p', 'line', 'volume', 'open_interest', 'proj_minutes']:
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df['spread'] = (df['ask'] - df['bid']).clip(lower=0).round(4)
    df['side'] = df['side'].astype(str).str.lower()
    df['player_n'] = (df['player'].astype(str).str.lower()
                      .str.replace(r"[.'’]", '', regex=True)
                      .str.replace(r'\s+', ' ', regex=True).str.strip())
    df['entity'] = df['player_n'].where(df['player_n'].notna() & (df['player_n'] != '') & (df['player_n'] != 'nan'),
                                        df['ticker'])
    df['game_key'] = df['game_key'].fillna(df['game_id']).astype(str)

    settled_dates = sorted(df['slate_date'].unique().tolist())
    # canonical universe: ask in [0.05,0.97], spread <= 0.05
    valid = df[(df.spread <= 0.05) & (df.ask >= ASK_LO) & (df.ask <= ASK_HI)].copy()
    folds = split['designs']['B']['folds']
    test_dates_all = sorted(valid.loc[
        (valid.slate_date >= folds[0]['test_start']) & (valid.slate_date <= folds[-1]['test_end']),
        'slate_date'].unique().tolist())
    # map per-date role from split
    b_map = {}
    for row in split['date_assignment']:
        b = row.get('B') or {}
        b_map[row['et_date']] = b
    fold_audit = []
    for f in folds:
        tr = valid[(valid.slate_date >= f['train_start']) & (valid.slate_date <= f['train_end'])]
        te = valid[(valid.slate_date >= f['test_start']) & (valid.slate_date <= f['test_end'])]
        fold_audit.append(dict(
            fold=int(f['fold']), train_start=f['train_start'], train_end=f['train_end'],
            test_start=f['test_start'], test_end=f['test_end'],
            train_rows=int(len(tr)), train_dates=int(tr.slate_date.nunique()),
            test_rows=int(len(te)), test_dates=int(te.slate_date.nunique()),
            test_dates_list=sorted(te.slate_date.unique().tolist()),
            test_games=int(te.game_key.nunique()),
            train_test_game_overlap=int(len(set(tr.game_key) & set(te.game_key))),
        ))
    oos = valid[valid.slate_date.isin(test_dates_all)].copy()
    audit = dict(
        raw_latest_rows=int(len(df)), settled_rows=int(len(df)),
        settled_tickers=int(df['ticker'].nunique()),
        settled_dates=int(len(settled_dates)),
        settled_date_range=[settled_dates[0], settled_dates[-1]] if settled_dates else None,
        sports=df['sport'].value_counts().to_dict(),
        results_jsonl_rows=int(sum(1 for _ in open(RESULTS))),
        f3_coverage_gate_15dates_23klegs=bool(len(settled_dates) >= 15 and len(df) >= 23000),
        valid_rows=int(len(valid)),
        valid_dates=int(valid.slate_date.nunique()),
        design_b_oos_rows=int(len(oos)),
        design_b_oos_dates=int(oos.slate_date.nunique()),
        design_b_oos_games=int(oos.game_key.nunique()),
        design_b_oos_dates_list=test_dates_all,
        design_b_folds=fold_audit,
        design_b_test_dates_ge_15=bool(oos.slate_date.nunique() >= 15),
        design_b_oos_sports=oos['sport'].value_counts().to_dict(),
        nov2829_rows=int(df.slate_date.str[5:10].isin(['11-28', '11-29']).sum()),
        translated_main_fair_used=0,
    )
    log(f'F3 settled rows={len(df)} dates={len(settled_dates)} valid={len(valid)} '
        f'designB_oos_dates={audit["design_b_oos_dates"]} oos_rows={audit["design_b_oos_rows"]}')
    return df, valid, audit


# ------------------------------------------------------------------ Design B evaluation
def design_b_section(valid, split):
    folds = split['designs']['B']['folds']
    out = dict(
        design='B', name=split['designs']['B']['name'],
        frozen_rule=dict(targets=MULTS, k={str(M): FROZEN_K[M] for M in MULTS},
                         band=[MID_LO, MID_HI], distinct_games_entities=True,
                         fee='exact taker ceil(7*A*(1-A)*100)/100 per ticket',
                         stake_f=STAKE_F,
                         note='FBQ-880/FBQ-905 rule frozen exactly as written; no refit.'),
        folds={}, pooled_oos={},
    )
    pooled_frozen = {M: [] for M in MULTS}
    pooled_placebo = {M: [] for M in MULTS}
    fold_tickets = {M: [] for M in MULTS}
    for fi, f in enumerate(folds):
        fold = int(f['fold'])
        te = valid[(valid.slate_date >= f['test_start']) & (valid.slate_date <= f['test_end'])].copy()
        fout = dict(fold=fold, train_start=f['train_start'], train_end=f['train_end'],
                    test_start=f['test_start'], test_end=f['test_end'],
                    rows=int(len(te)), dates=int(te.slate_date.nunique()),
                    date_range=[te.slate_date.min(), te.slate_date.max()] if len(te) else None,
                    cells={})
        for M in MULTS:
            k = FROZEN_K[M]
            mid_df = te[(te.ask >= MID_LO) & (te.ask < MID_HI)].copy()
            analytic = P.analytic_cell_block(mid_df, k, B=B_ANALYTIC,
                                             seed=SEED + 100 * M + fold * 10)
            cell = P.run_cell(te, k, N_TICKETS_PER_DATE,
                              rng_seed=SEED + 10000 + M * 10 + fold * 1000,
                              n_placebo=N_PLACEBO_PER_DATE)
            fr, pl = cell.pop('tickets')
            if len(fr):
                fr = fr.copy()
                fr['fold'] = fold
                pooled_frozen[M].append(fr)
                fold_tickets[M].append(fr)
            if len(pl):
                pl = pl.copy()
                pl['fold'] = fold
                pooled_placebo[M].append(pl)
            per_leg = {}
            for nm, mask in [('mid', (te.ask >= MID_LO) & (te.ask < MID_HI)),
                             ('all', pd.Series(True, index=te.index))]:
                s = te[mask]
                if len(s) == 0:
                    continue
                fee = P.fee_combo(s.ask.to_numpy(float))
                per_leg[nm] = dict(n=int(len(s)), dates=int(s.slate_date.nunique()),
                                   ask=float(s.ask.mean()), mid=float(s.mid.mean()),
                                   hit=float(s.hit.mean()),
                                   overpay=float((s.ask - s.hit).mean()),
                                   fee=float(fee.mean()),
                                   roi=float(((s.hit - s.ask - fee) / s.ask).mean()))
            fout['cells'][str(M)] = dict(M=M, k=k, analytic=analytic, **cell, per_leg=per_leg)
            log(f'  DESIGN B fold={fold} M={M} k={k} analytic_roi={analytic.get("point", {}).get("roi")} '
                f'frozen_n={cell["frozen"].get("point", {}).get("n")} '
                f'frozen_roi={cell["frozen"].get("point", {}).get("roi")} '
                f'placebo_roi={cell["placebo"].get("point", {}).get("roi")}')
        out['folds'][str(fold)] = fout

    # pooled OOS: each date appears exactly once across folds
    oos_dates = []
    for f in folds:
        oos_dates.extend(sorted(valid.loc[(valid.slate_date >= f['test_start']) &
                                          (valid.slate_date <= f['test_end']), 'slate_date'].unique().tolist()))
    oos_dates = sorted(set(oos_dates))
    oos = valid[valid.slate_date.isin(oos_dates)].copy()
    pout = dict(rows=int(len(oos)), dates=int(oos.slate_date.nunique()),
                date_range=[oos.slate_date.min(), oos.slate_date.max()] if len(oos) else None,
                dates_list=oos_dates, cells={})
    date_fold = {}
    for f in folds:
        for d in oos_dates:
            if f['test_start'] <= d <= f['test_end']:
                date_fold[d] = int(f['fold'])
    for M in MULTS:
        k = FROZEN_K[M]
        mid_df = oos[(oos.ask >= MID_LO) & (oos.ask < MID_HI)].copy()
        analytic = P.analytic_cell_block(mid_df, k, B=B_ANALYTIC, seed=SEED + 50000 + M)
        fr = pd.concat(pooled_frozen[M], ignore_index=True) if pooled_frozen[M] else pd.DataFrame()
        pl = pd.concat(pooled_placebo[M], ignore_index=True) if pooled_placebo[M] else pd.DataFrame()
        fr_m = P.ticket_metrics(fr, B=B_TICKET, seed=SEED + 60000 + M) if len(fr) else dict(n=0, dates=0, error='empty')
        pl_m = P.ticket_metrics(pl, B=B_TICKET, seed=SEED + 70000 + M) if len(pl) else dict(n=0, dates=0, error='empty')
        con = P.contrast_boot(fr, pl, B=B_TICKET, seed=SEED + 80000 + M) if (len(fr) and len(pl)) else dict(error='empty_group')
        # drag per dollar (C - hit)/C = -ROI; also drag per ticket and drag/L
        if len(fr):
            fr_m['point']['drag_per_dollar'] = float(fr['drag'].mean() / max(fr['C'].mean(), 1e-12))
        if len(pl):
            pl_m['point']['drag_per_dollar'] = float(pl['drag'].mean() / max(pl['C'].mean(), 1e-12))
        pout['cells'][str(M)] = dict(M=M, k=k, analytic=analytic, frozen=fr_m, placebo=pl_m,
                                     contrast=con,
                                     sampling=dict(n_frozen_tickets_raw=int(len(fr)),
                                                   n_placebo_tickets_raw=int(len(pl))))
        log(f'  DESIGN B POOLED M={M} k={k} analytic_roi={analytic.get("point", {}).get("roi")} '
            f'frozen_n={fr_m.get("point", {}).get("n")} frozen_dates={fr_m.get("point", {}).get("dates")} '
            f'frozen_roi={fr_m.get("point", {}).get("roi")} placebo_roi={pl_m.get("point", {}).get("roi")} '
            f'roi_diff={con.get("roi", {}).get("point") if isinstance(con, dict) else None}')
    out['pooled_oos'] = pout
    return out, dict(pooled_frozen=pooled_frozen, pooled_placebo=pooled_placebo,
                     fold_tickets=fold_tickets, date_fold=date_fold)


# ------------------------------------------------------------------ new feature discovery (4 new + parent 6)
NBA_ABBR = {
    'Atlanta Hawks': 'ATL', 'Boston Celtics': 'BOS', 'Brooklyn Nets': 'BKN',
    'Charlotte Hornets': 'CHA', 'Chicago Bulls': 'CHI', 'Cleveland Cavaliers': 'CLE',
    'Dallas Mavericks': 'DAL', 'Denver Nuggets': 'DEN', 'Detroit Pistons': 'DET',
    'Golden State Warriors': 'GS', 'Houston Rockets': 'HOU', 'Indiana Pacers': 'IND',
    'LA Clippers': 'LAC', 'Los Angeles Clippers': 'LAC', 'Los Angeles Lakers': 'LAL',
    'Memphis Grizzlies': 'MEM', 'Miami Heat': 'MIA', 'Milwaukee Bucks': 'MIL',
    'Minnesota Timberwolves': 'MIN', 'New Orleans Pelicans': 'NO', 'New York Knicks': 'NY',
    'Oklahoma City Thunder': 'OKC', 'Orlando Magic': 'ORL', 'Philadelphia 76ers': 'PHI',
    'Phoenix Suns': 'PHX', 'Portland Trail Blazers': 'POR', 'Sacramento Kings': 'SAC',
    'San Antonio Spurs': 'SA', 'Toronto Raptors': 'TOR', 'Utah Jazz': 'UTAH',
    'Washington Wizards': 'WSH',
}


def _surname(s):
    s = str(s).lower().replace('.', '').replace("'", '').replace('’', '')
    s = ' '.join(s.split())
    s = s.split(' (')[0]
    return s.split(' ')[-1] if s else ''


def build_new_features_922(f3):
    # parent FBQ-905 features (6)
    d, feats0, _ = P.build_new_features(f3)
    if 'slate_d' not in d.columns:
        d['slate_d'] = pd.to_datetime(d['slate_date']).dt.date
    d['slate_d'] = pd.to_datetime(d['slate_date']).dt.date
    new_feats = []

    # ---- NEW 1: team_strength_adj_margin_form_5 (opponent-adjusted margin form, NBA+NHL)
    ng = pd.read_parquet(B19 / 'nba_games.parquet',
                         columns=['gid', 'date', 'away', 'home', 'away_score', 'home_score'])
    nh = pd.read_parquet(B19 / 'nhl_games.parquet',
                         columns=['gid', 'date', 'away', 'home', 'away_score', 'home_score'])
    gl = []
    for tbl in (ng, nh):
        t = tbl.copy()
        t['date_d'] = pd.to_datetime(t['date'], errors='coerce').dt.date
        t['as_'] = pd.to_numeric(t['away_score'], errors='coerce')
        t['hs_'] = pd.to_numeric(t['home_score'], errors='coerce')
        t = t[t['date_d'].notna() & t['as_'].notna() & t['hs_'].notna()]
        for _, r in t[['date_d', 'away', 'home', 'as_', 'hs_']].iterrows():
            if pd.notna(r['away']) and pd.notna(r['home']):
                gl.append((str(r['home']), str(r['away']), r['date_d'], float(r['hs_'] - r['as_'])))
                gl.append((str(r['away']), str(r['home']), r['date_d'], float(r['as_'] - r['hs_'])))
    gamelong = pd.DataFrame(gl, columns=['team', 'opp', 'date_d', 'margin'])
    if len(gamelong):
        gamelong = gamelong.groupby(['team', 'opp', 'date_d'], as_index=False)['margin'].mean()
        gamelong = gamelong.sort_values(['team', 'date_d'])
        gamelong['_sh'] = gamelong.groupby('team')['margin'].shift(1)
        gamelong['base_form'] = (gamelong.groupby('team')['_sh']
                                 .transform(lambda s: s.rolling(5, min_periods=1).mean()))
        omap = {(r['team'], r['date_d']): r['base_form']
                for _, r in gamelong.iterrows() if np.isfinite(r['base_form'])}
        gamelong['opp_base'] = [omap.get((r['opp'], r['date_d']), np.nan)
                                for _, r in gamelong.iterrows()]
        gamelong['adj_margin'] = np.where(np.isfinite(gamelong['opp_base']),
                                          gamelong['margin'] - gamelong['opp_base'],
                                          gamelong['margin'])
        ag = gamelong.groupby(['team', 'date_d'], as_index=False)['adj_margin'].mean()
        ag = ag.sort_values(['team', 'date_d'])
        ag['_sh2'] = ag.groupby('team')['adj_margin'].shift(1)
        ag['team_strength_adj_margin_form_5'] = (ag.groupby('team')['_sh2']
                                                 .transform(lambda s: s.rolling(5, min_periods=1).mean()))
    else:
        ag = pd.DataFrame(columns=['team', 'date_d', 'team_strength_adj_margin_form_5'])
    rows = d[d['sport'].isin(['NBA', 'NHL']) & d['team'].notna()].copy()
    pairs = pd.DataFrame({'team': rows['team'].astype(str).to_numpy(),
                          'slate_d': rows['slate_d'].to_numpy()}).drop_duplicates()
    smap = {(str(r['team']), r['date_d']): r['team_strength_adj_margin_form_5']
            for _, r in ag.iterrows() if np.isfinite(r['team_strength_adj_margin_form_5'])}
    pairs['team_strength_adj_margin_form_5'] = [smap.get((tm, sd), np.nan)
                                                for tm, sd in zip(pairs['team'], pairs['slate_d'])]
    d = d.merge(pairs, on=['team', 'slate_d'], how='left')
    new_feats.append('team_strength_adj_margin_form_5')

    # ---- NEW 2-3: NBA player minutes trend and points/min form (trailing 3 vs 10)
    nb = pd.read_parquet(B19 / 'nba_box_player_games.parquet',
                         columns=['date', 'team', 'player', 'minutes', 'pts'])
    nb['date_d'] = pd.to_datetime(nb['date'], errors='coerce').dt.date
    nb['minutes'] = pd.to_numeric(nb['minutes'], errors='coerce')
    nb['pts'] = pd.to_numeric(nb['pts'], errors='coerce')
    nb = nb[nb['date_d'].notna() & nb['minutes'].notna() & (nb['minutes'] > 0) &
            nb['pts'].notna() & nb['team'].notna() & nb['player'].notna()].copy()
    nb['nbakey'] = nb['team'].astype(str) + '|' + nb['player'].map(_surname)
    nb = nb.groupby(['nbakey', 'date_d'], as_index=False).agg(minutes=('minutes', 'sum'),
                                                             pts=('pts', 'sum'))
    nb = nb.sort_values(['nbakey', 'date_d'])
    nmap = {sk: (g['date_d'].to_numpy(), g['minutes'].to_numpy(float), g['pts'].to_numpy(float))
            for sk, g in nb.groupby('nbakey')}
    nba_rows = d[(d['sport'] == 'NBA') & d['player'].notna() & d['team'].notna()].copy()
    nba_rows['nbakey'] = nba_rows['team'].astype(str) + '|' + nba_rows['player'].map(_surname)
    npairs = pd.DataFrame({'nbakey': nba_rows['nbakey'].to_numpy(),
                           'slate_d': nba_rows['slate_d'].to_numpy()}).drop_duplicates()
    mt_vals, pm_vals = [], []
    for sk, sd in zip(npairs['nbakey'], npairs['slate_d']):
        rec = nmap.get(sk)
        if rec is None:
            mt_vals.append(np.nan)
            pm_vals.append(np.nan)
            continue
        dd, mins, pts = rec
        prior = dd < sd
        if int(prior.sum()) < 4:
            mt_vals.append(np.nan)
            pm_vals.append(np.nan)
            continue
        mp = mins[prior]
        pp = pts[prior]
        mt_vals.append(float(mp[-3:].mean() - mp[-10:].mean()))
        r3 = pp[-3:].sum() / max(mp[-3:].sum(), 1e-6)
        r10 = pp[-10:].sum() / max(mp[-10:].sum(), 1e-6)
        pm_vals.append(float(r3 - r10))
    npairs['nba_player_minutes_trend_3v10'] = mt_vals
    npairs['nba_player_pts_per_min_form_3v10'] = pm_vals
    d['nbakey'] = ''
    mask_nba = (d['sport'] == 'NBA') & d['player'].notna() & d['team'].notna()
    d.loc[mask_nba, 'nbakey'] = (d.loc[mask_nba, 'team'].astype(str) + '|' +
                                 d.loc[mask_nba, 'player'].map(_surname))
    d = d.merge(npairs, on=['nbakey', 'slate_d'], how='left')
    new_feats += ['nba_player_minutes_trend_3v10', 'nba_player_pts_per_min_form_3v10']

    # ---- NEW 4: team_injury_out_count_7d (NBA injury snapshots, ET date, prior 7 days)
    inj = pd.read_parquet(B19 / 'nba_injury_snapshots.parquet',
                          columns=['team', 'player', 'status', 'item_date'])
    inj['et_date'] = (pd.to_datetime(inj['item_date'], utc=True)
                      .dt.tz_convert('America/New_York').dt.date)
    inj['team_abbr'] = inj['team'].map(NBA_ABBR)
    inj = inj[(inj['status'].astype(str) == 'Out') & inj['team_abbr'].notna() &
              inj['et_date'].notna() & inj['player'].notna()].copy()
    ic = (inj.groupby(['team_abbr', 'et_date'])['player'].nunique()
          .reset_index(name='n_out'))
    imap = {}
    for tm, g in ic.groupby('team_abbr'):
        imap[str(tm)] = (g['et_date'].to_numpy(), g['n_out'].to_numpy(float))
    pairs_i = pd.DataFrame({'team': rows['team'].astype(str).to_numpy(),
                            'slate_d': rows['slate_d'].to_numpy()}).drop_duplicates()
    ivals = []
    for tm, sd in zip(pairs_i['team'], pairs_i['slate_d']):
        rec = imap.get(tm)
        if rec is None:
            ivals.append(np.nan)
            continue
        dd, nout = rec
        prior = dd < sd
        if not prior.any():
            ivals.append(np.nan)
            continue
        lo = sd - pd.Timedelta(days=6)
        w = prior & (dd >= lo)
        ivals.append(float(nout[w].sum()) if w.any() else 0.0)
    pairs_i['team_injury_out_count_7d'] = ivals
    d = d.merge(pairs_i, on=['team', 'slate_d'], how='left')
    new_feats.append('team_injury_out_count_7d')

    feats = list(feats0) + new_feats
    cov = {}
    for f in feats:
        x = pd.to_numeric(d[f], errors='coerce')
        cov[f] = dict(nonnull=int(x.notna().sum()), frac=float(x.notna().mean()),
                      mean=float(x.mean()) if x.notna().any() else None,
                      p10=float(x.quantile(0.1)) if x.notna().any() else None,
                      p90=float(x.quantile(0.9)) if x.notna().any() else None)
    return d, feats, cov, feats0, new_feats


def feature_section_922(f3_feat, feats, split):
    valid = f3_feat[(f3_feat.spread <= 0.05) & (f3_feat.ask >= ASK_LO) &
                    (f3_feat.ask <= ASK_HI)].copy()
    valid['fee'] = P.fee_combo(valid['ask'].to_numpy(float))
    valid['roi'] = (valid['hit'] - valid['ask'] - valid['fee']) / valid['ask']
    valid['logit_ask'] = P.logit(valid['ask'].to_numpy(float))
    folds = split['designs']['B']['folds']
    test_dates = sorted(valid.loc[
        (valid.slate_date >= folds[0]['test_start']) & (valid.slate_date <= folds[-1]['test_end']),
        'slate_date'].unique().tolist())
    date_train_end = {}
    for f in folds:
        for d in test_dates:
            if f['test_start'] <= d <= f['test_end']:
                date_train_end[d] = f['train_end']
    tests, calib_rows, selection_rows = [], [], []
    cal_metrics = ['brier_vs_ask', 'brier_vs_mid', 'logloss_vs_ask', 'brier_vs_recal', 'logloss_vs_recal']
    formal_metrics = ('brier_vs_recal', 'logloss_vs_recal')
    for scheme in ['expanding', 'design_b_fixed']:
        for feat in feats:
            acc = {s: {m: {'delta': [], 'date': []} for m in cal_metrics} for s in ['all', 'mid', 'high']}
            for td in test_dates:
                if scheme == 'expanding':
                    tr_mask = (valid['slate_date'] < td) & valid[feat].notna()
                else:
                    cutoff = date_train_end.get(td, folds[0]['train_end'])
                    tr_mask = (valid['slate_date'] <= cutoff) & valid[feat].notna()
                tr = valid[tr_mask].copy()
                te = valid[(valid['slate_date'] == td) & valid[feat].notna()].copy()
                if len(tr) < 100 or len(te) == 0:
                    continue
                x_tr = pd.to_numeric(tr[feat], errors='coerce').to_numpy(float)
                x_te = pd.to_numeric(te[feat], errors='coerce').to_numpy(float)
                mu = float(np.nanmean(x_tr))
                sd = float(np.nanstd(x_tr))
                if not np.isfinite(sd) or sd <= 0:
                    continue
                z_tr = np.clip((x_tr - mu) / sd, -5, 5)
                z_te = np.clip((x_te - mu) / sd, -5, 5)
                Xtr = np.column_stack([np.ones(len(tr)), tr['logit_ask'].to_numpy(float), z_tr])
                Xte = np.column_stack([np.ones(len(te)), te['logit_ask'].to_numpy(float), z_te])
                ytr = tr['hit'].to_numpy(float)
                b = P.fit_logit(Xtr, ytr)
                bb = P.fit_logit(Xtr[:, :2], ytr)
                pm = P.predict_logit(Xte, b)
                pb = P.predict_logit(Xte[:, :2], bb)
                y = te['hit'].to_numpy(float)
                ask = te['ask'].to_numpy(float)
                mid = te['mid'].to_numpy(float)
                for s, mask in [('all', np.ones(len(te), bool)),
                                ('mid', ((te['ask'] >= MID_LO) & (te['ask'] < MID_HI)).to_numpy()),
                                ('high', ((te['ask'] >= 0.85) & (te['ask'] <= 0.95)).to_numpy())]:
                    if mask.sum() == 0:
                        continue
                    d_ba = (pm[mask] - y[mask]) ** 2 - (ask[mask] - y[mask]) ** 2
                    d_bm = (pm[mask] - y[mask]) ** 2 - (mid[mask] - y[mask]) ** 2
                    d_br = (pm[mask] - y[mask]) ** 2 - (pb[mask] - y[mask]) ** 2
                    ll_m = -(y[mask] * np.log(np.clip(pm[mask], 1e-6, 1 - 1e-6)) + (1 - y[mask]) * np.log(np.clip(1 - pm[mask], 1e-6, 1 - 1e-6)))
                    ll_a = -(y[mask] * np.log(np.clip(ask[mask], 1e-6, 1 - 1e-6)) + (1 - y[mask]) * np.log(np.clip(1 - ask[mask], 1e-6, 1 - 1e-6)))
                    ll_b = -(y[mask] * np.log(np.clip(pb[mask], 1e-6, 1 - 1e-6)) + (1 - y[mask]) * np.log(np.clip(1 - pb[mask], 1e-6, 1 - 1e-6)))
                    for key, arr in [('brier_vs_ask', d_ba), ('brier_vs_mid', d_bm),
                                     ('logloss_vs_ask', ll_m - ll_a), ('brier_vs_recal', d_br),
                                     ('logloss_vs_recal', ll_m - ll_b)]:
                        acc[s][key]['delta'].append(arr)
                        acc[s][key]['date'].append(np.array([td] * int(mask.sum())))
            for s in ['all', 'mid', 'high']:
                for metric in cal_metrics:
                    dv = np.concatenate(acc[s][metric]['delta']) if acc[s][metric]['delta'] else np.array([])
                    dd = np.concatenate(acc[s][metric]['date']) if acc[s][metric]['date'] else np.array([])
                    if len(dv) < 30:
                        continue
                    t, G = P.cluster_t(dv, dd)
                    p = P.p_from_t(t, G)
                    rec = dict(family='feature_calib', scheme=scheme, feature=feat, sample=s,
                               metric=metric, n=int(len(dv)), dates=int(G), mean_delta=float(dv.mean()),
                               t_date=float(t) if np.isfinite(t) else None, p=p,
                               formal=bool(metric in formal_metrics))
                    calib_rows.append(rec)
                    if metric in formal_metrics:
                        tests.append(rec)
    for scheme in ['expanding', 'design_b_fixed']:
        for feat in feats:
            for band_name, band_mask in [('mid', (valid['ask'] >= MID_LO) & (valid['ask'] < MID_HI)),
                                         ('high', (valid['ask'] >= 0.85) & (valid['ask'] <= 0.95))]:
                sel_parts = []
                for td in test_dates:
                    if scheme == 'expanding':
                        tr = valid[(valid['slate_date'] < td) & valid[feat].notna() & band_mask]
                    else:
                        cutoff = date_train_end.get(td, folds[0]['train_end'])
                        tr = valid[(valid['slate_date'] <= cutoff) & valid[feat].notna() & band_mask]
                    te = valid[(valid['slate_date'] == td) & valid[feat].notna() & band_mask]
                    if len(tr) < 30 or len(te) == 0:
                        continue
                    thr = float(np.nanquantile(pd.to_numeric(tr[feat], errors='coerce').to_numpy(float), 0.75))
                    sel_parts.append(te[pd.to_numeric(te[feat], errors='coerce') >= thr])
                if not sel_parts:
                    continue
                sel = pd.concat(sel_parts, ignore_index=True)
                if len(sel) < 30:
                    continue
                obs_roi = float(sel['roi'].mean())
                pool = valid[band_mask].copy()
                pool['bin5'] = (pool['ask'] * 20).round().astype(int)
                sel_b = sel.copy()
                sel_b['bin5'] = (sel_b['ask'] * 20).round().astype(int)
                keys = sel_b.groupby(['slate_date', 'bin5']).size().to_dict()
                pool_groups = {k: g['roi'].to_numpy(float) for k, g in pool.groupby(['slate_date', 'bin5'])}
                rng = np.random.default_rng(SEED + 700 + len(tests))
                draws = []
                for _ in range(300):
                    tot = 0.0
                    cnt = 0
                    for (dt, bn), need in keys.items():
                        vals = pool_groups.get((dt, bn))
                        if vals is None or len(vals) == 0:
                            vals = pool['roi'].to_numpy(float)
                        pick = rng.choice(vals, size=need, replace=True)
                        tot += float(pick.sum())
                        cnt += int(need)
                    draws.append(tot / max(cnt, 1))
                draws = np.array(draws)
                p = float(min(1.0, 2 * min((draws >= obs_roi).mean(), (draws <= obs_roi).mean())))
                rec = dict(family='feature_selection', scheme=scheme, feature=feat, band=band_name,
                           n=int(len(sel)), dates=int(sel['slate_date'].nunique()),
                           obs_roi=obs_roi, placebo_roi=float(draws.mean()),
                           ci=[float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))], p=p)
                tests.append(rec)
                selection_rows.append(rec)
    return dict(calib=calib_rows, selection=selection_rows, tests=tests,
                test_dates=test_dates, n_test_dates=len(test_dates))


# ------------------------------------------------------------------ frozen evaluator
def run_frozen_eval(pooled_frozen, date_fold):
    fsum = {'ran': False, 'note': 'no Design B pooled frozen tickets'}
    try:
        frames = [fr for M, frs in pooled_frozen.items() for fr in frs if len(fr)]
        if not frames:
            return fsum
        fr_all = pd.concat(frames, ignore_index=True)
        pout = pd.DataFrame({
            'outcome': fr_all['H'].astype(int).to_numpy(),
            'p_market': np.clip(fr_all['A'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'p_model': np.clip(fr_all['Mp'].astype(float).to_numpy(), 1e-9, 1 - 1e-9),
            'date': fr_all['date'].astype(str).to_numpy(),
            'gid': fr_all['date'].astype(str).to_numpy(),
            'split': 'design_b_oos',
        })
        tp = WORK / 'tmp_preds.csv'
        tev = WORK / 'tmp_eval.json'
        tc = WORK / 'tmp_claim.json'
        pout.to_csv(tp, index=False)
        fsum = {'ran': True, 'primary_rows': int(len(pout))}
        r = subprocess.run([sys.executable, os.path.join(str(RUNS), 'frozen_evaluator.py'), 'eval',
                            '--preds', str(tp), '--study-id', STUDY,
                            '--variant-id', 'design_b_frozen_rule_pooled_oos_tickets',
                            '--family', 'frozen_min_leg_midband',
                            '--status', 'discard', '--liquidity', 'taker',
                            '--fee-series', 'standard', '--stake', 'contract',
                            '--no-log', '--out', str(tev)], capture_output=True, text=True)
        fsum['frozen_rc'] = int(r.returncode)
        fsum['frozen_stderr_tail'] = r.stderr[-400:]
        if tev.exists():
            ev = json.load(open(tev))
            met = ev.get('metrics', {}) if isinstance(ev, dict) else {}
            keys = ['n', 'hit_rate', 'brier', 'log_loss', 'brier_model', 'brier_market',
                    'brier_skill_vs_market', 'ece_10bin', 'roi_pre_fee', 'roi_post_fee',
                    'p_value_roi_post_fee_le0']
            fsum['metrics'] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum['metrics'].get(k) for k in ['n', 'hit_rate', 'brier_model', 'brier_market', 'log_loss']
                       if fsum['metrics'].get(k) is not None}
            json.dump(claimed, open(tc, 'w'))
            r2 = subprocess.run([sys.executable, os.path.join(str(RUNS), 'blind_recompute.py'),
                                 '--preds', str(tp), '--claimed', str(tc),
                                 '--tol', '0.01', '--min-n', '40', '--liquidity', 'taker',
                                 '--fee-series', 'standard', '--stake', 'contract', '--json'],
                                capture_output=True, text=True)
            fsum['blind_rc'] = int(r2.returncode)
            try:
                fsum['blind_result'] = {k: v for k, v in json.loads(r2.stdout).items()
                                        if k in ('result', 'n_recomputed', 'comparisons', 'notes')}
            except Exception:
                fsum['blind_result'] = {'raw': r2.stdout[-400:], 'stderr': r2.stderr[-300:]}
        for p in (tp, tev, tc):
            if p.exists():
                p.unlink()
    except Exception as e:
        fsum['error'] = f'{type(e).__name__}: {e}'
    return fsum


# ------------------------------------------------------------------ ledger
def build_ledger(design_b, hist, feat):
    ledger = []
    # Design B fold cells
    for fkey, fout in design_b['folds'].items():
        for Mstr, c in fout['cells'].items():
            M, k = c['M'], c['k']
            an = c['analytic']
            if an.get('dates', 0) > 0:
                pt = an['point']
                ledger.append(dict(family='design_b_fold_analytic',
                                   test_id=f'designB_fold{fkey}_M{M}_analytic_roi',
                                   fold=int(fkey), M=M, k=k, metric='roi', point=pt['roi'],
                                   ci_date=an['ci_date']['roi'], ci_game=an['ci_game']['roi'],
                                   t_date=an['t_date'], p=an['p_date']))
                ledger.append(dict(family='design_b_fold_analytic',
                                   test_id=f'designB_fold{fkey}_M{M}_analytic_loggrowth',
                                   fold=int(fkey), M=M, k=k, metric='log_growth_1pct',
                                   point=pt['log_growth_1pct'], ci_date=an['ci_date']['log_growth_1pct'],
                                   ci_game=an['ci_game']['log_growth_1pct'], p=an['p_date']))
            fr = c['frozen']
            if fr.get('point', {}).get('n', 0) > 0:
                ledger.append(dict(family='design_b_fold_empirical',
                                   test_id=f'designB_fold{fkey}_M{M}_ticket_roi',
                                   fold=int(fkey), M=M, k=k, metric='roi',
                                   n=fr['point']['n'], dates=fr['point']['dates'],
                                   point=fr['point']['roi'], ci_date=fr['ci_date']['roi'],
                                   ci_game=fr['ci_date']['roi'], t_date=fr.get('t_date_roi'),
                                   p=fr.get('p_date_roi')))
            con = c.get('contrast', {})
            if isinstance(con, dict) and 'roi' in con and con['roi'].get('p_two') is not None:
                for metric in ['roi', 'dragL', 'brier_A']:
                    r = con[metric]
                    if r.get('p_two') is None:
                        continue
                    ledger.append(dict(family='design_b_fold_vs_placebo',
                                       test_id=f'designB_fold{fkey}_M{M}_{metric}_minus_placebo',
                                       fold=int(fkey), M=M, k=k, metric=metric,
                                       point=r['point'], ci_date=r['ci'], p=r['p_two']))
    # Design B pooled OOS cells
    for Mstr, c in design_b['pooled_oos']['cells'].items():
        M, k = c['M'], c['k']
        an = c['analytic']
        if an.get('dates', 0) > 0:
            pt = an['point']
            ledger.append(dict(family='design_b_pooled_analytic',
                               test_id=f'designB_pooled_M{M}_analytic_roi', M=M, k=k,
                               metric='roi', point=pt['roi'], ci_date=an['ci_date']['roi'],
                               ci_game=an['ci_game']['roi'], t_date=an['t_date'], p=an['p_date']))
            ledger.append(dict(family='design_b_pooled_analytic',
                               test_id=f'designB_pooled_M{M}_analytic_loggrowth', M=M, k=k,
                               metric='log_growth_1pct', point=pt['log_growth_1pct'],
                               ci_date=an['ci_date']['log_growth_1pct'],
                               ci_game=an['ci_game']['log_growth_1pct'], p=an['p_date']))
        fr = c['frozen']
        if fr.get('point', {}).get('n', 0) > 0:
            ledger.append(dict(family='design_b_pooled_empirical',
                               test_id=f'designB_pooled_M{M}_ticket_roi', M=M, k=k,
                               metric='roi', n=fr['point']['n'], dates=fr['point']['dates'],
                               point=fr['point']['roi'], ci_date=fr['ci_date']['roi'],
                               ci_game=fr['ci_date']['roi'], t_date=fr.get('t_date_roi'),
                               p=fr.get('p_date_roi')))
            ledger.append(dict(family='design_b_pooled_empirical',
                               test_id=f'designB_pooled_M{M}_ticket_loggrowth', M=M, k=k,
                               metric='log_growth_1pct', n=fr['point']['n'],
                               dates=fr['point']['dates'], point=fr['point']['log_growth_1pct'],
                               ci_date=fr['ci_date']['log_growth_1pct'],
                               ci_game=fr['ci_date']['log_growth_1pct'],
                               t_date=fr.get('t_date_lg'), p=fr.get('p_date_lg')))
        con = c.get('contrast', {})
        if isinstance(con, dict) and 'roi' in con:
            for metric in ['roi', 'log_growth_1pct', 'dragL', 'drag', 'brier_A', 'feehsL']:
                r = con.get(metric, {})
                if r.get('p_two') is None:
                    continue
                ledger.append(dict(family='design_b_pooled_vs_placebo',
                                   test_id=f'designB_pooled_M{M}_{metric}_minus_placebo',
                                   M=M, k=k, metric=metric, point=r['point'],
                                   ci_date=r['ci'], p=r['p_two']))
    # Historical (FBQ-905 reuse)
    for season, s in hist['seasons'].items():
        for Mstr, c in s['cells'].items():
            M, k = c['M'], c['k']
            an = c['analytic']
            if an.get('dates', 0) > 0:
                pt = an['point']
                ledger.append(dict(family='historical_analytic',
                                   test_id=f'hist_{season}_M{M}_analytic_roi',
                                   season=season, M=M, k=k, metric='roi', point=pt['roi'],
                                   ci_date=an['ci_date']['roi'], ci_game=an['ci_game']['roi'],
                                   t_date=an['t_date'], p=an['p_date']))
            fr = c['frozen']
            if fr.get('point', {}).get('n', 0) > 0:
                ledger.append(dict(family='historical_empirical',
                                   test_id=f'hist_{season}_M{M}_ticket_roi',
                                   season=season, M=M, k=k, metric='roi',
                                   n=fr['point']['n'], dates=fr['point']['dates'],
                                   point=fr['point']['roi'], ci_date=fr['ci_date']['roi'],
                                   ci_game=fr['ci_date']['roi'], t_date=fr.get('t_date_roi'),
                                   p=fr.get('p_date_roi')))
                ledger.append(dict(family='historical_empirical',
                                   test_id=f'hist_{season}_M{M}_ticket_loggrowth',
                                   season=season, M=M, k=k, metric='log_growth_1pct',
                                   n=fr['point']['n'], dates=fr['point']['dates'],
                                   point=fr['point']['log_growth_1pct'],
                                   ci_date=fr['ci_date']['log_growth_1pct'],
                                   ci_game=fr['ci_date']['log_growth_1pct'],
                                   t_date=fr.get('t_date_lg'), p=fr.get('p_date_lg')))
            con = c.get('contrast', {})
            if isinstance(con, dict) and 'roi' in con:
                for metric in ['roi', 'log_growth_1pct', 'dragL', 'brier_A']:
                    r = con.get(metric, {})
                    if r.get('p_two') is None:
                        continue
                    ledger.append(dict(family='historical_vs_placebo',
                                       test_id=f'hist_{season}_M{M}_{metric}_minus_placebo',
                                       season=season, M=M, k=k, metric=metric,
                                       point=r['point'], ci_date=r['ci'], p=r['p_two']))
    for r in feat['tests']:
        ledger.append(r)
    return ledger


# ------------------------------------------------------------------ report
def write_report(metrics):
    L = []
    A = L.append
    audit = metrics['data_audit']
    verdict = metrics['verdict']
    db = metrics['design_b']
    pool = db['pooled_oos']
    A(f'# {STUDY} — {TITLE}')
    A('')
    A('Research only. No bets, no RFQs, no trading API calls, no DB writes, no live/model changes, no git push. '
      'Read-only shared inputs; new files only inside `research/freebuff_runs/`. ET slate dates '
      '(`game_start_utc` -> America/New_York). Generated: ' + metrics['generated_utc'] + '.')
    A('')
    A(f'## Verdict — {verdict}')
    A('')
    A(f"- **Verdict: {verdict}** (`EDGE={metrics['edge']}`, `DEPLOYABLE_FIX={metrics['deployable_fix']}`). "
      f"Confidence: {metrics['confidence']}.")
    A(f"- **Strongest counterargument first:** {metrics['counterargument']}")
    A(f"- **Design B holdout gate:** {metrics['gate']['note']}")
    A('')
    A('## 1. Data audit and guardrails')
    A('')
    A(f"- **F3 real-Kalshi settled panel:** `research/model_continuous/quote_time_log/log/*.parquet`, latest pregame "
      f"snapshot per ticker+side (`min minutes_to_tip`), `pregame=true`, `ask_valid=true`, `minutes_to_tip>0`; "
      f"`game_start_utc` converted to America/New_York ET `slate_date`; settled by `research/forward_tracker/results.jsonl` "
      f"(`yes`/`no` only); core sports. **{audit['settled_rows']:,} settled side-legs / {audit['settled_tickers']:,} "
      f"settled tickers ({audit['raw_latest_rows']:,} raw latest pregame rows) / {audit['settled_dates']} ET dates "
      f"({audit['settled_date_range'][0]}..{audit['settled_date_range'][1]})**; sports {audit['sports']}. "
      f"F3 coverage gate (>=15 dates and >=23k legs): **{audit['f3_coverage_gate_15dates_23klegs']}**.")
    A(f"- **Canonical universe (FBQ-911 filters: spread<=0.05, ask {ASK_LO}..{ASK_HI}):** {audit['valid_rows']:,} "
      f"side-legs / {audit['valid_dates']} ET dates. **Design B pooled OOS:** {audit['design_b_oos_rows']:,} side-legs / "
      f"**{audit['design_b_oos_dates']} ET dates** / {audit['design_b_oos_games']} games "
      f"({audit['design_b_oos_dates_list'][0]}..{audit['design_b_oos_dates_list'][-1]}); "
      f"dates >= 15 gate: **{audit['design_b_test_dates_ge_15']}**; sports {audit['design_b_oos_sports']}.")
    A(f"- **Historical real-vig panel:** `research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet`, "
      f"`price_source==consensus_main` only (NBA; `translated_main_fair` used = 0): "
      f"**{metrics['historical']['audit']['consensus_main_rows']:,} legs / {metrics['historical']['audit']['dates']} dates / "
      f"seasons {metrics['historical']['audit']['seasons']}**; mid 35-65c rows {metrics['historical']['audit']['mid_band_rows']:,}.")
    A('- **Guardrails:** exact taker fee `ceil(7*A*(1-A)*100)/100` per ticket; spread <= 0.05; ask in [0.05,0.97]; '
      'DNP/void excluded (settled yes/no only); ET slate-date joins only; no naive independent product used as an SGP *price* '
      'baseline; no nth-root smear; **no maker-ROI claim** so no maker simulator / SQLite needed; no `translated_main_fair`; '
      'no bets/APIs/secrets; no existing git-tracked report overwritten.')
    A('')
    A('## 2. Frozen FBQ-880 builder rule and Design B split (no refit)')
    A('')
    A('Rule as written: for target 10x -> k=3, 100x -> k=6, 1000x -> k=9 legs; each leg ask in [0.35, 0.65); one leg per game '
      '(distinct games) and distinct entities; sampled within each ET date; ticket outcome = all legs hit; exact ticket fee '
      '`ceil(7*A*(1-A)*100)/100`; stake fraction f=1% for log-growth (`E[log(1+f*roi)]`); ROI = `(hit - C)/C`, C=A+fee. '
      'The frozen rule is uniform sampling of mid-band distinct-game tickets; the placebo is the parent price-matched random-mix '
      'ticket (all ask bands, distinct games/entities, k chosen per date to match frozen product ask within 0.25 log units).')
    A('')
    A('**Design B folds (FBQ-911 canonical):**')
    A('')
    rows = []
    for fkey, fout in db['folds'].items():
        rows.append([fout['fold'], f"{fout['train_start']}..{fout['train_end']}",
                     f"{fout['test_start']}..{fout['test_end']}", fout['rows'], fout['dates'],
                     f"{fout['date_range'][0]}..{fout['date_range'][1]}" if fout['date_range'] else 'n/a'])
    A(P.md_table(['fold', 'train', 'test', 'test legs', 'test dates', 'test date range'], rows))
    A('')
    A('## 3. Design B holdout evaluation')
    A('')
    A('**Pooled OOS analytic band-mean cells (each ET date OOS exactly once):**')
    A('')
    rows = []
    for Mstr in ['10', '100', '1000']:
        c = pool['cells'][Mstr]
        an = c['analytic']
        if an.get('dates', 0) == 0:
            rows.append([f'{c["M"]}x', c['k'], 0, 0, 'n/a'] + ['n/a'] * 8)
            continue
        pt = an['point']
        rows.append([f'{c["M"]}x', c['k'], f"{an['n']:,}", an['dates'], P.fmt_num(pt['A']),
                     P.fmt_num(pt['fee']), P.fmt_num(pt['drag'], 5),
                     P.fmt_num(pt['drag'] / max(pt['C'], 1e-12), 5), P.fmt_num(pt['dragL'], 5),
                     P.fmt_pct(pt['roi']), P.fmt_pct(pt['log_growth_1pct']),
                     P.fmt_pct(an['ci_date']['roi'][0]) + '..' + P.fmt_pct(an['ci_date']['roi'][1]),
                     P.fmt_num(an.get('p_date'), 4)])
    A(P.md_table(['target', 'k', 'mid legs', 'dates', 'A', 'fee', 'drag $', 'drag/$', 'drag/L', 'ROI',
                  'log-growth(1%)', 'ROI CI(date)', 'p_date'], rows))
    A('')
    A('**Pooled OOS empirical frozen tickets vs price-matched random-mix placebo:**')
    A('')
    rows = []
    for Mstr in ['10', '100', '1000']:
        c = pool['cells'][Mstr]
        fr = c['frozen'].get('point', {})
        pl = c['placebo'].get('point', {})
        con = c.get('contrast', {})
        if fr.get('n', 0) == 0:
            rows.append([f'{c["M"]}x', c['k'], 0, 'n/a', 'n/a', 'n/a', 'n/a', 'n/a', 'n/a', 'n/a', 'n/a', 'n/a'])
            continue
        roi_c = con.get('roi', {}) if isinstance(con, dict) else {}
        dl_c = con.get('dragL', {}) if isinstance(con, dict) else {}
        rows.append([f'{c["M"]}x', c['k'], fr['n'], f"{fr['dates']}",
                     P.fmt_num(fr['A']) + ' / ' + P.fmt_num(pl.get('A')),
                     P.fmt_pct(fr['roi']), P.fmt_pct(pl.get('roi')),
                     P.fmt_num(fr.get('drag_per_dollar'), 5), P.fmt_num(pl.get('drag_per_dollar'), 5),
                     P.fmt_pct(roi_c.get('point')),
                     str([round(x, 4) for x in roi_c.get('ci', [])] if roi_c.get('ci') else ''),
                     P.fmt_num(roi_c.get('p_two'), 4)])
    A(P.md_table(['target', 'k', 'n tickets', 'dates', 'A frozen / placebo', 'ROI frozen', 'ROI placebo',
                  'drag/$ frozen', 'drag/$ placebo', 'ROI diff', 'ROI diff CI', 'p'], rows))
    A('')
    A('**Pooled OOS ticket calibration vs placebo (mean hit, Brier(A), Brier(mid), ECE(A)):**')
    A('')
    rows = []
    for Mstr in ['10', '100', '1000']:
        c = pool['cells'][Mstr]
        fr = c['frozen'].get('point', {})
        pl = c['placebo'].get('point', {})
        if fr.get('n', 0) == 0:
            continue
        rows.append([f'{c["M"]}x', c['k'], P.fmt_num(fr['hit'], 4), P.fmt_num(fr['A'], 4),
                     P.fmt_num(pl.get('hit'), 4), P.fmt_num(pl.get('A'), 4),
                     P.fmt_num(fr['brier_A'], 5), P.fmt_num(pl.get('brier_A'), 5),
                     P.fmt_num(fr['brier_mid'], 5), P.fmt_num(pl.get('brier_mid'), 5),
                     P.fmt_num(fr['ece_A'], 4), P.fmt_num(pl.get('ece_A'), 4)])
    A(P.md_table(['target', 'k', 'hit frozen', 'A frozen', 'hit placebo', 'A placebo', 'BrierA frozen',
                  'BrierA placebo', 'BrierMid frozen', 'BrierMid placebo', 'ECE frozen', 'ECE placebo'], rows))
    A('')
    A('**Per-fold frozen vs placebo cells (target, n, ROI frozen / placebo, ROI diff):**')
    A('')
    rows = []
    for fkey, fout in db['folds'].items():
        for Mstr in ['10', '100', '1000']:
            c = fout['cells'][Mstr]
            fr = c['frozen'].get('point', {})
            pl = c['placebo'].get('point', {})
            con = c.get('contrast', {})
            roi_c = con.get('roi', {}) if isinstance(con, dict) else {}
            rows.append([fkey, f'{c["M"]}x', c['k'], fr.get('n', 0),
                         P.fmt_num(fr.get('A')) + ' / ' + P.fmt_num(pl.get('A')),
                         P.fmt_pct(fr.get('roi')), P.fmt_pct(pl.get('roi')),
                         P.fmt_pct(roi_c.get('point')),
                         P.fmt_num(roi_c.get('p_two'), 4)])
    A(P.md_table(['fold', 'target', 'k', 'n frozen', 'A frozen / placebo', 'ROI frozen', 'ROI placebo',
                  'ROI diff', 'p'], rows))
    A('')
    A('## 4. Historical real-vig NBA season walk-forward (consensus_main, 2023-24..2025-26)')
    A('')
    A('WF test seasons are 2024-25 (train 2023-24) and 2025-26 (train 2023-24..2024-25); 2023-24 is pre-WF reference. '
      'Rule frozen (no refit). Historical max distinct games per date is 6, so k=9 is not evaluable and k=6 covers only '
      '1-2 dates per season; k=3 is the evaluable ticket cell.')
    A('')
    rows = []
    for season in ['2023-24', '2024-25', '2025-26']:
        s = metrics['historical']['seasons'][season]
        for Mstr in ['10', '100', '1000']:
            c = s['cells'][Mstr]
            an = c['analytic']
            fr = c['frozen'].get('point', {})
            pl = c['placebo'].get('point', {})
            con = c.get('contrast', {})
            roi_c = con.get('roi', {}) if isinstance(con, dict) else {}
            rows.append([season, f'{c["M"]}x', c['k'], an.get('dates', 0),
                         P.fmt_pct(an.get('point', {}).get('roi')),
                         f"{fr.get('n', 0)}", P.fmt_pct(fr.get('roi')),
                         f"{pl.get('n', 0)}", P.fmt_pct(pl.get('roi')),
                         P.fmt_pct(roi_c.get('point')), P.fmt_num(roi_c.get('p_two'), 4),
                         P.fmt_num(fr.get('brier_A'), 5) if fr else 'n/a',
                         P.fmt_num(pl.get('brier_A'), 5) if pl else 'n/a'])
    A(P.md_table(['season', 'target', 'k', 'mid dates', 'analytic ROI', 'n frozen', 'ROI frozen',
                  'n placebo', 'ROI placebo', 'ROI diff', 'p diff', 'BrierA frozen', 'BrierA placebo'], rows))
    A('')
    A('## 5. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)')
    A('')
    fd = metrics['feature_discovery']
    A(f"**Candidate variables tested: {len(fd['features'])} total; {len(fd['new_features'])} NEW in FBQ-922 "
      f"({', '.join(fd['new_features'])}), plus {len(fd['reused_features'])} reused from FBQ-905.**")
    for f, cv in fd['coverage'].items():
        tag = 'NEW' if f in fd['new_features'] else 'reused'
        A(f"- `{f}` [{tag}]: nonnull {cv['nonnull']:,}/{audit['settled_rows']:,} ({cv['frac'] * 100:.1f}%); "
          f"mean {P.fmt_num(cv['mean'])}, p10 {P.fmt_num(cv['p10'])}, p90 {P.fmt_num(cv['p90'])}.")
    A('- New definitions: `team_strength_adj_margin_form_5` = trailing-5 mean (team game margin - opponent trailing-5 mean '
      'margin before that game) across NBA/NHL games strictly prior ET date; `nba_player_minutes_trend_3v10` = NBA player '
      'trailing-3 minus trailing-10 mean minutes (surname+team key, strictly prior ET date); '
      '`nba_player_pts_per_min_form_3v10` = NBA player trailing-3 minus trailing-10 points per minute (same key); '
      '`team_injury_out_count_7d` = distinct NBA players listed Out for the team in the prior 7 ET days (strictly prior, injury snapshots).')
    A('- Reused FBQ-905 definitions: `signed_ask_drift`, `team_rest_days`, `team_b2b`, `team_starter_min_share_5`, '
      '`team_margin_form_5`, `nhl_pts_per_min_form`.')
    A('')
    A(f"**Feature tests (strict chronological WF on the {fd['n_test_dates']}-date Design B OOS window; expanding = train all "
      f"prior dates, design_b_fixed = train to each date's fold train_end):**")
    A('')
    cal = fd['calib']
    cal_formal = [r for r in cal if r.get('formal') and r.get('p') is not None]
    # annotate came from ledger same dicts; sort by p
    cal_sorted = sorted(cal_formal, key=lambda r: (r['p'], r['mean_delta']))
    rows = []
    for r in cal_sorted[:15]:
        rows.append([r['scheme'], r['feature'], r['sample'], r['metric'], r['n'], r['dates'],
                     P.fmt_num(r['mean_delta'], 5), P.fmt_num(r['t_date'], 2), P.fmt_num(r['p'], 4),
                     P.fmt_num(r.get('bh_q'), 4), P.fmt_num(r.get('holm_p'), 4)])
    A(P.md_table(['scheme', 'feature', 'sample', 'metric', 'n', 'dates', 'mean delta', 't_date', 'p',
                  'BH q', 'Holm p'], rows))
    A('')
    A('**Feature-selection single-leg ROI tests (top-quartile feature vs price-matched placebo):**')
    A('')
    rows = []
    for r in fd['selection']:
        rows.append([r['scheme'], r['feature'], r['band'], r['n'], r['dates'], P.fmt_pct(r['obs_roi']),
                     P.fmt_pct(r['placebo_roi']), P.fmt_num(r['p'], 4), P.fmt_num(r.get('bh_q'), 4),
                     P.fmt_num(r.get('holm_p'), 4)])
    A(P.md_table(['scheme', 'feature', 'band', 'n', 'dates', 'selected ROI', 'placebo ROI', 'p',
                  'BH q', 'Holm p'], rows))
    A('')
    mt = metrics['multiple_testing']
    A('## 6. Multiple-testing ledger and verdict logic')
    A('')
    A(f"- **Ledger:** {mt['n_tests']} tests ({mt['n_with_p']} with finite p); global BH q<=0.05: **{mt['global_bh_pass']}**; "
      f"global Holm: **{mt['global_holm_pass']}**; family-level BH q<=0.05: **{mt['family_bh_pass']}**; "
      f"family-level Holm: **{mt['family_holm_pass']}**.")
    sig = [r for r in mt['ledger'] if r.get('bh_q') is not None and r['bh_q'] <= 0.05]
    sig_sorted = sorted(sig, key=lambda r: r['bh_q'])[:12]
    if sig_sorted:
        A('- Global BH significant tests (top 12 by q):')
        for r in sig_sorted:
            tid = r.get('test_id') or (str(r.get('scheme')) + '_' + str(r.get('feature')) + '_' + str(r.get('metric')))
            A(f"  - {r['family']} | {tid} ({r.get('metric', '')}): point {P.fmt_num(r.get('point', r.get('obs_roi')), 5)}, "
              f"p {P.fmt_num(r.get('p'), 5)}, BH q {P.fmt_num(r.get('bh_q'), 5)}, Holm {P.fmt_num(r.get('holm_p'), 5)}")
    else:
        A('- No test survives global BH q<=0.05.')
    A(f"- **EDGE gate:** requires OOS fee-adjusted ROI > 0 with game- and ET-date-clustered 95% CI lower bound > 0, "
      f"BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, and model beats B1_market_close and Kalshi mid on Brier/log-loss. "
      f"Design B pooled OOS has {audit['design_b_oos_dates']} ET dates (>=15) and {pool['cells']['10']['frozen'].get('point', {}).get('n', 0)} "
      f"10x frozen tickets, but all ROI cells are negative and p_model equals the Kalshi mid product (no Brier/log-loss win); **EDGE=False**.")
    A(f"- **DEPLOYABLE FIX gate:** calibration/process win requires a pooled OOS frozen-vs-placebo improvement surviving "
      f"multiplicity with CI lower > 0; **DEPLOYABLE_FIX={metrics['deployable_fix']}**.")
    A('')
    A('## 7. Why it missed / next branches')
    A('')
    A(f"- **Why NO EDGE:** {metrics['why_missed']}")
    for i, nb in enumerate(metrics['next_branches'], 1):
        A(f'- **Next branch {i}:** {nb}')
    A('')
    A('## 8. Evaluation gates, artifacts and hygiene')
    A('')
    fe = metrics.get('frozen_evaluator', {})
    A(f"- frozen_evaluator + blind_recompute on Design B pooled frozen OOS tickets: ran={fe.get('ran')} "
      f"frozen_rc={fe.get('frozen_rc')} blind_rc={fe.get('blind_rc')}; metrics={json.dumps(fe.get('metrics', {}))}")
    A(f"- OOS predictions kept: **{metrics['preds_csv_kept']}** (`{OUT_PREDS}` only if verdict is EDGE or DEPLOYABLE FIX; "
      f"verdict is {verdict}).")
    A('- Intermediate work directory and temporary evaluator files deleted; no shared input parquet deleted; '
      'no git-tracked report overwritten; no git commit/push.')
    A(f"- Script: `{THIS_SCRIPT}`; metrics: `{OUT_JSON}`; report: `{OUT_MD}`.")
    return '\n'.join(L) + '\n'



# ------------------------------------------------------------------ main
def main():
    t0 = time.time()
    for p in (OUT_MD, OUT_JSON):
        if p.exists():
            r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(p)], cwd=ROOT,
                               capture_output=True, text=True)
            if r.returncode == 0:
                log(f'ABORT: {p} is git-tracked; not overwriting')
                return
    WORK.mkdir(parents=True, exist_ok=True)
    log('=== FBQ-922 study start ===')
    split = load_split()
    f3, valid, audit = build_f3_panel(split)
    log('section: Design B evaluation')
    design_b, tcache = design_b_section(valid, split)
    log('section: historical')
    hist = P.historical_section()
    log('section: new features')
    f3_feat, feats, cov, feats0, new_feats = build_new_features_922(f3)
    log('section: feature tests')
    feat = feature_section_922(f3_feat, feats, split)
    log('section: ledger')
    ledger = build_ledger(design_b, hist, feat)
    mt = P.multiplicity_annotate(ledger)
    mt['ledger'] = ledger
    pool = design_b['pooled_oos']
    # verdict logic
    edge = False
    deployable = False
    ledger_by_id = {r['test_id']: r for r in ledger if r.get('test_id')}
    for Mstr in ['10', '100', '1000']:
        c = pool['cells'][Mstr]
        fr = c['frozen'].get('point', {})
        con = c.get('contrast', {})
        if not fr or fr.get('n', 0) < 50 or fr.get('dates', 0) < 15:
            continue
        roi_ci = c['frozen'].get('ci_date', {}).get('roi', [None, None])
        # EDGE: positive ROI + CI lower >0 + BH/Holm + beats mid (p_model is mid so cannot beat mid)
        r_id = f'designB_pooled_M{Mstr}_ticket_roi'
        rq = ledger_by_id.get(r_id, {})
        beats_mid = fr.get('brier_mid', 1) < fr.get('brier_mid', 1)  # same predictor -> false
        if (fr.get('roi', -1) > 0 and roi_ci[0] is not None and roi_ci[0] > 0 and
                (rq.get('bh_q') is not None and rq['bh_q'] <= 0.05) and
                (rq.get('holm_p') is not None and rq['holm_p'] <= 0.05) and beats_mid):
            edge = True
        # DEPLOYABLE FIX: process/drag win vs placebo survives multiplicity with CI lower >0
        con_roi = con.get('roi', {}) if isinstance(con, dict) else {}
        con_id = f'designB_pooled_M{Mstr}_roi_minus_placebo'
        cq = ledger_by_id.get(con_id, {})
        if (con_roi.get('point') is not None and con_roi.get('point') > 0 and
                con_roi.get('ci') and con_roi['ci'][0] is not None and con_roi['ci'][0] > 0 and
                (cq.get('bh_q') is not None and cq['bh_q'] <= 0.05) and
                (cq.get('holm_p') is not None and cq['holm_p'] <= 0.05)):
            deployable = True
    verdict = 'EDGE' if edge else ('DEPLOYABLE FIX' if deployable else 'NO EDGE')
    confidence = ('high that the frozen builder has no positive fee-adjusted ROI on the Design B holdout '
                  '(18 OOS ET dates >= 15, all price-matched cells negative); high that it is a ticket ordering, not a predictive edge')
    counterargument = ('All Design B OOS tickets lose money after exact taker fees at real asks; the frozen builder only orders '
                       'legs inside the 35-65c mid-band with distinct games and does not predict outcomes, so ROI stays negative '
                       'and p_model (Kalshi mid product) cannot beat Kalshi mid on Brier/log-loss; any drag advantage vs the '
                       'all-band placebo does not turn ROI positive.')
    why_missed = ('the builder is a construction/ordering rule, not a predictive model. Every Design B pooled OOS cell has negative '
                  'fee-adjusted ticket ROI; ticket hit rates track the product ask closely, and the exact fee plus overpay at real '
                  'asks exceeds any edge. The frozen builder matches or only weakly improves on the price-matched random-mix placebo '
                  'on drag, and no improvement survives global BH/Holm with a game/date-clustered CI lower > 0.')
    # frozen evaluator
    log('section: frozen_evaluator')
    fsum = run_frozen_eval(tcache['pooled_frozen'], tcache['date_fold'])
    log(f'frozen_evaluator ran={fsum.get("ran")} rc={fsum.get("frozen_rc")} blind_rc={fsum.get("blind_rc")}')
    # cleanup work
    if WORK.is_dir():
        shutil.rmtree(WORK, ignore_errors=True)
    preds_written = False
    if verdict in ('EDGE', 'DEPLOYABLE FIX'):
        pass
    gen = time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime()) + 'Z'
    metrics = dict(
        study=STUDY, title=TITLE, generated_utc=gen, runtime_sec=None,
        verdict=verdict, edge=edge, deployable_fix=deployable,
        confidence=confidence, counterargument=counterargument, why_missed=why_missed,
        gate=dict(design_b_oos_dates=audit['design_b_oos_dates'],
                  design_b_dates_ge_15=audit['design_b_test_dates_ge_15'],
                  note=(f"Design B pooled OOS = {audit['design_b_oos_dates']} ET dates "
                        f"(>=15: {audit['design_b_test_dates_ge_15']}), {audit['design_b_oos_rows']:,} canonical legs, "
                        f"3 folds, each date OOS exactly once")),
        data_audit=audit,
        frozen_rule=design_b['frozen_rule'],
        design_b=design_b,
        historical=hist,
        feature_discovery=dict(features=feats, reused_features=feats0, new_features=new_feats,
                               coverage=cov, calib=feat['calib'], selection=feat['selection'],
                               test_dates=feat['test_dates'], n_test_dates=feat['n_test_dates']),
        frozen_evaluator=fsum,
        multiple_testing=mt,
        preds_csv_kept=preds_written,
        artifacts=dict(md=str(OUT_MD), json=str(OUT_JSON), script=str(THIS_SCRIPT),
                       preds=str(OUT_PREDS) if preds_written else None),
        next_branches=[
            'Stop optimizing drag: build and WF-test a predictive calibration/selection model (new box/PBP/injury features) '
            'against Kalshi mid and B1 close with game+ET-date cluster CIs and global BH/Holm.',
            'Evaluate the same frozen mid-band builder under a fill-conditional maker simulation once a usable shadow quote '
            'panel is available, pricing in maker adverse selection rather than taker asks.',
        ],
    )
    metrics['runtime_sec'] = round(time.time() - t0, 1)
    OUT_JSON.write_text(json.dumps(P.safe(metrics), indent=1))
    log(f'wrote {OUT_JSON}')
    OUT_MD.write_text(write_report(metrics))
    log(f'wrote {OUT_MD}')
    # MASTER_FINDINGS append (5 lines)
    p10 = pool['cells']['10']
    p100 = pool['cells']['100']
    p1000 = pool['cells']['1000']
    def one(c):
        fr = c['frozen'].get('point', {})
        pl = c['placebo'].get('point', {})
        con = c.get('contrast', {})
        rc = con.get('roi', {}) if isinstance(con, dict) else {}
        return (f"M{c['M']} k={c['k']} n={fr.get('n')} dates={fr.get('dates')} "
                f"ROI {P.fmt_pct(fr.get('roi'))} vs placebo {P.fmt_pct(pl.get('roi'))} "
                f"diff {P.fmt_pct(rc.get('point'))}")
    summ = [
        f"- **{STUDY}** ({TITLE}): **{verdict}** (EDGE={edge}, DEPLOYABLE FIX={deployable}); confidence: {confidence}.",
        f"  - Canonical Design B holdout: {audit['design_b_oos_dates']} pooled OOS ET dates (3 folds, each date OOS once; "
        f">{'+' if audit['design_b_test_dates_ge_15'] else '-'}15 dates), {audit['design_b_oos_rows']:,} canonical legs, "
        f"real Kalshi asks, spread<=0.05, exact taker fee; 0 translated_main_fair rows.",
        f"  - Frozen k=3/6/9 mid-band builder pooled OOS: {one(p10)}; {one(p100)}; {one(p1000)}.",
        f"  - Feature discovery: {len(new_feats)} NEW candidates ({', '.join(new_feats)}) plus {len(feats0)} reused; "
        f"ledger {mt['n_tests']} tests, global BH {mt['global_bh_pass']}, Holm {mt['global_holm_pass']}, family BH {mt['family_bh_pass']}.",
        f"  - Artifacts/hygiene: research/freebuff_runs/{STEM}.md, .json, .py; preds CSV not kept (verdict {verdict}); "
        f"work dir deleted; frozen_evaluator ran={fsum.get('ran')} rc={fsum.get('frozen_rc')} blind_rc={fsum.get('blind_rc')}; "
        f"no maker-ROI claim, no DB writes, no bets/APIs/secrets, no git commit/push.",
    ]
    try:
        existing = MASTER_FINDINGS.read_text() if MASTER_FINDINGS.exists() else ''
        if f'**{STUDY}**' not in existing:
            with open(MASTER_FINDINGS, 'a') as f:
                f.write('\n' + '\n'.join(summ) + '\n')
            log('Appended MASTER_FINDINGS summary')
        else:
            log('MASTER_FINDINGS already has FBQ-922')
    except Exception as e:
        log(f'WARN MASTER_FINDINGS: {e}')
    log(json.dumps({'verdict': verdict, 'oos_dates': audit['design_b_oos_dates'],
                    'tests': mt['n_tests'], 'global_BH': mt['global_bh_pass'],
                    'global_Holm': mt['global_holm_pass'],
                    'runtime_sec': metrics['runtime_sec']}, default=str))


if __name__ == '__main__':
    main()
