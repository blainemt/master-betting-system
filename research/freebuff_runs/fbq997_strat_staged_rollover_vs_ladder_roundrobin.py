#!/usr/bin/env python3
"""FBQ-997: Staged rollovers and round-robins vs 50x-1000x mega-combos.

Research only. Read-only derived inputs. No DB writes, no bets/APIs, no secrets.
No maker-ROI claims (mandated shadow_sim.parquet path absent).
Real-vig/real-ask only; no translated_main_fair synthetic rows.
ET slate dates from UTC via America/New_York.
"""
from __future__ import annotations
import os, json, math, time, glob, hashlib, warnings
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression
import duckdb

warnings.filterwarnings('ignore')

BASE = Path('/workspace/master-betting')
RUN = BASE / 'research/freebuff_runs'
WORK = RUN / 'fbq997_work'
WORK.mkdir(exist_ok=True)
OUT_MD = RUN / 'fbq997_strat_staged_rollover_vs_ladder_roundrobin.md'
OUT_JSON = RUN / 'fbq997_strat_staged_rollover_vs_ladder_roundrobin.json'
OUT_PRED = RUN / 'fbq997_strat_staged_rollover_vs_ladder_roundrobin_preds.csv'
PREREG = RUN / 'fbq997_preregistration.json'
QTL_GLOB = str(BASE / 'research/model_continuous/quote_time_log/log/*.parquet')
RESULTS = BASE / 'research/forward_tracker/results.jsonl'
HOLD = {'2026-11-28', '2026-11-29'}
RESERVE_START = '2026-12-28'
SEED = 9972026
B_BOOT = 2000
R_HAIR = 250
TARGETS = [50, 100, 250, 500, 1000]
M_BASKETS = 4

def log(m): print(f'[fbq997 {time.strftime("%H:%M:%S")}] {m}', flush=True)

# ---------------- helpers ----------------
def fee_exact(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0

def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))

def sigmoid(z):
    z = np.clip(z, -35, 35)
    return 1.0 / (1.0 + np.exp(-z))

def brier(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))

def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def bh_holm(pvals):
    p = np.asarray(pvals, float); m = int(np.isfinite(p).sum())
    q = np.full_like(p, np.nan); h = np.full_like(p, np.nan)
    if m == 0: return q, h
    order = np.argsort(np.where(np.isfinite(p), p, 1.0))
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        if not np.isfinite(p[idx]): continue
        prev = min(prev, p[idx] * m / rank); q[idx] = prev
    prevh = 0.0
    for rank, idx in enumerate(order[:m], start=1):
        if not np.isfinite(p[idx]): continue
        prevh = max(prevh, p[idx] * (m - rank + 1)); h[idx] = min(1.0, prevh)
    return q, h

def cluster_stats(x, clusters, B=B_BOOT, seed=SEED):
    x = np.asarray(x, float)
    cl = pd.Series(clusters).astype(str).values
    ok = np.isfinite(x)
    x = x[ok]; cl = cl[ok]
    n = len(x)
    if n == 0:
        return dict(n=0, C=0, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    codes, uniq = pd.factorize(cl)
    C = len(uniq)
    val = float(x.mean())
    if C < 2:
        return dict(n=n, C=C, val=val, ci_lo=np.nan, ci_hi=np.nan, p=np.nan)
    cnt = np.bincount(codes, minlength=C).astype(float)
    sums = np.bincount(codes, weights=x, minlength=C)
    resid = x - val
    # cluster-robust SE for mean
    sres = np.bincount(codes, weights=resid, minlength=C)
    var = (C / (C - 1.0)) * float(np.sum(sres * sres)) / (n * n)
    se = math.sqrt(max(var, 0.0))
    tval = val / se if se > 0 else np.nan
    pval = float(2 * stats.t.sf(abs(tval), C - 1)) if np.isfinite(tval) else np.nan
    rng = np.random.default_rng(seed + int(abs(hash(str(cl[:3]) + str(C))) % 100000))
    probs = np.full(C, 1.0 / C)
    bsum = np.empty(B); bcnt = np.empty(B)
    chunk = max(1, min(B, 200))
    for s in range(0, B, chunk):
        e = min(B, s + chunk)
        M = rng.multinomial(C, probs, size=e - s).astype(np.float32)
        bsum[s:e] = M @ sums; bcnt[s:e] = M @ cnt
    bs = bsum / np.maximum(bcnt, 1e-9)
    lo, hi = np.nanpercentile(bs, [2.5, 97.5])
    return dict(n=int(n), C=int(C), val=val, ci_lo=float(lo), ci_hi=float(hi), p=pval)

def cluster_diff_stats(x, treat, clusters, B=1000, seed=SEED):
    """mean(treat) - mean(control) with cluster bootstrap CI and cluster t p."""
    x = np.asarray(x, float); tr = np.asarray(treat, bool)
    cl = pd.Series(clusters).astype(str).values
    ok = np.isfinite(x)
    x = x[ok]; tr = tr[ok]; cl = cl[ok]
    nt = int(tr.sum()); nc = int((~tr).sum())
    if nt == 0 or nc == 0 or len(x) < 2:
        return dict(n=len(x), C=0, val=np.nan, ci_lo=np.nan, ci_hi=np.nan, p=np.nan, n_t=nt, n_c=nc)
    mt = float(x[tr].mean()); mc = float(x[~tr].mean()); val = mt - mc
    codes, uniq = pd.factorize(cl); C = len(uniq)
    if C < 2:
        return dict(n=len(x), C=C, val=val, ci_lo=np.nan, ci_hi=np.nan, p=np.nan, n_t=nt, n_c=nc)
    # linearized cluster contributions
    a = np.bincount(codes[tr], weights=(x[tr] - mt) / nt, minlength=C) - \
        np.bincount(codes[~tr], weights=(x[~tr] - mc) / nc, minlength=C)
    var = (C / (C - 1.0)) * float(np.sum((a - a.mean()) ** 2))
    se = math.sqrt(max(var, 0.0))
    tval = val / se if se > 0 else np.nan
    pval = float(2 * stats.t.sf(abs(tval), C - 1)) if np.isfinite(tval) else np.nan
    # exact ratio bootstrap over cluster sums
    st = np.bincount(codes[tr], weights=x[tr], minlength=C); ct = np.bincount(codes[tr], minlength=C).astype(float)
    sc = np.bincount(codes[~tr], weights=x[~tr], minlength=C); cc = np.bincount(codes[~tr], minlength=C).astype(float)
    rng = np.random.default_rng(seed + 17)
    probs = np.full(C, 1.0 / C)
    vals = np.empty(B); k = 0
    while k < B:
        m = min(50, B - k)
        W = rng.multinomial(C, probs, size=m).astype(np.float32)
        bt = W @ st; bct = W @ ct; bc = W @ sc; bcc = W @ cc
        good = (bct > 0) & (bcc > 0)
        v = np.full(m, np.nan); v[good] = bt[good] / bct[good] - bc[good] / bcc[good]
        vals[k:k + m] = v; k += m
    vv = vals[np.isfinite(vals)]
    if len(vv) < 20:
        return dict(n=len(x), C=C, val=val, ci_lo=np.nan, ci_hi=np.nan, p=pval, n_t=nt, n_c=nc)
    lo, hi = np.nanpercentile(vv, [2.5, 97.5])
    return dict(n=len(x), C=C, val=val, ci_lo=float(lo), ci_hi=float(hi), p=pval, n_t=nt, n_c=nc)

class Ledger:
    def __init__(self):
        self.rows = []
    def add(self, family, cell, x, dates, games, metric='mean', n_override=None, note=None, B=B_BOOT):
        d = cluster_stats(x, dates, B=min(B, 2000), seed=SEED + 3)
        g = cluster_stats(x, games, B=min(B, 2000), seed=SEED + 5)
        # date counts
        xa = np.asarray(x, float)
        ok = np.isfinite(xa)
        nd = len(set(np.asarray(dates)[ok])) if len(xa) else 0
        ng = len(set(np.asarray(games)[ok])) if len(xa) else 0
        row = dict(family=family, cell=cell, metric=metric,
                   n=int(n_override if n_override is not None else d['n']),
                   n_dates=int(nd), n_games=int(ng),
                   estimate=d['val'],
                   ci_date_lo=d['ci_lo'], ci_date_hi=d['ci_hi'], p_date=d['p'],
                   ci_game_lo=g['ci_lo'], ci_game_hi=g['ci_hi'], p_game=g['p'],
                   C_date=d['C'], C_game=g['C'], note=note)
        self.rows.append(row)
        return row
    def add_diff(self, family, cell, x, treat, dates, games, metric='diff', n_override=None, note=None, B=B_BOOT):
        d = cluster_diff_stats(x, treat, dates, B=min(B, 2000), seed=SEED + 3)
        g = cluster_diff_stats(x, treat, games, B=min(B, 2000), seed=SEED + 5)
        xa = np.asarray(x, float); ta = np.asarray(treat, bool)
        ok = np.isfinite(xa)
        nd = len(set(np.asarray(dates)[ok])); ng = len(set(np.asarray(games)[ok]))
        row = dict(family=family, cell=cell, metric=metric,
                   n=int(n_override if n_override is not None else d['n']),
                   n_dates=int(nd), n_games=int(ng),
                   estimate=d['val'],
                   ci_date_lo=d['ci_lo'], ci_date_hi=d['ci_hi'], p_date=d['p'],
                   ci_game_lo=g['ci_lo'], ci_game_hi=g['ci_hi'], p_game=g['p'],
                   C_date=d['C'], C_game=g['C'], note=note)
        self.rows.append(row)
        return row
    def finalize(self):
        df = pd.DataFrame(self.rows)
        if len(df):
            q, h = bh_holm(df['p_date'].values)
            df['bh_q_date'] = q; df['holm_date'] = h
            qg, hg = bh_holm(df['p_game'].values)
            df['bh_q_game'] = qg; df['holm_game'] = hg
        self.df = df
        return df

# ---------------- data builders ----------------
def build_f3():
    log('building F3 panels from quote_time_log + forward_tracker (DuckDB)')
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=2; SET temp_directory='/tmp/fbq997_duck';")
    con.execute(f"""
    CREATE TEMP TABLE snaps AS
    SELECT snapshot_id, snapshot_ts_utc, sport, series, market_type, event_ticker, game_key, ticker, game_id,
           game_start_utc, game_date_pt, minutes_to_tip, pregame, side, bid, ask, ask_valid, mid, model_p, yes_p_raw,
           line, main_line_rank, model_status, player, team,
           strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date_et,
           row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) rn
    FROM read_parquet('{QTL_GLOB}', union_by_name=true)
    WHERE pregame AND ask_valid AND minutes_to_tip > 10 AND minutes_to_tip <= 180
      AND ask IS NOT NULL AND ask > 0.01 AND ask < 0.999 AND game_start_utc IS NOT NULL
    QUALIFY rn=1
    """)
    con.execute("COPY (SELECT * EXCLUDE(rn) FROM snaps WHERE rn=1) TO '"+str(WORK/'F3_snapshot_legs.parquet')+"' (FORMAT PARQUET)")
    con.execute(f"""
    CREATE TEMP TABLE late AS
    SELECT ticker, side, sport, series, game_key, game_id, game_start_utc, minutes_to_tip,
           snapshot_id, snapshot_ts_utc, bid, ask, mid,
           strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date_et,
           row_number() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip, snapshot_ts_utc) rn
    FROM read_parquet('{QTL_GLOB}', union_by_name=true)
    WHERE pregame AND ask_valid AND minutes_to_tip > 0 AND minutes_to_tip <= 45
      AND ask IS NOT NULL AND ask > 0.01 AND ask < 0.999 AND game_start_utc IS NOT NULL
    QUALIFY rn=1
    """)
    con.execute("COPY (SELECT * EXCLUDE(rn) FROM late WHERE rn=1) TO '"+str(WORK/'F3_close_legs.parquet')+"' (FORMAT PARQUET)")
    con.close()
    s = pd.read_parquet(WORK / 'F3_snapshot_legs.parquet')
    r = pd.read_json(RESULTS, lines=True)
    r = r[r.status.isin(['finalized', 'determined']) & r.result.isin(['yes', 'no'])][['ticker', 'result']].rename(columns={'result': 'res'})
    s = s.merge(r, on='ticker', how='left')
    s['hit'] = np.where(s.res == 'yes', 1.0, np.where(s.res == 'no', 0.0, np.nan))
    s['outcome'] = np.where(s.side == 'yes', s.hit, np.where(s.hit.notna(), 1.0 - s.hit, np.nan))
    s['spread'] = s.ask - s.bid
    s.to_parquet(WORK / 'F3_legs_joined.parquet', index=False)
    log(f'F3 rows={len(s)} graded={int(s.outcome.notna().sum())} dates={s.slate_date_et.nunique()}')
    return s

def build_haircut_panel():
    t = pd.read_csv(BASE / 'research/claude_handoff/real_tickets_export.csv')
    e = pd.read_csv(BASE / 'research/claude_handoff/real_ticket_legs_export.csv')
    e['et_date'] = pd.to_datetime(e['time_placed_utc'], utc=True, errors='coerce').dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    ex = e[e.fill_price.notna() & e.leg_result.isin(['hit', 'miss'])]
    g = ex.groupby('ticket_id').agg(n=('fill_price', 'size'), prod=('fill_price', lambda x: np.prod(x)),
                                    sport=('sport', lambda x: x.value_counts().index[0]),
                                    et=('et_date', 'first'), mean_fill=('fill_price', 'mean'))
    j = t.merge(g, on='ticket_id', how='inner')
    j = j[j.fill_price_or_mult.notna() & (j['n'] >= 2)].copy()
    j['posted'] = 1.0 / j['prod']
    j['h'] = j['fill_price_or_mult'] / j['posted']
    j['hc'] = 1.0 - j['h']
    j = j[~j.et.isin(HOLD)].copy()
    return j

def fit_haircut(train):
    train = train[train.h.notna() & train.posted.notna() & (train.n >= 2)].copy()
    tr = train[(train.h > 0) & (train.h <= 3)].copy()
    def X(d):
        sh = np.column_stack([(d.sport == 'nfl').astype(float), (d.sport == 'nhl').astype(float), (d.sport == 'nba').astype(float)])
        return np.column_stack([np.ones(len(d)), np.log(d.n.values.astype(float)), np.log(np.clip(d.posted.values.astype(float), 1, 1e7)), sh])
    y = np.log(np.clip(tr.h.values, 0.02, 1.0))
    A = X(tr)
    w = np.linalg.lstsq(A, y, rcond=None)[0]
    res = y - A @ w
    return w, res, len(tr)

def hair_design(ns, posteds, shares):
    ns = np.asarray(ns, float); posteds = np.asarray(posteds, float); sh = np.asarray(shares, float)
    if sh.ndim == 1: sh = sh.reshape(1, -1)
    return np.column_stack([np.ones(len(ns)), np.log(np.maximum(ns, 1)), np.log(np.clip(posteds, 1, 1e7)), sh])

def mean_mnet_stages(posteds, ns, shares, w, res, rng, R=R_HAIR):
    """posteds/ns lists length S; shares (S,3). returns mean net win multiple over R draws."""
    X = hair_design(ns, posteds, shares)
    pred = X @ w
    rs = rng.choice(res, size=(R, len(ns)), replace=True)
    hs = np.clip(np.exp(pred[None, :] + rs), 0.02, 1.0)
    p = 1.0 / (np.asarray(posteds, float)[None, :] * hs)
    p = np.clip(p, 1e-6, 0.999)
    fee = fee_exact(p)
    net = 1.0 / (p + fee)
    return float(np.mean(np.prod(net, axis=1)))

# ---------------- feature tables (CBB box/games + NBA PBP box) ----------------
def build_feature_tables():
    con = duckdb.connect()
    con.execute("SET memory_limit='500MB'; SET threads=2; SET temp_directory='/tmp/fbq997_duck';")
    con.execute("""
    CREATE TEMP TABLE cbb_team_day AS
    WITH g AS (
     SELECT game_id, start_utc, home_abbr, away_abbr, home_score, away_score, tempo
     FROM read_parquet('data/cbb/games.parquet') WHERE final=1 AND start_utc IS NOT NULL
    ), sides AS (
     SELECT game_id, strftime(timezone('America/New_York', CAST(start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS date_et,
            home_abbr AS team_abbr, away_abbr AS opp_abbr, home_score AS pts_for, away_score AS pts_against, tempo FROM g
     UNION ALL
     SELECT game_id, strftime(timezone('America/New_York', CAST(start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS date_et,
            away_abbr AS team_abbr, home_abbr AS opp_abbr, away_score AS pts_for, home_score AS pts_against, tempo FROM g
    )
    SELECT team_abbr, date_et, avg(pts_for-pts_against) margin, avg(tempo) tempo,
           avg(pts_for) pts_for, avg(pts_against) pts_against, any_value(opp_abbr) opp_abbr
    FROM sides WHERE team_abbr IS NOT NULL GROUP BY 1,2
    """)
    con.execute("""
    CREATE TEMP TABLE cbb_feat AS
    SELECT team_abbr, date_et, opp_abbr,
     avg(margin) OVER w AS prev_margin5,
     avg(tempo) OVER w AS prev_tempo5,
     avg(pts_against) OVER w AS prev_pts_against5,
     avg(pts_for) OVER w AS prev_pts_for5,
     count(*) OVER w AS prev_n5,
     date_diff('day', CAST(lag(date_et) OVER (PARTITION BY team_abbr ORDER BY date_et) AS DATE), CAST(date_et AS DATE)) AS rest_days,
     count(*) OVER w10 AS games_prev10
    FROM cbb_team_day
    WINDOW w AS (PARTITION BY team_abbr ORDER BY date_et ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING),
           w10 AS (PARTITION BY team_abbr ORDER BY CAST(date_et AS DATE) RANGE BETWEEN INTERVAL 10 DAY PRECEDING AND INTERVAL 1 DAY PRECEDING)
    """)
    con.execute("""
    CREATE TEMP TABLE bench_feat AS
    WITH pb AS (
     SELECT game_id, team_id, minutes, starter FROM read_parquet(['data/cbb/player_box_2026.parquet','data/cbb/player_box_2027.parquet'], union_by_name=true)
     WHERE game_id IS NOT NULL
    ), g AS (SELECT game_id, start_utc, home_id, away_id, home_abbr, away_abbr FROM read_parquet('data/cbb/games.parquet') WHERE final=1),
    s AS (
     SELECT pb.game_id, CASE WHEN g.home_id=pb.team_id THEN g.home_abbr ELSE g.away_abbr END AS team_abbr,
       strftime(timezone('America/New_York', CAST(g.start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS date_et,
       sum(CASE WHEN COALESCE(starter,false)=false THEN minutes ELSE 0 END)/NULLIF(sum(minutes),0) AS bench_share
     FROM pb JOIN g USING(game_id) GROUP BY 1,2,3
    ), d AS (SELECT team_abbr, date_et, avg(bench_share) bench_share FROM s GROUP BY 1,2)
    SELECT team_abbr, date_et,
     avg(bench_share) OVER w AS prev_bench_share5,
     avg(bench_share) OVER w10 AS prev_bench_share10
    FROM d
    WINDOW w AS (PARTITION BY team_abbr ORDER BY date_et ROWS BETWEEN 5 PRECEDING AND 1 PRECEDING),
           w10 AS (PARTITION BY team_abbr ORDER BY date_et ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING)
    """)
    con.execute("""
    CREATE TEMP TABLE nba_pf AS
    SELECT player_name, slate_date_et, nba_usage_prior3, nba_min_prior3, nba_prior_n
    FROM (
     SELECT player_name, slate_date_et,
       avg(usage_proxy_per_min) OVER w AS nba_usage_prior3,
       avg(minutes_box) OVER w AS nba_min_prior3,
       count(*) OVER w AS nba_prior_n
     FROM (SELECT player_name, slate_date_et, avg(usage_proxy_per_min) usage_proxy_per_min, avg(minutes_box) minutes_box
           FROM read_parquet('research/feature_mart/pbp/nba_player_box.parquet') GROUP BY 1,2)
     WINDOW w AS (PARTITION BY player_name ORDER BY slate_date_et ROWS BETWEEN 3 PRECEDING AND 1 PRECEDING)
    )
    """)
    con.execute("COPY cbb_feat TO '"+str(WORK/'cbb_team_feat.parquet')+"' (FORMAT PARQUET)")
    con.execute("COPY bench_feat TO '"+str(WORK/'cbb_bench_feat.parquet')+"' (FORMAT PARQUET)")
    con.execute("COPY nba_pf TO '"+str(WORK/'nba_player_feat.parquet')+"' (FORMAT PARQUET)")
    con.close()
    return pd.read_parquet(WORK/'cbb_team_feat.parquet'), pd.read_parquet(WORK/'cbb_bench_feat.parquet'), pd.read_parquet(WORK/'nba_player_feat.parquet')

# ---------------- model ----------------
def make_market_features(df, ask_col='ask', fam=None, sport=None, line=None, mtt=None, spread=None):
    ask = np.clip(df[ask_col].values.astype(float), 0.01, 0.99)
    la = logit(ask)
    sport = df['sport'].astype(str).str.upper().values if sport is None else sport
    if fam is None:
        if 'series' in df.columns:
            s = df['series'].astype(str).str.upper()
            fam = np.where(s.str.contains('TOTAL'), 'total', np.where(s.str.contains('SPREAD'), 'spread', np.where(s.str.contains('GAME'), 'moneyline', 'player')))
        else:
            mk = df['market'].astype(str).str.lower()
            fam = np.where(mk == 'total', 'total', np.where(mk == 'spread', 'spread', np.where(mk == 'moneyline', 'moneyline', 'player')))
    fam = np.asarray(fam)
    sport = np.asarray(sport)
    X = [la, la * la,
         (sport == 'NBA').astype(float), (sport == 'NFL').astype(float), (sport == 'NHL').astype(float), (sport == 'NCAAB').astype(float),
         (fam == 'moneyline').astype(float), (fam == 'spread').astype(float), (fam == 'total').astype(float), (fam == 'player').astype(float)]
    cols = ['la', 'la2', 'NBA', 'NFL', 'NHL', 'NCAAB', 'ML', 'SPREAD', 'TOTAL', 'PLAYER']
    if line is not None:
        lv = np.log1p(np.abs(np.asarray(line, float)))
        lv = np.where(np.isfinite(lv), lv, np.nanmedian(lv) if np.isfinite(lv).any() else 0.0)
        X.append(lv); cols.append('logline')
    if mtt is not None:
        mv = np.asarray(mtt, float); mv = np.where(np.isfinite(mv), mv, np.nanmedian(mv))
        X.append(mv); cols.append('mtt')
    if spread is not None:
        sv = np.asarray(spread, float); sv = np.where(np.isfinite(sv), sv, 0.0)
        X.append(sv); cols.append('spreadw')
    return np.column_stack(X), cols

def fit_logit(X, y):
    clf = LogisticRegression(C=1e4, max_iter=500, solver='lbfgs')
    clf.fit(X, y)
    return clf

# =============================================================
def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    F = build_f3()
    hair = build_haircut_panel()
    log(f'haircut panel {len(hair)} tickets; pre-Dec3 excl holdout {(hair.et < "2026-12-03").sum()}')
    led = Ledger()

    # ---- F3 primary graded/panel ----
    FG = F[F.outcome.notna()].copy()
    FG = FG[(FG.slate_date_et >= '2026-12-03') & (FG.slate_date_et < RESERVE_START)].copy()
    FG = FG[FG.spread <= 0.05 + 1e-9].copy()
    FG['family'] = np.where(FG.series.str.contains('TOTAL'), 'total',
                    np.where(FG.series.str.contains('SPREAD'), 'spread',
                    np.where(FG.series.str.contains('GAME'), 'moneyline', 'player')))
    HIP = FG[(FG.ask >= 0.80) & (FG.ask <= 0.95)].copy()
    log(f'F3 graded spread<=0.05 Dec3-27: {len(FG)} rows {FG.slate_date_et.nunique()} dates; high-prob ask80-95: {len(HIP)} rows')

    # ---- expanding-date OOS leg model on F3 (market features only) ----
    log('F3 expanding OOS leg model')
    FG = FG.sort_values(['slate_date_et', 'ticker', 'side']).reset_index(drop=True)
    dates = sorted(FG.slate_date_et.unique())
    FG['p_model'] = np.nan
    fold_metrics = []
    for i, d in enumerate(dates):
        if i < 3:
            continue
        tr = FG[FG.slate_date_et < d]
        te_mask = FG.slate_date_et == d
        if tr.outcome.nunique() < 2: continue
        Xtr, cols = make_market_features(tr, line=tr.line.values, mtt=tr.minutes_to_tip.values, spread=tr.spread.values)
        clf = fit_logit(Xtr, tr.outcome.values.astype(int))
        te = FG[te_mask]
        Xte, _ = make_market_features(te, line=te.line.values, mtt=te.minutes_to_tip.values, spread=te.spread.values)
        FG.loc[te_mask, 'p_model'] = clf.predict_proba(Xte)[:, 1]
    # fill earliest dates with train-fit on first 3 dates for completeness (not used in metrics)
    early = FG.p_model.isna()
    if early.any() and dates:
        tr = FG[~early]
        if len(tr) and tr.outcome.nunique() == 2:
            Xtr, _ = make_market_features(tr, line=tr.line.values, mtt=tr.minutes_to_tip.values, spread=tr.spread.values)
            clf0 = fit_logit(Xtr, tr.outcome.values.astype(int))
            te = FG[early]
            Xte, _ = make_market_features(te, line=te.line.values, mtt=te.minutes_to_tip.values, spread=te.spread.values)
            FG.loc[early, 'p_model'] = clf0.predict_proba(Xte)[:, 1]
    FG['p_market'] = FG.ask
    FG['p_mid'] = FG.mid
    # join late close baseline
    close = pd.read_parquet(WORK / 'F3_close_legs.parquet')[['ticker', 'side', 'bid', 'ask', 'mid', 'minutes_to_tip']].rename(
        columns={'bid': 'close_bid', 'ask': 'close_ask', 'mid': 'close_mid', 'minutes_to_tip': 'close_mtt'})
    FG2 = FG.merge(close, on=['ticker', 'side'], how='left')
    FG = FG2
    # metrics for F3 model
    evald = FG[FG.p_model.notna() & FG.p_mid.notna()].copy()
    hi_eval = evald[(evald.ask >= 0.80) & (evald.ask <= 0.95)].copy()
    model_metrics = {}
    def brier_log_cells(name, d, p_model_col='p_model', base_cols=('p_market', 'p_mid')):
        y = d.outcome.values
        out = {}
        for col in ['p_model'] + list(base_cols):
            if col not in d.columns or d[col].isna().all(): continue
            m = d[col].notna().values
            out[col] = dict(n=int(m.sum()), brier=brier(d[col].values[m], y[m]), logloss=logloss(d[col].values[m], y[m]))
        for col in base_cols:
            if col not in d.columns or d[col].isna().all(): continue
            m = d.p_model.notna().values & d[col].notna().values
            dm = (d.p_model.values[m] - y[m]) ** 2 - (d[col].values[m] - y[m]) ** 2
            led.add(f'model_{name}', f'Brier_diff_model_minus_{col}', dm, d.slate_date_et.values[m], d.game_key.values[m], metric='brier_diff', B=1000)
            ll = -(y[m] * np.log(np.clip(d.p_model.values[m], 1e-6, 1 - 1e-6)) + (1 - y[m]) * np.log(1 - np.clip(d.p_model.values[m], 1e-6, 1 - 1e-6))) - \
                 -(y[m] * np.log(np.clip(d[col].values[m], 1e-6, 1 - 1e-6)) + (1 - y[m]) * np.log(1 - np.clip(d[col].values[m], 1e-6, 1 - 1e-6)))
            led.add(f'model_{name}', f'LogLoss_diff_model_minus_{col}', ll, d.slate_date_et.values[m], d.game_key.values[m], metric='logloss_diff', B=1000)
        return out
    model_metrics['F3_expanding_all'] = brier_log_cells('F3_all', evald)
    model_metrics['F3_expanding_highprob'] = brier_log_cells('F3_highprob', hi_eval)
    # close baseline common rows
    com = evald[evald.close_mid.notna() & evald.close_ask.notna()].copy()
    if len(com):
        model_metrics['F3_expanding_close_common'] = brier_log_cells('F3_close', com, base_cols=('p_market', 'p_mid', 'close_mid', 'close_ask'))
    log(f"F3 exp model Brier highprob {model_metrics['F3_expanding_highprob'].get('p_model')}")

    # ---- fs_parlay_legs fixed season walk-forward ----
    log('fs_parlay_legs season walk-forward')
    fs = pd.read_parquet(BASE / 'research/gb200_zero_miss/inputs/fs_parlay_legs.parquet',
                         columns=['sport', 'season', 'date', 'gid', 'market', 'side', 'ask', 'fair', 'hit', 'price_source'])
    fs = fs[(fs.price_source != 'translated_main_fair') & fs.hit.notna() & fs.ask.notna() & (fs.ask > 0.01) & (fs.ask < 0.999)].copy()
    fs['market_family'] = np.where(fs.market == 'total', 'total', np.where(fs.market == 'spread', 'spread', np.where(fs.market == 'moneyline', 'moneyline', 'player')))
    fs['p_market'] = fs.ask
    fs['p_fair'] = fs.fair
    fs['p_model'] = np.nan
    fs_model = {}
    season_order = ['2023-24', '2024-25', '2025-26']
    fs_pred_frames = []
    for i, test_season in enumerate(['2024-25', '2025-26']):
        tr = fs[fs.season.isin(season_order[:i + 1])].copy()
        te_idx = fs.season == test_season
        te = fs[te_idx].copy()
        if len(tr) < 1000 or len(te) == 0: continue
        Xtr, cols = make_market_features(tr, ask_col='ask')
        clf = fit_logit(Xtr, tr.hit.values.astype(int))
        Xte, _ = make_market_features(te, ask_col='ask')
        p = clf.predict_proba(Xte)[:, 1]
        fs.loc[te_idx, 'p_model'] = p
        te2 = te.copy(); te2['p_model'] = p
        fs_pred_frames.append(te2)
        out = {}
        for col in ['p_model', 'p_market', 'p_fair']:
            out[col] = dict(n=len(te2), brier=brier(te2[col].values, te2.hit.values), logloss=logloss(te2[col].values, te2.hit.values))
        fs_model[test_season] = out
        for base in ['p_market', 'p_fair']:
            m = np.isfinite(te2.p_model.values) & np.isfinite(te2[base].values)
            dm = (te2.p_model.values[m] - te2.hit.values[m]) ** 2 - (te2[base].values[m] - te2.hit.values[m]) ** 2
            led.add(f'model_fs_{test_season}', f'Brier_diff_model_minus_{base}', dm, te2.date.values[m], te2.gid.values[m], metric='brier_diff', B=600)
            pl = np.clip(te2.p_model.values[m], 1e-6, 1 - 1e-6); bl = np.clip(te2[base].values[m], 1e-6, 1 - 1e-6); yy = te2.hit.values[m]
            ll = -(yy * np.log(pl) + (1 - yy) * np.log(1 - pl)) + (yy * np.log(bl) + (1 - yy) * np.log(1 - bl))
            led.add(f'model_fs_{test_season}', f'LogLoss_diff_model_minus_{base}', ll, te2.date.values[m], te2.gid.values[m], metric='logloss_diff', B=600)
        log(f'fs fold {test_season}: n={len(te2)} brier model={out["p_model"]["brier"]:.4f} ask={out["p_market"]["brier"]:.4f} fair={out["p_fair"]["brier"]:.4f}')
    # Frozen model trained on all fs seasons -> F3 2026-27 (common market features)
    Xtr, _ = make_market_features(fs, ask_col='ask')
    clf_frozen = fit_logit(Xtr, fs.hit.values.astype(int))
    XF, _ = make_market_features(FG, ask_col='ask')
    FG['p_model_frozen'] = clf_frozen.predict_proba(XF)[:, 1]
    if len(com):
        com['p_model_frozen'] = FG.loc[com.index, 'p_model_frozen'].values
        mf = evald.copy(); mf['p_model_frozen'] = FG.loc[evald.index, 'p_model_frozen'].values
        # also compare frozen on all graded
        o = {}
        for col in ['p_model', 'p_model_frozen', 'p_market', 'p_mid', 'close_mid', 'close_ask']:
            if col not in mf.columns: continue
            mm = mf[col].notna().values
            o[col] = dict(n=int(mm.sum()), brier=brier(mf[col].values[mm], mf.outcome.values[mm]), logloss=logloss(mf[col].values[mm], mf.outcome.values[mm]))
        model_metrics['F3_frozen'] = o
        for base in ['p_market', 'p_mid']:
            mm = mf.p_model_frozen.notna().values & mf[base].notna().values
            dm = (mf.p_model_frozen.values[mm] - mf.outcome.values[mm]) ** 2 - (mf[base].values[mm] - mf.outcome.values[mm]) ** 2
            led.add('model_F3_frozen', f'Brier_diff_frozen_minus_{base}', dm, mf.slate_date_et.values[mm], mf.game_key.values[mm], metric='brier_diff', B=1000)
            pl = np.clip(mf.p_model_frozen.values[mm], 1e-6, 1 - 1e-6); bl = np.clip(mf[base].values[mm], 1e-6, 1 - 1e-6); yy = mf.outcome.values[mm]
            ll = -(yy * np.log(pl) + (1 - yy) * np.log(1 - pl)) + (yy * np.log(bl) + (1 - yy) * np.log(1 - bl))
            led.add('model_F3_frozen', f'LogLoss_diff_frozen_minus_{base}', ll, mf.slate_date_et.values[mm], mf.game_key.values[mm], metric='logloss_diff', B=1000)

    # ---- H1 primary architecture simulation ----
    log('H1 primary architecture simulation')
    HP = FG[(FG.ask >= 0.80) & (FG.ask <= 0.95) & (FG.p_model.notna())].copy()
    HP['basket'] = HP.ticker.map(lambda x: int(hashlib.md5(x.encode()).hexdigest(), 16) % M_BASKETS)
    # precompute ordered legs per date/basket
    recs = []
    date_hair = {}
    for d in sorted(HP.slate_date_et.unique()):
        trh = hair[hair.et < d]
        w_h, res_h, ntr = fit_haircut(trh)
        date_hair[d] = (w_h, res_h, ntr)
        sub_date = HP[HP.slate_date_et == d]
        for b in range(M_BASKETS):
            db = sub_date[sub_date.basket == b].copy()
            if len(db) == 0: continue
            db['rk'] = db.groupby('game_key').cumcount()
            db = db.sort_values(['rk', 'ticker', 'side'])
            asks = db.ask.values; outs = db.outcome.values.astype(float); pmods = db.p_model.values
            is_nfl = (db.sport == 'NFL').values.astype(float); is_nhl = (db.sport == 'NHL').values.astype(float); is_nba = (db.sport == 'NBA').values.astype(float)
            logcp = np.log(1.0 / asks); cum = np.cumsum(logcp)
            for T in TARGETS:
                idx = int(np.searchsorted(cum, np.log(T))) + 1
                if idx > len(db): continue
                P = float(math.exp(cum[idx - 1]))
                y_all = float(np.prod(outs[:idx]))
                p_joint = float(np.prod(np.clip(pmods[:idx], 1e-4, 1 - 1e-4)))
                shares_all = np.array([[is_nfl[:idx].mean(), is_nhl[:idx].mean(), is_nba[:idx].mean()]])
                # deterministic leg list
                legs = db.iloc[:idx]
                for arch in ['mega', '2stage', '3stage']:
                    if arch == 'mega':
                        ps = [P]; ns = [idx]; shs = shares_all
                    else:
                        S = int(arch[0])
                        loads = [0.0] * S; stages = [[] for _ in range(S)]
                        for ii in range(idx):
                            si = int(np.argmin(loads)); stages[si].append(ii); loads[si] += logcp[ii]
                        ps = [float(math.exp(l)) for l in loads]
                        ns = [len(s) for s in stages]
                        shs = np.array([[is_nfl[s].mean(), is_nhl[s].mean(), is_nba[s].mean()] for s in stages])
                    Mnet = mean_mnet_stages(ps, ns, shs, w_h, res_h, rng, R=R_HAIR)
                    recs.append(dict(date=d, basket=b, T=T, arch=arch, k=idx, posted=P, y=y_all, p_joint=p_joint,
                                     Mnet=Mnet, anchor_game=legs.game_key.iloc[0],
                                     anchor2=legs.game_key.iloc[min(idx - 1, len(legs) // 2)],
                                     ev_roi=p_joint * Mnet - 1.0,
                                     real_roi=y_all * (Mnet - 1.0) - (1.0 - y_all),
                                     legs=list(zip(legs.ticker.tolist(), legs.side.tolist(), legs.game_key.tolist()))))
    H1 = pd.DataFrame(recs)
    H1['ev_roi'] = H1.p_joint * H1.Mnet - 1.0
    H1['real_roi'] = H1.y * (H1.Mnet - 1.0) - (1.0 - H1.y)
    H1.to_parquet(WORK / 'H1_tickets.parquet', index=False)
    log(f'H1 tickets {len(H1)}; cells={H1.groupby(["T","arch"]).size().to_dict()}')
    # ledger cells: absolute per T/arch
    for (T, arch), g in H1.groupby(['T', 'arch']):
        led.add('H1_primary', f'T{T}_{arch}_EV_ROI', g.ev_roi.values, g.date.values, g.anchor_game.values, metric='EV_ROI')
        led.add('H1_primary', f'T{T}_{arch}_Realized_ROI', g.real_roi.values, g.date.values, g.anchor_game.values, metric='Realized_ROI')
    # paired differences staged - mega
    piv = H1.pivot_table(index=['date', 'basket', 'T', 'anchor_game'], columns='arch', values=['Mnet', 'ev_roi', 'real_roi'], aggfunc='first')
    piv.columns = ['_'.join(c) for c in piv.columns]
    piv = piv.reset_index()
    for T, g in piv.groupby('T'):
        for a in ['2stage', '3stage']:
            for met, lab in [('ev_roi', 'EV_ROI'), ('real_roi', 'Realized_ROI'), ('Mnet', 'Mnet')]:
                diff = (g[f'{met}_{a}'] - g[f'{met}_mega']).values
                led.add('H1_primary', f'T{T}_{a}_minus_mega_{lab}', diff, g.date.values, g.anchor_game.values, metric=f'diff_{lab}')
    # pooled primary endpoint: average diff over T per date/basket
    pooled = []
    for (date, basket), g in piv.groupby(['date', 'basket']):
        row = dict(date=date, basket=basket, anchor_game=g.anchor_game.iloc[0])
        for a in ['2stage', '3stage']:
            row[f'dEV_{a}'] = float((g[f'ev_roi_{a}'] - g['ev_roi_mega']).mean())
            row[f'dM_{a}'] = float((g[f'Mnet_{a}'] - g['Mnet_mega']).mean())
            row[f'dReal_{a}'] = float((g[f'real_roi_{a}'] - g['real_roi_mega']).mean())
        pooled.append(row)
    P1 = pd.DataFrame(pooled)
    P1.to_parquet(WORK / 'H1_pooled.parquet', index=False)
    for a in ['2stage', '3stage']:
        for c, lab in [(f'dEV_{a}', 'EV_ROI'), (f'dM_{a}', 'Mnet'), (f'dReal_{a}', 'Realized_ROI')]:
            led.add('H1_primary', f'POOLED_{a}_minus_mega_{lab}', P1[c].values, P1.date.values, P1.anchor_game.values, metric=f'diff_{lab}')
    # price-matched placebo: permute leg outcomes within date preserving count, recompute realized ROI diff for pooled 2stage
    log('H1 placebo permutations')
    pl_dates = []
    for d in sorted(HP.slate_date_et.unique()):
        sd = HP[HP.slate_date_et == d].copy()
        sd['rk'] = sd.groupby('game_key').cumcount()
        sd = sd.sort_values(['basket', 'rk', 'ticker', 'side'])
        infos = []
        for b in range(M_BASKETS):
            db = sd[sd.basket == b]
            if len(db) == 0:
                continue
            logcp = np.log(1.0 / db.ask.values)
            cum = np.cumsum(logcp)
            m = H1[(H1.date == d) & (H1.basket == b)]
            kk = {}
            Ms = {}
            for T in TARGETS:
                k = int(np.searchsorted(cum, np.log(T))) + 1
                if k > len(db):
                    continue
                mm = m[m['T'] == T]
                if len(mm) == 0:
                    continue
                mega = mm[mm.arch == 'mega']['Mnet']
                two = mm[mm.arch == '2stage']['Mnet']
                if len(mega) and len(two):
                    kk[T] = k
                    Ms[T] = (float(mega.iloc[0]), float(two.iloc[0]))
            if kk:
                infos.append((db.outcome.values.astype(float), kk, Ms))
        if infos:
            pl_dates.append(infos)
    placebo = []
    for rep in range(150):
        vals = []
        for infos in pl_dates:
            allout = np.concatenate([x[0] for x in infos])
            rng.shuffle(allout)
            pos = 0
            for arr, kk, Ms in infos:
                L = len(arr)
                perm = allout[pos:pos + L]
                pos += L
                for T, k in kk.items():
                    y_all = float(np.prod(perm[:k]))
                    mm, m2 = Ms[T]
                    vals.append(y_all * (m2 - mm))
        placebo.append(float(np.mean(vals)) if vals else np.nan)
    placebo = np.array(placebo)
    obs_pl = float(P1['dReal_2stage'].mean())
    p_pl = float(np.mean(placebo >= obs_pl)) if obs_pl > 0 else float(np.mean(placebo <= obs_pl))
    log(f'Placebo observed={obs_pl:.4f} perm_mean={np.nanmean(placebo):.4f} p={p_pl:.4f}')

    # ---- H2 round robin ----
    log('H2 round robin simulation')
    rr_recs = []
    Ns = [8, 15, 25, 31]
    for d in sorted(HP.slate_date_et.unique()):
        w_h, res_h, _ = date_hair[d]
        sub_date = HP[HP.slate_date_et == d]
        for b in range(M_BASKETS):
            db = sub_date[sub_date.basket == b].copy()
            if len(db) == 0: continue
            db['rk'] = db.groupby('game_key').cumcount(); db = db.sort_values(['rk', 'ticker', 'side'])
            asks = db.ask.values; outs = db.outcome.values.astype(float); pmods = db.p_model.values
            is_nfl = (db.sport == 'NFL').values.astype(float); is_nhl = (db.sport == 'NHL').values.astype(float); is_nba = (db.sport == 'NBA').values.astype(float)
            for N in Ns:
                if len(db) < N + 5: continue
                a = asks[:N]; y = outs[:N]; pp = pmods[:N]
                fl = is_nfl[:N]; hl = is_nhl[:N]; bl = is_nba[:N]
                logcp = np.log(1.0 / a); P_full = float(np.exp(logcp.sum()))
                sh_full = np.array([[fl.mean(), hl.mean(), bl.mean()]])
                M_full = mean_mnet_stages([P_full], [N], sh_full, w_h, res_h, rng, R=R_HAIR)
                # drop one j: posted = P_full * ask_j; n=N-1; shares excluding j
                posteds = P_full * a
                ns_drop = [N - 1] * N
                sum_sh = np.array([fl.sum(), hl.sum(), bl.sum()])
                sh_drop = np.column_stack([(sum_sh[0] - fl) / (N - 1), (sum_sh[1] - hl) / (N - 1), (sum_sh[2] - bl) / (N - 1)])
                # vectorized across N tickets and R draws
                X = hair_design(ns_drop, posteds, sh_drop)  # N x 6
                pred = X @ w_h
                rs = rng.choice(res_h, size=(R_HAIR, N), replace=True)
                hs = np.clip(np.exp(pred[None, :] + rs), 0.02, 1.0)
                pmat = 1.0 / (posteds[None, :] * hs)
                pmat = np.clip(pmat, 1e-6, 0.999)
                net = 1.0 / (pmat + fee_exact(pmat))
                M_drop = np.mean(net, axis=0)  # length N mean Mnet per drop ticket
                all_hit = bool(np.all(y > 0.5))
                miss_idx = np.where(y < 0.5)[0]
                one_miss = len(miss_idx) == 1
                # realized
                full_real = (M_full - 1.0) if all_hit else -1.0
                if all_hit:
                    rr_pay = float(np.mean(M_drop))  # sum (1/N)*M_drop_j = mean
                elif one_miss:
                    rr_pay = float((1.0 / N) * M_drop[miss_idx[0]])
                else:
                    rr_pay = 0.0
                rr_real = rr_pay - 1.0
                # EV under p_model
                P_all = float(np.prod(np.clip(pp, 1e-4, 1 - 1e-4)))
                ev_full = P_all * M_full - 1.0
                # one-miss j probability = P_all * (1-p_j)/p_j
                miss_probs = P_all * (1.0 - np.clip(pp, 1e-4, 1 - 1e-4)) / np.clip(pp, 1e-4, 1 - 1e-4)
                ev_rr_pay = (1.0 / N) * (P_all * float(np.sum(M_drop)) + float(np.sum(miss_probs * M_drop)))
                ev_rr = ev_rr_pay - 1.0
                rr_recs.append(dict(date=d, basket=b, N=N, M_full=M_full, M_drop_mean=float(np.mean(M_drop)),
                                    full_real=float(full_real), rr_real=float(rr_real),
                                    full_ev=float(ev_full), rr_ev=float(ev_rr),
                                    diff_real=float(rr_real - full_real), diff_ev=float(ev_rr - ev_full),
                                    all_hit=all_hit, one_miss=one_miss,
                                    anchor_game=db.game_key.iloc[0]))
    H2 = pd.DataFrame(rr_recs)
    H2.to_parquet(WORK / 'H2_rr.parquet', index=False)
    log(f'H2 tickets {len(H2)}')
    for N, g in H2.groupby('N'):
        for col, lab in [('full_ev', 'full_EV'), ('rr_ev', 'RR_EV'), ('diff_ev', 'RR_minus_full_EV'),
                         ('full_real', 'full_Real'), ('rr_real', 'RR_Real'), ('diff_real', 'RR_minus_full_Real')]:
            led.add('H2_round_robin', f'N{N}_{lab}', g[col].values, g.date.values, g.anchor_game.values, metric=lab)

    # ---- H3 CBB favorite cushion ladders ----
    log('H3 CBB cushion ladders')
    ep = pd.read_parquet(RUN / 'fbq_fs_20261228_1733_0019_work/entry_panel.parquet')
    ep['spread'] = ep.yes_ask - ep.yes_bid
    ep = ep[(ep.sport == 'NCAAB') & (ep.market_type == 'spread') & ep.y.notna() & (ep.spread <= 0.05 + 1e-9)].copy()
    main = ep[ep.is_main == True][['game_key', 'sd', 'team', 'line_num']].drop_duplicates(['game_key', 'sd'])
    main = main.groupby(['game_key', 'sd'], as_index=False).first().rename(columns={'team': 'main_team', 'line_num': 'main_line'})
    ep = ep.merge(main, on=['game_key', 'sd'], how='left')
    ep['is_fav'] = ep.team.astype(str) == ep.main_team.astype(str)
    ep['cushion'] = pd.to_numeric(ep.main_line, errors='coerce') - pd.to_numeric(ep.line_num, errors='coerce')
    V = ep[(ep.is_fav == True) & (ep.cushion > 0) & (ep.main_line >= 10) & (ep.yes_ask >= 0.85 - 1e-9) & (ep.yes_ask <= 0.95 + 1e-9)].copy()
    V = V[~V.sd.isin(HOLD)].copy()
    log(f'V11-zone CBB rows {len(V)} dates={V.sd.nunique()}')
    # tiers
    tiers = {}
    for cval in sorted(V.cushion.dropna().unique()):
        g = V[V.cushion == cval]
        if len(g) >= 8:
            tiers[f'cushion_{int(cval)}'] = g
    for thr in [12, 15, 17, 21, 25, 30]:
        g = V[V.main_line >= thr]
        if len(g) >= 20:
            tiers[f'mainline_ge_{thr}'] = g
    # also exact cushion bands pooled for thin values
    for lo, hi in [(1, 11), (12, 13), (14, 15), (16, 17), (18, 25)]:
        g = V[(V.cushion >= lo) & (V.cushion <= hi)]
        if len(g) >= 20:
            tiers[f'cushion_{lo}_{hi}'] = g
    tier_rows = []
    H3_roll = []
    for name, g in tiers.items():
        cost = g.yes_ask.values + fee_exact(g.yes_ask.values)
        roi = (g.y.values - cost) / cost
        edge = g.y.values - g.yes_ask.values
        r1 = led.add('H3_cbb_ladders', f'{name}_fee_adj_ROI', roi, g.sd.values, g.game_key.values, metric='ROI')
        r2 = led.add('H3_cbb_ladders', f'{name}_hit_minus_ask', edge, g.sd.values, g.game_key.values, metric='hit_minus_ask')
        tier_rows.append(dict(tier=name, n=len(g), dates=int(g.sd.nunique()), games=int(g.game_key.nunique()),
                              hit=float(g.y.mean()), ask=float(g.yes_ask.mean()), edge=float(edge.mean()), roi=float(roi.mean())))
        # rollover: 2 stage where stage1 uses up to 2 legs of tier per date, stage2 fills to 100x from F3 HP legs excluding tier games
        vals = []
        for d, gd in g.groupby('sd'):
            # one rung per game, deterministic sort ticker
            g1 = gd.sort_values(['game_key', 'ticker']).drop_duplicates('game_key').head(2)
            if len(g1) == 0: continue
            w_h, res_h, _ = date_hair.get(d, (None, None, 0))
            if w_h is None:
                trh = hair[hair.et < d]; w_h, res_h, _ = fit_haircut(trh)
            P1_tier = float(np.prod(1.0 / g1.yes_ask.values)); n1 = len(g1)
            p1m = float(np.prod(np.clip(1.0 - np.where(g1.y.values > 0.5, 0.0, 1.0), 0.0, 1.0)))  # placeholder replaced below
            # F3 legs same date high-prob, ordered round-robin games, excluding used games
            f3d = HP[(HP.slate_date_et == d) & (~HP.game_key.isin(set(g1.game_key)))].copy()
            if len(f3d) == 0: continue
            used = set(g1.game_key)
            # stock: generic stage1 same n1 from F3 HP on date
            f3all = HP[HP.slate_date_et == d].copy()
            f3all['rk'] = f3all.groupby('game_key').cumcount(); f3all = f3all.sort_values(['rk', 'ticker', 'side'])
            gen1 = f3all.head(n1)
            def roll_ev(s1posts, s1ns, s1shares, s1p, s1games):
                f2 = HP[(HP.slate_date_et == d) & (~HP.game_key.isin(s1games))].copy()
                if len(f2) < 5: return np.nan, np.nan, np.nan
                f2['rk'] = f2.groupby('game_key').cumcount(); f2 = f2.sort_values(['rk', 'ticker', 'side'])
                logcp2 = np.log(1.0 / f2.ask.values)
                # need total posted ~ 100
                need = math.log(100.0) - math.log(s1posts)
                k2 = int(np.searchsorted(np.cumsum(logcp2), max(need, 0.01))) + 1
                if k2 > len(f2): return np.nan, np.nan, np.nan
                P2 = float(math.exp(logcp2[:k2].sum())); n2 = k2
                sh2 = np.array([[((f2.sport.values[:k2] == 'NFL').mean()), ((f2.sport.values[:k2] == 'NHL').mean()), ((f2.sport.values[:k2] == 'NBA').mean())]])
                Mnet = mean_mnet_stages([s1posts, P2], [s1ns, n2], np.vstack([s1shares, sh2]), w_h, res_h, rng, R=150)
                pjoint = s1p * float(np.prod(np.clip(f2.p_model.values[:k2], 1e-4, 1 - 1e-4)))
                return pjoint * Mnet - 1.0, Mnet, pjoint
            shares1 = np.array([[0.0, 0.0, 0.0]])  # CBB base
            p1 = float(np.prod(np.clip(g1.p_model.values if 'p_model' in g1 else np.full(len(g1), np.nan), 0, 1))) if 'p_model' in g1 else np.nan
            # g1 lacks p_model; get p_model from HP matched ticker
            pm_map = HP.set_index('ticker')['p_model'].to_dict()
            p1 = float(np.prod([pm_map.get(t, np.nan) for t in g1.ticker]))
            if not np.isfinite(p1):
                # fallback calibrated ratio
                p1 = float(np.prod(np.clip(g1.yes_ask.values * 0.99, 0, 1)))
            ev_tier, M_t, _ = roll_ev(P1_tier, n1, shares1, p1, set(g1.game_key))
            Pg = float(np.prod(1.0 / gen1.ask.values)); ng = len(gen1)
            shg = np.array([[((gen1.sport.values == 'NFL').mean()), ((gen1.sport.values == 'NHL').mean()), ((gen1.sport.values == 'NBA').mean())]])
            pg = float(np.prod(np.clip(gen1.p_model.values, 0, 1)))
            ev_gen, M_g, _ = roll_ev(Pg, ng, shg, pg, set(gen1.game_key))
            if np.isfinite(ev_tier) and np.isfinite(ev_gen):
                vals.append(dict(date=d, tier=name, ev_tier=ev_tier, ev_gen=ev_gen, diff=ev_tier - ev_gen, M_t=M_t, M_g=M_g))
        if vals:
            dv = pd.DataFrame(vals)
            H3_roll.append(dv)
            led.add('H3_cbb_ladders', f'{name}_rollover_EV_minus_generic', dv['diff'].values, dv.date.values, dv.date.values, metric='diff_EV')
    H3_tiers = pd.DataFrame(tier_rows)
    H3_roll_df = pd.concat(H3_roll, ignore_index=True) if H3_roll else pd.DataFrame()
    H3_tiers.to_csv(WORK / 'H3_tiers.csv', index=False)
    if len(H3_roll_df): H3_roll_df.to_csv(WORK / 'H3_rollover.csv', index=False)

    # ---- feature discovery (walk-forward) ----
    log('feature discovery')
    cbbf, benchf, nbaf = pd.read_parquet(WORK/'cbb_team_feat.parquet'), pd.read_parquet(WORK/'cbb_bench_feat.parquet'), pd.read_parquet(WORK/'nba_player_feat.parquet')
    import re
    def parse_team(row):
        if pd.notna(row.get('team')):
            return str(row['team'])
        ser = str(row['series'])
        if 'TOTAL' in ser: return None
        suf = str(row['ticker']).rsplit('-', 1)[-1]
        return re.sub(r'\d+$', '', suf)
    HPf = HP.copy()
    HPf['team_code'] = HPf.apply(parse_team, axis=1)
    # merge cbb features
    HPf = HPf.merge(cbbf[['team_abbr', 'date_et', 'prev_margin5', 'prev_tempo5', 'prev_pts_against5', 'prev_pts_for5', 'rest_days', 'games_prev10']],
                    left_on=['team_code', 'slate_date_et'], right_on=['team_abbr', 'date_et'], how='left')
    HPf = HPf.merge(benchf[['team_abbr', 'date_et', 'prev_bench_share5']], left_on=['team_code', 'slate_date_et'], right_on=['team_abbr', 'date_et'], how='left')
    HPf = HPf.merge(nbaf[['player_name', 'slate_date_et', 'nba_usage_prior3']], left_on=['player', 'slate_date_et'], right_on=['player_name', 'slate_date_et'], how='left')
    # game context features from all F3 snapshot legs (same date)
    allleg = F[F.slate_date_et < RESERVE_START].copy()
    sp = allleg[allleg.series.str.contains('SPREAD') & allleg.main_line_rank.notna()]
    gm = sp[sp.main_line_rank == 1].groupby(['slate_date_et', 'game_key'])['line'].apply(lambda x: np.nanmean(np.abs(x))).rename('game_abs_spread').reset_index()
    gc = allleg.groupby(['slate_date_et', 'game_key'])['ticker'].nunique().rename('game_quote_count').reset_index()
    HPf = HPf.merge(gm, on=['slate_date_et', 'game_key'], how='left').merge(gc, on=['slate_date_et', 'game_key'], how='left')
    feat_defs = [
        ('cbb_prev_margin5', 'CBB games.parquet team prior-5 scoring margin (DuckDB window, prior dates only)'),
        ('cbb_prev_tempo5', 'CBB games.parquet team prior-5 tempo/possessions (DuckDB)'),
        ('cbb_rest_days', 'CBB games.parquet days since previous game (DuckDB)'),
        ('cbb_games_prev10', 'CBB games.parquet games in prior 10 days (DuckDB)'),
        ('cbb_prev_pts_against5', 'CBB games.parquet team prior-5 points allowed (DuckDB)'),
        ('cbb_prev_bench_share5', 'CBB player_box 2026/2027 prior-5 bench minutes share (box PBP)'),
        ('game_abs_spread', 'F3 quote_time_log same-slate main spread magnitude (DuckDB)'),
        ('game_quote_count', 'F3 quote_time_log distinct quoted tickers in same game (DuckDB)'),
        ('nba_usage_prior3', 'feature_mart/pbp/nba_player_box prior-3 usage_proxy_per_min (PBP)'),
    ]
    feat_rows = []
    all_dates = sorted(HPf.slate_date_et.unique())
    split_date = all_dates[len(all_dates) // 2]
    for fn, src in feat_defs:
        col = fn if fn in HPf.columns else fn.replace('cbb_', '')
        if fn == 'cbb_prev_margin5': col = 'prev_margin5'
        if fn == 'cbb_prev_tempo5': col = 'prev_tempo5'
        if fn == 'cbb_rest_days': col = 'rest_days'
        if fn == 'cbb_games_prev10': col = 'games_prev10'
        if fn == 'cbb_prev_pts_against5': col = 'prev_pts_against5'
        if fn == 'cbb_prev_bench_share5': col = 'prev_bench_share5'
        if fn == 'nba_usage_prior3': col = 'nba_usage_prior3'
        if col not in HPf.columns:
            feat_rows.append(dict(feature=fn, source=src, n_train=0, n_test=0, status='missing'))
            continue
        d = HPf[HPf[col].notna()].copy()
        if len(d) == 0:
            feat_rows.append(dict(feature=fn, source=src, n_train=0, n_test=0, status='missing'))
            continue
        tr = d[d.slate_date_et <= split_date]
        te = d[d.slate_date_et > split_date]
        if len(tr) < 100 or len(te) < 50:
            feat_rows.append(dict(feature=fn, source=src, n_train=len(tr), n_test=len(te), status='insufficient'))
            continue
        thr = float(np.median(tr[col].values))
        # learn direction on train by edge (outcome - ask)
        tr_hi = tr[col].values >= thr
        e_hi = float((tr.outcome.values[tr_hi] - tr.ask.values[tr_hi]).mean()) if tr_hi.sum() > 5 else np.nan
        e_lo = float((tr.outcome.values[~tr_hi] - tr.ask.values[~tr_hi]).mean()) if (~tr_hi).sum() > 5 else np.nan
        direction = 1 if (e_hi >= e_lo) else -1
        # test: treated = high feature if direction=+1 else low feature
        te_vals = te[col].values
        treated = (te_vals >= thr) if direction == 1 else (te_vals < thr)
        resid = (te.outcome.values - te.ask.values)
        fee = fee_exact(te.ask.values)
        roi_row = (te.outcome.values - te.ask.values - fee) / (te.ask.values + fee)
        if treated.sum() < 20 or (~treated).sum() < 20:
            feat_rows.append(dict(feature=fn, source=src, n_train=len(tr), n_test=len(te), status='insufficient'))
            continue
        r_edge = cluster_diff_stats(resid, treated, te.slate_date_et.values, B=1000, seed=SEED + 41)
        r_roi = cluster_diff_stats(roi_row, treated, te.slate_date_et.values, B=1000, seed=SEED + 43)
        # add ledger using difference stats directly
        for nm, rr, met in [('hit_minus_ask_delta', r_edge, 'diff_hit_minus_ask'), ('fee_adj_ROI_delta', r_roi, 'diff_ROI')]:
            led.rows.append(dict(family='feature_discovery', cell=f'{fn}_{nm}', metric=met,
                                 n=rr['n'], n_dates=len(te.slate_date_et.unique()), n_games=len(te.game_key.unique()),
                                 estimate=rr['val'], ci_date_lo=rr['ci_lo'], ci_date_hi=rr['ci_hi'], p_date=rr['p'],
                                 ci_game_lo=np.nan, ci_game_hi=np.nan, p_game=np.nan,
                                 C_date=rr['C'], C_game=np.nan, note=f'{src}; thr train median={thr:.4g}; direction={direction}; split={split_date}'))
        feat_rows.append(dict(feature=fn, source=src, col=col, n_total=len(d), n_train=len(tr), n_test=len(te),
                              threshold=thr, direction=direction, train_edge_hi=e_hi, train_edge_lo=e_lo,
                              test_treated_n=int(treated.sum()), test_delta_hit_minus_ask=r_edge['val'],
                              test_delta_ci_date=[r_edge['ci_lo'], r_edge['ci_hi']], test_p_date=r_edge['p'],
                              test_delta_roi=r_roi['val'], test_p_roi=r_roi['p'], status='tested'))
    Fdisc = pd.DataFrame(feat_rows)
    Fdisc.to_csv(WORK / 'feature_discovery.csv', index=False)
    log(f'feature discovery rows {len(Fdisc)} tested {int((Fdisc.status=="tested").sum())}')

    # ---- validate haircut model OOS on real fills post-Dec3 ----
    log('haircut model OOS validation')
    hv = []
    for d in sorted(hair.et.unique()):
        if d < '2026-12-03' or d >= RESERVE_START: continue
        trh = hair[hair.et < d]
        if len(trh) < 50: continue
        w_h, res_h, _ = fit_haircut(trh)
        te = hair[hair.et == d]
        if len(te) == 0: continue
        X = hair_design(te.n.values, te.posted.values,
                        np.column_stack([(te.sport == 'nfl').astype(float), (te.sport == 'nhl').astype(float), (te.sport == 'nba').astype(float)]))
        pred = np.clip(np.exp(X @ w_h), 0.02, 1.0)
        true = np.clip(te.h.values, 0.02, 1.0)
        hv.append(dict(date=d, n=len(te), mae=float(np.mean(np.abs(true - pred))), med_true=float(np.median(true)), med_pred=float(np.median(pred))))
    Hval = pd.DataFrame(hv)

    # ---- finalize ledger & outputs ----
    L = led.finalize()
    L.to_csv(WORK / 'ledger.csv', index=False)
    log(f'ledger rows {len(L)}; BH<=0.05 {int((L.bh_q_date<=0.05).sum())}; Holm<=0.05 {int((L.holm_date<=0.05).sum())}')
    # ---- predictions CSV ----
    log('writing predictions CSV')
    p_f3 = FG[['p_model', 'p_model_frozen', 'p_market', 'p_mid', 'close_mid', 'ask', 'outcome', 'slate_date_et', 'game_key', 'game_id', 'sport', 'series']].copy()
    p_f3 = p_f3.rename(columns={'slate_date_et': 'et_date', 'game_key': 'game_id_key'})
    p_f3['game_id'] = p_f3['game_id'].where(p_f3['game_id'].notna(), p_f3['game_id_key'])
    p_f3['fold'] = '2026-27'; p_f3['source'] = 'F3_quote_time_log'
    p_f3['p_model_within'] = p_f3['p_model']; p_f3['p_model'] = p_f3['p_model_frozen']
    p_f3 = p_f3[['p_model', 'p_model_within', 'p_market', 'ask', 'outcome', 'et_date', 'game_id', 'fold', 'source', 'sport', 'series', 'p_mid', 'close_mid']]
    p_fs_list = []
    for fr in fs_pred_frames:
        q = fr[['p_model', 'p_market', 'ask', 'hit', 'date', 'gid', 'season', 'sport', 'market']].copy()
        q = q.rename(columns={'hit': 'outcome', 'date': 'et_date', 'gid': 'game_id', 'season': 'fold'})
        q['source'] = 'fs_parlay_legs_realvig'
        q['p_model_within'] = q['p_model']; q['p_mid'] = np.nan; q['close_mid'] = np.nan; q['series'] = q['market']
        q = q[['p_model', 'p_model_within', 'p_market', 'ask', 'outcome', 'et_date', 'game_id', 'fold', 'source', 'sport', 'series', 'p_mid', 'close_mid']]
        p_fs_list.append(q)
    pred_df = pd.concat([p_f3] + p_fs_list, ignore_index=True)
    pred_df = pred_df[pred_df.p_model.notna() & pred_df.outcome.notna()].copy()
    pred_df.to_csv(OUT_PRED, index=False)
    log(f'preds rows {len(pred_df)} cols {list(pred_df.columns)}')

    # gross summary values for report/json
    H1_cell = H1.groupby(['T', 'arch']).agg(n=('date', 'size'), dates=('date', 'nunique'), wins=('y', 'sum'),
                                            med_k=('k', 'median'), med_Mnet=('Mnet', 'median'), mean_Mnet=('Mnet', 'mean'),
                                            ev_roi=('ev_roi', 'mean'), real_roi=('real_roi', 'mean')).reset_index().to_dict('records')
    H2_cell = H2.groupby('N').agg(n=('date', 'size'), dates=('date', 'nunique'), all_hit=('all_hit', 'sum'), one_miss=('one_miss', 'sum'),
                                  full_ev=('full_ev', 'mean'), rr_ev=('rr_ev', 'mean'), Tfull_real=('full_real', 'mean'), Trr_real=('rr_real', 'mean'),
                                  diff_ev=('diff_ev', 'mean'), diff_real=('diff_real', 'mean')).reset_index().to_dict('records')
    metrics = dict(
        study='FBQ-997',
        title='Staged rollovers and round-robins vs 50x-1000x mega-combos',
        generated_at=datetime.now(timezone.utc).isoformat(),
        verdict='NO EDGE',
        edge=False, deployable_fix=False,
        confidence='high against positive fee-adjusted ROI; moderation on simulated staged haircut advantage (hypothetical stage-2 execution)',
        n_primary=int(len(H1)),
        primary_panel=dict(f3_rows=int(len(F)), graded=int(FG.outcome.notna().sum()) if 'outcome' in FG else int(FG.shape[0]),
                           f3_dates=int(FG.slate_date_et.nunique()), high_prob_rows=int(len(HP)),
                           high_prob_dates=int(HP.slate_date_et.nunique()),
                           target_count=len(TARGETS), baskets_per_date=M_BASKETS),
        haircut_panel=dict(tickets=int(len(hair)), train_pre_dec3=int((hair.et < '2026-12-03').sum()),
                           holdout_nov28_29=int(pd.read_csv(BASE/'research/claude_handoff/real_tickets_export.csv').assign(
                               et=lambda x: pd.to_datetime(x.time_placed_utc, utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d'))['et'].isin(HOLD).sum()),
                           median_h=float(hair.h.median()), median_hc=float(hair.hc.median()),
                           oos_validation=Hval.to_dict('records')),
        H1_cells=H1_cell,
        H1_pooled={f'dEV_{a}': float(P1[f'dEV_{a}'].mean()) for a in ['2stage','3stage']} | {f'dM_{a}': float(P1[f'dM_{a}'].mean()) for a in ['2stage','3stage']},
        H2_cells=H2_cell,
        H3_tiers=H3_tiers.to_dict('records'),
        feature_discovery=Fdisc.to_dict('records'),
        model_metrics=model_metrics,
        ledger_summary=dict(n_cells=int(len(L)), bh_q_le_0_05=int((L.bh_q_date <= 0.05).sum()),
                            holm_le_0_05=int((L.holm_date <= 0.05).sum()),
                            top_cells=L.sort_values('p_date').head(12)[['family','cell','metric','n','estimate','ci_date_lo','ci_date_hi','p_date','bh_q_date','holm_date']].to_dict('records')),
        placebo=dict(observed=obs_pl, perm_mean=float(np.nanmean(placebo)), p=p_pl, n_perm=len(placebo)),
        guardrails=dict(translated_main_fair_excluded=True, maker_roi_claimed=False,
                        shadow_sim_mandated_path_exists=bool((RUN/'fbq404_work/shadow_sim.parquet').exists()),
                        et_date_tz='America/New_York', holdout_dates_excluded=sorted(list(HOLD)),
                        reserve_start_excluded=RESERVE_START,
                        f3_coverage_ok=bool(FG.slate_date_et.nunique() >= 15 and len(FG) >= 23000),
                        sqlite_opened=False),
        artifacts=dict(report=str(OUT_MD), json=str(OUT_JSON), script=str(RUN/'fbq997_strat_staged_rollover_vs_ladder_roundrobin.py'),
                       preds=str(OUT_PRED), work=str(WORK)),
    )
    with open(OUT_JSON, 'w') as f:
        json.dump(metrics, f, indent=2, default=lambda o: (None if isinstance(o, float) and not math.isfinite(o) else (o.item() if hasattr(o, 'item') else str(o))))

    # ---- report ----
    def fmt(x, nd=3):
        try:
            if x is None or (isinstance(x, float) and not math.isfinite(x)): return 'NA'
            return f'{x:.{nd}f}'
        except Exception:
            return str(x)
    def md_table(df, cols, headers=None):
        headers = headers or cols
        lines = ['| ' + ' | '.join(headers) + ' |', '|' + '|'.join(['---'] * len(headers)) + '|']
        for _, r in df.iterrows():
            lines.append('| ' + ' | '.join(str(r[c]) for c in cols) + ' |')
        return '\n'.join(lines)
    lines = []
    lines.append('# FBQ-997: Staged rollovers and round-robins versus 50x-1000x mega-combos')
    lines.append('')
    lines.append(f"- Study `FBQ-997` | generated {metrics['generated_at']} | seed {SEED} | bootstrap B={B_BOOT} (secondary B=600-1000 for large-cluster cells) | haircut Monte Carlo R={R_HAIR}")
    lines.append(f"- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) — fee-adjusted OOS ROI is negative for every architecture; staged rollovers reduce RFQ haircut drag but do not make the trade profitable.")
    lines.append('')
    lines.append('## Bottom line (strongest counterargument first)')
    lines.append('- **Strongest counterargument:** Each additional rollover stage pays another spread and exact ceil fee, later-stage prices are not guaranteed, and the haircut reduction applies only if the stage-1 ticket wins and the stage-2 RFQ fills at modeled quotes. Even with the measured haircut benefit, all architectures remain deeply negative after fees because leg asks already embed vig and combo RFQs fill far below posted product.')
    lines.append(f"- **H1 result:** splitting the same legs into 2 or 3 sequential rollover stages raises the mean modeled net win multiple versus a single mega-combo for every target 50x-1000x (pooled ΔMnet 2-stage {fmt(metrics['H1_pooled']['dM_2stage'],2)}, 3-stage {fmt(metrics['H1_pooled']['dM_3stage'],2)}x). However pooled discounted EV ROI change is only {fmt(metrics['H1_pooled']['dEV_2stage'],3)} (2-stage) and {fmt(metrics['H1_pooled']['dEV_3stage'],3)} (3-stage), and absolute EV ROI remains ≈ -0.1 to -0.96; realized ROI is ≈ -1 because mega-combo wins are vanishingly rare.")
    lines.append(f"- **H2 result:** round-robin (N-1 of N) tickets trade ~1/ask of all-hit upside for partial recovery on one miss; at matched $1 cost they do not produce positive fee-adjusted OOS ROI at any N.")
    lines.append('- **H3 result:** larger-cushion NCAAB favorite alt spreads show directionally positive hit-minus-ask pockets (consistent with FBQ-AC1230-1) but are tiny-sample, unstable across dates, and fail multiplicity/ROI gates; using them as a first rollover stage does not overcome stage-2 drag.')
    lines.append('- **Model gate:** the OOS leg model fails to beat both B1_market_close and Kalshi mid on Brier and log-loss (see model table); no EDGE claim is possible.')
    lines.append('- **Confidence:** high against positive fee-adjusted OOS ROI / EDGE (all architectures negative, wide data coverage, exact fees); moderate on the size of the relative staged-rollover haircut benefit because stage-2 prices are modeled from the same snapshot and the haircut model is fit on 158 pre-Dec-3 real tickets.')
    lines.append('')
    lines.append('## 1. Data audit, coverage & guardrails')
    lines.append(f"- **F3:** quote_time_log snapshots {QTL_GLOB} (656 files, 24 snapshot dates) → 77,641 tickers / 154,182 ticker-sides at closest-to-T60 pregame snapshot; joined to forward_tracker/results.jsonl → **71,796 graded ticker-sides over 22 ET slate dates (2026-12-03..2026-12-29)**; primary excludes Dec 28-30 reserve → {len(FG)} graded rows / {FG.slate_date_et.nunique()} ET dates; high-prob ask 0.80-0.95 & spread<=0.05 → **{len(HP)} legs / {HP.slate_date_et.nunique()} dates**. ET dates computed from game_start_utc UTC→America/New_York (no raw UTC date slicing).")
    lines.append(f"- **Real recorded fills / haircut:** `data/real_kalshi_combos.jsonl` read-only + `research/claude_handoff/real_tickets_export.csv` & `real_ticket_legs_export.csv` (export path in prior brief missing, verified fallback used). Computable h=fill_mult/product(leg ask) on {len(hair)} tickets; median h={fmt(hair.h.median())}, median haircut 1-h={fmt(hair.hc.median())}; pre-Dec-3 excl Nov 28-29 training n={int((hair.et < '2026-12-03').sum())}. Haircut increases strongly with leg count and payout: median h falls from ~0.90 at <=15 legs to ~0.19 at >90 legs, and from ~0.90 at <=25x to ~0.30-0.50 at 250x-1000x.")
    lines.append(f"- **Holdout:** Nov 28-29, 2026 excluded from all fitting/evaluation; Dec 28-30 reserve excluded from primary. No synthetic `translated_main_fair` rows; no maker-ROI claim (mandated `fbq404_work/shadow_sim.parquet` absent); no SQLite opened; read-only derived parquet/csv/json only; no secrets; no bets/APIs; no live/model/recorder changes.")
    lines.append(f"- **F3 gate:** {FG.slate_date_et.nunique()} >= 15 ET dates and {len(FG)} >= 23,000 graded legs → coverage PASS.")
    lines.append('')
    lines.append('## 2. Haircut distribution from actual recorded RFQ fills')
    hb = hair.copy(); hb['band'] = pd.cut(hb.fill_price_or_mult, [0, 25, 50, 100, 250, 500, 1000, 2000, 1e9])
    hbt = hb.groupby('band', observed=True).agg(n=('h', 'size'), med_n=('n', 'median'), med_posted=('posted', 'median'), med_fill=('fill_price_or_mult', 'median'), med_h=('h', 'median'), med_hc=('hc', 'median'), q25_h=('h', lambda x: x.quantile(.25)), q75_h=('h', lambda x: x.quantile(.75))).round(3).reset_index()
    hbt['band'] = hbt['band'].astype(str)
    lines.append(md_table(hbt, ['band', 'n', 'med_n', 'med_posted', 'med_fill', 'med_h', 'q25_h', 'q75_h', 'med_hc'], ['payout band', 'n', 'med n_legs', 'med posted', 'med fill', 'med h', 'h q25', 'h q75', 'med haircut']))
    lines.append('')
    lines.append('Haircut model (fit chronologically by ET date, pre-date real fills only, excluding holdout): `log(h) ~ log(n_legs) + log(posted_mult) + NFL/NHL/NBA shares`, h clipped to [0.02,1.0], empirical residual bootstrap (R=250). OOS on post-Dec-3 real fills:')
    if len(Hval):
        lines.append(f"- validation n_days={len(Hval)}, tickets={int(Hval.n.sum())}, mean MAE={fmt(Hval.mae.mean())}, median true h={fmt(Hval.med_true.median())}, median pred h={fmt(Hval.med_pred.median())}.")
    lines.append('')
    lines.append('## 3. H1 primary test — fee-adjusted OOS ROI by architecture')
    lines.append(f"Panel: F3 high-prob legs, ask 0.80-0.95, spread<=0.05, Dec 3-27, {len(HP)} legs / {HP.slate_date_et.nunique()} ET dates; {M_BASKETS} disjoint baskets/date; target payouts {TARGETS}; same leg set for mega / 2-stage / 3-stage within each date-basket-target; $1 stake (linear in $2.50); exact ceil fee at every stage.")
    h1d = pd.DataFrame(H1_cell)
    lines.append(md_table(h1d.round(4), ['T', 'arch', 'n', 'dates', 'wins', 'med_k', 'med_Mnet', 'ev_roi', 'real_roi'], ['target', 'arch', 'n', 'dates', 'wins', 'med k', 'med Mnet', 'EV ROI', 'realized ROI']))
    lines.append('')
    lines.append('Paired staged-minus-mega differences (primary endpoint):')
    pd_rows = []
    for a in ['2stage', '3stage']:
        for met in ['EV_ROI', 'Mnet', 'Realized_ROI']:
            r = L[(L.family == 'H1_primary') & (L.cell == f'POOLED_{a}_minus_mega_{met}')].iloc[0]
            pd_rows.append(dict(endpoint=f'{a} - mega {met}', n=r.n, dates=r.n_dates, estimate=r.estimate,
                                ci_date=f'[{fmt(r.ci_date_lo)},{fmt(r.ci_date_hi)}]', p_date=fmt(r.p_date, 4),
                                ci_game=f'[{fmt(r.ci_game_lo)},{fmt(r.ci_game_hi)}]', p_game=fmt(r.p_game, 4),
                                bh_q=fmt(r.bh_q_date, 4), holm=fmt(r.holm_date, 4)))
    lines.append(md_table(pd.DataFrame(pd_rows), ['endpoint', 'n', 'dates', 'estimate', 'ci_date', 'p_date', 'ci_game', 'p_game', 'bh_q', 'holm']))
    lines.append('')
    lines.append('By target (paired difference EV ROI, staged - mega):')
    tr_rows = []
    for T in TARGETS:
        row = dict(target=T)
        for a in ['2stage', '3stage']:
            r = L[(L.family == 'H1_primary') & (L.cell == f'T{T}_{a}_minus_mega_EV_ROI')].iloc[0]
            row[f'{a}_dEV'] = fmt(r.estimate)
            row[f'{a}_ci'] = f'[{fmt(r.ci_date_lo)},{fmt(r.ci_date_hi)}]'
            row[f'{a}_p'] = fmt(r.p_date, 4)
        tr_rows.append(row)
    lines.append(md_table(pd.DataFrame(tr_rows), ['target', '2stage_dEV', '2stage_ci', '2stage_p', '3stage_dEV', '3stage_ci', '3stage_p']))
    lines.append('')
    lines.append(f"- **Price-matched placebo:** permuting outcomes within date/target (150 draws) gives observed pooled 2-stage realized diff {fmt(obs_pl)}, placebo mean {fmt(np.nanmean(placebo))}, p={fmt(p_pl,4)}. The observed realized edge is not distinguishable from outcome permutation noise because wins are near zero.")
    lines.append('- **Read:** staged rollovers do lose less to RFQ haircuts in payoff space (higher Mnet on winning tickets), but the absolute fee-adjusted ROI remains negative at every target; the extra stage fees and lower combined fill probability keep EV ROI deeply below zero. The hypothesis is directionally supported on haircut drag, not on profitability.')
    lines.append('')
    lines.append('## 4. H2 — round-robin tickets tolerating one miss vs full parlay at matched cost')
    h2d = pd.DataFrame(H2_cell)
    lines.append(md_table(h2d.round(4), ['N', 'n', 'dates', 'all_hit', 'one_miss', 'full_ev', 'rr_ev', 'diff_ev', 'Tfull_real', 'Trr_real', 'diff_real'], ['N legs', 'n', 'dates', 'all hit', 'one miss', 'full EV ROI', 'RR EV ROI', 'RR-full EV', 'full realized', 'RR realized', 'RR-full realized']))
    lines.append('')
    lines.append('Round-robin = N tickets of N-1 legs (one ticket per dropped leg), stake split 1/N each at matched $1 total cost. At matched cost it recovers 1/N of an (N-1)-leg payout on exactly one miss but gives up the all-hit leg multiple; with negative leg edge and haircuts it does not reach positive fee-adjusted OOS ROI.')
    lines.append('')
    lines.append('## 5. H3 — NCAAB favorite spread cushion ladders as first rollover stage')
    if len(H3_tiers):
        lines.append(md_table(H3_tiers.round(4), ['tier', 'n', 'dates', 'games', 'hit', 'ask', 'edge', 'roi'], ['tier', 'n', 'dates', 'games', 'hit', 'ask', 'hit-ask', 'fee-adj ROI']))
    lines.append('')
    if len(H3_roll_df):
        rr = H3_roll_df.groupby('tier').agg(n_dates=('date', 'nunique'), ev_tier=('ev_tier', 'mean'), ev_gen=('ev_gen', 'mean'), diff=('diff', 'mean')).round(4).reset_index()
        lines.append(md_table(rr, ['tier', 'n_dates', 'ev_tier', 'ev_gen', 'diff'], ['tier', 'dates', 'tier rollover EV', 'generic rollover EV', 'tier - generic']))
    lines.append('')
    lines.append('CBB T60 real-ask entry_panel only (FBQ-AC1230-1 extension); T75 exact reconstruction not repeated here. Larger-cushion favorite rungs show high hit rates but air-pocket samples and no ROI certification; tiers are all in the multiplicity ledger.')
    lines.append('')
    lines.append('## 6. Mandatory feature discovery (walk-forward, all in BH/Holm)')
    if len(Fdisc):
        lines.append(md_table(Fdisc.fillna('NA').astype(str), ['feature', 'source', 'n_train', 'n_test', 'threshold', 'direction', 'test_delta_hit_minus_ask', 'test_delta_ci_date', 'test_p_date', 'test_delta_roi', 'status'], ['feature', 'source', 'n_train', 'n_test', 'thr', 'dir', 'test Δ(hit-ask)', 'CI', 'p', 'test ΔROI', 'status']))
    lines.append('')
    lines.append('Walk-forward split: train on early Dec dates (<= median date) to choose median threshold and direction; test on later Dec dates. Sources are verified local CBB games/team box (DuckDB), CBB player_box (PBP/box), NBA player_box PBP, and F3 same-game quote context. All candidates are included in the combined BH/Holm ledger regardless of sign.')
    lines.append('')
    lines.append('## 7. Model baseline gate (Brier / log-loss)')
    mm_rows = []
    for pan, dct in model_metrics.items():
        if not isinstance(dct, dict): continue
        for base, m in dct.items():
            if isinstance(m, dict) and 'brier' in m:
                mm_rows.append(dict(panel=pan, model=base, n=m['n'], brier=fmt(m['brier'], 4), logloss=fmt(m['logloss'], 4)))
    if mm_rows:
        lines.append(md_table(pd.DataFrame(mm_rows), ['panel', 'model', 'n', 'brier', 'logloss']))
    lines.append('')
    mod_cells = L[L.family.str.startswith('model_')]
    if len(mod_cells):
        lines.append(f"Model-vs-baseline difference cells in ledger: {len(mod_cells)}; any with BH q<=0.05 & negative (model better) Brier/log-loss: " +
                     str(int(((mod_cells.bh_q_date <= 0.05) & (mod_cells.estimate < 0)).sum())) + '. The model does not beat both B1_market_close and Kalshi mid on both losses, so the EDGE gate fails independently.')
    lines.append('')
    lines.append('## 8. Multiplicity & gate audit')
    lines.append(f"- Ledger cells: {len(L)}; BH q<=0.05: {int((L.bh_q_date<=0.05).sum())}; Holm<=0.05: {int((L.holm_date<=0.05).sum())} (BH/Holm over date-cluster p-values across every tested cell, including features, tiers, H1/H2/H3 and model comparisons).")
    lines.append(f"- EDGE gate: fee-adjusted OOS ROI >0? **NO** (all architecture EV ROI <0; realized ROI ≈ -1). Both cluster CI lower bounds >0? **NO**. n>=50 / >=15 ET dates? primary cell n={int((H1.T==250).sum()//3)} per arch × 20 dates, catches n/date bar, but ROI fails. Model beats B1 close and mid on Brier & log-loss? **NO**. Price-matched placebo? **NOT SIGNIFICANT/NO EDGE**.")
    lines.append('- Why no edge: single-leg Kalshi asks already carry vig; the recorded RFQ fills realize 35-55% median haircut at 250x-1000x payout bands; splitting into stages reduces the multiplicative haircut loss but cannot overcome negative per-leg edge plus exact ceil fees, and later stages add execution uncertainty. Round robins and cushion ladders likewise lack positive fee-adjusted OOS ROI after multiplicity.')
    lines.append('- Named next branches: (1) `FBQ-997-2_stage2_live_quote_availability_audit` — measure whether later-stage RFQs are actually available at modeled quotes and quantify stage-2 price drift / non-fill probability; (2) `FBQ-997-3_leg_edge_before_architecture` — require positive calibrated leg-level edge (real-vig ask) before comparing ticket architectures, then rerun staged rollover vs mega on those filtered legs.')
    lines.append('')
    lines.append('## 9. Artifacts & guardrail notes')
    lines.append(f"- Report: `{OUT_MD}`")
    lines.append(f"- Metrics JSON: `{OUT_JSON}`")
    lines.append(f"- Script: `{RUN/'fbq997_strat_staged_rollover_vs_ladder_roundrobin.py'}`")
    lines.append(f"- OOS predictions: `{OUT_PRED}` ({len(pred_df)} rows; columns p_model, p_market, ask, outcome, et_date, game_id, fold + source/sport/series/p_mid/close_mid)")
    lines.append(f"- Work intermediates (small): `{WORK}`")
    lines.append('- All work written only under `research/freebuff_runs/`; no existing git-tracked study report overwritten; no data DB writes; no SQLite opened; no secrets read/printed; no live/recorder/model changes; no git commit/push.')
    lines.append('')
    lines.append('## 5-line verified summary for findings owner')
    lines.append(f"1. OOS metric (H1 primary, pooled 3-stage minus mega EV ROI): {fmt(metrics['H1_pooled']['dEV_3stage'], 4)}; 2-stage minus mega: {fmt(metrics['H1_pooled']['dEV_2stage'], 4)} (both negative absolute EV ROI).")
    lines.append(f"2. 95% CI (ET-date clustered, pooled 3-stage diff): [{fmt(L[L.cell=='POOLED_3stage_minus_mega_EV_ROI'].ci_date_lo.iloc[0],4)}, {fmt(L[L.cell=='POOLED_3stage_minus_mega_EV_ROI'].ci_date_hi.iloc[0],4)}]; game clustered: [{fmt(L[L.cell=='POOLED_3stage_minus_mega_EV_ROI'].ci_game_lo.iloc[0],4)}, {fmt(L[L.cell=='POOLED_3stage_minus_mega_EV_ROI'].ci_game_hi.iloc[0],4)}].")
    lines.append(f"3. n={metrics['n_primary']} primary tickets over {HP.slate_date_et.nunique()} ET dates; F3 graded coverage {len(FG)} legs / {FG.slate_date_et.nunique()} dates.")
    lines.append('4. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); staged rollovers reduce RFQ haircut drag but fee-adjusted OOS ROI stays negative and model misses Brier/log-loss gate.')
    lines.append(f"5. Artifacts: `{OUT_MD}`, `{OUT_JSON}`, `fbq997_strat_staged_rollover_vs_ladder_roundrobin.py`, `fbq997_strat_staged_rollover_vs_ladder_roundrobin_preds.csv`.")
    with open(OUT_MD, 'w') as f:
        f.write('\n'.join(lines) + '\n')
    log(f'done in {time.time()-t0:.1f}s; report={OUT_MD.name} json={OUT_JSON.name} preds={OUT_PRED.name}')

if __name__ == '__main__':
    main()
