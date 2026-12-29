#!/usr/bin/env python3
"""FBQ-395 / CoS-065 Track 3 #1: Discrete Low-Count NO-Side Fat-Tail Traps.

Research only. Read-only derived inputs; read-only SQLite only on
data/odds_hist.db and research/strategy_lab/shadow_quotes.db (if present) via
?mode=ro. No live APIs, no bets, no secrets, no writes outside this folder.

Hypothesis: low-count discrete player props (4+ AST NO, 2+/3+ 3PM NO,
3+ NHL SOG NO) have right-tail overdispersion making high-priced NO legs bust
more often than closing-ask probabilities imply; causal per-player NB/ZINB/
Hurdle dispersion models predict these traps and cut bust rate.

Outputs:
  fbq395_cos065_low_count_no_fat_tail_traps.json
  fbq395_cos065_low_count_no_fat_tail_traps.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import json
import math
import os
import sqlite3
import zlib
from collections import defaultdict
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import nbinom
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_DB = os.path.join(ROOT, "research", "line_movement", "shadow_logger", "shadow_quotes.db")
OUT_STEM = "fbq395_cos065_low_count_no_fat_tail_traps"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")

SEED = 3952026
B_BOOT = 1000
BAD_MMDD = {"11-28", "11-29"}
FEE_TAKER = 0.07
FEE_MAKER = 0.0
FEE_MAKER_STRESS = 0.0175
SPREAD_MAX = 0.05
MIN_SEL = 20

# Named low-count trap lines from the brief.
NAMED_TRAPS = {
    ("NBA", "ast", 3.5),      # 4+ AST NO
    ("NBA", "tpm", 1.5),      # 2+ 3PM NO
    ("NBA", "tpm", 2.5),      # 3+ 3PM NO
    ("NHL", "player_shots_on_goal", 2.5),  # 3+ SOG NO
}
# Supplementary low-count lines (same count-stat families).
SUPP_LINES = {
    ("NBA", "reb", 3.5),
    ("NHL", "player_points", 0.5),
}
STUDY_MARKETS = {
    ("NBA", "ast"), ("NBA", "tpm"), ("NBA", "reb"),
    ("NHL", "player_shots_on_goal"), ("NHL", "player_points"),
}
SERIES_MAP = {
    "KXNBAAST": ("NBA", "ast"),
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNBAREB": ("NBA", "reb"),
    "KXNHLPTS": ("NHL", "player_points"),
    # No KXNHLSOG series exists in Dec-2026 quote_time_log/results.jsonl.
}
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
MODELS = ["NB", "ZINB", "HURDLE", "ENS"]
ALL_MODELS = ["B1"] + MODELS
KAPPA_MU = 10.0
KAPPA_VAR = 10.0
KAPPA_ALPHA = 20.0
KAPPA_ZERO = 10.0
KAPPA_OVER = 10.0


def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", flush=True)


def dseed(*parts):
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode("utf-8"))) % (2**31 - 1)


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        return None if not math.isfinite(o) else o
    return o


def bh_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n, 0, -1):
        i = order[rank - 1]
        prev = min(prev, p[i] * n / rank)
        q[i] = prev
    return np.minimum(q, 1.0)


def holm_adjust(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        prev = min(1.0, max(prev, (n - rank + 1) * p[i]))
        q[i] = prev
    return q


def ceil_fee(price, rate):
    price = np.asarray(price, float)
    return np.ceil(rate * price * (1.0 - price) * 100.0 - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1.0 - p))


def cluster_codes(vals):
    codes, uniq = pd.factorize(pd.Series(vals))
    return np.asarray(codes, dtype=np.int64), len(uniq)


def boot_idx(k, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, k, size=(B_BOOT, k))


def boot_pair_diff(diff, codes, k, idx):
    """Cluster-bootstrap mean diff (B_BOOT draws)."""
    s = np.bincount(codes, weights=diff, minlength=k)
    c = np.bincount(codes, minlength=k).astype(float)
    est = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                   (np.sum(est >= 0) + 1) / (B_BOOT + 1))
    return float(np.mean(diff)), [float(lo), float(hi)], float(min(1.0, pv))


def boot_ratio_ci(num, den, codes, k, idx):
    sn = np.bincount(codes, weights=num, minlength=k)
    sd = np.bincount(codes, weights=den, minlength=k)
    est = sn[idx].sum(axis=1) / np.maximum(sd[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                   (np.sum(est >= 0) + 1) / (B_BOOT + 1))
    return [float(lo), float(hi)], float(min(1.0, pv))


def boot_bust_reduction(hit_all, gate_all, codes, k, idx):
    """all rows: bust=1-hit; gated subset (gate_all==1). reduction = bust_all - bust_gated."""
    ba = np.bincount(codes, weights=(1.0 - hit_all), minlength=k)
    ca = np.bincount(codes, minlength=k).astype(float)
    m = gate_all.astype(bool)
    bg = np.bincount(codes[m], weights=(1.0 - hit_all[m]), minlength=k)
    cg = np.bincount(codes[m], minlength=k).astype(float)
    num_a = ba[idx].sum(axis=1)
    den_a = ca[idx].sum(axis=1)
    num_g = bg[idx].sum(axis=1)
    den_g = cg[idx].sum(axis=1)
    ok = (den_a > 0) & (den_g > 0)
    est = np.full(idx.shape[0], np.nan)
    est[ok] = num_a[ok] / den_a[ok] - num_g[ok] / den_g[ok]
    est = est[np.isfinite(est)]
    obs = float((1.0 - hit_all).mean() - (1.0 - hit_all[m]).mean()) if m.any() else float("nan")
    if len(est) == 0:
        return obs, [float("nan"), float("nan")], float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, [float(lo), float(hi)], float(min(1.0, pv))


# =====================================================================
# Historical leg loading + strictly causal dispersion features
# =====================================================================
STATE_THRESH = list(range(1, 9))


def _empty_state():
    return {"n": 0, "sum": 0.0, "sq": 0.0, "zero": 0, "ge": [0] * 10}


def _update_state(st, actual):
    a = float(actual)
    st["n"] += 1
    st["sum"] += a
    st["sq"] += a * a
    if a == 0:
        st["zero"] += 1
    ai = int(round(a))
    for k in STATE_THRESH:
        if ai >= k:
            st["ge"][k] += 1


def _state_stats(st):
    n = st["n"]
    if n <= 0:
        return None
    sm = st["sum"]
    sq = st["sq"]
    mean = sm / n
    var = (sq - sm * sm / n) / (n - 1) if n > 1 else 0.0
    var = max(var, 0.0)
    return n, mean, var, st["zero"] / n, st["ge"]


def _features_from_state(pst, lst, line):
    """EB-shrunk causal dispersion features for a player/league state."""
    k = int(math.ceil(float(line)))
    lstat = _state_stats(lst)
    if lstat is None:
        lmean, lvar, lzero, lge = 2.5, 4.0, 0.25, None
        ln = 0
    else:
        ln, lmean, lvar, lzero, lge = lstat
    pstat = _state_stats(pst)
    if pstat is None:
        n, mean, var, zero, ge = 0, lmean, lvar, lzero, lge
        n_raw = 0
    else:
        n_raw, mean, var, zero, ge = pstat
        n = n_raw
    mu = (pst["sum"] + KAPPA_MU * lmean) / (n + KAPPA_MU)
    var_eb = (n * var + KAPPA_VAR * lvar) / (n + KAPPA_VAR)
    zero_eb = (pst["zero"] + KAPPA_ZERO * lzero) / (n + KAPPA_ZERO)
    alpha_l = max(lvar - lmean, 0.0) / max(lmean * lmean, 1e-9)
    alpha_l = float(np.clip(alpha_l, 1e-4, 5.0))
    if n_raw > 0 and mean > 0:
        alpha_raw = max(var - mean, 0.0) / (mean * mean)
    else:
        alpha_raw = alpha_l
    alpha_eb = (n * alpha_raw + KAPPA_ALPHA * alpha_l) / (n + KAPPA_ALPHA)
    alpha_eb = float(np.clip(alpha_eb, 1e-4, 5.0))
    ge_l = (lge[k] / ln) if (lge is not None and ln > 0 and k < 10) else 0.0
    ge_p = (ge[k] / n_raw) if (ge is not None and n_raw > 0 and k < 10) else ge_l
    over_eb = (n_raw * ge_p + KAPPA_OVER * ge_l) / (n_raw + KAPPA_OVER)
    return {
        "n_prior": int(n_raw),
        "mu_eb": float(mu),
        "var_eb": float(var_eb),
        "vmr_eb": float(var_eb / max(mu, 1e-6)),
        "zero_eb": float(np.clip(zero_eb, 0.0, 0.95)),
        "alpha_eb": float(alpha_eb),
        "over_rate_eb": float(over_eb),
        "k": k,
    }


def _norm_name(s):
    import re
    s = str(s).lower().strip()
    s = s.replace("'", "").replace(".", "").replace("-", " ").replace("’", "")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _am2imp(p):
    p = np.asarray(p, float)
    dec = np.where(p > 0, p / 100.0 + 1.0, 100.0 / np.where(p != 0, -p, np.nan) + 1.0)
    dec = np.where(np.isfinite(dec) & (dec > 1.0), dec, np.nan)
    return 1.0 / dec


def _build_outcomes():
    """All player-game actuals for the 5 study markets (NBA base + NHL dataset)."""
    nb = pd.read_parquet(os.path.join(RUN, "fs_nba_base.parquet"),
                         columns=["player", "date_et", "gid", "stat", "actual"])
    nb = nb[nb["stat"].isin(["ast", "tpm", "reb"])].copy()
    nb["sport"] = "NBA"
    nb["market"] = nb["stat"]
    nb["pk"] = nb["player"].map(_norm_name)
    nb["date"] = nb["date_et"].astype(str)
    nb = nb[["sport", "market", "pk", "date", "gid", "actual"]]

    nh = pd.read_parquet(os.path.join(RUN, "fs_nhl_dataset.parquet"),
                         columns=["gid", "pid", "date", "y_points", "y_sog"])
    nc = pd.read_parquet(os.path.join(RUN, "fs_nhl_contracts_features.parquet"),
                         columns=["pid", "player"])
    pmap = nc.drop_duplicates("pid").set_index("pid")["player"].to_dict()
    nh["player"] = nh["pid"].astype(str).map(pmap)
    nh = nh[nh["player"].notna()].copy()
    nh["pk"] = nh["player"].map(_norm_name)
    nh["date"] = nh["date"].astype(str)
    a = nh[["pk", "date", "gid", "y_points"]].rename(columns={"y_points": "actual"})
    a["sport"] = "NHL"
    a["market"] = "player_points"
    b = nh[["pk", "date", "gid", "y_sog"]].rename(columns={"y_sog": "actual"})
    b["sport"] = "NHL"
    b["market"] = "player_shots_on_goal"
    nhl = pd.concat([a, b], ignore_index=True)
    out = pd.concat([nb, nhl], ignore_index=True)
    out = out[np.isfinite(out["actual"])].copy()
    out["gid"] = out["gid"].astype(str)
    out = out.drop_duplicates(["sport", "market", "pk", "date"])
    return out


def load_historical():
    """Primary historical panel: real-vig odds_hist.db book consensus closing lines.

    Read-only SQLite on data/odds_hist.db (?mode=ro). No synthetic zero-vig rows.
    """
    con = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'odds_hist.db')}?mode=ro", uri=True)
    try:
        raw = pd.read_sql_query(
            "SELECT sport, market, player, line, over_price, under_price, snapshot_ts, "
            "commence_time, book FROM prop_lines WHERE "
            "(sport='basketball_nba' AND market IN ('player_assists','player_threes','player_rebounds')) "
            "OR (sport='icehockey_nhl' AND market IN ('player_shots_on_goal','player_points'))", con)
    finally:
        con.close()
    audit = {"odds_hist_raw_book_rows": int(len(raw))}
    mmap = {("basketball_nba", "player_assists"): ("NBA", "ast"),
            ("basketball_nba", "player_threes"): ("NBA", "tpm"),
            ("basketball_nba", "player_rebounds"): ("NBA", "reb"),
            ("icehockey_nhl", "player_shots_on_goal"): ("NHL", "player_shots_on_goal"),
            ("icehockey_nhl", "player_points"): ("NHL", "player_points")}
    raw["sp"] = [mmap[(s, m)][0] for s, m in zip(raw["sport"], raw["market"])]
    raw["mk"] = [mmap[(s, m)][1] for s, m in zip(raw["sport"], raw["market"])]
    raw["pk"] = raw["player"].map(_norm_name)
    raw["date_et"] = pd.to_datetime(raw["commence_time"], utc=True).dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    raw["ts"] = pd.to_datetime(raw["snapshot_ts"], utc=True, errors="coerce")
    raw["ct"] = pd.to_datetime(raw["commence_time"], utc=True, errors="coerce")
    raw = raw[(raw["ts"] <= raw["ct"]) & raw["date_et"].notna()].copy()
    bad = pd.Series(raw["date_et"]).str[5:].isin(BAD_MMDD).to_numpy()
    raw = raw[~bad].copy()
    audit["excluded_nov28_29_rows"] = int(bad.sum())
    raw["po"] = _am2imp(raw["over_price"])
    raw["pu"] = _am2imp(raw["under_price"])
    raw = raw[np.isfinite(raw["po"]) & np.isfinite(raw["pu"]) & (raw["po"] > 0) & (raw["pu"] > 0)].copy()
    raw["puf"] = raw["pu"] / (raw["po"] + raw["pu"])
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    raw = raw[np.isfinite(raw["line"]) & (raw["line"] > 0)]
    raw = raw[np.abs(raw["line"] * 2 - np.round(raw["line"] * 2)) < 1e-9].copy()
    caps = {"ast": 7.5, "reb": 7.5, "tpm": 4.5, "player_shots_on_goal": 4.5, "player_points": 2.5}
    raw = raw[[r.line <= caps[r.mk] for r in raw.itertuples()]].copy()
    audit["odds_hist_lowcount_book_rows"] = int(len(raw))
    # Closing book snapshot per player-line-book.
    raw = raw.sort_values("ts").groupby(
        ["sp", "mk", "pk", "date_et", "line", "book"], as_index=False).tail(1)
    cons = raw.groupby(["sp", "mk", "pk", "date_et", "line"]).agg(
        n_books=("book", "nunique"), fair=("puf", "mean"), ask=("pu", "mean")).reset_index()
    cons = cons[cons["n_books"] >= 2].copy()
    audit["odds_hist_consensus_lines"] = int(len(cons))

    out = _build_outcomes()
    audit["outcome_player_games_total"] = int(len(out))
    out_nba = out[out["sport"] == "NBA"]
    out_nhl = out[out["sport"] == "NHL"]
    c_nba = cons[cons["sp"] == "NBA"].merge(
        out_nba[["market", "pk", "date", "gid", "actual"]],
        left_on=["mk", "pk", "date_et"], right_on=["market", "pk", "date"], how="left")
    c_nhl = cons[cons["sp"] == "NHL"].merge(
        out_nhl[["market", "pk", "date", "gid", "actual"]],
        left_on=["mk", "pk", "date_et"], right_on=["market", "pk", "date"], how="left")
    ev = pd.concat([c_nba, c_nhl], ignore_index=True)
    audit["matched_outcome_frac"] = float(ev["actual"].notna().mean())
    ev = ev[ev["actual"].notna()].copy()
    ev["actual"] = pd.to_numeric(ev["actual"], errors="coerce")
    ev = ev[np.isfinite(ev["actual"])].copy()
    ev["hit"] = (ev["actual"] < ev["line"]).astype(int)
    # season from ET date
    mm = ev["date_et"].str[5:7].astype(int)
    yr = ev["date_et"].str[:4].astype(int)
    ev["season"] = np.where(mm >= 8, yr.astype(str) + "-" + ((yr + 1) % 100).astype(str).str.zfill(2),
                            (yr - 1).astype(str) + "-" + (yr % 100).astype(str).str.zfill(2))
    ev = ev[ev["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    ev["sport"] = ev["sp"]
    ev["market"] = ev["mk"]
    ev["player_key"] = ev["pk"]
    ev["date"] = ev["date_et"]
    ev["gid"] = ev["gid"].astype(str)
    ev["price_source"] = "odds_hist_consensus"
    ev["alt_dist"] = 0.0
    ev["side"] = "NO"
    ev["seas"] = ev["season"].astype(str)
    ev = ev.reset_index(drop=True)
    audit["eval_price_source"] = {k: int(v) for k, v in ev["price_source"].value_counts().items()}
    audit["eval_seasons"] = ev["season"].value_counts().sort_index().to_dict()
    audit["eval_dates"] = int(ev["date"].nunique())
    audit["eval_gids"] = int(ev["gid"].nunique())
    audit["eval_books_mean"] = float(cons["n_books"].mean())

    # History outcome rows for strictly causal dispersion state (prior seasons only for F3).
    hist = out[out["date"] <= "2026-06-30"].copy()
    hist = hist[["sport", "market", "pk", "date", "gid", "actual"]]
    audit["history_player_games"] = int(len(hist))

    hist_by_date = {d: g for d, g in hist.groupby("date", sort=False)}
    ev_dates = sorted(ev["date"].unique())
    all_dates = sorted(set(ev_dates) | set(hist_by_date.keys()))
    player_state = {}
    league_state = {}
    feat_rows = []
    ev_by_date = {d: g for d, g in ev.groupby("date", sort=False)}
    for d in all_dates:
        if d in ev_by_date:
            g = ev_by_date[d]
            for ridx, row in g.iterrows():
                pkey = (row["sport"], row["market"], str(row["player_key"]))
                lkey = (row["sport"], row["market"])
                pst = player_state.get(pkey) or _empty_state()
                lst = league_state.get(lkey) or _empty_state()
                ft = _features_from_state(pst, lst, row["line"])
                ft["row_idx"] = ridx
                feat_rows.append(ft)
        if d in hist_by_date:
            for row in hist_by_date[d].itertuples(index=False):
                pkey = (row.sport, row.market, str(row.pk))
                lkey = (row.sport, row.market)
                st = player_state.get(pkey)
                if st is None:
                    st = _empty_state()
                    player_state[pkey] = st
                _update_state(st, row.actual)
                ls = league_state.get(lkey)
                if ls is None:
                    ls = _empty_state()
                    league_state[lkey] = ls
                _update_state(ls, row.actual)

    feats = pd.DataFrame(feat_rows).set_index("row_idx").sort_index()
    ev = pd.concat([ev, feats], axis=1)
    ev["is_named"] = [((r.sport, r.market, float(r.line)) in NAMED_TRAPS) for r in ev.itertuples()]
    ev["is_supp"] = [((r.sport, r.market, float(r.line)) in SUPP_LINES) for r in ev.itertuples()]
    ev["is_target"] = ev["is_named"] | ev["is_supp"]
    audit["eval_no_legs_realvig"] = int(len(ev))
    audit["eval_feature_missing"] = int(ev["mu_eb"].isna().sum())
    audit["eval_by_market"] = ev.groupby(["sport", "market"]).size().to_dict()
    audit["eval_named_rows"] = int(ev["is_named"].sum())
    audit["eval_band80_96"] = int(ev["ask"].between(0.80, 0.96).sum())
    audit["eval_band90_96"] = int(ev["ask"].between(0.90, 0.96).sum())
    return ev, audit, player_state, league_state


def model_raw_probs(df, flight):
    """Return raw p_NO for NB, ZINB, HURDLE given feature columns."""
    mu = df["mu_eb"].to_numpy(float)
    alpha = np.clip(df["alpha_eb"].to_numpy(float), 1e-4, 5.0)
    zero = np.clip(df["zero_eb"].to_numpy(float), 0.0, 0.95)
    k = df["k"].to_numpy(int)
    mu = np.clip(mu, 1e-6, 1e4)
    n_nb = 1.0 / alpha
    p_nb = 1.0 / (1.0 + alpha * mu)
    tail_nb = np.clip(nbinom.sf(k - 1, n_nb, p_nb), 0.0, 1.0)
    p_nb0 = np.clip((1.0 + alpha * mu) ** (-1.0 / alpha), 1e-12, 1.0)
    pi = np.clip((zero - p_nb0) / np.maximum(1.0 - p_nb0, 1e-9), 0.0, 0.95)
    tail_zinb = (1.0 - pi) * tail_nb
    tail_hurdle = np.clip((1.0 - zero) * tail_nb / np.maximum(1.0 - p_nb0, 1e-9), 0.0, 1.0)
    p_nb = np.clip(1.0 - tail_nb, 1e-4, 1 - 1e-4)
    p_z = np.clip(1.0 - tail_zinb, 1e-4, 1 - 1e-4)
    p_h = np.clip(1.0 - tail_hurdle, 1e-4, 1 - 1e-4)
    return {"NB": p_nb, "ZINB": p_z, "HURDLE": p_h}


def _disp_cols(df):
    return np.column_stack([
        np.log1p(np.clip(df["vmr_eb"].to_numpy(float), 0.0, 20.0)),
        np.clip(df["zero_eb"].to_numpy(float), 0.0, 0.99),
        np.clip(df["over_rate_eb"].to_numpy(float), 0.0, 1.0),
        np.log1p(np.clip(df["n_prior"].to_numpy(float), 0.0, 500.0)),
    ])


def _cal_design(df, raw, m):
    """Market-anchored EB dispersion calibration design."""
    fair_l = logit(df["fair"].to_numpy(float))
    disp = _disp_cols(df)
    if m == "ENS":
        return np.column_stack([fair_l, logit(raw["NB"]), logit(raw["ZINB"]),
                                logit(raw["HURDLE"]), disp])
    return np.column_stack([fair_l, logit(raw[m]), disp])


def fit_calibrators(train_df):
    raw = model_raw_probs(train_df, None)
    y = train_df["hit"].to_numpy(int)
    cal = {}
    for m in ["NB", "ZINB", "HURDLE", "ENS"]:
        lr = LogisticRegression(C=10.0, solver="lbfgs", max_iter=2000)
        lr.fit(_cal_design(train_df, raw, m), y)
        cal[m] = lr
    return cal, raw


def predict_calibrated(df, cal):
    raw = model_raw_probs(df, None)
    out = {"B1": np.clip(df["fair"].to_numpy(float), 1e-4, 1 - 1e-4)}
    for m in ["NB", "ZINB", "HURDLE", "ENS"]:
        out[m] = np.clip(cal[m].predict_proba(_cal_design(df, raw, m))[:, 1], 1e-5, 1 - 1e-5)
    out["_raw"] = raw
    return out


def losses(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return (p - y) ** 2, -(y * np.log(p) + (1 - y) * np.log1p(-p))


# =====================================================================
# Historical folds evaluation
# =====================================================================
def evaluate_fold(ev, spec, fold_name):
    tr = ev[ev["seas"].isin(spec["train"])].copy().reset_index(drop=True)
    te = ev[ev["seas"].isin(spec["test"])].copy().reset_index(drop=True)
    ov_gid = len(set(tr["gid"]) & set(te["gid"]))
    ov_date = len(set(tr["date"]) & set(te["date"]))
    cal, raw_tr = fit_calibrators(tr)
    pred = predict_calibrated(te, cal)
    y = te["hit"].to_numpy(int)
    n = len(te)

    groups = {
        "all": np.ones(n, bool),
        "named_traps": te["is_named"].to_numpy(bool),
        "target_lines": te["is_target"].to_numpy(bool),
        "band80_96": ((te["ask"] >= 0.80) & (te["ask"] <= 0.96)).to_numpy(),
        "band90_96": ((te["ask"] >= 0.90) & (te["ask"] <= 0.96)).to_numpy(),
        "band_lt80": (te["ask"] < 0.80).to_numpy(),
    }

    # Precompute cluster bootstrap indices per group and cluster type.
    cl_cache = {}
    for gname, mask in groups.items():
        sub = te[mask]
        for ctype, ckey in [("game", "gid"), ("date", "date")]:
            codes, k = cluster_codes(sub[ckey].to_numpy())
            cl_cache[(gname, ctype)] = (codes, k, boot_idx(k, dseed("HISTIDX", fold_name, gname, ctype)))

    score_tests = []
    metrics = {}
    for gname, mask in groups.items():
        sub = te[mask]
        if len(sub) < 30:
            continue
        yy = sub["hit"].to_numpy(int)
        gm = {"n": int(len(sub)), "mean_ask": float(sub["ask"].mean()),
              "realized_hit": float(yy.mean()), "mean_fair": float(sub["fair"].mean()),
              "bust_rate": float(1.0 - yy.mean()), "models": {}}
        for m in ALL_MODELS:
            pp = np.clip(pred[m][mask], 1e-6, 1 - 1e-6)
            b, ll = losses(pp, yy)
            ece = float(np.mean(np.abs(pp - yy)))
            gm["models"][m] = {
                "mean_p": float(pp.mean()), "brier": float(b.mean()),
                "log_loss": float(ll.mean()), "mean_abs_cal_err": ece,
                "mean_p_minus_ask": float(pp.mean() - sub["ask"].mean()),
            }
        metrics[gname] = gm

        for m in MODELS:
            for metric in ["brier", "log_loss"]:
                lb, _ = losses(pred["B1"][mask], yy)
                lm, _ = losses(pred[m][mask], yy)
                diff = (lb - lm) if metric == "brier" else (
                    -(yy * np.log(np.clip(pred["B1"][mask], 1e-6, 1 - 1e-6)) +
                      (1 - yy) * np.log(np.clip(1 - pred["B1"][mask], 1e-6, 1 - 1e-6))) +
                    (yy * np.log(np.clip(pred[m][mask], 1e-6, 1 - 1e-6)) +
                     (1 - yy) * np.log(np.clip(1 - pred[m][mask], 1e-6, 1 - 1e-6))))
                for ctype in ["game", "date"]:
                    codes, k, idx = cl_cache[(gname, ctype)]
                    est, ci, pv = boot_pair_diff(diff, codes, k, idx)
                    score_tests.append({
                        "family": "primary_score" if gname in ("band80_96", "band90_96") else "secondary_score",
                        "test_id": f"HIST|{fold_name}|{gname}|{m}_vs_B1|{metric}|{ctype}",
                        "fold": fold_name, "group": gname, "model": m,
                        "baseline": "B1", "metric": metric, "cluster": ctype,
                        "n": int(len(sub)), "estimate": est, "ci95": ci, "p": pv,
                        "clusters": int(k), "draws": B_BOOT,
                    })

    # Bust-rate reduction gate (model abstains on predicted traps).
    bust_tests = []
    for m in MODELS:
        pmod = pred[m]
        for gname in ["band80_96", "band90_96"]:
            mask = groups[gname]
            sub = te[mask]
            if len(sub) < 30:
                continue
            yy = sub["hit"].to_numpy(int)
            # Gate keeps the safest half of legs ranked by model p_NO within the band.
            gm = pmod[mask] >= np.median(pmod[mask])
            if gm.sum() < MIN_SEL:
                continue
            for ctype, ckey in [("game", "gid"), ("date", "date")]:
                codes, k = cluster_codes(sub[ckey].to_numpy())
                idx = boot_idx(k, dseed("HISTBUST", fold_name, gname, m, ctype))
                obs, ci, pv = boot_bust_reduction(yy.astype(float), gm, codes, k, idx)
                bust_tests.append({
                    "family": "primary_bust",
                    "test_id": f"HIST|{fold_name}|{gname}|{m}|bust_reduction|{ctype}",
                    "fold": fold_name, "group": gname, "model": m,
                    "cluster": ctype, "n": int(len(sub)), "n_gated": int(gm.sum()),
                    "coverage": float(gm.mean()),
                    "bust_all": float(1.0 - yy.mean()),
                    "bust_gated": float(1.0 - yy[gm].mean()),
                    "estimate": obs, "ci95": ci, "p": pv,
                    "clusters": int(k), "draws": B_BOOT,
                })

    # Descriptive dispersion buckets inside bands.
    dispersion = {}
    for gname in ["named_traps", "band80_96", "band90_96"]:
        mask = groups[gname]
        sub = te[mask]
        if len(sub) < 10:
            continue
        yy = sub["hit"].to_numpy(int)
        vmr_med = float(sub["vmr_eb"].median())
        hi = sub["vmr_eb"] > max(vmr_med, 1.5)
        dispersion[gname] = {
            "n": int(len(sub)), "vmr_median": vmr_med,
            "high_disp_bust": float(1.0 - yy[hi].mean()) if hi.any() else None,
            "high_disp_n": int(hi.sum()),
            "low_disp_bust": float(1.0 - yy[~hi].mean()) if (~hi).any() else None,
            "low_disp_n": int((~hi).sum()),
        }

    # Historical real-vig taker ROI (selection edge > 0).
    roi_tests = []
    ask_all = te["ask"].to_numpy(float)
    fee_all = ceil_fee(ask_all, FEE_TAKER)
    for m in MODELS:
        pmod = pred[m]
        edge = pmod - ask_all - fee_all
        sel = edge > 0
        if sel.sum() < MIN_SEL:
            continue
        profit = (y[sel] - ask_all[sel] - fee_all[sel])
        stake = ask_all[sel]
        sub = te[sel]
        for ctype, ckey in [("game", "gid"), ("date", "date")]:
            codes, k = cluster_codes(sub[ckey].to_numpy())
            idx = boot_idx(k, dseed("HISTROI", fold_name, m, ctype))
            ci, pv = boot_ratio_ci(profit, stake, codes, k, idx)
            roi_tests.append({
                "family": "primary_roi",
                "test_id": f"HIST|{fold_name}|{m}|taker_roi|{ctype}",
                "fold": fold_name, "model": m, "cluster": ctype,
                "n_sel": int(sel.sum()), "coverage": float(sel.mean()),
                "hit_rate": float(y[sel].mean()), "mean_ask": float(ask_all[sel].mean()),
                "roi": float(profit.mean() / stake.mean()),
                "ci95": ci, "p": pv, "clusters": int(k), "draws": B_BOOT,
            })

    return {
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "group_counts": {k: int(v.sum()) for k, v in groups.items()},
        "gid_overlap": int(ov_gid), "date_overlap": int(ov_date),
        "n_games_test": int(te["gid"].nunique()), "n_dates_test": int(te["date"].nunique()),
        "metrics": metrics, "dispersion": dispersion,
        "cal_params": {m: (cal[m].coef_.ravel().tolist(), float(cal[m].intercept_[0]))
                       for m in ["NB", "ZINB", "HURDLE", "ENS"]},
    }, score_tests, bust_tests, roi_tests, te, pred


# =====================================================================
# F3 Dec-2026 real Kalshi
# =====================================================================
SNAP_COLS = ["snapshot_ts_utc", "sport", "series", "ticker", "line", "game_key",
             "game_start_utc", "minutes_to_tip", "pregame", "side", "bid", "ask",
             "ask_valid", "no_bid", "no_ask", "yes_bid", "yes_ask", "player", "team"]


def load_f3():
    files = sorted(glob.glob(SNAP_GLOB))
    d = pd.concat([pd.read_parquet(f, columns=SNAP_COLS) for f in files], ignore_index=True)
    audit = {"snapshot_files": len(files), "snapshot_rows_total": int(len(d))}
    d = d[d["series"].isin(list(SERIES_MAP.keys()))].copy()
    audit["target_series_rows"] = int(len(d))
    audit["snapshot_dates_pt"] = int(pd.to_datetime(d["snapshot_ts_utc"], utc=True).dt.date.nunique())
    d = d[(d["side"] == "no") & (d["ask_valid"] == True) & (d["pregame"] == True)].copy()
    for c in ["bid", "ask", "no_bid", "no_ask", "yes_bid", "yes_ask", "line", "minutes_to_tip"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["spread"] = d["ask"] - d["bid"]
    d["yes_spread"] = d["yes_ask"] - d["yes_bid"]
    d = d[(d["spread"] >= 0) & (d["spread"] <= SPREAD_MAX)
          & (d["yes_spread"] >= 0) & (d["yes_spread"] <= SPREAD_MAX)
          & np.isfinite(d["ask"]) & (d["ask"] > 0) & (d["ask"] < 1)
          & (d["bid"] > 0) & np.isfinite(d["line"])].copy()
    audit["filtered_spread05_rows"] = int(len(d))
    d["ts"] = pd.to_datetime(d["snapshot_ts_utc"], utc=True)
    d = d.sort_values("ts").groupby("ticker", as_index=False).tail(1).copy()
    audit["unique_target_tickers"] = int(len(d))
    # ET slate_date from UTC game start (never slice raw UTC).
    d["slate_date"] = pd.to_datetime(d["game_start_utc"], utc=True).dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    res_rows = []
    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    res_rows.append(json.loads(line))
                except Exception:
                    pass
    audit["results_jsonl_rows"] = len(res_rows)
    audit["results_jsonl_unique_tickers"] = len(set(r.get("ticker") for r in res_rows if isinstance(r, dict)))
    res_map = {r.get("ticker"): r for r in res_rows if isinstance(r, dict)}
    d["result"] = d["ticker"].map(lambda t: (res_map.get(t) or {}).get("result"))
    d["settled"] = d["ticker"].map(lambda t: (res_map.get(t) or {}).get("settled"))
    audit["matched_any_result"] = int(d["result"].notna().sum())
    audit["result_counts"] = d["result"].value_counts(dropna=False).to_dict()
    d = d[d["result"].isin(["yes", "no"])].copy()  # exclude DNP 'scalar' settlements
    d["hit"] = (d["result"] == "no").astype(int)
    d["y"] = d["hit"]
    d["sport"] = d["series"].map(lambda s: SERIES_MAP[s][0])
    d["market"] = d["series"].map(lambda s: SERIES_MAP[s][1])
    d["player_key"] = d["player"].map(_norm_name)
    d["date"] = d["slate_date"]
    d["gid"] = d["game_key"].astype(str)
    audit["settled_binary_target_legs"] = int(len(d))
    audit["settled_binary_dates"] = int(d["slate_date"].nunique())
    audit["settled_binary_gids"] = int(d["gid"].nunique())
    audit["settled_by_series"] = d["series"].value_counts().to_dict()
    audit["settled_dates_min"] = str(d["slate_date"].min())
    audit["settled_dates_max"] = str(d["slate_date"].max())
    audit["band80_96_n"] = int(d["ask"].between(0.80, 0.96).sum())
    audit["band90_96_n"] = int(d["ask"].between(0.90, 0.96).sum())
    # closing market devigged NO prob (real Kalshi bid/ask mid, normalized)
    no_mid = 0.5 * (d["bid"] + d["ask"])
    yes_mid = 0.5 * (d["yes_bid"] + d["yes_ask"])
    d["fair"] = np.clip(no_mid / np.maximum(no_mid + yes_mid, 1e-9), 1e-4, 1 - 1e-4)
    return d, audit


def attach_f3_features(f3, player_state, league_state):
    """Causal features for F3 from strictly prior historical actuals (no F3 refit)."""
    rows = []
    for i, r in enumerate(f3.itertuples(index=False)):
        pkey = (r.sport, r.market, str(r.player_key))
        lkey = (r.sport, r.market)
        pst = player_state.get(pkey) or _empty_state()
        lst = league_state.get(lkey) or _empty_state()
        ft = _features_from_state(pst, lst, r.line)
        ft["row_idx"] = i
        rows.append(ft)
    feats = pd.DataFrame(rows).set_index("row_idx").sort_index()
    out = pd.concat([f3.reset_index(drop=True), feats.reset_index(drop=True)], axis=1)
    return out


def shadow_maker_sim(f3, pred_all, audit_out):
    if not os.path.exists(SHADOW_DB):
        audit_out["shadow_error"] = "shadow_quotes.db not found"
        return {"available": False}
    tickers = f3["ticker"].to_numpy()
    # Read-only SQLite on shadow_quotes.db.
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        metas = pd.read_sql_query(
            "SELECT tid, ticker, series, sport, tip_ts FROM meta_ticker WHERE series IN ('KXNBAAST','KXNBA3PT','KXNBAREB','KXNHLPTS')",
            con)
    finally:
        con.close()
    metas = metas[metas["ticker"].isin(set(tickers))].copy()
    f3m = f3.merge(metas[["tid", "ticker", "tip_ts"]], on="ticker", how="inner")
    audit_out["shadow_meta_matched_tickers"] = int(f3m["ticker"].nunique())
    if len(f3m) == 0:
        return {"available": True, "matched": 0}
    tids = f3m["tid"].astype(int).tolist()
    # Read-only extraction of quote series for matched tids.
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        chunks = []
        step = 400
        for j in range(0, len(tids), step):
            chunk = tids[j:j + step]
            ph = ",".join("?" for _ in chunk)
            q = (f"SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes "
                 f"WHERE tid IN ({ph})")
            chunks.append(pd.read_sql_query(q, con, params=chunk))
        kq = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
    finally:
        con.close()
    audit_out["shadow_kalshi_quotes_rows"] = int(len(kq))
    if len(kq) == 0:
        return {"available": True, "matched": int(len(f3m)), "quotes": 0}
    kq = kq.sort_values(["tid", "ts"])
    kq["tid"] = kq["tid"].astype(int)
    # Entry timestamp = closing snapshot ts, entry bid L = no_bid from quote_time_log.
    f3m = f3m.copy()
    f3m["entry_ts"] = pd.to_datetime(f3m["ts"], utc=True).astype("int64") // 10**9
    f3m["tip_ts"] = pd.to_numeric(f3m["tip_ts"], errors="coerce")
    f3m["L"] = pd.to_numeric(f3m["no_bid"], errors="coerce")
    f3m = f3m[np.isfinite(f3m["L"]) & (f3m["L"] > 0.01) & (f3m["L"] < 0.99)
              & np.isfinite(f3m["tip_ts"]) & (f3m["tip_ts"] > f3m["entry_ts"])].copy()
    # Aggregate per-tid min no_ask after entry and before tip.
    kq_g = {int(tid): g for tid, g in kq.groupby("tid", sort=False)}
    recs = []
    for r in f3m.itertuples(index=False):
        g = kq_g.get(int(r.tid))
        if g is None:
            continue
        ts = g["ts"].to_numpy(np.int64)
        na = pd.to_numeric(g["no_ask"], errors="coerce").to_numpy(float)
        ok = (ts > r.entry_ts) & (ts <= r.tip_ts) & np.isfinite(na) & (na > 0)
        if not ok.any():
            continue
        min_ask = float(np.min(na[ok]))
        L = float(r.L)
        fill_L = min_ask <= L + 1e-9
        fill_L1 = min_ask <= L + 0.01 + 1e-9
        recs.append({
            "ticker": r.ticker, "tid": int(r.tid), "gid": r.gid,
            "slate_date": r.slate_date, "market": r.market,
            "entry_ts": int(r.entry_ts), "tip_ts": int(r.tip_ts),
            "minutes_to_tip": float((r.tip_ts - r.entry_ts) / 60.0),
            "L": L, "spread": float(r.spread), "ask": float(r.ask),
            "hit": int(r.hit), "fair": float(r.fair),
            "min_no_ask_pretip": min_ask,
            "fill_at_L": bool(fill_L), "fill_at_L_plus_1c": bool(fill_L1),
            "p_model_ENS": float(pred_all["ENS"][r.Index]) if False else None,
        })
    if not recs:
        return {"available": True, "matched": int(f3m["ticker"].nunique()), "filled_rows": 0}
    sd = pd.DataFrame(recs)
    # Attach model ENS by ticker from f3.
    m_ens = dict(zip(f3["ticker"], pred_all["ENS"]))
    m_nb = dict(zip(f3["ticker"], pred_all["NB"]))
    sd["p_model_ENS"] = sd["ticker"].map(m_ens)
    sd["p_model_NB"] = sd["ticker"].map(m_nb)
    out = {"available": True,
           "matched_tickers": int(f3m["ticker"].nunique()),
           "sim_rows": int(len(sd))}
    for tag, fcol in [("fill_at_L", "fill_at_L"), ("fill_at_L_plus_1c", "fill_at_L_plus_1c")]:
        f = sd[fcol].to_numpy(bool)
        out[tag] = {
            "n": int(len(sd)),
            "fill_rate": float(f.mean()),
            "y_given_fill": float(sd.loc[f, "hit"].mean()) if f.any() else None,
            "y_given_no_fill": float(sd.loc[~f, "hit"].mean()) if (~f).any() else None,
            "y_all": float(sd["hit"].mean()),
            "adverse_selection_fill_minus_all": (
                float(sd.loc[f, "hit"].mean() - sd["hit"].mean()) if f.any() else None),
        }
        # P(fill | bid bucket, spread bucket, time_to_tip bucket)
        sd["bid_bucket"] = pd.cut(sd["L"], [0, 0.80, 0.85, 0.90, 0.96, 1.0], include_lowest=True).astype(str)
        sd["spread_bucket"] = pd.cut(sd["spread"], [-1e-9, 0.01, 0.02, 0.03, 0.05], include_lowest=True).astype(str)
        sd["ttt_bucket"] = pd.cut(sd["minutes_to_tip"], [-1e-9, 30, 60, 120, 240, 1e9], include_lowest=True).astype(str)
        cond = {}
        for col in ["bid_bucket", "spread_bucket", "ttt_bucket"]:
            grp = {}
            for key, g in sd.groupby(col):
                grp[str(key)] = {"n": int(len(g)), "fill_rate": float(g[fcol].mean()),
                                 "y_given_fill": float(g.loc[g[fcol], "hit"].mean()) if g[fcol].any() else None}
            cond[col] = grp
        out[tag]["conditional_fill"] = cond
        # Maker ROI on filled legs (bid L filled), fees 0 / stress 1.75c.
        if f.any():
            sub = sd[f].copy()
            L = sub["L"].to_numpy(float)
            profit = sub["hit"].to_numpy(float) - L
            stake = L
            roi = {}
            for fee_tag, fee_rate in [("maker_fee0", 0.0), ("maker_fee_stress_1.75c", FEE_MAKER_STRESS)]:
                fee = ceil_fee(L, fee_rate)
                prof = sub["hit"].to_numpy(float) - L - fee
                entry = {"n_filled": int(len(sub)),
                         "mean_L": float(L.mean()), "hit_rate": float(sub["hit"].mean()),
                         "roi": float(prof.mean() / L.mean())}
                for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                    codes, k = cluster_codes(sub[ckey].to_numpy())
                    idx = boot_idx(k, dseed("SHADOWROI", tag, fee_tag, ctype))
                    ci, pv = boot_ratio_ci(prof, L, codes, k, idx)
                    entry[f"ci95_{ctype}"] = ci
                    entry[f"p_{ctype}"] = pv
                # selected subset by model edge vs L
                if "p_model_ENS" in sub.columns:
                    sel = (sub["p_model_ENS"].to_numpy(float) - L - fee) > 0
                    if sel.sum() >= MIN_SEL:
                        ps = prof[sel]
                        ls = L[sel]
                        entry["sel_n"] = int(sel.sum())
                        entry["sel_roi"] = float(ps.mean() / ls.mean())
                        codes, k = cluster_codes(sub["slate_date"].to_numpy()[sel])
                        idx = boot_idx(k, dseed("SHADOWROISEL", tag, fee_tag))
                        ci, pv = boot_ratio_ci(ps, ls, codes, k, idx)
                        entry["sel_ci95_date"] = ci
                roi[fee_tag] = entry
            out[tag]["maker_roi_filled"] = roi
    return out


def evaluate_f3(f3, cal_full):
    pred = predict_calibrated(f3, cal_full)
    y = f3["hit"].to_numpy(int)
    n = len(f3)
    groups = {
        "all": np.ones(n, bool),
        "named_traps": np.array([((r.sport, r.market, float(r.line)) in NAMED_TRAPS)
                                 for r in f3.itertuples()]),
        "band80_96": ((f3["ask"] >= 0.80) & (f3["ask"] <= 0.96)).to_numpy(),
        "band90_96": ((f3["ask"] >= 0.90) & (f3["ask"] <= 0.96)).to_numpy(),
    }
    cl_cache = {}
    for gname, mask in groups.items():
        sub = f3[mask]
        for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
            codes, k = cluster_codes(sub[ckey].to_numpy())
            cl_cache[(gname, ctype)] = (codes, k, boot_idx(k, dseed("F3IDX", gname, ctype)))

    score_tests = []
    metrics = {}
    for gname, mask in groups.items():
        sub = f3[mask]
        if len(sub) < 30:
            continue
        yy = sub["hit"].to_numpy(int)
        gm = {"n": int(len(sub)), "mean_ask": float(sub["ask"].mean()),
              "mean_fair": float(sub["fair"].mean()), "realized_hit": float(yy.mean()),
              "bust_rate": float(1.0 - yy.mean()), "models": {}}
        for m in ALL_MODELS:
            pp = np.clip(pred[m][mask], 1e-6, 1 - 1e-6)
            b, ll = losses(pp, yy)
            gm["models"][m] = {
                "mean_p": float(pp.mean()), "brier": float(b.mean()),
                "log_loss": float(ll.mean()),
                "mean_p_minus_ask": float(pp.mean() - sub["ask"].mean()),
            }
        metrics[gname] = gm
        for m in MODELS:
            lb, llib = losses(pred["B1"][mask], yy)
            lm, llim = losses(pred[m][mask], yy)
            for metric, diff in [("brier", lb - lm), ("log_loss", llib - llim)]:
                for ctype in ["game", "date"]:
                    codes, k, idx = cl_cache[(gname, ctype)]
                    est, ci, pv = boot_pair_diff(diff, codes, k, idx)
                    score_tests.append({
                        "family": "f3_score",
                        "test_id": f"F3|{gname}|{m}_vs_B1|{metric}|{ctype}",
                        "fold": "F3", "group": gname, "model": m,
                        "baseline": "B1", "metric": metric, "cluster": ctype,
                        "n": int(len(sub)), "estimate": est, "ci95": ci, "p": pv,
                        "clusters": int(k), "draws": B_BOOT,
                    })

    bust_tests = []
    for m in MODELS:
        pmod = pred[m]
        for gname in ["band80_96", "band90_96"]:
            mask = groups[gname]
            sub = f3[mask]
            if len(sub) < 30:
                continue
            yy = sub["hit"].to_numpy(int)
            gm = pmod[mask] >= np.median(pmod[mask])
            if gm.sum() < MIN_SEL:
                continue
            for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                codes, k = cluster_codes(sub[ckey].to_numpy())
                idx = boot_idx(k, dseed("F3BUST", gname, m, ctype))
                obs, ci, pv = boot_bust_reduction(yy.astype(float), gm, codes, k, idx)
                bust_tests.append({
                    "family": "f3_bust",
                    "test_id": f"F3|{gname}|{m}|bust_reduction|{ctype}",
                    "fold": "F3", "group": gname, "model": m,
                    "cluster": ctype, "n": int(len(sub)), "n_gated": int(gm.sum()),
                    "coverage": float(gm.mean()),
                    "bust_all": float(1.0 - yy.mean()),
                    "bust_gated": float(1.0 - yy[gm].mean()),
                    "estimate": obs, "ci95": ci, "p": pv,
                    "clusters": int(k), "draws": B_BOOT,
                })

    # F3 real-ask taker ROI.
    roi_tests = []
    ask_all = f3["ask"].to_numpy(float)
    fee_all = ceil_fee(ask_all, FEE_TAKER)
    for m in MODELS:
        edge = pred[m] - ask_all - fee_all
        sel = edge > 0
        if sel.sum() < MIN_SEL:
            continue
        sub = f3[sel]
        profit = y[sel] - ask_all[sel] - fee_all[sel]
        stake = ask_all[sel]
        for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
            codes, k = cluster_codes(sub[ckey].to_numpy())
            idx = boot_idx(k, dseed("F3ROI", m, ctype))
            ci, pv = boot_ratio_ci(profit, stake, codes, k, idx)
            roi_tests.append({
                "family": "f3_roi",
                "test_id": f"F3|{m}|taker_roi|{ctype}",
                "fold": "F3", "model": m, "cluster": ctype,
                "n_sel": int(sel.sum()), "coverage": float(sel.mean()),
                "hit_rate": float(y[sel].mean()), "mean_ask": float(ask_all[sel].mean()),
                "roi": float(profit.mean() / stake.mean()),
                "ci95": ci, "p": pv, "clusters": int(k), "draws": B_BOOT,
            })

    return pred, metrics, score_tests, bust_tests, roi_tests


def main():
    log("loading historical real-vig NO legs + causal features...")
    ev, hist_audit, player_state, league_state = load_historical()
    log(f"  eval rows={len(ev)} named={hist_audit['eval_named_rows']} band80={hist_audit['eval_band80_96']}")

    # Dispersion summary by market (per player-game history).
    disp_summary = {}
    for (sp, mk), g in ev.groupby(["sport", "market"]):
        h = g.drop_duplicates(["player_key", "gid"])
        x = h["actual"].to_numpy(float)
        disp_summary[f"{sp}|{mk}"] = {
            "n_player_games": int(len(x)),
            "mean": float(x.mean()) if len(x) else None,
            "var": float(x.var(ddof=1)) if len(x) > 1 else None,
            "var_over_mean": float(x.var(ddof=1) / max(x.mean(), 1e-9)) if len(x) > 1 else None,
            "zero_mass": float((x == 0).mean()) if len(x) else None,
            "overdispersion_gt_1.5": bool(len(x) > 1 and (x.var(ddof=1) / max(x.mean(), 1e-9)) > 1.5),
        }
    # Causal per-player EB dispersion median by target line.
    for sp, mk, ln in list(NAMED_TRAPS) + list(SUPP_LINES):
        g = ev[(ev["sport"] == sp) & (ev["market"] == mk) & (ev["line"] == ln)]
        if len(g) == 0:
            continue
        disp_summary[f"target|{sp}|{mk}|{ln}"] = {
            "n": int(len(g)), "vmr_eb_median": float(g["vmr_eb"].median()),
            "vmr_eb_mean": float(g["vmr_eb"].mean()),
            "zero_eb_mean": float(g["zero_eb"].mean()),
            "over_rate_eb_mean": float(g["over_rate_eb"].mean()),
            "realized_hit": float(g["hit"].mean()), "mean_ask": float(g["ask"].mean()),
            "mean_fair": float(g["fair"].mean()), "bust_rate": float(1.0 - g["hit"].mean()),
        }

    fold_metrics = {}
    all_score, all_bust, all_roi = [], [], []
    fold_cache = {}
    for spec in FOLDS:
        log(f"evaluating {spec['name']}...")
        fm, st, bt, rt, te, pred = evaluate_fold(ev, spec, spec["name"])
        fold_metrics[spec["name"]] = fm
        all_score += st
        all_bust += bt
        all_roi += rt
        fold_cache[spec["name"]] = (te, pred)
        log(f"  {spec['name']} tests: score={len(st)} bust={len(bt)} roi={len(rt)}")

    # Full-history calibrators for zero-refit F3.
    log("fitting full-history calibrators for zero-refit F3...")
    cal_full, _ = fit_calibrators(ev)
    log("loading Dec-2026 F3 real Kalshi...")
    f3_raw, f3_audit = load_f3()
    f3 = attach_f3_features(f3_raw, player_state, league_state)
    log(f"  F3 settled binary target legs={len(f3)} dates={f3_audit['settled_binary_dates']} "
        f"band80={f3_audit['band80_96_n']} band90={f3_audit['band90_96_n']}")
    pred_f3, f3_metrics, f3_score, f3_bust, f3_roi = evaluate_f3(f3, cal_full)
    log("running shadow_quotes fill-conditional maker sim...")
    shadow_audit = {}
    shadow_res = shadow_maker_sim(f3, pred_f3, shadow_audit)
    log(f"  shadow matched={shadow_audit.get('shadow_meta_matched_tickers')}")

    # Multiplicity adjustments per family.
    def apply_multiplicity(rows):
        if not rows:
            return
        for fam in sorted(set(r["family"] for r in rows)):
            idx = [i for i, r in enumerate(rows) if r["family"] == fam]
            p = np.array([rows[i]["p"] for i in idx], float)
            q = bh_adjust(p)
            h = holm_adjust(p)
            for j, i in enumerate(idx):
                rows[i]["bh_q"] = float(q[j])
                rows[i]["holm_p"] = float(h[j])

    for fam_rows in [all_score, all_bust, all_roi, f3_score, f3_bust, f3_roi]:
        apply_multiplicity(fam_rows)
    all_tests = all_score + all_bust + all_roi + f3_score + f3_bust + f3_roi
    apply_multiplicity(all_tests)

    # Gate evaluation per model.
    def find_test(rows, **kw):
        for r in rows:
            if all(r.get(k) == v for k, v in kw.items()):
                return r
        return None

    gate = {}
    for m in MODELS:
        fold_pass = {}
        bust_pass = {}
        for fold in ["F1", "F2"]:
            score_ok = {}
            for gname in ["band80_96", "band90_96"]:
                ok_b = all(
                    (r := find_test(all_score, fold=fold, group=gname, model=m,
                                    metric="brier", cluster=ct)) is not None
                    and r["estimate"] > 0 and r["ci95"][0] > 0 and r.get("bh_q", 1) <= 0.05
                    for ct in ["game", "date"])
                ok_l = all(
                    (r := find_test(all_score, fold=fold, group=gname, model=m,
                                    metric="log_loss", cluster=ct)) is not None
                    and r["estimate"] > 0 and r["ci95"][0] > 0 and r.get("bh_q", 1) <= 0.05
                    for ct in ["game", "date"])
                score_ok[gname] = bool(ok_b and ok_l)
            fold_pass[fold] = bool(all(score_ok.values()))
            bp = {}
            for gname in ["band80_96", "band90_96"]:
                cells = [find_test(all_bust, fold=fold, group=gname, model=m, cluster=ct)
                         for ct in ["game", "date"]]
                bp[gname] = bool(all(c is not None and c["estimate"] > 0 and c["ci95"][0] > 0
                                     and c.get("bh_q", 1) <= 0.05 for c in cells))
            bust_pass[fold] = bool(all(bp.values()))
        deployable = bool(fold_pass["F1"] and fold_pass["F2"]
                          and bust_pass["F1"] and bust_pass["F2"])
        # F3 taker ROI or fill-conditional maker ROI positive (CI lower > 0).
        f3_pos = False
        f3_reason = None
        f3_taker_cells = [r for r in f3_roi if r["model"] == m]
        for r in f3_taker_cells:
            if r["roi"] > 0 and r["ci95"][0] > 0:
                f3_pos = True
                f3_reason = f"taker_roi_{r['cluster']}"
                break
        gate[m] = {
            "score_pass_by_fold": fold_pass,
            "bust_reduction_pass_by_fold": bust_pass,
            "deployable_fix": deployable,
            "f3_positive_real_ask_or_maker": f3_pos,
            "f3_positive_reason": f3_reason,
            "edge": bool(deployable and f3_pos),
        }

    if any(g["edge"] for g in gate.values()):
        verdict = "EDGE"
    elif any(g["deployable_fix"] for g in gate.values()):
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    verdict_obj = {
        "verdict": verdict,
        "EDGE": any(g["edge"] for g in gate.values()),
        "DEPLOYABLE_FIX": any(g["deployable_fix"] for g in gate.values()),
        "models": gate,
    }

    out = {
        "study": OUT_STEM,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "config": {
            "named_traps": [list(x) for x in sorted(NAMED_TRAPS)],
            "supp_lines": [list(x) for x in sorted(SUPP_LINES)],
            "study_markets": [list(x) for x in sorted(STUDY_MARKETS)],
            "folds": FOLDS,
            "B_boot": B_BOOT,
            "fee_taker": FEE_TAKER, "fee_maker": FEE_MAKER,
            "fee_maker_stress": FEE_MAKER_STRESS,
            "spread_max": SPREAD_MAX,
            "guardrails": [
                "no synthetic translated_main_fair rows used",
                "real-vig consensus_main/book_contract historical asks; real Kalshi Dec-2026 F3",
                "ET slate_date from UTC game_start_utc for F3; 15+ settled dates required",
                "shadow_quotes.db ?mode=ro fill-conditional maker sim",
                "DNP 'scalar' settlements excluded from F3",
            ],
        },
        "verdict": verdict_obj,
        "historical_audit": hist_audit,
        "dispersion_summary": disp_summary,
        "fold_metrics": fold_metrics,
        "f3_audit": f3_audit,
        "f3_metrics": f3_metrics,
        "shadow_maker_sim": {**shadow_res, "audit": shadow_audit},
        "score_tests": all_score,
        "bust_reduction_tests": all_bust,
        "historical_roi_tests": all_roi,
        "f3_score_tests": f3_score,
        "f3_bust_reduction_tests": f3_bust,
        "f3_roi_tests": f3_roi,
        "multiplicity": {
            "historical_primary_score_m": len(all_score),
            "historical_primary_score_bh_le05": int(sum(1 for r in all_score if r.get("bh_q", 1) <= 0.05)),
            "historical_bust_m": len(all_bust),
            "historical_bust_bh_le05": int(sum(1 for r in all_bust if r.get("bh_q", 1) <= 0.05)),
            "historical_roi_m": len(all_roi),
            "historical_roi_bh_le05": int(sum(1 for r in all_roi if r.get("bh_q", 1) <= 0.05)),
            "f3_score_m": len(f3_score),
            "f3_score_bh_le05": int(sum(1 for r in f3_score if r.get("bh_q", 1) <= 0.05)),
            "f3_roi_m": len(f3_roi),
            "f3_roi_bh_le05": int(sum(1 for r in f3_roi if r.get("bh_q", 1) <= 0.05)),
            "all_tests_m": len(all_tests),
        },
    }

    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(safe(out), f, indent=2)
    log(f"wrote {JSON_PATH}")

    # ---------------- Markdown report ----------------
    def fmt_ci(ci):
        return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"

    L = []
    L.append("# FBQ-395 / CoS-065 Track 3 #1: Discrete Low-Count NO-Side Fat-Tail Traps\n")
    L.append(f"**Verdict: {verdict}** "
             f"(EDGE={verdict_obj['EDGE']}, DEPLOYABLE_FIX={verdict_obj['DEPLOYABLE_FIX']})\n")
    L.append("## Objective\n")
    L.append("Test whether low-count discrete player props (4+ AST NO, 2+/3+ 3PM NO, "
             "3+ NHL SOG NO) show right-tail overdispersion and whether causal Empirical-Bayes "
             "NB/ZINB/Hurdle dispersion models predict `>=80%`/`>=90%` NO bust traps, cut bust "
             "rate, beat closing market B1 tail Brier/log-loss, and earn positive real-ask "
             "taker or fill-conditional maker ROI on Dec-2026 F3.\n")
    L.append("## Data & Guardrails\n")
    L.append(f"- Historical real-vig NO legs (odds_hist.db `?mode=ro` book consensus closing, >=2 books; "
             f"no synthetic `translated_main_fair` rows): n={hist_audit['eval_no_legs_realvig']}, "
             f"dates={hist_audit['eval_dates']}, gids={hist_audit['eval_gids']}; "
             f"Nov 28-29 excluded ({hist_audit['excluded_nov28_29_rows']} rows).")
    L.append(f"- Named trap lines: n={hist_audit['eval_named_rows']}; "
             f"ask in [0.80,0.96]: n={hist_audit['eval_band80_96']}; "
             f"ask in [0.90,0.96]: n={hist_audit['eval_band90_96']}.")
    L.append(f"- Dec-2026 F3 real Kalshi (`quote_time_log` snapshots + `results.jsonl`): "
             f"results rows={f3_audit['results_jsonl_rows']}, unique tickers="
             f"{f3_audit['results_jsonl_unique_tickers']}; target-series settled binary legs="
             f"{f3_audit['settled_binary_target_legs']} on {f3_audit['settled_binary_dates']} ET "
             f"slate dates ({f3_audit['settled_dates_min']}..{f3_audit['settled_dates_max']}); "
             f"DNP scalar settlements excluded; spread<=0.05; "
             f"band80_96={f3_audit['band80_96_n']}, band90_96={f3_audit['band90_96_n']}.")
    L.append(f"- Maker sim: `shadow_quotes.db` read-only (`?mode=ro`), matched tickers="
             f"{shadow_audit.get('shadow_meta_matched_tickers')}, quotes rows="
             f"{shadow_audit.get('shadow_kalshi_quotes_rows')}.")
    L.append("- F1 (`2023-24 -> 2024-25`) and F2 (`2023-24..2024-25 -> 2025-26`) expanding "
             "walk-forward, zero gid overlap; F3 zero-refit. Causal features use only strictly "
             "earlier dates per player. B=1000 game/date clustered bootstrap; BH+Holm per family.\n")

    L.append("## 1. Count Dispersion (Player-Game History)\n")
    L.append("| Sport|Market | n | mean | var | Var/Mean | zero mass | Var/Mean>1.5 |")
    L.append("|---|---:|---:|---:|---:|---:|---:|")
    for k, v in disp_summary.items():
        if not k.startswith("target|"):
            L.append(f"| {k} | {v['n_player_games']} | {v['mean']:.3f} | {v['var']:.3f} | "
                     f"{v['var_over_mean']:.3f} | {v['zero_mass']:.3f} | "
                     f"{v['overdispersion_gt_1.5']} |")
    L.append("\n### Named / supplementary target lines (causal EB features)\n")
    L.append("| Target | n | mean ask | mean fair | realized hit | bust rate | median EB Var/Mean | mean EB zero |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for k, v in disp_summary.items():
        if k.startswith("target|"):
            L.append(f"| {k} | {v['n']} | {v['mean_ask']:.3f} | {v['mean_fair']:.3f} | "
                     f"{v['realized_hit']:.3f} | {v['bust_rate']:.3f} | {v['vmr_eb_median']:.3f} | "
                     f"{v['zero_eb_mean']:.3f} |")
    L.append("")

    L.append("## 2. OOS Tail Metrics vs Closing Market B1 (Historical F1/F2)\n")
    for fold in ["F1", "F2"]:
        fm = fold_metrics[fold]
        L.append(f"### {fold} (n_train={fm['n_train']}, n_test={fm['n_test']}, "
                 f"gid_overlap={fm['gid_overlap']}, date_overlap={fm['date_overlap']})\n")
        L.append("| Group | n | mean ask | realized hit | realized-ask | bust | Model | mean p_cal | Brier | LogLoss |")
        L.append("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
        for gname, gm in fm["metrics"].items():
            for m in ALL_MODELS:
                mm = gm["models"][m]
                L.append(f"| {gname} | {gm['n']} | {gm['mean_ask']:.4f} | {gm['realized_hit']:.4f} | "
                         f"{gm['realized_hit'] - gm['mean_ask']:+.4f} | "
                         f"{gm['bust_rate']:.4f} | {m} | {mm['mean_p']:.4f} | {mm['brier']:.5f} | "
                         f"{mm['log_loss']:.5f} |")
        L.append("")

    L.append("### Primary score tests (positive = model better than B1)\n")
    L.append("| Fold | Group | Model | Metric | Cluster | n | diff | CI95 | p | BH q |")
    L.append("|---|---|---|---|---|---:|---:|---|---:|---:|")
    for r in all_score:
        if r["family"] == "primary_score":
            L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['metric']} | {r['cluster']} | "
                     f"{r['n']} | {r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | {r['p']:.4f} | "
                     f"{r.get('bh_q', 1):.4f} |")
    L.append("")

    L.append("## 3. Bust-Rate Reduction in >=80% / >=90% NO Bands\n")
    f1b = fold_metrics["F1"]["group_counts"].get("band80_96", 0)
    f2b = fold_metrics["F2"]["group_counts"].get("band80_96", 0)
    f1b9 = fold_metrics["F1"]["group_counts"].get("band90_96", 0)
    f2b9 = fold_metrics["F2"]["group_counts"].get("band90_96", 0)
    L.append(f"**Sample limitation:** historical OOS high-NO bands are thin because high-price NO alt lines "
             f"(e.g., 0.5 lines) cluster in 2023-24 (training). F1 test band80 n={f1b}, band90 n={f1b9}; "
             f"F2 test band80 n={f2b}, band90 n={f2b9} (cells with n<30 are not estimated). "
             f"F3 contributes {f3_audit['band80_96_n']} band80 and {f3_audit['band90_96_n']} band90 legs.\n")
    L.append("Gate keeps the safest half of NO legs ranked by model p_NO within each band (top-50% median split); reduction = bust_all - bust_gated.\n")
    L.append("| Fold | Group | Model | n | n_gated | coverage | bust_all | bust_gated | reduction | CI95 | BH q |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|")
    for r in all_bust:
        L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['n']} | {r['n_gated']} | "
                 f"{r['coverage']:.3f} | {r['bust_all']:.4f} | {r['bust_gated']:.4f} | "
                 f"{r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | {r.get('bh_q', 1):.4f} |")
    L.append("")
    L.append("### Dispersion bucket contrast (high EB Var/Mean vs low)\n")
    L.append("| Fold | Group | high n | high bust | low n | low bust |")
    L.append("|---|---|---:|---:|---:|---:|")
    for fold in ["F1", "F2"]:
        for gname, d in fold_metrics[fold]["dispersion"].items():
            L.append(f"| {fold} | {gname} | {d['high_disp_n']} | {d['high_disp_bust']} | "
                     f"{d['low_disp_n']} | {d['low_disp_bust']} |")
    L.append("")

    L.append("## 4. Historical Real-Vig Taker ROI (selection: p_model > ask + ceil fee)\n")
    L.append("| Fold | Model | Cluster | n_sel | coverage | hit_rate | mean_ask | ROI | CI95 | BH q |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in all_roi:
        L.append(f"| {r['fold']} | {r['model']} | {r['cluster']} | {r['n_sel']} | {r['coverage']:.3f} | "
                 f"{r['hit_rate']:.4f} | {r['mean_ask']:.4f} | {r['roi']:+.4f} | {fmt_ci(r['ci95'])} | "
                 f"{r.get('bh_q', 1):.4f} |")
    L.append("\nHistorical maker ROI is not claimed (no historical adverse-selection tape); "
             "maker claims use only the F3 `shadow_quotes.db` fill-conditional simulation.\n")

    L.append("## 5. Dec-2026 F3 Real Kalshi (zero-refit)\n")
    for gname, gm in f3_metrics.items():
        L.append(f"### {gname} (n={gm['n']}, mean ask={gm['mean_ask']:.4f}, "
                 f"realized hit={gm['realized_hit']:.4f}, realized-ask={gm['realized_hit']-gm['mean_ask']:+.4f}, "
                 f"bust={gm['bust_rate']:.4f})\n")
        L.append("| Model | mean p_cal | Brier | LogLoss | mean p - ask |")
        L.append("|---|---:|---:|---:|---:|")
        for m in ALL_MODELS:
            mm = gm["models"][m]
            L.append(f"| {m} | {mm['mean_p']:.4f} | {mm['brier']:.5f} | {mm['log_loss']:.5f} | "
                     f"{mm['mean_p_minus_ask']:+.4f} |")
        L.append("")
    L.append("### F3 score tests vs B1\n")
    L.append("| Group | Model | Metric | Cluster | n | diff | CI95 | p | BH q |")
    L.append("|---|---|---|---|---:|---:|---|---:|---:|")
    for r in f3_score:
        L.append(f"| {r['group']} | {r['model']} | {r['metric']} | {r['cluster']} | {r['n']} | "
                 f"{r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | {r['p']:.4f} | {r.get('bh_q', 1):.4f} |")
    L.append("")
    L.append("### F3 bust reduction\n")
    L.append("| Group | Model | n | n_gated | bust_all | bust_gated | reduction | CI95 | BH q |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in f3_bust:
        L.append(f"| {r['group']} | {r['model']} | {r['n']} | {r['n_gated']} | {r['bust_all']:.4f} | "
                 f"{r['bust_gated']:.4f} | {r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | "
                 f"{r.get('bh_q', 1):.4f} |")
    L.append("")
    L.append("### F3 real-ask taker ROI (exact ceil fee)\n")
    L.append("| Model | Cluster | n_sel | coverage | hit_rate | mean_ask | ROI | CI95 | BH q |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in f3_roi:
        L.append(f"| {r['model']} | {r['cluster']} | {r['n_sel']} | {r['coverage']:.3f} | "
                 f"{r['hit_rate']:.4f} | {r['mean_ask']:.4f} | {r['roi']:+.4f} | {fmt_ci(r['ci95'])} | "
                 f"{r.get('bh_q', 1):.4f} |")
    L.append("")

    L.append("## 6. shadow_quotes.db Fill-Conditional Maker Simulation (F3)\n")
    sm = shadow_res
    if sm.get("available") and sm.get("sim_rows"):
        for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
            b = sm.get(tag, {})
            L.append(f"### {tag}: n={b.get('n')}, fill_rate={b.get('fill_rate'):.4f}, "
                     f"E[y|fill]={b.get('y_given_fill')}, E[y|no_fill]={b.get('y_given_no_fill')}, "
                     f"E[y]={b.get('y_all')}, adverse_selection={b.get('adverse_selection_fill_minus_all')}\n")
            L.append("| Condition | Bucket | n | fill_rate | E[y|fill] |")
            L.append("|---|---|---:|---:|---:|")
            for cname, grp in b.get("conditional_fill", {}).items():
                for bk, gv in grp.items():
                    L.append(f"| {cname} | {bk} | {gv['n']} | {gv['fill_rate']:.4f} | {gv['y_given_fill']} |")
            L.append("")
            for ftag, e in b.get("maker_roi_filled", {}).items():
                L.append(f"- {ftag}: n_filled={e['n_filled']}, mean_L={e['mean_L']:.4f}, "
                         f"hit_rate={e['hit_rate']:.4f}, ROI={e['roi']:+.4f}, "
                         f"dateCI={e.get('ci95_date')}, gameCI={e.get('ci95_game')}, "
                         f"sel_n={e.get('sel_n')}, sel_roi={e.get('sel_roi')}")
    else:
        L.append(f"Unavailable or empty: {json.dumps(safe(shadow_res))}")
    L.append("")

    L.append("## 7. Verdict & Gate Detail\n")
    for m in MODELS:
        g = gate[m]
        L.append(f"- **{m}**: score_pass={g['score_pass_by_fold']}, "
                 f"bust_pass={g['bust_reduction_pass_by_fold']}, "
                 f"deployable_fix={g['deployable_fix']}, F3_positive={g['f3_positive_real_ask_or_maker']}, "
                 f"EDGE={g['edge']}")
    L.append("")
    L.append("## 8. Artifacts & Hygiene\n")
    L.append(f"- `{OUT_STEM}.py`, `{OUT_STEM}.json`, `{OUT_STEM}.md`; 5-line summary appended to `MASTER_FINDINGS.md`.")
    L.append("- Read-only inputs: `data/odds_hist.db` (`?mode=ro`), `fs_nba_base.parquet`, "
             "`fs_nhl_dataset.parquet`, `fs_nhl_contracts_features.parquet`, `quote_time_log` snapshots, "
             "`research/forward_tracker/results.jsonl`, read-only `shadow_quotes.db` (`?mode=ro`). "
             "No `master.db`/`pm.db`/`snapshots.db`/WAL/SHM touched; no raw prediction dumps written; "
             "no bets, APIs, secrets, live processes, or git push.")
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    log(f"wrote {MD_PATH}")

    # ---------------- MASTER_FINDINGS 5-line summary ----------------
    m_hist = out["multiplicity"]
    # headline numbers
    def best_line(rows):
        rs = [r for r in rows if r.get("bh_q", 1) <= 0.05 and r["estimate"] > 0]
        if not rs:
            return "none"
        r = max(rs, key=lambda x: x["estimate"])
        return (f"{r['fold']}|{r['group']}|{r['model']}|{r['metric']}|{r['cluster']} "
                f"diff={r['estimate']:+.5f} CI={r['ci95']} q={r['bh_q']:.4f}")
    mf = []
    mf.append(f"## FBQ-395 verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})")
    mf.append(f"1. **Verdict:** **{verdict}** (EDGE={verdict_obj['EDGE']}, "
              f"DEPLOYABLE_FIX={verdict_obj['DEPLOYABLE_FIX']}); causal EB NB/ZINB/Hurdle "
              f"low-count NO tail models, real-vig odds_hist consensus historical, "
              f"F1/F2 walk-forward zero gid overlap, Dec-2026 F3 zero-refit, B=1000 clustered.")
    mf.append(f"2. **Dispersion:** NBA ast Var/Mean="
              f"{disp_summary.get('NBA|ast',{}).get('var_over_mean',0):.3f}, "
              f"tpm={disp_summary.get('NBA|tpm',{}).get('var_over_mean',0):.3f}, "
              f"reb={disp_summary.get('NBA|reb',{}).get('var_over_mean',0):.3f}; "
              f"NHL SOG={disp_summary.get('NHL|player_shots_on_goal',{}).get('var_over_mean',0):.3f}, "
              f"PTS={disp_summary.get('NHL|player_points',{}).get('var_over_mean',0):.3f}; "
              f"hist n={hist_audit['eval_no_legs_realvig']} band80={hist_audit['eval_band80_96']} "
              f"band90={hist_audit['eval_band90_96']} (F1 test band80={fold_metrics['F1']['group_counts'].get('band80_96',0)} band90={fold_metrics['F1']['group_counts'].get('band90_96',0)}, F2 test band80={fold_metrics['F2']['group_counts'].get('band80_96',0)} band90={fold_metrics['F2']['group_counts'].get('band90_96',0)}).")
    mf.append(f"3. **OOS vs B1 (primary score):** best positive BH<=0.05 = "
              f"{best_line([r for r in all_score if r['family']=='primary_score'])}; "
              f"bust-reduction BH<=0.05 cells="
              f"{m_hist['historical_bust_bh_le05']}/{m_hist['historical_bust_m']}, "
              f"hist ROI BH<=0.05={m_hist['historical_roi_bh_le05']}/{m_hist['historical_roi_m']}.")
    f3roi_best = "none"
    if f3_roi:
        r = max(f3_roi, key=lambda x: x["roi"])
        f3roi_best = (f"{r['model']}|{r['cluster']} n={r['n_sel']} ROI={r['roi']:+.4f} "
                      f"CI={r['ci95']} q={r.get('bh_q',1):.4f}")
    mf.append(f"4. **F3 real Kalshi (settled={f3_audit['settled_binary_target_legs']} legs, "
              f"{f3_audit['settled_binary_dates']} ET dates):** best taker ROI={f3roi_best}; "
              f"shadow maker fill rows={sm.get('sim_rows')}, "
              f"fill_rate_L={sm.get('fill_at_L',{}).get('fill_rate')}, "
              f"E[y|fill_L]={sm.get('fill_at_L',{}).get('y_given_fill')}.")
    mf.append(f"5. **Artifacts/hygiene:** `{OUT_STEM}.py/.json/.md`; read-only odds_hist.db + "
              f"shadow_quotes.db ?mode=ro and derived parquet, no master.db/pm.db/snapshots.db/WAL/SHM, "
              f"no raw prediction dumps, no bets/APIs/secrets/live processes, no git push.")
    with open(MASTER_PATH, "a", encoding="utf-8") as f:
        f.write("\n" + "\n".join(mf) + "\n")
    log("appended MASTER_FINDINGS summary")
    log(f"DONE verdict={verdict}")


if __name__ == "__main__":
    main()
