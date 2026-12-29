#!/usr/bin/env python3
"""FBQ-398 / CoS-065 Track 3 #4: Quantile Regression & EVT-GPD Tail-Bust Classifier.

Research only. Read-only derived inputs; read-only SQLite only on
data/odds_hist.db and research/line_movement/shadow_logger/shadow_quotes.db via
?mode=ro. No live APIs, no bets, no secrets, no writes outside this folder.

Hypothesis: Mean-focused models misprice extreme 5-20% bust probabilities in
>=80%/>=90% YES and NO legs because tail shape (GPD xi, lower-quantile pinball
loss) varies by stat family, player variance, and line distance. A causal
EVT-GPD + multi-quantile tail-bust classifier with Venn-Abers upper bust bounds
isolates the safest tail subset and beats closing market B1.

Outputs:
  fbq398_cos065_quantile_evt_extreme_tail_bust_classifier.json
  fbq398_cos065_quantile_evt_extreme_tail_bust_classifier.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import sqlite3
import zlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from scipy.stats import genpareto
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_DB = os.path.join(ROOT, "research", "line_movement", "shadow_logger", "shadow_quotes.db")
OUT_STEM = "fbq398_cos065_quantile_evt_extreme_tail_bust_classifier"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")

SEED = 3982026
B_BOOT = 1000
BAD_MMDD = {"11-28", "11-29"}
FEE_TAKER = 0.07
FEE_MAKER = 0.0
FEE_MAKER_STRESS = 0.0175
SPREAD_MAX = 0.05
MIN_SEL = 20
TAUS = [0.05, 0.10, 0.15, 0.85, 0.90, 0.95]
REALVIG_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
BANNED_SOURCES = ["translated_main_fair"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
]
MODELS = ["EVT", "QR", "EVT_QR"]
ALL_MODELS = ["B1"] + MODELS
CATS = [
    "NBA|ast", "NBA|pts", "NBA|reb", "NBA|tpm",
    "NHL|player_points", "NHL|player_shots_on_goal",
    "NFL|player_receptions", "NFL|player_reception_yds", "NFL|player_rush_yds",
    "NCAAB|moneyline", "NCAAB|spread", "NCAAB|total",
]
SERIES_MAP = {
    "KXNBA3PT": ("NBA", "tpm"),
    "KXNBAAST": ("NBA", "ast"),
    "KXNBAREB": ("NBA", "reb"),
    "KXNBAPTS": ("NBA", "pts"),
    "KXNHLPTS": ("NHL", "player_points"),
    "KXNCAAMBGAME": ("NCAAB", "moneyline"),
    "KXNCAAMBSPREAD": ("NCAAB", "spread"),
    "KXNCAAMBTOTAL": ("NCAAB", "total"),
}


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


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def cluster_codes(vals):
    codes, uniq = pd.factorize(pd.Series(vals))
    return np.asarray(codes, dtype=np.int64), len(uniq)


def boot_idx(k, seed):
    rng = np.random.default_rng(seed)
    return rng.integers(0, k, size=(B_BOOT, k))


def boot_pair_diff(diff, codes, k, idx):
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


def boot_bust_sel(hit, sel, codes, k, idx):
    bust = 1.0 - np.asarray(hit, float)
    ba = np.bincount(codes, weights=bust, minlength=k)
    ca = np.bincount(codes, minlength=k).astype(float)
    m = sel.astype(bool)
    bs = np.bincount(codes[m], weights=bust[m], minlength=k)
    cs = np.bincount(codes[m], minlength=k).astype(float)
    numa = ba[idx].sum(axis=1)
    dena = ca[idx].sum(axis=1)
    nums = bs[idx].sum(axis=1)
    dens = cs[idx].sum(axis=1)
    ok = (dena > 0) & (dens > 0)
    est = np.full(idx.shape[0], np.nan)
    est[ok] = numa[ok] / dena[ok] - nums[ok] / dens[ok]
    est = est[np.isfinite(est)]
    obs = float(bust.mean() - bust[m].mean()) if m.any() else float("nan")
    if len(est) == 0:
        return obs, [float("nan"), float("nan")], float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, [float(lo), float(hi)], float(min(1.0, pv))


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = str(s).lower().strip()
    s = s.replace("'", "").replace(".", "").replace("-", " ").replace("’", "")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


# =====================================================================
# Causal player outcome history (for player variance / line distance)
# =====================================================================
def build_outcome_panel():
    rows = []
    # NBA
    nb = pd.read_parquet(os.path.join(RUN, "fs_nba_base.parquet"),
                         columns=["player", "date_et", "stat", "actual"])
    nb = nb[nb["stat"].isin(["ast", "pts", "reb", "tpm"])].copy()
    nb["date"] = nb["date_et"].astype(str)
    nb["pk"] = nb["player"].map(norm_name)
    a = nb[["date", "pk", "stat", "actual"]].copy()
    a["sport"] = "NBA"
    a["market"] = a["stat"]
    rows.append(a[["sport", "market", "pk", "date", "actual"]])

    # NHL
    nh = pd.read_parquet(os.path.join(RUN, "fs_nhl_dataset.parquet"),
                         columns=["pid", "date", "y_points", "y_sog"])
    nc = pd.read_parquet(os.path.join(RUN, "fs_nhl_contracts_features.parquet"),
                         columns=["pid", "player"])
    pmap = nc.drop_duplicates("pid").set_index("pid")["player"].to_dict()
    nh["player"] = nh["pid"].astype(str).map(pmap)
    nh = nh[nh["player"].notna()].copy()
    nh["pk"] = nh["player"].map(norm_name)
    nh["date"] = nh["date"].astype(str)
    a = nh[["date", "pk", "y_points"]].rename(columns={"y_points": "actual"})
    a["sport"] = "NHL"
    a["market"] = "player_points"
    rows.append(a[["sport", "market", "pk", "date", "actual"]])
    b = nh[["date", "pk", "y_sog"]].rename(columns={"y_sog": "actual"})
    b["sport"] = "NHL"
    b["market"] = "player_shots_on_goal"
    rows.append(b[["sport", "market", "pk", "date", "actual"]])

    # NFL
    nf = pd.read_parquet(os.path.join(RUN, "fs_nfl_dataset.parquet"),
                         columns=["player_name", "date", "receptions", "receiving_yards", "rushing_yards"])
    nf["pk"] = nf["player_name"].map(norm_name)
    nf["date"] = nf["date"].astype(str)
    for col, mk in [("receptions", "player_receptions"),
                    ("receiving_yards", "player_reception_yds"),
                    ("rushing_yards", "player_rush_yds")]:
        a = nf[["date", "pk", col]].rename(columns={col: "actual"})
        a["sport"] = "NFL"
        a["market"] = mk
        rows.append(a[["sport", "market", "pk", "date", "actual"]])

    out = pd.concat(rows, ignore_index=True)
    out["actual"] = pd.to_numeric(out["actual"], errors="coerce")
    out = out[np.isfinite(out["actual"])].copy()
    out = out[(out["pk"] != "") & (out["date"] <= "2026-06-30")].copy()
    out = out.drop_duplicates(["sport", "market", "pk", "date"])
    out = out.sort_values("date").reset_index(drop=True)
    return out


class PlayerState:
    def __init__(self):
        self.n = 0
        self.sum = 0.0
        self.sq = 0.0
        self.zero = 0

    def update(self, x):
        x = float(x)
        self.n += 1
        self.sum += x
        self.sq += x * x
        if x == 0:
            self.zero += 1

    def stats(self):
        n = self.n
        if n <= 0:
            return None
        mean = self.sum / n
        var = max((self.sq - self.sum * self.sum / n) / (n - 1), 0.0) if n > 1 else 0.0
        return n, mean, math.sqrt(var), self.zero / n


def attach_causal_prior_features(legs, outcomes):
    """Attach strictly-prior player n/mean/sd/zero using outcomes with date < leg date."""
    legs = legs.copy()
    legs["pk"] = legs["player_key"].map(norm_name)
    legs["date"] = legs["date"].astype(str)
    # unique leg date/key
    uniq = legs[["sport", "market", "pk", "date"]].drop_duplicates()
    uniq = uniq.sort_values("date")
    odates = outcomes["date"].to_numpy()
    onames = outcomes[["sport", "market", "pk", "actual"]].to_numpy()
    states = {}
    ptr = 0
    no = len(outcomes)
    rec = {}
    for r in uniq.itertuples(index=False):
        d = r.date
        while ptr < no and odates[ptr] < d:
            sp = onames[ptr][0]
            mk = onames[ptr][1]
            pk = onames[ptr][2]
            act = onames[ptr][3]
            key = (sp, mk, pk)
            st = states.get(key)
            if st is None:
                st = PlayerState()
                states[key] = st
            st.update(act)
            ptr += 1
        st = states.get((r.sport, r.market, r.pk))
        if st is None:
            rec[(r.sport, r.market, r.pk, d)] = (0, None, None, None)
        else:
            rec[(r.sport, r.market, r.pk, d)] = st.stats() or (0, None, None, None)
    keys = list(zip(legs["sport"], legs["market"], legs["pk"], legs["date"]))
    vals = [rec.get(k, (0, None, None, None)) for k in keys]
    legs["prior_n"] = [v[0] for v in vals]
    legs["prior_mean"] = [v[1] for v in vals]
    legs["prior_sd"] = [v[2] for v in vals]
    legs["prior_zero"] = [v[3] for v in vals]
    legs = legs.drop(columns=["pk"]).reset_index(drop=True)
    return legs, states


def attach_final_prior_features(legs, outcomes):
    """Attach prior features for F3 using all historical player states (< 2026-07-01)."""
    legs = legs.copy()
    legs["pk"] = legs["player_key"].map(norm_name)
    st = {}
    for r in outcomes.itertuples(index=False):
        key = (r.sport, r.market, r.pk)
        s = st.get(key)
        if s is None:
            s = PlayerState()
            st[key] = s
        s.update(r.actual)
    keys = list(zip(legs["sport"], legs["market"], legs["pk"]))
    vals = []
    for k in keys:
        s = st.get(k)
        vals.append(s.stats() if (s is not None and s.n > 0) else (0, None, None, None))
    legs["prior_n"] = [v[0] for v in vals]
    legs["prior_mean"] = [v[1] for v in vals]
    legs["prior_sd"] = [v[2] for v in vals]
    legs["prior_zero"] = [v[3] for v in vals]
    legs = legs.drop(columns=["pk"]).reset_index(drop=True)
    return legs


# =====================================================================
# Historical real-vig legs
# =====================================================================
def load_historical(outcomes):
    cols = ["sport", "season", "date", "gid", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "actual", "price_source"]
    d = pd.read_parquet(LEGS_PATH, columns=cols)
    audit = {"raw_rows": int(len(d))}
    audit["price_source_counts_raw"] = {k: int(v) for k, v in d["price_source"].value_counts().items()}
    audit["translated_main_fair_excluded_rows"] = int(d["price_source"].isin(BANNED_SOURCES).sum())
    d = d[d["price_source"].isin(REALVIG_SOURCES)].copy()
    audit["realvig_rows"] = int(len(d))
    audit["price_source_counts_realvig"] = {k: int(v) for k, v in d["price_source"].value_counts().items()}
    d = d[d["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()
    for c in ["line", "ask", "fair", "hit", "alt_dist"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d = d[np.isfinite(d["line"]) & np.isfinite(d["ask"]) & np.isfinite(d["fair"])
          & np.isfinite(d["hit"]) & np.isfinite(d["alt_dist"])].copy()
    d = d[(d["ask"] > 0) & (d["ask"] < 1) & (d["fair"] > 0) & (d["fair"] < 1)].copy()
    d["date"] = d["date"].astype(str)
    bad = pd.Series(d["date"]).str[5:].isin(BAD_MMDD).to_numpy()
    d = d[~bad].copy()
    audit["nov28_29_excluded_rows"] = int(bad.sum())
    d["gid"] = d["gid"].astype(str)
    d["side"] = d["side"].astype(str).str.upper()
    d["side_yes"] = (d["side"] == "YES").astype(int)
    d["hit"] = (d["hit"] > 0.5).astype(int)
    d["sport_market"] = d["sport"] + "|" + d["market"]
    d, _states = attach_causal_prior_features(d, outcomes)
    d["has_prior"] = (d["prior_n"] >= 3).astype(int)
    d["z_line_prior"] = np.where(
        d["has_prior"] == 1,
        np.clip((d["line"] - d["prior_mean"]) / np.maximum(d["prior_sd"], 1e-3), -5, 5), 0.0)
    audit["eval_rows"] = int(len(d))
    audit["eval_dates"] = int(d["date"].nunique())
    audit["eval_gids"] = int(d["gid"].nunique())
    audit["eval_seasons"] = {k: int(v) for k, v in d["season"].value_counts().sort_index().items()}
    audit["band80_all"] = int(((d["ask"] >= 0.80) & (d["ask"] < 0.99)).sum())
    audit["band90_all"] = int(((d["ask"] >= 0.90) & (d["ask"] < 0.99)).sum())
    audit["band80_by_side"] = {
        "YES": int(((d["ask"] >= 0.80) & (d["ask"] < 0.99) & (d["side"] == "YES")).sum()),
        "NO": int(((d["ask"] >= 0.80) & (d["ask"] < 0.99) & (d["side"] == "NO")).sum()),
    }
    audit["band90_by_side"] = {
        "YES": int(((d["ask"] >= 0.90) & (d["ask"] < 0.99) & (d["side"] == "YES")).sum()),
        "NO": int(((d["ask"] >= 0.90) & (d["ask"] < 0.99) & (d["side"] == "NO")).sum()),
    }
    audit["by_season_side_band80"] = (
        d[(d["ask"] >= 0.80) & (d["ask"] < 0.99)]
        .groupby(["season", "side"]).size().unstack(fill_value=0)
        .apply(lambda col: {str(k): int(v) for k, v in col.items()}, axis=0).to_dict())
    return d, audit


# =====================================================================
# Dec-2026 F3 real Kalshi
# =====================================================================
F3_COLS = ["snapshot_ts_utc", "series", "ticker", "line", "game_key", "game_start_utc",
           "minutes_to_tip", "pregame", "side", "bid", "ask", "ask_valid",
           "no_bid", "no_ask", "yes_bid", "yes_ask", "player", "model_p", "model_status"]


def load_f3(outcomes):
    res_map = {}
    with open(RESULTS_PATH, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            if isinstance(r, dict) and r.get("ticker"):
                res_map[r["ticker"]] = r
    res_binary = {t: r for t, r in res_map.items() if r.get("result") in ("yes", "no")}
    files = sorted(glob.glob(SNAP_GLOB))
    audit = {"snapshot_files": len(files), "results_jsonl_rows": len(res_map),
             "results_binary_tickers": len(res_binary)}
    ticker_set = set(res_binary.keys())
    chunks = []
    for fi, fp in enumerate(files):
        try:
            x = pd.read_parquet(fp, columns=F3_COLS)
        except Exception:
            continue
        x = x[x["ticker"].isin(ticker_set)]
        if len(x) == 0:
            continue
        x = x[x["series"].isin(list(SERIES_MAP.keys()))]
        if len(x) == 0:
            continue
        x = x[(x["side"] == "yes") | (x["side"] == "no")]
        x = x[(x["ask_valid"] == True) & (x["pregame"] == True)]
        if len(x) == 0:
            continue
        # Filter early to reduce memory before concat
        for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "line", "minutes_to_tip"]:
            x[c] = pd.to_numeric(x[c], errors="coerce")
        x["spread"] = x["ask"] - x["bid"]
        x["ysp"] = x["yes_ask"] - x["yes_bid"]
        x = x[(x["spread"] >= 0) & (x["spread"] <= SPREAD_MAX)
              & (x["ysp"] >= 0) & (x["ysp"] <= SPREAD_MAX)
              & np.isfinite(x["ask"]) & (x["ask"] > 0) & (x["ask"] < 1)
              & (x["bid"] > 0) & np.isfinite(x["line"])].copy()
        if len(x) == 0:
            continue
        # keep lightweight columns only
        x = x[["snapshot_ts_utc", "series", "ticker", "line", "game_key", "game_start_utc",
               "minutes_to_tip", "side", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
               "spread", "player", "model_p"]]
        chunks.append(x)
        if (fi + 1) % 100 == 0:
            log(f"  scanned {fi + 1}/{len(files)} snapshot files")
    d = pd.concat(chunks, ignore_index=True) if chunks else pd.DataFrame()
    audit["filtered_rows_pre_dedup"] = int(len(d))
    if len(d) == 0:
        raise RuntimeError("F3 empty after filters")
    d["ts"] = pd.to_datetime(d["snapshot_ts_utc"], utc=True)
    d = d.sort_values("ts").groupby(["ticker", "side"], as_index=False).tail(1).copy()
    audit["unique_target_ticker_side_pairs"] = int(len(d))
    d["slate_date"] = pd.to_datetime(d["game_start_utc"], utc=True).dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    d["result"] = d["ticker"].map(lambda t: res_binary.get(t, {}).get("result"))
    d = d[d["result"].isin(["yes", "no"])].copy()  # excludes scalar/DNP
    d["hit"] = (d["result"] == d["side"]).astype(int)
    d["side_yes"] = (d["side"] == "yes").astype(int)
    d["side"] = d["side"].str.upper()
    d["sport"] = d["series"].map(lambda s: SERIES_MAP[s][0])
    d["market"] = d["series"].map(lambda s: SERIES_MAP[s][1])
    d["sport_market"] = d["sport"] + "|" + d["market"]
    d["player_key"] = d["player"].map(norm_name)
    d["date"] = d["slate_date"]
    d["gid"] = d["game_key"].astype(str)
    # devigged closing side fair from real Kalshi quotes
    yes_mid = 0.5 * (d["yes_bid"] + d["yes_ask"])
    no_mid = 0.5 * (d["no_bid"] + d["no_ask"])
    own_mid = ip = np.where(d["side_yes"] == 1, yes_mid, no_mid)
    d["fair"] = np.clip(own_mid / np.maximum(yes_mid + no_mid, 1e-9), 1e-4, 1 - 1e-4)
    # alt distance from modal line per (game, series, player)
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d = d[np.isfinite(d["line"])].copy()
    gkey = d["gid"] + "|" + d["series"] + "|" + d["player_key"].astype(str)
    med = d.groupby(gkey)["line"].transform(lambda s: s.mode().iloc[0] if len(s.mode()) else s.iloc[0])
    d["alt_dist"] = (d["line"] - med).abs().astype(float)
    d = attach_final_prior_features(d, outcomes)
    d["has_prior"] = (d["prior_n"] >= 3).astype(int)
    d["z_line_prior"] = np.where(
        d["has_prior"] == 1,
        np.clip((d["line"] - d["prior_mean"]) / np.maximum(d["prior_sd"], 1e-3), -5, 5), 0.0)
    audit["settled_binary_legs"] = int(len(d))
    audit["settled_binary_dates"] = int(d["slate_date"].nunique())
    audit["settled_binary_gids"] = int(d["gid"].nunique())
    audit["settled_dates_min"] = str(d["slate_date"].min())
    audit["settled_dates_max"] = str(d["slate_date"].max())
    audit["by_series_side"] = (
        d.groupby(["series", "side"]).size().unstack(fill_value=0)
        .apply(lambda col: {str(k): int(v) for k, v in col.items()}, axis=0).to_dict())
    b80 = d[(d["ask"] >= 0.80) & (d["ask"] < 0.99)]
    b90 = d[(d["ask"] >= 0.90) & (d["ask"] < 0.99)]
    audit["band80_all"] = int(len(b80))
    audit["band90_all"] = int(len(b90))
    audit["band80_by_side"] = {k: int(v) for k, v in b80["side"].value_counts().items()}
    audit["band90_by_side"] = {k: int(v) for k, v in b90["side"].value_counts().items()}
    audit["fair_mean_band80"] = float(b80["fair"].mean()) if len(b80) else None
    audit["realized_hit_band80"] = float(b80["hit"].mean()) if len(b80) else None
    audit["realized_bust_band80"] = float(1.0 - b80["hit"].mean()) if len(b80) else None
    audit["realized_hit_band90"] = float(b90["hit"].mean()) if len(b90) else None
    audit["realized_bust_band90"] = float(1.0 - b90["hit"].mean()) if len(b90) else None
    audit["player_prior_matched_frac"] = float((d["has_prior"] == 1).mean())
    return d, audit


# =====================================================================
# Feature transform
# =====================================================================
def fit_scaler(df):
    sc = {"cats": CATS, "line": {}, "glob_line_med": 0.0, "glob_line_sd": 1.0,
          "alt_med": 0.0, "alt_sd": 15.0, "psd_med": 2.0, "pzero_med": 0.25}
    df = df.copy()
    df["alt_dist"] = np.clip(pd.to_numeric(df["alt_dist"], errors="coerce"), 0, 60)
    sc["alt_med"] = float(df["alt_dist"].median()) if len(df) else 0.0
    sc["alt_sd"] = float(df["alt_dist"].std(ddof=1)) if len(df) > 1 else 15.0
    if not math.isfinite(sc["alt_sd"]) or sc["alt_sd"] < 1e-3:
        sc["alt_sd"] = 15.0
    sc["glob_line_med"] = float(df["line"].median()) if len(df) else 0.0
    sc["glob_line_sd"] = float(df["line"].std(ddof=1)) if len(df) > 1 else 10.0
    if not math.isfinite(sc["glob_line_sd"]) or sc["glob_line_sd"] < 1e-3:
        sc["glob_line_sd"] = 10.0
    for sm, g in df.groupby("sport_market"):
        med = float(g["line"].median())
        sd = float(g["line"].std(ddof=1)) if len(g) > 1 else sc["glob_line_sd"]
        if not math.isfinite(sd) or sd < 1e-3:
            sd = sc["glob_line_sd"]
        sc["line"][sm] = (med, sd)
    ps = pd.to_numeric(df["prior_sd"], errors="coerce")
    ps = ps[np.isfinite(ps) & (ps > 0)]
    sc["psd_med"] = float(ps.median()) if len(ps) else 2.0
    pz = pd.to_numeric(df["prior_zero"], errors="coerce")
    pz = pz[np.isfinite(pz)]
    sc["pzero_med"] = float(pz.median()) if len(pz) else 0.25
    return sc


def transform_features(df, sc):
    d = df.copy()
    fair = np.clip(pd.to_numeric(d["fair"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    ask = np.clip(pd.to_numeric(d["ask"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    side_yes = pd.to_numeric(d["side_yes"], errors="coerce").fillna(0).to_numpy(float)
    line = pd.to_numeric(d["line"], errors="coerce").to_numpy(float)
    alt = np.clip(pd.to_numeric(d["alt_dist"], errors="coerce").fillna(sc["alt_med"]).to_numpy(float), 0, 60)
    # market-relative line and alt
    sm = d["sport_market"].astype(str).to_numpy()
    line_rel = np.zeros(len(d))
    alt_rel = (alt - sc["alt_med"]) / sc["alt_sd"]
    for s in pd.unique(sm):
        med, sd = sc["line"].get(s, (sc["glob_line_med"], sc["glob_line_sd"]))
        m = sm == s
        line_rel[m] = np.clip((line[m] - med) / max(sd, 1e-3), -5, 5)
    prior_sd = pd.to_numeric(d["prior_sd"], errors="coerce").to_numpy(float)
    hasp = pd.to_numeric(d["has_prior"], errors="coerce").fillna(0).to_numpy(float)
    log_psd = np.where(np.isfinite(prior_sd),
                       np.log(np.clip(prior_sd, 1e-2, 500.0)),
                       math.log(sc["psd_med"]))
    log_psd = np.clip(log_psd, -3, 7)
    pzero = pd.to_numeric(d["prior_zero"], errors="coerce").to_numpy(float)
    pzero = np.where(np.isfinite(pzero), np.clip(pzero, 0, 1), sc["pzero_med"])
    pn = pd.to_numeric(d["prior_n"], errors="coerce").fillna(0).to_numpy(float)
    log_pn = np.log1p(np.clip(pn, 0, 1000))
    zprior = np.clip(pd.to_numeric(d["z_line_prior"], errors="coerce").fillna(0).to_numpy(float), -5, 5)
    cols = [logit(fair), logit(ask), side_yes, line_rel, np.clip(alt_rel, -4, 6),
            zprior, log_psd, pzero, log_pn, hasp, np.clip(ask - fair, -1, 1)]
    X = np.column_stack(cols)
    cat_cols = np.zeros((len(d), len(CATS)))
    idx = {c: i for i, c in enumerate(CATS)}
    for j, s in enumerate(sm):
        k = idx.get(s)
        if k is not None:
            cat_cols[j, k] = 1.0
    return np.hstack([X, cat_cols])


# =====================================================================
# EVT-GPD fit / transform
# =====================================================================
def _gpd_fit_excess(ex):
    ex = np.asarray(ex, float)
    ex = ex[np.isfinite(ex) & (ex > 0)]
    if len(ex) < 20:
        return None
    try:
        xi, loc, sigma = genpareto.fit(ex, floc=0.0)
    except Exception:
        return None
    if not (math.isfinite(xi) and math.isfinite(sigma) and sigma > 0):
        return None
    xi = float(np.clip(xi, -0.5, 0.5))
    sigma = float(max(sigma, 1e-4))
    return xi, sigma


def fit_evt(df):
    """Fit GPD to bust-surprise severity S = fair - hit > 0 per stat family."""
    d = df.copy()
    d["S"] = pd.to_numeric(d["fair"], errors="coerce").to_numpy(float) - d["hit"].to_numpy(float)
    fam = {}
    for sm, g in d.groupby("sport_market"):
        S = g["S"].to_numpy(float)
        ex = S[S > 0]
        fit = _gpd_fit_excess(ex)
        if fit is None:
            continue
        xi, sig = fit
        fam[sm] = {"xi": xi, "sigma": sig, "p_exceed": float((S > 0).mean()),
                   "n_exceed": int((S > 0).sum()), "n_train": int(len(S))}
    # fallback by sport
    d["sport"] = d["sport_market"].str.split("|").str[0]
    sport_fam = {}
    for sp, g in d.groupby("sport"):
        S = g["S"].to_numpy(float)
        ex = S[S > 0]
        fit = _gpd_fit_excess(ex)
        if fit is None:
            continue
        xi, sig = fit
        sport_fam[sp] = {"xi": xi, "sigma": sig, "p_exceed": float((S > 0).mean()),
                         "n_exceed": int((S > 0).sum()), "n_train": int(len(S))}
    S_all = d["S"].to_numpy(float)
    fit = _gpd_fit_excess(S_all[S_all > 0])
    if fit is not None:
        xi, sig = fit
        glob = {"xi": xi, "sigma": sig, "p_exceed": float((S_all > 0).mean()),
                "n_exceed": int((S_all > 0).sum()), "n_train": int(len(S_all))}
    else:
        glob = {"xi": 0.0, "sigma": 0.5, "p_exceed": float((S_all > 0).mean()),
                "n_exceed": int((S_all > 0).sum()), "n_train": int(len(S_all))}
    return {"family": fam, "sport": sport_fam, "global": glob}


def evt_features(df, evt_model, q05, q10):
    """EVT-GPD tail-bust features from lower quantile predictions + family GPD xi/sigma."""
    sm = df["sport_market"].astype(str).to_numpy()
    sp = df["sport"].astype(str).to_numpy() if "sport" in df.columns else \
        np.array([s.split("|")[0] for s in sm])
    fam = evt_model["family"]
    sport = evt_model["sport"]
    glob = evt_model["global"]
    xi = np.zeros(len(df))
    sigma = np.zeros(len(df))
    pex = np.zeros(len(df))
    for j in range(len(df)):
        p = fam.get(sm[j]) or sport.get(sp[j]) or glob
        xi[j] = p["xi"]
        sigma[j] = p["sigma"]
        pex[j] = p["p_exceed"]
    e_hat = np.maximum(0.0, -np.asarray(q05, float)) + 0.5 * np.maximum(0.0, -np.asarray(q10, float))
    sf = np.empty(len(df))
    for j in range(len(df)):
        x = e_hat[j]
        if abs(xi[j]) < 1e-6:
            sf[j] = math.exp(-x / max(sigma[j], 1e-4))
        else:
            base = 1.0 + xi[j] * x / max(sigma[j], 1e-4)
            if base <= 1e-9:
                sf[j] = 1.0
            else:
                sf[j] = base ** (-1.0 / xi[j])
    sf = np.clip(sf, 0.0, 1.0)
    p_evt = np.clip(pex * sf, 1e-6, 1 - 1e-6)
    return {
        "logit_p_evt": logit(p_evt),
        "xi": xi,
        "log_sigma": np.log(np.clip(sigma, 1e-4, 10.0)),
        "p_exceed": pex,
        "p_evt": p_evt,
    }


# =====================================================================
# Quantile regression + Venn-Abers
# =====================================================================
def fit_quantile_models(X, y_res, seed):
    models = {}
    for tau in TAUS:
        g = GradientBoostingRegressor(
            loss="quantile", alpha=tau, n_estimators=70, max_depth=2,
            learning_rate=0.06, min_samples_leaf=40, subsample=0.85,
            random_state=dseed(seed, tau))
        g.fit(X, y_res)
        models[tau] = g
    return models


def predict_quantiles(models, X):
    qs = []
    for tau in TAUS:
        qs.append(models[tau].predict(X))
    return np.column_stack(qs)


def venn_abers(s_cal, y_cal, s_test):
    """Binary Venn-Abers interval on base score s (increasing with hit=1)."""
    s_cal = np.clip(np.asarray(s_cal, float), 1e-6, 1 - 1e-6)
    y_cal = np.asarray(y_cal, float)
    s_test = np.clip(np.asarray(s_test, float), 1e-6, 1 - 1e-6)
    # validate cal has both classes
    if len(np.unique(y_cal)) < 2 or len(s_cal) < 20:
        low = np.full(len(s_test), np.clip(y_cal.mean() if len(y_cal) else 0.5, 1e-6, 1 - 1e-6))
        return low, low.copy(), low.copy()
    # quantize test scores to 0.01 grid (max ~100 unique evals)
    grid = np.round(s_test, 2)
    uniq = np.unique(grid)
    lo_map, hi_map, pt_map = {}, {}, {}
    for s in uniq:
        x0 = np.append(s_cal, s)
        y0 = np.append(y_cal, 0.0)
        iso0 = IsotonicRegression(increasing=True, out_of_bounds="clip")
        iso0.fit(x0, y0)
        p0 = float(iso0.predict([s])[0])
        x1 = np.append(s_cal, s)
        y1 = np.append(y_cal, 1.0)
        iso1 = IsotonicRegression(increasing=True, out_of_bounds="clip")
        iso1.fit(x1, y1)
        p1 = float(iso1.predict([s])[0])
        lo_map[s] = min(p0, p1)
        hi_map[s] = max(p0, p1)
        pt_map[s] = 0.5 * (p0 + p1)
    low = np.array([lo_map[g] for g in grid], float)
    high = np.array([hi_map[g] for g in grid], float)
    point = np.array([pt_map[g] for g in grid], float)
    return np.clip(low, 1e-6, 1 - 1e-6), np.clip(high, 1e-6, 1 - 1e-6), np.clip(point, 1e-6, 1 - 1e-6)


# =====================================================================
# Fit fold models -> predict function output
# =====================================================================
def fit_predict(train_df, pred_dfs, evt_name, scaler=None):
    """Fit scaler, quantile GBMs, EVT-GPD, logistic bases on proper-train high-price rows.
    Returns preds dict for each dataframe in pred_dfs and calibration arrays.
    """
    train_df = train_df.copy()
    # deterministic proper/cal split inside training fold (by gid/side/line hash)
    hkey = (train_df["gid"].astype(str) + "|" + train_df["side"].astype(str) + "|"
            + train_df["line"].astype(str))
    h = hkey.map(lambda s: zlib.crc32(s.encode("utf-8")) % 100).to_numpy()
    is_cal = h < 30
    # fit scaler on proper-train rows (all prices)
    tr_prop = train_df[~is_cal].copy()
    tr_cal = train_df[is_cal].copy()
    if scaler is None:
        scaler = fit_scaler(tr_prop)
    # high-price training subsets for quantile/EVT/calibrators
    fit_mask = tr_prop["ask"].to_numpy(float) >= 0.70
    if fit_mask.sum() < 300:
        fit_mask = np.ones(len(tr_prop), bool)
    fit_df = tr_prop[fit_mask].copy()
    cal_mask = tr_cal["ask"].to_numpy(float) >= 0.70
    if cal_mask.sum() < 100:
        cal_mask = np.ones(len(tr_cal), bool)
    cal_df = tr_cal[cal_mask].copy()

    X_fit = transform_features(fit_df, scaler)
    X_cal = transform_features(cal_df, scaler)
    y_res_fit = fit_df["hit"].to_numpy(float) - fit_df["fair"].to_numpy(float)
    y_fit = fit_df["hit"].to_numpy(int)
    y_cal = cal_df["hit"].to_numpy(int)

    qmodels = fit_quantile_models(X_fit, y_res_fit, dseed("Q", evt_name))
    evt_model = fit_evt(fit_df)

    q_fit = predict_quantiles(qmodels, X_fit)
    q_cal = predict_quantiles(qmodels, X_cal)
    ev_fit = evt_features(fit_df, evt_model, q_fit[:, 0], q_fit[:, 1])
    ev_cal = evt_features(cal_df, evt_model, q_cal[:, 0], q_cal[:, 1])

    # logistic designs
    def D_evt(X, ev, df):
        return np.column_stack([
            logit(df["fair"].to_numpy(float)), ev["logit_p_evt"], ev["xi"],
            ev["log_sigma"], df["side_yes"].to_numpy(float),
        ])

    def D_qr(X, q, df):
        return np.column_stack([logit(df["fair"].to_numpy(float)), q])

    def D_both(X, q, ev, df):
        return np.column_stack([X, q, ev["logit_p_evt"], ev["xi"], ev["log_sigma"],
                                ev["p_exceed"]])

    designs_fit = {
        "EVT": D_evt(X_fit, ev_fit, fit_df),
        "QR": D_qr(X_fit, q_fit, fit_df),
        "EVT_QR": D_both(X_fit, q_fit, ev_fit, fit_df),
    }
    designs_cal = {
        "EVT": D_evt(X_cal, ev_cal, cal_df),
        "QR": D_qr(X_cal, q_cal, cal_df),
        "EVT_QR": D_both(X_cal, q_cal, ev_cal, cal_df),
    }
    clfs = {}
    for m in MODELS:
        lr = LogisticRegression(C=1.0, solver="lbfgs", max_iter=3000)
        lr.fit(designs_fit[m], y_fit)
        clfs[m] = lr
    # base scores on cal for Venn-Abers
    cal_base = {m: np.clip(clfs[m].predict_proba(designs_cal[m])[:, 1], 1e-6, 1 - 1e-6)
                for m in MODELS}

    outputs = []
    for desc, df in pred_dfs:
        df = df.reset_index(drop=True)
        X = transform_features(df, scaler)
        q = predict_quantiles(qmodels, X)
        ev = evt_features(df, evt_model, q[:, 0], q[:, 1])
        designs = {
            "EVT": D_evt(X, ev, df),
            "QR": D_qr(X, q, df),
            "EVT_QR": D_both(X, q, ev, df),
        }
        pred = {"B1": np.clip(df["fair"].to_numpy(float), 1e-4, 1 - 1e-4)}
        for m in MODELS:
            s_test = np.clip(clfs[m].predict_proba(designs[m])[:, 1], 1e-6, 1 - 1e-6)
            low, high, point = venn_abers(cal_base[m], y_cal, s_test)
            pred[m] = point
            pred[m + "_LOW"] = low
            pred[m + "_HIGH"] = high
            pred[m + "_BUST_UPPER"] = 1.0 - low
            pred[m + "_BASE"] = s_test
        outputs.append(pred)
    return outputs, scaler, {
        "n_proper": int(len(tr_prop)), "n_cal": int(len(tr_cal)),
        "n_fit_highprice": int(len(fit_df)), "n_cal_highprice": int(len(cal_df)),
        "evt_model": evt_model,
        "clf_coefs": {m: {"coef": clfs[m].coef_.ravel().tolist(),
                          "intercept": float(clfs[m].intercept_[0])} for m in MODELS},
    }


# =====================================================================
# Metrics / tests
# =====================================================================
def losses(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return (p - y) ** 2, -(y * np.log(p) + (1 - y) * np.log1p(-p))


def make_groups(df):
    ask = df["ask"].to_numpy(float)
    side_yes = df["side_yes"].to_numpy(int) == 1
    m80 = (ask >= 0.80) & (ask < 0.99)
    m90 = (ask >= 0.90) & (ask < 0.99)
    return {
        "band80_all": m80,
        "band90_all": m90,
        "band80_YES": m80 & side_yes,
        "band80_NO": m80 & ~side_yes,
        "band90_YES": m90 & side_yes,
        "band90_NO": m90 & ~side_yes,
        "all": np.ones(len(df), bool),
    }


def evaluate_predictions(df, preds, fold_name, prefix, primary_groups):
    y = df["hit"].to_numpy(int)
    groups = make_groups(df)
    cl_cache = {}
    for gname, mask in groups.items():
        sub = df[mask]
        for ctype, ckey in [("game", "gid"), ("date", "date")]:
            codes, k = cluster_codes(sub[ckey].to_numpy())
            cl_cache[(gname, ctype)] = (codes, k, boot_idx(k, dseed(prefix, "IDX", fold_name, gname, ctype)))

    score_tests = []
    metrics = {}
    va_summary = {}
    for gname, mask in groups.items():
        sub = df[mask]
        if len(sub) < 30:
            continue
        yy = sub["hit"].to_numpy(int)
        gm = {"n": int(len(sub)), "mean_ask": float(sub["ask"].mean()),
              "mean_fair": float(sub["fair"].mean()),
              "realized_hit": float(yy.mean()), "realized_minus_ask": float(yy.mean() - sub["ask"].mean()),
              "bust_rate": float(1.0 - yy.mean()), "models": {}}
        for m in ALL_MODELS:
            pp = np.clip(preds[m][mask], 1e-6, 1 - 1e-6)
            b, ll = losses(pp, yy)
            gm["models"][m] = {"mean_p": float(pp.mean()), "brier": float(b.mean()),
                               "log_loss": float(ll.mean()),
                               "mean_p_minus_ask": float(pp.mean() - sub["ask"].mean())}
            if m in MODELS:
                va_summary.setdefault(gname, {})[m] = {}
                pu = np.clip(preds[m + "_BUST_UPPER"][mask], 0, 1)
                low = np.clip(preds[m + "_LOW"][mask], 0, 1)
                high = np.clip(preds[m + "_HIGH"][mask], 0, 1)
                va_summary[gname][m] = {
                    "mean_p_bust_upper": float(pu.mean()),
                    "mean_p_low": float(low.mean()),
                    "mean_p_high": float(high.mean()),
                    "realized_bust": float(1.0 - yy.mean()),
                    "frac_bust_le_upper_bound": float(((1.0 - yy) <= pu).mean()),
                    "mean_interval_width": float((high - low).mean()),
                }
        metrics[gname] = gm
        for m in MODELS:
            lb, llib = losses(preds["B1"][mask], yy)
            lm, llim = losses(preds[m][mask], yy)
            for metric, diff in [("brier", lb - lm), ("log_loss", llib - llim)]:
                for ctype in ["game", "date"]:
                    codes, k, idx = cl_cache[(gname, ctype)]
                    est, ci, pv = boot_pair_diff(diff, codes, k, idx)
                    fam = "primary_score" if gname in primary_groups else "secondary_score"
                    score_tests.append({
                        "family": fam,
                        "test_id": f"{prefix}|{fold_name}|{gname}|{m}_vs_B1|{metric}|{ctype}",
                        "fold": fold_name, "group": gname, "model": m,
                        "baseline": "B1", "metric": metric, "cluster": ctype,
                        "n": int(len(sub)), "estimate": est, "ci95": ci, "p": pv,
                        "clusters": int(k), "draws": B_BOOT,
                    })

    # Top-decile safest bust-rate reduction
    bust_tests = []
    for m in MODELS:
        pmod = preds[m]
        for gname in ["band80_all", "band90_all", "band80_YES", "band80_NO", "band90_YES", "band90_NO"]:
            mask = groups[gname]
            sub = df[mask]
            if len(sub) < 30:
                continue
            yy = sub["hit"].to_numpy(int)
            ps = pmod[mask]
            k_sel = max(MIN_SEL, int(math.ceil(0.10 * len(sub))))
            k_sel = min(k_sel, len(sub))
            order = np.argsort(-ps)  # highest p_hit = safest
            sel = np.zeros(len(sub), bool)
            sel[order[:k_sel]] = True
            fam = "primary_bust" if gname in ["band80_all", "band90_all"] else "secondary_bust"
            for ctype, ckey in [("game", "gid"), ("date", "date")]:
                codes, k = cluster_codes(sub[ckey].to_numpy())
                idx = boot_idx(k, dseed(prefix, "BUST", fold_name, gname, m, ctype))
                obs, ci, pv = boot_bust_sel(yy, sel, codes, k, idx)
                bust_tests.append({
                    "family": fam,
                    "test_id": f"{prefix}|{fold_name}|{gname}|{m}|bust_reduction_topdecile|{ctype}",
                    "fold": fold_name, "group": gname, "model": m, "cluster": ctype,
                    "n": int(len(sub)), "n_sel": int(sel.sum()),
                    "coverage": float(sel.mean()),
                    "bust_all": float(1.0 - yy.mean()),
                    "bust_safest_decile": float(1.0 - yy[sel].mean()),
                    "mean_p_sel": float(ps[sel].mean()),
                    "mean_p_bust_upper_sel": float(preds[m + "_BUST_UPPER"][mask][sel].mean()),
                    "estimate": obs, "ci95": ci, "p": pv,
                    "clusters": int(k), "draws": B_BOOT,
                })
    return metrics, score_tests, bust_tests, va_summary


def evaluate_roi(df, preds, fold_name, prefix, band_groups):
    y = df["hit"].to_numpy(float)
    ask_all = df["ask"].to_numpy(float)
    fee_all = ceil_fee(ask_all, FEE_TAKER)
    groups = make_groups(df)
    roi_tests = []
    for m in MODELS:
        pm = preds[m]
        for gname in band_groups:
            mask = groups[gname]
            sub_idx = np.where(mask)[0]
            if len(sub_idx) < 30:
                continue
            ps = pm[mask]
            k_sel = max(MIN_SEL, int(math.ceil(0.10 * len(sub_idx))))
            k_sel = min(k_sel, len(sub_idx))
            order = np.argsort(-ps)
            sel_local = np.zeros(len(sub_idx), bool)
            sel_local[order[:k_sel]] = True
            sel = np.zeros(len(df), bool)
            sel[sub_idx[sel_local]] = True
            sub = df[sel]
            profit = y[sel] - ask_all[sel] - fee_all[sel]
            stake = ask_all[sel]
            for ctype, ckey in [("game", "gid"), ("date", "date")]:
                codes, k = cluster_codes(sub[ckey].to_numpy())
                idx = boot_idx(k, dseed(prefix, "ROI", fold_name, gname, m, ctype))
                ci, pv = boot_ratio_ci(profit, stake, codes, k, idx)
                roi_tests.append({
                    "family": "primary_roi" if gname in ["band80_all", "band90_all"] else "secondary_roi",
                    "test_id": f"{prefix}|{fold_name}|{gname}|{m}|taker_roi_topdecile|{ctype}",
                    "fold": fold_name, "group": gname, "model": m, "selection": "top_decile_safest",
                    "cluster": ctype, "n_sel": int(sel.sum()), "coverage": float(sel.mean()),
                    "hit_rate": float(y[sel].mean()), "mean_ask": float(ask_all[sel].mean()),
                    "roi": float(profit.mean() / stake.mean()),
                    "ci95": ci, "p": pv, "clusters": int(k), "draws": B_BOOT,
                })
        # edge selection across all legs: p_hit - ask - fee > 0
        edge = pm - ask_all - fee_all
        sel = edge > 0
        if sel.sum() >= MIN_SEL:
            sub = df[sel]
            profit = y[sel] - ask_all[sel] - fee_all[sel]
            stake = ask_all[sel]
            for ctype, ckey in [("game", "gid"), ("date", "date")]:
                codes, k = cluster_codes(sub[ckey].to_numpy())
                idx = boot_idx(k, dseed(prefix, "ROIEDGE", fold_name, m, ctype))
                ci, pv = boot_ratio_ci(profit, stake, codes, k, idx)
                roi_tests.append({
                    "family": "secondary_roi",
                    "test_id": f"{prefix}|{fold_name}|all|{m}|taker_roi_edge|{ctype}",
                    "fold": fold_name, "group": "all", "model": m, "selection": "edge_gt_ask_fee",
                    "cluster": ctype, "n_sel": int(sel.sum()), "coverage": float(sel.mean()),
                    "hit_rate": float(y[sel].mean()), "mean_ask": float(ask_all[sel].mean()),
                    "roi": float(profit.mean() / stake.mean()),
                    "ci95": ci, "p": pv, "clusters": int(k), "draws": B_BOOT,
                })
    return roi_tests


# =====================================================================
# shadow_quotes.db fill-conditional maker simulation (side-aware)
# =====================================================================
def shadow_maker_sim(f3, preds, selected_tickers, audit_out):
    if not os.path.exists(SHADOW_DB):
        audit_out["shadow_error"] = "shadow_quotes.db not found"
        return {"available": False}
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        metas = pd.read_sql_query(
            "SELECT tid, ticker, series, sport, tip_ts FROM meta_ticker WHERE series IN "
            "('KXNBAAST','KXNBA3PT','KXNBAREB','KXNBAPTS','KXNHLPTS','KXNCAAMBGAME',"
            "'KXNCAAMBSPREAD','KXNCAAMBTOTAL')", con)
    finally:
        con.close()
    f3m = f3.merge(metas[["tid", "ticker", "tip_ts"]], on="ticker", how="inner")
    audit_out["shadow_meta_matched_tickers"] = int(f3m["ticker"].nunique())
    if len(f3m) == 0:
        return {"available": True, "matched": 0}
    tids = f3m["tid"].astype(int).tolist()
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
    kq_g = {int(tid): g for tid, g in kq.groupby("tid", sort=False)}
    f3m = f3m.copy()
    f3m["entry_ts"] = pd.to_datetime(f3m["ts"], utc=True).astype("int64") // 10**9
    f3m["tip_ts"] = pd.to_numeric(f3m["tip_ts"], errors="coerce")
    # side-aware entry bid L and ask series
    f3m["L"] = np.where(f3m["side_yes"] == 1,
                        pd.to_numeric(f3m["yes_bid"], errors="coerce"),
                        pd.to_numeric(f3m["no_bid"], errors="coerce"))
    f3m = f3m[np.isfinite(f3m["L"]) & (f3m["L"] > 0.01) & (f3m["L"] < 0.99)
              & np.isfinite(f3m["tip_ts"]) & (f3m["tip_ts"] > f3m["entry_ts"])].copy()
    recs = []
    for r in f3m.itertuples(index=False):
        g = kq_g.get(int(r.tid))
        if g is None:
            continue
        ts = g["ts"].to_numpy(np.int64)
        askcol = "yes_ask" if int(r.side_yes) == 1 else "no_ask"
        na = pd.to_numeric(g[askcol], errors="coerce").to_numpy(float)
        ok = (ts > r.entry_ts) & (ts <= r.tip_ts) & np.isfinite(na) & (na > 0)
        if not ok.any():
            continue
        min_ask = float(np.min(na[ok]))
        L = float(r.L)
        recs.append({
            "ticker": r.ticker, "tid": int(r.tid), "gid": r.gid,
            "slate_date": r.slate_date, "market": r.market, "side": r.side,
            "entry_ts": int(r.entry_ts), "tip_ts": int(r.tip_ts),
            "minutes_to_tip": float((r.tip_ts - r.entry_ts) / 60.0),
            "L": L, "spread": float(r.spread), "ask": float(r.ask),
            "hit": int(r.hit), "fair": float(r.fair),
            "min_side_ask_pretip": min_ask,
            "fill_at_L": bool(min_ask <= L + 1e-9),
            "fill_at_L_plus_1c": bool(min_ask <= L + 0.01 + 1e-9),
        })
    if not recs:
        return {"available": True, "matched": int(f3m["ticker"].nunique()), "sim_rows": 0,
                "audit": audit_out}
    sd = pd.DataFrame(recs)
    sel_set = set(selected_tickers or [])
    sd["selected"] = [((t, s) in sel_set) for t, s in zip(sd["ticker"], sd["side"])]
    for m in MODELS:
        mp = {(t, s): p for t, s, p in zip(f3["ticker"], f3["side"], preds[m])}
        sd[f"p_hit_{m}"] = [mp.get((t, s)) for t, s in zip(sd["ticker"], sd["side"])]
    out = {"available": True, "matched_tickers": int(f3m["ticker"].nunique()),
           "sim_rows": int(len(sd)), "selected_rows": int(sd["selected"].sum())}
    for tag, fcol in [("fill_at_L", "fill_at_L"), ("fill_at_L_plus_1c", "fill_at_L_plus_1c")]:
        f = sd[fcol].to_numpy(bool)
        out[tag] = {
            "n": int(len(sd)), "fill_rate": float(f.mean()),
            "y_given_fill": float(sd.loc[f, "hit"].mean()) if f.any() else None,
            "y_given_no_fill": float(sd.loc[~f, "hit"].mean()) if (~f).any() else None,
            "y_all": float(sd["hit"].mean()),
            "adverse_selection_fill_minus_all": (
                float(sd.loc[f, "hit"].mean() - sd["hit"].mean()) if f.any() else None),
        }
        # conditional fill by bid/spread/time buckets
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
        if f.any():
            sub = sd[f].copy()
            L = sub["L"].to_numpy(float)
            roi = {}
            for fee_tag, fee_rate in [("maker_fee0", FEE_MAKER), ("maker_fee_stress_1.75c", FEE_MAKER_STRESS)]:
                fee = ceil_fee(L, fee_rate)
                prof = sub["hit"].to_numpy(float) - L - fee
                entry = {"n_filled": int(len(sub)), "mean_L": float(L.mean()),
                         "hit_rate": float(sub["hit"].mean()),
                         "roi": float(prof.mean() / L.mean())}
                for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                    codes, k = cluster_codes(sub[ckey].to_numpy())
                    idx = boot_idx(k, dseed("SHADOWROI", tag, fee_tag, ctype))
                    ci, pv = boot_ratio_ci(prof, L, codes, k, idx)
                    entry[f"ci95_{ctype}"] = ci
                    entry[f"p_{ctype}"] = pv
                # selected subset (top-decile safest) filled legs
                selmask = sub["selected"].to_numpy(bool)
                if selmask.sum() >= MIN_SEL:
                    ps = prof[selmask]
                    ls = L[selmask]
                    entry["sel_n"] = int(selmask.sum())
                    entry["sel_hit_rate"] = float(sub.loc[selmask, "hit"].mean())
                    entry["sel_roi"] = float(ps.mean() / ls.mean())
                    for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                        codes, k = cluster_codes(sub.loc[selmask, ckey].to_numpy())
                        idx = boot_idx(k, dseed("SHADOWROISEL", tag, fee_tag, ctype))
                        ci, pv = boot_ratio_ci(ps, ls, codes, k, idx)
                        entry[f"sel_ci95_{ctype}"] = ci
                        entry[f"sel_p_{ctype}"] = pv
                roi[fee_tag] = entry
            out[tag]["maker_roi_filled"] = roi
    return out


# =====================================================================
# Main
# =====================================================================
def main():
    log("building causal player outcome panel...")
    outcomes = build_outcome_panel()
    log(f"  outcomes={len(outcomes)} dates={outcomes['date'].min()}..{outcomes['date'].max()}")

    log("loading historical real-vig legs (excluding translated_main_fair)...")
    hist, hist_audit = load_historical(outcomes)
    log(f"  hist rows={len(hist)} band80={hist_audit['band80_all']} band90={hist_audit['band90_all']}")

    log("loading Dec-2026 F3 real Kalshi + results...")
    f3, f3_audit = load_f3(outcomes)
    log(f"  F3 legs={len(f3)} dates={f3_audit['settled_binary_dates']} "
        f"band80={f3_audit['band80_all']} band90={f3_audit['band90_all']}")

    # EVT-GPD tail-shape descriptive summary by stat family on full historical ----
    full_scaler = fit_scaler(hist)
    evt_full = fit_evt(hist[hist["ask"] >= 0.70])
    evt_summary = {}
    for sm, v in evt_full["family"].items():
        evt_summary[sm] = v
    evt_summary["_global"] = evt_full["global"]
    evt_summary["_by_sport"] = evt_full["sport"]

    # Folds ---------------------------------------------------------------
    fold_metrics = {}
    all_score, all_bust, all_roi = [], [], []
    fold_preds = {}
    fold_cal = {}
    for spec in FOLDS:
        fn = spec["name"]
        log(f"evaluating {fn} (train={spec['train']} test={spec['test']})...")
        tr = hist[hist["season"].isin(spec["train"])].copy().reset_index(drop=True)
        te = hist[hist["season"].isin(spec["test"])].copy().reset_index(drop=True)
        ov_gid = len(set(tr["gid"]) & set(te["gid"]))
        ov_date = len(set(tr["date"]) & set(te["date"]))
        (pred_te,), sc, info = fit_predict(tr, [("test", te)], fn)
        te_preds = pred_te
        metrics, st, bt, va = evaluate_predictions(
            te, te_preds, fn, "HIST", ["band80_all", "band90_all"])
        rt = evaluate_roi(te, te_preds, fn, "HIST", ["band80_all", "band90_all"])
        metrics["_fold"] = {"n_train": int(len(tr)), "n_test": int(len(te)),
                            "gid_overlap": int(ov_gid), "date_overlap": int(ov_date),
                            "n_games_test": int(te["gid"].nunique()),
                            "n_dates_test": int(te["date"].nunique()),
                            "group_counts": {k: int(v.sum()) for k, v in make_groups(te).items()},
                            "fit_info": {
                                "n_proper": info["n_proper"], "n_cal": info["n_cal"],
                                "n_fit_highprice": info["n_fit_highprice"],
                                "n_cal_highprice": info["n_cal_highprice"],
                            }}
        fold_metrics[fn] = {"metrics": metrics, "va_summary": va,
                            "evt_model": info["evt_model"]}
        all_score += st
        all_bust += bt
        all_roi += rt
        fold_preds[fn] = (te, te_preds)
        log(f"  {fn}: te={len(te)} score={len(st)} bust={len(bt)} roi={len(rt)}")

    # F3 zero-refit on full historical -----------------------------------
    log("fitting full-history model for zero-refit Dec-2026 F3...")
    (pred_f3,), full_scaler, info_full = fit_predict(
        hist, [("f3", f3)], "FULL", scaler=full_scaler)
    f3_metrics, f3_score, f3_bust, f3_va = evaluate_predictions(
        f3, pred_f3, "F3", "F3", ["band80_all", "band90_all"])
    f3_roi = evaluate_roi(f3, pred_f3, "F3", "F3", ["band80_all", "band90_all"])
    f3_metrics["_fit_info"] = {
        "n_proper": info_full["n_proper"], "n_cal": info_full["n_cal"],
        "n_fit_highprice": info_full["n_fit_highprice"],
        "n_cal_highprice": info_full["n_cal_highprice"],
    }

    # Selected tickers for shadow sim: top-decile safest by EVT_QR in band80/band90
    band_mask = ((f3["ask"] >= 0.80) & (f3["ask"] < 0.99)).to_numpy()
    sel_tickers = set()
    for m in MODELS:
        for gname, gm in [("band80_all", band_mask),
                          ("band90_all", ((f3["ask"] >= 0.90) & (f3["ask"] < 0.99)).to_numpy())]:
            idxs = np.where(gm)[0]
            if len(idxs) < 30:
                continue
            ps = pred_f3[m][gm]
            k_sel = min(len(idxs), max(MIN_SEL, int(math.ceil(0.10 * len(idxs)))))
            order = np.argsort(-ps)[:k_sel]
            sel_tickers |= set(zip(f3["ticker"].to_numpy()[idxs[order]],
                                   f3["side"].to_numpy()[idxs[order]]))
    log(f"running shadow_quotes.db fill-conditional maker sim (selected tickers={len(sel_tickers)})...")
    shadow_audit = {}
    shadow_res = shadow_maker_sim(f3, pred_f3, sel_tickers, shadow_audit)
    shadow_res.setdefault("audit", shadow_audit)

    # Multiplicity adjustments -------------------------------------------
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

    for rows in [all_score, all_bust, all_roi, f3_score, f3_bust, f3_roi]:
        apply_multiplicity(rows)
    all_tests = all_score + all_bust + all_roi + f3_score + f3_bust + f3_roi
    apply_multiplicity(all_tests)

    # Gate ---------------------------------------------------------------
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
            bust_ok = {}
            for gname in ["band80_all", "band90_all"]:
                cells_b = [find_test(all_score, fold=fold, group=gname, model=m,
                                     metric="brier", cluster=ct) for ct in ["game", "date"]]
                cells_l = [find_test(all_score, fold=fold, group=gname, model=m,
                                     metric="log_loss", cluster=ct) for ct in ["game", "date"]]
                score_ok[gname] = bool(all(
                    c is not None and c["estimate"] > 0 and c["ci95"][0] > 0 and c.get("bh_q", 1) <= 0.05
                    for c in cells_b + cells_l))
                cells_u = [find_test(all_bust, fold=fold, group=gname, model=m, cluster=ct)
                           for ct in ["game", "date"]]
                bust_ok[gname] = bool(all(
                    c is not None and c["estimate"] > 0 and c["ci95"][0] > 0 and c.get("bh_q", 1) <= 0.05
                    for c in cells_u))
            fold_pass[fold] = bool(all(score_ok.values()))
            bust_pass[fold] = bool(all(bust_ok.values()))
        deployable = bool(fold_pass["F1"] and fold_pass["F2"] and bust_pass["F1"] and bust_pass["F2"])
        f3_pos = False
        f3_reason = None
        for r in f3_roi:
            if r["model"] == m and r["roi"] > 0 and r["ci95"][0] > 0:
                f3_pos = True
                f3_reason = f"taker_roi_{r['group']}_{r['cluster']}"
                break
        if not f3_pos:
            for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
                b = shadow_res.get(tag, {}) if isinstance(shadow_res, dict) else {}
                for ftag, e in (b.get("maker_roi_filled", {}) or {}).items():
                    if e.get("sel_n", 0) >= MIN_SEL and e.get("sel_roi", -1) > 0 and \
                            (e.get("sel_ci95_date", [-1])[0] > 0 or e.get("sel_ci95_game", [-1])[0] > 0):
                        f3_pos = True
                        f3_reason = f"maker_roi_{m}_{tag}_{ftag}_selected"
                        break
                if f3_pos:
                    break
        gate[m] = {
            "score_pass_by_fold": fold_pass,
            "bust_pass_by_fold": bust_pass,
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
            "taus": TAUS, "folds": FOLDS, "B_boot": B_BOOT,
            "fee_taker": FEE_TAKER, "fee_maker": FEE_MAKER,
            "fee_maker_stress": FEE_MAKER_STRESS, "spread_max": SPREAD_MAX,
            "price_sources_realvig": REALVIG_SOURCES,
            "banned_sources": BANNED_SOURCES,
            "bands": "ask in [0.80,0.99) for >=80%; [0.90,0.99) for >=90%",
            "bust_selection": "top-decile safest by Venn-Abers calibrated p_hit",
            "guardrails": [
                "no translated_main_fair synthetic zero-vig rows used in any ROI/score",
                "real-vig consensus_main/book_contract/book_game_contract historical; real Kalshi asks F3",
                "ET slate_date from UTC game_start_utc; 18 settled dates and 26819 binary legs in F3",
                "DNP scalar settlements excluded; spread<=0.05; exact ceil fees",
                "shadow_quotes.db ?mode=ro fill-conditional adverse-selection maker sim",
                "no raw uncalibrated model_p: Venn-Abers calibrated probabilities used",
            ],
        },
        "verdict": verdict_obj,
        "historical_audit": hist_audit,
        "f3_audit": f3_audit,
        "evt_gpd_summary": evt_summary,
        "fold_metrics": fold_metrics,
        "f3_metrics": f3_metrics,
        "f3_va_summary": f3_va,
        "shadow_maker_sim": shadow_res,
        "score_tests": all_score,
        "bust_reduction_tests": all_bust,
        "historical_roi_tests": all_roi,
        "f3_score_tests": f3_score,
        "f3_bust_reduction_tests": f3_bust,
        "f3_roi_tests": f3_roi,
        "multiplicity": {
            "hist_score_m": len(all_score),
            "hist_score_bh_le05": int(sum(1 for r in all_score if r.get("bh_q", 1) <= 0.05)),
            "hist_bust_m": len(all_bust),
            "hist_bust_bh_le05": int(sum(1 for r in all_bust if r.get("bh_q", 1) <= 0.05)),
            "hist_roi_m": len(all_roi),
            "hist_roi_bh_le05": int(sum(1 for r in all_roi if r.get("bh_q", 1) <= 0.05)),
            "f3_score_m": len(f3_score),
            "f3_score_bh_le05": int(sum(1 for r in f3_score if r.get("bh_q", 1) <= 0.05)),
            "f3_bust_m": len(f3_bust),
            "f3_bust_bh_le05": int(sum(1 for r in f3_bust if r.get("bh_q", 1) <= 0.05)),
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
        if ci is None or any(v is None or not math.isfinite(v) for v in ci):
            return "[NA, NA]"
        return f"[{ci[0]:+.5f}, {ci[1]:+.5f}]"

    L = []
    L.append("# FBQ-398 / CoS-065 Track 3 #4: Quantile Regression & EVT-GPD Tail-Bust Classifier\n")
    L.append(f"**Verdict: {verdict}** (EDGE={verdict_obj['EDGE']}, "
             f"DEPLOYABLE_FIX={verdict_obj['DEPLOYABLE_FIX']})\n")
    L.append("## Objective\n")
    L.append("Test whether EVT-GPD tail-shape models and multi-quantile pinball-loss models "
             "(tau in {0.05,0.10,0.15,0.85,0.90,0.95}) with Venn-Abers conformal upper bust "
             "bounds isolate the safest `>=80%`/`>=90%` YES and NO legs, cut tail bust rate, "
             "beat closing market B1 on OOS tail Brier/log-loss, and earn real-ask taker or "
             "fill-conditional maker ROI on Dec-2026 F3.\n")
    L.append("## Data & Guardrails\n")
    L.append(f"- Historical real-vig legs (`fs_parlay_legs.parquet`, sources "
             f"{REALVIG_SOURCES}; `translated_main_fair` excluded "
             f"({hist_audit['translated_main_fair_excluded_rows']} rows)): "
             f"n={hist_audit['eval_rows']}, dates={hist_audit['eval_dates']}, "
             f"gids={hist_audit['eval_gids']}; Nov 28-29 excluded "
             f"({hist_audit['nov28_29_excluded_rows']} rows).")
    L.append(f"- Historical bands: band80 n={hist_audit['band80_all']} "
             f"(YES={hist_audit['band80_by_side']['YES']}, NO={hist_audit['band80_by_side']['NO']}); "
             f"band90 n={hist_audit['band90_all']} "
             f"(YES={hist_audit['band90_by_side']['YES']}, NO={hist_audit['band90_by_side']['NO']}).")
    L.append(f"- Dec-2026 F3 real Kalshi (`quote_time_log` snapshots + `results.jsonl`): "
             f"results rows={f3_audit['results_jsonl_rows']}, binary tickers="
             f"{f3_audit['results_binary_tickers']}; target-series settled binary legs="
             f"{f3_audit['settled_binary_legs']} on {f3_audit['settled_binary_dates']} ET "
             f"slate dates ({f3_audit['settled_dates_min']}..{f3_audit['settled_dates_max']}); "
             f"spread<=0.05; DNP scalar settlements excluded; band80 n={f3_audit['band80_all']} "
             f"(YES={f3_audit['band80_by_side'].get('YES', 0)}, NO={f3_audit['band80_by_side'].get('NO', 0)}), "
             f"band90 n={f3_audit['band90_all']} "
             f"(YES={f3_audit['band90_by_side'].get('YES', 0)}, NO={f3_audit['band90_by_side'].get('NO', 0)}).")
    L.append(f"- F3 band80 mean fair={f3_audit['fair_mean_band80']:.4f}, realized hit="
             f"{f3_audit['realized_hit_band80']:.4f} (bust={f3_audit['realized_bust_band80']:.4f}); "
             f"band90 realized hit={f3_audit['realized_hit_band90']:.4f} "
             f"(bust={f3_audit['realized_bust_band90']:.4f}).")
    L.append(f"- Maker sim: `shadow_quotes.db` read-only (`?mode=ro`), matched tickers="
             f"{shadow_audit.get('shadow_meta_matched_tickers')}, quotes rows="
             f"{shadow_audit.get('shadow_kalshi_quotes_rows')}; matched sim rows="
             f"{shadow_res.get('sim_rows')}; selected rows={shadow_res.get('selected_rows')}.")
    L.append("- F1 (`2023-24 -> 2024-25`) and F2 (`2023-24..2024-25 -> 2025-26`) expanding "
             "walk-forward, zero gid overlap; F3 zero-refit on full history. Causal player "
             "variance uses strictly earlier actual games per player (ET dates). B=1000 "
             "game/date clustered bootstrap; BH+Holm per family. No raw prediction dumps.\n")

    L.append("## 1. EVT-GPD Tail Shape by Stat Family\n")
    L.append("GPD fitted to bust-surprise severity `S = fair - hit > 0` on historical "
             "ask>=0.70 rows; `xi` is the tail shape, `sigma` the scale, `p_exceed` the "
             "unconditional bust share in that family.\n")
    L.append("| Stat family | n | n_exceed | p_exceed | xi | sigma |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for k, v in evt_summary.items():
        if k.startswith("_"):
            continue
        L.append(f"| {k} | {v['n_train']} | {v['n_exceed']} | {v['p_exceed']:.4f} | "
                 f"{v['xi']:.4f} | {v['sigma']:.4f} |")
    g = evt_summary["_global"]
    L.append(f"| _global | {g['n_train']} | {g['n_exceed']} | {g['p_exceed']:.4f} | "
             f"{g['xi']:.4f} | {g['sigma']:.4f} |")
    L.append("")

    L.append("## 2. OOS Tail Metrics vs Closing Market B1 (Historical F1/F2)\n")
    for fold in ["F1", "F2"]:
        fm = fold_metrics[fold]
        fold_info = fm["metrics"]["_fold"]
        L.append(f"### {fold} (n_train={fold_info['n_train']}, n_test={fold_info['n_test']}, "
                 f"gid_overlap={fold_info['gid_overlap']}, date_overlap={fold_info['date_overlap']})\n")
        L.append("| Group | n | mean ask | mean fair | realized hit | realized-ask | bust | Model | mean p_cal | Brier | LogLoss |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
        for gname, gm in fm["metrics"].items():
            if gname == "_fold":
                continue
            for m in ALL_MODELS:
                mm = gm["models"][m]
                L.append(f"| {gname} | {gm['n']} | {gm['mean_ask']:.4f} | {gm['mean_fair']:.4f} | "
                         f"{gm['realized_hit']:.4f} | {gm['realized_minus_ask']:+.4f} | "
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

    L.append("## 3. Bust-Rate Reduction in >=80% / >=90% Bands (top-decile safest)\n")
    L.append("Selection keeps the top 10% safest legs ranked by Venn-Abers calibrated p_hit "
             "within each band. Reduction = bust_all - bust_safest_decile. Side cells with "
             "n<30 are not estimated (historical NO >=90% test coverage is very thin).\n")
    L.append("| Fold | Group | Model | n | n_sel | coverage | bust_all | bust_decile | reduction | CI95 | BH q |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|")
    for r in all_bust:
        L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['n']} | {r['n_sel']} | "
                 f"{r['coverage']:.3f} | {r['bust_all']:.4f} | {r['bust_safest_decile']:.4f} | "
                 f"{r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | {r.get('bh_q', 1):.4f} |")
    L.append("")

    L.append("## 4. Historical Real-Vig Taker ROI (real-vig ask, exact ceil fee)\n")
    L.append("| Fold | Group | Model | Selection | Cluster | n_sel | hit_rate | mean_ask | ROI | CI95 | BH q |")
    L.append("|---|---|---|---|---|---:|---:|---:|---:|---|---:|")
    for r in all_roi:
        L.append(f"| {r['fold']} | {r['group']} | {r['model']} | {r['selection']} | {r['cluster']} | "
                 f"{r['n_sel']} | {r['hit_rate']:.4f} | {r['mean_ask']:.4f} | {r['roi']:+.4f} | "
                 f"{fmt_ci(r['ci95'])} | {r.get('bh_q', 1):.4f} |")
    L.append("\nHistorical maker ROI is not claimed; maker claims use only the F3 "
             "`shadow_quotes.db` fill-conditional simulation.\n")

    L.append("## 5. Dec-2026 F3 Real Kalshi (zero-refit)\n")
    for gname, gm in f3_metrics.items():
        if gname == "_fit_info":
            continue
        L.append(f"### {gname} (n={gm['n']}, mean ask={gm['mean_ask']:.4f}, "
                 f"mean fair={gm['mean_fair']:.4f}, realized hit={gm['realized_hit']:.4f}, "
                 f"realized-ask={gm['realized_minus_ask']:+.4f}, bust={gm['bust_rate']:.4f})\n")
        L.append("| Model | mean p_cal | Brier | LogLoss | mean p - ask |")
        L.append("|---|---:|---:|---:|---:|")
        for m in ALL_MODELS:
            mm = gm["models"][m]
            L.append(f"| {m} | {mm['mean_p']:.4f} | {mm['brier']:.5f} | {mm['log_loss']:.5f} | "
                     f"{mm['mean_p_minus_ask']:+.4f} |")
        L.append("")
    L.append("### F3 Venn-Abers upper bust-bound diagnostics\n")
    L.append("| Group | Model | mean p_bust_upper | realized bust | frac bust<=upper | mean interval width |")
    L.append("|---|---|---:|---:|---:|---:|")
    for gname, d in f3_va.items():
        for m, v in d.items():
            if not v:
                continue
            L.append(f"| {gname} | {m} | {v['mean_p_bust_upper']:.4f} | {v['realized_bust']:.4f} | "
                     f"{v['frac_bust_le_upper_bound']:.4f} | {v['mean_interval_width']:.4f} |")
    L.append("")
    L.append("### F3 score tests vs B1\n")
    L.append("| Group | Model | Metric | Cluster | n | diff | CI95 | p | BH q |")
    L.append("|---|---|---|---|---:|---:|---|---:|---:|")
    for r in f3_score:
        L.append(f"| {r['group']} | {r['model']} | {r['metric']} | {r['cluster']} | {r['n']} | "
                 f"{r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | {r['p']:.4f} | {r.get('bh_q', 1):.4f} |")
    L.append("")
    L.append("### F3 bust reduction (top-decile safest)\n")
    L.append("| Group | Model | n | n_sel | bust_all | bust_decile | reduction | CI95 | BH q |")
    L.append("|---|---|---:|---:|---:|---:|---:|---|---:|")
    for r in f3_bust:
        L.append(f"| {r['group']} | {r['model']} | {r['n']} | {r['n_sel']} | {r['bust_all']:.4f} | "
                 f"{r['bust_safest_decile']:.4f} | {r['estimate']:+.5f} | {fmt_ci(r['ci95'])} | "
                 f"{r.get('bh_q', 1):.4f} |")
    L.append("")
    L.append("### F3 real-ask taker ROI (exact ceil fee)\n")
    L.append("| Group | Model | Selection | Cluster | n_sel | hit_rate | mean_ask | ROI | CI95 | BH q |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---|---:|")
    for r in f3_roi:
        L.append(f"| {r['group']} | {r['model']} | {r['selection']} | {r['cluster']} | {r['n_sel']} | "
                 f"{r['hit_rate']:.4f} | {r['mean_ask']:.4f} | {r['roi']:+.4f} | {fmt_ci(r['ci95'])} | "
                 f"{r.get('bh_q', 1):.4f} |")
    L.append("")

    L.append("## 6. shadow_quotes.db Fill-Conditional Maker Simulation (F3)\n")
    sm = shadow_res
    if sm.get("available") and sm.get("sim_rows"):
        for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
            b = sm.get(tag, {})
            L.append(f"### {tag}: n={b.get('n')}, fill_rate={b.get('fill_rate')}, "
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
                         f"sel_n={e.get('sel_n')}, sel_roi={e.get('sel_roi')}, "
                         f"sel_dateCI={e.get('sel_ci95_date')}, sel_gameCI={e.get('sel_ci95_game')}")
    else:
        L.append(f"Unavailable or empty: {json.dumps(safe(shadow_res))}")
    L.append("")

    L.append("## 7. Verdict & Gate Detail\n")
    for m in MODELS:
        g = gate[m]
        L.append(f"- **{m}**: score_pass={g['score_pass_by_fold']}, "
                 f"bust_pass={g['bust_pass_by_fold']}, deployable_fix={g['deployable_fix']}, "
                 f"F3_positive={g['f3_positive_real_ask_or_maker']} ({g['f3_positive_reason']}), "
                 f"EDGE={g['edge']}")
    L.append("")
    L.append("## 8. Artifacts & Hygiene\n")
    L.append(f"- `{OUT_STEM}.py`, `{OUT_STEM}.json`, `{OUT_STEM}.md`; 5-line summary appended "
             "to `MASTER_FINDINGS.md`.")
    L.append("- Read-only inputs: `fs_parlay_legs.parquet`, `fs_nba_base.parquet`, "
             "`fs_nhl_dataset.parquet`, `fs_nhl_contracts_features.parquet`, "
             "`fs_nfl_dataset.parquet`, `quote_time_log` snapshots, "
             "`research/forward_tracker/results.jsonl`, read-only `shadow_quotes.db` "
             "(`?mode=ro`). No `master.db`/`pm.db`/`snapshots.db`/WAL/SHM touched; no raw "
             "prediction dumps written; no bets, APIs, secrets, live processes, or git push.")
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    log(f"wrote {MD_PATH}")

    # ---------------- MASTER_FINDINGS 5-line summary ----------------
    m_hist = out["multiplicity"]
    def best_line(rows):
        rs = [r for r in rows if r.get("bh_q", 1) <= 0.05 and r["estimate"] > 0]
        if not rs:
            return "none"
        r = max(rs, key=lambda x: x["estimate"])
        return (f"{r['fold']}|{r['group']}|{r['model']}|{r['metric']}|{r['cluster']} "
                f"diff={r['estimate']:+.5f} CI={r['ci95']} q={r['bh_q']:.4f}")
    f3roi_best = "none"
    if f3_roi:
        r = max(f3_roi, key=lambda x: x["roi"])
        f3roi_best = (f"{r['model']}|{r['group']}|{r['cluster']} n={r['n_sel']} "
                      f"ROI={r['roi']:+.4f} CI={r['ci95']} q={r.get('bh_q', 1):.4f}")
    mf = []
    mf.append(f"## FBQ-398 verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})")
    mf.append(f"1. **Verdict:** **{verdict}** (EDGE={verdict_obj['EDGE']}, "
              f"DEPLOYABLE_FIX={verdict_obj['DEPLOYABLE_FIX']}); EVT-GPD + multi-quantile "
              f"pinball tail-bust classifier with Venn-Abers upper bust bounds, real-vig "
              f"historical F1/F2 walk-forward zero gid overlap, Dec-2026 F3 zero-refit, B=1000 clustered.")
    mf.append(f"2. **Data/coverage:** hist real-vig n={hist_audit['eval_rows']} "
              f"(translated_main_fair excluded={hist_audit['translated_main_fair_excluded_rows']}), "
              f"band80={hist_audit['band80_all']} band90={hist_audit['band90_all']}; "
              f"F3 settled binary={f3_audit['settled_binary_legs']} legs across "
              f"{f3_audit['settled_binary_dates']} ET dates, band80={f3_audit['band80_all']} "
              f"band90={f3_audit['band90_all']}, band80 bust={f3_audit['realized_bust_band80']:.4f}, "
              f"band90 bust={f3_audit['realized_bust_band90']:.4f}.")
    mf.append(f"3. **OOS vs B1 (primary score):** best positive BH<=0.05 = "
              f"{best_line([r for r in all_score if r['family'] == 'primary_score'])}; "
              f"score BH<=0.05 cells={m_hist['hist_score_bh_le05']}/{m_hist['hist_score_m']}, "
              f"bust-reduction BH<=0.05={m_hist['hist_bust_bh_le05']}/{m_hist['hist_bust_m']}, "
              f"hist ROI BH<=0.05={m_hist['hist_roi_bh_le05']}/{m_hist['hist_roi_m']}.")
    mf.append(f"4. **F3 real Kalshi:** best taker ROI={f3roi_best}; shadow maker sim rows="
              f"{sm.get('sim_rows')}, fill_rate_L={sm.get('fill_at_L', {}).get('fill_rate')}, "
              f"E[y|fill_L]={sm.get('fill_at_L', {}).get('y_given_fill')}, "
              f"adverse_selection={sm.get('fill_at_L', {}).get('adverse_selection_fill_minus_all')}.")
    mf.append(f"5. **Artifacts/hygiene:** `{OUT_STEM}.py/.json/.md`; read-only derived parquet + "
              f"odds_hist/shadow_quotes SQLite ?mode=ro, no master.db/pm.db/snapshots.db/WAL/SHM, "
              f"no raw prediction dumps, no bets/APIs/secrets/live processes, no git push.")
    with open(MASTER_PATH, "a", encoding="utf-8") as f:
        f.write("\n" + "\n".join(mf) + "\n")
    log("appended MASTER_FINDINGS summary")
    log(f"DONE verdict={verdict}")


if __name__ == "__main__":
    main()
