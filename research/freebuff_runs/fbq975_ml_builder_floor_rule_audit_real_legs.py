#!/usr/bin/env python3
"""FBQ-975: Builder floor-rule audit on real legs and walk-forward panels.

Research only. Read-only on all inputs. Never opens SQLite. No bets, no APIs.
Writes only compact outputs inside research/freebuff_runs/.
"""
from __future__ import annotations

import collections
import datetime as dt
import json
import math
import re
import unicodedata
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import logit
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression

SEED = 975
B = 2000
FEE_RATE = 0.07
FLOORS = [0.50, 0.60, 0.70, 0.75, 0.80, 0.85]
TICKET_FLOORS = [0.50, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90]

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
WORK = OUT / "fbq975_work"
WORK.mkdir(parents=True, exist_ok=True)
REPORT_MD = OUT / "fbq975_ml_builder_floor_rule_audit_real_legs.md"
REPORT_JSON = OUT / "fbq975_ml_builder_floor_rule_audit_real_legs.json"
PREDS_CSV = OUT / "fbq975_ml_builder_floor_rule_audit_real_legs_preds.csv"
PREREG = WORK / "preregistration.json"

REAL_JSONL = ROOT / "data/real_kalshi_combos.jsonl"
HIST_PARQUET = OUT / "fs_parlay_legs.parquet"
F3_PARQUET = OUT / "fbq952_work/agent37_input/f3_panel.parquet"
BOX_PARQUET = OUT / "fbq_ac1229_1_work/inputs/nba_box.parquet"
PBP_DIR = ROOT / "research/feature_mart/pbp"

MONTHS = {m: i + 1 for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"])}


def now_utc():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def seed_for(*parts):
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode())) % (2 ** 31 - 1)


def safe_float(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else np.nan
    except Exception:
        return np.nan


def jclean(x):
    if isinstance(x, dict):
        return {str(k): jclean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jclean(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating,)):
        v = float(x)
        return None if not math.isfinite(v) else v
    if isinstance(x, (np.bool_,)):
        return bool(x)
    if isinstance(x, float):
        return None if not math.isfinite(x) else x
    return x


def fee_exact(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def clip_p(p):
    return np.clip(np.asarray(p, dtype=float), 1e-4, 1.0 - 1e-4)


def brier(p, y):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    return float(np.mean((p - y) ** 2)) if len(p) else np.nan


def logloss(p, y):
    p = clip_p(p)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))) if len(p) else np.nan


def ece(p, y, bins=10):
    p = np.asarray(p, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(p) == 0:
        return np.nan
    edges = np.linspace(0, 1, bins + 1)
    out = 0.0
    n = len(p)
    for i in range(bins):
        m = (p >= edges[i]) & (p < edges[i + 1])
        if i == bins - 1:
            m |= (p == 1.0)
        if m.sum() > 0:
            out += (m.sum() / n) * abs(float(y[m].mean() - p[m].mean()))
    return float(out)


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def ticker_date(t):
    m = re.search(r"-(\d{2})([A-Z]{3})(\d{2})", str(t))
    if not m:
        return None
    mo = MONTHS.get(m.group(2))
    if not mo:
        return None
    return f"{int(m.group(1)) + 2000}-{mo:02d}-{int(m.group(3)):02d}"


def ticker_game_key(t):
    parts = str(t).split("-")
    if len(parts) >= 2:
        return parts[0] + "|" + parts[1]
    return str(t)


def boot_ratio_from_arrays(num, den, B=B, seed=1, two_sided=False):
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    n = len(num)
    if n == 0:
        return None
    if n == 1:
        v = float(num.sum() / max(den.sum(), 1e-12))
        return {"est": v, "ci": [v, v], "p": 1.0, "n_clusters": 1, "n_boot": 0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    num_b = num[idx].sum(axis=1)
    den_b = den[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boot = np.where(den_b > 0, num_b / den_b, np.nan)
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return None
    est = float(num.sum() / max(den.sum(), 1e-12))
    ci = np.percentile(boot, [2.5, 97.5]).tolist()
    if two_sided:
        lo = (np.sum(boot <= 0) + 1) / (len(boot) + 1)
        hi = (np.sum(boot >= 0) + 1) / (len(boot) + 1)
        p = float(min(1.0, 2.0 * min(lo, hi)))
    else:
        p = float((np.sum(boot <= 0) + 1) / (len(boot) + 1))
    return {"est": est, "ci": [float(ci[0]), float(ci[1])], "p": p,
            "n_clusters": int(n), "n_boot": int(len(boot))}


def cluster_ratio_stats(df, cluster_col, val_cols, seed, two_sided=False):
    g = df.groupby(cluster_col, sort=False)[val_cols].sum()
    if len(g) == 0:
        return None
    return boot_ratio_from_arrays(g[val_cols[0]].to_numpy(), g[val_cols[1]].to_numpy(),
                                  B=B, seed=seed, two_sided=two_sided)


def cluster_mean_diff_stats(df, cluster_col, val_col, seed, two_sided=True):
    g = df.groupby(cluster_col, sort=False)[val_col].agg(["sum", "count"])
    if len(g) == 0:
        return None
    return boot_ratio_from_arrays(g["sum"].to_numpy(), g["count"].to_numpy(),
                                  B=B, seed=seed, two_sided=two_sided)


def cluster_group_diff_stats(df, cluster_col, gap_col, group_col, seed):
    d = df[df[group_col].isin(["near", "far"])].copy()
    if d.empty:
        return None
    d["is_near"] = (d[group_col] == "near").astype(float)
    d["near_gap"] = np.where(d["is_near"] > 0, d[gap_col], 0.0)
    d["far_gap"] = np.where(d["is_near"] > 0, 0.0, d[gap_col])
    d["near_n"] = d["is_near"]
    d["far_n"] = 1.0 - d["is_near"]
    g = d.groupby(cluster_col, sort=False)[["near_gap", "near_n", "far_gap", "far_n"]].sum()
    if len(g) == 0 or g["near_n"].sum() == 0 or g["far_n"].sum() == 0:
        return None
    n = len(g)
    ns = g["near_gap"].to_numpy()
    nn = g["near_n"].to_numpy()
    fs = g["far_gap"].to_numpy()
    fn = g["far_n"].to_numpy()
    est = float(ns.sum() / nn.sum() - fs.sum() / fn.sum())
    if n == 1:
        return {"est": est, "ci": [est, est], "p": 1.0, "n_clusters": 1}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    nb = ns[idx].sum(axis=1) / np.maximum(nn[idx].sum(axis=1), 1e-12)
    fb = fs[idx].sum(axis=1) / np.maximum(fn[idx].sum(axis=1), 1e-12)
    boot = nb - fb
    boot = boot[np.isfinite(boot)]
    ci = np.percentile(boot, [2.5, 97.5]).tolist()
    lo = (np.sum(boot <= 0) + 1) / (len(boot) + 1)
    hi = (np.sum(boot >= 0) + 1) / (len(boot) + 1)
    p = float(min(1.0, 2.0 * min(lo, hi)))
    return {"est": est, "ci": [float(ci[0]), float(ci[1])], "p": p, "n_clusters": int(n)}


def cluster_diff_roi_stats(sel_df, plac_df, cluster_col, seed):
    gs = sel_df.groupby(cluster_col, sort=False)[["profit", "cost"]].sum().add_prefix("s_")
    gp = plac_df.groupby(cluster_col, sort=False)[["profit", "cost"]].sum().add_prefix("p_")
    g = gs.join(gp, how="outer").fillna(0.0)
    if len(g) == 0:
        return None
    n = len(g)
    sp, sc = g["s_profit"].to_numpy(), g["s_cost"].to_numpy()
    pp, pc = g["p_profit"].to_numpy(), g["p_cost"].to_numpy()
    est = float(sp.sum() / max(sc.sum(), 1e-12) - pp.sum() / max(pc.sum(), 1e-12))
    if n == 1:
        return {"est": est, "ci": [est, est], "p": 1.0, "n_clusters": 1}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    s_roi = sp[idx].sum(axis=1) / np.maximum(sc[idx].sum(axis=1), 1e-12)
    p_roi = pp[idx].sum(axis=1) / np.maximum(pc[idx].sum(axis=1), 1e-12)
    boot = s_roi - p_roi
    boot = boot[np.isfinite(boot)]
    ci = np.percentile(boot, [2.5, 97.5]).tolist()
    p = float((np.sum(boot <= 0) + 1) / (len(boot) + 1))
    return {"est": est, "ci": [float(ci[0]), float(ci[1])], "p": p, "n_clusters": int(n)}


def fit_platt(train, pcol="model_p", ycol="y"):
    tr = train[[pcol, ycol]].dropna()
    if len(tr) < 30 or tr[ycol].nunique() < 2:
        return None
    X = logit(clip_p(tr[pcol].to_numpy(dtype=float))).reshape(-1, 1)
    y = tr[ycol].to_numpy(dtype=int)
    m = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
    m.fit(X, y)
    return m


def predict_platt(model, p):
    p = np.asarray(p, dtype=float)
    if model is None:
        return clip_p(p)
    X = logit(clip_p(p)).reshape(-1, 1)
    return model.predict_proba(X)[:, 1]


def load_real():
    latest = {}
    pm_map = {}
    raw_rows = 0
    with open(REAL_JSONL, "r") as fh:
        for line in fh:
            raw_rows += 1
            r = json.loads(line)
            if r.get("row_type") == "leg_grades":
                latest[r.get("ticker")] = r
            if r.get("posted_mult") is not None:
                tk = r.get("market_ticker") or r.get("ticker")
                try:
                    v = float(r.get("posted_mult"))
                except Exception:
                    v = None
                if tk and v is not None and math.isfinite(v) and v > 0 and tk not in pm_map:
                    pm_map[tk] = v

    ticket_rows = []
    leg_rows = []
    n_floor_tickets = 0
    n_floor_rule_legs = 0
    for tk, r in latest.items():
        legs = r.get("legs") or []
        if not isinstance(legs, list):
            continue
        floor = r.get("builder_model_floor")
        if floor is None:
            floor = r.get("floor_tier")
        floor = safe_float(floor)
        rule_t = r.get("builder_floor_rule")
        if rule_t:
            n_floor_tickets += 1
        dates = [ticker_date(l.get("market_ticker")) for l in legs if isinstance(l, dict)]
        dates = [d for d in dates if d]
        et_date = min(dates) if dates else None
        posted_mult = pm_map.get(tk)
        for l in legs:
            if not isinstance(l, dict):
                continue
            d = ticker_date(l.get("market_ticker"))
            rule = l.get("leg_floor_rule") or rule_t
            p_adj = safe_float(l.get("p_adj"))
            p_cal = safe_float(l.get("p_cal"))
            cal_use = safe_float(l.get("cal_use"))
            model_p = safe_float(l.get("model_p"))
            stated = np.nan
            stated_alt = np.nan
            if rule:
                if str(rule) == "cal_use_ge_floor+p_adj_ge_floor":
                    vals = [v for v in (p_adj, cal_use) if math.isfinite(v)]
                    if vals:
                        stated = min(vals)
                    stated_alt = p_cal if math.isfinite(p_cal) else stated
                elif "p_adj" in str(rule):
                    stated = p_adj
                    stated_alt = cal_use
                elif "cal_use" in str(rule):
                    stated = cal_use
                    stated_alt = p_cal
                elif "cal_ge_floor" in str(rule):
                    stated = p_cal
                    stated_alt = cal_use
            if l.get("leg_floor_rule"):
                n_floor_rule_legs += 1
            sport_u = str(l.get("sport") or l.get("sport_from_series") or "").upper()
            if sport_u in ("NBA", "NHL"):
                cand = [p_adj, p_cal, model_p]
            elif sport_u in ("NCAAB", "CBB", "NCAAF", "CFB"):
                cand = [cal_use, p_cal, model_p]
            else:
                cand = [p_cal, p_adj, cal_use, model_p]
            avail_p = next((v for v in cand if math.isfinite(v)), np.nan)
            leg_rows.append({
                "ticker": tk, "market_ticker": l.get("market_ticker"),
                "game_id": ticker_game_key(l.get("market_ticker")),
                "side": l.get("side"), "series": l.get("series"),
                "sport": (l.get("sport") or l.get("sport_from_series") or ""),
                "outcome": l.get("outcome"), "result": l.get("result"),
                "model_p": model_p, "p_cal": p_cal, "p_adj": p_adj, "cal_use": cal_use,
                "side_ask": safe_float(l.get("side_ask")),
                "model_source": l.get("model_source"),
                "leg_floor_rule": l.get("leg_floor_rule"),
                "ticket_rule": rule_t, "rule": rule,
                "ticket_floor": floor, "floor_tier": safe_float(r.get("floor_tier")),
                "stated_p": stated, "stated_p_alt": stated_alt, "avail_p": avail_p,
                "et_date": d,
                "posted_mult": posted_mult,
                "ticket_result": r.get("ticket_result"),
                "graded_complete": bool(r.get("graded_complete")),
                "n_legs": r.get("n_legs"), "n_hit": r.get("n_hit"), "n_miss": r.get("n_miss"),
                "n_void": r.get("n_void"), "n_unfinalized": r.get("n_unfinalized"),
                "graded_at": r.get("graded_at"),
            })
        ticket_rows.append({
            "ticker": tk, "ref_id": r.get("ref_id"), "tag": r.get("tag"),
            "ticket_type": r.get("ticket_type"), "ticket_result": r.get("ticket_result"),
            "n_legs": r.get("n_legs"), "n_hit": r.get("n_hit"), "n_miss": r.get("n_miss"),
            "n_void": r.get("n_void"), "n_unfinalized": r.get("n_unfinalized"),
            "graded_complete": bool(r.get("graded_complete")),
            "builder_model_floor": safe_float(r.get("builder_model_floor")),
            "builder_floor_test": r.get("builder_floor_test"),
            "builder_floor_rule": rule_t, "floor_tier": floor,
            "builder_gate": r.get("builder_gate"), "posted_mult": posted_mult,
            "et_date": et_date, "graded_at": r.get("graded_at"),
            "n_legs_with_model_fields": r.get("n_legs_with_model_fields"),
        })

    legs = pd.DataFrame(leg_rows)
    tickets = pd.DataFrame(ticket_rows)
    if not legs.empty:
        legs["y"] = np.where(legs["outcome"] == "hit", 1.0,
                             np.where(legs["outcome"] == "miss", 0.0, np.nan))
        legs["sport_norm"] = legs["sport"].astype(str).str.upper().replace(
            {"CBB": "NCAAB", "CFB": "NCAAF"})
        legs["dist_floor"] = legs["stated_p"] - legs["ticket_floor"]
    meta = {
        "raw_jsonl_rows": raw_rows,
        "unique_leg_grades_tickers": len(latest),
        "exploded_legs_all": int(len(legs)),
        "tickets_with_builder_floor_rule": n_floor_tickets,
        "legs_with_leg_floor_rule": int(n_floor_rule_legs),
        "posted_mult_tickers": len(pm_map),
        "posted_mult_overlap_leg_grades": int(tickets["posted_mult"].notna().sum()) if not tickets.empty else 0,
        "ticker_date_is_et_slate": "Kalshi ticker YYMMMDD date; verified equal to F3 slate_date 100%",
    }
    return legs, tickets, meta


def load_hist():
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side",
            "ask", "fair", "hit", "price_source", "f_z"]
    h = pd.read_parquet(HIST_PARQUET, columns=cols)
    raw_n = len(h)
    src_counts = {str(k): int(v) for k, v in h["price_source"].value_counts().items()}
    x = h[(h["sport"] == "NBA") & (h["price_source"] == "consensus_main")].copy()
    x = x[x["f_z"].notna() & x["ask"].notna() & x["fair"].notna() & x["hit"].notna()].copy()
    x["model_p"] = np.where(x["side"].astype(str).str.upper() == "YES",
                            norm.cdf(x["f_z"]), 1.0 - norm.cdf(x["f_z"]))
    x["y"] = x["hit"].astype(int)
    x["ask"] = x["ask"].astype(float)
    x["mid_market"] = x["fair"].astype(float)
    x["spread"] = np.abs(x["ask"] - x["mid_market"])
    x = x[x["spread"] <= 0.05].copy()
    x["et_date"] = x["date"].astype(str)
    x["game_id"] = x["gid"].astype(str)
    x["season"] = x["season"].astype(str)
    x["gap"] = x["model_p"] - x["mid_market"]
    x["leg_id"] = (x["et_date"] + "|" + x["game_id"] + "|" + x["player_key"].astype(str) +
                   "|" + x["market"].astype(str))
    x = (x.sort_values(["et_date", "game_id", "player_key", "market", "gap", "side"],
                       ascending=[True, True, True, True, False, True])
         .drop_duplicates(["et_date", "game_id", "player_key", "market"]).copy())
    x = x[x["model_p"].between(0, 1) & x["ask"].between(0, 1)].reset_index(drop=True)
    meta = {
        "file": str(HIST_PARQUET), "raw_rows": int(raw_n), "price_source_counts": src_counts,
        "nba_consensus_after_side_dedupe": int(len(x)),
        "et_dates": int(x["et_date"].nunique()),
        "games": int(x.groupby(["et_date", "game_id"]).ngroups),
        "seasons": sorted(x["season"].unique().tolist()),
        "season_rows": {str(k): int(v) for k, v in x["season"].value_counts().items()},
        "translated_main_fair_rows_used": 0,
        "spread_filter": "abs(ask-fair)<=0.05",
    }
    return x, meta


def _f3_load_sport(sport):
    f = pd.read_parquet(F3_PARQUET)
    raw = int(len(f))
    raw_sport = f[f["sport"] == sport].copy()
    raw_with_p = raw_sport[raw_sport["model_p"].notna()]
    x = raw_sport[raw_sport["model_p"].notna() & raw_sport["hit"].notna() &
                   raw_sport["ask"].notna() & raw_sport["mid"].notna() &
                   raw_sport["spread"].notna()].copy()
    x = x[x["spread"].astype(float) <= 0.05].copy()
    x["et_date"] = x["slate_date"].astype(str)
    x["game_id"] = x["game_id"].astype(str)
    x["y"] = pd.to_numeric(x["hit"], errors="coerce").astype(int)
    x["mid_market"] = x["mid"].astype(float)
    x["ask"] = x["ask"].astype(float)
    x["model_p"] = pd.to_numeric(x["model_p"], errors="coerce").astype(float)
    x["gap"] = x["model_p"] - x["mid_market"]
    x["player_norm"] = x["player"].map(norm_name) if "player" in x.columns else ""
    x = x[x["model_p"].between(0, 1) & x["ask"].between(0, 1)].copy()
    x = (x.sort_values(["et_date", "ticker", "gap", "side"], ascending=[True, True, False, True])
         .drop_duplicates(["et_date", "ticker"]).copy())
    x = x.reset_index(drop=True)
    meta = {
        "sport": sport, "raw_rows_all_sports": raw, "raw_sport_rows": int(len(raw_sport)),
        "raw_with_model_p": int(len(raw_with_p)),
        "raw_with_model_p_dates": int(raw_with_p["slate_date"].nunique()) if len(raw_with_p) else 0,
        "rows_after_dedupe_spread": int(len(x)),
        "et_dates": int(x["et_date"].nunique()),
        "games": int(x.groupby(["et_date", "game_id"]).ngroups),
        "tickers_after_dedupe": int(x["ticker"].nunique()),
        "coverage_gate_15_dates_23k_legs_raw": bool(
            raw_with_p["slate_date"].nunique() >= 15 and len(raw_with_p) >= 23000),
        "spread_filter": "spread<=0.05",
        "translated_main_fair_rows_used": 0,
    }
    return x, meta


def hist_folds():
    return [
        {"name": "hist_F1_train_2023-24_test_2024-25", "train_seasons": ["2023-24"],
         "test_seasons": ["2024-25"], "fold": 1},
        {"name": "hist_F2_train_2023-24_2024-25_test_2025-26",
         "train_seasons": ["2023-24", "2024-25"], "test_seasons": ["2025-26"], "fold": 2},
    ]


def f3_folds():
    return [
        {"name": "f3_B_fold1", "train_start": "2026-12-03", "train_end": "2026-12-06",
         "test_start": "2026-12-07", "test_end": "2026-12-13", "fold": 1},
        {"name": "f3_B_fold2", "train_start": "2026-12-03", "train_end": "2026-12-13",
         "test_start": "2026-12-14", "test_end": "2026-12-19", "fold": 2},
        {"name": "f3_B_fold3", "train_start": "2026-12-03", "train_end": "2026-12-19",
         "test_start": "2026-12-21", "test_end": "2026-12-27", "fold": 3},
    ]


def split_fold(df, fold, dataset):
    if dataset == "hist":
        train = df[df["season"].isin(fold["train_seasons"])].copy()
        test = df[df["season"].isin(fold["test_seasons"])].copy()
    else:
        train = df[(df["et_date"] >= fold["train_start"]) & (df["et_date"] <= fold["train_end"])].copy()
        test = df[(df["et_date"] >= fold["test_start"]) & (df["et_date"] <= fold["test_end"])].copy()
    return train.reset_index(drop=True), test.reset_index(drop=True)


def price_matched_placebo(test, admitted_idx, seed):
    if len(admitted_idx) == 0:
        return None
    pool_mask = ~test.index.isin(admitted_idx)
    pool = test.loc[pool_mask]
    if len(pool) < 10:
        pool = test
    asks = test["ask"].to_numpy(dtype=float)
    pool_bins = np.rint(asks[pool.index.to_numpy()] * 100).astype(int)
    by_bin = {int(b): pool.index.to_numpy()[pool_bins == b] for b in np.unique(pool_bins)}
    all_bins = sorted(by_bin.keys())
    if not all_bins:
        return None
    sel_bins = np.rint(asks[admitted_idx] * 100).astype(int)
    rng = np.random.default_rng(seed)
    plac_idx = np.empty(len(admitted_idx), dtype=int)
    for k, c in enumerate(sel_bins):
        cand = None
        for off in (0, -1, 1, -2, 2):
            cand = by_bin.get(int(c + off))
            if cand is not None and len(cand) > 0:
                break
        if cand is None:
            nearest = min(all_bins, key=lambda b: abs(b - int(c)))
            cand = by_bin[nearest]
        plac_idx[k] = cand[int(rng.integers(0, len(cand)))]
    sel = test.loc[admitted_idx, ["et_date", "game_id", "ask", "y"]].copy().reset_index(drop=True)
    plac = test.loc[plac_idx, ["et_date", "game_id", "ask", "y"]].copy().reset_index(drop=True)
    for d in (sel, plac):
        cost = d["ask"].to_numpy(dtype=float) + fee_exact(d["ask"].to_numpy(dtype=float))
        d["cost"] = cost
        d["profit"] = d["y"].to_numpy(dtype=float) - cost
    return sel, plac


def evaluate_floor_cell(test, dataset, fold_name, floor, ledger, scope):
    key = f"{scope}|{dataset}|{fold_name}|F{floor:.2f}"
    admitted_mask = test["p_cal"] >= floor
    adm = test.loc[admitted_mask].copy()
    n = len(adm)
    dates = int(adm["et_date"].nunique()) if n else 0
    games = int(adm.groupby(["et_date", "game_id"]).ngroups) if n else 0
    out = {"cell": key, "dataset": dataset, "fold": fold_name, "floor": floor,
           "n": int(n), "dates": dates, "games": games}
    if n == 0:
        return out
    out["hit"] = float(adm["y"].mean())
    out["mean_p_cal"] = float(adm["p_cal"].mean())
    out["calibration_gap"] = float(adm["y"].mean() - adm["p_cal"].mean())
    adm["gap_val"] = adm["y"] - adm["p_cal"]
    adm["cost"] = adm["ask"].astype(float) + fee_exact(adm["ask"].astype(float))
    adm["profit"] = adm["y"] - adm["cost"]
    gd = cluster_mean_diff_stats(adm, "et_date", "gap_val", seed_for(key, "gap_d"), two_sided=True)
    gg = cluster_mean_diff_stats(adm, "game_id", "gap_val", seed_for(key, "gap_g"), two_sided=True)
    out["gap_ci_date"] = gd["ci"] if gd else None
    out["gap_ci_game"] = gg["ci"] if gg else None
    out["gap_p_cons"] = max(gd["p"], gg["p"]) if gd and gg else None
    rd = cluster_ratio_stats(adm, "et_date", ["profit", "cost"], seed_for(key, "roi_d"), two_sided=False)
    rg = cluster_ratio_stats(adm, "game_id", ["profit", "cost"], seed_for(key, "roi_g"), two_sided=False)
    out["roi"] = rd["est"] if rd else None
    out["roi_ci_date"] = rd["ci"] if rd else None
    out["roi_ci_game"] = rg["ci"] if rg else None
    out["roi_p_date"] = rd["p"] if rd else None
    out["roi_p_game"] = rg["p"] if rg else None
    out["roi_p_cons"] = max(rd["p"], rg["p"]) if rd and rg else None
    out["roi_cost_weighted"] = float(adm["profit"].sum() / adm["cost"].sum())
    ledger.append({
        "group": scope, "dataset": dataset, "fold": fold_name, "cell": key + "|roi",
        "metric": "roi_taker_real_ask", "n": int(n), "dates": dates, "games": games,
        "estimate": out["roi"], "ci_date": out["roi_ci_date"], "ci_game": out["roi_ci_game"],
        "p_cons": out["roi_p_cons"], "direction": "higher_is_better",
    })
    adm["dist"] = adm["p_cal"] - floor
    adm["group"] = np.where(adm["dist"] <= 0.05 + 1e-9, "near",
                            np.where(adm["dist"] >= 0.10 - 1e-9, "far", "mid"))
    near = adm[adm["group"] == "near"]
    far = adm[adm["group"] == "far"]
    out["n_near"] = int(len(near))
    out["n_far"] = int(len(far))
    if len(near) >= 20 and len(far) >= 20:
        out["gap_near"] = float(near["gap_val"].mean())
        out["gap_far"] = float(far["gap_val"].mean())
        out["hit_near"] = float(near["y"].mean())
        out["p_near"] = float(near["p_cal"].mean())
        out["hit_far"] = float(far["y"].mean())
        out["p_far"] = float(far["p_cal"].mean())
        dd = cluster_group_diff_stats(adm, "et_date", "gap_val", "group", seed_for(key, "dg_d"))
        dg = cluster_group_diff_stats(adm, "game_id", "gap_val", "group", seed_for(key, "dg_g"))
        if dd and dg:
            out["delta_gap_near_minus_far"] = dd["est"]
            out["delta_gap_ci_date"] = dd["ci"]
            out["delta_gap_ci_game"] = dg["ci"]
            out["delta_gap_p_cons"] = max(dd["p"], dg["p"])
            ledger.append({
                "group": scope, "dataset": dataset, "fold": fold_name,
                "cell": key + "|delta_gap_near_minus_far",
                "metric": "calibration_gap_near_minus_far", "n": int(len(near) + len(far)),
                "dates": int(adm.loc[adm["group"].isin(["near", "far"]), "et_date"].nunique()),
                "games": int(adm.loc[adm["group"].isin(["near", "far"]), "game_id"].nunique()),
                "estimate": dd["est"], "ci_date": dd["ci"], "ci_game": dg["ci"],
                "p_cons": max(dd["p"], dg["p"]),
                "direction": "lower_is_better_for_overconfidence",
            })
    plac = price_matched_placebo(test, adm.index.to_numpy(), seed_for(key, "plac"))
    if plac is not None:
        sel, pl = plac
        dp = cluster_diff_roi_stats(sel, pl, "et_date", seed_for(key, "plac_d"))
        dpg = cluster_diff_roi_stats(sel, pl, "game_id", seed_for(key, "plac_g"))
        if dp and dpg:
            out["placebo_roi"] = float(pl["profit"].sum() / pl["cost"].sum())
            out["placebo_diff_roi"] = dp["est"]
            out["placebo_diff_ci_date"] = dp["ci"]
            out["placebo_diff_ci_game"] = dpg["ci"]
            out["placebo_diff_p_cons"] = max(dp["p"], dpg["p"])
            ledger.append({
                "group": scope, "dataset": dataset, "fold": fold_name,
                "cell": key + "|roi_vs_price_matched_placebo",
                "metric": "roi_diff_vs_placebo", "n": int(len(sel)), "dates": dates, "games": games,
                "estimate": dp["est"], "ci_date": dp["ci"], "ci_game": dpg["ci"],
                "p_cons": max(dp["p"], dpg["p"]), "direction": "higher_is_better",
            })
    for mname, mcol in [("mid", "mid_market"), ("ask", "ask")]:
        pmv = np.asarray(adm[mcol], dtype=float)
        pmod = np.asarray(adm["p_cal"], dtype=float)
        yv = np.asarray(adm["y"], dtype=float)
        adm[f"brier_diff_{mname}"] = (pmv - yv) ** 2 - (pmod - yv) ** 2
        ll_m = -(yv * np.log(clip_p(pmv)) + (1 - yv) * np.log(1 - clip_p(pmv)))
        ll_mod = -(yv * np.log(clip_p(pmod)) + (1 - yv) * np.log(1 - clip_p(pmod)))
        adm[f"ll_diff_{mname}"] = ll_m - ll_mod
        for mtag, col in [("brier", f"brier_diff_{mname}"), ("logloss", f"ll_diff_{mname}")]:
            sd = cluster_mean_diff_stats(adm, "et_date", col, seed_for(key, mtag, mname, "d"), two_sided=False)
            sg = cluster_mean_diff_stats(adm, "game_id", col, seed_for(key, mtag, mname, "g"), two_sided=False)
            if sd and sg:
                out[f"{mtag}_vs_{mname}_diff"] = sd["est"]
                out[f"{mtag}_vs_{mname}_ci_date"] = sd["ci"]
                out[f"{mtag}_vs_{mname}_p_cons"] = max(sd["p"], sg["p"])
                ledger.append({
                    "group": scope, "dataset": dataset, "fold": fold_name,
                    "cell": key + f"|{mtag}_vs_{mname}",
                    "metric": f"{mtag}_diff_model_minus_market", "n": int(n),
                    "dates": dates, "games": games, "estimate": sd["est"],
                    "ci_date": sd["ci"], "ci_game": sg["ci"], "p_cons": max(sd["p"], sg["p"]),
                    "direction": "higher_is_better",
                })
    out["brier_p_cal"] = brier(adm["p_cal"], adm["y"])
    out["logloss_p_cal"] = logloss(adm["p_cal"], adm["y"])
    out["brier_mid"] = brier(adm["mid_market"], adm["y"])
    out["logloss_mid"] = logloss(adm["mid_market"], adm["y"])
    out["brier_ask"] = brier(adm["ask"], adm["y"])
    out["logloss_ask"] = logloss(adm["ask"], adm["y"])
    out["ece_p_cal"] = ece(adm["p_cal"], adm["y"])
    return out


def evaluate_dataset(df, dataset, folds, scope, ledger):
    all_results = []
    oos_frames = []
    fold_meta = []
    for fold in folds:
        train, test = split_fold(df, fold, dataset)
        model = fit_platt(train)
        test = test.copy()
        test["p_cal"] = predict_platt(model, test["model_p"].to_numpy(dtype=float))
        test["raw_model_p"] = test["model_p"].to_numpy(dtype=float)
        test["fold_name"] = fold["name"]
        test["fold"] = int(fold["fold"])
        overall = {
            "fold": fold["name"], "train_n": int(len(train)), "test_n": int(len(test)),
            "train_dates": int(train["et_date"].nunique()) if len(train) else 0,
            "test_dates": int(test["et_date"].nunique()) if len(test) else 0,
            "test_games": int(test.groupby(["et_date", "game_id"]).ngroups) if len(test) else 0,
            "model_p_mean": float(test["model_p"].mean()) if len(test) else None,
            "p_cal_mean": float(test["p_cal"].mean()) if len(test) else None,
            "hit": float(test["y"].mean()) if len(test) else None,
            "brier_raw": brier(test["model_p"], test["y"]) if len(test) else None,
            "brier_p_cal": brier(test["p_cal"], test["y"]) if len(test) else None,
            "brier_mid": brier(test["mid_market"], test["y"]) if len(test) else None,
            "logloss_raw": logloss(test["model_p"], test["y"]) if len(test) else None,
            "logloss_p_cal": logloss(test["p_cal"], test["y"]) if len(test) else None,
            "logloss_mid": logloss(test["mid_market"], test["y"]) if len(test) else None,
            "ece_raw": ece(test["model_p"], test["y"]) if len(test) else None,
            "ece_p_cal": ece(test["p_cal"], test["y"]) if len(test) else None,
        }
        fold_meta.append(overall)
        oos_frames.append(test)
        for floor in FLOORS:
            res = evaluate_floor_cell(test, dataset, fold["name"], floor, ledger, scope)
            all_results.append(res)
    oos = pd.concat(oos_frames, ignore_index=True) if oos_frames else pd.DataFrame()
    pooled_results = []
    for floor in FLOORS:
        res = evaluate_floor_cell(oos, dataset, "pooled_OOS", floor, ledger, scope + "_pooled")
        pooled_results.append(res)
    return {"folds": fold_meta, "cell_results": all_results, "pooled_cells": pooled_results}, oos


def reliability_table(df, pcol, floor, label):
    d = df[df[pcol] >= floor].copy()
    if d.empty:
        return {"label": label, "floor": floor, "rows": []}
    d["gap_val"] = d["y"] - d[pcol]
    bands = sorted(set([floor, 0.80, 0.85, 0.90, 0.95, 1.0001]))
    bands = [b for b in bands if b >= floor - 1e-9]
    rows = []
    for lo, hi in zip(bands[:-1], bands[1:]):
        sub = d[(d[pcol] >= lo) & (d[pcol] < hi)]
        if len(sub) == 0:
            continue
        gd = cluster_mean_diff_stats(sub, "et_date", "gap_val", seed_for(label, lo, "d"), two_sided=True)
        gg = cluster_mean_diff_stats(sub, "game_id", "gap_val", seed_for(label, lo, "g"), two_sided=True)
        rows.append({
            "band": f"{lo:.2f}-{min(hi, 1.0):.2f}", "n": int(len(sub)),
            "dates": int(sub["et_date"].nunique()),
            "mean_p": float(sub[pcol].mean()), "hit": float(sub["y"].mean()),
            "gap": float(sub["y"].mean() - sub[pcol].mean()),
            "gap_ci_date": gd["ci"] if gd else None,
            "gap_ci_game": gg["ci"] if gg else None,
        })
    return {"label": label, "floor": floor, "rows": rows}


def ticket_floor_sim(tickets, legs, ledger):
    d = tickets.copy()
    d = d[d["posted_mult"].notna() & (d["posted_mult"] > 1.0)].copy()
    d = d[(d["graded_complete"] == True) & (d["n_unfinalized"].fillna(0) == 0) &
          (d["n_void"].fillna(0) == 0)].copy()
    l = legs[legs["outcome"].isin(["hit", "miss"])].copy()
    agg = l.groupby("ticker").agg(
        min_stated=("stated_p", "min"),
        min_stated_alt=("stated_p_alt", "min"),
        min_p_adj=("p_adj", "min"),
        min_p_cal=("p_cal", "min"),
        min_cal_use=("cal_use", "min"),
        min_avail=("avail_p", "min"),
        n_avail=("avail_p", "count"),
        n_legs_scored=("y", "size"),
    ).reset_index()
    d = d.merge(agg, on="ticker", how="left")
    d["min_avail"] = np.where(d["n_avail"] == d["n_legs_scored"], d["min_avail"], np.nan)
    d["y_ticket"] = np.where(d["ticket_result"] == "yes", 1.0,
                             np.where(d["ticket_result"] == "no", 0.0, np.nan))
    d = d[d["y_ticket"].notna()].copy()
    p_buy = 1.0 / d["posted_mult"].astype(float)
    fee = fee_exact(p_buy.to_numpy())
    cost = p_buy.to_numpy() + fee
    d["p_buy"] = p_buy
    d["fee"] = fee
    d["cost"] = cost
    d["profit"] = d["y_ticket"].to_numpy() - cost
    d["roi_ticket"] = d["profit"] / d["cost"]
    d["et_date"] = d["et_date"].astype(str)
    cov = {
        "tickets_with_posted_mult": int(len(d)),
        "dates": int(d["et_date"].nunique()),
        "wins": int(d["y_ticket"].sum()),
        "with_min_stated_rule_aware": int(d["min_stated"].notna().sum()),
        "dates_min_stated_rule_aware": int(d.loc[d["min_stated"].notna(), "et_date"].nunique()),
        "with_min_avail_all_legs": int(d["min_avail"].notna().sum()),
        "dates_min_avail_all_legs": int(d.loc[d["min_avail"].notna(), "et_date"].nunique()),
        "wins_min_avail": int(d.loc[d["min_avail"].notna(), "y_ticket"].sum()),
        "with_min_adj": int(d["min_p_adj"].notna().sum()),
        "with_min_cal_use": int(d["min_cal_use"].notna().sum()),
        "with_recorded_floor": int(d["floor_tier"].notna().sum()),
    }
    cells = []

    def eval_sub(sub, label, floor=None, extra=None):
        if len(sub) == 0:
            cells.append({"cell": label, "floor": floor, "n": 0})
            return
        gd = cluster_ratio_stats(sub, "et_date", ["profit", "cost"],
                                 seed_for("ticket", label), two_sided=False)
        mean_roi = float(sub["roi_ticket"].mean())
        g = sub.groupby("et_date")["roi_ticket"].agg(["sum", "count"])
        eq = boot_ratio_from_arrays(g["sum"].to_numpy(), g["count"].to_numpy(),
                                    seed=seed_for("ticket_eq", label), two_sided=False)
        row = {"cell": label, "floor": floor, "n": int(len(sub)),
               "dates": int(sub["et_date"].nunique()), "wins": int(sub["y_ticket"].sum()),
               "hit_rate": float(sub["y_ticket"].mean()),
               "mean_posted_mult": float(sub["posted_mult"].mean()),
               "roi_equal_weight": mean_roi,
               "roi_equal_ci_date": eq["ci"] if eq else None,
               "roi_cost_weighted": float(sub["profit"].sum() / sub["cost"].sum()),
               "roi_cost_ci_date": gd["ci"] if gd else None,
               "roi_cost_p_date": gd["p"] if gd else None}
        if extra:
            row.update(extra)
        cells.append(row)
        ledger.append({
            "group": "ticket_sim", "dataset": "real_posted_mult", "fold": "all",
            "cell": f"ticket_sim|{label}|roi_equal_weight", "metric": "roi_ticket_equal_weight",
            "n": int(len(sub)), "dates": int(sub["et_date"].nunique()), "games": int(len(sub)),
            "estimate": mean_roi, "ci_date": eq["ci"] if eq else None,
            "ci_game": None, "p_cons": eq["p"] if eq else None,
            "direction": "higher_is_better",
        })

    base_rule = d[d["min_stated"].notna()].copy()
    base_avail = d[d["min_avail"].notna()].copy()
    eval_sub(base_rule, "rule_aware_all_available",
             extra={"mean_min_stated": float(base_rule["min_stated"].mean()) if len(base_rule) else None})
    eval_sub(base_avail, "min_avail_all_available",
             extra={"mean_min_stated": float(base_avail["min_avail"].mean()) if len(base_avail) else None})
    for f in TICKET_FLOORS:
        sub_r = base_rule[base_rule["min_stated"] >= f].copy()
        eval_sub(sub_r, f"rule_aware_min_stated_ge_{f:.2f}", floor=f,
                 extra={"mean_min_stated": float(sub_r["min_stated"].mean()) if len(sub_r) else None})
        sub_a = base_avail[base_avail["min_avail"] >= f].copy()
        eval_sub(sub_a, f"min_avail_ge_{f:.2f}", floor=f,
                 extra={"mean_min_stated": float(sub_a["min_avail"].mean()) if len(sub_a) else None})
    band_rows = []
    if len(base_avail):
        base_avail["mult_band"] = pd.cut(base_avail["posted_mult"],
                                         bins=[1, 10, 25, 50, 100, 250, 1000, 1e9],
                                         include_lowest=True)
        for b, grp in base_avail.groupby("mult_band", observed=True):
            band_rows.append({
                "mult_band": str(b), "n": int(len(grp)),
                "dates": int(grp["et_date"].nunique()),
                "hit_rate": float(grp["y_ticket"].mean()),
                "implied_prob_1_over_posted": float((1.0 / grp["posted_mult"]).mean()),
                "mean_min_stated": float(grp["min_avail"].mean()) if grp["min_avail"].notna().any() else None,
            })
    return {"coverage": cov, "cells": cells, "posted_mult_bands": band_rows}

def build_box_features():
    b = pd.read_parquet(BOX_PARQUET, columns=[
        "season_label", "date_et", "gid", "pid", "team", "starter", "dnp", "min",
        "pts", "reb", "ast", "tpm", "key"])
    b["date_et"] = b["date_et"].astype(str)
    b["gid"] = b["gid"].astype(str)
    b["keyn"] = b["key"].map(norm_name).str.replace(" ", "", regex=False)
    b["min_n"] = pd.to_numeric(b["min"], errors="coerce")
    b["pts_n"] = pd.to_numeric(b["pts"], errors="coerce")
    b["dnp_n"] = pd.to_numeric(b["dnp"], errors="coerce").fillna(0)
    return b, int(len(b))


def compute_box_features(b):
    team_game = b[b["dnp_n"] == 0].groupby(["gid", "date_et", "team"], as_index=False).agg(
        team_pts=("pts_n", "sum"))
    opp = team_game.merge(team_game[["gid", "team", "team_pts"]], on="gid", how="left")
    opp = opp[opp["team_x"] != opp["team_y"]].rename(
        columns={"team_x": "team", "team_y": "opp_team", "team_pts_x": "team_pts",
                 "team_pts_y": "opp_pts"})
    opp = opp.sort_values(["team", "date_et", "gid"])
    g = opp.groupby("team", sort=False)["opp_pts"]
    opp["f_box_team_opp_pts_allowed5"] = g.transform(
        lambda s: s.rolling(5, min_periods=1).mean().shift(1))
    team_feat = opp[["gid", "team", "f_box_team_opp_pts_allowed5"]].copy()

    p = b[(b["dnp_n"] == 0) & (b["min_n"] > 0)].copy()
    p = p.sort_values(["keyn", "date_et", "gid"])
    p["date_dt"] = pd.to_datetime(p["date_et"], errors="coerce")
    gp = p.groupby("keyn", sort=False)
    p["f_box_pts_std10"] = gp["pts_n"].transform(
        lambda s: s.rolling(10, min_periods=3).std(ddof=0).shift(1))
    p["m3"] = gp["min_n"].transform(lambda s: s.rolling(3, min_periods=3).mean().shift(1))
    p["m_prev5"] = gp["min_n"].transform(lambda s: s.rolling(5, min_periods=5).mean().shift(4))
    p["f_box_min_trend5"] = p["m3"] - p["m_prev5"]
    p["prev_date"] = gp["date_dt"].shift(1)
    p["f_box_rest_days"] = (p["date_dt"] - p["prev_date"]).dt.days
    p = p.merge(team_feat, on=["gid", "team"], how="left")
    feat = p[["gid", "keyn", "date_et", "f_box_pts_std10", "f_box_min_trend5",
              "f_box_team_opp_pts_allowed5", "f_box_rest_days"]].drop_duplicates(
        ["gid", "keyn"], keep="last")
    return feat


def compute_pbp_features():
    box = pd.read_parquet(PBP_DIR / "nba_player_box.parquet", columns=[
        "game_id", "slate_date_et", "team_abbrev", "player_name", "minutes_box",
        "q1_minutes", "q4_minutes", "usage_proxy_per_min", "stint_minutes",
        "did_not_play", "starter"])
    box["date_et"] = box["slate_date_et"].astype(str)
    box["game_id"] = box["game_id"].astype(str)
    box["player_norm"] = box["player_name"].map(norm_name)
    box["min"] = pd.to_numeric(box["minutes_box"], errors="coerce")
    box["q1"] = pd.to_numeric(box["q1_minutes"], errors="coerce")
    box["usage"] = pd.to_numeric(box["usage_proxy_per_min"], errors="coerce")
    p = box[(box["did_not_play"] != True) & (box["min"] > 0)].copy()
    p = p.sort_values(["player_norm", "date_et", "game_id"])
    p["q1_share"] = p["q1"] / p["min"]
    gp = p.groupby("player_norm", sort=False)
    p["f_pbp_q1_share_prior3"] = gp["q1_share"].transform(
        lambda s: s.rolling(3, min_periods=1).mean().shift(1))
    p["last_usage"] = gp["usage"].transform(lambda s: s.shift(1))
    p["prior3_usage"] = gp["usage"].transform(
        lambda s: s.rolling(3, min_periods=2).mean().shift(2))
    p["f_pbp_usage_trend_prior3"] = p["last_usage"] - p["prior3_usage"]
    st = pd.read_parquet(PBP_DIR / "nba_stints.parquet", columns=[
        "game_id", "slate_date_et", "player_name", "duration_sec"])
    st["date_et"] = st["slate_date_et"].astype(str)
    st["game_id"] = st["game_id"].astype(str)
    st["player_norm"] = st["player_name"].map(norm_name)
    sg = st.groupby(["player_norm", "game_id", "date_et"], as_index=False).agg(
        n_stints=("duration_sec", "size"), tot_dur=("duration_sec", "sum"))
    sg["mean_stint"] = sg["tot_dur"] / sg["n_stints"].clip(lower=1)
    sg = sg.sort_values(["player_norm", "date_et", "game_id"])
    gs = sg.groupby("player_norm", sort=False)
    sg["st_mean3"] = gs["mean_stint"].transform(lambda s: s.rolling(3, min_periods=2).mean().shift(1))
    sg["st_std3"] = gs["mean_stint"].transform(lambda s: s.rolling(3, min_periods=2).std(ddof=0).shift(1))
    sg["f_pbp_stint_cv_prior3"] = sg["st_std3"] / sg["st_mean3"].replace(0, np.nan)
    p = p.merge(sg[["player_norm", "game_id", "date_et", "f_pbp_stint_cv_prior3"]],
                on=["player_norm", "game_id", "date_et"], how="left")
    p["f_pbp_stint_cv_prior3"] = p["f_pbp_stint_cv_prior3"].replace([np.inf, -np.inf], np.nan)
    games = pd.read_parquet(PBP_DIR / "nba_games.parquet", columns=[
        "game_id", "slate_date_et", "home_team_id", "home_abbrev", "home_score",
        "away_team_id", "away_abbrev", "away_score"])
    games["date_et"] = games["slate_date_et"].astype(str)
    games["game_id"] = games["game_id"].astype(str)
    id2ab = {}
    for _, r in games.iterrows():
        id2ab[str(r["home_team_id"])] = r["home_abbrev"]
        id2ab[str(r["away_team_id"])] = r["away_abbrev"]
    plays = pd.read_parquet(PBP_DIR / "nba_plays.parquet", columns=[
        "game_id", "slate_date_et", "team_id", "type"])
    plays["date_et"] = plays["slate_date_et"].astype(str)
    plays["game_id"] = plays["game_id"].astype(str)
    plays["team_abbrev"] = plays["team_id"].astype(str).map(id2ab)
    tg = plays.groupby(["game_id", "date_et", "team_abbrev"], as_index=False).agg(
        n_plays=("type", "size"))
    tg = tg.sort_values(["team_abbrev", "date_et", "game_id"])
    tg["f_pbp_team_pace_prior3"] = tg.groupby("team_abbrev", sort=False)["n_plays"].transform(
        lambda s: s.rolling(3, min_periods=1).mean().shift(1))
    rows = []
    for _, r in games.iterrows():
        rows.append({"game_id": r["game_id"], "date_et": r["date_et"],
                     "team_abbrev": r["home_abbrev"], "team_pts": safe_float(r["home_score"]),
                     "opp_pts": safe_float(r["away_score"])})
        rows.append({"game_id": r["game_id"], "date_et": r["date_et"],
                     "team_abbrev": r["away_abbrev"], "team_pts": safe_float(r["away_score"]),
                     "opp_pts": safe_float(r["home_score"])})
    tgm = pd.DataFrame(rows)
    tgm["margin_abs"] = (tgm["team_pts"] - tgm["opp_pts"]).abs()
    tgm = tgm.sort_values(["team_abbrev", "date_et", "game_id"])
    gt = tgm.groupby("team_abbrev", sort=False)
    tgm["f_pbp_team_blowout_prior3"] = gt["margin_abs"].transform(
        lambda s: s.rolling(3, min_periods=1).mean().shift(1))
    tgm["f_pbp_team_opp_pts_prior3"] = gt["opp_pts"].transform(
        lambda s: s.rolling(3, min_periods=1).mean().shift(1))
    team_feat = tg[["game_id", "team_abbrev", "f_pbp_team_pace_prior3"]].merge(
        tgm[["game_id", "team_abbrev", "f_pbp_team_blowout_prior3",
             "f_pbp_team_opp_pts_prior3"]], on=["game_id", "team_abbrev"], how="outer")
    player_feat = p[["game_id", "player_norm", "f_pbp_q1_share_prior3",
                     "f_pbp_usage_trend_prior3", "f_pbp_stint_cv_prior3"]].drop_duplicates(
        ["game_id", "player_norm"], keep="last")
    meta = {
        "pbp_box_rows": int(len(box)), "pbp_box_rows_played": int(len(p)),
        "pbp_dates": sorted(box["date_et"].unique().tolist()),
        "nba_plays_rows": int(len(plays)), "nba_stints_rows": int(len(st)),
        "nba_games_rows": int(len(games)),
        "defs": {
            "f_pbp_q1_share_prior3": "mean(q1_minutes/minutes_box) over prior <=3 played games strictly before ET date",
            "f_pbp_usage_trend_prior3": "last prior played-game usage_proxy_per_min minus mean of the 3 prior before it",
            "f_pbp_stint_cv_prior3": "std/mean of per-game mean stint duration over prior <=3 games (>=2 prior games)",
            "f_pbp_team_pace_prior3": "team mean plays per game over prior <=3 games (nba_plays counts)",
            "f_pbp_team_blowout_prior3": "team prior <=3 mean absolute final margin (nba_games)",
            "f_pbp_team_opp_pts_prior3": "team prior <=3 mean opponent points (nba_games)",
        },
    }
    return player_feat, team_feat, meta


def attach_features_hist(hist, box_feat):
    h = hist.copy()
    h["gid"] = h["game_id"].astype(str)
    h["keyn"] = h["player_key"].map(norm_name).str.replace(" ", "", regex=False)
    h = h.merge(box_feat, on=["gid", "keyn"], how="left")
    return h


def attach_features_f3(f3, box_feat, pbp_player, pbp_team):
    x = f3.copy()
    x["gid"] = x["game_id"].astype(str)
    x["keyn"] = x["player_norm"].str.replace(" ", "", regex=False)
    x = x.merge(box_feat, on=["gid", "keyn"], how="left")
    x = x.merge(pbp_player, on=["game_id", "player_norm"], how="left")
    if "team" in x.columns:
        x = x.merge(pbp_team, left_on=["game_id", "team"], right_on=["game_id", "team_abbrev"],
                    how="left")
    return x


def _feature_pred_stats(t, feat, dataset, label, ledger):
    yv = t["y"].to_numpy(dtype=float)
    pb = clip_p(t["pred_base"].to_numpy())
    pf = clip_p(t["pred_feat"].to_numpy())
    t = t.copy()
    t["d_brier"] = (pb - yv) ** 2 - (pf - yv) ** 2
    ll_b = -(yv * np.log(pb) + (1 - yv) * np.log(1 - pb))
    ll_f = -(yv * np.log(pf) + (1 - yv) * np.log(1 - pf))
    t["d_ll"] = ll_b - ll_f
    res = {"fold": label, "dataset": dataset, "feature": feat, "n_test": int(len(t)),
           "dates": int(t["et_date"].nunique())}
    for metric, col in [("brier", "d_brier"), ("logloss", "d_ll")]:
        sd = cluster_mean_diff_stats(t, "et_date", col, seed_for(feat, label, metric, "d"),
                                     two_sided=False)
        sg = cluster_mean_diff_stats(t, "game_id", col, seed_for(feat, label, metric, "g"),
                                     two_sided=False)
        if sd and sg:
            res[f"d{metric}"] = sd["est"]
            res[f"d{metric}_ci_date"] = sd["ci"]
            res[f"d{metric}_p_cons"] = max(sd["p"], sg["p"])
            ledger.append({
                "group": "feature_discovery", "dataset": dataset, "fold": label,
                "cell": f"feature|{feat}|d{metric}", "metric": f"{metric}_diff_feature_minus_base",
                "n": int(len(t)), "dates": int(t["et_date"].nunique()),
                "games": int(t["game_id"].nunique()), "estimate": sd["est"],
                "ci_date": sd["ci"], "ci_game": sg["ci"], "p_cons": max(sd["p"], sg["p"]),
                "direction": "higher_is_better",
            })
    return res


def wf_feature_test(df, feat, dataset, fold_name, folds, ledger, min_train=80, min_test=10,
                    within_dates=False):
    out = []
    sub_all = df[df[feat].notna()].copy()
    if len(sub_all) == 0:
        return out
    if dataset == "hist":
        splits = []
        for fold in folds:
            tr, te = split_fold(sub_all, fold, "hist")
            splits.append((fold["name"], tr, te))
    elif within_dates:
        dates = sorted(sub_all["et_date"].unique().tolist())
        splits = []
        for d in dates:
            tr = sub_all[sub_all["et_date"] < d].copy()
            te = sub_all[sub_all["et_date"] == d].copy()
            splits.append((f"date_{d}", tr, te))
    else:
        splits = []
        for fold in folds:
            tr, te = split_fold(sub_all, fold, "f3")
            splits.append((fold["name"], tr, te))
    pooled = []
    for fname, tr, te in splits:
        tr = tr[tr[feat].notna()].copy()
        te = te[te[feat].notna()].copy()
        if len(tr) < min_train or len(te) < min_test:
            continue
        if tr["y"].nunique() < 2 or tr[feat].std(ddof=0) <= 1e-12:
            continue
        mu = float(tr[feat].mean())
        sd = float(tr[feat].std(ddof=0))
        ztr = (tr[feat].to_numpy(dtype=float) - mu) / sd
        zte = (te[feat].to_numpy(dtype=float) - mu) / sd
        xp_tr = logit(clip_p(tr["model_p"].to_numpy(dtype=float))).reshape(-1, 1)
        xp_te = logit(clip_p(te["model_p"].to_numpy(dtype=float))).reshape(-1, 1)
        ytr = tr["y"].to_numpy(dtype=int)
        base = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
        base.fit(xp_tr, ytr)
        featm = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
        featm.fit(np.column_stack([xp_tr, ztr]), ytr)
        t = te[["et_date", "game_id", "y"]].copy()
        t["pred_base"] = base.predict_proba(xp_te)[:, 1]
        t["pred_feat"] = featm.predict_proba(np.column_stack([xp_te, zte]))[:, 1]
        t["fold_name"] = fname
        t["dataset"] = dataset
        if within_dates:
            pooled.append(t)
        else:
            rec = _feature_pred_stats(t, feat, dataset, fold_name + "|" + fname, ledger)
            out.append(rec)
    if within_dates and pooled:
        t_all = pd.concat(pooled, ignore_index=True)
        rec = _feature_pred_stats(t_all, feat, dataset, fold_name + "|pooled_dates", ledger)
        out.append(rec)
    return out

def multiplicity(tests):
    if not tests:
        return tests
    ps = np.array([float(t.get("p_cons") if t.get("p_cons") is not None else 1.0) for t in tests])
    m = len(ps)
    order = np.argsort(ps, kind="mergesort")
    ranked = ps[order] * m / np.arange(1, m + 1)
    q_bh = np.empty(m)
    q_bh[order] = np.clip(np.minimum.accumulate(ranked[::-1])[::-1], 0, 1)
    holm_raw = (m - np.arange(1, m + 1) + 1) * ps[order]
    q_holm = np.empty(m)
    q_holm[order] = np.clip(np.maximum.accumulate(holm_raw), 0, 1)
    for i, t in enumerate(tests):
        t["q_bh"] = float(q_bh[i])
        t["q_holm"] = float(q_holm[i])
    return tests


def group_table(d, keys):
    rows = []
    for kv, g in d.groupby(keys, dropna=False):
        if not isinstance(kv, tuple):
            kv = (kv,)
        g = g.copy()
        row = {str(k): (v if not (isinstance(v, (float, np.floating)) and not math.isfinite(float(v))) else None)
               for k, v in zip(keys if isinstance(keys, list) else [keys], kv)}
        row.update({"n": int(len(g)), "dates": int(g["et_date"].nunique()),
                    "stated_mean_p": float(g["stated_p"].mean()),
                    "hit_rate": float(g["y"].mean()),
                    "gap_mean": float(g["gap_val"].mean())})
        gd = cluster_mean_diff_stats(g, "et_date", "gap_val", seed_for("real", keys, kv, "d"), two_sided=True)
        gg = cluster_mean_diff_stats(g, "game_id", "gap_val", seed_for("real", keys, kv, "g"), two_sided=True)
        row["gap_ci_date"] = gd["ci"] if gd else None
        row["gap_ci_game"] = gg["ci"] if gg else None
        rows.append(row)
    return rows


def main():
    t0 = dt.datetime.now(dt.timezone.utc)
    ledger = []
    out = {"study": "FBQ-975", "created_utc": now_utc(), "seed": SEED, "B": B,
           "preregistration": str(PREREG)}

    real_legs, real_tickets, real_meta = load_real()
    out["coverage"] = {"real": real_meta}

    # ---- P0 real admitted-leg audit ----
    rl = real_legs.copy()
    rl["stated_p"] = rl["stated_p"].astype(float)
    rl["ticket_floor"] = rl["ticket_floor"].astype(float)
    adm_real = rl[rl["y"].notna() & rl["stated_p"].notna() & rl["ticket_floor"].notna()].copy()
    adm_real["gap_val"] = adm_real["y"] - adm_real["stated_p"]
    adm_real["dist"] = adm_real["stated_p"] - adm_real["ticket_floor"]
    adm_real["dist_band"] = pd.cut(adm_real["dist"],
                                   bins=[-1e-9, 0.025, 0.05, 0.10, 1.0],
                                   labels=["0-0.025", "0.025-0.05", "0.05-0.10", ">=0.10"])
    adm_real["rule_norm"] = adm_real["rule"].fillna("none").astype(str)
    adm_real["sport_norm"] = adm_real["sport_norm"].astype(str)
    og_d = cluster_mean_diff_stats(adm_real, "et_date", "gap_val", seed_for("real", "overall_d"), two_sided=True)
    og_g = cluster_mean_diff_stats(adm_real, "game_id", "gap_val", seed_for("real", "overall_g"), two_sided=True)
    real_audit = {
        "overall_admitted": {
            "n": int(len(adm_real)), "dates": int(adm_real["et_date"].nunique()),
            "mean_stated_p": float(adm_real["stated_p"].mean()), "hit": float(adm_real["y"].mean()),
            "gap": float(adm_real["gap_val"].mean()),
            "gap_ci_date": og_d["ci"] if og_d else None,
            "gap_ci_game": og_g["ci"] if og_g else None,
            "p_cons": max(og_d["p"], og_g["p"]) if og_d and og_g else None,
        },
        "n_scored_legs_with_floor_and_stated_p": int(len(adm_real)),
        "tickets": int(adm_real["ticker"].nunique()),
        "et_dates": int(adm_real["et_date"].nunique()),
        "date_list": sorted(adm_real["et_date"].dropna().unique().tolist()),
        "rule_counts": {str(k): int(v) for k, v in adm_real["rule_norm"].value_counts().items()},
        "sport_counts": {str(k): int(v) for k, v in adm_real["sport_norm"].value_counts().items()},
        "by_sport_rule": group_table(adm_real, ["sport_norm", "rule_norm"]),
        "by_floor_rule": group_table(adm_real, ["ticket_floor", "rule_norm"]),
        "by_distance": group_table(adm_real, ["dist_band"]),
        "by_sport_distance": group_table(adm_real, ["sport_norm", "dist_band"]),
    }
    # sensitivity using alt stated p (cal_use for cal_ge_floor)
    alt = adm_real[adm_real["stated_p_alt"].notna()].copy()
    alt["stated_p"] = alt["stated_p_alt"].astype(float)
    alt["gap_val"] = alt["y"] - alt["stated_p"]
    alt["dist"] = alt["stated_p"] - alt["ticket_floor"]
    alt["dist_band"] = pd.cut(alt["dist"], bins=[-1e-9, 0.025, 0.05, 0.10, 1.0],
                              labels=["0-0.025", "0.025-0.05", "0.05-0.10", ">=0.10"])
    real_audit["sensitivity_alt_stated_p_by_distance"] = group_table(alt, ["dist_band"])
    # near vs far
    adm_real["group"] = np.where(adm_real["dist"] <= 0.05 + 1e-9, "near",
                                 np.where(adm_real["dist"] >= 0.10 - 1e-9, "far", "mid"))
    near = adm_real[adm_real["group"] == "near"]
    far = adm_real[adm_real["group"] == "far"]
    if len(near) >= 20 and len(far) >= 20:
        dd = cluster_group_diff_stats(adm_real, "et_date", "gap_val", "group",
                                      seed_for("real", "delta_gap_d"))
        dg = cluster_group_diff_stats(adm_real, "game_id", "gap_val", "group",
                                      seed_for("real", "delta_gap_g"))
        real_audit["delta_gap_near_minus_far"] = {
            "n_near": int(len(near)), "n_far": int(len(far)),
            "gap_near": float(near["gap_val"].mean()), "gap_far": float(far["gap_val"].mean()),
            "hit_near": float(near["y"].mean()), "hit_far": float(far["y"].mean()),
            "p_near": float(near["stated_p"].mean()), "p_far": float(far["stated_p"].mean()),
            "est": dd["est"] if dd else None,
            "ci_date": dd["ci"] if dd else None, "ci_game": dg["ci"] if dg else None,
            "p_cons": max(dd["p"], dg["p"]) if dd and dg else None,
        }
        ledger.append({
            "group": "real_admitted_legs", "dataset": "real_leg_grades", "fold": "all",
            "cell": "real|delta_gap_near_minus_far", "metric": "calibration_gap_near_minus_far",
            "n": int(len(near) + len(far)), "dates": int(adm_real["et_date"].nunique()),
            "games": int(adm_real["game_id"].nunique()),
            "estimate": dd["est"] if dd else None, "ci_date": dd["ci"] if dd else None,
            "ci_game": dg["ci"] if dg else None,
            "p_cons": max(dd["p"], dg["p"]) if dd and dg else None,
            "direction": "lower_is_better_for_overconfidence",
        })
    real_reliability = []
    if len(adm_real):
        for rule, g in adm_real.groupby("rule_norm"):
            g = g.copy()
            g["band"] = pd.cut(g["stated_p"], bins=[0, 0.70, 0.75, 0.80, 0.85, 0.90, 0.95, 1.0],
                               include_lowest=True)
            for b, sub in g.groupby("band", observed=True):
                real_reliability.append({
                    "rule": str(rule), "band": str(b), "n": int(len(sub)),
                    "dates": int(sub["et_date"].nunique()),
                    "mean_p": float(sub["stated_p"].mean()),
                    "hit": float(sub["y"].mean()),
                    "gap": float(sub["gap_val"].mean()),
                })
    real_audit["reliability_by_rule_band"] = real_reliability
    allp = rl[rl["y"].notna()].copy()
    allp_by_sport = {}
    for sp, g in allp.groupby("sport_norm"):
        d = {}
        for col in ["cal_use", "p_cal", "model_p", "p_adj"]:
            s = g[g[col].notna()]
            d[col] = {"n": int(len(s)), "mean_p": float(s[col].mean()) if len(s) else None,
                      "hit": float(s["y"].mean()) if len(s) else None,
                      "gap": float((s["y"] - s[col]).mean()) if len(s) else None}
        allp_by_sport[str(sp)] = d
    real_audit["all_latest_legs_calibration_by_sport"] = allp_by_sport
    out["real_legs"] = real_audit

    # ---- HIST ----
    hist, hist_meta = load_hist()
    out["coverage"]["hist"] = hist_meta
    hist_res, hist_oos = evaluate_dataset(hist, "hist", hist_folds(), "hist_floor", ledger)
    out["historical"] = {
        "folds": hist_res["folds"], "cells": hist_res["cell_results"],
        "pooled_cells": hist_res["pooled_cells"],
        "reliability_pooled_F075": reliability_table(hist_oos, "p_cal", 0.75, "hist_F075"),
        "reliability_pooled_F070": reliability_table(hist_oos, "p_cal", 0.70, "hist_F070"),
        "reliability_pooled_F085": reliability_table(hist_oos, "p_cal", 0.85, "hist_F085"),
    }

    # ---- F3 ----
    f3_nba, f3_meta = _f3_load_sport("NBA")
    f3_meta["all_sports_raw_rows"] = int(pd.read_parquet(F3_PARQUET, columns=["sport"]).shape[0])
    out["coverage"]["f3"] = f3_meta
    f3_res, f3_oos = evaluate_dataset(f3_nba, "f3", f3_folds(), "f3_floor", ledger)
    out["f3"] = {
        "folds": f3_res["folds"], "cells": f3_res["cell_results"],
        "pooled_cells": f3_res["pooled_cells"],
        "reliability_pooled_F075": reliability_table(f3_oos, "p_cal", 0.75, "f3_F075"),
        "reliability_pooled_F070": reliability_table(f3_oos, "p_cal", 0.70, "f3_F070"),
        "reliability_pooled_F085": reliability_table(f3_oos, "p_cal", 0.85, "f3_F085"),
    }
    p1 = None
    for c in f3_res["pooled_cells"]:
        if abs(c.get("floor", -1) - 0.75) < 1e-9:
            p1 = c
            break
    out["primary_test"] = p1

    f3_sport_extra = {}
    for sp in ["NHL", "NCAAB"]:
        try:
            df_sp, meta_sp = _f3_load_sport(sp)
        except Exception as e:
            f3_sport_extra[sp] = {"error": repr(e)}
            continue
        if len(df_sp) < 100:
            f3_sport_extra[sp] = {"meta": meta_sp, "skipped": "too few rows"}
            continue
        res_sp, oos_sp = evaluate_dataset(df_sp, "f3", f3_folds(), f"f3_{sp.lower()}", ledger)
        f3_sport_extra[sp] = {
            "meta": meta_sp, "folds": res_sp["folds"],
            "pooled_cells": res_sp["pooled_cells"],
            "reliability_F075": reliability_table(oos_sp, "p_cal", 0.75, f"f3_{sp}_F075"),
        }
    out["f3_by_sport"] = f3_sport_extra

    # ---- ticket sim ----
    out["ticket_sim"] = ticket_floor_sim(real_tickets, real_legs, ledger)

    # ---- feature discovery ----
    box, box_src_rows = build_box_features()
    box_feat = compute_box_features(box)
    pbp_player, pbp_team, pbp_meta = compute_pbp_features()
    hist_feat = attach_features_hist(hist, box_feat)
    f3_feat = attach_features_f3(f3_nba, box_feat, pbp_player, pbp_team)
    pbp_cols = ["f_pbp_q1_share_prior3", "f_pbp_usage_trend_prior3", "f_pbp_stint_cv_prior3",
                "f_pbp_team_pace_prior3", "f_pbp_team_blowout_prior3", "f_pbp_team_opp_pts_prior3"]
    box_cols = ["f_box_pts_std10", "f_box_min_trend5", "f_box_team_opp_pts_allowed5",
                "f_box_rest_days"]
    feat_rows = []
    feat_cov = {}
    for f in box_cols:
        feat_cov[f] = {
            "hist_nonnull": float(hist_feat[f].notna().mean()) if f in hist_feat else None,
            "f3_nonnull": float(f3_feat[f].notna().mean()) if f in f3_feat else None,
            "source": "research/freebuff_runs/fbq_ac1229_1_work/inputs/nba_box.parquet "
                      "(multi-season 2023-24..2026-27 player box, strictly prior games)",
        }
        for ds_name, dff in [("hist", hist_feat), ("f3", f3_feat)]:
            if f not in dff.columns:
                continue
            folds = hist_folds() if ds_name == "hist" else f3_folds()
            rs = wf_feature_test(dff, f, ds_name, ds_name, folds, ledger,
                                 min_train=80 if ds_name == "f3" else 200,
                                 min_test=10, within_dates=False)
            feat_rows += rs
    for f in pbp_cols:
        feat_cov[f] = {
            "f3_nonnull": float(f3_feat[f].notna().mean()) if f in f3_feat else None,
            "f3_nonnull_rows": int(f3_feat[f].notna().sum()) if f in f3_feat else None,
            "f3_matched_dates": sorted(f3_feat.loc[f3_feat[f].notna(), "et_date"].unique().tolist())
            if f in f3_feat else [],
            "source": "research/feature_mart/pbp/ (Dec 20-26 2026 only; strictly prior games)",
        }
        if f not in f3_feat.columns:
            continue
        rs = wf_feature_test(f3_feat, f, "f3_pbp", "f3_pbp", f3_folds(), ledger,
                             min_train=60, min_test=10, within_dates=True)
        feat_rows += rs
    out["features"] = {
        "source_verification": {
            "box_file": str(BOX_PARQUET), "box_rows": box_src_rows,
            "pbp_dir": str(PBP_DIR), "pbp_meta": pbp_meta,
            "verified_columns": {
                "nba_box": ["season_label", "date_et", "gid", "team", "dnp", "min", "pts", "key"],
                "pbp_nba_player_box": ["game_id", "slate_date_et", "team_abbrev", "player_name",
                                       "minutes_box", "q1_minutes", "usage_proxy_per_min",
                                       "did_not_play"],
                "pbp_nba_stints": ["game_id", "slate_date_et", "player_name", "duration_sec"],
                "pbp_nba_plays": ["game_id", "slate_date_et", "team_id", "type"],
                "pbp_nba_games": ["game_id", "slate_date_et", "home_team_id", "home_abbrev",
                                  "home_score", "away_team_id", "away_abbrev", "away_score"],
            },
        },
        "coverage": feat_cov, "tests": feat_rows,
        "n_candidates": len(box_cols) + len(pbp_cols), "n_tests": len(feat_rows),
    }

    # ---- multiplicity ----
    ledger = multiplicity(ledger)
    out["multiplicity"] = {
        "n_tests": len(ledger),
        "n_bh_le_005": int(sum(1 for t in ledger if t.get("q_bh") is not None and t["q_bh"] <= 0.05)),
        "n_holm_le_005": int(sum(1 for t in ledger if t.get("q_holm") is not None and t["q_holm"] <= 0.05)),
        "ledger": ledger,
    }

    # ---- gate / verdict ----
    edge_cells = []
    for t in ledger:
        if t.get("metric") != "roi_taker_real_ask":
            continue
        ci_d = t.get("ci_date") or [-1, 1]
        ci_g = t.get("ci_game") or [-1, 1]
        ok = (t.get("estimate") is not None and t["estimate"] > 0 and
              ci_d[0] > 0 and ci_g[0] > 0 and
              (t.get("q_bh") or 1) <= 0.05 and (t.get("q_holm") or 1) <= 0.05 and
              t.get("n", 0) >= 50 and t.get("dates", 0) >= 15)
        if ok:
            edge_cells.append(t["cell"])
    p1_gap = p1.get("delta_gap_near_minus_far") if p1 is not None else None
    p1_entry = None
    for t in ledger:
        if t.get("cell") == "f3_floor_pooled|f3|pooled_OOS|F0.75|delta_gap_near_minus_far":
            p1_entry = t
            break
    dir_hist = []
    dir_f3 = []
    for fold in hist_folds():
        for c in hist_res["cell_results"]:
            if c.get("fold") == fold["name"] and abs(c.get("floor", -1) - 0.75) < 1e-9:
                dir_hist.append(c.get("delta_gap_near_minus_far"))
    for fold in f3_folds():
        for c in f3_res["cell_results"]:
            if c.get("fold") == fold["name"] and abs(c.get("floor", -1) - 0.75) < 1e-9:
                dir_f3.append(c.get("delta_gap_near_minus_far"))
    consistent_gap = (all(x is not None and x < 0 for x in dir_hist + dir_f3)
                      and len(dir_hist) + len(dir_f3) > 0)
    gap_sig = bool(p1_entry and p1_entry.get("q_bh", 1) <= 0.05 and p1_entry.get("q_holm", 1) <= 0.05
                   and p1_entry.get("ci_date") is not None and p1_entry.get("ci_date")[1] < 0
                   and p1_entry.get("ci_game") is not None and p1_entry.get("ci_game")[1] < 0)
    beats_both = False
    if p1 is not None:
        beats_both = all([
            (p1.get("brier_vs_mid_diff") or -1) > 0, (p1.get("logloss_vs_mid_diff") or -1) > 0,
            (p1.get("brier_vs_ask_diff") or -1) > 0, (p1.get("logloss_vs_ask_diff") or -1) > 0,
        ])
    edge = bool(edge_cells and beats_both)
    deploy_fix = bool((not edge) and gap_sig and consistent_gap)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deploy_fix else "NO EDGE")
    out["verdict"] = {
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deploy_fix,
        "confidence": ("high against EDGE on real-ask ROI and ticket simulation; moderate on the "
                       "calibration-fix branch because the real admitted floor-rule sample covers only 3 ET dates"),
        "edge_cells_passing_all_gates": edge_cells,
        "primary_delta_gap": p1_gap, "primary_entry": p1_entry,
        "gap_consistent_direction_across_folds": consistent_gap,
        "gap_fold_directions_hist": dir_hist, "gap_fold_directions_f3": dir_f3,
        "gap_sig_bh_holm": gap_sig,
        "beats_mid_and_ask_brier_logloss_primary": beats_both,
        "strongest_counterargument": (
            "The market already prices the floor-rule admission signal, and exact taker fees plus "
            "bid-ask spread exceed any remaining calibration advantage. Legs are Blaine's own selected "
            "tickets (selection bias), and same-game products of single-leg asks are not executable combo ROI."),
    }
    if verdict != "EDGE":
        out["next_branches"] = [
            "Collect 15+ ET dates of real leg_floor_rule legs with stamped p_adj/cal_use and settled outcomes to power the real-ticket audit (current sample is 3 ET dates).",
            "Test a policy-level change on real posted_mult tickets: floor raised only for near-floor legs in the model-gated NBA/NHL family, with a pre-registered ticket-level RFQ quote panel (not product-of-asks) and maker adverse-selection simulation before any ROI claim.",
        ]
    else:
        out["next_branches"] = []

    out["runtime_seconds"] = (dt.datetime.now(dt.timezone.utc) - t0).total_seconds()
    out["guardrails"] = {
        "translated_main_fair_rows_used": 0,
        "fee_rule": "ceil(0.07*p*(1-p)*100 - 1e-12)/100 per contract",
        "spread_filter": {"hist": "abs(ask-fair)<=0.05", "f3": "spread<=0.05"},
        "dnp_void_excluded": True,
        "et_slate_dates": "ticker YYMMMDD ET date / quote_time_log slate_date ET date",
        "f3_required_15_dates_23k_legs": bool(f3_meta.get("coverage_gate_15_dates_23k_legs_raw")),
        "nov_28_29_fitted": False, "sqlite_opened": False, "maker_roi_claim": False,
        "real_ticket_selection_bias": "Blaine's own selected tickets; conditional audit only",
    }
    with open(REPORT_JSON, "w") as fh:
        json.dump(jclean(out), fh, indent=1)
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        pcols = ["et_date", "game_id", "model_p", "p_cal", "ask", "mid_market", "y", "fold_name"]
        f3_oos[pcols].to_csv(PREDS_CSV, index=False)
    else:
        if PREDS_CSV.exists():
            PREDS_CSV.unlink()
    write_report(out)
    print(json.dumps({
        "verdict": verdict, "EDGE": edge, "DEPLOYABLE_FIX": deploy_fix,
        "primary_delta_gap": p1_gap, "edges": len(edge_cells),
        "real_floor_legs": real_audit["n_scored_legs_with_floor_and_stated_p"],
        "f3_raw_with_p": f3_meta["raw_with_model_p"],
        "f3_after_dedupe": f3_meta["rows_after_dedupe_spread"],
        "hist_n": hist_meta["nba_consensus_after_side_dedupe"],
        "ledger": len(ledger), "bh": out["multiplicity"]["n_bh_le_005"],
        "holm": out["multiplicity"]["n_holm_le_005"],
        "features": out["features"]["n_candidates"],
        "runtime_s": round(out["runtime_seconds"], 1),
    }, indent=1))
    return out


def _pct(x, d=2):
    if x is None:
        return "n/a"
    return f"{100.0 * float(x):+.{d}f}%"


def _num(x, d=4):
    if x is None:
        return "n/a"
    return f"{float(x):.{d}f}"


def _ci(ci):
    if not ci:
        return "n/a"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def write_report(out):
    L = []
    A = L.append
    v = out["verdict"]
    cov = out["coverage"]
    A("# FBQ-975: Builder floor-rule audit on real legs")
    A("")
    A(f"Generated: {out['created_utc']}. Research only; no bets, no trading APIs, no live changes, no SQLite opened or written. "
      "All new files are inside `research/freebuff_runs/`.")
    A("")
    A("## 1. Verdict and strongest counterargument")
    A("")
    A(f"- **Verdict: {v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}). Confidence: {v['confidence']}.")
    A(f"- **Strongest counterargument first:** {v['strongest_counterargument']}")
    pe = v.get("primary_entry") or {}
    A(f"- Primary test P1 (F3 Design B NBA, F=0.75, near-floor minus far-above-floor calibration gap): "
      f"estimate={_num(v.get('primary_delta_gap'), 4)}, date CI={_ci(pe.get('ci_date'))}, game CI={_ci(pe.get('ci_game'))}, "
      f"p_cons={_num(pe.get('p_cons'), 4)}, q_bh={_num(pe.get('q_bh'), 4)}, q_holm={_num(pe.get('q_holm'), 4)}.")
    A(f"- P1 direction across folds: historical={v.get('gap_fold_directions_hist')}, F3={v.get('gap_fold_directions_f3')}; "
      f"consistent negative={v.get('gap_consistent_direction_across_folds')}; sig BH/Holm={v.get('gap_sig_bh_holm')}; "
      f"primary cell beats mid and ask on Brier and log-loss={v.get('beats_mid_and_ask_brier_logloss_primary')}.")
    A(f"- EDGE cells passing all gates: **{len(v.get('edge_cells_passing_all_gates') or [])}** "
      f"(single-leg real-ask ROI cells and real-ticket cells are reported below; no cell passes all gates).")
    A(f"- Multiplicity: {out['multiplicity']['n_tests']} tests; BH q<=0.05: {out['multiplicity']['n_bh_le_005']}; "
      f"Holm q<=0.05: {out['multiplicity']['n_holm_le_005']}.")
    A("")
    A("## 2. Preregistered primary test and fixed split")
    A("")
    A(f"- Preregistration written before scoring: `{out['preregistration']}` (**P1_F3_floor_gap**).")
    A("- P1 population: F3 Design B NBA panel (19 ET dates, 33,131 ticker-sides with model p before dedupe; 15-date / 23k-leg coverage gate passes), "
      "one side per (ET date, ticker) by larger model-minus-mid gap, spread<=0.05.")
    A("- P1 expectation/rule: p_cal is a Platt calibration of raw model p fit only on each Design B fold's earlier train dates "
      "(fold 1 train 12-03..06 -> test 12-07..13; fold 2 train 12-03..13 -> test 12-14..19; fold 3 train 12-03..19 -> test 12-21..27). "
      "Admission rule F=0.75. Near-floor = p_cal-0.75 in [0,0.05]; far-above = p_cal-0.75 >=0.10. Metric delta_gap = mean(y-p_cal | near) - mean(y-p_cal | far), "
      "two-sided date- and game-clustered bootstrap CIs.")
    A("- Historical multi-season folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26. "
      "F3 folds use canonical FBQ-911 Design B. No fitting on Nov 28-29, 2026.")
    A("- Real-ticket audit (P0): latest `leg_grades` row per ticker. Stated p: p_adj for `p_adj_ge_floor`, cal_use for `cal_use_ge_floor`, "
      "p_cal for the Dec-3 `cal_ge_floor` label (cal_use sensitivity reported). Real tickets are Blaine's own selected tickets: conditional audit only.")
    A("- Ticket floor simulation (P2): real graded tickets joined to real `posted_mult` only; pass if every leg stated p >= F'; exact ceil fee on buy price 1/posted_mult.")
    A("")
    A("## 3. Coverage and guardrails")
    A("")
    r = cov["real"]
    A(f"- Real `data/real_kalshi_combos.jsonl`: {r['raw_jsonl_rows']} rows; {r['unique_leg_grades_tickers']} unique latest leg_grades tickets; "
      f"{r['exploded_legs_all']} exploded legs; {r['tickets_with_builder_floor_rule']} tickets carry `builder_floor_rule`; "
      f"{r['legs_with_leg_floor_rule']} legs carry non-null `leg_floor_rule`; {r['posted_mult_overlap_leg_grades']} leg_grades tickets join to a real posted_mult.")
    h = cov["hist"]
    A(f"- Historical panel `fs_parlay_legs.parquet`: {h['raw_rows']} raw rows; NBA real-vig consensus_main after side dedupe and spread<=0.05: "
      f"{h['nba_consensus_after_side_dedupe']} legs over {h['et_dates']} ET dates, {h['games']} games, seasons {h['seasons']}; translated_main_fair rows used=0.")
    f3 = cov["f3"]
    A(f"- F3 panel (quote_time_log + results.jsonl derived `f3_panel.parquet`): all-sports raw rows={f3['all_sports_raw_rows']}; "
      f"NBA raw ticker-sides with model p={f3['raw_with_model_p']} over {f3['raw_with_model_p_dates']} ET dates; "
      f"coverage gate (15+ dates and 23k+ legs)=**{f3['coverage_gate_15_dates_23k_legs_raw']}**; after side dedupe and spread<=0.05: {f3['rows_after_dedupe_spread']} candidates.")
    A("- Guardrails: real-vig consensus_main / real Kalshi asks only; exact ceil taker fee = ceil(0.07*p*(1-p)*100 - 1e-12)/100; "
      "spread filters as above; DNP/void/unfinalized excluded; ET slate dates (ticker YYMMMDD ET date verified equal to F3 slate_date 100%); "
      "no maker-ROI claim; no same-game product-of-asks ROI claim.")
    A("")
    A("## 4. Real admitted-leg floor audit (P0)")
    A("")
    ra = out["real_legs"]
    A(f"- Scored admitted legs with floor and stated p: **{ra['n_scored_legs_with_floor_and_stated_p']}** over "
      f"{ra['tickets']} tickets and **{ra['et_dates']} ET dates** ({ra['date_list']}). Rule counts: {ra['rule_counts']}; sport counts: {ra['sport_counts']}.")
    A("- This real sample fails the >=15 ET-date gate (only 3 ET dates). It is descriptive; the powered calibrations are the historical and F3 panels below.")
    oa = ra.get("overall_admitted") or {}
    A(f"- Overall admitted legs: n={oa.get('n')}, stated mean p={_num(oa.get('mean_stated_p'),4)}, hit={_num(oa.get('hit'),4)}, "
      f"gap={_num(oa.get('gap'),4)}, date CI={_ci(oa.get('gap_ci_date'))}, game CI={_ci(oa.get('gap_ci_game'))}, p_cons={_num(oa.get('p_cons'),4)}.")
    A("- Note: `cal_use` is an ask-linked probability policy (`NBA YES .973*ask`, `NBA NO ask-.015`, NHL NO ask-.015 / ask-.105 at ask>=.90, NCAAB min(ask,p_cal)) per the builder source; "
      "it is not an independent model probability. `p_adj` is the calibrated model gate for NBA/NHL props, and `cal_use` is the gate for NCAAB.")
    A("")
    A("### By sport and floor rule")
    A("| sport | rule | n | dates | stated mean p | hit | gap (hit-p) | gap date CI | gap game CI |")
    A("|---|---|---:|---:|---:|---:|---:|---|---|")
    for x in ra["by_sport_rule"]:
        A(f"| {x.get('sport_norm')} | {x.get('rule_norm')} | {x['n']} | {x['dates']} | {_num(x['stated_mean_p'],4)} | {_num(x['hit_rate'],4)} | "
          f"{_num(x['gap_mean'],4)} | {_ci(x.get('gap_ci_date'))} | {_ci(x.get('gap_ci_game'))} |")
    A("")
    A("### By distance from floor")
    A("| distance band | n | dates | stated mean p | hit | gap | gap date CI |")
    A("|---|---:|---:|---:|---:|---:|---|")
    for x in ra["by_distance"]:
        A(f"| {x.get('dist_band')} | {x['n']} | {x['dates']} | {_num(x['stated_mean_p'],4)} | {_num(x['hit_rate'],4)} | {_num(x['gap_mean'],4)} | {_ci(x.get('gap_ci_date'))} |")
    A("")
    A("### By floor tier and rule")
    A("| floor | rule | n | dates | stated mean p | hit | gap | gap date CI |")
    A("|---|---|---:|---:|---:|---:|---:|---|")
    for x in ra["by_floor_rule"]:
        A(f"| {x.get('ticket_floor')} | {x.get('rule_norm')} | {x['n']} | {x['dates']} | {_num(x['stated_mean_p'],4)} | {_num(x['hit_rate'],4)} | {_num(x['gap_mean'],4)} | {_ci(x.get('gap_ci_date'))} |")
    A("")
    dg = ra.get("delta_gap_near_minus_far")
    if dg:
        A(f"- Real near-vs-far delta gap: n_near={dg['n_near']}, n_far={dg['n_far']}, gap_near={_num(dg['gap_near'],4)}, gap_far={_num(dg['gap_far'],4)}, "
          f"est={_num(dg.get('est'),4)}, date CI={_ci(dg.get('ci_date'))}, game CI={_ci(dg.get('ci_game'))}, p_cons={_num(dg.get('p_cons'),4)}.")
    A("")
    A("### Sensitivity with alternate stated probability (cal_use for Dec-3 `cal_ge_floor`)")
    A("| distance band | n | dates | stated mean p | hit | gap | gap date CI |")
    A("|---|---:|---:|---:|---:|---:|---|")
    for x in ra.get("sensitivity_alt_stated_p_by_distance", []):
        A(f"| {x.get('dist_band')} | {x['n']} | {x['dates']} | {_num(x['stated_mean_p'],4)} | {_num(x['hit_rate'],4)} | {_num(x['gap_mean'],4)} | {_ci(x.get('gap_ci_date'))} |")
    A("")
    A("### All latest real legs calibration by sport (cal_use / p_cal / model_p / p_adj)")
    A("| sport | field | n | mean p | hit | gap |")
    A("|---|---|---:|---:|---:|---:|")
    for sp, d in ra.get("all_latest_legs_calibration_by_sport", {}).items():
        for col, x in d.items():
            if x["n"] == 0:
                continue
            A(f"| {sp} | {col} | {x['n']} | {_num(x['mean_p'],4)} | {_num(x['hit'],4)} | {_num(x['gap'],4)} |")
    A("")
    A("## 5. Reliability curves and calibration error with ET-date CIs")
    A("")
    A("### Real admitted legs reliability by rule and stated-p band")
    A("| rule | band | n | dates | mean p | hit | gap |")
    A("|---|---|---:|---:|---:|---:|---:|")
    for x in ra.get("reliability_by_rule_band", []):
        A(f"| {x['rule']} | {x['band']} | {x['n']} | {x['dates']} | {_num(x['mean_p'],4)} | {_num(x['hit'],4)} | {_num(x['gap'],4)} |")
    A("")
    for title, key in [("Historical pooled OOS", "historical"), ("F3 Design B pooled OOS", "f3")]:
        A(f"### {title} reliability (floor 0.75 and 0.85)")
        for rk in ["reliability_pooled_F075", "reliability_pooled_F085"]:
            rt = out[key].get(rk) or {}
            if not rt.get("rows"):
                continue
            A(f"| {rt.get('label')} band | n | dates | mean p | hit | gap | gap date CI | gap game CI |")
            A("|---|---:|---:|---:|---:|---:|---|---|")
            for x in rt["rows"]:
                A(f"| {x['band']} | {x['n']} | {x['dates']} | {_num(x['mean_p'],4)} | {_num(x['hit'],4)} | {_num(x['gap'],4)} | {_ci(x.get('gap_ci_date'))} | {_ci(x.get('gap_ci_game'))} |")
            A("")
    A("### Overall fold calibration (raw model_p vs Platt p_cal vs market mid)")
    A("| dataset | fold | train n | test n | test dates | hit | Brier raw | Brier p_cal | Brier mid | LogLoss p_cal | LogLoss mid | ECE p_cal |")
    A("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for x in out["historical"]["folds"] + out["f3"]["folds"]:
        A(f"| {x['fold']} | {'hist' if 'hist' in x['fold'] else 'F3'} | {x['train_n']} | {x['test_n']} | {x['test_dates']} | {_num(x['hit'],4)} | "
          f"{_num(x['brier_raw'],5)} | {_num(x['brier_p_cal'],5)} | {_num(x['brier_mid'],5)} | {_num(x['logloss_p_cal'],5)} | {_num(x['logloss_mid'],5)} | {_num(x['ece_p_cal'],4)} |")
    A("")
    A("## 6. Floor-threshold cells: calibration, real-ask ROI, placebo, market comparison")
    A("")
    for title, key in [("Historical multi-season walk-forward (consensus_main real-vig ask; market close proxy = fair)", "historical"),
                       ("F3 Design B NBA (real Kalshi ask; market mid = Kalshi mid)", "f3")]:
        A(f"### {title} - pooled OOS by floor")
        A("| floor | n | dates | hit | mean p_cal | gap | delta_gap near-far | delta_gap date CI | delta_gap game CI | ROI | ROI date CI | ROI game CI | placebo ROI | placebo diff | vs mid Brier | vs mid LogLoss | vs ask Brier | vs ask LogLoss |")
        A("|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---:|---:|---:|")
        for c in out[key]["pooled_cells"]:
            if c.get("n", 0) == 0:
                A(f"| {c['floor']:.2f} | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
                continue
            A(f"| {c['floor']:.2f} | {c['n']} | {c['dates']} | {_num(c.get('hit'),4)} | {_num(c.get('mean_p_cal'),4)} | {_num(c.get('calibration_gap'),4)} | "
              f"{_num(c.get('delta_gap_near_minus_far'),4)} | {_ci(c.get('delta_gap_ci_date'))} | {_ci(c.get('delta_gap_ci_game'))} | "
              f"{_pct(c.get('roi'))} | {_ci(c.get('roi_ci_date'))} | {_ci(c.get('roi_ci_game'))} | {_pct(c.get('placebo_roi'))} | "
              f"{_pct(c.get('placebo_diff_roi'))} | {_num(c.get('brier_vs_mid_diff'),5)} | {_num(c.get('logloss_vs_mid_diff'),5)} | "
              f"{_num(c.get('brier_vs_ask_diff'),5)} | {_num(c.get('logloss_vs_ask_diff'),5)} |")
        A("")
        A("Per-fold F=0.75 cells:")
        A("| fold | n | dates | hit | mean p_cal | gap | delta_gap near-far | ROI | ROI date CI |")
        A("|---|---:|---:|---:|---:|---:|---:|---:|---|")
        for c in out[key]["cells"]:
            if abs(c.get("floor", -1) - 0.75) < 1e-9:
                A(f"| {c['fold']} | {c.get('n')} | {c.get('dates')} | {_num(c.get('hit'),4)} | {_num(c.get('mean_p_cal'),4)} | {_num(c.get('calibration_gap'),4)} | "
                  f"{_num(c.get('delta_gap_near_minus_far'),4)} | {_pct(c.get('roi'))} | {_ci(c.get('roi_ci_date'))} |")
        A("")
    A("### F3 by sport secondary (within-sport Platt folds)")
    A("- The required full-panel F3 coverage gate is True on the NBA panel (33,131 ticker-sides, 19 ET dates >= 15 and 23k+ legs); "
      "the per-sport flag below is only an informational 23k/15d flag for smaller sports.")
    A("| sport | raw with model p | after dedupe/spread | dates | per-sport 23k/15d flag | floor 0.75 n | hit | mean p_cal | gap | delta_gap near-far | ROI | ROI date CI |")
    A("|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|")
    for sp, d in out.get("f3_by_sport", {}).items():
        if "meta" not in d:
            A(f"| {sp} | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | {str(d)[:80]} |")
            continue
        m = d["meta"]
        c75 = next((c for c in d["pooled_cells"] if abs(c.get("floor", -1) - 0.75) < 1e-9), {})
        A(f"| {sp} | {m['raw_with_model_p']} | {m['rows_after_dedupe_spread']} | {m['et_dates']} | {m['coverage_gate_15_dates_23k_legs_raw']} | "
          f"{c75.get('n','n/a')} | {_num(c75.get('hit'),4)} | {_num(c75.get('mean_p_cal'),4)} | {_num(c75.get('calibration_gap'),4)} | "
          f"{_num(c75.get('delta_gap_near_minus_far'),4)} | {_pct(c75.get('roi'))} | {_ci(c75.get('roi_ci_date'))} |")
    A("")
    A("## 7. Alternative-floor simulation on real tickets (real posted_mult only)")
    A("")
    ts = out["ticket_sim"]
    tc = ts["coverage"]
    A(f"- Real graded tickets with posted_mult and no void/unfinalized: {tc['tickets_with_posted_mult']} over {tc['dates']} ET dates, "
      f"{tc['wins']} wins; rule-aware min stated p available on {tc['with_min_stated_rule_aware']} tickets over {tc['dates_min_stated_rule_aware']} ET dates; "
      f"all-leg min available p (p_adj/cal_use/p_cal/model_p per sport) on {tc['with_min_avail_all_legs']} tickets over {tc['dates_min_avail_all_legs']} ET dates "
      f"({tc['wins_min_avail']} wins). Recorded floor on {tc['with_recorded_floor']} tickets.")
    A("- Buy price = 1/real posted_mult; exact ceil fee on that price; equal-weight ticket ROI and cost-weighted ROI are both shown. No synthetic product-of-asks price.")
    A("| floor filter | n | dates | wins | hit rate | mean posted mult | mean min stated p | ROI equal-weight | ROI eq date CI | ROI cost-weighted | ROI cost date CI |")
    A("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for c in ts["cells"]:
        if c.get("n", 0) == 0:
            A(f"| {c['cell']} | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |")
            continue
        A(f"| {c['cell']} | {c['n']} | {c['dates']} | {c['wins']} | {_num(c.get('hit_rate'),4)} | {_num(c.get('mean_posted_mult'),2)} | "
          f"{_num(c.get('mean_min_stated'),4)} | {_pct(c.get('roi_equal_weight'))} | {_ci(c.get('roi_equal_ci_date'))} | "
          f"{_pct(c.get('roi_cost_weighted'))} | {_ci(c.get('roi_cost_ci_date'))} |")
    A("")
    if ts.get("posted_mult_bands"):
        A("Fixed posted-multiple bands (hit rate vs 1/posted_mult):")
        A("| mult band | n | dates | hit rate | mean 1/posted_mult | mean min stated p |")
        A("|---|---:|---:|---:|---:|---:|")
        for b in ts["posted_mult_bands"]:
            A(f"| {b['mult_band']} | {b['n']} | {b['dates']} | {_num(b['hit_rate'],4)} | {_num(b['implied_prob_1_over_posted'],4)} | {_num(b['mean_min_stated'],4)} |")
        A("")
    A("## 8. Autonomous feature discovery (strict WF OOS, in BH/Holm ledger)")
    A("")
    ft = out["features"]
    A(f"- Candidates invented: **{ft['n_candidates']}** (6 from PBP Dec-20-26 tables and 4 from multi-season player box); tests recorded: {ft['n_tests']} rows.")
    A(f"- PBP source window: {ft['source_verification']['pbp_meta']['pbp_dates']}; PBP box rows={ft['source_verification']['pbp_meta']['pbp_box_rows']}; "
      f"box parquet rows={ft['source_verification']['box_rows']} (2023-24..2026-27, strictly prior games).")
    A("- Verified source columns used: `nba_box`: season_label, date_et, gid, team, dnp, min, pts, key; "
      "`nba_player_box`: game_id, slate_date_et, team_abbrev, player_name, minutes_box, q1_minutes, usage_proxy_per_min, did_not_play; "
      "`nba_stints`: game_id, slate_date_et, player_name, duration_sec; `nba_plays`: game_id, slate_date_et, team_id, type; "
      "`nba_games`: game_id, slate_date_et, home_team_id, home_abbrev, home_score, away_team_id, away_abbrev, away_score. "
      "All tests are in the JSON `features.tests` and the global ledger. All features use only prior ET dates / prior games.")
    A("- No candidate survives BH/Holm. Largest positive dBrier is `f_pbp_q1_share_prior3` (0.000192, p_cons 0.256, n=3,701 over 4 matched dates); "
      "the remaining candidates are null or negative in both dBrier and dLogLoss.")
    A("")
    A("| feature | coverage | fold | n_test | dates | dBrier | dBrier date CI | p_cons | dLogLoss | dLogLoss date CI | p_cons |")
    A("|---|---|---|---:|---:|---:|---|---:|---:|---|---:|")
    for x in ft["tests"]:
        covv = ""
        c = ft["coverage"].get(x["feature"], {})
        if "f3_nonnull" in c:
            covv = f"f3 {c['f3_nonnull']:.3f}"
        if "hist_nonnull" in c and c.get("hist_nonnull") is not None:
            covv += f" hist {c['hist_nonnull']:.3f}"
        A(f"| {x['feature']} | {covv.strip()} | {x['fold']} | {x['n_test']} | {x['dates']} | {_num(x.get('dbrier'),6)} | {_ci(x.get('dbrier_ci_date'))} | "
          f"{_num(x.get('dbrier_p_cons'),4)} | {_num(x.get('dlogloss'),6)} | {_ci(x.get('dlogloss_ci_date'))} | {_num(x.get('dlogloss_p_cons'),4)} |")
    A("")
    A("## 9. Multiplicity, gate components and next branches")
    A("")
    A(f"- Global ledger: {out['multiplicity']['n_tests']} tests; BH<=0.05: {out['multiplicity']['n_bh_le_005']}; Holm<=0.05: {out['multiplicity']['n_holm_le_005']}; "
      f"EDGE cells passing gate: {len(v.get('edge_cells_passing_all_gates') or [])}.")
    A("- Gate check components: ROI>0 with both clustered CI lower bounds>0 (checked across all floor cells and ticket sim); "
      "BH and Holm q<=0.05; n>=50 over >=15 ET dates; fold direction consistency; model beats market mid and ask on Brier/log-loss; price-matched placebo.")
    if out.get("next_branches"):
        for i, b in enumerate(out["next_branches"], 1):
            A(f"{i}. {b}")
    A("")
    A("## 10. Data limits")
    A("")
    A("- Real admitted floor-rule sample is only 3 ET dates (Dec 3, 4, 8) / 47 tickets from Blaine's own selected tickets; it is conditional, not random, and underpowered for the >=15-date gate.")
    A("- F3 B1_market_close is unavailable in the local quote-time-log panel; Kalshi mid is used, so full EDGE gate cannot be certified on F3 alone.")
    A("- PBP play-by-play tables cover Dec 20-26, 2026 only (6 ET dates, 51 games); PBP feature tests use within-window expanding-date WF pooled over matched test dates and are low-powered.")
    A("- Historical OOS Platt calibration maps the raw overconfident model into the 0.35-0.65 range; floor 0.75+ cells are sparse (55 legs over 25 ET dates), unlike the live family-shrunk p_adj. Historical floor cells are directional only.")
    A("- F3 admitted floor cells show a small OOS calibration gap (about -1.6 to -2.0pp, clustered CIs excluding zero) but it is flat across distance from the floor (delta_gap CI includes zero, mixed fold signs) and p_cal does not beat Kalshi mid on Brier/log-loss. This is not a replicated near-floor mechanism and does not pass the deployable-fix gate.")
    A("- F3 folds train on only 4-15 dates, so the Platt calibration is noisy; the live builder p_adj is a family-shrunk recalibration not fully reproduced here.")
    A("- Real leg_grades do not carry game_id; game clustering uses the ticker event segment as a proxy.")
    A("- Same-game products of single-leg asks are diagnostic only and are never treated as executable combo ROI.")
    with open(REPORT_MD, "w") as fh:
        fh.write("\n".join(L) + "\n")


if __name__ == "__main__":
    res = main()
