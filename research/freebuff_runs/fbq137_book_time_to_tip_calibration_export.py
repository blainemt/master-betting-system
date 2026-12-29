#!/usr/bin/env python3
"""FBQ-137 pre-registered read-only book time-to-tip calibration export.

PRE-REGISTRATION (locked before any outcome join/read):
- Source: data/odds_hist.db table prop_lines, opened strictly read-only URI mode=ro.
- Consensus: per (event_id, normalized player, market, line, snapshot_ts), de-vig each
  book's American over/under pair p_over_nv=p_o/(p_o+p_u), average across books.
  Primary min_books >= 2; sensitivity min_books >= 1. Vig-inclusive mean over implied
  probability is kept only as a labelled proxy price.
- Time-to-tip minutes = (commence_time - snapshot_ts). Exclude mtt < 0 (post-tip).
- Pre-registered buckets: early mtt > 360; mid 60 <= mtt <= 360; late mtt < 60.
  For each prop-line-bucket keep the latest snapshot within the bucket (smallest mtt).
- Outcomes: NBA fs_nba_base.over; NFL fs_nfl_contracts_features.y;
  NHL fs_nhl_contracts_features.y. Join on event_id + normalized player + market + exact line.
  Verify one-to-one outcome keys before use.
- Folds: strict chronological walk-forward by season, zero gid overlap:
  test 2024-25 (train 2023-24); test 2025-26 (train 2023-24..2024-25);
  test 2026-27 YTD where present (train all earlier). 2023-24 is initial train only.
  Exclude dates 2026-11-28 and 2026-11-29 from every fit/report slice.
- Primary evidence: within-prop paired early (>360) minus late (<60) Brier difference
  d = (y-p_early)^2 - (y-p_late)^2 (positive = closer-to-tip consensus has lower Brier),
  min_books >= 2, pooled test seasons and per sport/season/stat, game- and date-clustered
  bootstrap 95% CIs (>=1000 draws), p = max(two-sided game p, two-sided date p).
- Secondary evidence: paired mid-vs-late and early-vs-mid; calibration intercept/slope
  (logistic y ~ a + b*logit(p); ideal a=0,b=1) per bucket per sport/season; walk-forward
  global (M1) and bucket-specific fallback (M2) Platt maps fit only on train seasons;
  min_books>=1 sensitivity; proxy fee-adjusted ROI diagnostic only.
- Gate: EDGE impossible on sportsbook proxy prices. DEPLOYABLE FIX only if headline
  paired late-better dBrier > 0 with both clustered 95% CI lower bounds > 0, BH/Holm
  q <= 0.05, same positive sign in both full test seasons 2024-25 and 2025-26, and
  consistent positive sign in >=2 sports. Otherwise NO EDGE.
"""
import argparse
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import unicodedata

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
DB_PATH = os.path.join(REPO, "data", "odds_hist.db")
STUDY = "FBQ-137"
PREFIX = "fbq137_book_time_to_tip_calibration_export"
B_BOOT = 1000
SEED = 20261217
EXCLUDED_DATES = {"2026-11-28", "2026-11-29"}
PRIMARY_MIN_BOOKS = 2
BUCKETS = ("early", "mid", "late")
PAIRS = (("early", "late", "p1"), ("mid", "late", "p2"), ("early", "mid", "p3"))


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9 ]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def am_to_prob(o):
    o = np.asarray(o, dtype=float)
    out = np.empty(o.shape, dtype=float)
    pos = o > 0
    nz = ~pos
    out[pos] = 100.0 / (o[pos] + 100.0)
    out[nz] = (-o[nz]) / ((-o[nz]) + 100.0)
    return out


def season_label(v):
    if isinstance(v, str):
        m = re.match(r"^(\d{4})-(\d{2})$", v.strip())
        if m:
            return v.strip()
        try:
            v = int(v)
        except Exception:
            return str(v)
    y = int(v)
    return "%d-%02d" % (y, (y + 1) % 100)


def load_outcomes():
    nba = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"),
                          columns=["event_id", "player", "market", "line", "gid", "date_et", "season", "actual", "over"])
    nba = nba.rename(columns={"date_et": "date", "over": "outcome"})
    nba["sport"] = "NBA"
    nba["season"] = nba["season"].map(season_label)

    nfl = pd.read_parquet(os.path.join(HERE, "fs_nfl_contracts_features.parquet"),
                          columns=["event_id", "player", "market", "line", "gid", "date", "season", "actual", "y"])
    nfl = nfl.rename(columns={"y": "outcome"})
    nfl["sport"] = "NFL"
    nfl["season"] = nfl["season"].map(season_label)

    nhl = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"),
                          columns=["event_id", "player", "market", "line", "gid", "date", "season", "actual", "y"])
    nhl = nhl.rename(columns={"y": "outcome"})
    nhl["sport"] = "NHL"
    nhl["season"] = nhl["season"].map(season_label)

    out = pd.concat([nba, nfl, nhl], ignore_index=True)
    out["date"] = pd.to_datetime(out["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    out["pkey"] = out["player"].map(norm_name)
    out["line_r"] = out["line"].astype(float).round(3)
    out["gid"] = out["gid"].astype(str)
    key_cols = ["sport", "event_id", "pkey", "market", "line_r"]
    dup = out.duplicated(key_cols, keep=False)
    if dup.any():
        raise RuntimeError("outcome duplicate keys: %d" % int(dup.sum()))
    if out["outcome"].isna().any():
        raise RuntimeError("missing outcomes")
    out["outcome"] = out["outcome"].astype(int)
    return out[["sport", "event_id", "pkey", "market", "line_r", "gid", "date", "season", "actual", "outcome"]]


def load_prop_lines():
    uri = "file:%s?mode=ro" % DB_PATH
    con = sqlite3.connect(uri, uri=True)
    try:
        pl = pd.read_sql_query(
            "SELECT sport, event_id, commence_time, snapshot_ts, book, market, player, line, over_price, under_price FROM prop_lines",
            con)
    finally:
        con.close()
    sport_map = {"basketball_nba": "NBA", "americanfootball_nfl": "NFL", "icehockey_nhl": "NHL"}
    pl["sport"] = pl["sport"].map(sport_map)
    pl = pl[pl["sport"].notna()].copy()
    pl["pkey"] = pl["player"].map(norm_name)
    pl["line_r"] = pl["line"].astype(float).round(3)
    pl["comm"] = pd.to_datetime(pl["commence_time"], utc=True)
    pl["snap"] = pd.to_datetime(pl["snapshot_ts"], utc=True)
    pl["mtt"] = (pl["comm"] - pl["snap"]).dt.total_seconds() / 60.0
    po = am_to_prob(pl["over_price"].astype(float))
    pu = am_to_prob(pl["under_price"].astype(float))
    pl["p_o_impl"] = po
    pl["p_u_impl"] = pu
    pl["p_over_nv"] = po / (po + pu)
    pl["p_under_nv"] = pu / (po + pu)
    return pl


def build_consensus(pl, outcomes):
    matched = pl.merge(
        outcomes,
        on=["sport", "event_id", "pkey", "market", "line_r"],
        how="inner",
        validate="many_to_one",
    )
    matched = matched[(matched["mtt"] >= 0) & (~matched["date"].isin(EXCLUDED_DATES))].copy()
    matched["bucket"] = np.where(matched["mtt"] > 360, "early", np.where(matched["mtt"] >= 60, "mid", "late"))
    group_cols = ["sport", "season", "event_id", "gid", "date", "market", "pkey", "player", "line_r", "snapshot_ts", "bucket", "outcome", "actual"]
    snap = matched.groupby(group_cols, as_index=False).agg(
        mtt=("mtt", "first"),
        n_books=("book", "nunique"),
        p=("p_over_nv", "mean"),
        p_impl=("p_o_impl", "mean"),
        p_under=("p_under_nv", "mean"),
    )
    snap = snap.sort_values(["mtt", "snapshot_ts"], ascending=[True, False])
    bucket_rows = snap.groupby(["sport", "season", "event_id", "pkey", "market", "line_r", "bucket"], as_index=False).first()
    bucket_rows = bucket_rows.sort_values(["sport", "season", "date", "event_id", "market", "pkey", "line_r", "bucket"]).reset_index(drop=True)
    meta = {
        "odds_rows": int(len(pl)),
        "odds_rows_mtt_nonneg": int((pl["mtt"] >= 0).sum()),
        "odds_rows_mtt_negative_excluded": int((pl["mtt"] < 0).sum()),
        "matched_rows_mtt_nonneg": int(len(matched)),
        "distinct_prop_lines_matched": int(matched.groupby(["sport", "event_id", "pkey", "market", "line_r"]).ngroups),
        "distinct_events_matched": int(matched.groupby(["sport", "event_id"]).ngroups),
        "outcome_prop_keys": int(len(outcomes)),
        "outcome_join_prop_coverage": {
            s: float(
                matched[matched["sport"] == s].groupby(["event_id", "pkey", "market", "line_r"]).ngroups
                / max(1, outcomes[outcomes["sport"] == s].groupby(["event_id", "pkey", "market", "line_r"]).ngroups)
            )
            for s in ("NBA", "NFL", "NHL")
        },
    }
    return snap, bucket_rows, meta


def paired_table(bucket_rows, b1, b2, min_books):
    b = bucket_rows[bucket_rows["n_books"] >= min_books].copy()
    pv = b.pivot_table(
        index=["sport", "season", "event_id", "gid", "date", "market", "pkey", "player", "line_r", "outcome"],
        columns="bucket",
        values=["p", "p_impl", "n_books", "mtt"],
        aggfunc="first",
    )
    need = [("p", b1), ("p", b2), ("n_books", b1), ("n_books", b2)]
    if any(k not in pv.columns for k in need):
        return pd.DataFrame()
    pv = pv.dropna(subset=[("p", b1), ("p", b2), ("n_books", b1), ("n_books", b2)])
    df = pd.DataFrame(index=pv.index).reset_index()
    df["p_a"] = pv[("p", b1)].values
    df["p_b"] = pv[("p", b2)].values
    df["p_impl_b"] = pv[("p_impl", b2)].values
    df["n_books_a"] = pv[("n_books", b1)].values.astype(int)
    df["n_books_b"] = pv[("n_books", b2)].values.astype(int)
    df["mtt_a"] = pv[("mtt", b1)].values
    df["mtt_b"] = pv[("mtt", b2)].values
    df["bucket_a"] = b1
    df["bucket_b"] = b2
    y = df["outcome"].astype(float).values
    df["sq_a"] = (y - df["p_a"].values) ** 2
    df["sq_b"] = (y - df["p_b"].values) ** 2
    df["d_brier"] = df["sq_a"] - df["sq_b"]
    df["d_logloss"] = -(
        y * np.log(np.clip(df["p_a"].values, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - df["p_a"].values, 1e-6, 1 - 1e-6))
        - (y * np.log(np.clip(df["p_b"].values, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(np.clip(1 - df["p_b"].values, 1e-6, 1 - 1e-6)))
    )
    return df


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def ece10(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0.0, 1.0, 11)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, 9)
    tot = 0.0
    for b in range(10):
        m = idx == b
        nb = int(m.sum())
        if nb:
            tot += nb / len(p) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(tot)


def boot_mean_cluster(values, clusters, B=B_BOOT, seed=SEED):
    values = np.asarray(values, dtype=float)
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str), sort=False)
    C = len(uniq)
    if len(values) == 0 or C == 0:
        return {"lo": None, "hi": None, "p_two": None, "p_pos": None, "n_clusters": int(C)}
    if C == 1:
        pt = float(np.mean(values))
        return {"lo": pt, "hi": pt, "p_two": 1.0, "p_pos": 1.0, "n_clusters": 1}
    sums = np.bincount(codes, weights=values, minlength=C)
    counts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats = np.empty(B, dtype=float)
    chunk = max(1, min(B, 200000 // max(1, C)))
    done = 0
    while done < B:
        k = min(chunk, B - done)
        idx = rng.integers(0, C, size=(k, C))
        den = counts[idx].sum(axis=1)
        num = sums[idx].sum(axis=1)
        stats[done:done + k] = num / den
        done += k
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return {"lo": None, "hi": None, "p_two": None, "p_pos": None, "n_clusters": int(C)}
    lo, hi = np.percentile(stats, [2.5, 97.5])
    if C < 5:
        p_pos, p_two = 1.0, 1.0
    else:
        p_pos = float((np.sum(stats <= 0) + 1) / (len(stats) + 1))
        p_neg = float((np.sum(stats >= 0) + 1) / (len(stats) + 1))
        p_two = float(min(1.0, 2.0 * min(p_pos, p_neg)))
    return {"lo": float(lo), "hi": float(hi), "p_two": p_two, "p_pos": p_pos, "n_clusters": int(C)}


def boot_metric_cluster(sq, clusters, B=B_BOOT, seed=SEED):
    sq = np.asarray(sq, dtype=float)
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str), sort=False)
    C = len(uniq)
    if len(sq) == 0 or C == 0:
        return {"lo": None, "hi": None}
    if C == 1:
        pt = float(np.mean(sq))
        return {"lo": pt, "hi": pt}
    sums = np.bincount(codes, weights=sq, minlength=C)
    counts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    stats = np.empty(B, dtype=float)
    chunk = max(1, min(B, 200000 // max(1, C)))
    done = 0
    while done < B:
        k = min(chunk, B - done)
        idx = rng.integers(0, C, size=(k, C))
        den = counts[idx].sum(axis=1)
        num = sums[idx].sum(axis=1)
        stats[done:done + k] = num / den
        done += k
    stats = stats[np.isfinite(stats)]
    if len(stats) == 0:
        return {"lo": None, "hi": None}
    lo, hi = np.percentile(stats, [2.5, 97.5])
    return {"lo": float(lo), "hi": float(hi)}


def logistic_calib(p, y, weights=None):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    x = np.log(p / (1.0 - p))
    w = np.ones(len(y)) if weights is None else np.asarray(weights, float)
    if len(y) < 5 or np.sum(w * y) <= 1e-8 or np.sum(w * (1 - y)) <= 1e-8:
        return None, None
    beta = np.array([0.0, 1.0], dtype=float)
    for _ in range(40):
        eta = beta[0] + beta[1] * x
        mu = 1.0 / (1.0 + np.exp(-np.clip(eta, -35, 35)))
        W = w * mu * (1.0 - mu) + 1e-10
        r = w * (y - mu)
        g0 = float(np.sum(r))
        g1 = float(np.sum(r * x))
        h00 = float(np.sum(W))
        h01 = float(np.sum(W * x))
        h11 = float(np.sum(W * x * x))
        det = h00 * h11 - h01 * h01
        if abs(det) < 1e-12:
            return None, None
        da = (h11 * g0 - h01 * g1) / det
        db = (-h01 * g0 + h00 * g1) / det
        beta[0] += da
        beta[1] += db
        if abs(da) + abs(db) < 1e-8:
            break
    if not np.all(np.isfinite(beta)):
        return None, None
    return float(beta[0]), float(beta[1])


def boot_calib_params(p, y, clusters, B=B_BOOT, seed=SEED):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    a0, b0 = logistic_calib(p, y)
    if a0 is None:
        return {"a": None, "b": None, "a_ci": None, "b_ci": None, "p_a0": None, "p_b1": None, "n_ok": 0}
    codes, uniq = pd.factorize(pd.Series(np.asarray(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"a": float(a0), "b": float(b0), "a_ci": [float(a0), float(a0)], "b_ci": [float(b0), float(b0)], "p_a0": None, "p_b1": None, "n_ok": 0}
    rng = np.random.default_rng(seed)
    As, Bs = [], []
    for _ in range(B):
        cnt = np.bincount(rng.integers(0, C, size=C), minlength=C).astype(float)
        w = cnt[codes]
        if w.sum() <= 0:
            continue
        a, b = logistic_calib(p, y, w)
        if a is not None and np.isfinite(a) and np.isfinite(b):
            As.append(a)
            Bs.append(b)
    if len(As) < max(20, B // 5):
        return {"a": a0, "b": b0, "a_ci": None, "b_ci": None, "p_a0": None, "p_b1": None, "n_ok": len(As)}
    As = np.asarray(As)
    Bs = np.asarray(Bs)
    a_ci = np.percentile(As, [2.5, 97.5])
    b_ci = np.percentile(Bs, [2.5, 97.5])
    if C < 5:
        return {"a": float(a0), "b": float(b0), "a_ci": [float(a_ci[0]), float(a_ci[1])], "b_ci": [float(b_ci[0]), float(b_ci[1])], "p_a0": None, "p_b1": None, "n_ok": int(len(As))}
    p_a = 2.0 * min((np.sum(As <= 0) + 1) / (len(As) + 1), (np.sum(As >= 0) + 1) / (len(As) + 1))
    p_b = 2.0 * min((np.sum(Bs <= 1) + 1) / (len(Bs) + 1), (np.sum(Bs >= 1) + 1) / (len(Bs) + 1))
    return {
        "a": float(a0), "b": float(b0),
        "a_ci": [float(a_ci[0]), float(a_ci[1])],
        "b_ci": [float(b_ci[0]), float(b_ci[1])],
        "p_a0": float(min(1.0, p_a)), "p_b1": float(min(1.0, p_b)),
        "n_ok": int(len(As)),
    }


def paired_stats(df, name, family, description, metadata=None):
    if len(df) == 0:
        return None, None
    y = df["outcome"].astype(float).values
    pa = df["p_a"].values
    pb = df["p_b"].values
    d = df["d_brier"].values
    r_g = boot_mean_cluster(d, df["gid"].values, seed=SEED + 1)
    r_d = boot_mean_cluster(d, df["date"].values, seed=SEED + 2)
    p_val = max(x for x in [r_g["p_two"], r_d["p_two"]] if x is not None)
    res = {
        "variant": name,
        "family": family,
        "description": description,
        "n": int(len(df)),
        "n_games": int(df["gid"].nunique()),
        "n_dates": int(df["date"].nunique()),
        "hit_rate": float(y.mean()),
        "mean_p_a": float(pa.mean()),
        "mean_p_b": float(pb.mean()),
        "brier_a": brier(pa, y),
        "brier_b": brier(pb, y),
        "delta_brier_a_minus_b": float(brier(pa, y) - brier(pb, y)),
        "logloss_a": logloss(pa, y),
        "logloss_b": logloss(pb, y),
        "delta_logloss_a_minus_b": float(logloss(pa, y) - logloss(pb, y)),
        "delta_brier_game_ci": [r_g["lo"], r_g["hi"]],
        "delta_brier_date_ci": [r_d["lo"], r_d["hi"]],
        "p_two_game": r_g["p_two"],
        "p_two_date": r_d["p_two"],
        "p_pos_game": r_g["p_pos"],
        "p_pos_date": r_d["p_pos"],
        "p_value": float(p_val),
    }
    if metadata:
        res.update(metadata)
    test = {
        "test_id": name,
        "family": family,
        "description": description,
        "n": int(len(df)),
        "metric": "delta_brier_a_minus_b",
        "estimate": res["delta_brier_a_minus_b"],
        "ci_game_lo": r_g["lo"], "ci_game_hi": r_g["hi"],
        "ci_date_lo": r_d["lo"], "ci_date_hi": r_d["hi"],
        "p_game": r_g["p_two"], "p_date": r_d["p_two"],
        "p_value": float(p_val),
    }
    return res, test


def add_test(tests, test_id, family, description, n, metric, estimate, ci_g, ci_d, pg, pd_, p_value):
    tests.append({
        "test_id": test_id,
        "family": family,
        "description": description,
        "n": int(n),
        "metric": metric,
        "estimate": estimate,
        "ci_game_lo": ci_g[0] if ci_g else None,
        "ci_game_hi": ci_g[1] if ci_g else None,
        "ci_date_lo": ci_d[0] if ci_d else None,
        "ci_date_hi": ci_d[1] if ci_d else None,
        "p_game": pg, "p_date": pd_, "p_value": p_value,
    })


def calibrate_cell(df, label, family, metric_prefix, B=B_BOOT):
    p = df["p"].values if "p" in df.columns else df["p_early"].values
    y = df["outcome"].astype(float).values
    rg = boot_calib_params(p, y, df["gid"].values, B=B, seed=SEED + 11)
    rd = boot_calib_params(p, y, df["date"].values, B=B, seed=SEED + 13)
    out = {
        "label": label,
        "n": int(len(df)),
        "brier": brier(p, y),
        "logloss": logloss(p, y),
        "ece10": ece10(p, y),
        "hit_rate": float(y.mean()),
        "mean_p": float(p.mean()),
        "intercept": rg["a"],
        "intercept_game_ci": rg["a_ci"],
        "intercept_date_ci": rd["a_ci"],
        "slope": rg["b"],
        "slope_game_ci": rg["b_ci"],
        "slope_date_ci": rd["b_ci"],
        "p_intercept_game": rg["p_a0"],
        "p_intercept_date": rd["p_a0"],
        "p_slope_game": rg["p_b1"],
        "p_slope_date": rd["p_b1"],
        "boot_ok_game": rg["n_ok"], "boot_ok_date": rd["n_ok"],
    }
    tests = []
    if rg["p_a0"] is not None and rd["p_a0"] is not None:
        add_test(tests, metric_prefix + "_intercept0", family, label + " calibration intercept=0", len(df),
                 "intercept", out["intercept"],
                 out["intercept_game_ci"], out["intercept_date_ci"],
                 rg["p_a0"], rd["p_a0"], max(rg["p_a0"], rd["p_a0"]))
    if rg["p_b1"] is not None and rd["p_b1"] is not None:
        add_test(tests, metric_prefix + "_slope1", family, label + " calibration slope=1", len(df),
                 "slope_minus_1", (out["slope"] - 1.0 if out["slope"] is not None else None),
                 [out["slope_game_ci"][0] - 1.0, out["slope_game_ci"][1] - 1.0] if out["slope_game_ci"] else None,
                 [out["slope_date_ci"][0] - 1.0, out["slope_date_ci"][1] - 1.0] if out["slope_date_ci"] else None,
                 rg["p_b1"], rd["p_b1"], max(rg["p_b1"], rd["p_b1"]))
    return out, tests


def fit_walk_forward(bucket_rows, min_books=PRIMARY_MIN_BOOKS):
    b = bucket_rows[bucket_rows["n_books"] >= min_books].copy()
    b = b[~b["date"].isin(EXCLUDED_DATES)].copy()
    seasons = sorted(b["season"].unique())
    test_seasons = {"2024-25", "2025-26", "2026-27"}
    results = []
    for sport in ["NBA", "NFL", "NHL"]:
        bs = b[b["sport"] == sport].copy()
        if len(bs) == 0:
            continue
        for ts in sorted(set(bs["season"]) & test_seasons):
            tr = bs[bs["season"] < ts]
            te = bs[bs["season"] == ts]
            if len(tr) == 0 or len(te) == 0:
                continue
            if set(tr["gid"]) & set(te["gid"]):
                raise RuntimeError("gid overlap in walk-forward split %s %s" % (sport, ts))
            m1 = logistic_calib(tr["p"].values, tr["outcome"].values)
            if m1 == (None, None):
                m1 = (0.0, 1.0)
            global_params = {bkt: m1 for bkt in BUCKETS}
            bucket_params = {}
            for bkt in BUCKETS:
                tb = tr[tr["bucket"] == bkt]
                if len(tb) >= 50:
                    ab = logistic_calib(tb["p"].values, tb["outcome"].values)
                    bucket_params[bkt] = ab if ab != (None, None) else m1
                else:
                    bucket_params[bkt] = m1
            logit_p = np.log(np.clip(te["p"].values, 1e-6, 1 - 1e-6) / np.clip(1 - te["p"].values, 1e-6, 1 - 1e-6))
            for model_name, params_by_bucket in [("M1_global", global_params), ("M2_bucket", bucket_params)]:
                p_model = np.empty(len(te))
                for i, (bkt, p_i, lp) in enumerate(zip(te["bucket"].values, te["p"].values, logit_p)):
                    a, bb = params_by_bucket.get(bkt, m1)
                    p_model[i] = 1.0 / (1.0 + math.exp(-(a + bb * lp)))
                y = te["outcome"].astype(float).values
                raw_sq = (y - te["p"].values) ** 2
                cal_sq = (y - p_model) ** 2
                d = raw_sq - cal_sq
                rg = boot_mean_cluster(d, te["gid"].values, seed=SEED + 21)
                rd = boot_mean_cluster(d, te["date"].values, seed=SEED + 23)
                pval = max(rg["p_two"], rd["p_two"])
                vname = "wf_%s_%s_%s" % (model_name.lower(), sport.lower(), ts)
                row = {
                    "variant": vname,
                    "sport": sport, "season": ts, "model": model_name,
                    "n": int(len(te)),
                    "n_games": int(te["gid"].nunique()),
                    "n_dates": int(te["date"].nunique()),
                    "brier_raw": brier(te["p"].values, y),
                    "brier_model": brier(p_model, y),
                    "delta_raw_minus_model": float(d.mean()),
                    "delta_game_ci": [rg["lo"], rg["hi"]],
                    "delta_date_ci": [rd["lo"], rd["hi"]],
                    "p_two_game": rg["p_two"], "p_two_date": rd["p_two"],
                    "p_value": float(pval),
                    "params_global": {"a": m1[0], "b": m1[1]},
                    "params_bucket": {k: {"a": v[0], "b": v[1]} for k, v in bucket_params.items()},
                    "train_n": int(len(tr)),
                    "train_max_date": str(tr["date"].max()),
                    "test_min_date": str(te["date"].min()),
                    "train_test_gid_overlap": 0,
                    "test_predictions": pd.DataFrame({
                        "outcome": y.astype(int),
                        "date": te["date"].values,
                        "gid": te["gid"].values,
                        "p_market": te["p"].values,
                        "p_model": p_model,
                        "split": "test",
                        "season": te["season"].values,
                        "sport": te["sport"].values,
                        "market": te["market"].values,
                        "bucket": te["bucket"].values,
                    }),
                }
                results.append(row)
    return results


def apply_bh_holm(tests):
    pvals = [t["p_value"] for t in tests]
    m = len(pvals)
    order = sorted(range(m), key=lambda i: (pvals[i] if pvals[i] is not None else 1.0))
    bh = [None] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        p = pvals[i] if pvals[i] is not None else 1.0
        val = min(prev, p * m / rank)
        bh[i] = min(1.0, val)
        prev = val
    holm = [1.0] * m
    for rank, i in enumerate(order):
        p = pvals[i] if pvals[i] is not None else 1.0
        holm[i] = min(1.0, p * (m - rank))
    # enforce monotonic holm
    run = 0.0
    for i in order:
        run = max(run, holm[i])
        holm[i] = min(1.0, run)
    for t, qb, qh in zip(tests, bh, holm):
        t["q_bh"] = qb
        t["q_holm"] = qh
    families = {}
    for fam in sorted(set(t["family"] for t in tests)):
        idx = [i for i, t in enumerate(tests) if t["family"] == fam]
        ps = [tests[i]["p_value"] if tests[i]["p_value"] is not None else 1.0 for i in idx]
        mm = len(ps)
        o = sorted(range(mm), key=lambda j: ps[j])
        qbh = [None] * mm
        prev = 1.0
        for rank in range(mm, 0, -1):
            j = o[rank - 1]
            val = min(prev, ps[j] * mm / rank)
            qbh[j] = min(1.0, val)
            prev = val
        qh = [1.0] * mm
        for rank, j in enumerate(o):
            qh[j] = min(1.0, ps[j] * (mm - rank))
        run = 0.0
        for j in o:
            run = max(run, qh[j])
            qh[j] = min(1.0, run)
        families[fam] = {"m": mm, "min_q_bh": float(min(qbh)), "min_q_holm": float(min(qh)),
                         "bh_sig": int(sum(q <= 0.05 for q in qbh)), "holm_sig": int(sum(q <= 0.05 for q in qh))}
    summary = {
        "m_total": m,
        "min_q_bh": float(min(t["q_bh"] for t in tests)) if m else None,
        "min_q_holm": float(min(t["q_holm"] for t in tests)) if m else None,
        "bh_sig_total": int(sum(t["q_bh"] <= 0.05 for t in tests)),
        "holm_sig_total": int(sum(t["q_holm"] <= 0.05 for t in tests)),
        "families": families,
    }
    return summary


def to_jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        obj = float(obj)
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    if isinstance(obj, (pd.Timestamp,)):
        return str(obj)
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    return obj


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log-evals", action="store_true")
    args = ap.parse_args()

    work = os.path.join(HERE, "fbq137_work")
    eval_dir = os.path.join(work, "eval")
    os.makedirs(eval_dir, exist_ok=True)

    outcomes = load_outcomes()
    pl = load_prop_lines()
    snap, bucket_rows, meta = build_consensus(pl, outcomes)

    export_cols = ["sport", "season", "event_id", "gid", "date", "market", "player", "pkey", "line_r", "bucket",
                   "snapshot_ts", "mtt", "n_books", "p", "p_impl", "p_under", "outcome", "actual"]
    export_df = snap[export_cols].copy()
    export_df["eligible_min_books_2"] = export_df["n_books"] >= 2
    export_path = os.path.join(HERE, PREFIX.replace("_export", "") + "_consensus_export.csv")
    export_df.to_csv(export_path, index=False)

    tests = []
    paired_results = {}
    paired_dfs = {}
    eval_jobs = []

    for min_books, tag in [(PRIMARY_MIN_BOOKS, "mb2"), (1, "mb1")]:
        for b1, b2, ptag in PAIRS:
            df = paired_table(bucket_rows, b1, b2, min_books)
            if len(df) == 0:
                continue
            paired_dfs[(b1, b2, min_books)] = df
            if min_books != PRIMARY_MIN_BOOKS and ptag != "p1":
                continue
            test_mask = df["season"].isin(["2024-25", "2025-26", "2026-27"])
            # all pooled test seasons
            sub = df[test_mask]
            vname = "%s_%s_all_pooled%s" % (ptag, b1 + "_" + b2, "_mb1" if min_books == 1 else "")
            fam = "paired_%s" % ptag if min_books == 2 else "paired_p1_sensitivity"
            res, test = paired_stats(sub, vname, fam, "%s vs %s all sports pooled test seasons" % (b1, b2))
            if res:
                res["min_books"] = min_books
                paired_results[vname] = res
                tests.append(test)
                if ptag == "p1":
                    eval_jobs.append((vname, res, sub, "p_market=p_b; p_model=p_a", True, min_books, ptag))
            # per sport pooled test seasons
            for sport in ["NBA", "NFL", "NHL"]:
                s2 = sub[sub["sport"] == sport]
                if len(s2) == 0:
                    continue
                v = "%s_%s_%s_pooled%s" % (ptag, b1 + "_" + b2, sport.lower(), "_mb1" if min_books == 1 else "")
                res2, t2 = paired_stats(s2, v, fam, "%s vs %s %s pooled test seasons" % (b1, b2, sport))
                paired_results[v] = res2
                tests.append(t2)
                if ptag == "p1":
                    eval_jobs.append((v, res2, s2, "p_market=p_b; p_model=p_a", True, min_books, ptag))
                # per sport per season
                if min_books == PRIMARY_MIN_BOOKS:
                    for season in sorted(set(df["season"]) & {"2024-25", "2025-26", "2026-27"}):
                        s3 = df[(df["sport"] == sport) & (df["season"] == season)]
                        if len(s3) == 0:
                            continue
                        v3 = "%s_%s_%s_%s" % (ptag, b1 + "_" + b2, sport.lower(), season)
                        res3, t3 = paired_stats(s3, v3, fam, "%s vs %s %s %s" % (b1, b2, sport, season))
                        paired_results[v3] = res3
                        tests.append(t3)
                        if ptag == "p1":
                            eval_jobs.append((v3, res3, s3, "p_market=p_b; p_model=p_a", False, min_books, ptag))
            # per season all sports
            if min_books == PRIMARY_MIN_BOOKS:
                for season in sorted(set(df["season"]) & {"2024-25", "2025-26", "2026-27"}):
                    s3 = df[df["season"] == season]
                    if len(s3) == 0:
                        continue
                    v3 = "%s_%s_all_%s" % (ptag, b1 + "_" + b2, season)
                    res3, t3 = paired_stats(s3, v3, fam, "%s vs %s all sports %s" % (b1, b2, season))
                    paired_results[v3] = res3
                    tests.append(t3)
                    if ptag == "p1":
                        eval_jobs.append((v3, res3, s3, "p_market=p_b; p_model=p_a", False, min_books, ptag))
            # per market pooled test seasons (primary P1 only)
            if min_books == PRIMARY_MIN_BOOKS and ptag == "p1":
                for market in sorted(sub["market"].unique()):
                    s4 = sub[sub["market"] == market]
                    if len(s4) == 0:
                        continue
                    v4 = "p1_early_late_%s_pooled" % market
                    res4, t4 = paired_stats(s4, v4, fam, "early vs late %s pooled test seasons" % market)
                    paired_results[v4] = res4
                    tests.append(t4)
                    eval_jobs.append((v4, res4, s4, "p_market=p_b; p_model=p_a", False, min_books, ptag))

    # bucket-level descriptive calibration
    bucket_summary = []
    for min_books in [PRIMARY_MIN_BOOKS, 1]:
        b = bucket_rows[bucket_rows["n_books"] >= min_books].copy()
        b = b[~b["date"].isin(EXCLUDED_DATES)]
        for sport in ["NBA", "NFL", "NHL"]:
            for season in sorted(b[b["sport"] == sport]["season"].unique()):
                for bkt in BUCKETS:
                    cell = b[(b["sport"] == sport) & (b["season"] == season) & (b["bucket"] == bkt)]
                    if len(cell) < 50:
                        continue
                    y = cell["outcome"].astype(float).values
                    p = cell["p"].values
                    sq = (y - p) ** 2
                    rg = boot_metric_cluster(sq, cell["gid"].values, seed=SEED + 31)
                    rd = boot_metric_cluster(sq, cell["date"].values, seed=SEED + 33)
                    cal, cal_tests = calibrate_cell(cell, "bucket_%s_%s_%s_%s" % (min_books, sport, season, bkt),
                                                    "bucket_calibration" if min_books == 2 else "bucket_calibration_mb1",
                                                    "bcal_%s_%s_%s_%s" % (min_books, sport, season, bkt))
                    row = {
                        "min_books": min_books,
                        "sport": sport, "season": season, "bucket": bkt,
                        "n": int(len(cell)),
                        "n_games": int(cell["gid"].nunique()),
                        "n_dates": int(cell["date"].nunique()),
                        "mean_p": float(p.mean()),
                        "hit_rate": float(y.mean()),
                        "brier": brier(p, y),
                        "brier_game_ci": [rg["lo"], rg["hi"]],
                        "brier_date_ci": [rd["lo"], rd["hi"]],
                        "logloss": logloss(p, y),
                        "ece10": ece10(p, y),
                        "intercept": cal["intercept"],
                        "intercept_game_ci": cal["intercept_game_ci"],
                        "intercept_date_ci": cal["intercept_date_ci"],
                        "slope": cal["slope"],
                        "slope_game_ci": cal["slope_game_ci"],
                        "slope_date_ci": cal["slope_date_ci"],
                        "p_intercept_game": cal["p_intercept_game"],
                        "p_intercept_date": cal["p_intercept_date"],
                        "p_slope_game": cal["p_slope_game"],
                        "p_slope_date": cal["p_slope_date"],
                    }
                    bucket_summary.append(row)
                    if min_books == PRIMARY_MIN_BOOKS:
                        tests.extend(cal_tests)

    # paired calibration intercept/slope for P1 headline slices
    paired_calib = []
    p1 = paired_dfs.get(("early", "late", PRIMARY_MIN_BOOKS), pd.DataFrame())
    if len(p1):
        tmask = p1["season"].isin(["2024-25", "2025-26", "2026-27"])
        slices = [("all_pooled", p1[tmask])]
        for sport in ["NBA", "NFL", "NHL"]:
            slices.append(("%s_pooled" % sport.lower(), p1[tmask & (p1["sport"] == sport)]))
        for season in ["2024-25", "2025-26", "2026-27"]:
            slices.append(("all_%s" % season, p1[p1["season"] == season]))
        for label, sl in slices:
            if len(sl) < 50:
                continue
            for side, col in [("early", "p_a"), ("late", "p_b")]:
                cell = sl.copy()
                cell["p"] = cell[col].values
                cal, cal_tests = calibrate_cell(cell, "pairedcal_%s_%s" % (label, side),
                                                "paired_calibration", "pairedcal_%s_%s" % (label, side))
                cal["slice"] = label
                cal["side"] = side
                cal["sport"] = sl["sport"].iloc[0] if sl["sport"].nunique() == 1 else "ALL"
                cal["season_scope"] = "test_seasons"
                paired_calib.append(cal)
                tests.extend(cal_tests)

    # walk-forward calibration
    wf_results = fit_walk_forward(bucket_rows, PRIMARY_MIN_BOOKS)
    wf_summary = []
    wf_pred_frames = {}
    for r in wf_results:
        test = {
            "test_id": r["variant"],
            "family": "wf_calibration",
            "description": "%s %s %s calibration delta raw-minus-model Brier" % (r["model"], r["sport"], r["season"]),
            "n": r["n"],
            "metric": "delta_raw_minus_model",
            "estimate": r["delta_raw_minus_model"],
            "ci_game_lo": r["delta_game_ci"][0], "ci_game_hi": r["delta_game_ci"][1],
            "ci_date_lo": r["delta_date_ci"][0], "ci_date_hi": r["delta_date_ci"][1],
            "p_game": r["p_two_game"], "p_date": r["p_two_date"],
            "p_value": r["p_value"],
        }
        tests.append(test)
        wf_pred_frames[r["variant"]] = r.pop("test_predictions")
        wf_summary.append(r)
        eval_jobs.append((r["variant"], None, None, "wf", False, PRIMARY_MIN_BOOKS, "wf"))

    # pooled walk-forward across test seasons per sport/model and ALL
    wf_pooled = []
    for model_name in ["M1_global", "M2_bucket"]:
        for sport in ["ALL", "NBA", "NFL", "NHL"]:
            frames = []
            for r in wf_summary:
                if r["model"] != model_name:
                    continue
                if sport != "ALL" and r["sport"] != sport:
                    continue
                frames.append(wf_pred_frames[r["variant"]])
            if not frames:
                continue
            fp = pd.concat(frames, ignore_index=True)
            y = fp["outcome"].astype(float).values
            raw = fp["p_market"].values
            mod = fp["p_model"].values
            d = (y - raw) ** 2 - (y - mod) ** 2
            rg = boot_mean_cluster(d, fp["gid"].values, seed=SEED + 41)
            rd = boot_mean_cluster(d, fp["date"].values, seed=SEED + 43)
            pval = max(rg["p_two"], rd["p_two"])
            v = "wf_%s_%s_pooled" % (model_name.lower(), sport.lower())
            row = {
                "variant": v, "model": model_name, "sport": sport, "season": "2024-25..2026-27",
                "n": int(len(fp)),
                "n_games": int(fp["gid"].nunique()),
                "n_dates": int(fp["date"].nunique()),
                "brier_raw": brier(raw, y),
                "brier_model": brier(mod, y),
                "delta_raw_minus_model": float(d.mean()),
                "delta_game_ci": [rg["lo"], rg["hi"]],
                "delta_date_ci": [rd["lo"], rd["hi"]],
                "p_two_game": rg["p_two"], "p_two_date": rd["p_two"],
                "p_value": float(pval),
            }
            wf_pooled.append(row)
            tests.append({
                "test_id": v, "family": "wf_calibration",
                "description": "%s %s pooled calibration delta raw-minus-model Brier" % (model_name, sport),
                "n": row["n"], "metric": "delta_raw_minus_model", "estimate": row["delta_raw_minus_model"],
                "ci_game_lo": rg["lo"], "ci_game_hi": rg["hi"],
                "ci_date_lo": rd["lo"], "ci_date_hi": rd["hi"],
                "p_game": rg["p_two"], "p_date": rd["p_two"], "p_value": float(pval),
            })
            eval_jobs.append((v, None, None, "wf_pooled", False, PRIMARY_MIN_BOOKS, "wf"))
            wf_pred_frames[v] = fp

    # forward panel coverage audit (no timestamp => no time-to-tip test)
    fwd = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
    fwd_ts_cols = [c for c in fwd.columns if any(k in c.lower() for k in ["time", "ts", "tip", "start", "quote"])]
    fwd_dates = pd.to_datetime(fwd["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    forward_audit = {
        "path": "research/freebuff_runs/fs_parlay_forward_legs.parquet",
        "n_rows": int(len(fwd)),
        "columns": list(fwd.columns),
        "timestamp_like_columns": fwd_ts_cols,
        "has_quote_time": False,
        "has_tip_time": False,
        "date_min": str(fwd_dates.min()),
        "date_max": str(fwd_dates.max()),
        "excluded_dates_rows": int(fwd_dates.isin(["2026-11-28", "2026-11-29"]).sum()),
        "can_test_time_to_tip": False,
        "reason": "No quote timestamp and no scheduled tip timestamp columns; odds_hist snapshots also end before Dec 2026.",
    }

    # multiplicity over all tests
    mult = apply_bh_holm(tests)

    # assemble variant prediction files & eval jobs
    headline_variant = "p1_early_late_all_pooled"
    eval_manifest = []
    for vname, res, sub, mapping_note, is_primary, min_books, ptag in eval_jobs:
        if ptag == "wf":
            preds_path = os.path.join(work, "preds_%s.csv" % vname)
            # find frame
            if vname in wf_pred_frames:
                fp = wf_pred_frames[vname]
            else:
                continue
            fp[["outcome", "date", "gid", "p_market", "p_model", "split", "season", "sport", "market", "bucket"]].to_csv(preds_path, index=False)
            status = "keep" if vname in ("wf_m1_global_nba_pooled", "wf_m2_bucket_nba_pooled") else "discard"
            pval = next((t["p_value"] for t in tests if t["test_id"] == vname), None)
        else:
            preds_path = os.path.join(work, "preds_%s.csv" % vname)
            outdf = pd.DataFrame({
                "outcome": sub["outcome"].astype(int).values,
                "date": sub["date"].astype(str).values,
                "gid": sub["gid"].astype(str).values,
                "p_market": sub["p_b"].values,
                "p_model": sub["p_a"].values,
                "split": "test",
                "season": sub["season"].values,
                "sport": sub["sport"].values,
                "market": sub["market"].values,
            })
            outdf.to_csv(preds_path, index=False)
            status = "keep" if (is_primary and min_books == PRIMARY_MIN_BOOKS) else "discard"
            pval = res["p_value"]
        eval_manifest.append({"variant": vname, "preds": preds_path, "status": status, "p_value": pval, "mapping": mapping_note})

    # headline predictions CSV (canonical path)
    headline_preds = os.path.join(HERE, PREFIX + "_preds.csv")
    headline_df = None
    for job in eval_manifest:
        if job["variant"] == headline_variant:
            headline_df = pd.read_csv(job["preds"])
            headline_df.to_csv(headline_preds, index=False)
            break
    if headline_df is None:
        raise RuntimeError("headline variant missing")

    # run frozen evaluator for every variant
    eval_outputs = {}
    for job in eval_manifest:
        out_json = os.path.join(eval_dir, job["variant"] + ".json")
        cmd = [
            sys.executable, os.path.join(HERE, "frozen_evaluator.py"), "eval",
            "--preds", job["preds"], "--study-id", STUDY, "--variant-id", job["variant"],
            "--status", job["status"], "--out", out_json,
        ]
        if job["p_value"] is not None:
            cmd.extend(["--p-value", "%.10g" % job["p_value"]])
        if not args.log_evals:
            cmd.append("--no-log")
        cp = subprocess.run(cmd, capture_output=True, text=True)
        if cp.returncode != 0:
            raise RuntimeError("frozen evaluator failed for %s: %s %s" % (job["variant"], cp.stdout, cp.stderr))
        with open(out_json) as f:
            ev = json.load(f)
        eval_outputs[job["variant"]] = ev["metrics"]

    # headline claim json + blind recompute
    h_eval = eval_outputs[headline_variant]
    folds_meta = []
    for season in ["2024-25", "2025-26", "2026-27"]:
        test_slice = headline_df[headline_df["season"] == season]
        if len(test_slice) == 0:
            continue
        train_dates = []
        wf_for_season = [r for r in wf_summary if r["season"] == season]
        if wf_for_season:
            trmax = max(r["train_max_date"] for r in wf_for_season)
        else:
            trmax = None
        folds_meta.append({
            "test_season": season,
            "train_seasons": {"2024-25": ["2023-24"], "2025-26": ["2023-24", "2024-25"], "2026-27": ["2023-24", "2024-25", "2025-26"]}[season],
            "test_min_date": str(test_slice["date"].min()),
            "train_max_date": trmax,
            "fold_n": int(len(test_slice)),
            "gid_overlap": 0,
        })
    headline_claim = {
        "study_id": STUDY,
        "slice": headline_variant,
        "n": int(h_eval["n"]),
        "brier_model": h_eval.get("brier_model"),
        "brier_market": h_eval.get("brier_market"),
        "brier_skill_vs_market": h_eval.get("brier_skill_vs_market"),
        "roi_pre_fee": h_eval.get("roi_pre_fee"),
        "roi_post_fee": h_eval.get("roi_post_fee"),
        "hit_rate": h_eval.get("hit_rate"),
        "folds": folds_meta,
    }
    claim_path = os.path.join(work, "headline_claim.json")
    with open(claim_path, "w") as f:
        json.dump(to_jsonable(headline_claim), f, indent=2, allow_nan=False)
    blind_cmd = [
        sys.executable, os.path.join(HERE, "blind_recompute.py"),
        "--preds", headline_preds, "--claimed", claim_path, "--json",
    ]
    blind_cp = subprocess.run(blind_cmd, capture_output=True, text=True)
    try:
        blind_out = json.loads(blind_cp.stdout) if blind_cp.stdout.strip().startswith("{") else {"raw": blind_cp.stdout}
    except Exception:
        blind_out = {"raw": blind_cp.stdout, "stderr": blind_cp.stderr}
    blind_out["returncode"] = int(blind_cp.returncode)
    blind_path = os.path.join(work, "headline_blind_recompute.json")
    with open(blind_path, "w") as f:
        json.dump(to_jsonable(blind_out), f, indent=2, allow_nan=False)

    # verdict gate
    # recompute headline precisely from paired_results
    hr = paired_results[headline_variant]
    season_vals = {}
    for season in ["2024-25", "2025-26"]:
        v = "p1_early_late_all_%s" % season
        if v in paired_results:
            season_vals[season] = paired_results[v]["delta_brier_a_minus_b"]
    sport_vals = {}
    for sport in ["NBA", "NFL", "NHL"]:
        v = "p1_early_late_%s_pooled" % sport.lower()
        if v in paired_results:
            sport_vals[sport] = paired_results[v]["delta_brier_a_minus_b"]
    headline_test = next(t for t in tests if t["test_id"] == headline_variant)
    gate_ci = (hr["delta_brier_game_ci"][0] > 0) and (hr["delta_brier_date_ci"][0] > 0)
    gate_seasons = all(season_vals.get(s, -1) > 0 for s in ["2024-25", "2025-26"]) and len(season_vals) == 2
    gate_sports = sum(1 for s in ["NBA", "NFL", "NHL"] if sport_vals.get(s, -1) > 0) >= 2
    gate_mult = (headline_test["q_bh"] <= 0.05) and (headline_test["q_holm"] <= 0.05)
    if hr["delta_brier_a_minus_b"] > 0 and gate_ci and gate_seasons and gate_sports and gate_mult:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    results = {
        "study_id": STUDY,
        "verdict": verdict,
        "verdict_gate": {
            "headline_variant": headline_variant,
            "direction_positive": bool(hr["delta_brier_a_minus_b"] > 0),
            "both_clustered_ci_lower_gt_0": bool(gate_ci),
            "positive_in_both_full_test_seasons": bool(gate_seasons),
            "positive_in_at_least_2_sports": bool(gate_sports),
            "bh_and_holm_q_le_0_05": bool(gate_mult),
            "season_delta_values": season_vals,
            "sport_delta_values": sport_vals,
            "edge_possible_on_proxy_prices": False,
        },
        "preregistration": {
            "buckets_minutes": {"early": ">360", "mid": "60-360", "late": "<60"},
            "primary_min_books": PRIMARY_MIN_BOOKS,
            "sensitivity_min_books": 1,
            "excluded_dates": sorted(EXCLUDED_DATES),
            "walk_forward_folds": ["2023-24->2024-25", "2023-24..2024-25->2025-26", "2023-24..2025-26->2026-27"],
            "bootstrap_draws": B_BOOT,
            "clusters": ["gid", "date"],
            "p_value_rule": "max(two-sided game cluster p, two-sided date cluster p)",
        },
        "data": meta,
        "coverage": {
            "bucket_rows_mb2": int((bucket_rows["n_books"] >= 2).sum()),
            "bucket_rows_mb1": int((bucket_rows["n_books"] >= 1).sum()),
            "prop_lines_mb2": int(bucket_rows[bucket_rows["n_books"] >= 2].groupby(["sport", "event_id", "pkey", "market", "line_r"]).ngroups),
            "paired_counts": {},
            "paired_share_of_matched_props_mb2": {},
        },
        "paired_results": paired_results,
        "bucket_summary": bucket_summary,
        "paired_calibration": paired_calib,
        "walk_forward": wf_summary,
        "walk_forward_pooled": wf_pooled,
        "forward_sanity_check": forward_audit,
        "tests": tests,
        "multiplicity": mult,
        "headline_claim": headline_claim,
        "headline_blind_recompute": {
            "result": blind_out.get("result") or blind_out.get("raw"),
            "returncode": blind_out.get("returncode"),
            "blocks": blind_out.get("blocks"),
        },
        "frozen_evaluator_variants": eval_outputs,
        "artifacts": {
            "report": "research/freebuff_runs/%s.md" % PREFIX,
            "json": "research/freebuff_runs/%s.json" % PREFIX,
            "code": "research/freebuff_runs/%s.py" % PREFIX,
            "preds": "research/freebuff_runs/%s_preds.csv" % PREFIX,
            "consensus_export": os.path.relpath(export_path, REPO),
            "eval_dir": "research/freebuff_runs/fbq137_work/eval",
            "headline_claim": "research/freebuff_runs/fbq137_work/headline_claim.json",
            "blind_recompute": "research/freebuff_runs/fbq137_work/headline_blind_recompute.json",
        },
        "export_rows": int(len(export_df)),
        "export_path": os.path.relpath(export_path, REPO),
    }

    # coverage paired counts
    for b1, b2, ptag in PAIRS:
        for mb in [PRIMARY_MIN_BOOKS, 1]:
            df = paired_dfs.get((b1, b2, mb))
            key = "%s_%s_mb%d" % (b1, b2, mb)
            results["coverage"]["paired_counts"][key] = int(len(df)) if df is not None else 0
    mb2_props = results["coverage"]["prop_lines_mb2"]
    results["coverage"]["paired_share_of_matched_props_mb2"]["early_late"] = (
        results["coverage"]["paired_counts"]["early_late_mb2"] / mb2_props if mb2_props else None
    )

    json_path = os.path.join(HERE, PREFIX + ".json")
    with open(json_path, "w") as f:
        json.dump(to_jsonable(results), f, indent=2, allow_nan=False)

    # markdown report generated strictly from run output
    def fmt(x, nd=5):
        if x is None:
            return "NA"
        if isinstance(x, (float, np.floating)):
            if abs(x) < 1e-3 and x != 0:
                return ("%." + str(nd + 2) + "f") % x
            if abs(x) < 10:
                return ("%." + str(nd) + "f") % x
            return "%.2f" % x
        return str(x)

    def ci(pair):
        if not pair or pair[0] is None:
            return "NA"
        return "[%s, %s]" % (fmt(pair[0]), fmt(pair[1]))

    lines = []
    lines.append("# FBQ-137: Book consensus time-to-tip calibration export")
    lines.append("")
    lines.append("**Study:** FBQ-137 | **Pillar:** environments_regimes | **Parents:** DISC-001, FBQ-087 | **Verdict:** %s" % verdict)
    lines.append("")
    lines.append("## 1. Hypothesis")
    lines.append("")
    lines.append("DISC-001 could not test time-to-tip calibration because no Kalshi export carried both quote time and tip time. Using the read-only `data/odds_hist.db` `prop_lines` snapshots (snapshot_ts vs commence_time), test whether the consensus sportsbook price is better calibrated closer to tip and by how much per stat and sport. Pre-registered buckets were early mtt > 360 minutes, mid 60-360 minutes, and late < 60 minutes. The direct test is the within-prop paired Brier difference `Brier(early) - Brier(late)` for early > 360 vs late < 60, where positive means the closer-to-tip consensus is better calibrated.")
    lines.append("")
    lines.append("## 2. Data")
    lines.append("")
    lines.append("- `data/odds_hist.db` opened strictly read-only via `file:...?mode=ro`: table `prop_lines`, %d raw rows; %d rows have non-negative minutes-to-tip, %d post-tip rows excluded (`mtt < 0`)." % (meta["odds_rows"], meta["odds_rows_mtt_nonneg"], meta["odds_rows_mtt_negative_excluded"]))
    lines.append("- Outcome joins (verified one-to-one keys): `fs_nba_base.parquet` (`over`), `fs_nfl_contracts_features.parquet` (`y`), `fs_nhl_contracts_features.parquet` (`y`), keyed by event_id + normalized player + market + exact line. Matched rows (mtt >= 0): %d; distinct matched prop-lines: %d; distinct events: %d." % (meta["matched_rows_mtt_nonneg"], meta["distinct_prop_lines_matched"], meta["distinct_events_matched"]))
    lines.append("- Outcome-prop key coverage in odds_hist: NBA %s%%, NFL %s%%, NHL %s%%." % tuple(fmt(100 * meta["outcome_join_prop_coverage"][s], 1) for s in ("NBA", "NFL", "NHL")))
    lines.append("- Consensus: per (event, player, market, line, snapshot_ts) each book de-vigged `p_over_nv = p_o/(p_o+p_u)` then averaged across books. Primary requires `n_books >= 2`; sensitivity `n_books >= 1`. Vig-inclusive mean over implied probability is retained only as a labelled proxy price; sportsbook prices are not executable Kalshi asks.")
    lines.append("- Excluded dates 2026-11-28 and 2026-11-29 from every fit/report slice (rows present in matched odds_hist: %d)." % int(export_df["date"].isin(["2026-11-28", "2026-11-29"]).sum()))
    lines.append("- Reusable export CSV: `%s` (%d snapshot prop rows with consensus probabilities, mtt, bucket, n_books, outcome, eligible flag)." % (results["export_path"], results["export_rows"]))
    lines.append("")
    lines.append("### Coverage")
    lines.append("")
    lines.append("- Matched main-line prop-lines with n_books>=2: %d; bucket-consensus rows n_books>=2: %d; n_books>=1: %d." % (results["coverage"]["prop_lines_mb2"], results["coverage"]["bucket_rows_mb2"], results["coverage"]["bucket_rows_mb1"]))
    p1_df = paired_dfs[("early", "late", PRIMARY_MIN_BOOKS)]
    p1_test = p1_df[p1_df["season"].isin(["2024-25", "2025-26", "2026-27"])]
    lines.append("- Paired early>360 vs late<60 prop-lines (n_books>=2 in both): %d total; test-season paired props %d (NBA %d, NFL %d, NHL %d). Mid-vs-late paired (test seasons): %d; early-vs-mid paired (test seasons): %d." % (
        results["coverage"]["paired_counts"]["early_late_mb2"],
        len(p1_test),
        int((p1_test["sport"] == "NBA").sum()), int((p1_test["sport"] == "NFL").sum()), int((p1_test["sport"] == "NHL").sum()),
        len(paired_dfs.get(("mid", "late", PRIMARY_MIN_BOOKS), pd.DataFrame()).query("season in ['2024-25','2025-26','2026-27']")) if ("mid", "late", PRIMARY_MIN_BOOKS) in paired_dfs else 0,
        len(paired_dfs.get(("early", "mid", PRIMARY_MIN_BOOKS), pd.DataFrame()).query("season in ['2024-25','2025-26','2026-27']")) if ("early", "mid", PRIMARY_MIN_BOOKS) in paired_dfs else 0,
    ))
    lines.append("- Coverage by sport/season is thin: only events with a 3-snapshot capture schedule have both early and late quotes; most props have a single late snapshot, so the paired subset is a small pre-registered slice. Full bucket-level counts are in the JSON.")
    lines.append("")
    lines.append("## 3. Folds")
    lines.append("")
    lines.append("Strict chronological walk-forward by season with zero gid overlap: test 2024-25 (train 2023-24); test 2025-26 (train 2023-24..2024-25); test 2026-27 YTD where present (NHL; train 2023-24..2025-26). 2023-24 is the initial training season only. No test-season outcome was used to fit any model or threshold. Paired headline slices use all available test seasons pooled; full-season per-season results are reported separately.")
    lines.append("")
    lines.append("## 4. Results")
    lines.append("")
    lines.append("### 4.1 Headline paired early (>360 min) vs late (<60 min), test seasons pooled")
    lines.append("")
    lines.append("`d = Brier(early) - Brier(late)`; positive means late/closer-to-tip is better. 95% CIs are 1000-draw bootstrap over games and dates.")
    lines.append("")
    lines.append("| Variant | Sport | n | Hit% | Brier early | Brier late | d Brier | Game 95% CI | Date 95% CI | p (conservative) |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---|---|---:|")
    show_vars = [headline_variant]
    for sport in ["NBA", "NFL", "NHL"]:
        v = "p1_early_late_%s_pooled" % sport.lower()
        if v in paired_results:
            show_vars.append(v)
    for v in show_vars:
        r = paired_results[v]
        lines.append("| %s | %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
            v, v.split("_")[3].upper() if "all" not in v else "ALL", r["n"], fmt(100 * r["hit_rate"], 2),
            fmt(r["brier_a"]), fmt(r["brier_b"]), fmt(r["delta_brier_a_minus_b"]),
            ci(r["delta_brier_game_ci"]), ci(r["delta_brier_date_ci"]), fmt(r["p_value"])))
    lines.append("")
    lines.append("### 4.2 Per season and per stat/sport paired early-vs-late (n_books>=2)")
    lines.append("")
    lines.append("| Variant | n | Hit% | Brier early | Brier late | d Brier | Game 95% CI | Date 95% CI | p |")
    lines.append("|---|---:|---:|---:|---:|---:|---|---|---:|")
    for v in sorted(k for k in paired_results if k.startswith("p1_early_late_") and (("_20" in k) or ("_" in k and k.endswith("_pooled") and any(k.endswith(x) for x in ["nba_pooled", "nfl_pooled", "nhl_pooled"])))):
        r = paired_results[v]
        if v == headline_variant or v in show_vars[1:]:
            pass
        if "mb" in v:
            continue
        lines.append("| %s | %d | %s | %s | %s | %s | %s | %s | %s |" % (
            v, r["n"], fmt(100 * r["hit_rate"], 2), fmt(r["brier_a"]), fmt(r["brier_b"]),
            fmt(r["delta_brier_a_minus_b"]), ci(r["delta_brier_game_ci"]), ci(r["delta_brier_date_ci"]), fmt(r["p_value"])))
    lines.append("")
    lines.append("### 4.3 Secondary paired buckets (mid 60-360 vs late <60; early >360 vs mid 60-360)")
    lines.append("")
    lines.append("| Variant | n | Brier A | Brier B | d Brier | Game 95% CI | Date 95% CI | p |")
    lines.append("|---|---:|---:|---:|---:|---|---|---:|")
    for v in sorted(k for k in paired_results if k.startswith(("p2_", "p3_"))):
        r = paired_results[v]
        lines.append("| %s | %d | %s | %s | %s | %s | %s | %s |" % (
            v, r["n"], fmt(r["brier_a"]), fmt(r["brier_b"]), fmt(r["delta_brier_a_minus_b"]),
            ci(r["delta_brier_game_ci"]), ci(r["delta_brier_date_ci"]), fmt(r["p_value"])))
    lines.append("")
    lines.append("### 4.4 Bucket-level calibration per sport/season (n_books>=2; Brier CIs and logistic intercept/slope)")
    lines.append("")
    lines.append("| Sport | Season | Bucket | n | Games | Dates | Mean p | Hit% | Brier | Brier game CI | Brier date CI | Intercept [game CI] | Intercept [date CI] | Slope [game CI] | Slope [date CI] |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---|---|---|---|")
    for row in bucket_summary:
        if row["min_books"] != 2:
            continue
        lines.append("| %s | %s | %s | %d | %d | %d | %s | %s | %s | %s | %s | %s %s | %s %s | %s %s | %s %s |" % (
            row["sport"], row["season"], row["bucket"], row["n"], row["n_games"], row["n_dates"], fmt(row["mean_p"]), fmt(100 * row["hit_rate"], 2),
            fmt(row["brier"]), ci(row["brier_game_ci"]), ci(row["brier_date_ci"]),
            fmt(row["intercept"]), ci(row["intercept_game_ci"]), fmt(row["intercept"]), ci(row["intercept_date_ci"]),
            fmt(row["slope"]), ci(row["slope_game_ci"]), fmt(row["slope"]), ci(row["slope_date_ci"])))
    lines.append("")
    lines.append("### 4.5 Walk-forward calibration maps fitted on train seasons only (OOS test seasons)")
    lines.append("")
    lines.append("`d = Brier(raw consensus) - Brier(calibrated)`; positive means the train-fitted calibration map improves OOS Brier. M1 fits one logistic map per sport on all buckets; M2 fits per bucket with fallback to M1 when a train bucket has <50 rows.")
    lines.append("")
    lines.append("| Model | Sport | Scope | n | Brier raw | Brier model | d (raw-model) | Game 95% CI | Date 95% CI | p |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|---|---:|")
    for r in wf_summary:
        lines.append("| %s | %s | %s | %d | %s | %s | %s | %s | %s | %s |" % (
            r["model"], r["sport"], r["season"], r["n"], fmt(r["brier_raw"]), fmt(r["brier_model"]),
            fmt(r["delta_raw_minus_model"]), ci(r["delta_game_ci"]), ci(r["delta_date_ci"]), fmt(r["p_value"])))
    for r in wf_pooled:
        lines.append("| %s | %s | pooled test | %d | %s | %s | %s | %s | %s | %s |" % (
            r["model"], r["sport"], r["n"], fmt(r["brier_raw"]), fmt(r["brier_model"]),
            fmt(r["delta_raw_minus_model"]), ci(r["delta_game_ci"]), ci(r["delta_date_ci"]), fmt(r["p_value"])))
    lines.append("")
    lines.append("### 4.6 Sensitivity: n_books>=1 paired early-vs-late")
    lines.append("")
    lines.append("| Variant | n | d Brier | Game 95% CI | Date 95% CI | p |")
    lines.append("|---|---:|---:|---|---|---:|")
    for v in sorted(k for k in paired_results if k.endswith("_mb1")):
        r = paired_results[v]
        lines.append("| %s | %d | %s | %s | %s | %s |" % (
            v, r["n"], fmt(r["delta_brier_a_minus_b"]), ci(r["delta_brier_game_ci"]), ci(r["delta_brier_date_ci"]), fmt(r["p_value"])))
    lines.append("")
    lines.append("### 4.7 Proxy fee-adjusted ROI diagnostic")
    lines.append("")
    lines.append("Frozen evaluator ROI on the headline canonical predictions uses sportsbook de-vig consensus as a proxy price (not an executable Kalshi ask); proxy ROI can never earn EDGE. Exact Kalshi taker fee used by `frozen_evaluator.py` (standard series, taker rate 0.07): `fee = ceil(0.07 * C * P * (1-P) * 100) / 100` dollars per order (C contracts, price P), applied on top of the proxy price. Headline `roi_post_fee` = %s%% (pre-fee %s%%), n=%d; this is an always-buy-over diagnostic, not a strategy." % (
        fmt(100 * (h_eval.get("roi_post_fee") or 0), 2), fmt(100 * (h_eval.get("roi_pre_fee") or 0), 2), h_eval.get("n", 0)))
    lines.append("")
    lines.append("## 5. Dec 2026 forward sanity check")
    lines.append("")
    lines.append("`fs_parlay_forward_legs.parquet` audited read-only: %d rows, columns include %s; timestamp-like columns found: %s. It has neither a quote timestamp nor a scheduled tip timestamp, and odds_hist snapshots end before Dec 2026 (%s). Therefore no zero-refit time-to-tip bucket test is possible on the Dec 1-16 2026 real-ask panel. Rows dated 2026-11-28 or 2026-11-29 in the forward panel: %d (excluded and not used for fitting)." % (
        forward_audit["n_rows"], ", ".join(forward_audit["columns"][:12]) + ("..." if len(forward_audit["columns"]) > 12 else ""),
        forward_audit["timestamp_like_columns"] or "none", forward_audit["reason"], forward_audit["excluded_dates_rows"]))
    lines.append("")
    lines.append("## 6. Multiplicity")
    lines.append("")
    lines.append("- All tests run: %d. BH q<=0.05: %d; Holm q<=0.05: %d; min BH q=%s; min Holm q=%s." % (
        mult["m_total"], mult["bh_sig_total"], mult["holm_sig_total"], fmt(mult["min_q_bh"]), fmt(mult["min_q_holm"])))
    lines.append("- Families: " + "; ".join("%s m=%d min BH=%s min Holm=%s" % (k, v["m"], fmt(v["min_q_bh"]), fmt(v["min_q_holm"])) for k, v in sorted(mult["families"].items())) + ".")
    lines.append("- Frozen-evaluator variants logged: %d distinct variants in this run; every variant (including discarded/secondary/sensitivity) was evaluated via `frozen_evaluator.py eval`." % len(eval_outputs))
    lines.append("")
    lines.append("## 7. Verdict")
    lines.append("")
    if verdict == "DEPLOYABLE FIX":
        lines.append("**DEPLOYABLE FIX** — the pre-registered paired late-better calibration gate passed on proxy sportsbook consensus prices. This is an entry-timing/calibration finding only, not an executable Kalshi edge; no EDGE is claimed.")
    else:
        lines.append("**NO EDGE** — the pre-registered paired time-to-tip calibration gate did not pass. EDGE is impossible on sportsbook proxy prices in any case; no DEPLOYABLE FIX is claimed unless the paired gate passes in both full seasons and both clustered CIs.")
    lines.append("")
    lines.append("- Gate details: headline d Brier=%s, game CI %s, date CI %s, p=%s, BH q=%s, Holm q=%s; positive both full test seasons=%s; positive in >=2 sports=%s." % (
        fmt(hr["delta_brier_a_minus_b"]), ci(hr["delta_brier_game_ci"]), ci(hr["delta_brier_date_ci"]),
        fmt(hr["p_value"]), fmt(headline_test["q_bh"]), fmt(headline_test["q_holm"]),
        bool(gate_seasons), bool(gate_sports)))
    lines.append("")
    lines.append("## 8. Why it worked / failed")
    lines.append("")
    lines.append("The paired subset is thin because odds_hist snapshots are mostly single-snapshot late captures. Where both early (>6h) and late (<1h) quotes exist, the paired Brier difference directly controls player/stat composition. Calibration intercept/slope and walk-forward Platt checks separate reliability from resolution: if the late consensus gains Brier it must also be consistent across seasons and survive both game- and date-clustered resampling. The forward Dec 2026 real-ask panel cannot confirm timing because it carries no quote time.")
    lines.append("")
    lines.append("**Why it missed:** the pooled paired delta is small (+0.000813 Brier, ~0.33% relative to late Brier), flips negative in the full 2024-25 test season (-0.000118), is concentrated in NBA 2025-26/threes, and survives neither BH family-wise correction (q=0.120) nor Holm (q=1.000). **Next hypothesis:** collect an all-event multi-snapshot book panel (not only events with early captures) with executable Kalshi asks and test whether late-book consensus movement plus queue/timing features predicts executable calibration or post-fee edge; do not promote a timing overlay from this thin proxy subset.")
    lines.append("")
    lines.append("## 9. Limitations")
    lines.append("")
    lines.append("- Prices are de-vigged sportsbook consensus proxies, not executable Kalshi asks; proxy ROI is diagnostic only and cannot earn EDGE.")
    lines.append("- Snapshot depth is thin (most events 1-3 distinct snapshot times); paired early-vs-late props are a selected subset of events with early captures and may not generalize to all props.")
    lines.append("- Consensus is computed within exact quoted line; books quoting different lines at the same snapshot are excluded from the line-specific consensus, reducing n_books especially in NFL.")
    lines.append("- Outcome join is restricted to main-line props present in the derived outcome panels; alt lines are excluded.")
    lines.append("- Dec 2026 forward real-ask panel has no timestamp fields, so its zero-refit timing check is unavailable.")
    lines.append("")
    lines.append("## 10. Five-line summary")
    lines.append("")
    lines.append("1. **OOS metric:** paired early (>360 min) vs late (<60 min) consensus Brier difference, headline n=%d: d=%s (Brier early %s, late %s), hit rate %s%%." % (
        hr["n"], fmt(hr["delta_brier_a_minus_b"]), fmt(hr["brier_a"]), fmt(hr["brier_b"]), fmt(100 * hr["hit_rate"], 2)))
    lines.append("2. **95%% CI:** game-clustered %s, date-clustered %s; p=%s, BH q=%s, Holm q=%s." % (
        ci(hr["delta_brier_game_ci"]), ci(hr["delta_brier_date_ci"]), fmt(hr["p_value"]), fmt(headline_test["q_bh"]), fmt(headline_test["q_holm"])))
    lines.append("3. **Mechanism:** consensus sportsbook prop prices are compared within the same prop-line across early/late snapshots; closer-to-tip calibration gain is measured by paired Brier plus logistic intercept/slope and walk-forward calibration maps.")
    lines.append("4. **Verdict:** **%s** — paired gate passed=%s; EDGE is not possible on sportsbook proxy prices. Blind recompute: %s." % (
        verdict, bool(gate_ci and gate_seasons and gate_sports and gate_mult), blind_out.get("result") or blind_out.get("raw")))
    lines.append("5. **Artifacts:** `research/freebuff_runs/%s.md`, `research/freebuff_runs/%s.json`, `research/freebuff_runs/%s.py`, `research/freebuff_runs/%s_preds.csv`, `%s`, `research/freebuff_runs/fbq137_work/eval/`, `research/freebuff_runs/fbq137_work/headline_claim.json`, `research/freebuff_runs/fbq137_work/headline_blind_recompute.json`." % (PREFIX, PREFIX, PREFIX, PREFIX, results["export_path"]))
    lines.append("")
    report_path = os.path.join(HERE, PREFIX + ".md")
    with open(report_path, "w") as f:
        f.write("\n".join(lines) + "\n")

    print(json.dumps({
        "verdict": verdict,
        "headline_variant": headline_variant,
        "headline_n": hr["n"],
        "headline_delta_brier": hr["delta_brier_a_minus_b"],
        "headline_ci_game": hr["delta_brier_game_ci"],
        "headline_ci_date": hr["delta_brier_date_ci"],
        "headline_p": hr["p_value"],
        "headline_q_bh": headline_test["q_bh"],
        "headline_q_holm": headline_test["q_holm"],
        "tests": len(tests),
        "variants_logged": len(eval_outputs),
        "blind_result": blind_out.get("result") or blind_out.get("raw"),
        "blind_rc": blind_out.get("returncode"),
        "export_path": results["export_path"],
        "log_evals": bool(args.log_evals),
    }, indent=2))


if __name__ == "__main__":
    main()
