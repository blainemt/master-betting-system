"""FBQ-011: Book calibration, leave-one-book-out consensus and under-bias decomposition.

Read-only study.  SQLite is opened only with URI file:/workspace/master-betting/data/odds_hist.db?mode=ro
and only table prop_lines is queried.  All outputs are written in this directory.
"""
from __future__ import annotations

import difflib
import json
import math
import os
import re
import unicodedata
import warnings
import zlib
from collections import defaultdict

import lightgbm as lgb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from catboost import CatBoostRegressor
from scipy.optimize import minimize
from scipy.stats import norm
import sqlite3

warnings.filterwarnings("ignore")

OUT = "/workspace/master-betting/research/freebuff_runs"
DB_URI = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
SHARP = os.path.join(OUT, "sharp_legs.parquet")
NHL_CONTRACTS = os.path.join(OUT, "fs_nhl_contracts_features.parquet")
NHL_DATASET = os.path.join(OUT, "fs_nhl_dataset.parquet")

SEASON_ORDER = ["2023-24", "2024-25", "2025-26", "2026-27"]
SEASONS_SPORT = {"basketball_nba": ["2023-24", "2024-25", "2025-26"],
                 "icehockey_nhl": ["2023-24", "2024-25", "2025-26", "2026-27"]}
SHARP_BOOKS = {"betonlineag", "bovada"}
SOFT_BOOKS = {"draftkings", "fanduel", "betmgm"}
KEY_COLS = ["event_id", "market", "player", "line"]
PROP_COLS = ["sport", "event_id", "market", "player"]
BOOT = 500
SEED = 20261216
EPS = 1e-6


def stable_seed(*parts):
    return SEED + zlib.crc32("|".join(map(str, parts)).encode("utf-8")) % 100000
BAD_DATES = {"2026-11-28", "2026-11-29"}


# ----------------------------------------------------------------------------- helpers
def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def brier(y, p):
    return float(np.mean((np.asarray(y) - np.asarray(p)) ** 2))


def logloss(y, p):
    y = np.asarray(y, dtype=float)
    p = np.clip(np.asarray(p, dtype=float), EPS, 1 - EPS)
    return float(np.mean(-(y * np.log(p) + (1 - y) * np.log(1 - p))))


def adjust_pvalues(pvalues):
    p = np.asarray(pvalues, dtype=float)
    q = np.full(len(p), np.nan)
    h = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return q, h
    pv = p[ok]
    n = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    bh = np.minimum.accumulate((ranked * n / np.arange(1, n + 1))[::-1])[::-1]
    holm = np.maximum.accumulate((n - np.arange(n)) * ranked)
    qv = np.empty(n)
    hv = np.empty(n)
    qv[order] = np.clip(bh, 0, 1)
    hv[order] = np.clip(holm, 0, 1)
    q[ok] = qv
    h[ok] = hv
    return q, h


def boot_mean(values, clusters, seed, one_sided=False, B=BOOT):
    v = np.asarray(values, dtype=float)
    g = np.asarray(clusters)
    ok = np.isfinite(v) & pd.notna(g)
    v, g = v[ok], g[ok]
    if len(v) == 0:
        return (np.nan, np.nan, np.nan, np.nan, 0)
    _, inv = np.unique(g, return_inverse=True)
    ncl = int(inv.max()) + 1
    sums = np.bincount(inv, weights=v, minlength=ncl)
    counts = np.bincount(inv, minlength=ncl).astype(float)
    estimate = float(sums.sum() / counts.sum())
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, ncl, size=(B, ncl))
    boot = sums[picks].sum(axis=1) / counts[picks].sum(axis=1)
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    sd = float(np.nanstd(boot, ddof=1))
    z = estimate / sd if sd > 0 else (math.inf if estimate > 0 else -math.inf if estimate < 0 else 0.0)
    p = float(norm.sf(z) if one_sided else 2 * norm.sf(abs(z)))
    return estimate, float(lo), float(hi), p, int(len(v))


def boot_ratio(numer, denom, clusters, seed, one_sided=False, B=BOOT):
    a = np.asarray(numer, dtype=float)
    b = np.asarray(denom, dtype=float)
    g = np.asarray(clusters)
    ok = np.isfinite(a) & np.isfinite(b) & (b > 0) & pd.notna(g)
    a, b, g = a[ok], b[ok], g[ok]
    if len(a) == 0:
        return (np.nan, np.nan, np.nan, np.nan, 0)
    _, inv = np.unique(g, return_inverse=True)
    ncl = int(inv.max()) + 1
    sums_a = np.bincount(inv, weights=a, minlength=ncl)
    sums_b = np.bincount(inv, weights=b, minlength=ncl)
    estimate = float(sums_a.sum() / sums_b.sum())
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, ncl, size=(B, ncl))
    boot = sums_a[picks].sum(axis=1) / np.maximum(sums_b[picks].sum(axis=1), 1e-12)
    lo, hi = np.nanpercentile(boot, [2.5, 97.5])
    sd = float(np.nanstd(boot, ddof=1))
    z = estimate / sd if sd > 0 else (math.inf if estimate > 0 else -math.inf if estimate < 0 else 0.0)
    p = float(norm.sf(z) if one_sided else 2 * norm.sf(abs(z)))
    return estimate, float(lo), float(hi), p, int(len(a))


def boot_subset_lift(residual, selected, clusters, seed, B=BOOT):
    """Mean(residual | selected) - mean(residual | all), cluster bootstrap."""
    r = np.asarray(residual, dtype=float)
    s = np.asarray(selected, dtype=bool)
    g = np.asarray(clusters)
    ok = np.isfinite(r) & pd.notna(g)
    r, s, g = r[ok], s[ok], g[ok]
    if s.sum() == 0 or len(r) == 0:
        return dict(sel_est=np.nan, sel_lo=np.nan, sel_hi=np.nan, sel_p=np.nan,
                    lift_est=np.nan, lift_lo=np.nan, lift_hi=np.nan, lift_p=np.nan, n_sel=0)
    _, inv = np.unique(g, return_inverse=True)
    ncl = int(inv.max()) + 1
    cnt_all = np.bincount(inv, minlength=ncl).astype(float)
    sum_all = np.bincount(inv, weights=r, minlength=ncl)
    cnt_sel = np.bincount(inv, weights=s.astype(float), minlength=ncl)
    sum_sel = np.bincount(inv, weights=r * s, minlength=ncl)
    est_all = float(sum_all.sum() / cnt_all.sum())
    est_sel = float(sum_sel.sum() / cnt_sel.sum())
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, ncl, size=(B, ncl))
    ca = cnt_all[picks].sum(axis=1)
    sa = sum_all[picks].sum(axis=1)
    cs = cnt_sel[picks].sum(axis=1)
    ss = sum_sel[picks].sum(axis=1)
    ba = sa / ca
    bs = ss / np.maximum(cs, 1e-12)
    lift = est_sel - est_all
    bl = bs - ba

    def summarize(est, boot):
        lo, hi = np.nanpercentile(boot, [2.5, 97.5])
        sd = float(np.nanstd(boot, ddof=1))
        z = est / sd if sd > 0 else (math.inf if est > 0 else -math.inf if est < 0 else 0.0)
        return float(lo), float(hi), float(2 * norm.sf(abs(z)))

    sl, sh, sp = summarize(est_sel, bs)
    ll, lh, lp = summarize(lift, bl)
    return dict(sel_est=est_sel, sel_lo=sl, sel_hi=sh, sel_p=sp,
                lift_est=lift, lift_lo=ll, lift_hi=lh, lift_p=lp, n_sel=int(s.sum()),
                base_est=est_all)


def boot_paired_mean(diff, clusters, seed, B=BOOT):
    return boot_mean(diff, clusters, seed, one_sided=False, B=B)


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"\([^)]*\)", " ", x)
    x = re.sub(r"\btotal\b", " ", x)
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\.?\b", " ", x)
    x = re.sub(r"\b([a-z])\.", r"\1 ", x)
    x = re.sub(r"[^a-z0-9 ]", " ", x)
    return re.sub(r"\s+", " ", x).strip()


def sim_name(a, b):
    if a == b:
        return 10.0
    ca, cb = a.replace(" ", ""), b.replace(" ", "")
    if ca == cb:
        return 9.5
    ta, tb = set(a.split()), set(b.split())
    sh = ta & tb
    score = 0.0
    if sh:
        score += 3.0 * len([t for t in sh if len(t) >= 3]) + len(sh)
        if a.split()[-1] in tb or b.split()[-1] in ta:
            score += 2.0
    score += 4.0 * difflib.SequenceMatcher(None, ca, cb).ratio()
    return score


def season_from_date(df, col="commence_time"):
    dt = pd.to_datetime(df[col], utc=True).dt.tz_convert("America/New_York")
    y = pd.Series(dt.dt.year, index=df.index).where(dt.dt.month >= 10, dt.dt.year - 1).astype(int)
    return y.astype(str) + "-" + ((y + 1) % 100).astype(str).str.zfill(2)


def am_implied(price):
    p = pd.to_numeric(price, errors="coerce").astype(float)
    return np.where(p > 0, 100.0 / (p + 100.0), np.where(p < 0, (-p) / ((-p) + 100.0), np.nan))


def fee_net_cost(y, a):
    """Fee-adjusted net payoff per contract and cost basis for y in {0,1}, ask/implied a."""
    a = np.asarray(a, dtype=float)
    fee = 0.07 * a * (1.0 - a)
    net = np.asarray(y, dtype=float) - a - fee
    cost = a + fee
    return net, cost


# ----------------------------------------------------------------------------- data loading
def load_quotes(sport):
    con = sqlite3.connect(DB_URI, uri=True)
    q = ("select event_id, commence_time, book, market, player, line, over_price, under_price, snapshot_ts "
         "from prop_lines where sport = ?")
    df = pd.read_sql_query(q, con, params=(sport,))
    con.close()
    df["snap"] = pd.to_datetime(df["snapshot_ts"], utc=True)
    df["ct"] = pd.to_datetime(df["commence_time"], utc=True)
    n0 = len(df)
    df = df[df["snap"] <= df["ct"]].copy()
    n_pre = len(df)
    # closing quote: last pre-tip snapshot per book/prop
    df = df.sort_values(["snap"]).drop_duplicates(["event_id", "book", "market", "player"], keep="last")
    df["sport"] = sport
    df["date_et"] = df["ct"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    df["po_raw"] = am_implied(df["over_price"])
    df["pu_raw"] = am_implied(df["under_price"])
    n_dedup = len(df)
    ok = (df.po_raw.between(0.01, 0.99) & df.pu_raw.between(0.01, 0.99) & (df.over_price.abs() <= 5000) & (df.under_price.abs() <= 5000))
    df = df.loc[ok].copy()
    n_price_ok = len(df)
    overround = df.po_raw + df.pu_raw - 1.0
    ok2 = (overround >= -0.02) & (overround <= 0.50)
    df = df.loc[ok2].copy()
    n_overround_ok = len(df)
    df["overround"] = overround.loc[ok2]
    denom = df.po_raw + df.pu_raw
    df["p_nv_over"] = df.po_raw / denom
    df["p_nv_under"] = 1.0 - df.p_nv_over
    df["vig_asym"] = df.po_raw - df.pu_raw
    df["is_sharp"] = df.book.isin(SHARP_BOOKS)
    df["is_soft"] = df.book.isin(SOFT_BOOKS)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df = df[np.isfinite(df.line)].copy()
    n_final = len(df)
    info = dict(sport=sport, raw_rows=n0, pre_tip_rows=n_pre, closing_quote_rows_before_price_filter=n_dedup,
                price_filtered_rows=n_dedup - n_price_ok,
                overround_filtered_rows=n_price_ok - n_overround_ok,
                nonfinite_line_rows=n_overround_ok - n_final)
    return df.reset_index(drop=True), info


def attach_nba_outcomes(q):
    s = pd.read_parquet(SHARP, columns=["event_id", "market", "player", "actual", "season"])
    key = s.drop_duplicates(["event_id", "market", "player"]).copy()
    key["pn"] = key.player.map(norm_name)
    direct = key.groupby(["event_id", "market", "pn"]).agg(actual=("actual", "first"), season=("season", "first")).reset_index()
    direct_map = {(r.event_id, r.market, r.pn): (r.actual, r.season) for r in direct.itertuples(index=False)}
    q["pn"] = q.player.map(norm_name)
    # direct normalized merge
    lookup = {(ev, mk, pn): act for (ev, mk, pn), (act, _) in direct_map.items()}
    acts = []
    seasons = []
    missing_groups = {}
    for row in q.itertuples(index=False):
        k = (row.event_id, row.market, row.pn)
        if k in direct_map:
            a, se = direct_map[k]
            acts.append(a); seasons.append(se)
        else:
            acts.append(np.nan); seasons.append(None)
            missing_groups.setdefault((row.event_id, row.market), set()).add(row.pn)
    # fuzzy matching for unmatched unique names within event/market
    fuzzy = {}
    for (ev, mk), pns in missing_groups.items():
        cand = direct[(direct.event_id == ev) & (direct.market == mk)]
        if cand.empty:
            continue
        cp = cand[["pn", "actual", "season"]].drop_duplicates("pn")
        pairs = []
        for pn in pns:
            for r in cp.itertuples(index=False):
                pairs.append((sim_name(pn, r.pn), pn, r.actual, r.season))
        pairs.sort(reverse=True)
        assigned, used = {}, set()
        for sc, pn, act, se in pairs:
            if sc < 5.0:
                break
            if pn in assigned or act is None:
                continue
            # avoid reusing a sharp row only if name identical-ish; allow if different person? use pn key
            if pn in assigned:
                continue
            assigned[pn] = (act, se)
        for pn, val in assigned.items():
            fuzzy[(ev, mk, pn)] = val
    # re-scan unmatched rows filling fuzzy
    for i, row in enumerate(q.itertuples(index=False)):
        if pd.isna(acts[i]):
            k = (row.event_id, row.market, row.pn)
            if k in fuzzy:
                acts[i], seasons[i] = fuzzy[k]
    q["actual"] = pd.to_numeric(pd.Series(acts, index=q.index), errors="coerce")
    se_series = pd.Series(seasons, index=q.index)
    q["season_src"] = se_series
    q["season"] = q["season_src"].fillna(pd.Series(season_from_date(q).astype(str).values, index=q.index))
    cov = dict(matched_rows=int(q.actual.notna().sum()), total_rows=len(q),
               match_rate=float(q.actual.notna().mean()),
               unmatched_unique_props=int(q.loc[q.actual.isna()].groupby(["event_id", "market", "player"]).ngroups))
    return q, cov


def attach_nhl_outcomes(q):
    c = pd.read_parquet(NHL_CONTRACTS, columns=["event_id", "gid", "pid", "player", "season"])
    c = c.drop_duplicates(["event_id", "player", "gid", "pid", "season"])
    event_map = c[["event_id", "gid", "season"]].drop_duplicates("event_id")
    event_gid = dict(zip(event_map.event_id, event_map.gid))
    event_season = dict(zip(event_map.event_id, event_map.season))
    pid_names = c.groupby("pid")["player"].apply(lambda x: sorted(set(x))).to_dict()
    d = pd.read_parquet(NHL_DATASET, columns=["gid", "pid", "y_sog", "y_points"])
    gid_pids = d.groupby("gid")["pid"].apply(set).to_dict()
    name_pids = {}
    for pid, names in pid_names.items():
        for nm in names:
            name_pids.setdefault(norm_name(nm), set()).add(pid)
    init_last = {}
    last_map = {}
    for nm, ps in name_pids.items():
        parts = nm.split()
        if len(parts) >= 2:
            init_last.setdefault((parts[0][0], parts[-1]), set()).update(ps)
            last_map.setdefault(parts[-1], set()).update(ps)
    # resolve unique event/player pairs once
    up = q[["event_id", "player"]].drop_duplicates().copy()
    up["pn"] = up.player.map(norm_name)
    up["gid"] = up.event_id.map(event_gid)
    resolved = []
    for row in up.itertuples(index=False):
        gid = row.gid
        if pd.isna(gid):
            resolved.append(np.nan); continue
        cands = gid_pids.get(gid, set())
        nm = row.pn
        ps = name_pids.get(nm, set()) & cands
        pid = np.nan
        if len(ps) == 1:
            pid = next(iter(ps))
        else:
            parts = nm.split()
            if len(parts) >= 2:
                ps2 = init_last.get((parts[0][0], parts[-1]), set()) & cands
                if len(ps2) == 1:
                    pid = next(iter(ps2))
                else:
                    ps3 = last_map.get(parts[-1], set()) & cands
                    if len(ps3) == 1:
                        pid = next(iter(ps3))
        resolved.append(pid)
    up["pid"] = resolved
    up["gid"] = up["gid"].astype(object)
    q = q.merge(up[["event_id", "player", "gid", "pid"]], on=["event_id", "player"], how="left")
    q["season_src"] = q.event_id.map(event_season)
    q["season"] = q["season_src"].fillna(pd.Series(season_from_date(q).astype(str).values, index=q.index))
    # join outcomes via (gid, pid)
    d = d.drop_duplicates(["gid", "pid"])
    q = q.merge(d, on=["gid", "pid"], how="left")
    stat = np.where(q.market == "player_shots_on_goal", q.y_sog, np.where(q.market == "player_points", q.y_points, np.nan))
    q["actual"] = pd.to_numeric(stat, errors="coerce")
    cov = dict(matched_rows=int(q.actual.notna().sum()), total_rows=len(q),
               match_rate=float(q.actual.notna().mean()),
               unmatched_unique_props=int(q.loc[q.actual.isna()].groupby(["event_id", "market", "player"]).ngroups))
    return q, cov


def finalize_quotes(df, sport):
    df = df[~df.date_et.isin(BAD_DATES)].copy()
    df["push"] = (df.actual == df.line)
    df["y_over"] = np.where(df.actual.notna() & ~df.push, (df.actual > df.line).astype(float), np.nan)
    df["y_under"] = np.where(df.actual.notna() & ~df.push, (df.actual < df.line).astype(float), np.nan)
    info = dict(push_rows=int(df.push.sum()))
    df = df[df.actual.notna() & df.y_over.notna()].copy()
    df = df[df.season.isin(SEASONS_SPORT[sport])].copy()
    return df, info


# ----------------------------------------------------------------------------- step 1 metrics
def panel_metrics(d, seed=SEED):
    if len(d) == 0:
        return {}
    y_u = d.y_under.to_numpy(float)
    y_o = d.y_over.to_numpy(float)
    p_nv_o = d.p_nv_over.to_numpy(float)
    p_nv_u = d.p_nv_under.to_numpy(float)
    r_u = y_u - p_nv_u
    eg = boot_mean(r_u, d.event_id.to_numpy(), seed + 11)
    ed = boot_mean(r_u, d.date_et.to_numpy(), seed + 12)
    a_u = d.pu_raw.to_numpy(float)
    net, cost = fee_net_cost(y_u, a_u)
    roi = float(net.sum() / cost.sum() * 100.0)
    rg = boot_ratio(net, cost, d.event_id.to_numpy(), seed + 13)
    rd = boot_ratio(net, cost, d.date_et.to_numpy(), seed + 14)
    return dict(
        n=int(len(d)), n_games=int(d.event_id.nunique()), n_dates=int(d.date_et.nunique()),
        over_rate=float(np.mean(y_o)), mean_nv_over=float(np.mean(p_nv_o)),
        over_bias_pp=float(100.0 * np.mean(y_o - p_nv_o)),
        under_edge_pp=float(100.0 * np.mean(r_u)),
        under_edge_game_lo_pp=float(100.0 * eg[1]), under_edge_game_hi_pp=float(100.0 * eg[2]),
        under_edge_game_p=float(eg[3]),
        under_edge_date_lo_pp=float(100.0 * ed[1]), under_edge_date_hi_pp=float(100.0 * ed[2]),
        under_edge_date_p=float(ed[3]),
        brier=float(brier(y_o, p_nv_o)), logloss=float(logloss(y_o, p_nv_o)),
        vig_width_pp=float(100.0 * np.mean(d.po_raw + d.pu_raw - 1.0)),
        vig_asym_pp=float(100.0 * np.mean(d.vig_asym)),
        fee_roi_under_pp=roi,
        fee_roi_under_game_lo_pp=float(rg[1] * 100.0), fee_roi_under_game_hi_pp=float(rg[2] * 100.0),
        fee_roi_under_game_p=float(rg[3]),
        fee_roi_under_date_lo_pp=float(rd[1] * 100.0), fee_roi_under_date_hi_pp=float(rd[2] * 100.0),
        fee_roi_under_date_p=float(rd[3]),
    )


def run_step1(quotes, log):
    rows = []
    panel_rows = []
    for sport in ["basketball_nba", "icehockey_nhl"]:
        qs = quotes[sport]
        for season in SEASONS_SPORT[sport]:
            d = qs[qs.season == season].copy()
            if len(d) == 0:
                continue
            own_counts = d.groupby("book").size()
            eligible = sorted(own_counts[own_counts >= 500].index.tolist())
            # balanced exact keys: quoted by at least 2 eligible books
            kcnt = d[d.book.isin(eligible)].groupby(KEY_COLS + ["sport"]).book.nunique()
            balanced_keys = set(kcnt[kcnt >= 2].index)
            # core books: top 6 eligible by count; common keys quoted by every core book
            core = sorted(eligible, key=lambda b: -own_counts[b])[:6]
            if len(core) >= 2:
                kc = d[d.book.isin(core)].groupby(KEY_COLS + ["sport"]).book.nunique()
                common_keys = set(kc[kc == len(core)].index)
            else:
                common_keys = set()
            for book in sorted(own_counts.index.tolist()):
                n_all = int(own_counts[book])
                is_elig = n_all >= 500
                sub_all = d[d.book == book]
                met = panel_metrics(sub_all, stable_seed(sport, season, book, "all"))
                rows.append(dict(sport=sport, season=season, book=book, panel="own_all", eligible=is_elig,
                                 panel_n_keys=int(sub_all.groupby(KEY_COLS).ngroups) if len(sub_all) else 0, **met))
                if is_elig:
                    key_ix = pd.MultiIndex.from_frame(sub_all[KEY_COLS + ["sport"]])
                    sub_b = sub_all[key_ix.isin(balanced_keys)]
                    if len(sub_b) >= 100:
                        metb = panel_metrics(sub_b, stable_seed(sport, season, book, "bal"))
                        rows.append(dict(sport=sport, season=season, book=book, panel="balanced_ge2books", eligible=True,
                                         panel_n_keys=int(sub_b.groupby(KEY_COLS).ngroups), **metb))
            # common panel metrics for core books (same exact key set for every core book)
            if len(core) >= 2 and len(common_keys) >= 100:
                metc = panel_metrics(d[d.book.isin(core) & pd.MultiIndex.from_frame(d[KEY_COLS + ["sport"]]).isin(common_keys)],
                                     stable_seed(sport, season, "commonpool"))
                panel_rows.append(dict(sport=sport, season=season, panel="common_core6_all_books",
                                       n_books=len(core), books="|".join(core), n_keys=len(common_keys),
                                       **metc))
                for book in core:
                    subc = d[(d.book == book) & pd.MultiIndex.from_frame(d[KEY_COLS + ["sport"]]).isin(common_keys)]
                    if len(subc) < 50:
                        continue
                    met1 = panel_metrics(subc, stable_seed(sport, season, book, "common"))
                    rows.append(dict(sport=sport, season=season, book=book, panel="common_core6",
                                     eligible=True, panel_n_keys=len(common_keys), **met1))
                log.append(f"common panel {sport} {season}: books={core} keys={len(common_keys)}")
            else:
                log.append(f"common panel {sport} {season}: skipped core={core} keys={len(common_keys)}")
    out = pd.DataFrame(rows)
    common = pd.DataFrame(panel_rows)
    return out, common


# ----------------------------------------------------------------------------- step 2 consensus & persistence
def pivot_quotes(df, books):
    sub = df[df.book.isin(books)].copy()
    sub["key"] = list(zip(sub.event_id, sub.market, sub.player, sub.line))
    piv = sub.pivot_table(index="key", columns="book", values="p_nv_over", aggfunc="mean")
    for b in books:
        if b not in piv.columns:
            piv[b] = np.nan
    piv = piv[books]
    meta = sub.groupby("key").agg(y_over=("y_over", "first"), y_under=("y_under", "first"),
                                  event_id=("event_id", "first"), date_et=("date_et", "first"),
                                  season=("season", "first"))
    return piv.join(meta, how="inner")


def fit_logloss_weights(P, M, y):
    """Constrained (w>=0, sum=1) log-loss minimization for weighted average P/M."""
    P = np.asarray(P, dtype=float)
    M = np.asarray(M, dtype=float)
    y = np.asarray(y, dtype=float)
    k = P.shape[1]
    if k == 0:
        return np.array([]), False
    if k == 1:
        return np.array([1.0]), True
    avail = M.sum(axis=1)
    keep = avail >= 2
    if keep.sum() < 100:
        keep = avail >= 1
    P, M, y = P[keep], M[keep], y[keep]
    # drop books with no availability in training rows
    col_ok = M.sum(axis=0) > 0
    if not col_ok.all():
        P, M = P[:, col_ok], M[:, col_ok]
        k = P.shape[1]
        if k == 1:
            w = np.zeros(len(col_ok)); w[col_ok] = 1.0
            return w, True
    def softmax(z):
        ez = np.exp(z - np.max(z))
        return ez / ez.sum()

    def obj_z(z):
        w = softmax(z)
        s = np.maximum(M @ w, 1e-12)
        p = np.clip((P @ w) / s, EPS, 1 - EPS)
        loss = -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
        coef = (p - y) / (p * (1 - p)) / s
        gw = (coef[:, None] * (P - p[:, None] * M)).mean(axis=0)
        gz = w * (gw - np.dot(w, gw))
        return loss, gz

    res = minimize(obj_z, np.zeros(k), jac=True, method="L-BFGS-B",
                   options={"maxiter": 1000, "ftol": 1e-12, "gtol": 1e-8})
    w = softmax(np.asarray(res.x, dtype=float))
    if not np.isfinite(w).all():
        w = np.ones(k) / k
    w = np.clip(w, 0, None)
    w = w / w.sum()
    if not col_ok.all():
        wfull = np.zeros(len(col_ok)); wfull[col_ok] = w
        w = wfull
    return w, bool(res.success)


def weighted_p(P, M, w):
    """P: n x k values (zeros where missing), M availability 0/1, w weights."""
    s = np.maximum(M @ w, 1e-12)
    return np.clip((P @ w) / s, EPS, 1 - EPS)


def equal_p(P, M):
    cnt = np.maximum(M.sum(axis=1), 1.0)
    return np.clip(P.sum(axis=1) / cnt, EPS, 1 - EPS)


def prepare_prior_books(df, prior_seasons, min_n=500):
    prior = df[df.season.isin(prior_seasons)]
    cnt = prior.groupby("book").size()
    books = sorted(cnt[cnt >= min_n].index.tolist())
    return prior, books


def add_q_columns(df, p_specs, group_cols=None):
    df = df.copy()
    if len(df) == 0:
        return df
    for pcol, base in p_specs:
        if pcol not in df.columns:
            continue
        df[f"{base}_bh_q"] = np.nan
        df[f"{base}_holm"] = np.nan
        if group_cols:
            for _, idx in df.groupby(group_cols, dropna=False).groups.items():
                q, h = adjust_pvalues(df.loc[idx, pcol].to_numpy(float))
                df.loc[idx, f"{base}_bh_q"] = q
                df.loc[idx, f"{base}_holm"] = h
        else:
            q, h = adjust_pvalues(df[pcol].to_numpy(float))
            df[f"{base}_bh_q"] = q
            df[f"{base}_holm"] = h
    return df


def run_step2(quotes, log):
    weight_rows = []
    loob_rows = []
    global_rows = []
    persist_rows = []
    persist_oos_rows = []
    rank_rows = []
    pooled_store = {}  # for pooled OOS summaries
    for sport in ["basketball_nba", "icehockey_nhl"]:
        qs = quotes[sport]
        seasons = SEASONS_SPORT[sport]
        # ---------------- A. persistence of book deviations vs leave-one-out consensus
        for season in seasons:
            d = qs[qs.season == season].copy()
            if len(d) == 0:
                continue
            counts = d.groupby("book").size()
            eligible = sorted(counts[counts >= 500].index.tolist())
            # pivot p_nv_over for eligible books by exact key
            piv = pivot_quotes(d, eligible)
            P = piv[eligible].to_numpy(float)
            M = np.isfinite(P).astype(float)
            P = np.where(M > 0, P, 0.0)
            y_o = piv.y_over.to_numpy(float)
            y_u = piv.y_under.to_numpy(float)
            ev = piv.event_id.to_numpy()
            dt = piv.date_et.to_numpy()
            for b in eligible:
                j = eligible.index(b)
                avail_b = M[:, j] > 0
                other_cnt = M.sum(axis=1) - M[:, j]
                # exact key matched with at least one other eligible book
                mask = avail_b & (other_cnt >= 1)
                if mask.sum() < 100:
                    continue
                P_other = P[mask].copy(); M_other = M[mask].copy()
                P_other[:, j] = 0.0; M_other[:, j] = 0.0
                p_b = P[mask, j]
                p_cons = equal_p(P_other, M_other)
                # under edge book - consensus = p_b - p_cons (since y_under - (1-p_b) - (y_under -(1-p_cons)))
                dev = p_b - p_cons
                ue_b = y_u[mask] - (1 - p_b)
                ue_c = y_u[mask] - (1 - p_cons)
                # Brier/logloss book vs consensus
                br_b = (y_o[mask] - p_b) ** 2
                br_c = (y_o[mask] - p_cons) ** 2
                ll_b = -(y_o[mask] * np.log(np.clip(p_b, EPS, 1 - EPS)) + (1 - y_o[mask]) * np.log(np.clip(1 - p_b, EPS, 1 - EPS)))
                ll_c = -(y_o[mask] * np.log(np.clip(p_cons, EPS, 1 - EPS)) + (1 - y_o[mask]) * np.log(np.clip(1 - p_cons, EPS, 1 - EPS)))
                eg = boot_mean(dev, ev[mask], SEED + 101 + j)
                ed = boot_mean(dev, dt[mask], SEED + 102 + j)
                db_g = boot_paired_mean(br_b - br_c, ev[mask], SEED + 103 + j)
                db_d = boot_paired_mean(br_b - br_c, dt[mask], SEED + 104 + j)
                dll_g = boot_paired_mean(ll_b - ll_c, ev[mask], SEED + 105 + j)
                dll_d = boot_paired_mean(ll_b - ll_c, dt[mask], SEED + 106 + j)
                persist_rows.append(dict(
                    sport=sport, season=season, book=b, n_keys=int(mask.sum()),
                    n_games=int(pd.Series(ev[mask]).nunique()), n_dates=int(pd.Series(dt[mask]).nunique()),
                    book_dev_pp=float(100 * dev.mean()),
                    book_dev_game_lo_pp=float(100 * eg[1]), book_dev_game_hi_pp=float(100 * eg[2]), book_dev_game_p=float(eg[3]),
                    book_dev_date_lo_pp=float(100 * ed[1]), book_dev_date_hi_pp=float(100 * ed[2]), book_dev_date_p=float(ed[3]),
                    under_edge_book_pp=float(100 * ue_b.mean()),
                    under_edge_cons_pp=float(100 * ue_c.mean()),
                    brier_book=float(br_b.mean()), brier_cons=float(br_c.mean()),
                    delta_brier_book_minus_cons=float((br_b - br_c).mean()),
                    delta_brier_game_lo=float(db_g[1]), delta_brier_game_hi=float(db_g[2]), delta_brier_game_p=float(db_g[3]),
                    delta_brier_date_lo=float(db_d[1]), delta_brier_date_hi=float(db_d[2]), delta_brier_date_p=float(db_d[3]),
                    logloss_book=float(ll_b.mean()), logloss_cons=float(ll_c.mean()),
                    delta_logloss_book_minus_cons=float((ll_b - ll_c).mean()),
                    delta_logloss_game_lo=float(dll_g[1]), delta_logloss_game_hi=float(dll_g[2]), delta_logloss_game_p=float(dll_g[3]),
                    delta_logloss_date_lo=float(dll_d[1]), delta_logloss_date_hi=float(dll_d[2]), delta_logloss_date_p=float(dll_d[3]),
                ))
        pers = pd.DataFrame([r for r in persist_rows if r["sport"] == sport])
        # ---------------- B. OOS persistence strategy using prior-season book deviation sign
        if len(pers) and pers.season.nunique() >= 2:
            for t_idx, season in enumerate(seasons):
                if t_idx == 0:
                    continue
                prior_seasons = seasons[:t_idx]
                d = qs[qs.season == season].copy()
                if len(d) == 0:
                    continue
                counts = d.groupby("book").size()
                eligible = sorted(counts[counts >= 500].index.tolist())
                piv = pivot_quotes(d, eligible)
                sub_d = d[d.book.isin(eligible)].copy()
                sub_d["key"] = list(zip(sub_d.event_id, sub_d.market, sub_d.player, sub_d.line))
                piv_pu = sub_d.pivot_table(index="key", columns="book", values="pu_raw", aggfunc="mean").reindex(index=piv.index, columns=eligible)
                piv_po = sub_d.pivot_table(index="key", columns="book", values="po_raw", aggfunc="mean").reindex(index=piv.index, columns=eligible)
                P = piv[eligible].to_numpy(float); M = np.isfinite(P).astype(float); P = np.where(M > 0, P, 0.0)
                y_o = piv.y_over.to_numpy(float); y_u = piv.y_under.to_numpy(float)
                ev = piv.event_id.to_numpy(); dt = piv.date_et.to_numpy()
                for b in eligible:
                    j = eligible.index(b)
                    prev = pers[(pers.book == b) & (pers.season.isin(prior_seasons))]
                    if prev.empty:
                        continue
                    sign_prior = 1.0 if prev.book_dev_pp.mean() > 0 else -1.0
                    avail_b = M[:, j] > 0
                    other_cnt = M.sum(axis=1) - M[:, j]
                    mask = avail_b & (other_cnt >= 1)
                    if mask.sum() < 100:
                        continue
                    P_other = P[mask].copy(); M_other = M[mask].copy()
                    P_other[:, j] = 0.0; M_other[:, j] = 0.0
                    p_cons = equal_p(P_other, M_other)
                    p_cons_u = 1 - p_cons
                    p_b = P[mask, j]
                    # selected side: prior book_dev>0 -> book under-favorable -> bet under
                    y_sel = np.where(sign_prior > 0, y_u[mask], y_o[mask])
                    p_cons_sel = np.where(sign_prior > 0, p_cons_u, p_cons)
                    # held-out book deviation signed by prior sign: sign*(p_b - p_cons)
                    held_dev_signed = sign_prior * (p_b - p_cons)
                    # also raw selected relative edge vs consensus fair
                    rel_edge = y_sel - p_cons_sel
                    # always-under relative edge vs consensus fair on same props
                    au_edge = y_u[mask] - p_cons_u
                    eg_rel = boot_mean(rel_edge, ev[mask], SEED + 201 + j)
                    ed_rel = boot_mean(rel_edge, dt[mask], SEED + 202 + j)
                    eg_dev = boot_mean(held_dev_signed, ev[mask], SEED + 203 + j)
                    ed_dev = boot_mean(held_dev_signed, dt[mask], SEED + 204 + j)
                    a_u_b = piv_pu[b].to_numpy(float)[mask]
                    a_o_b = piv_po[b].to_numpy(float)[mask]
                    a_sel = np.where(sign_prior > 0, a_u_b, a_o_b)
                    net_sel, cost_sel = fee_net_cost(y_sel, a_sel)
                    roi_sel = float(net_sel.sum() / cost_sel.sum() * 100.0)
                    rg_sel = boot_ratio(net_sel, cost_sel, ev[mask], SEED + 205 + j)
                    rd_sel = boot_ratio(net_sel, cost_sel, dt[mask], SEED + 206 + j)
                    net_au, cost_au = fee_net_cost(y_u[mask], a_u_b)
                    roi_au = float(net_au.sum() / cost_au.sum() * 100.0)
                    dump = dict(
                        sport=sport, season=season, book=b, sign_prior=sign_prior,
                        prior_book_dev_pp=float(prev.book_dev_pp.mean()), n_keys=int(mask.sum()),
                        heldout_signed_book_dev_pp=float(100 * held_dev_signed.mean()),
                        heldout_dev_game_lo_pp=float(100 * eg_dev[1]), heldout_dev_game_hi_pp=float(100 * eg_dev[2]), heldout_dev_game_p=float(eg_dev[3]),
                        heldout_dev_date_lo_pp=float(100 * ed_dev[1]), heldout_dev_date_hi_pp=float(100 * ed_dev[2]), heldout_dev_date_p=float(ed_dev[3]),
                        selected_rel_edge_pp=float(100 * rel_edge.mean()),
                        selected_rel_edge_game_lo_pp=float(100 * eg_rel[1]), selected_rel_edge_game_hi_pp=float(100 * eg_rel[2]), selected_rel_edge_game_p=float(eg_rel[3]),
                        selected_rel_edge_date_lo_pp=float(100 * ed_rel[1]), selected_rel_edge_date_hi_pp=float(100 * ed_rel[2]), selected_rel_edge_date_p=float(ed_rel[3]),
                        always_under_cons_edge_pp=float(100 * au_edge.mean()),
                        selected_minus_always_under_pp=float(100 * (rel_edge.mean() - au_edge.mean())),
                        fee_roi_sel_book_pp=roi_sel,
                        fee_roi_sel_book_game_lo_pp=float(100 * rg_sel[1]), fee_roi_sel_book_game_hi_pp=float(100 * rg_sel[2]), fee_roi_sel_book_game_p=float(rg_sel[3]),
                        fee_roi_sel_book_date_lo_pp=float(100 * rd_sel[1]), fee_roi_sel_book_date_hi_pp=float(100 * rd_sel[2]), fee_roi_sel_book_date_p=float(rd_sel[3]),
                        always_under_book_roi_pp=roi_au,
                    )
                    persist_oos_rows.append(dump)
        # ---------------- C. weighted consensus walk-forward (global + leave-one-book-out)
        for t_idx, season in enumerate(seasons):
            if t_idx == 0:
                continue
            prior_seasons = seasons[:t_idx]
            prior, prior_books = prepare_prior_books(qs, prior_seasons, min_n=500)
            if len(prior_books) < 2:
                continue
            # fit full weights
            piv_tr = pivot_quotes(prior, prior_books)
            P_tr = piv_tr[prior_books].to_numpy(float); M_tr = np.isfinite(P_tr).astype(float); P_tr = np.where(M_tr > 0, P_tr, 0.0)
            y_tr = piv_tr.y_over.to_numpy(float)
            w_full, ok_full = fit_logloss_weights(P_tr, M_tr, y_tr)
            for b, wv in zip(prior_books, w_full):
                weight_rows.append(dict(sport=sport, target_season=season, excluded_book="", book=b, weight=float(wv),
                                        fit_success=bool(ok_full)))
            # test quotes restricted to prior_books (which are available in training; some may be absent test)
            dtest = qs[qs.season == season]
            piv_te = pivot_quotes(dtest, prior_books)
            P_te = piv_te[prior_books].to_numpy(float); M_te = np.isfinite(P_te).astype(float); P_te = np.where(M_te > 0, P_te, 0.0)
            y_te_o = piv_te.y_over.to_numpy(float); y_te_u = piv_te.y_under.to_numpy(float)
            ev = piv_te.event_id.to_numpy(); dt = piv_te.date_et.to_numpy()
            common_mask = M_te.sum(axis=1) >= 2
            if common_mask.sum() >= 50:
                p_w = weighted_p(P_te[common_mask], M_te[common_mask], w_full)
                p_e = equal_p(P_te[common_mask], M_te[common_mask])
                yo = y_te_o[common_mask]; yu = y_te_u[common_mask]
                br_w = (yo - p_w) ** 2; br_e = (yo - p_e) ** 2
                ll_w = -(yo * np.log(p_w) + (1 - yo) * np.log(1 - p_w))
                ll_e = -(yo * np.log(p_e) + (1 - yo) * np.log(1 - p_e))
                eg_ll = boot_paired_mean(ll_w - ll_e, ev[common_mask], SEED + 301)
                ed_ll = boot_paired_mean(ll_w - ll_e, dt[common_mask], SEED + 302)
                eg_br = boot_paired_mean(br_w - br_e, ev[common_mask], SEED + 303)
                ed_br = boot_paired_mean(br_w - br_e, dt[common_mask], SEED + 304)
                # under-edge weighted/equal (difference = mean(p_w - p_e))
                eg_edge = boot_paired_mean(p_w - p_e, ev[common_mask], SEED + 305)
                ed_edge = boot_paired_mean(p_w - p_e, dt[common_mask], SEED + 306)
                global_rows.append(dict(
                    sport=sport, season=season, n_keys=int(common_mask.sum()),
                    n_games=int(pd.Series(ev[common_mask]).nunique()), n_dates=int(pd.Series(dt[common_mask]).nunique()),
                    logloss_equal=float(ll_e.mean()), logloss_weighted=float(ll_w.mean()),
                    delta_logloss_weighted_minus_equal=float((ll_w - ll_e).mean()),
                    delta_logloss_game_lo=float(eg_ll[1]), delta_logloss_game_hi=float(eg_ll[2]), delta_logloss_game_p=float(eg_ll[3]),
                    delta_logloss_date_lo=float(ed_ll[1]), delta_logloss_date_hi=float(ed_ll[2]), delta_logloss_date_p=float(ed_ll[3]),
                    brier_equal=float(br_e.mean()), brier_weighted=float(br_w.mean()),
                    delta_brier_weighted_minus_equal=float((br_w - br_e).mean()),
                    delta_brier_game_lo=float(eg_br[1]), delta_brier_game_hi=float(eg_br[2]), delta_brier_game_p=float(eg_br[3]),
                    delta_brier_date_lo=float(ed_br[1]), delta_brier_date_hi=float(ed_br[2]), delta_brier_date_p=float(ed_br[3]),
                    under_edge_equal_pp=float(100 * (yu - (1 - p_e)).mean()),
                    under_edge_weighted_pp=float(100 * (yu - (1 - p_w)).mean()),
                    delta_under_edge_weighted_minus_equal_pp=float(100 * (p_w - p_e).mean()),
                    delta_edge_game_lo_pp=float(100 * eg_edge[1]), delta_edge_game_hi_pp=float(100 * eg_edge[2]), delta_edge_game_p=float(eg_edge[3]),
                    delta_edge_date_lo_pp=float(100 * ed_edge[1]), delta_edge_date_hi_pp=float(100 * ed_edge[2]), delta_edge_date_p=float(ed_edge[3]),
                ))
                key_store = (sport, "global", season)
                pooled_store[key_store] = dict(diff_ll=ll_w - ll_e, diff_br=br_w - br_e, diff_edge=p_w - p_e,
                                               clusters_g=ev[common_mask], clusters_d=dt[common_mask])
            # Leave-one-book-out fits/evaluations
            test_counts = qs[qs.season == season].groupby("book").size()
            test_eligible = sorted(test_counts[test_counts >= 500].index.tolist())
            test_piv = pivot_quotes(qs[qs.season == season], sorted(set(prior_books) | set(test_eligible)))
            for b in test_eligible:
                books_ex = [x for x in prior_books if x != b]
                if len(books_ex) < 2:
                    continue
                piv_tr_b = piv_tr[books_ex]
                P_tr_b = piv_tr_b.to_numpy(float); M_tr_b = np.isfinite(P_tr_b).astype(float); P_tr_b = np.where(M_tr_b > 0, P_tr_b, 0.0)
                w_b, ok_b = fit_logloss_weights(P_tr_b, M_tr_b, y_tr)
                for bb, wv in zip(books_ex, w_b):
                    weight_rows.append(dict(sport=sport, target_season=season, excluded_book=b, book=bb, weight=float(wv),
                                            fit_success=bool(ok_b)))
                # target book b must be present, and >=2 other prior books present on exact key
                if b not in test_piv.columns:
                    continue
                cols_ex = books_ex
                P_eval = test_piv[cols_ex].to_numpy(float); M_eval = np.isfinite(P_eval).astype(float)
                P_eval = np.where(M_eval > 0, P_eval, 0.0)
                avail_b = test_piv[b].notna().to_numpy()
                mask = avail_b & (M_eval.sum(axis=1) >= 2)
                if mask.sum() < 50:
                    continue
                p_w = weighted_p(P_eval[mask], M_eval[mask], w_b)
                p_e = equal_p(P_eval[mask], M_eval[mask])
                yo = test_piv.y_over.to_numpy(float)[mask]
                yu = test_piv.y_under.to_numpy(float)[mask]
                evv = test_piv.event_id.to_numpy()[mask]
                dtt = test_piv.date_et.to_numpy()[mask]
                br_w = (yo - p_w) ** 2; br_e = (yo - p_e) ** 2
                ll_w = -(yo * np.log(p_w) + (1 - yo) * np.log(1 - p_w))
                ll_e = -(yo * np.log(p_e) + (1 - yo) * np.log(1 - p_e))
                eg_ll = boot_paired_mean(ll_w - ll_e, evv, SEED + 401)
                ed_ll = boot_paired_mean(ll_w - ll_e, dtt, SEED + 402)
                eg_br = boot_paired_mean(br_w - br_e, evv, SEED + 403)
                ed_br = boot_paired_mean(br_w - br_e, dtt, SEED + 404)
                eg_edge = boot_paired_mean(p_w - p_e, evv, SEED + 405)
                ed_edge = boot_paired_mean(p_w - p_e, dtt, SEED + 406)
                loob_rows.append(dict(
                    sport=sport, season=season, target_book=b, n_keys=int(mask.sum()),
                    n_games=int(pd.Series(evv).nunique()), n_dates=int(pd.Series(dtt).nunique()),
                    logloss_equal=float(ll_e.mean()), logloss_weighted=float(ll_w.mean()),
                    delta_logloss_weighted_minus_equal=float((ll_w - ll_e).mean()),
                    delta_logloss_game_lo=float(eg_ll[1]), delta_logloss_game_hi=float(eg_ll[2]), delta_logloss_game_p=float(eg_ll[3]),
                    delta_logloss_date_lo=float(ed_ll[1]), delta_logloss_date_hi=float(ed_ll[2]), delta_logloss_date_p=float(ed_ll[3]),
                    brier_equal=float(br_e.mean()), brier_weighted=float(br_w.mean()),
                    delta_brier_weighted_minus_equal=float((br_w - br_e).mean()),
                    delta_brier_game_lo=float(eg_br[1]), delta_brier_game_hi=float(eg_br[2]), delta_brier_game_p=float(eg_br[3]),
                    delta_brier_date_lo=float(ed_br[1]), delta_brier_date_hi=float(ed_br[2]), delta_brier_date_p=float(ed_br[3]),
                    under_edge_equal_pp=float(100 * (yu - (1 - p_e)).mean()),
                    under_edge_weighted_pp=float(100 * (yu - (1 - p_w)).mean()),
                    delta_under_edge_weighted_minus_equal_pp=float(100 * (p_w - p_e).mean()),
                    delta_edge_game_lo_pp=float(100 * eg_edge[1]), delta_edge_game_hi_pp=float(100 * eg_edge[2]), delta_edge_game_p=float(eg_edge[3]),
                    delta_edge_date_lo_pp=float(100 * ed_edge[1]), delta_edge_date_hi_pp=float(100 * ed_edge[2]), delta_edge_date_p=float(ed_edge[3]),
                ))
                key_store = (sport, "loob", season)
                pooled_store.setdefault(key_store, []).append(dict(
                    target_book=b, diff_ll=ll_w - ll_e, diff_br=br_w - br_e, diff_edge=p_w - p_e,
                    clusters_g=evv, clusters_d=dtt))
        # ---------------- D. prior-season book ranking: top-k equal consensus OOS
        for t_idx, season in enumerate(seasons):
            if t_idx == 0:
                continue
            prior_seasons = seasons[:t_idx]
            prior, prior_books = prepare_prior_books(qs, prior_seasons, min_n=500)
            if len(prior_books) < 3:
                continue
            # score each book on prior seasons vs equal consensus ex-book
            piv_tr = pivot_quotes(prior, prior_books)
            P = piv_tr[prior_books].to_numpy(float); M = np.isfinite(P).astype(float); P = np.where(M > 0, P, 0.0)
            y_tr_o = piv_tr.y_over.to_numpy(float)
            book_scores = []
            for j, b in enumerate(prior_books):
                others = M.sum(axis=1) - M[:, j]
                mask = (M[:, j] > 0) & (others >= 1)
                if mask.sum() < 100:
                    continue
                P_o = P[mask].copy(); M_o = M[mask].copy(); P_o[:, j] = 0; M_o[:, j] = 0
                p_cons = equal_p(P_o, M_o)
                ll_b = -(y_tr_o[mask] * np.log(np.clip(P[mask, j], EPS, 1 - EPS)) + (1 - y_tr_o[mask]) * np.log(np.clip(1 - P[mask, j], EPS, 1 - EPS)))
                ll_c = -(y_tr_o[mask] * np.log(np.clip(p_cons, EPS, 1 - EPS)) + (1 - y_tr_o[mask]) * np.log(np.clip(1 - p_cons, EPS, 1 - EPS)))
                book_scores.append((b, float((ll_b - ll_c).mean()), int(mask.sum())))
            book_scores.sort(key=lambda x: x[1])  # most negative = better than peers
            for k_top in (2, 3):
                top = [b for b, sc, n in book_scores[:k_top] if n >= 100]
                if len(top) < 2:
                    continue
                dtest = qs[qs.season == season]
                piv_te = pivot_quotes(dtest, prior_books)
                Pte = piv_te[prior_books].to_numpy(float); Mte = np.isfinite(Pte).astype(float); Pte = np.where(Mte > 0, Pte, 0.0)
                idx = [prior_books.index(b) for b in top]
                av_top = Mte[:, idx].sum(axis=1) >= 2
                av_all = Mte.sum(axis=1) >= 2
                mask = av_top & av_all
                if mask.sum() < 50:
                    continue
                p_top = equal_p(Pte[mask][:, idx], Mte[mask][:, idx])
                p_all = equal_p(Pte[mask], Mte[mask])
                yo = piv_te.y_over.to_numpy(float)[mask]
                yu = piv_te.y_under.to_numpy(float)[mask]
                evv = piv_te.event_id.to_numpy()[mask]
                dtt = piv_te.date_et.to_numpy()[mask]
                ll_t = -(yo * np.log(p_top) + (1 - yo) * np.log(1 - p_top))
                ll_a = -(yo * np.log(p_all) + (1 - yo) * np.log(1 - p_all))
                br_t = (yo - p_top) ** 2; br_a = (yo - p_all) ** 2
                eg_ll = boot_paired_mean(ll_t - ll_a, evv, SEED + 501)
                ed_ll = boot_paired_mean(ll_t - ll_a, dtt, SEED + 502)
                eg_br = boot_paired_mean(br_t - br_a, evv, SEED + 503)
                ed_br = boot_paired_mean(br_t - br_a, dtt, SEED + 504)
                rank_rows.append(dict(
                    sport=sport, season=season, k_top=k_top, top_books="|".join(top),
                    prior_scores="|".join(f"{b}:{sc:.6f}" for b, sc, n in book_scores[:k_top]),
                    n_keys=int(mask.sum()),
                    logloss_top=float(ll_t.mean()), logloss_all=float(ll_a.mean()),
                    delta_logloss_top_minus_all=float((ll_t - ll_a).mean()),
                    delta_logloss_game_lo=float(eg_ll[1]), delta_logloss_game_hi=float(eg_ll[2]), delta_logloss_game_p=float(eg_ll[3]),
                    delta_logloss_date_lo=float(ed_ll[1]), delta_logloss_date_hi=float(ed_ll[2]), delta_logloss_date_p=float(ed_ll[3]),
                    brier_top=float(br_t.mean()), brier_all=float(br_a.mean()),
                    delta_brier_top_minus_all=float((br_t - br_a).mean()),
                    delta_brier_game_lo=float(eg_br[1]), delta_brier_game_hi=float(eg_br[2]), delta_brier_game_p=
float(eg_br[3]),
                    delta_brier_date_lo=float(ed_br[1]), delta_brier_date_hi=float(ed_br[2]), delta_brier_date_p=float(ed_br[3]),
                ))
    out = {
        "weights": pd.DataFrame(weight_rows),
        "loob": pd.DataFrame(loob_rows),
        "global": pd.DataFrame(global_rows),
        "persistence": pd.DataFrame(persist_rows),
        "persistence_oos": pd.DataFrame(persist_oos_rows),
        "ranking": pd.DataFrame(rank_rows),
    }
    # pooled summaries for global and LOOB
    pooled_rows = []
    for sport in ["basketball_nba", "icehockey_nhl"]:
        g = out["global"]
        if len(g):
            gs = g[g.sport == sport]
            if len(gs):
                all_dll, all_dbr, all_de, cg, cd = [], [], [], [], []
                for season in SEASONS_SPORT[sport]:
                    st = pooled_store.get((sport, "global", season))
                    if st is not None:
                        all_dll.append(st["diff_ll"]); all_dbr.append(st["diff_br"]); all_de.append(st["diff_edge"])
                        cg.append(st["clusters_g"]); cd.append(st["clusters_d"])
                if all_dll:
                    dll = np.concatenate(all_dll); dbr = np.concatenate(all_dbr); de = np.concatenate(all_de)
                    cgg = np.concatenate(cg); cdd = np.concatenate(cd)
                    eg = boot_paired_mean(dll, cgg, SEED + 601)
                    ed = boot_paired_mean(dll, cdd, SEED + 602)
                    ebg = boot_paired_mean(dbr, cgg, SEED + 603)
                    ebd = boot_paired_mean(dbr, cdd, SEED + 604)
                    eeg = boot_paired_mean(de, cgg, SEED + 605)
                    eed = boot_paired_mean(de, cdd, SEED + 606)
                    pooled_rows.append(dict(family="global_weighted_vs_equal", sport=sport, season="POOLED_OOS",
                                            n_keys=int(len(dll)),
                                            delta_logloss=float(dll.mean()),
                                            delta_logloss_game_lo=float(eg[1]), delta_logloss_game_hi=float(eg[2]), delta_logloss_game_p=float(eg[3]),
                                            delta_logloss_date_lo=float(ed[1]), delta_logloss_date_hi=float(ed[2]), delta_logloss_date_p=float(ed[3]),
                                            delta_brier=float(dbr.mean()),
                                            delta_brier_game_lo=float(ebg[1]), delta_brier_game_hi=float(ebg[2]), delta_brier_game_p=float(ebg[3]),
                                            delta_brier_date_lo=float(ebd[1]), delta_brier_date_hi=float(ebd[2]), delta_brier_date_p=float(ebd[3]),
                                            delta_under_edge_pp=float(100 * de.mean()),
                                            delta_edge_game_lo_pp=float(100 * eeg[1]), delta_edge_game_hi_pp=float(100 * eeg[2]), delta_edge_game_p=float(eeg[3]),
                                            delta_edge_date_lo_pp=float(100 * eed[1]), delta_edge_date_hi_pp=float(100 * eed[2]), delta_edge_date_p=float(eed[3]),
                                            ))
        # LOOB pooled over target books/seasons
        lrows = []
        for season in SEASONS_SPORT[sport]:
            items = pooled_store.get((sport, "loob", season), [])
            if items:
                dll = np.concatenate([x["diff_ll"] for x in items])
                dbr = np.concatenate([x["diff_br"] for x in items])
                de = np.concatenate([x["diff_edge"] for x in items])
                cgg = np.concatenate([x["clusters_g"] for x in items])
                cdd = np.concatenate([x["clusters_d"] for x in items])
                # each item has different number of rows; clusters correspond row-wise; okay but duplicate cluster ids across items? event_id unique; target books disjoint exact key subsets? different books may share keys, causing correlated duplicate rows. Pooled bootstrap treating rows as independent clusters would understate? We cluster by event_id; same event appears for multiple books => same event cluster already accounted if event_id concatenated; yes np.unique groups across rows with same event_id, good.
                lrows.append(dict(season=season, dll=dll, dbr=dbr, de=de, cgg=cgg, cdd=cdd))
        if lrows:
            dll = np.concatenate([x["dll"] for x in lrows])
            dbr = np.concatenate([x["dbr"] for x in lrows])
            de = np.concatenate([x["de"] for x in lrows])
            cgg = np.concatenate([x["cgg"] for x in lrows])
            cdd = np.concatenate([x["cdd"] for x in lrows])
            eg = boot_paired_mean(dll, cgg, SEED + 611)
            ed = boot_paired_mean(dll, cdd, SEED + 612)
            ebg = boot_paired_mean(dbr, cgg, SEED + 613)
            ebd = boot_paired_mean(dbr, cdd, SEED + 614)
            eeg = boot_paired_mean(de, cgg, SEED + 615)
            eed = boot_paired_mean(de, cdd, SEED + 616)
            pooled_rows.append(dict(family="loob_weighted_vs_equal", sport=sport, season="POOLED_OOS",
                                    n_keys=int(len(dll)),
                                    delta_logloss=float(dll.mean()),
                                    delta_logloss_game_lo=float(eg[1]), delta_logloss_game_hi=float(eg[2]), delta_logloss_game_p=float(eg[3]),
                                    delta_logloss_date_lo=float(ed[1]), delta_logloss_date_hi=float(ed[2]), delta_logloss_date_p=float(ed[3]),
                                    delta_brier=float(dbr.mean()),
                                    delta_brier_game_lo=float(ebg[1]), delta_brier_game_hi=float(ebg[2]), delta_brier_game_p=float(ebg[3]),
                                    delta_brier_date_lo=float(ebd[1]), delta_brier_date_hi=float(ebd[2]), delta_brier_date_p=float(ebd[3]),
                                    delta_under_edge_pp=float(100 * de.mean()),
                                    delta_edge_game_lo_pp=float(100 * eeg[1]), delta_edge_game_hi_pp=float(100 * eeg[2]), delta_edge_game_p=float(eeg[3]),
                                    delta_edge_date_lo_pp=float(100 * eed[1]), delta_edge_date_hi_pp=float(100 * eed[2]), delta_edge_date_p=float(eed[3]),
                                    ))
    out["pooled"] = pd.DataFrame(pooled_rows)

    # Multiplicity controls for step-2 families.  Persistence tests are corrected within
    # each sport-season across books; OOS strategy tests within each sport across seasons;
    # consensus/ranking tables across the reported rows of each metric family.
    spec_pers = [
        ("book_dev_game_p", "book_dev_game"), ("book_dev_date_p", "book_dev_date"),
        ("delta_brier_game_p", "delta_brier_game"), ("delta_brier_date_p", "delta_brier_date"),
        ("delta_logloss_game_p", "delta_logloss_game"), ("delta_logloss_date_p", "delta_logloss_date"),
    ]
    out["persistence"] = add_q_columns(out["persistence"], spec_pers, ["sport", "season"])

    po = out["persistence_oos"]
    if len(po):
        for cl in ["game", "date"]:
            est_col = "heldout_signed_book_dev_pp"
            p_col = f"heldout_dev_{cl}_p"
            po[f"heldout_dev_{cl}_p_pos"] = np.where(
                po[est_col].to_numpy(float) > 0, po[p_col].to_numpy(float) / 2.0,
                np.where(po[est_col].to_numpy(float) < 0, 1.0 - po[p_col].to_numpy(float) / 2.0, 0.5))
    spec_oos = [
        ("heldout_dev_game_p", "heldout_dev_game"), ("heldout_dev_date_p", "heldout_dev_date"),
        ("heldout_dev_game_p_pos", "heldout_dev_game_pos"), ("heldout_dev_date_p_pos", "heldout_dev_date_pos"),
        ("selected_rel_edge_game_p", "selected_rel_edge_game"), ("selected_rel_edge_date_p", "selected_rel_edge_date"),
        ("fee_roi_sel_book_game_p", "fee_roi_sel_book_game"), ("fee_roi_sel_book_date_p", "fee_roi_sel_book_date"),
    ]
    out["persistence_oos"] = add_q_columns(po, spec_oos, ["sport"])

    spec_delta = [
        ("delta_logloss_game_p", "delta_logloss_game"), ("delta_logloss_date_p", "delta_logloss_date"),
        ("delta_brier_game_p", "delta_brier_game"), ("delta_brier_date_p", "delta_brier_date"),
        ("delta_edge_game_p", "delta_edge_game"), ("delta_edge_date_p", "delta_edge_date"),
    ]
    out["global"] = add_q_columns(out["global"], spec_delta)
    out["loob"] = add_q_columns(out["loob"], spec_delta)
    spec_rank = [
        ("delta_logloss_game_p", "delta_logloss_game"), ("delta_logloss_date_p", "delta_logloss_date"),
        ("delta_brier_game_p", "delta_brier_game"), ("delta_brier_date_p", "delta_brier_date"),
    ]
    out["ranking"] = add_q_columns(out["ranking"], spec_rank)
    out["pooled"] = add_q_columns(out["pooled"], spec_delta)
    return out


# ----------------------------------------------------------------------------- step 3 features
FEATURES = [
    "n_books_key", "n_books_prop", "p_nv_dispersion", "p_nv_std",
    "key_line_minus_prop_med", "key_line_minus_sharp", "key_line_minus_soft",
    "line_range_prop", "line_std_prop", "sharp_soft_line_prop",
    "sharp_soft_nv_prop", "sharp_soft_nv_prop_day_c",
    "sharp_soft_nv_key", "sharp_soft_nv_key_day_c", "sharp_nv_key", "soft_nv_key",
    "vig_asym_mean", "vig_asym_std", "vig_asym_absmax",
    "vig_asym_prop_mean", "vig_asym_prop_std",
    "vig_sharp_key", "vig_soft_key", "vig_asym_sharp_minus_soft",
    "hold_mean", "hold_std", "hold_max", "hold_prop_mean",
    "has_sharp", "has_soft", "n_sharp_key", "n_soft_key",
    "n_sharp_prop", "n_soft_prop", "sharp_share", "soft_share",
    "p_nv_over_cons",
]


def build_tree_dataset(qs):
    d = qs.copy()
    d = d[d.y_over.notna()].copy()
    d["p_sharp"] = np.where(d.is_sharp, d.p_nv_over, np.nan)
    d["p_soft"] = np.where(d.is_soft, d.p_nv_over, np.nan)
    d["l_sharp"] = np.where(d.is_sharp, d.line, np.nan)
    d["l_soft"] = np.where(d.is_soft, d.line, np.nan)
    d["v_sharp"] = np.where(d.is_sharp, d.vig_asym, np.nan)
    d["v_soft"] = np.where(d.is_soft, d.vig_asym, np.nan)
    d["abs_vig"] = d.vig_asym.abs()
    prop = d.groupby(PROP_COLS).agg(
        prop_n_books=("book", "nunique"),
        line_med=("line", "median"),
        line_mean=("line", "mean"),
        line_min=("line", "min"),
        line_max=("line", "max"),
        line_std=("line", "std"),
        date_et=("date_et", "first"),
        season=("season", "first"),
        sharp_nv_prop=("p_sharp", "mean"),
        soft_nv_prop=("p_soft", "mean"),
        sharp_line_prop=("l_sharp", "mean"),
        soft_line_prop=("l_soft", "mean"),
        n_sharp_prop=("is_sharp", "sum"),
        n_soft_prop=("is_soft", "sum"),
        vig_asym_prop_mean=("vig_asym", "mean"),
        vig_asym_prop_std=("vig_asym", "std"),
        hold_prop_mean=("overround", "mean"),
    ).reset_index()
    prop["line_range_prop"] = (prop.line_max - prop.line_min).fillna(0.0)
    prop["line_std_prop"] = prop.line_std.fillna(0.0)
    prop["sharp_soft_nv_prop"] = prop.sharp_nv_prop - prop.soft_nv_prop
    prop["sharp_soft_line_prop"] = prop.sharp_line_prop - prop.soft_line_prop
    prop["vig_asym_prop_std"] = prop.vig_asym_prop_std.fillna(0.0)
    prop["_date_mean"] = prop.groupby(["sport", "date_et"])["sharp_soft_nv_prop"].transform("mean")
    prop["sharp_soft_nv_prop_day_c"] = prop.sharp_soft_nv_prop - prop._date_mean
    prop = prop.drop(columns=["_date_mean"])
    # exact-key aggregation
    ek = d.groupby(["sport", "season", "event_id", "date_et", "market", "player", "line"]).agg(
        n_books_key=("book", "nunique"),
        p_nv_over_cons=("p_nv_over", "mean"),
        y_over=("y_over", "first"),
        y_under=("y_under", "first"),
        p_nv_std=("p_nv_over", "std"),
        p_nv_min=("p_nv_over", "min"),
        p_nv_max=("p_nv_over", "max"),
        vig_asym_mean=("vig_asym", "mean"),
        vig_asym_std=("vig_asym", "std"),
        vig_asym_absmax=("abs_vig", "max"),
        hold_mean=("overround", "mean"),
        hold_std=("overround", "std"),
        hold_max=("overround", "max"),
        best_under_price=("pu_raw", "min"),
        cons_under_price=("pu_raw", "mean"),
        best_over_price=("po_raw", "min"),
        cons_over_price=("po_raw", "mean"),
        has_sharp=("is_sharp", "max"),
        has_soft=("is_soft", "max"),
        n_sharp_key=("is_sharp", "sum"),
        n_soft_key=("is_soft", "sum"),
        sharp_nv_key=("p_sharp", "mean"),
        soft_nv_key=("p_soft", "mean"),
        vig_sharp_key=("v_sharp", "mean"),
        vig_soft_key=("v_soft", "mean"),
    ).reset_index()
    ek = ek.merge(prop, on=PROP_COLS, how="left", suffixes=("", "_prop"))
    ek["y_under"] = ek["y_under"].astype(float)
    ek["y_over"] = ek["y_over"].astype(float)
    ek["p_nv_std"] = ek["p_nv_std"].fillna(0.0)
    ek["p_nv_dispersion"] = ek["p_nv_max"] - ek["p_nv_min"]
    ek["vig_asym_std"] = ek["vig_asym_std"].fillna(0.0)
    ek["hold_std"] = ek["hold_std"].fillna(0.0)
    ek["sharp_soft_nv_key"] = ek["sharp_nv_key"] - ek["soft_nv_key"]
    ek["vig_asym_sharp_minus_soft"] = ek["vig_sharp_key"] - ek["vig_soft_key"]
    ek["sharp_soft_nv_key_day_c"] = ek["sharp_soft_nv_key"] - ek.groupby(["sport", "date_et"])["sharp_soft_nv_key"].transform("mean")
    ek["key_line_minus_prop_med"] = ek["line"] - ek["line_med"]
    ek["key_line_minus_sharp"] = ek["line"] - ek["sharp_line_prop"]
    ek["key_line_minus_soft"] = ek["line"] - ek["soft_line_prop"]
    ek["sharp_share"] = ek["n_sharp_key"] / ek["n_books_key"].clip(lower=1)
    ek["soft_share"] = ek["n_soft_key"] / ek["n_books_key"].clip(lower=1)
    ek["p_nv_under_cons"] = 1.0 - ek["p_nv_over_cons"]
    ek["r_under"] = ek["y_under"] - ek["p_nv_under_cons"]
    ek = ek[ek.n_books_key >= 2].copy()
    # ensure feature columns exist
    for f in FEATURES:
        if f not in ek.columns:
            ek[f] = np.nan
    return ek


def tree_params(df):
    return df.sort_values(["date_et", "event_id"]).reset_index(drop=True)


def fit_model(model_name, Xtr, ytr):
    if model_name == "lgb_depth1_additive":
        m = lgb.LGBMRegressor(objective="regression", max_depth=1, num_leaves=2,
                              learning_rate=0.05, n_estimators=150, min_child_samples=100,
                              subsample=0.9, colsample_bytree=0.9, reg_lambda=1.0,
                              random_state=SEED, n_jobs=2, verbosity=-1)
        m.fit(Xtr, ytr)
        imp = m.feature_importances_
        return m, imp
    if model_name == "lgb_depth4_interactions":
        m = lgb.LGBMRegressor(objective="regression", max_depth=4, num_leaves=15,
                              learning_rate=0.05, n_estimators=150, min_child_samples=100,
                              subsample=0.9, colsample_bytree=0.9, reg_lambda=1.0,
                              random_state=SEED, n_jobs=2, verbosity=-1)
        m.fit(Xtr, ytr)
        imp = m.feature_importances_
        return m, imp
    if model_name == "cat_depth4_interactions":
        m = CatBoostRegressor(iterations=150, depth=4, learning_rate=0.05, l2_leaf_reg=3.0,
                              loss_function="RMSE", random_seed=SEED, verbose=False,
                              thread_count=2, allow_writing_files=False)
        m.fit(Xtr, ytr)
        imp = m.get_feature_importance()
        return m, imp
    raise ValueError(model_name)


def prep_features(train_df, test_df, features):
    Xtr = train_df[features].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    Xte = test_df[features].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    med = Xtr.median(axis=0).fillna(0.0)
    Xtr = Xtr.fillna(med).fillna(0.0).to_numpy(dtype=np.float32)
    Xte = Xte.fillna(med).fillna(0.0).to_numpy(dtype=np.float32)
    return Xtr, Xte


def eval_tree_predictions(df, model_name, q, seed=SEED):
    y = df.y_under.to_numpy(float)
    p_base = df.p_nv_under_cons.to_numpy(float)
    r_all = df.r_under.to_numpy(float)
    p_hat = df.p_hat.to_numpy(float)
    sel = df.selected.to_numpy(bool)
    ev = df.event_id.to_numpy()
    dt = df.date_et.to_numpy()
    # loss differences model minus baseline
    br_diff = (y - p_hat) ** 2 - (y - p_base) ** 2
    ll_diff = -(y * np.log(p_hat) + (1 - y) * np.log(1 - p_hat)) + (y * np.log(p_base) + (1 - y) * np.log(1 - p_base))
    dbg = boot_paired_mean(br_diff, ev, seed + 1)
    dbd = boot_paired_mean(br_diff, dt, seed + 2)
    dlg = boot_paired_mean(ll_diff, ev, seed + 3)
    dld = boot_paired_mean(ll_diff, dt, seed + 4)
    eg = boot_subset_lift(r_all, sel, ev, seed + 5)
    ed = boot_subset_lift(r_all, sel, dt, seed + 6)
    # fee-adjusted ROI at best under price on selected rows
    if sel.sum() > 0:
        net_b, cost_b = fee_net_cost(y[sel], df.best_under_price.to_numpy(float)[sel])
        roi_b = float(net_b.sum() / cost_b.sum() * 100.0)
        rg_b = boot_ratio(net_b, cost_b, ev[sel], seed + 7)
        rd_b = boot_ratio(net_b, cost_b, dt[sel], seed + 8)
        net_c, cost_c = fee_net_cost(y[sel], df.cons_under_price.to_numpy(float)[sel])
        roi_c = float(net_c.sum() / cost_c.sum() * 100.0)
        rg_c = boot_ratio(net_c, cost_c, ev[sel], seed + 9)
        rd_c = boot_ratio(net_c, cost_c, dt[sel], seed + 10)
    else:
        roi_b = roi_c = np.nan
        rg_b = rd_b = rg_c = rd_c = (np.nan, np.nan, np.nan, np.nan, 0)
    # full panel baseline ROI best price
    net_all, cost_all = fee_net_cost(y, df.best_under_price.to_numpy(float))
    roi_all = float(net_all.sum() / cost_all.sum() * 100.0)
    rall_g = boot_ratio(net_all, cost_all, ev, seed + 11)
    rall_d = boot_ratio(net_all, cost_all, dt, seed + 12)
    return dict(
        n_all=int(len(df)), n_sel=int(sel.sum()), frac_sel=float(sel.mean()),
        baseline_edge_full_pp=float(100 * r_all.mean()),
        selected_edge_pp=float(100 * eg["sel_est"]) if eg["n_sel"] > 0 else np.nan,
        selected_edge_game_lo_pp=float(100 * eg["sel_lo"]), selected_edge_game_hi_pp=float(100 * eg["sel_hi"]), selected_edge_game_p=float(eg["sel_p"]),
        selected_edge_date_lo_pp=float(100 * ed["sel_lo"]), selected_edge_date_hi_pp=float(100 * ed["sel_hi"]), selected_edge_date_p=float(ed["sel_p"]),
        edge_lift_pp=float(100 * eg["lift_est"]) if eg["n_sel"] > 0 else np.nan,
        edge_lift_game_lo_pp=float(100 * eg["lift_lo"]), edge_lift_game_hi_pp=float(100 * eg["lift_hi"]), edge_lift_game_p=float(eg["lift_p"]),
        edge_lift_date_lo_pp=float(100 * ed["lift_lo"]), edge_lift_date_hi_pp=float(100 * ed["lift_hi"]), edge_lift_date_p=float(ed["lift_p"]),
        delta_brier_model_minus_base=float(br_diff.mean()),
        delta_brier_game_lo=float(dbg[1]), delta_brier_game_hi=float(dbg[2]), delta_brier_game_p=float(dbg[3]),
        delta_brier_date_lo=float(dbd[1]), delta_brier_date_hi=float(dbd[2]), delta_brier_date_p=float(dbd[3]),
        delta_logloss_model_minus_base=float(ll_diff.mean()),
        delta_logloss_game_lo=float(dlg[1]), delta_logloss_game_hi=float(dlg[2]), delta_logloss_game_p=float(dlg[3]),
        delta_logloss_date_lo=float(dld[1]), delta_logloss_date_hi=float(dld[2]), delta_logloss_date_p=float(dld[3]),
        fee_roi_sel_best_pp=roi_b,
        fee_roi_sel_best_game_lo_pp=float(100 * rg_b[1]), fee_roi_sel_best_game_hi_pp=float(100 * rg_b[2]), fee_roi_sel_best_game_p=float(rg_b[3]),
        fee_roi_sel_best_date_lo_pp=float(100 * rd_b[1]), fee_roi_sel_best_date_hi_pp=float(100 * rd_b[2]), fee_roi_sel_best_date_p=float(rd_b[3]),
        fee_roi_sel_cons_pp=roi_c,
        fee_roi_sel_cons_game_lo_pp=float(100 * rg_c[1]), fee_roi_sel_cons_game_hi_pp=float(100 * rg_c[2]), fee_roi_sel_cons_game_p=float(rg_c[3]),
        fee_roi_sel_cons_date_lo_pp=float(100 * rd_c[1]), fee_roi_sel_cons_date_hi_pp=float(100 * rd_c[2]), fee_roi_sel_cons_date_p=float(rd_c[3]),
        fee_roi_full_best_pp=roi_all,
        fee_roi_full_best_game_lo_pp=float(100 * rall_g[1]), fee_roi_full_best_game_hi_pp=float(100 * rall_g[2]), fee_roi_full_best_game_p=float(rall_g[3]),
        fee_roi_full_best_date_lo_pp=float(100 * rall_d[1]), fee_roi_full_best_date_hi_pp=float(100 * rall_d[2]), fee_roi_full_best_date_p=float(rall_d[3]),
    )


# ----------------------------------------------------------------------------- step 3 runner
MODELS = ["lgb_depth1_additive", "lgb_depth4_interactions", "cat_depth4_interactions"]


def run_tree_study(quotes, log):
    ds_map = {}
    for sport in ["basketball_nba", "icehockey_nhl"]:
        ds = build_tree_dataset(quotes[sport])
        ds_map[sport] = tree_params(ds)
        log.append(f"tree dataset {sport}: rows={len(ds)} seasons={ds.season.value_counts().to_dict()} features={len(FEATURES)}")
    results = []
    fi_rows = []
    pred_store = defaultdict(list)
    for sport in ["basketball_nba", "icehockey_nhl"]:
        ds = ds_map[sport]
        seasons = SEASONS_SPORT[sport]
        for t_idx, season in enumerate(seasons):
            if t_idx == 0:
                continue
            prior_seasons = seasons[:t_idx]
            train = ds[ds.season.isin(prior_seasons)].copy()
            test = ds[ds.season == season].copy()
            if len(train) < 200 or len(test) < 50:
                log.append(f"tree skip {sport} {season}: train={len(train)} test={len(test)}")
                continue
            Xtr, Xte = prep_features(train, test, FEATURES)
            ytr = train.r_under.to_numpy(float)
            for model_name in MODELS:
                model, imp = fit_model(model_name, Xtr, ytr)
                log.append(f"tree fit {sport} {season} {model_name}: train={len(train)} test={len(test)}")
                for f, v in zip(FEATURES, imp):
                    fi_rows.append(dict(sport=sport, target_season=season, model=model_name, feature=f,
                                        importance=float(v)))
                score_tr = np.asarray(model.predict(Xtr), dtype=float)
                score_te = np.asarray(model.predict(Xte), dtype=float)
                test2 = test.copy()
                test2["p_base"] = test2.p_nv_under_cons.to_numpy(float)
                test2["p_hat"] = np.clip(test2.p_base.to_numpy(float) + score_te, EPS, 1 - EPS)
                for q in (0.05, 0.10, 0.20):
                    thr = float(np.quantile(score_tr, 1.0 - q))
                    test2["selected"] = (score_te >= thr)
                    seed_here = SEED + 1000 * (1 + MODELS.index(model_name)) + 100 * t_idx + int(q * 100)
                    met = eval_tree_predictions(test2, model_name, q, seed=seed_here)
                    results.append(dict(sport=sport, season=season, model=model_name, q=q,
                                        threshold_prior=thr, **met))
                    keep = test2[["event_id", "date_et", "y_under", "p_base", "p_hat",
                                  "r_under", "best_under_price", "cons_under_price", "selected"]].copy()
                    keep["sport"] = sport
                    keep["season"] = season
                    keep["model"] = model_name
                    keep["q"] = q
                    low_sel = keep.selected.to_numpy(bool)
                    keep["p_nv_under_cons"] = keep.p_base
                    pred_store[(sport, model_name, q)].append(keep)
    # pooled OOS across held-out seasons per sport/model/q
    for (sport, model_name, q), chunks in list(pred_store.items()):
        df = pd.concat(chunks, ignore_index=True)
        seed_here = SEED + 7000 + MODELS.index(model_name) * 100 + int(q * 100) + (0 if "nba" in sport else 50)
        met = eval_tree_predictions(df, model_name, q, seed=seed_here)
        results.append(dict(sport=sport, season="POOLED_OOS", model=model_name, q=q,
                            threshold_prior=np.nan, **met))
    res = pd.DataFrame(results)
    # BH/Holm per metric family, separately within game/date p-values
    metric_bases = [
        ("delta_brier", "delta_brier"), ("delta_logloss", "delta_logloss"),
        ("edge_lift", "edge_lift"), ("selected_edge", "selected_edge"),
        ("fee_roi_sel_best", "fee_roi_sel_best"), ("fee_roi_sel_cons", "fee_roi_sel_cons"),
        ("fee_roi_full_best", "fee_roi_full_best"),
    ]
    for base, pref in metric_bases:
        for cl in ["game", "date"]:
            pcol = f"{pref}_{cl}_p"
            if pcol in res.columns:
                qv, hv = adjust_pvalues(res[pcol].to_numpy(float))
                res[f"{pref}_{cl}_bh_q"] = qv
                res[f"{pref}_{cl}_holm"] = hv
    # Also an overall BH q across all reported primary date p-values per metric base (already family above)
    fi = pd.DataFrame(fi_rows)
    log.append(f"tree results rows={len(res)} pooled_rows={int((res.season == 'POOLED_OOS').sum())}")
    return res, fi


# ----------------------------------------------------------------------------- main
def main():
    log = []
    coverage = []
    quotes = {}
    for sport in ["basketball_nba", "icehockey_nhl"]:
        q, info = load_quotes(sport)
        if sport == "basketball_nba":
            q, cov = attach_nba_outcomes(q)
        else:
            q, cov = attach_nhl_outcomes(q)
        q, fin = finalize_quotes(q, sport)
        quotes[sport] = q
        cov.update(info)
        cov.update(fin)
        cov["sport"] = sport
        cov["matched_after_drop"] = int(len(q))
        coverage.append(cov)
        log.append(f"loaded {sport}: quotes={len(q)} seasons={q.season.value_counts().to_dict()} match={cov}")
    cov_df = pd.DataFrame(coverage)
    cov_df.to_csv(os.path.join(OUT, "fbq011_data_coverage.csv"), index=False)

    log.append("step 1 starting")
    step1_all, step1_common = run_step1(quotes, log)
    step1_all.to_csv(os.path.join(OUT, "fbq011_book_season_metrics.csv"), index=False)
    step1_common.to_csv(os.path.join(OUT, "fbq011_book_common_panel_metrics.csv"), index=False)
    log.append(f"step 1 done rows={len(step1_all)} common={len(step1_common)}")

    log.append("step 2 starting")
    step2 = run_step2(quotes, log)
    for k, df in step2.items():
        if isinstance(df, pd.DataFrame):
            df.to_csv(os.path.join(OUT, f"fbq011_step2_{k}.csv"), index=False)
            log.append(f"step2 saved {k}: {len(df)} rows")
    log.append("step 2 done")

    log.append("step 3 starting")
    tree_res, tree_fi = run_tree_study(quotes, log)
    tree_res.to_csv(os.path.join(OUT, "fbq011_tree_results.csv"), index=False)
    tree_fi.to_csv(os.path.join(OUT, "fbq011_tree_feature_importance.csv"), index=False)
    log.append("step 3 done")

    # save log
    with open(os.path.join(OUT, "fbq011_run.log"), "w") as fh:
        fh.write("\n".join(log) + "\n")
    print("\n".join(log))


if __name__ == "__main__":
    main()
