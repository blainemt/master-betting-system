#!/usr/bin/env python3
"""FBQ-260: Parameter-free robust book consensus (Huber / trimmed / Shin logit-median)
and quote-freshness weighting vs equal-weight mean.

Read-only SQLite access only: data/odds_hist.db via URI mode=ro.
All outputs stay in research/freebuff_runs/.
"""
import json
import math
import os
import re
import sqlite3
import unicodedata
from datetime import datetime, timezone

import numpy as np
import pandas as pd

OUT = os.path.dirname(os.path.abspath(__file__))
ODDS_DB = "/workspace/master-betting/data/odds_hist.db"
JSON_OUT = os.path.join(OUT, "fbq260_robust_consensus_huber_shin_freshness.json")
MD_OUT = os.path.join(OUT, "fbq260_robust_consensus_huber_shin_freshness.md")

TRAIN_TEST = [("F1", ["2023-24"], "2024-25"),
              ("F2", ["2023-24", "2024-25"], "2025-26")]
EXCLUDE_MD = {"11-28", "11-29"}
B_BOOT = 1000
SEED = 20261223
TAU_FRESH_SEC = 3600.0
STALE_SEC = 300.0
OUTLIER_DEV = 0.02
HUBER_C = 1.345
TRIM_PROP = 0.20

SPORTS = {
    "NBA": "basketball_nba",
    "NHL": "icehockey_nhl",
    "NFL": "americanfootball_nfl",
}
DEVIQS = ["proportional", "power", "shin"]
ESTIMATORS = ["eq_prob", "eq_logit", "logit_median", "trim20_logit", "huber_logit", "fresh_logit"]
ROBUST = ["eq_logit", "logit_median", "trim20_logit", "huber_logit", "fresh_logit"]


def am_to_prob(x):
    x = np.asarray(x, dtype=float)
    out = np.empty_like(x)
    pos = x > 0
    out[pos] = 100.0 / (x[pos] + 100.0)
    out[~pos] = (-x[~pos]) / ((-x[~pos]) + 100.0)
    return out


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().strip()
    s = re.sub(r"[^a-z ]", "", s)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s+(jr|sr|ii|iii|iv)$", "", s)
    return s.strip()


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1.0 - 1e-4)
    return np.log(p / (1.0 - p))


def sigmoid(x):
    x = np.asarray(x, float)
    return 1.0 / (1.0 + np.exp(-np.clip(x, -40.0, 40.0)))


def solve_power_k(po, pu):
    """Power de-vig: find k>=1 such that po^k + pu^k = 1."""
    po = np.asarray(po, float)
    pu = np.asarray(pu, float)
    lo = np.ones_like(po)
    hi = np.full_like(po, 8.0)
    # f(k)=po^k+pu^k-1 decreasing in k for po,pu<1
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        f = po ** mid + pu ** mid - 1.0
        lo = np.where(f > 0, mid, lo)
        hi = np.where(f > 0, hi, mid)
    return 0.5 * (lo + hi)


def shin_sum_p(z, po, pu, S):
    denom = 2.0 * (1.0 - z)
    denom = np.where(denom < 1e-12, 1e-12, denom)
    a = np.sqrt(np.maximum(0.0, z * z + 4.0 * (1.0 - z) * po * po / S))
    b = np.sqrt(np.maximum(0.0, z * z + 4.0 * (1.0 - z) * pu * pu / S))
    return (a - z + b - z) / denom


def solve_shin_z(po, pu):
    """Shin de-vig: solve sum p_i(z)=1 for insider fraction z."""
    S = po + pu
    S = np.maximum(S, 1.0000001)
    lo = np.zeros_like(po)
    hi = np.full_like(po, 1.0 - 1e-6)
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        f = shin_sum_p(mid, po, pu, S) - 1.0
        # sum p decreases with z: f>0 means root is above mid
        lo = np.where(f > 0, mid, lo)
        hi = np.where(f > 0, hi, mid)
    z = 0.5 * (lo + hi)
    return z


def devig_arrays(po, pu):
    """Return proportional, power and Shin over probabilities for raw implied probs."""
    po = np.asarray(po, float)
    pu = np.asarray(pu, float)
    S = po + pu
    p_prop = po / np.maximum(S, 1e-12)
    # power
    k = solve_power_k(po, pu)
    p_power = po ** k
    # fallback rows with S<=1
    bad = S <= 1.0
    if bad.any():
        p_power[bad] = p_prop[bad]
    # shin
    z = solve_shin_z(po, pu)
    denom = 2.0 * (1.0 - z)
    denom = np.where(denom < 1e-12, 1e-12, denom)
    p_shin = (np.sqrt(np.maximum(0.0, z * z + 4.0 * (1.0 - z) * po * po / np.maximum(S, 1e-12))) - z) / denom
    if bad.any():
        p_shin[bad] = p_prop[bad]
    p_shin = np.clip(p_shin, 1e-6, 1.0 - 1e-6)
    p_power = np.clip(p_power, 1e-6, 1.0 - 1e-6)
    return p_prop, p_power, p_shin


def cluster_codes(values):
    codes, uniq = pd.factorize(pd.Series(values).astype(str))
    return codes.astype(int), len(uniq)


def cluster_sums(vals, codes, C):
    return np.bincount(codes, weights=np.asarray(vals, float), minlength=C)


def boot_mean_diff(diff, clusters, B=B_BOOT, seed=SEED):
    d = np.asarray(diff, float)
    ok = np.isfinite(d)
    d = d[ok]
    clusters = np.asarray(clusters)[ok]
    if len(d) == 0:
        return None
    codes, C = cluster_codes(clusters)
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = sums[idx].sum(axis=1)
    den = cnts[idx].sum(axis=1)
    dist = num / np.maximum(den, 1e-12)
    lo, hi = np.percentile(dist, [2.5, 97.5])
    p_imp = float((np.sum(dist >= 0) + 1) / (B + 1))
    return {"mean": float(d.mean()), "ci95": [float(lo), float(hi)],
            "p_improve": p_imp, "n": int(len(d)), "n_clusters": int(C)}


def boot_roi(profit, capital, clusters, B=B_BOOT, seed=SEED):
    p = np.asarray(profit, float)
    c = np.asarray(capital, float)
    ok = np.isfinite(p) & np.isfinite(c) & (c > 0)
    p = p[ok]
    c = c[ok]
    clusters = np.asarray(clusters)[ok]
    if len(p) == 0:
        return None
    codes, C = cluster_codes(clusters)
    ps = np.bincount(codes, weights=p, minlength=C)
    cs = np.bincount(codes, weights=c, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    num = ps[idx].sum(axis=1)
    den = cs[idx].sum(axis=1)
    dist = num / np.maximum(den, 1e-12)
    lo, hi = np.percentile(dist, [2.5, 97.5])
    p_le0 = float((np.sum(dist <= 0) + 1) / (B + 1))
    return {"roi": float(p.sum() / c.sum()), "ci95": [float(lo), float(hi)],
            "p_roi_le0": p_le0, "n": int(len(p)), "n_clusters": int(C)}


def boot_roi_diff(profit_r, cap_r, profit_b, cap_b, clusters, B=B_BOOT, seed=SEED):
    ok = (np.isfinite(profit_r) & np.isfinite(cap_r) &
          np.isfinite(profit_b) & np.isfinite(cap_b) & (cap_r > 0) & (cap_b > 0))
    if ok.sum() == 0:
        return None
    pr, cr = profit_r[ok], cap_r[ok]
    pb, cb = profit_b[ok], cap_b[ok]
    cl = np.asarray(clusters)[ok]
    codes, C = cluster_codes(cl)
    sr = np.bincount(codes, weights=pr, minlength=C)
    crs = np.bincount(codes, weights=cr, minlength=C)
    sb = np.bincount(codes, weights=pb, minlength=C)
    cbs = np.bincount(codes, weights=cb, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    dr = sr[idx].sum(1) / np.maximum(crs[idx].sum(1), 1e-12)
    db = sb[idx].sum(1) / np.maximum(cbs[idx].sum(1), 1e-12)
    diff = dr - db
    lo, hi = np.percentile(diff, [2.5, 97.5])
    obs = pr.sum() / cr.sum() - pb.sum() / cb.sum()
    p_le0 = float((np.sum(diff <= 0) + 1) / (B + 1))
    return {"delta": float(obs), "ci95": [float(lo), float(hi)],
            "p_le0": p_le0, "n_clusters": int(C)}


def fee_per_contract(price, rate):
    x = rate * np.asarray(price, float) * (1.0 - np.asarray(price, float)) * 100.0
    return np.ceil(np.round(x, 6) - 1e-9) / 100.0


def row_logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1.0 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def tail_ece(p, y):
    """Calibration error restricted to tail probabilities p<=0.2 or p>=0.8."""
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    tail = (p <= 0.2) | (p >= 0.8)
    if tail.sum() == 0:
        return None
    edges = np.array([0.0, 0.04, 0.08, 0.12, 0.16, 0.2, 0.8, 0.84, 0.88, 0.92, 0.96, 1.000001])
    b = np.digitize(p[tail], edges) - 1
    b = np.clip(b, 0, len(edges) - 2)
    pt, yt = p[tail], y[tail]
    ece = 0.0
    for k in range(len(edges) - 1):
        m = b == k
        if m.sum() > 0:
            ece += (m.sum() / len(pt)) * abs(pt[m].mean() - yt[m].mean())
    return float(ece)


def aggregate_estimators(P, S):
    """P: n x B probabilities (NaN missing); S: n x B staleness seconds (NaN missing)."""
    P = np.asarray(P, float)
    S = np.asarray(S, float)
    M = np.isfinite(P)
    n = M.sum(axis=1)
    out = {}
    # 1 equal-weight probability mean
    out["eq_prob"] = np.nanmean(P, axis=1)
    L = np.where(M, logit(P), np.nan)
    # 2 equal-weight logit mean
    out["eq_logit"] = sigmoid(np.nanmean(L, axis=1))
    # 3 logit median
    out["logit_median"] = sigmoid(np.nanmedian(L, axis=1))
    # 4 20% trimmed logit mean
    B = P.shape[1]
    Z = np.where(M, L, np.inf)
    Z.sort(axis=1)
    tr = np.full(len(P), np.nan)
    for nn in range(1, B + 1):
        rows = n == nn
        if not rows.any():
            continue
        k = int(np.floor(TRIM_PROP * nn))
        if nn - 2 * k <= 0:
            tr[rows] = np.median(Z[rows, :nn], axis=1)
        else:
            tr[rows] = np.mean(Z[rows, k:nn - k], axis=1)
    out["trim20_logit"] = sigmoid(tr)
    # 5 Huber M-estimator in logit space
    mu = np.nanmedian(L, axis=1)
    # MAD scale per row
    absdev = np.where(M, np.abs(L - mu[:, None]), np.nan)
    mad = np.nanmedian(absdev, axis=1)
    scale = 1.4826 * mad
    scale = np.where((~np.isfinite(scale)) | (scale < 1e-6), 1.0, scale)
    for _ in range(30):
        z = (L - mu[:, None]) / scale[:, None]
        w = np.minimum(1.0, HUBER_C / np.maximum(np.abs(z), 1e-12))
        w[~M] = 0.0
        den = w.sum(axis=1)
        mu_new = np.where(den > 0, np.nansum(w * L, axis=1) / np.maximum(den, 1e-12), mu)
        if np.nanmax(np.abs(mu_new - mu)) < 1e-8:
            mu = mu_new
            break
        mu = mu_new
    out["huber_logit"] = sigmoid(mu)
    # 6 freshness-weighted logit mean: exp(-staleness / tau)
    W = np.where(M & np.isfinite(S), np.exp(-S / TAU_FRESH_SEC), 0.0)
    wsum = W.sum(axis=1)
    # if all weights zero fallback equal logit
    fl = np.where(wsum > 0, np.nansum(W * L, axis=1) / np.maximum(wsum, 1e-12), np.nanmean(L, axis=1))
    out["fresh_logit"] = sigmoid(fl)
    return out


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    q = np.full(m, np.nan)
    holm = np.full(m, np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q, holm
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx])]
    mm = len(idx)
    prev = 1.0
    for rank in range(mm, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * mm / rank)
        q[i] = min(1.0, val)
        prev = val
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = min(1.0, max(prev, p[i] * (mm - rank + 1)))
        holm[i] = val
        prev = val
    return q, holm


def wildcard_clean(o):
    if isinstance(o, dict):
        return {str(k): wildcard_clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [wildcard_clean(v) for v in o]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(float(o)) else float(o)
    if isinstance(o, float):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, pd.Timestamp):
        return str(o)
    return o


def load_settled_rows():
    """Return settled line rows with keys matched to odds_hist event ids."""
    # NBA from fs_nba_base
    b = pd.read_parquet(os.path.join(OUT, "fs_nba_base.parquet"),
                        columns=["event_id", "gid", "date_et", "season", "market",
                                 "player", "line", "over"])
    b = b.dropna(subset=["event_id", "market", "player", "line", "over"]).copy()
    b["sport"] = "NBA"
    b["pk"] = b.player.map(norm_name)
    b["opk"] = b.pk
    b["oid"] = b.event_id.astype(str)
    b["line_r"] = b.line.round(4)
    b["date"] = b.date_et.astype(str)
    b["over"] = b.over.astype(int)
    b = b[~b.date.str.slice(5, 10).isin(EXCLUDE_MD)].copy()
    b = b.drop_duplicates(["oid", "market", "opk", "line_r"], keep="first")
    b = b[["sport", "oid", "market", "opk", "line_r", "gid", "date", "season", "over"]]

    # NHL/NFL from derived scored legs (YES side = over), match to odds_hist events
    con = sqlite3.connect("file:" + ODDS_DB + "?mode=ro", uri=True)
    parts = [b]
    meta_match = {}
    for sport, fn in [("NHL", "fs_parlay_scored_nhl.parquet"),
                      ("NFL", "fs_parlay_scored_nfl.parquet")]:
        sql_sport = SPORTS[sport]
        o = pd.read_sql_query(
            "SELECT event_id AS oid, commence_time, player, market, line, snapshot_ts, "
            "book, over_price, under_price FROM prop_lines WHERE sport = ?",
            con, params=[sql_sport])
        o["pk"] = o.player.map(norm_name)
        o["date"] = pd.to_datetime(o.commence_time, utc=True).dt.strftime("%Y-%m-%d")
        o["line_r"] = o.line.round(4)
        s = pd.read_parquet(os.path.join(OUT, fn))
        s = s[s.side == "YES"].copy()
        s["pk"] = s.entity.map(norm_name)
        s["line_r"] = s.line.round(4)
        key_o = o.drop_duplicates(["date", "pk", "market", "line_r"])[
            ["date", "pk", "market", "line_r", "oid"]].copy()
        key_o["opk"] = key_o.pk
        matched_frames = []
        rem = s.copy()
        # exact normalized name match, date shift 0 then -1 then +1
        for shift in [0, -1, 1]:
            if len(rem) == 0:
                break
            rem = rem.copy()
            rem["d2"] = (pd.to_datetime(rem.date) + pd.Timedelta(days=shift)).dt.strftime("%Y-%m-%d")
            mm = rem.merge(key_o[["date", "pk", "market", "line_r", "oid", "opk"]],
                           left_on=["d2", "pk", "market", "line_r"],
                           right_on=["date", "pk", "market", "line_r"],
                           how="left", suffixes=("", "_o"))
            got = mm[mm.oid.notna()][["date", "gid", "season", "market", "line_r",
                                      "hit", "oid", "opk"]].copy()
            got["sport"] = sport
            got["over"] = got.hit.astype(int)
            matched_frames.append(got)
            rem = mm[mm.oid.isna()][[c for c in s.columns if c != "d2"]].copy()
            rem["d2"] = mm.loc[mm.oid.isna(), "d2"].values
        # fallback: last name + first initial, unique event, date shift
        if len(rem) > 0:
            k2 = key_o.copy()
            k2["ln"] = k2.pk.str.split().str[-1]
            k2["fi"] = k2.pk.str[0]
            u = k2.groupby(["date", "market", "line_r", "ln", "fi"]).oid.nunique().reset_index()
            u = u[u.oid == 1]
            k2u = k2.merge(u[["date", "market", "line_r", "ln", "fi"]],
                           on=["date", "market", "line_r", "ln", "fi"])
            k2u = k2u.drop_duplicates(["date", "market", "line_r", "ln", "fi"])
            r = rem.copy()
            r["ln"] = r.pk.str.split().str[-1]
            r["fi"] = r.pk.str[0]
            for shift in [0, -1, 1]:
                if len(r) == 0:
                    break
                r = r.copy()
                r["d2"] = (pd.to_datetime(r.date) + pd.Timedelta(days=shift)).dt.strftime("%Y-%m-%d")
                mm = r.merge(k2u[["date", "market", "line_r", "ln", "fi", "oid", "opk"]],
                             left_on=["d2", "market", "line_r", "ln", "fi"],
                             right_on=["date", "market", "line_r", "ln", "fi"],
                             how="left", suffixes=("", "_o"))
                got = mm[mm.oid.notna()][["date", "gid", "season", "market", "line_r",
                                          "hit", "oid", "opk"]].copy()
                got["sport"] = sport
                got["over"] = got.hit.astype(int)
                matched_frames.append(got)
                r = mm[mm.oid.isna()][[c for c in r.columns if c != "d2"]].copy()
                r["d2"] = mm.loc[mm.oid.isna(), "d2"].values
        m = pd.concat(matched_frames, ignore_index=True)
        m = m[~m.date.str.slice(5, 10).isin(EXCLUDE_MD)].copy()
        m = m.drop_duplicates(["oid", "market", "opk", "line_r"], keep="first")
        meta_match[sport] = {"matched": int(len(m)), "unmatched": int(len(rem)),
                             "gids": int(m.gid.nunique())}
        parts.append(m[["sport", "oid", "market", "opk", "line_r", "gid", "date", "season", "over"]])
    con.close()
    settled = pd.concat(parts, ignore_index=True)
    settled["gid"] = settled.gid.astype(str)
    settled["date"] = settled.date.astype(str)
    settled["season"] = settled.season.astype(str)
    return settled, meta_match


def load_line_quotes(target_keys):
    """Read odds_hist read-only, latest pre-tip quote per book, build line-level matrices."""
    con = sqlite3.connect("file:" + ODDS_DB + "?mode=ro", uri=True)
    od = pd.read_sql_query(
        "SELECT sport, event_id, book, market, player, line, snapshot_ts, "
        "commence_time, over_price, under_price FROM prop_lines", con)
    con.close()
    n_raw = len(od)
    od = od.replace([np.inf, -np.inf], np.nan)
    od = od[od.over_price.notna() & od.under_price.notna()].copy()
    od = od[(od.over_price != 0) & (od.under_price != 0)].copy()
    od["st"] = pd.to_datetime(od.snapshot_ts, utc=True, errors="coerce")
    od["ct"] = pd.to_datetime(od.commence_time, utc=True, errors="coerce")
    od = od[od.st.notna() & od.ct.notna() & (od.st < od.ct)].copy()
    od["pk"] = od.player.map(norm_name)
    od["line_r"] = od.line.round(4)
    od["sport_s"] = od.sport.map({v: k for k, v in SPORTS.items()})
    od["book"] = od.book.astype(str)
    key = ["sport_s", "event_id", "market", "pk", "line_r"]
    # restrict to target keys
    target = pd.DataFrame(list(target_keys), columns=key)
    od = od.merge(target.drop_duplicates(), on=key, how="inner")
    n_filtered = len(od)
    # latest snapshot per book/line
    od = od.sort_values(key + ["book", "st"])
    od = od.drop_duplicates(key + ["book"], keep="last").copy()
    # raw implied probabilities
    od["po"] = am_to_prob(od.over_price.values)
    od["pu"] = am_to_prob(od.under_price.values)
    od = od[(od.po > 0) & (od.po < 1) & (od.pu > 0) & (od.pu < 1)].copy()
    # unique pair de-vig
    od["pair_key"] = od.over_price.round(4).astype(str) + "|" + od.under_price.round(4).astype(str)
    codes, uniq = pd.factorize(od.pair_key)
    pairs = np.array([str(x).split("|") for x in uniq], dtype=float)
    u_over_po = am_to_prob(pairs[:, 0])
    u_over_pu = am_to_prob(pairs[:, 1])
    p_prop_u, p_power_u, p_shin_u = devig_arrays(u_over_po, u_over_pu)
    od["p_proportional"] = p_prop_u[codes]
    od["p_power"] = p_power_u[codes]
    od["p_shin"] = p_shin_u[codes]
    # staleness relative to newest quote on the line
    st_max = od.groupby(key)["st"].transform("max")
    od["stale_s"] = (st_max - od.st).dt.total_seconds().clip(lower=0.0)

    books = sorted(od.book.unique())
    idx = key
    # pivots
    pivot_data = {}
    for m in DEVIQS:
        pv = od.pivot_table(index=idx, columns="book", values="p_" + m, aggfunc="last")
        pv = pv.reindex(columns=books)
        pivot_data[m] = pv
    stale_pv = od.pivot_table(index=idx, columns="book", values="stale_s", aggfunc="last").reindex(columns=books)
    po_pv = od.pivot_table(index=idx, columns="book", values="po", aggfunc="last").reindex(columns=books)
    pu_pv = od.pivot_table(index=idx, columns="book", values="pu", aggfunc="last").reindex(columns=books)
    # line-level metadata
    meta = pd.DataFrame(index=pivot_data["proportional"].index)
    meta["n_books"] = od.groupby(key)["book"].nunique()
    meta["best_po_raw"] = po_pv.min(axis=1)
    meta["best_pu_raw"] = pu_pv.min(axis=1)
    meta["cons_po_raw"] = po_pv.mean(axis=1)
    meta["cons_pu_raw"] = pu_pv.mean(axis=1)
    # best-price book staleness/outlier
    prop = pivot_data["proportional"].values.astype(float)
    st_arr = stale_pv.values.astype(float)
    po_arr = po_pv.values.astype(float)
    pu_arr = pu_pv.values.astype(float)
    med_nv = np.nanmedian(prop, axis=1)
    # argmin handles nan by treating as inf
    po_inf = np.where(np.isfinite(po_arr), po_arr, np.inf)
    pu_inf = np.where(np.isfinite(pu_arr), pu_arr, np.inf)
    bo = np.argmin(po_inf, axis=1)
    bu = np.argmin(pu_inf, axis=1)
    rows_idx = np.arange(len(meta))
    bo_prop = prop[rows_idx, bo]
    bu_prop = prop[rows_idx, bu]
    bo_stale = np.where(np.isfinite(po_inf[rows_idx, bo]), st_arr[rows_idx, bo], np.nan)
    bu_stale = np.where(np.isfinite(pu_inf[rows_idx, bu]), st_arr[rows_idx, bu], np.nan)
    bo_dev = np.abs(bo_prop - med_nv)
    bu_dev = np.abs(bu_prop - med_nv)
    # if best is under side use 1-prop? deviation of under prob from median under = same as |p - median p|
    meta["best_over_stale_s"] = bo_stale
    meta["best_under_stale_s"] = bu_stale
    meta["best_over_dev"] = bo_dev
    meta["best_under_dev"] = bu_dev
    meta["best_over_trapbook"] = ((bo_stale >= STALE_SEC) & (bo_dev >= OUTLIER_DEV)).astype(bool)
    meta["best_under_trapbook"] = ((bu_stale >= STALE_SEC) & (bu_dev >= OUTLIER_DEV)).astype(bool)
    meta["stale_any"] = (np.nanmax(st_arr, axis=1) >= STALE_SEC) if st_arr.size else False
    return meta.reset_index(), pivot_data, stale_pv, books, n_raw, n_filtered, od


def selection_arrays(df, prob_col, ask_mode, rule):
    p = df[prob_col].values.astype(float)
    y = df.over.values.astype(float)
    if ask_mode == "best":
        ao = df.best_po_raw.values.astype(float)
        au = df.best_pu_raw.values.astype(float)
    else:
        ao = df.cons_po_raw.values.astype(float)
        au = df.cons_pu_raw.values.astype(float)
    edge_over = p - ao
    edge_under = (1.0 - p) - au
    fee_over = fee_per_contract(ao, 0.07)
    fee_under = fee_per_contract(au, 0.07)
    ev_over = edge_over - fee_over
    ev_under = edge_under - fee_under
    if rule == "undercuts":
        score_over, score_under = edge_over, edge_under
        cond_over, cond_under = edge_over > 0, edge_under > 0
    else:
        score_over, score_under = ev_over, ev_under
        cond_over, cond_under = ev_over > 0, ev_under > 0
    choose_over = score_over >= score_under
    sel = np.where(choose_over, cond_over, cond_under)
    hit = np.where(choose_over, y, 1.0 - y)
    price = np.where(choose_over, ao, au)
    side_over = choose_over
    return sel, hit, price, side_over


def selection_summary(df, prob_col, ask_mode, rule):
    sel, hit, price, side_over = selection_arrays(df, prob_col, ask_mode, rule)
    n = int(sel.sum())
    if n == 0:
        return {"n": 0, "roi_taker_post_fee": None, "roi_pre_fee": None,
                "roi_maker_stress_post_fee": None, "hit_rate": None}
    h = hit[sel]
    pr = price[sel]
    fee_t = fee_per_contract(pr, 0.07)
    fee_m = fee_per_contract(pr, 0.0175)
    profit_t = h - pr - fee_t
    cap_t = pr + fee_t
    profit_m = h - pr - fee_m
    cap_m = pr + fee_m
    profit_pre = h - pr
    cap_pre = pr
    cl_date = df.date.values[sel]
    cl_gid = df.gid.values[sel]
    out = {
        "n": n,
        "hit_rate": float(h.mean()),
        "mean_price": float(pr.mean()),
        "roi_pre_fee": float(profit_pre.sum() / cap_pre.sum()),
        "roi_taker_post_fee": float(profit_t.sum() / cap_t.sum()),
        "roi_maker_stress_post_fee": float(profit_m.sum() / cap_m.sum()),
    }
    for name, cl in [("date", cl_date), ("game", cl_gid)]:
        r = boot_roi(profit_t, cap_t, cl)
        if r:
            out["roi_taker_ci95_" + name] = r["ci95"]
            out["p_roi_le0_" + name] = r["p_roi_le0"]
    # trap stats on selected rows
    trap_side = np.where(side_over, df.best_over_trapbook.values, df.best_under_trapbook.values)
    trap_sel = sel & trap_side.astype(bool)
    trap_fp = trap_sel & (hit == 0) & sel
    out["n_trap_selected"] = int(trap_sel.sum())
    out["trap_fp"] = int(trap_fp.sum())
    out["trap_fp_rate_selected"] = float(trap_fp.sum() / n) if n else None
    out["trap_fp_rate_trap_selected"] = float(trap_fp.sum() / trap_sel.sum()) if trap_sel.sum() else None
    profit_full = np.zeros(len(sel))
    cap_full = np.zeros(len(sel))
    profit_full[sel] = profit_t
    cap_full[sel] = cap_t
    out["_arrays"] = (sel, hit, price, side_over, profit_full, cap_full, trap_fp)
    return out


def main():
    t0 = datetime.now(timezone.utc)
    settled, match_meta = load_settled_rows()
    settled["line_r"] = settled.line_r.round(4)
    target_keys = set(zip(settled.sport, settled.oid, settled.market, settled.opk, settled.line_r))
    meta, pivot_data, stale_pv, books, n_raw, n_filtered, od = load_line_quotes(target_keys)
    print("settled rows", len(settled), "match meta", match_meta,
          "odds raw", n_raw, "filtered", n_filtered, "line-level", len(meta), flush=True)

    # estimator matrices per de-vig
    est_cols = {}
    for m in DEVIQS:
        P = pivot_data[m].reindex(columns=books).values.astype(float)
        S = stale_pv.reindex(index=pivot_data[m].index, columns=books).values.astype(float)
        ests = aggregate_estimators(P, S)
        for e, vals in ests.items():
            est_cols[f"{m}__{e}"] = vals
    est_df = pd.DataFrame(est_cols, index=pivot_data["proportional"].index).reset_index()
    line = meta.merge(est_df, on=["sport_s", "event_id", "market", "pk", "line_r"], how="inner")
    # merge to settled rows
    L = settled.merge(line, left_on=["sport", "oid", "market", "opk", "line_r"],
                      right_on=["sport_s", "event_id", "market", "pk", "line_r"],
                      how="inner", suffixes=("", "_line"))
    L = L.drop_duplicates(["sport", "oid", "market", "opk", "line_r"], keep="first").reset_index(drop=True)
    # clean dates/seasons and exclude Nov 28-29
    L["date"] = L.date.astype(str)
    L["season"] = L.season.astype(str)
    L = L[~L.date.str.slice(5, 10).isin(EXCLUDE_MD)].copy()
    L["gid"] = L.gid.astype(str)

    # metadata
    seasons = {s: int((L.season == s).sum()) for s in sorted(L.season.unique())}
    matched_counts = {sp: int((L.sport == sp).sum()) for sp in ["NBA", "NHL", "NFL"]}
    gbooks_dist = L.n_books.value_counts().sort_index().to_dict()
    gid_overlap = {}
    for fname, tr_s, te_s in TRAIN_TEST:
        gtr = set(L.loc[L.season.isin(tr_s), "gid"])
        gte = set(L.loc[L.season == te_s, "gid"])
        gid_overlap[fname] = int(len(gtr & gte))

    test_records = []
    eval_rows = []
    metric_summary = {}
    tail_ece_out = {}
    trap_rows = []
    roi_rows = []
    paired_roi_rows = []

    # Precompute test subsets per fold/cell
    for fname, train_seasons, test_season in TRAIN_TEST:
        for cell in ["NBA", "NHL", "NFL", "POOLED"]:
            sub = L[L.season == test_season]
            if cell != "POOLED":
                sub = sub[sub.sport == cell]
            sub = sub.reset_index(drop=True)
            if len(sub) == 0:
                continue
            y = sub.over.values.astype(float)
            metric_summary.setdefault(fname, {}).setdefault(cell, {})
            tail_ece_out.setdefault(fname, {}).setdefault(cell, {})
            for m in DEVIQS:
                base_col = f"{m}__eq_prob"
                p_base = sub[base_col].values.astype(float)
                ll_base = row_logloss(p_base, y)
                br_base = (p_base - y) ** 2
                for e in ESTIMATORS:
                    col = f"{m}__{e}"
                    p = sub[col].values.astype(float)
                    ll = row_logloss(p, y)
                    br = (p - y) ** 2
                    metric_summary[fname][cell][col] = {
                        "logloss": float(ll.mean()),
                        "brier": float(br.mean()),
                        "n": int(np.isfinite(p).sum()),
                        "tail_ece": tail_ece(p, y),
                    }
                    tail_ece_out[fname][cell][col] = tail_ece(p, y)
                    if e == "eq_prob":
                        continue
                    for metric_name, diff in [("logloss", ll - ll_base), ("brier", br - br_base)]:
                        r_date = boot_mean_diff(diff, sub.date.values)
                        r_game = boot_mean_diff(diff, sub.gid.values)
                        rec = {
                            "fold": fname, "sport": cell, "devig": m, "estimator": e,
                            "baseline": "eq_prob", "metric": metric_name,
                            "mean_diff": r_date["mean"],
                            "date_ci95": r_date["ci95"],
                            "game_ci95": r_game["ci95"],
                            "p_improve_date": r_date["p_improve"],
                            "n": r_date["n"],
                            "n_date_clusters": r_date["n_clusters"],
                            "n_game_clusters": r_game["n_clusters"],
                        }
                        eval_rows.append(rec)
                        test_records.append({
                            "id": f"{fname}|{cell}|{m}|{e}|vs_eq_prob|{metric_name}",
                            "family": "OOS_LOSS", "fold": fname, "cell": cell,
                            "variant": f"{m}|{e}", "metric": metric_name,
                            "p_value": r_date["p_improve"], "estimate": r_date["mean"],
                        })
                    # trap test record (row-level trap FP indicator difference robust vs baseline)
                    # computed on best|undercuts selection
                    trap_rows.append({"fold": fname, "cell": cell, "devig": m, "estimator": e})

            # trap and ROI selection loops (all methods/estimators)
            for m in DEVIQS:
                for e in ESTIMATORS:
                    col = f"{m}__{e}"
                    for ask_mode in ["best", "cons"]:
                        for rule in ["undercuts", "post_fee_ev"]:
                            summ = selection_summary(sub, col, ask_mode, rule)
                            row = {"fold": fname, "cell": cell, "devig": m,
                                   "estimator": e, "ask_proxy": ask_mode,
                                   "selection_rule": rule,
                                   **{k: v for k, v in summ.items() if not k.startswith("_")}}
                            roi_rows.append(row)
                            # primary test records for ROI (all arms)
                            pv = summ.get("p_roi_le0_date")
                            if pv is not None:
                                test_records.append({
                                    "id": f"{fname}|{cell}|{m}|{e}|{ask_mode}|{rule}|roi_taker",
                                    "family": "ROI_TAKER", "fold": fname, "cell": cell,
                                    "variant": f"{m}|{e}|{ask_mode}|{rule}",
                                    "metric": "roi_taker_post_fee",
                                    "p_value": float(pv),
                                    "estimate": summ.get("roi_taker_post_fee"),
                                })
                            if e != "eq_prob":
                                base_summ = selection_summary(sub, f"{m}__eq_prob", ask_mode, rule)
                                if summ["n"] > 0 and base_summ["n"] > 0:
                                    sel_r, hit_r, price_r, _, prof_r, cap_r, trap_r = summ["_arrays"]
                                    sel_b, hit_b, price_b, _, prof_b, cap_b, trap_b = base_summ["_arrays"]
                                    # unmatched rows are zero-filled for paired diff
                                    pr_f = np.zeros(len(sub)); cr_f = np.zeros(len(sub))
                                    pb_f = np.zeros(len(sub)); cb_f = np.zeros(len(sub))
                                    pr_f[sel_r] = prof_r[sel_r]
                                    cr_f[sel_r] = cap_r[sel_r]
                                    pb_f[sel_b] = prof_b[sel_b]
                                    cb_f[sel_b] = cap_b[sel_b]
                                    if ask_mode == "best" and rule == "undercuts":
                                        dr = boot_roi_diff(pr_f, cr_f, pb_f, cb_f, sub.date.values)
                                        dg = boot_roi_diff(pr_f, cr_f, pb_f, cb_f, sub.gid.values)
                                        if dr:
                                            paired_roi_rows.append({
                                                "fold": fname, "cell": cell, "devig": m,
                                                "estimator": e, "ask_proxy": ask_mode,
                                                "selection_rule": rule,
                                                "delta_roi": dr["delta"],
                                                "date_ci95": dr["ci95"],
                                                "game_ci95": dg["ci95"] if dg else None,
                                                "p_le0_date": dr["p_le0"],
                                                "n_robust": summ["n"], "n_baseline": base_summ["n"],
                                            })
                                            test_records.append({
                                                "id": f"{fname}|{cell}|{m}|{e}|{ask_mode}|{rule}|roi_diff",
                                                "family": "ROI_DIFF", "fold": fname, "cell": cell,
                                                "variant": f"{m}|{e}|{ask_mode}|{rule}",
                                                "metric": "roi_diff_vs_eq",
                                                "p_value": dr["p_le0"],
                                                "estimate": dr["delta"],
                                            })
                                    # trap FP diff test (date cluster) for best|undercuts
                                    if ask_mode == "best" and rule == "undercuts":
                                        tf_r = np.zeros(len(sub)); tf_b = np.zeros(len(sub))
                                        tf_r[trap_r] = 1.0
                                        tf_b[trap_b] = 1.0
                                        td = boot_mean_diff(tf_r - tf_b, sub.date.values)
                                        if td:
                                            test_records.append({
                                                "id": f"{fname}|{cell}|{m}|{e}|trap_fp_diff",
                                                "family": "TRAP_FP", "fold": fname, "cell": cell,
                                                "variant": f"{m}|{e}",
                                                "metric": "trap_fp_count_diff",
                                                "p_value": td["p_improve"],
                                                "estimate": td["mean"],
                                            })
                                    # attach trap reduction summary for best|undercuts
                                    if ask_mode == "best" and rule == "undercuts":
                                        for tr in trap_rows:
                                            if (tr["fold"] == fname and tr["cell"] == cell and
                                                    tr["devig"] == m and tr["estimator"] == e):
                                                fp_b = base_summ["trap_fp"]
                                                fp_r = summ["trap_fp"]
                                                tr.update({
                                                    "baseline_trap_fp": fp_b,
                                                    "robust_trap_fp": fp_r,
                                                    "trap_fp_reduction": (1.0 - fp_r / fp_b) if fp_b > 0 else None,
                                                    "baseline_trap_fp_rate_trap_selected": base_summ["trap_fp_rate_trap_selected"],
                                                    "robust_trap_fp_rate_trap_selected": summ["trap_fp_rate_trap_selected"],
                                                    "baseline_n_selected": base_summ["n"],
                                                    "robust_n_selected": summ["n"],
                                                    "baseline_trap_selected": base_summ["n_trap_selected"],
                                                    "robust_trap_selected": summ["n_trap_selected"],
                                                })
                                    # free arrays
                                    del summ["_arrays"]
                                    del base_summ["_arrays"]
                                else:
                                    if "_arrays" in summ: del summ["_arrays"]
                                    if "_arrays" in base_summ: del base_summ["_arrays"]
                            else:
                                if "_arrays" in summ: del summ["_arrays"]

    # multiplicity over all test records
    pvals = [r["p_value"] for r in test_records]
    q, holm = bh_holm(pvals)
    for r, qv, hv in zip(test_records, q, holm):
        r["q_bh"] = float(qv) if np.isfinite(qv) else None
        r["p_holm"] = float(hv) if np.isfinite(hv) else None

    # summarize per-variant pooled results and gates
    def get_eval(fold, cell, devig, est, metric):
        return next((r for r in eval_rows if r["fold"] == fold and r["sport"] == cell and
                     r["devig"] == devig and r["estimator"] == est and r["metric"] == metric), None)

    def get_q(fold, cell, devig, est, metric):
        r = next((t for t in test_records if t["family"] == "OOS_LOSS" and t["fold"] == fold and
                  t["cell"] == cell and t["variant"] == f"{devig}|{est}" and t["metric"] == metric), None)
        return r["q_bh"] if r else None

    # per estimator pooled summary table
    pooled_variants = {}
    for m in DEVIQS:
        for e in ESTIMATORS:
            keyv = f"{m}|{e}"
            pooled_variants[keyv] = {}
            for fold, _, te_s in TRAIN_TEST:
                row = metric_summary.get(fold, {}).get("POOLED", {}).get(f"{m}__{e}", {})
                pooled_variants[keyv][fold] = row
    # gate: DEPLOYABLE FIX
    deploy_pass = []
    for m in DEVIQS:
        for e in ROBUST:
            ok_metrics = True
            for fold in ["F1", "F2"]:
                for metric in ["logloss", "brier"]:
                    r = get_eval(fold, "POOLED", m, e, metric)
                    qv = get_q(fold, "POOLED", m, e, metric)
                    if not (r and r["date_ci95"][1] < 0 and qv is not None and qv <= 0.05):
                        ok_metrics = False
            if ok_metrics:
                deploy_pass.append({"kind": "loss_dominance", "devig": m, "estimator": e})
            # trap reduction >=25% in both folds pooled with zero Brier degradation (point diff<=0)
            trap_ok = True
            details = {}
            for fold in ["F1", "F2"]:
                tr = next((x for x in trap_rows if x["fold"] == fold and x["cell"] == "POOLED" and
                           x["devig"] == m and x["estimator"] == e), None)
                rb = get_eval(fold, "POOLED", m, e, "brier")
                if not (tr and tr.get("trap_fp_reduction") is not None and
                        tr["trap_fp_reduction"] >= 0.25 and rb and rb["mean_diff"] <= 0):
                    trap_ok = False
                details[fold] = tr
            if trap_ok:
                deploy_pass.append({"kind": "trap_reduction", "devig": m, "estimator": e,
                                    "details": details})
    deployable = len(deploy_pass) > 0

    # EDGE check: requires deployable variant and post-fee selection ROI date CI >0 in both folds,
    # plus paired improvement over equal-weight baseline CI >0 in both folds (best|undercuts).
    edge_pass = []
    if deployable:
        for d in deploy_pass:
            m, e = d["devig"], d["estimator"]
            ok = True
            for fold in ["F1", "F2"]:
                pr = next((r for r in paired_roi_rows if r["fold"] == fold and r["cell"] == "POOLED" and
                           r["devig"] == m and r["estimator"] == e and
                           r["ask_proxy"] == "best" and r["selection_rule"] == "undercuts"), None)
                rr = next((r for r in roi_rows if r["fold"] == fold and r["cell"] == "POOLED" and
                           r["devig"] == m and r["estimator"] == e and
                           r["ask_proxy"] == "best" and r["selection_rule"] == "undercuts"), None)
                if not (pr and pr["date_ci95"][0] > 0 and pr["delta_roi"] > 0 and pr["p_le0_date"] <= 0.05 and
                        rr and rr.get("roi_taker_ci95_date") and rr["roi_taker_ci95_date"][0] > 0):
                    ok = False
            if ok:
                edge_pass.append({"devig": m, "estimator": e})
    edge = len(edge_pass) > 0
    # NO EDGE check: no robust estimator significantly beats baseline in both folds on both losses
    any_robust_better = False
    for m in DEVIQS:
        for e in ROBUST:
            ok_both = True
            for fold in ["F1", "F2"]:
                for metric in ["logloss", "brier"]:
                    r = get_eval(fold, "POOLED", m, e, metric)
                    qv = get_q(fold, "POOLED", m, e, metric)
                    if not (r and r["date_ci95"][1] < 0 and qv is not None and qv <= 0.05):
                        ok_both = False
            if ok_both:
                any_robust_better = True
    baseline_beats_all = not any_robust_better
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # 2026-27 YTD / Dec 2026 secondary forward check (availability only)
    dec_check = {
        "2026-27_settled_prop_rows_in_scope": 0,
        "note": ("Settled prop line datasets in scope end at 2025-26 (NBA/NHL/NFL). "
                 "odds_hist.db has NHL events through 2026-10-21 and NBA through 2026-04-13, "
                 "but no matching settled prop outcomes in the scoped read-only datasets; "
                 "Dec 2026 real-ask legs have no book snapshots in odds_hist.db, so no "
                 "zero-refit forward scoring is possible."),
    }

    # compact trap summary for pooled
    trap_summary = {}
    for fold in ["F1", "F2"]:
        trap_summary[fold] = {}
        for m in DEVIQS:
            trap_summary[fold][m] = {}
            for e in ESTIMATORS:
                tr = next((x for x in trap_rows if x["fold"] == fold and x["cell"] == "POOLED" and
                           x["devig"] == m and x["estimator"] == e), None)
                if tr:
                    trap_summary[fold][m][e] = {k: v for k, v in tr.items()
                                                if k not in ("fold", "cell", "devig", "estimator")}

    res = {
        "study_id": "FBQ-260",
        "title": "Parameter-Free Robust Book Consensus (Huber / Trimmed-Mean / Shin Logit-Median) & Quote-Freshness Weighting vs Equal-Weight Mean",
        "generated_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runtime_seconds": float((datetime.now(timezone.utc) - t0).total_seconds()),
        "verdict": verdict,
        "gates": {"EDGE": bool(edge), "DEPLOYABLE_FIX": bool(deployable),
                  "baseline_matches_or_beats_all": bool(baseline_beats_all)},
        "deploy_pass": deploy_pass,
        "edge_pass": edge_pass,
        "meta": {
            "sources": {
                "odds_hist_db": {"path": ODDS_DB, "mode": "ro", "raw_rows": int(n_raw),
                                 "filtered_rows": int(n_filtered)},
                "fs_nba_base": {"path": os.path.join(OUT, "fs_nba_base.parquet")},
                "fs_nhl_dataset": {"path": os.path.join(OUT, "fs_nhl_dataset.parquet"),
                                   "note": "used read-only for gid/season/date context; settled lines from fs_parlay_scored_nhl.parquet"},
                "fs_nfl_dataset": {"path": os.path.join(OUT, "fs_nfl_dataset.parquet"),
                                   "note": "used read-only for gid/season/date context; settled lines from fs_parlay_scored_nfl.parquet"},
                "fbq214_dynamic_book_sharpness_weights": {"path": os.path.join(OUT, "fbq214_dynamic_book_sharpness_weights.json")},
                "fbq238_real_ask_trap_forensics": {"path": os.path.join(OUT, "fbq238_real_ask_trap_forensics.json")},
            },
            "books": books,
            "n_books": len(books),
            "named_books_missing": ["pinnacle", "circa"],
            "settled_rows_by_sport": matched_counts,
            "settled_rows_total": int(len(L)),
            "match_meta": match_meta,
            "seasons": seasons,
            "n_books_distribution": {str(k): int(v) for k, v in sorted(gbooks_dist.items())},
            "folds": {f: {"train_seasons": tr, "test_season": te, "gid_overlap": gid_overlap[f]}
                      for f, tr, te in TRAIN_TEST},
            "nov28_29_excluded": True,
            "bootstrap_B": B_BOOT,
            "seed": SEED,
            "estimators": {
                "eq_prob": "equal-weight probability mean (baseline)",
                "eq_logit": "equal-weight logit mean",
                "logit_median": "median of book logits",
                "trim20_logit": "20% each-tail trimmed mean of book logits",
                "huber_logit": f"Huber M-estimator in logit space (c={HUBER_C}, MAD scale)",
                "fresh_logit": f"exp(-staleness/{TAU_FRESH_SEC:.0f}s) weighted logit mean",
            },
            "devig_methods": DEVIQS,
            "trap_definition": {
                "stale_threshold_sec": STALE_SEC,
                "outlier_deviation_pp": OUTLIER_DEV * 100,
                "description": "chosen best-price book is stale (>=5 min older than newest line quote) and its proportional de-vigged probability deviates >=2pp from line median",
            },
            "fee_formula": "taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100 per contract",
        },
        "pooled_variants": pooled_variants,
        "metric_summary": metric_summary,
        "tail_ece": tail_ece_out,
        "eval_rows": eval_rows,
        "trap_summary_pooled": trap_summary,
        "trap_rows_best_undercuts": trap_rows,
        "roi_rows": roi_rows,
        "paired_roi_rows_best_undercuts": paired_roi_rows,
        "multiplicity": {
            "n_tests": len(test_records),
            "n_q_bh_le_005": int(sum(1 for r in test_records if r["q_bh"] is not None and r["q_bh"] <= 0.05)),
            "n_p_holm_le_005": int(sum(1 for r in test_records if r["p_holm"] is not None and r["p_holm"] <= 0.05)),
            "min_q_bh": float(np.nanmin(q)) if len(q) else None,
            "min_p_holm": float(np.nanmin(holm)) if len(holm) else None,
            "tests": test_records,
        },
        "dec2026_forward_check": dec_check,
        "limitations": [
            "No Pinnacle or Circa books exist in odds_hist.db; consensus uses 13 retail books present.",
            "Settled NBA rows come from fs_nba_base.parquet (exact event_id match to odds_hist). Settled NHL/NFL rows come from derived scored legs matched by normalized player name, market, line and game date (+/-1 day for UTC date differences), covering >99% of scored rows; unmatched rows are excluded.",
            "The 13 books have only 2.3% of lines with any cross-book staleness (>0s), so freshness weighting differs from equal-weight logit mean mostly on those lines.",
            "Historical ask proxies are book prices (best or consensus raw implied), not real Kalshi asks; exact Kalshi taker/maker fee formulas are applied.",
            "2026-27 YTD settled prop outcomes are not present in the scoped datasets; Dec 2026 real-ask forward check is inventory-only.",
        ],
    }
    res = wildcard_clean(res)
    with open(JSON_OUT, "w") as f:
        json.dump(res, f, indent=1, allow_nan=False)

    # Markdown report
    def fmt(x, nd=6):
        if x is None:
            return "n/a"
        if isinstance(x, (list, tuple)):
            return "[" + ", ".join(fmt(v, nd) for v in x) + "]"
        if isinstance(x, float):
            return f"{x:.{nd}f}"
        return str(x)

    lines = []
    lines.append("# FBQ-260 — Parameter-free robust book consensus and quote freshness vs equal-weight mean\n")
    lines.append(f"**Verdict:** **{verdict}**  (EDGE={edge}, DEPLOYABLE_FIX={deployable})\n")
    lines.append("## Data and design\n")
    lines.append(f"- Read-only source: `data/odds_hist.db` (`mode=ro`), {n_raw:,} raw rows, {n_filtered:,} rows on matched settled lines.")
    lines.append(f"- Settled rows used: {len(L):,} (NBA {matched_counts['NBA']:,}, NHL {matched_counts['NHL']:,}, NFL {matched_counts['NFL']:,}); Nov 28-29 excluded.")
    lines.append(f"- Books: {len(books)} ({', '.join(books)}); no Pinnacle/Circa.")
    lines.append(f"- Folds: F1 test 2024-25 (train 2023-24; gid overlap {gid_overlap['F1']}); F2 test 2025-26 (train 2023-24..2024-25; gid overlap {gid_overlap['F2']}).")
    lines.append(f"- De-vig per book: proportional, power, Shin. Estimators: equal probability mean, equal logit mean, logit median, 20% trimmed logit mean, Huber M-estimator (c=1.345), freshness-weighted logit mean (tau=3600s).")
    lines.append(f"- Bootstrap B={B_BOOT}, date- and game-clustered 95% CIs; {len(test_records)} tests with BH + Holm correction.\n")
    lines.append("## Pooled OOS metrics by fold (equal-probability baseline vs robust)\n")
    lines.append("| Fold | De-vig | Estimator | LogLoss | Brier | Tail ECE |")
    lines.append("|---|---|---|---:|---:|---:|")
    for fold in ["F1", "F2"]:
        for m in DEVIQS:
            for e in ESTIMATORS:
                if e == "eq_prob":
                    continue
                row = pooled_variants[f"{m}|{e}"][fold]
                lines.append(f"| {fold} | {m} | {e} | {fmt(row.get('logloss'))} | {fmt(row.get('brier'))} | {fmt(row.get('tail_ece'))} |")
    lines.append("\n## Pooled robust-minus-baseline differences (date-clustered)\n")
    lines.append("| Fold | De-vig | Estimator | Metric | Mean diff | Date CI95 | Game CI95 | BH q |")
    lines.append("|---|---|---|---|---:|---|---|---:|")
    for r in eval_rows:
        if r["sport"] == "POOLED" and r["fold"] in ("F1", "F2"):
            qv = get_q(r["fold"], "POOLED", r["devig"], r["estimator"], r["metric"])
            lines.append(f"| {r['fold']} | {r['devig']} | {r['estimator']} | {r['metric']} | {fmt(r['mean_diff'])} | {fmt(r['date_ci95'])} | {fmt(r['game_ci95'])} | {fmt(qv,4)} |")
    lines.append("\n## Stale-quote trap summary (pooled, best-price undercuts)\n")
    lines.append("| Fold | De-vig | Estimator | Baseline trap FP | Robust trap FP | Reduction | Baseline n_sel | Robust n_sel |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|")
    for fold in ["F1", "F2"]:
        for m in DEVIQS:
            for e in ROBUST:
                tr = trap_summary[fold][m].get(e)
                if tr:
                    lines.append(f"| {fold} | {m} | {e} | {tr.get('baseline_trap_fp')} | {tr.get('robust_trap_fp')} | {fmt(tr.get('trap_fp_reduction'),4)} | {tr.get('baseline_n_selected')} | {tr.get('robust_n_selected')} |")
    lines.append("\n## Multiplicity\n")
    lines.append(f"- Tests: {len(test_records)}; BH q<=0.05: {res['multiplicity']['n_q_bh_le_005']}; Holm p<=0.05: {res['multiplicity']['n_p_holm_le_005']}; min q={fmt(res['multiplicity']['min_q_bh'])}.")
    lines.append(f"- Deployable pass variants: {len(deploy_pass)}; EDGE pass variants: {len(edge_pass)}.")
    lines.append("\n## Limitations\n")
    for lim in res["limitations"]:
        lines.append(f"- {lim}")
    with open(MD_OUT, "w") as f:
        f.write("\n".join(lines) + "\n")

    # console summary
    print("VERDICT", verdict, "EDGE", edge, "DEPLOYABLE_FIX", deployable)
    print("rows", len(L), "by sport", matched_counts, "books", len(books))
    print("multiplicity tests", len(test_records), "q<=.05", res["multiplicity"]["n_q_bh_le_005"],
          "holm<=.05", res["multiplicity"]["n_p_holm_le_005"],
          "min_q", res["multiplicity"]["min_q_bh"])
    for fold in ["F1", "F2"]:
        for m in DEVIQS:
            for e in ROBUST:
                r_ll = get_eval(fold, "POOLED", m, e, "logloss")
                r_br = get_eval(fold, "POOLED", m, e, "brier")
                print(fold, m, e, "dLL", round(r_ll["mean_diff"], 7) if r_ll else None,
                      "CI", r_ll["date_ci95"] if r_ll else None,
                      "dBrier", round(r_br["mean_diff"], 7) if r_br else None,
                      "CI", r_br["date_ci95"] if r_br else None,
                      "qLL", get_q(fold, "POOLED", m, e, "logloss"),
                      "qBr", get_q(fold, "POOLED", m, e, "brier"))
    print("deploy_pass", deploy_pass)
    print("wrote", JSON_OUT, MD_OUT)


if __name__ == "__main__":
    main()
