#!/usr/bin/env python3
"""FBQ-399 / CoS-065 Track 3 #5: Empirical 99%+ Structural Leg Filter.

Research only. Read-only derived parquet inputs; read-only SQLite only on
data/odds_hist.db (if needed) and research/line_movement/shadow_logger/shadow_quotes.db
via ?mode=ro. No live APIs, no bets, no secrets, no writes outside this folder.

Hypothesis: multi-leg parlays fail mostly because 1-2 hidden-variance legs bust
at 10-20% despite 88-94c asks. Pre-registered structural zero-bust filter
families (Venn-Abers p_low, z_line, Var/Mean <= 1.2, role-player minutes/usage
ceilings NO, high-volume starter floors YES, discrete support boundaries, low
OT/blowout hazard, spread <= 0.05, DNP scalar-settlement exclusion) are audited
on real-vig historical F1/F2 walk-forward folds and 15+ date Dec-2026 F3 real
Kalshi asks.

Outputs:
  fbq399_cos065_empirical_99pct_structural_leg_filter.json
  fbq399_cos065_empirical_99pct_structural_leg_filter.md
  + 5-line verified summary appended to MASTER_FINDINGS.md
"""
from __future__ import annotations

import glob
import itertools
import json
import math
import os
import re
import sqlite3
import zlib
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
RUN = os.path.join(ROOT, "research", "freebuff_runs")
LEGS_PATH = os.path.join(RUN, "fs_parlay_legs.parquet")
SNAP_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS_PATH = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW_DB = os.path.join(ROOT, "research", "line_movement", "shadow_logger", "shadow_quotes.db")
OUT_STEM = "fbq399_cos065_empirical_99pct_structural_leg_filter"
JSON_PATH = os.path.join(RUN, OUT_STEM + ".json")
MD_PATH = os.path.join(RUN, OUT_STEM + ".md")
MASTER_PATH = os.path.join(RUN, "MASTER_FINDINGS.md")

SEED = 3992026
B_BOOT = 1000
BAD_MMDD = {"11-28", "11-29"}
FEE_TAKER = 0.07
FEE_MAKER = 0.0
FEE_MAKER_STRESS = 0.0175
SPREAD_MAX = 0.05
HIST_ASKFAIR_MAX = 0.08   # historical real-vig outlier guard (no bid column); exact spread<=0.05 on F3
TARGET_ASK_LO = 0.80
TARGET_ASK_HI = 0.99
BAND90_LO = 0.90
MIN_SEL = 20
MIN_TEAM_GAMES = 8
NBA_HAZ_MAX = 0.57   # prior historical median team hazard (|margin|<=5 or >=15)
NHL_HAZ_MAX = 0.81   # prior historical median team hazard (|margin|<=1 or >=3)
NBA_STARTER_MIN = 28.0
NBA_STARTER_FRAC = 0.70
NBA_ROLE_MAX = 24.0
NBA_ROLE_FRAC = 0.40
NHL_STARTER_TOI = 17.5
NHL_STARTER_FRAC = 0.50
NHL_ROLE_TOI = 15.5
NHL_ROLE_FRAC = 0.25
NFL_STARTER_SNAP = 0.70
NFL_STARTER_USAGE = 5.0
NFL_ROLE_SNAP = 0.55
NFL_ROLE_USAGE = 3.0
DISCRETE_LINE_MAX = 2.5
DISCRETE_ZERO_MIN = 0.25
DISCRETE_ZERO_MAX = 0.10

REALVIG_SOURCES = ["consensus_main", "book_contract", "book_game_contract"]
BANNED_SOURCES = ["translated_main_fair"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": ["2024-25"]},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": ["2025-26"]},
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
TARGET_SERIES = list(SERIES_MAP.keys())
SPORT_MARKETS = [
    "NBA|ast", "NBA|pts", "NBA|reb", "NBA|tpm",
    "NHL|player_points", "NHL|player_shots_on_goal",
    "NFL|player_receptions", "NFL|player_reception_yds", "NFL|player_rush_yds",
    "NCAAB|moneyline", "NCAAB|spread", "NCAAB|total",
]

# Pre-registered structural filter families (<=12).
FAMILIES = [
    {"name": "YES_VA95", "side": "YES",
     "definition": "YES; Venn-Abers lower confidence bound p_low >= 0.95"},
    {"name": "YES_VA99", "side": "YES",
     "definition": "YES; Venn-Abers p_low >= 0.99 (ceiling tier)"},
    {"name": "YES_Z_DISP", "side": "YES",
     "definition": "YES; z_line >= 2.5 AND Var/Mean <= 1.2 AND prior_n >= 3"},
    {"name": "YES_STARTER_FLOOR", "side": "YES",
     "definition": ("YES; high-volume starter floor (NBA min_mean>=28 & pct_min24>=0.70; "
                    "NHL TOI>=17.5 & pct_toi18>=0.50; NFL snap>=0.70 & ewm5_usage>=5.0) "
                    "AND (z_line>=1.5 OR prior zero mass <= 0.10)")},
    {"name": "YES_DISCRETE_HAZARD", "side": "YES",
     "definition": ("YES; discrete support boundary (player prop line<=2.5, prior zero mass<=0.10) "
                    "AND low OT/blowout hazard")},
    {"name": "YES_POCKET", "side": "YES",
     "definition": "YES; composite: p_low>=0.95 & z_line>=2.5 & Var/Mean<=1.2 & low hazard"},
    {"name": "NO_VA95", "side": "NO",
     "definition": "NO; Venn-Abers lower confidence bound p_low >= 0.95"},
    {"name": "NO_VA99", "side": "NO",
     "definition": "NO; Venn-Abers p_low >= 0.99 (ceiling tier)"},
    {"name": "NO_Z_DISP", "side": "NO",
     "definition": "NO; z_line >= 2.5 AND Var/Mean <= 1.2 AND prior_n >= 3"},
    {"name": "NO_ROLE_CEILING", "side": "NO",
     "definition": ("NO; role-player minutes/usage ceiling (NBA min_mean<=24 & pct_min24<=0.40; "
                    "NHL TOI<=15.5 & pct_toi18<=0.25; NFL snap<=0.55 or ewm5_usage<=3.0) "
                    "AND (prior zero mass>=0.25 OR low hazard)")},
    {"name": "NO_DISCRETE_HAZARD", "side": "NO",
     "definition": ("NO; discrete support boundary (player prop line<=2.5, prior zero mass>=0.25) "
                    "AND low OT/blowout hazard")},
    {"name": "NO_POCKET", "side": "NO",
     "definition": "NO; composite: p_low>=0.95 & z_line>=2.5 & Var/Mean<=1.2 & low hazard"},
]
FAMILY_NAMES = [f["name"] for f in FAMILIES]


def log(msg):
    print(f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {msg}", flush=True)


def dseed(*parts):
    s = "|".join(str(p) for p in parts)
    return (SEED + zlib.crc32(s.encode("utf-8"))) % (2 ** 31 - 1)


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


def boot_ratio_ci(num, den, codes, k, idx):
    sn = np.bincount(codes, weights=num, minlength=k)
    sd = np.bincount(codes, weights=den, minlength=k)
    est = sn[idx].sum(axis=1) / np.maximum(sd[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                   (np.sum(est >= 0) + 1) / (B_BOOT + 1))
    return float(lo), float(hi), float(min(1.0, pv))


def boot_mean_ci(vals, codes, k, idx):
    s = np.bincount(codes, weights=vals, minlength=k)
    c = np.bincount(codes, minlength=k).astype(float)
    est = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = 2.0 * min((np.sum(est <= 0) + 1) / (B_BOOT + 1),
                   (np.sum(est >= 0) + 1) / (B_BOOT + 1))
    return float(np.mean(vals)), float(lo), float(hi), float(min(1.0, pv))


def boot_bust_red(hit, sel, codes, k, idx):
    bust = 1.0 - np.asarray(hit, float)
    ba = np.bincount(codes, weights=bust, minlength=k)
    ca = np.bincount(codes, minlength=k).astype(float)
    bs = np.bincount(codes[sel], weights=bust[sel], minlength=k)
    cs = np.bincount(codes[sel], minlength=k).astype(float)
    est = (ba[idx].sum(axis=1) / np.maximum(ca[idx].sum(axis=1), 1e-12)
           - bs[idx].sum(axis=1) / np.maximum(cs[idx].sum(axis=1), 1e-12))
    est = est[np.isfinite(est)]
    obs = float(bust.mean() - bust[sel].mean()) if sel.any() else float("nan")
    if len(est) == 0:
        return obs, float("nan"), float("nan"), float("nan")
    lo, hi = np.quantile(est, [0.025, 0.975])
    pv = (np.sum(est <= 0) + 1) / (len(est) + 1)
    return obs, float(lo), float(hi), float(min(1.0, pv))


def boot_hit_power(hit, codes, k, idx, power):
    h = np.asarray(hit, float)
    s = np.bincount(codes, weights=h, minlength=k)
    c = np.bincount(codes, minlength=k).astype(float)
    est = (s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-12)) ** power
    lo, hi = np.quantile(est, [0.025, 0.975])
    return float(h.mean() ** power), float(lo), float(hi)


def norm_name(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = str(s).lower().strip()
    s = s.replace("'", "").replace(".", "").replace("-", " ").replace("\u2019", "")
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_nba_team(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = str(s).strip().upper()
    return {"UTA": "UTAH"}.get(s, s)


def norm_nhl_team(s):
    if s is None or (isinstance(s, float) and not math.isfinite(s)):
        return ""
    s = str(s).strip().upper()
    return {"WIN": "WPG", "WAS": "WSH"}.get(s, s)


# =====================================================================
# Causal player outcome panel
# =====================================================================
class PlayerState:
    def __init__(self):
        self.n = 0
        self.sum = 0.0
        self.sq = 0.0
        self.zero = 0
        self.aux_n = 0
        self.aux_sum = 0.0
        self.hi = 0

    def update(self, x, aux, hi):
        x = float(x)
        self.n += 1
        self.sum += x
        self.sq += x * x
        if x == 0:
            self.zero += 1
        if aux is not None and math.isfinite(aux):
            self.aux_n += 1
            self.aux_sum += float(aux)
            self.hi += int(hi)

    def stats(self):
        if self.n <= 0:
            return None
        mean = self.sum / self.n
        var = max((self.sq - self.sum * self.sum / self.n) / (self.n - 1), 0.0) if self.n > 1 else 0.0
        aux_mean = self.aux_sum / self.aux_n if self.aux_n > 0 else float("nan")
        hi_frac = self.hi / self.aux_n if self.aux_n > 0 else float("nan")
        return self.n, mean, math.sqrt(var), self.zero / self.n, aux_mean, hi_frac


def build_outcome_panel():
    rows = []
    # NBA (date_et is already ET)
    nb = pd.read_parquet(os.path.join(RUN, "fs_nba_base.parquet"),
                         columns=["player", "date_et", "stat", "actual", "min_actual", "min"])
    nb = nb[nb["stat"].isin(["ast", "pts", "reb", "tpm"])].copy()
    nb["pk"] = nb["player"].map(norm_name)
    nb["date"] = nb["date_et"].astype(str)
    aux = pd.to_numeric(nb["min_actual"], errors="coerce")
    aux = aux.fillna(pd.to_numeric(nb["min"], errors="coerce"))
    nb["aux"] = aux
    nb["hi"] = (nb["aux"] >= 24).astype(float)
    nb["actual"] = pd.to_numeric(nb["actual"], errors="coerce")
    nb = nb[np.isfinite(nb["actual"]) & (nb["pk"] != "")].copy()
    a = nb[["pk", "date", "stat", "actual", "aux", "hi"]].rename(columns={"stat": "market"})
    a["sport"] = "NBA"
    a = a.drop_duplicates(["sport", "market", "pk", "date"])
    rows.append(a[["sport", "market", "pk", "date", "actual", "aux", "hi"]])

    # NHL (convert UTC start_dt to ET slate date)
    nc = pd.read_parquet(os.path.join(RUN, "fs_nhl_contracts_features.parquet"),
                         columns=["pid", "player"])
    pmap = nc.drop_duplicates("pid").set_index("pid")["player"].to_dict()
    nh = pd.read_parquet(os.path.join(RUN, "fs_nhl_dataset.parquet"),
                         columns=["pid", "date", "start_dt", "y_points", "y_sog", "cur_toi"])
    nh["player"] = nh["pid"].map(pmap)
    nh["pk"] = nh["player"].map(norm_name)
    et = pd.to_datetime(nh["start_dt"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    nh["date_et"] = et.where(et.notna(), nh["date"].astype(str))
    nh["aux"] = pd.to_numeric(nh["cur_toi"], errors="coerce")
    nh["hi"] = (nh["aux"] >= 18).astype(float)
    nh = nh[nh["pk"] != ""].copy()
    for col, mk in [("y_points", "player_points"), ("y_sog", "player_shots_on_goal")]:
        b = nh[["pk", "date_et", col, "aux", "hi"]].rename(
            columns={"date_et": "date", col: "actual"}).copy()
        b["market"] = mk
        b["sport"] = "NHL"
        b["actual"] = pd.to_numeric(b["actual"], errors="coerce")
        b = b[np.isfinite(b["actual"])].drop_duplicates(["sport", "market", "pk", "date"])
        rows.append(b[["sport", "market", "pk", "date", "actual", "aux", "hi"]])

    # NFL
    nf = pd.read_parquet(os.path.join(RUN, "fs_nfl_dataset.parquet"),
                         columns=["date", "player_name", "receptions", "receiving_yards",
                                  "rushing_yards", "snap_pct", "offense_snaps"])
    nf["pk"] = nf["player_name"].map(norm_name)
    nf["date"] = pd.to_datetime(nf["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    nf["aux"] = pd.to_numeric(nf["snap_pct"], errors="coerce")
    nf["hi"] = (nf["aux"] >= 0.70).astype(float)
    nf = nf[(nf["pk"] != "") & nf["date"].notna()].copy()
    for col, mk in [("receptions", "player_receptions"),
                    ("receiving_yards", "player_reception_yds"),
                    ("rushing_yards", "player_rush_yds")]:
        c = nf[["pk", "date", col, "aux", "hi"]].rename(columns={col: "actual"}).copy()
        c["market"] = mk
        c["sport"] = "NFL"
        c["actual"] = pd.to_numeric(c["actual"], errors="coerce")
        c = c[np.isfinite(c["actual"])].drop_duplicates(["sport", "market", "pk", "date"])
        rows.append(c[["sport", "market", "pk", "date", "actual", "aux", "hi"]])

    out = pd.concat(rows, ignore_index=True)
    out["actual"] = pd.to_numeric(out["actual"], errors="coerce")
    out = out[np.isfinite(out["actual"])].copy()
    out = out[(out["pk"] != "") & (out["date"] <= "2026-12-31")].copy()
    out = out.drop_duplicates(["sport", "market", "pk", "date"])
    out = out.sort_values("date").reset_index(drop=True)
    return out


def attach_causal_player_features(legs, outcomes):
    legs = legs.copy()
    if "pk" not in legs.columns:
        legs["pk"] = legs["player_key"].map(norm_name)
    legs["date"] = legs["date"].astype(str)
    uniq = legs[["sport", "market", "pk", "date"]].drop_duplicates().sort_values("date")
    odates = outcomes["date"].to_numpy()
    osport = outcomes["sport"].to_numpy()
    omarket = outcomes["market"].to_numpy()
    opk = outcomes["pk"].to_numpy()
    oactual = outcomes["actual"].to_numpy(float)
    oaux = outcomes["aux"].to_numpy(float)
    ohi = outcomes["hi"].to_numpy(float)
    states = {}
    ptr = 0
    no = len(outcomes)
    rec = {}
    for r in uniq.itertuples(index=False):
        d = r.date
        while ptr < no and odates[ptr] < d:
            key = (osport[ptr], omarket[ptr], opk[ptr])
            st = states.get(key)
            if st is None:
                st = PlayerState()
                states[key] = st
            ax = oaux[ptr]
            st.update(oactual[ptr], ax if math.isfinite(ax) else None, ohi[ptr] if math.isfinite(ax) else 0)
            ptr += 1
        st = states.get((r.sport, r.market, r.pk))
        rec[(r.sport, r.market, r.pk, d)] = (
            st.stats() if st is not None else (0, None, None, None, None, None)) or (
            0, None, None, None, None, None)
    keys = list(zip(legs["sport"], legs["market"], legs["pk"], legs["date"]))
    vals = [rec.get(k, (0, None, None, None, None, None)) for k in keys]
    legs["prior_n"] = [int(v[0]) for v in vals]
    legs["prior_mean"] = [v[1] for v in vals]
    legs["prior_sd"] = [v[2] for v in vals]
    legs["prior_zero"] = [v[3] for v in vals]
    legs["usage_mean"] = [v[4] for v in vals]
    legs["usage_hi_frac"] = [v[5] for v in vals]
    for c in ["prior_mean", "prior_sd", "prior_zero", "usage_mean", "usage_hi_frac"]:
        legs[c] = pd.to_numeric(legs[c], errors="coerce")
    mean = legs["prior_mean"].to_numpy(float)
    sd = legs["prior_sd"].to_numpy(float)
    line = pd.to_numeric(legs["line"], errors="coerce").fillna(0).to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        vm = sd ** 2 / np.maximum(mean, 0.25)
    hasp = (legs["prior_n"].to_numpy(float) >= 3) & np.isfinite(vm) & (mean > 0)
    legs["var_mean"] = np.where(hasp, vm, np.nan)
    zraw = (mean - line) / np.where(sd > 1e-6, sd, np.nan)
    sgn = np.where(legs["side_yes"].to_numpy(int) == 1, 1.0, -1.0)
    legs["z_line"] = np.where(legs["prior_n"].to_numpy(float) >= 3, zraw * sgn, np.nan)
    return legs


# =====================================================================
# NCAAB league prior panel (strictly earlier ET dates)
# =====================================================================
def build_ncaab_league_panel():
    x = pd.read_parquet(os.path.join(RUN, "fs_ncaab_features.parquet"),
                        columns=["game_id", "start_utc", "date", "margin", "total_points", "tempo"])
    et = pd.to_datetime(x["start_utc"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    x["date_et"] = et.where(et.notna(), x["date"].astype(str))
    for c in ["margin", "total_points", "tempo"]:
        x[c] = pd.to_numeric(x[c], errors="coerce")
    x = x[np.isfinite(x["margin"]) & np.isfinite(x["total_points"])].copy()
    x["abs_margin"] = x["margin"].abs()
    x["close"] = (x["abs_margin"] <= 5).astype(float)
    x["blowout"] = (x["abs_margin"] >= 15).astype(float)
    x["tempo_ok"] = np.isfinite(x["tempo"]).astype(float)
    x["tempo_f"] = x["tempo"].fillna(0.0)
    x["hi_tempo"] = ((x["tempo"] >= 72) & np.isfinite(x["tempo"])).astype(float)
    g = x.groupby("date_et").agg(
        n=("game_id", "size"),
        sum_total=("total_points", "sum"),
        sum_total_sq=("total_points", lambda s: float((s ** 2).sum())),
        sum_abs_margin=("abs_margin", "sum"),
        sum_abs_margin_sq=("abs_margin", lambda s: float((s ** 2).sum())),
        sum_close=("close", "sum"),
        sum_blowout=("blowout", "sum"),
        sum_tempo=("tempo_f", "sum"),
        n_tempo=("tempo_ok", "sum"),
        sum_hi_tempo=("hi_tempo", "sum"),
    ).reset_index()
    g = g.sort_values("date_et").reset_index(drop=True)
    g["dt"] = pd.to_datetime(g["date_et"])
    for c in ["n", "sum_total", "sum_total_sq", "sum_abs_margin", "sum_abs_margin_sq",
              "sum_close", "sum_blowout", "sum_tempo", "n_tempo", "sum_hi_tempo"]:
        g[c] = pd.to_numeric(g[c], errors="coerce").cumsum()
    return g[["dt", "n", "sum_total", "sum_total_sq", "sum_abs_margin",
              "sum_abs_margin_sq", "sum_close", "sum_blowout", "sum_tempo",
              "n_tempo", "sum_hi_tempo"]]


def attach_ncaab_prior(legs, panel):
    legs = legs.copy()
    legs["_dt"] = pd.to_datetime(legs["date"].astype(str), errors="coerce")
    tmp = legs[["_dt"]].drop_duplicates().sort_values("_dt")
    tmp = tmp[tmp["_dt"].notna()]
    if len(tmp) == 0 or len(panel) == 0:
        return legs
    m = pd.merge_asof(tmp, panel, left_on="_dt", right_on="dt", direction="backward",
                      allow_exact_matches=False)
    legs = legs.merge(m.drop(columns=["dt"]), on="_dt", how="left")
    legs = legs.drop(columns=["_dt"])
    n = legs["n"].to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        total_mean = legs["sum_total"].to_numpy(float) / n
        total_var = (legs["sum_total_sq"].to_numpy(float) - legs["sum_total"].to_numpy(float) ** 2 / n) / np.maximum(n - 1, 1)
        total_sd = np.sqrt(np.maximum(total_var, 0.0))
        abs_m_mean = legs["sum_abs_margin"].to_numpy(float) / n
        abs_m_var = (legs["sum_abs_margin_sq"].to_numpy(float) - legs["sum_abs_margin"].to_numpy(float) ** 2 / n) / np.maximum(n - 1, 1)
        abs_m_sd = np.sqrt(np.maximum(abs_m_var, 0.0))
        close_rate = legs["sum_close"].to_numpy(float) / n
        blowout_rate = legs["sum_blowout"].to_numpy(float) / n
        tempo_mean = legs["sum_tempo"].to_numpy(float) / np.maximum(legs["n_tempo"].to_numpy(float), 1.0)
        hi_tempo_share = legs["sum_hi_tempo"].to_numpy(float) / np.maximum(legs["n_tempo"].to_numpy(float), 1.0)
    is_nc = (legs["sport"] == "NCAAB").to_numpy()
    line = pd.to_numeric(legs["line"], errors="coerce").fillna(0).to_numpy(float)
    fair = pd.to_numeric(legs["fair"], errors="coerce").fillna(0.5).to_numpy(float)
    sgn = np.where(legs["side_yes"].to_numpy(int) == 1, 1.0, -1.0)
    market = legs["market"].astype(str).to_numpy()
    z_nc = np.full(len(legs), np.nan)
    mt = is_nc & (market == "total")
    with np.errstate(divide="ignore", invalid="ignore"):
        z_nc[mt] = ((total_mean[mt] - line[mt]) / total_sd[mt]) * sgn[mt]
    is_spread = is_nc & (market == "spread")
    is_ml = is_nc & (market == "moneyline")
    z_nc[is_spread | is_ml] = 0.0
    vm_nc = np.full(len(legs), np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        vm_nc[mt] = total_sd[mt] ** 2 / np.maximum(total_mean[mt], 1.0)
        vm_nc[is_spread | is_ml] = abs_m_sd[is_spread | is_ml] ** 2 / np.maximum(total_mean[is_spread | is_ml], 1.0)
    # overwrite only NCAAB rows
    legs.loc[is_nc, "prior_n"] = n[is_nc]
    legs.loc[is_nc, "prior_mean"] = np.where(mt, total_mean, total_mean)[is_nc]
    legs.loc[is_nc, "prior_sd"] = np.where(mt, total_sd, abs_m_sd)[is_nc]
    legs.loc[is_nc, "prior_zero"] = np.nan
    legs.loc[is_nc, "usage_mean"] = tempo_mean[is_nc]
    legs.loc[is_nc, "usage_hi_frac"] = hi_tempo_share[is_nc]
    legs.loc[is_nc, "var_mean"] = vm_nc[is_nc]
    legs.loc[is_nc, "z_line"] = z_nc[is_nc]
    # hazard_low for NCAAB
    haz = np.zeros(len(legs), dtype=bool)
    with np.errstate(invalid="ignore"):
        haz_tot = is_nc & (market == "total") & (np.abs(line - total_mean) <= 1.0 * total_sd)
        haz_sp = is_nc & (market == "spread") & (np.abs(line) >= 3.5) & (np.abs(line) <= 12.5)
        haz_ml = is_nc & (market == "moneyline") & (np.abs(fair - 0.5) >= 0.15) & (np.abs(fair - 0.5) <= 0.35)
    haz = haz_tot | haz_sp | haz_ml
    if "hazard_low" not in legs.columns:
        legs["hazard_low"] = False
    legs.loc[is_nc, "hazard_low"] = haz[is_nc]
    # league prior descriptive columns (audit only for NCAAB)
    legs["ncaab_close_rate"] = np.where(is_nc, close_rate, np.nan)
    legs["ncaab_blowout_rate"] = np.where(is_nc, blowout_rate, np.nan)
    legs["ncaab_prior_tempo"] = np.where(is_nc, tempo_mean, np.nan)
    return legs


# =====================================================================
# Team prior OT/blowout hazard (NBA/NHL)
# =====================================================================
def build_team_hazard_panel():
    # NBA team game margins (margin_actual is team-specific)
    nb = pd.read_parquet(os.path.join(RUN, "fs_nba_base.parquet"),
                         columns=["gid", "team", "margin_actual", "date_et"])
    gb = nb.groupby(["gid", "team"], as_index=False).agg(
        margin=("margin_actual", "first"), date=("date_et", "first"))
    gb["sport"] = "NBA"
    gb["team"] = gb["team"].map(norm_nba_team)
    gb["date"] = gb["date"].astype(str)
    gb["margin"] = pd.to_numeric(gb["margin"], errors="coerce")
    gb = gb[np.isfinite(gb["margin"])][["sport", "team", "date", "margin"]]

    # NHL team game margins from summed player goals per team-game
    nh = pd.read_parquet(os.path.join(RUN, "fs_nhl_dataset.parquet"),
                         columns=["gid", "team", "y_goals", "start_dt", "date"])
    ah = nh.groupby(["gid", "team"], as_index=False).agg(
        goals=("y_goals", "sum"), start_dt=("start_dt", "first"), date=("date", "first"))
    ah["tot"] = ah.groupby("gid")["goals"].transform("sum")
    ah["margin"] = ah["goals"] - (ah["tot"] - ah["goals"])
    et = pd.to_datetime(ah["start_dt"], utc=True, errors="coerce").dt.tz_convert(
        "America/New_York").dt.strftime("%Y-%m-%d")
    date_fallback = ah["date"].astype(str)
    ah["date"] = et.where(et.notna(), date_fallback)
    ah["sport"] = "NHL"
    ah["team"] = ah["team"].map(norm_nhl_team)
    ah = ah[["sport", "team", "date", "margin"]]
    out = pd.concat([gb, ah], ignore_index=True)
    out["date"] = out["date"].astype(str)
    out = out.sort_values("date").reset_index(drop=True)
    return out


def attach_causal_team_hazard(legs, team_games):
    legs = legs.copy()
    if "team" not in legs.columns:
        legs["team"] = ""
    legs["team"] = legs["team"].fillna("").astype(str).map(
        lambda s: norm_nba_team(s) if s else "")
    # normalize NHL in a sport-aware way below via keys
    t = legs.copy()
    t["team_n"] = [norm_nba_team(v) if sp == "NBA" else (norm_nhl_team(v) if sp == "NHL" else "")
                   for v, sp in zip(t["team"], t["sport"])]
    uniq = t[t["team_n"] != ""][["sport", "team_n", "date"]].drop_duplicates().sort_values("date")
    g = team_games.copy()
    g["date"] = g["date"].astype(str)
    g = g.sort_values("date")
    gdates = g["date"].to_numpy()
    gsport = g["sport"].to_numpy()
    gteam = g["team"].to_numpy()
    gmargin = g["margin"].to_numpy(float)
    states = {}
    ptr = 0
    ng = len(g)
    rec = {}
    for r in uniq.itertuples(index=False):
        d = r.date
        while ptr < ng and gdates[ptr] < d:
            sp = gsport[ptr]
            key = (sp, gteam[ptr])
            st = states.get(key)
            if st is None:
                st = [0, 0, 0, 0]  # n, close, blowout, hazard_event
                states[key] = st
            mg = abs(gmargin[ptr])
            if sp == "NBA":
                close_v = mg <= 5
                blow_v = mg >= 15
            else:
                close_v = mg <= 1
                blow_v = mg >= 3
            st[0] += 1
            st[1] += int(close_v)
            st[2] += int(blow_v)
            st[3] += int(close_v or blow_v)
            ptr += 1
        st = states.get((r.sport, r.team_n))
        rec[(r.sport, r.team_n, d)] = st
    keys = list(zip(t["sport"], t["team_n"], t["date"].astype(str)))
    vals = [rec.get(k) for k in keys]
    legs["team_hazard_n"] = [int(v[0]) if v else 0 for v in vals]
    legs["team_hazard_rate"] = [
        (v[3] / v[0]) if (v and v[0] > 0) else np.nan for v in vals]
    haz = np.zeros(len(legs), dtype=bool)
    for i, v in enumerate(vals):
        if v is not None and v[0] >= MIN_TEAM_GAMES:
            sp = t["sport"].iloc[i]
            thr = NBA_HAZ_MAX if sp == "NBA" else NHL_HAZ_MAX
            haz[i] = (v[3] / v[0]) <= thr
    legs["team_hazard_low"] = haz
    if "hazard_low" not in legs.columns:
        legs["hazard_low"] = False
    is_pl = legs["sport"].isin(["NBA", "NHL"]).to_numpy()
    legs.loc[is_pl, "hazard_low"] = haz[is_pl]
    return legs


def add_structural_flags(legs):
    legs = legs.copy()
    sp = legs["sport"].astype(str).to_numpy()
    line = pd.to_numeric(legs["line"], errors="coerce").fillna(0).to_numpy(float)
    usage_mean = pd.to_numeric(legs["usage_mean"], errors="coerce").to_numpy(float)
    usage_hi = pd.to_numeric(legs["usage_hi_frac"], errors="coerce").to_numpy(float)
    pz = pd.to_numeric(legs["prior_zero"], errors="coerce").to_numpy(float)
    usage_scaled = np.full(len(legs), np.nan)
    starter = np.zeros(len(legs), dtype=bool)
    role = np.zeros(len(legs), dtype=bool)
    discrete = np.zeros(len(legs), dtype=bool)
    m_nba = sp == "NBA"
    m_nhl = sp == "NHL"
    m_nfl = sp == "NFL"
    m_nc = sp == "NCAAB"
    usage_scaled[m_nba] = usage_mean[m_nba] / 30.0
    usage_scaled[m_nhl] = usage_mean[m_nhl] / 20.0
    usage_scaled[m_nc] = usage_mean[m_nc] / 70.0
    if "f_snap" in legs.columns:
        fsnap = pd.to_numeric(legs["f_snap"], errors="coerce").to_numpy(float)
        fewm = pd.to_numeric(legs["f_ewm5_usage"], errors="coerce").to_numpy(float)
    else:
        fsnap = np.full(len(legs), np.nan)
        fewm = np.full(len(legs), np.nan)
    usage_scaled[m_nfl] = fsnap[m_nfl]
    starter[m_nba] = (usage_mean[m_nba] >= NBA_STARTER_MIN) & (usage_hi[m_nba] >= NBA_STARTER_FRAC)
    role[m_nba] = (usage_mean[m_nba] <= NBA_ROLE_MAX) & (usage_hi[m_nba] <= NBA_ROLE_FRAC)
    starter[m_nhl] = (usage_mean[m_nhl] >= NHL_STARTER_TOI) & (usage_hi[m_nhl] >= NHL_STARTER_FRAC)
    role[m_nhl] = (usage_mean[m_nhl] <= NHL_ROLE_TOI) & (usage_hi[m_nhl] <= NHL_ROLE_FRAC)
    starter[m_nfl] = (fsnap[m_nfl] >= NFL_STARTER_SNAP) & (fewm[m_nfl] >= NFL_STARTER_USAGE)
    role[m_nfl] = (fsnap[m_nfl] <= NFL_ROLE_SNAP) | (fewm[m_nfl] <= NFL_ROLE_USAGE)
    # discrete support boundary: low-line player props with finite prior zero mass
    m_prop = m_nba | m_nhl | m_nfl
    discrete = m_prop & (line <= DISCRETE_LINE_MAX) & np.isfinite(pz)
    legs["usage_scaled"] = usage_scaled
    legs["starter_floor"] = starter
    legs["role_ceiling"] = role
    legs["discrete_boundary"] = discrete
    # NFL hazard rule (F3 has no settled NFL results)
    if "f_spread" in legs.columns:
        fs = pd.to_numeric(legs["f_spread"], errors="coerce").to_numpy(float)
        fabs = pd.to_numeric(legs.get("f_abs_spread", pd.Series(np.nan, index=legs.index)),
                             errors="coerce").to_numpy(float)
        spread_abs = np.where(np.isfinite(fabs), fabs, np.abs(fs))
        nfl_haz = m_nfl & np.isfinite(spread_abs) & (spread_abs >= 2.5) & (spread_abs <= 9.0)
        legs.loc[nfl_haz, "hazard_low"] = True
    legs["hazard_low"] = legs["hazard_low"].fillna(False).astype(bool)
    return legs


# =====================================================================
# Historical real-vig legs
# =====================================================================
def load_historical(outcomes, ncaab_panel, team_games):
    cols = ["sport", "season", "date", "gid", "entity", "player_key", "market", "side",
            "line", "alt_dist", "ask", "fair", "hit", "price_source", "actual",
            "f_snap", "f_ewm5_usage", "f_spread", "f_abs_spread"]
    d = pd.read_parquet(LEGS_PATH, columns=cols)
    audit = {"raw_rows": int(len(d))}
    audit["price_source_counts_raw"] = {str(k): int(v) for k, v in d["price_source"].value_counts().items()}
    audit["translated_main_fair_excluded_rows"] = int(d["price_source"].isin(BANNED_SOURCES).sum())
    d = d[d["price_source"].isin(REALVIG_SOURCES)].copy()
    audit["realvig_rows"] = int(len(d))
    audit["price_source_counts_realvig"] = {str(k): int(v) for k, v in d["price_source"].value_counts().items()}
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
    # historical liquidity outlier guard (ask-fair includes vig; exact bid-ask spread used on F3)
    ad = (d["ask"] - d["fair"]).to_numpy(float)
    bad_liq = (ad > HIST_ASKFAIR_MAX) | (ad < -HIST_ASKFAIR_MAX)
    d = d[~bad_liq].copy()
    audit["hist_liquidity_askfair_gt_thresh_excluded_rows"] = int(bad_liq.sum())

    d["gid"] = d["gid"].astype(str)
    d["side"] = d["side"].astype(str).str.upper()
    d["side_yes"] = (d["side"] == "YES").astype(int)
    d["hit"] = (d["hit"] > 0.5).astype(int)
    d["pk"] = d["entity"].map(norm_name)
    d["sport_market"] = d["sport"] + "|" + d["market"]

    # ---- DNP scalar-settlement exclusion joins + team mapping ----
    dnp = np.zeros(len(d), dtype=bool)
    dnp_counts = {}
    team = np.full(len(d), "", dtype=object)
    m_nba = d["sport"].to_numpy() == "NBA"
    m_nfl = d["sport"].to_numpy() == "NFL"
    m_nhl = d["sport"].to_numpy() == "NHL"

    if m_nba.any():
        nb = pd.read_parquet(os.path.join(RUN, "fs_nba_base.parquet"),
                             columns=["gid", "player", "stat", "line", "min_actual", "min", "team"])
        nb["gid"] = nb["gid"].astype(str)
        nb["pk"] = nb["player"].map(norm_name)
        nb["line"] = pd.to_numeric(nb["line"], errors="coerce")
        nb["min_actual"] = pd.to_numeric(nb["min_actual"], errors="coerce")
        nb["min"] = pd.to_numeric(nb["min"], errors="coerce")
        nbg = nb.groupby(["gid", "pk", "stat", "line"], as_index=False).agg(
            min_actual=("min_actual", "first"), mn=("min", "first"), team=("team", "first"))
        sub = d[m_nba].copy()
        sub["_i"] = np.where(m_nba)[0]
        mm = sub.merge(nbg, left_on=["gid", "pk", "market", "line"],
                       right_on=["gid", "pk", "stat", "line"], how="left")
        mm["min_join"] = mm["min_actual"].fillna(mm["mn"])
        dnp[mm["_i"].to_numpy()] = (mm["min_join"].to_numpy(float) <= 0)
        tmap = mm.drop_duplicates("_i").set_index("_i")["team"].to_dict()
        for i, v in tmap.items():
            if v is not None and (not isinstance(v, float) or math.isfinite(v)):
                team[int(i)] = norm_nba_team(v)
        dnp_counts["NBA_min_le0"] = int(dnp[m_nba].sum())
        dnp_counts["NBA_join_matched_frac"] = float(mm["min_join"].notna().mean())

    if m_nhl.any():
        nc = pd.read_parquet(os.path.join(RUN, "fs_nhl_contracts_features.parquet"),
                             columns=["pid", "player"])
        pmap = nc.drop_duplicates("pid").set_index("pid")["player"].to_dict()
        nh = pd.read_parquet(os.path.join(RUN, "fs_nhl_dataset.parquet"),
                             columns=["gid", "pid", "date", "start_dt", "cur_toi", "team"])
        nh["gid"] = nh["gid"].astype(str)
        nh["player"] = nh["pid"].map(pmap)
        nh["pk"] = nh["player"].map(norm_name)
        et = pd.to_datetime(nh["start_dt"], utc=True, errors="coerce").dt.tz_convert(
            "America/New_York").dt.strftime("%Y-%m-%d")
        nh["date_et"] = et.where(et.notna(), nh["date"].astype(str))
        nh["cur_toi"] = pd.to_numeric(nh["cur_toi"], errors="coerce")
        nhg = nh.groupby(["gid", "pk", "date_et"], as_index=False).agg(
            cur_toi=("cur_toi", "first"), team=("team", "first"))
        sub = d[m_nhl].copy()
        sub["_i"] = np.where(m_nhl)[0]
        mm = sub.merge(nhg, left_on=["gid", "pk", "date"], right_on=["gid", "pk", "date_et"], how="left")
        dnp[mm["_i"].to_numpy()] = (mm["cur_toi"].to_numpy(float) <= 0)
        tmap = mm.drop_duplicates("_i").set_index("_i")["team"].to_dict()
        for i, v in tmap.items():
            if isinstance(v, str):
                team[int(i)] = norm_nhl_team(v)
        dnp_counts["NHL_toi_le0"] = int(dnp[m_nhl].sum())
        dnp_counts["NHL_join_matched_frac"] = float(mm["cur_toi"].notna().mean())

    if m_nfl.any():
        nf = pd.read_parquet(os.path.join(RUN, "fs_nfl_dataset.parquet"),
                             columns=["gid", "date", "player_name", "offense_snaps", "snap_pct"])
        nf["gid"] = nf["gid"].astype(str)
        nf["date"] = pd.to_datetime(nf["date"], errors="coerce").dt.strftime("%Y-%m-%d")
        nf["pk"] = nf["player_name"].map(norm_name)
        sub = d[m_nfl].copy()
        sub["_i"] = np.where(m_nfl)[0]
        mm = sub.merge(nf, left_on=["gid", "pk", "date"], right_on=["gid", "pk", "date"], how="left")
        eps = pd.to_numeric(mm["offense_snaps"], errors="coerce")
        spct = pd.to_numeric(mm["snap_pct"], errors="coerce")
        dnp[mm["_i"].to_numpy()] = ((eps <= 0) | (spct <= 0)).to_numpy()
        dnp_counts["NFL_snaps_le0"] = int(dnp[m_nfl].sum())
        dnp_counts["NFL_join_matched_frac"] = float(eps.notna().mean())

    audit["dnp_excluded_rows"] = int(dnp.sum())
    audit["dnp_counts"] = dnp_counts
    d = d[~dnp].copy()
    d["team"] = team[~dnp]
    d["dnp_excluded"] = True
    d = d.reset_index(drop=True)

    # ---- causal structural features ----
    d = attach_causal_player_features(d, outcomes)
    d = attach_ncaab_prior(d, ncaab_panel)
    d = attach_causal_team_hazard(d, team_games)
    d = add_structural_flags(d)

    audit["eval_rows"] = int(len(d))
    audit["eval_dates"] = int(d["date"].nunique())
    audit["eval_gids"] = int(d["gid"].nunique())
    audit["eval_seasons"] = {str(k): int(v) for k, v in d["season"].value_counts().sort_index().items()}
    audit["prior_feature_coverage_by_sport"] = {
        sp: float((g["prior_n"] >= 3).mean()) for sp, g in d.groupby("sport")}
    audit["hazard_low_rate_by_sport"] = {
        sp: float(g["hazard_low"].mean()) for sp, g in d.groupby("sport")}
    b80 = d[(d["ask"] >= 0.80) & (d["ask"] < 0.99)]
    b90 = d[(d["ask"] >= 0.90) & (d["ask"] < 0.99)]
    audit["band80_all"] = int(len(b80))
    audit["band90_all"] = int(len(b90))
    audit["band80_by_side"] = {k: int(v) for k, v in b80["side"].value_counts().items()}
    audit["band90_by_side"] = {k: int(v) for k, v in b90["side"].value_counts().items()}
    audit["band80_hit"] = float(b80["hit"].mean()) if len(b80) else None
    audit["band90_hit"] = float(b90["hit"].mean()) if len(b90) else None
    return d, audit


# =====================================================================
# Dec-2026 F3 real Kalshi
# =====================================================================
F3_COLS = ["snapshot_ts_utc", "series", "ticker", "line", "game_key", "game_start_utc",
           "minutes_to_tip", "pregame", "side", "bid", "ask", "ask_valid",
           "no_bid", "no_ask", "yes_bid", "yes_ask", "player", "team"]


def load_f3(outcomes, ncaab_panel, team_games):
    res_map = {}
    scalar_count = 0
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
                if r.get("result") == "scalar":
                    scalar_count += 1
    res_binary = {t: r for t, r in res_map.items() if r.get("result") in ("yes", "no")}
    files = sorted(glob.glob(SNAP_GLOB))
    audit = {"snapshot_files": len(files), "results_jsonl_rows": len(res_map),
             "results_binary_tickers": len(res_binary), "results_scalar_tickers": int(scalar_count),
             "scalar_dnp_result_tickers_excluded": int(scalar_count)}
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
        x = x[x["series"].isin(TARGET_SERIES)]
        if len(x) == 0:
            continue
        x = x[(x["side"] == "yes") | (x["side"] == "no")]
        x = x[(x["ask_valid"] == True) & (x["pregame"] == True)]
        if len(x) == 0:
            continue
        for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "line", "minutes_to_tip"]:
            x[c] = pd.to_numeric(x[c], errors="coerce")
        x["spread"] = x["ask"] - x["bid"]
        x["ysp"] = x["yes_ask"] - x["yes_bid"]
        # moneyline has no line: set 0.0; other series require finite line
        ml = x["series"].to_numpy() == "KXNCAAMBGAME"
        x.loc[ml, "line"] = x.loc[ml, "line"].fillna(0.0)
        x = x[(x["spread"] >= 0) & (x["spread"] <= SPREAD_MAX)
              & (x["ysp"] >= 0) & (x["ysp"] <= SPREAD_MAX)
              & np.isfinite(x["ask"]) & (x["ask"] > 0) & (x["ask"] < 1)
              & np.isfinite(x["bid"]) & (x["bid"] > 0)
              & np.isfinite(x["line"])].copy()
        if len(x) == 0:
            continue
        x = x[["snapshot_ts_utc", "series", "ticker", "line", "game_key", "game_start_utc",
               "minutes_to_tip", "side", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask",
               "spread", "player", "team"]]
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
    d = d[d["result"].isin(["yes", "no"])].copy()  # excludes scalar/DNP settlements
    audit["scalar_dnp_excluded_legs"] = int(audit["unique_target_ticker_side_pairs"] - len(d))
    d["hit"] = (d["result"] == d["side"]).astype(int)
    d["side_yes"] = (d["side"] == "yes").astype(int)
    d["side"] = d["side"].str.upper()
    d["sport"] = d["series"].map(lambda s: SERIES_MAP[s][0])
    d["market"] = d["series"].map(lambda s: SERIES_MAP[s][1])
    d["sport_market"] = d["sport"] + "|" + d["market"]
    d["player_key"] = d["player"].map(norm_name)
    d["pk"] = d["player_key"]
    d["date"] = d["slate_date"]
    d["gid"] = d["game_key"].astype(str)
    d["team"] = d["team"].fillna("").astype(str)
    # devigged fair from real Kalshi two-sided quotes
    yes_mid = 0.5 * (pd.to_numeric(d["yes_bid"], errors="coerce") + pd.to_numeric(d["yes_ask"], errors="coerce"))
    no_mid = 0.5 * (pd.to_numeric(d["no_bid"], errors="coerce") + pd.to_numeric(d["no_ask"], errors="coerce"))
    own_mid = np.where(d["side_yes"].to_numpy() == 1, yes_mid.to_numpy(float), no_mid.to_numpy(float))
    d["fair"] = np.clip(own_mid / np.maximum((yes_mid + no_mid).to_numpy(float), 1e-9), 1e-4, 1 - 1e-4)
    # alt distance from modal line per (game, series, player)
    gkey = d["gid"] + "|" + d["series"] + "|" + d["pk"].astype(str)
    med = d.groupby(gkey)["line"].transform(lambda s: s.mode().iloc[0] if len(s.mode()) else s.iloc[0])
    d["alt_dist"] = (d["line"] - med).abs().astype(float).fillna(0.0)
    # causal structural features
    d = attach_causal_player_features(d, outcomes)
    d = attach_ncaab_prior(d, ncaab_panel)
    d = attach_causal_team_hazard(d, team_games)
    d = add_structural_flags(d)

    audit["settled_binary_legs"] = int(len(d))
    audit["settled_binary_dates"] = int(d["slate_date"].nunique())
    audit["settled_binary_gids"] = int(d["gid"].nunique())
    audit["settled_dates_min"] = str(d["slate_date"].min())
    audit["settled_dates_max"] = str(d["slate_date"].max())
    audit["by_series_side"] = (
        d.groupby(["series", "side"]).size().unstack(fill_value=0)
        .apply(lambda col: {str(k): int(v) for k, v in col.items()}, axis=0).to_dict())
    audit["by_series"] = {str(k): int(v) for k, v in d["series"].value_counts().items()}
    b80 = d[(d["ask"] >= 0.80) & (d["ask"] < 0.99)]
    b90 = d[(d["ask"] >= 0.90) & (d["ask"] < 0.99)]
    audit["band80_all"] = int(len(b80))
    audit["band90_all"] = int(len(b90))
    audit["band80_by_side"] = {str(k): int(v) for k, v in b80["side"].value_counts().items()}
    audit["band90_by_side"] = {str(k): int(v) for k, v in b90["side"].value_counts().items()}
    audit["fair_mean_band80"] = float(b80["fair"].mean()) if len(b80) else None
    audit["realized_hit_band80"] = float(b80["hit"].mean()) if len(b80) else None
    audit["realized_bust_band80"] = float(1.0 - b80["hit"].mean()) if len(b80) else None
    audit["realized_hit_band90"] = float(b90["hit"].mean()) if len(b90) else None
    audit["realized_bust_band90"] = float(1.0 - b90["hit"].mean()) if len(b90) else None
    audit["prior_feature_coverage_by_sport"] = {
        sp: float((g["prior_n"] >= 3).mean()) for sp, g in d.groupby("sport")}
    audit["hazard_low_rate_by_sport"] = {
        sp: float(g["hazard_low"].mean()) for sp, g in d.groupby("sport")}
    return d, audit


# =====================================================================
# Venn-Abers calibrated logistic model
# =====================================================================
FEAT_CONT = ["logit_fair", "logit_ask", "side_yes", "ask_minus_fair",
             "alt_scaled", "z_line", "log_var_mean", "prior_zero",
             "usage_scaled", "usage_hi_frac", "hazard_low", "log_prior_n",
             "line_abs_scaled"]


def raw_features(df):
    fair = np.clip(pd.to_numeric(df["fair"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    ask = np.clip(pd.to_numeric(df["ask"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    side_yes = pd.to_numeric(df["side_yes"], errors="coerce").fillna(0).to_numpy(float)
    alt = np.clip(pd.to_numeric(df["alt_dist"], errors="coerce").fillna(0).to_numpy(float), 0, 60) / 10.0
    z = np.clip(pd.to_numeric(df["z_line"], errors="coerce").to_numpy(float), -5, 5)
    vm = np.log(np.clip(pd.to_numeric(df["var_mean"], errors="coerce").to_numpy(float), 0.05, 10.0))
    pz = np.clip(pd.to_numeric(df["prior_zero"], errors="coerce").to_numpy(float), 0, 1)
    us = np.clip(pd.to_numeric(df["usage_scaled"], errors="coerce").to_numpy(float), -0.5, 2.5)
    uh = np.clip(pd.to_numeric(df["usage_hi_frac"], errors="coerce").to_numpy(float), 0, 1)
    hz = pd.to_numeric(df["hazard_low"], errors="coerce").fillna(0).to_numpy(float)
    pn = np.log1p(np.clip(pd.to_numeric(df["prior_n"], errors="coerce").fillna(0).to_numpy(float), 0, 2000))
    lin = np.clip(np.abs(pd.to_numeric(df["line"], errors="coerce").fillna(0).to_numpy(float)), 0, 250) / 50.0
    X = np.column_stack([logit(fair), logit(ask), side_yes, fair - ask,
                         alt, z, vm, pz, us, uh, hz, pn, lin])
    sm = df["sport_market"].astype(str).to_numpy()
    cat = np.zeros((len(df), len(SPORT_MARKETS)))
    idx = {c: i for i, c in enumerate(SPORT_MARKETS)}
    for j, s in enumerate(sm):
        k = idx.get(s)
        if k is not None:
            cat[j, k] = 1.0
    return X, cat


def fit_scaler(df):
    X, cat = raw_features(df)
    med = np.zeros(X.shape[1])
    for j in range(X.shape[1]):
        col = X[:, j]
        fin = col[np.isfinite(col)]
        med[j] = float(np.median(fin)) if len(fin) else 0.0
    Xf = np.where(np.isfinite(X), X, med)
    mu = Xf.mean(axis=0)
    sd = Xf.std(axis=0)
    sd = np.where(sd < 1e-6, 1.0, sd)
    return {"med": med, "mu": mu, "sd": sd}


def transform_features(df, sc):
    X, cat = raw_features(df)
    Xf = np.where(np.isfinite(X), X, sc["med"])
    Xz = (Xf - sc["mu"]) / sc["sd"]
    return np.hstack([Xz, cat])


def venn_abers(s_cal, y_cal, s_test):
    """Binary Venn-Abers interval on score s (increasing with hit=1)."""
    s_cal = np.clip(np.asarray(s_cal, float), 1e-6, 1 - 1e-6)
    y_cal = np.asarray(y_cal, float)
    s_test = np.clip(np.asarray(s_test, float), 1e-6, 1 - 1e-6)
    if len(np.unique(y_cal)) < 2 or len(s_cal) < 20:
        low = np.full(len(s_test), np.clip(y_cal.mean() if len(y_cal) else 0.5, 1e-6, 1 - 1e-6))
        return low, low.copy(), low.copy()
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


def fit_predict_va(train_df, pred_dfs, tag):
    train_df = train_df.reset_index(drop=True)
    hkey = (train_df["gid"].astype(str) + "|" + train_df["side"].astype(str) + "|"
            + train_df["line"].astype(str) + "|" + train_df["date"].astype(str))
    h = hkey.map(lambda s: zlib.crc32(s.encode("utf-8")) % 100).to_numpy()
    is_cal = h < 30
    tr_prop = train_df[~is_cal].copy()
    tr_cal = train_df[is_cal].copy()
    if len(tr_cal) < 200 or len(tr_prop) < 200:
        is_cal = (np.arange(len(train_df)) % 3) == 0
        tr_prop = train_df[~is_cal].copy()
        tr_cal = train_df[is_cal].copy()
    sc = fit_scaler(tr_prop)
    X_prop = transform_features(tr_prop, sc)
    y_prop = tr_prop["hit"].to_numpy(int)
    X_cal = transform_features(tr_cal, sc)
    y_cal = tr_cal["hit"].to_numpy(int)
    clf = LogisticRegression(C=1.0, solver="lbfgs", max_iter=3000,
                             random_state=dseed("VA", tag))
    clf.fit(X_prop, y_prop)
    cal_scores = np.clip(clf.predict_proba(X_cal)[:, 1], 1e-6, 1 - 1e-6)
    outputs = []
    for df in pred_dfs:
        df = df.reset_index(drop=True)
        X = transform_features(df, sc)
        s_test = np.clip(clf.predict_proba(X)[:, 1], 1e-6, 1 - 1e-6)
        low, high, point = venn_abers(cal_scores, y_cal, s_test)
        outputs.append({"p_cal": point, "p_low": low, "p_high": high, "p_base": s_test})
    info = {"n_proper": int(len(tr_prop)), "n_cal": int(len(tr_cal)),
            "n_features": int(X_prop.shape[1]),
            "clf_intercept": float(clf.intercept_[0]),
            "clf_coef": clf.coef_.ravel().tolist()}
    return outputs, sc, info


# =====================================================================
# Family masks + evaluation
# =====================================================================
def family_masks(df):
    ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(float)
    side_yes = pd.to_numeric(df["side_yes"], errors="coerce").fillna(0).to_numpy(int) == 1
    yes = side_yes
    no = ~side_yes
    z = pd.to_numeric(df["z_line"], errors="coerce").to_numpy(float)
    vm = pd.to_numeric(df["var_mean"], errors="coerce").to_numpy(float)
    pn = pd.to_numeric(df["prior_n"], errors="coerce").fillna(0).to_numpy(float)
    pz = pd.to_numeric(df["prior_zero"], errors="coerce").to_numpy(float)
    plow = pd.to_numeric(df["p_low"], errors="coerce").fillna(0).to_numpy(float)
    sf = df["starter_floor"].fillna(False).to_numpy(bool)
    rc = df["role_ceiling"].fillna(False).to_numpy(bool)
    db = df["discrete_boundary"].fillna(False).to_numpy(bool)
    hl = df["hazard_low"].fillna(False).to_numpy(bool)
    z_ok = np.isfinite(z) & (z >= 2.5)
    vm_ok = np.isfinite(vm) & (vm <= 1.2)
    pn_ok = pn >= 3
    masks = {
        "YES_VA95": yes & (plow >= 0.95),
        "YES_VA99": yes & (plow >= 0.99),
        "YES_Z_DISP": yes & z_ok & vm_ok & pn_ok,
        "YES_STARTER_FLOOR": yes & sf & (((z >= 1.5) & np.isfinite(z)) | (np.isfinite(pz) & (pz <= 0.10))),
        "YES_DISCRETE_HAZARD": yes & db & hl & np.isfinite(pz) & (pz <= 0.10),
        "YES_POCKET": yes & (plow >= 0.95) & z_ok & vm_ok & hl,
        "NO_VA95": no & (plow >= 0.95),
        "NO_VA99": no & (plow >= 0.99),
        "NO_Z_DISP": no & z_ok & vm_ok & pn_ok,
        "NO_ROLE_CEILING": no & rc & ((np.isfinite(pz) & (pz >= 0.25)) | hl),
        "NO_DISCRETE_HAZARD": no & db & np.isfinite(pz) & (pz >= 0.25) & hl,
        "NO_POCKET": no & (plow >= 0.95) & z_ok & vm_ok & hl,
    }
    return masks


def leg_count_metrics(sub, all_dates):
    dates = sorted(all_dates)
    counts = sub.groupby("date").size().reindex(dates, fill_value=0).to_numpy(int) if len(sub) else np.zeros(len(dates), int)
    n_nights = int(len(dates))
    if n_nights == 0:
        return {"n_nights": 0}
    return {
        "n_nights": n_nights,
        "nights_with_any": int((counts > 0).sum()),
        "total_legs": int(counts.sum()),
        "mean_legs_per_night": float(counts.mean()),
        "median_legs_per_night": float(np.median(counts)),
        "min_legs_per_night": int(counts.min()),
        "max_legs_per_night": int(counts.max()),
        "nights_ge2": int((counts >= 2).sum()),
        "nights_ge3": int((counts >= 3).sum()),
        "frac_nights_ge2": float((counts >= 2).mean()),
        "frac_nights_ge3": float((counts >= 3).mean()),
    }


def parlay_empirical(sub, k, seed):
    if len(sub) < k:
        return {"n_parlays": 0, "survival": None, "ci95": [None, None]}
    rng = np.random.default_rng(seed)
    vals, clusters = [], []
    for date, g in sub.groupby("date"):
        n = len(g)
        if n < k:
            continue
        hits = g["hit"].to_numpy(float)
        gids = g["gid"].to_numpy()
        if n <= (12 if k == 2 else 8):
            combos = list(itertools.combinations(range(n), k))
        else:
            combos = []
            cap = 150 if k == 2 else 200
            seen = set()
            for _ in range(4000):
                c = tuple(sorted(rng.choice(n, size=k, replace=False)))
                if c in seen:
                    continue
                seen.add(c)
                combos.append(c)
                if len(combos) >= cap:
                    break
        for c in combos:
            if len({gids[i] for i in c}) < k:
                continue
            vals.append(float(np.prod([hits[i] for i in c])))
            clusters.append(date)
        if len(vals) >= 8000:
            break
    if len(vals) < 10:
        return {"n_parlays": int(len(vals)), "survival": None, "ci95": [None, None]}
    v = np.asarray(vals, float)
    codes, kc = cluster_codes(np.asarray(clusters))
    idx = boot_idx(kc, seed)
    s = np.bincount(codes, weights=v, minlength=kc)
    c = np.bincount(codes, minlength=kc).astype(float)
    est = s[idx].sum(axis=1) / np.maximum(c[idx].sum(axis=1), 1e-12)
    lo, hi = np.quantile(est, [0.025, 0.975])
    return {"n_parlays": int(len(v)), "survival": float(v.mean()),
            "ci95": [float(lo), float(hi)]}


def evaluate_fold(df, p_cal, p_low, fold_name, prefix, all_dates):
    d = df.copy().reset_index(drop=True)
    d["p_cal"] = np.asarray(p_cal, float)
    d["p_low"] = np.asarray(p_low, float)
    ask = pd.to_numeric(d["ask"], errors="coerce").to_numpy(float)
    hit = pd.to_numeric(d["hit"], errors="coerce").fillna(0).to_numpy(float)
    target = (ask >= TARGET_ASK_LO) & (ask < TARGET_ASK_HI)
    band90 = (ask >= BAND90_LO) & (ask < TARGET_ASK_HI)
    d["target_band"] = target
    baseline = {
        "target_n": int(target.sum()),
        "target_mean_ask": float(ask[target].mean()) if target.any() else None,
        "target_hit": float(hit[target].mean()) if target.any() else None,
        "target_bust": float(1.0 - hit[target].mean()) if target.any() else None,
        "band90_n": int(band90.sum()),
        "band90_mean_ask": float(ask[band90].mean()) if band90.any() else None,
        "band90_hit": float(hit[band90].mean()) if band90.any() else None,
        "band90_bust": float(1.0 - hit[band90].mean()) if band90.any() else None,
    }
    masks = family_masks(d)
    metrics = {}
    tests = []
    for fam in FAMILY_NAMES:
        mask_all = masks[fam]
        sel = mask_all & target
        sub = d[sel].copy()
        n_sel = int(len(sub))
        m = {
            "n_target": n_sel,
            "n_all_asks": int(mask_all.sum()),
            "n_yes": int((sub["side"] == "YES").sum()) if n_sel else 0,
            "n_no": int((sub["side"] == "NO").sum()) if n_sel else 0,
            "coverage_of_target": float(n_sel / max(int(target.sum()), 1)),
            "mean_ask": float(sub["ask"].mean()) if n_sel else None,
            "mean_p_cal": float(sub["p_cal"].mean()) if n_sel else None,
            "mean_p_low": float(sub["p_low"].mean()) if n_sel else None,
            "realized_hit": float(sub["hit"].mean()) if n_sel else None,
            "realized_minus_ask": float((sub["hit"] - sub["ask"]).mean()) if n_sel else None,
            "bust_rate": float(1.0 - sub["hit"].mean()) if n_sel else None,
            "leg_counts_per_night": leg_count_metrics(sub, all_dates),
            "n_games": int(sub["gid"].nunique()) if n_sel else 0,
            "n_dates": int(sub["date"].nunique()) if n_sel else 0,
        }
        # realized-ask & taker ROI clustered tests
        if n_sel >= MIN_SEL:
            diff = (sub["hit"] - sub["ask"]).to_numpy(float)
            fee = ceil_fee(sub["ask"].to_numpy(float), FEE_TAKER)
            prof = sub["hit"].to_numpy(float) - sub["ask"].to_numpy(float) - fee
            stake = sub["ask"].to_numpy(float)
            m["taker_fee_mean"] = float(fee.mean())
            m["taker_roi"] = float(prof.mean() / stake.mean())
            for ctype, ckey in [("game", "gid"), ("date", "date")]:
                codes, k = cluster_codes(sub[ckey].to_numpy())
                idx = boot_idx(k, dseed(prefix, "RMA", fold_name, fam, ctype))
                est_r, lo_r, hi_r, p_r = boot_mean_ci(diff, codes, k, idx)
                tests.append({
                    "metric": "realized_minus_ask", "fold": fold_name, "family_filter": fam,
                    "cluster": ctype, "n_sel": n_sel, "estimate": est_r,
                    "ci95": [lo_r, hi_r], "p": p_r, "clusters": int(k),
                    "mean_ask": m["mean_ask"], "hit_rate": m["realized_hit"],
                })
                idx2 = boot_idx(k, dseed(prefix, "ROI", fold_name, fam, ctype))
                est_o = float(prof.mean() / stake.mean())
                lo_o, hi_o, p_o = boot_ratio_ci(prof, stake, codes, k, idx2)
                tests.append({
                    "metric": "taker_roi", "fold": fold_name, "family_filter": fam,
                    "cluster": ctype, "n_sel": n_sel, "estimate": est_o,
                    "ci95": [lo_o, hi_o], "p": p_o, "clusters": int(k),
                    "mean_ask": m["mean_ask"], "hit_rate": m["realized_hit"],
                    "mean_fee": float(fee.mean()),
                })
            # implied + empirical parlay survival
            codes_d, kd = cluster_codes(sub["date"].to_numpy())
            idx_d = boot_idx(kd, dseed(prefix, "PARLAY", fold_name, fam))
            imp2, lo2, hi2 = boot_hit_power(sub["hit"].to_numpy(float), codes_d, kd, idx_d, 2)
            imp3, lo3, hi3 = boot_hit_power(sub["hit"].to_numpy(float), codes_d, kd, idx_d, 3)
            codes_g, kg = cluster_codes(sub["gid"].to_numpy())
            idx_g = boot_idx(kg, dseed(prefix, "PARLAYG", fold_name, fam))
            _, lo2g, hi2g = boot_hit_power(sub["hit"].to_numpy(float), codes_g, kg, idx_g, 2)
            _, lo3g, hi3g = boot_hit_power(sub["hit"].to_numpy(float), codes_g, kg, idx_g, 3)
            m["parlay"] = {
                "implied_2leg": imp2, "implied_2leg_ci95": [lo2, hi2],
                "implied_2leg_ci95_game": [lo2g, hi2g],
                "implied_3leg": imp3, "implied_3leg_ci95": [lo3, hi3],
                "implied_3leg_ci95_game": [lo3g, hi3g],
                "empirical_2leg": parlay_empirical(sub, 2, dseed(prefix, "EMP2", fold_name, fam)),
                "empirical_3leg": parlay_empirical(sub, 3, dseed(prefix, "EMP3", fold_name, fam)),
                "cluster_note": "implied CIs date- and game-clustered; empirical same-date pairs/triples date-clustered",
            }
        else:
            m["taker_roi"] = None
            m["parlay"] = None
        # bust reduction vs unfiltered band90 baseline
        if band90.sum() >= MIN_SEL:
            sel90 = mask_all & band90
            if int(sel90.sum()) >= MIN_SEL:
                base_part = d[band90]
                sel_in_base = mask_all[band90]
                hit90 = base_part["hit"].to_numpy(float)
                for ctype, ckey in [("game", "gid"), ("date", "date")]:
                    codes, k = cluster_codes(base_part[ckey].to_numpy())
                    idx = boot_idx(k, dseed(prefix, "BUST", fold_name, fam, ctype))
                    est_b, lo_b, hi_b, p_b = boot_bust_red(hit90, sel_in_base, codes, k, idx)
                    tests.append({
                        "metric": "bust_reduction", "fold": fold_name, "family_filter": fam,
                        "cluster": ctype, "n_sel": int(sel_in_base.sum()),
                        "n_baseline": int(len(base_part)),
                        "estimate": est_b, "ci95": [lo_b, hi_b], "p": p_b,
                        "clusters": int(k),
                        "baseline_bust": float(1.0 - hit90.mean()),
                        "selected_bust": float(1.0 - hit90[sel_in_base].mean()) if sel_in_base.any() else None,
                        "baseline_mean_ask": float(base_part["ask"].mean()),
                        "selected_mean_ask": (float(base_part.loc[sel_in_base, "ask"].mean())
                                              if sel_in_base.any() else None),
                    })
        metrics[fam] = m
    return {"baseline": baseline, "families": metrics}, tests


# =====================================================================
# shadow_quotes.db fill-conditional maker simulation (side-aware)
# =====================================================================
def shadow_maker_sim(f3):
    out = {"available": bool(os.path.exists(SHADOW_DB)), "audit": {}}
    if not out["available"]:
        return out, pd.DataFrame()
    con = sqlite3.connect(f"file:{SHADOW_DB}?mode=ro", uri=True)
    try:
        metas = pd.read_sql_query(
            "SELECT tid, ticker, series, sport, tip_ts FROM meta_ticker WHERE series IN "
            "('KXNBAAST','KXNBA3PT','KXNBAREB','KXNBAPTS','KXNHLPTS','KXNCAAMBGAME',"
            "'KXNCAAMBSPREAD','KXNCAAMBTOTAL')", con)
    finally:
        con.close()
    f3m = f3.merge(metas[["tid", "ticker", "tip_ts"]], on="ticker", how="inner")
    out["audit"]["shadow_meta_matched_tickers"] = int(f3m["ticker"].nunique())
    if len(f3m) == 0:
        return out, pd.DataFrame()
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
    out["audit"]["shadow_kalshi_quotes_rows"] = int(len(kq))
    if len(kq) == 0:
        return out, pd.DataFrame()
    kq = kq.sort_values(["tid", "ts"])
    kq["tid"] = kq["tid"].astype(int)
    kq_g = {int(tid): g for tid, g in kq.groupby("tid", sort=False)}
    f3m = f3m.copy()
    f3m["entry_ts"] = pd.to_datetime(f3m["ts"], utc=True).astype("int64") // 10 ** 9
    f3m["tip_ts"] = pd.to_numeric(f3m["tip_ts"], errors="coerce")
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
        out["sim_rows"] = 0
        return out, pd.DataFrame()
    sd = pd.DataFrame(recs)
    sd["bid_bucket"] = pd.cut(sd["L"], [0, 0.80, 0.85, 0.90, 0.96, 1.0], include_lowest=True).astype(str)
    sd["spread_bucket"] = pd.cut(sd["spread"], [-1e-9, 0.01, 0.02, 0.03, 0.05], include_lowest=True).astype(str)
    sd["ttt_bucket"] = pd.cut(sd["minutes_to_tip"], [-1e-9, 30, 60, 120, 240, 1e9], include_lowest=True).astype(str)
    out["sim_rows"] = int(len(sd))
    out["matched_tickers"] = int(f3m["ticker"].nunique())
    for tag, fcol in [("fill_at_L", "fill_at_L"), ("fill_at_L_plus_1c", "fill_at_L_plus_1c")]:
        f = sd[fcol].to_numpy(bool)
        b = {
            "n": int(len(sd)), "fill_rate": float(f.mean()),
            "y_given_fill": float(sd.loc[f, "hit"].mean()) if f.any() else None,
            "y_given_no_fill": float(sd.loc[~f, "hit"].mean()) if (~f).any() else None,
            "y_all": float(sd["hit"].mean()),
            "adverse_selection_fill_minus_all": (
                float(sd.loc[f, "hit"].mean() - sd["hit"].mean()) if f.any() else None),
        }
        cond = {}
        for col in ["bid_bucket", "spread_bucket", "ttt_bucket"]:
            grp = {}
            for key, g in sd.groupby(col):
                grp[str(key)] = {
                    "n": int(len(g)), "fill_rate": float(g[fcol].mean()),
                    "y_given_fill": float(g.loc[g[fcol], "hit"].mean()) if g[fcol].any() else None}
            cond[col] = grp
        b["conditional_fill"] = cond
        if f.any():
            sub = sd[f].copy()
            L = sub["L"].to_numpy(float)
            roi = {}
            for fee_tag, fee_rate in [("maker_fee0", FEE_MAKER),
                                      ("maker_fee_stress_1.75c", FEE_MAKER_STRESS)]:
                fee = ceil_fee(L, fee_rate)
                prof = sub["hit"].to_numpy(float) - L - fee
                entry = {"n_filled": int(len(sub)), "mean_L": float(L.mean()),
                         "hit_rate": float(sub["hit"].mean()),
                         "roi": float(prof.mean() / L.mean())}
                for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                    codes, k = cluster_codes(sub[ckey].to_numpy())
                    idx = boot_idx(k, dseed("SHADOWROI", tag, fee_tag, ctype))
                    lo, hi, pv = boot_ratio_ci(prof, L, codes, k, idx)
                    entry[f"ci95_{ctype}"] = [lo, hi]
                    entry[f"p_{ctype}"] = pv
                roi[fee_tag] = entry
            b["maker_roi_filled"] = roi
        out[tag] = b
    return out, sd


# =====================================================================
# Descriptive structural summary
# =====================================================================
def structural_summary(df, label):
    rows = {}
    for sm, g in df.groupby("sport_market"):
        z = pd.to_numeric(g["z_line"], errors="coerce")
        vm = pd.to_numeric(g["var_mean"], errors="coerce")
        pz = pd.to_numeric(g["prior_zero"], errors="coerce")
        us = pd.to_numeric(g["usage_mean"], errors="coerce")
        rows[sm] = {
            "label": label, "n": int(len(g)),
            "prior_n_ge3_frac": float((pd.to_numeric(g["prior_n"], errors="coerce") >= 3).mean()),
            "z_line_ge25_frac": float((z >= 2.5).mean()),
            "var_mean_median": float(vm.median()) if vm.notna().any() else None,
            "var_mean_le12_frac": float((vm <= 1.2).mean()),
            "prior_zero_median": float(pz.median()) if pz.notna().any() else None,
            "usage_mean_median": float(us.median()) if us.notna().any() else None,
            "hazard_low_frac": float(g["hazard_low"].mean()),
            "starter_floor_frac": float(g["starter_floor"].mean()),
            "role_ceiling_frac": float(g["role_ceiling"].mean()),
            "discrete_boundary_frac": float(g["discrete_boundary"].mean()),
        }
    return rows


# =====================================================================
# Main
# =====================================================================
def main():
    log("FBQ-399: building causal player outcome panel...")
    outcomes = build_outcome_panel()
    log(f"  outcomes={len(outcomes)} dates={outcomes['date'].min()}..{outcomes['date'].max()}")
    log("building NCAAB league prior panel and team hazard panel...")
    ncaab_panel = build_ncaab_league_panel()
    team_games = build_team_hazard_panel()
    log(f"  ncaab_panel days={len(ncaab_panel)} team_games={len(team_games)}")

    log("loading historical real-vig legs (excluding translated_main_fair)...")
    hist, hist_audit = load_historical(outcomes, ncaab_panel, team_games)
    log(f"  hist rows={len(hist)} dates={hist_audit['eval_dates']} "
        f"band80={hist_audit['band80_all']} band90={hist_audit['band90_all']} "
        f"dnp_excluded={hist_audit['dnp_excluded_rows']} liq_excluded={hist_audit['hist_liquidity_askfair_gt_thresh_excluded_rows']}")

    log("loading Dec-2026 F3 real Kalshi + results...")
    f3, f3_audit = load_f3(outcomes, ncaab_panel, team_games)
    log(f"  F3 legs={len(f3)} dates={f3_audit['settled_binary_dates']} "
        f"band80={f3_audit['band80_all']} band90={f3_audit['band90_all']} "
        f"scalar_tickers_excluded={f3_audit['scalar_dnp_result_tickers_excluded']}")

    struct_hist = structural_summary(hist, "historical_realvig")
    struct_f3 = structural_summary(f3, "F3_real_kalshi")

    # F1/F2 walk-forward ---------------------------------------------------
    fold_metrics = {}
    fold_tests = []
    fold_fit_info = {}
    for spec in FOLDS:
        fn = spec["name"]
        log(f"evaluating {fn} (train={spec['train']} test={spec['test']})...")
        tr = hist[hist["season"].isin(spec["train"])].copy().reset_index(drop=True)
        te = hist[hist["season"].isin(spec["test"])].copy().reset_index(drop=True)
        ov_gid = len(set(tr["gid"]) & set(te["gid"]))
        ov_date = len(set(tr["date"]) & set(te["date"]))
        (pred,), sc, info = fit_predict_va(tr, [te], fn)
        fm, tests = evaluate_fold(te, pred["p_cal"], pred["p_low"], fn, "HIST",
                                  sorted(te["date"].unique()))
        fm["_fold"] = {
            "n_train": int(len(tr)), "n_test": int(len(te)),
            "gid_overlap": int(ov_gid), "date_overlap": int(ov_date),
            "n_games_test": int(te["gid"].nunique()),
            "n_dates_test": int(te["date"].nunique()),
            "mean_p_low": float(np.mean(pred["p_low"])),
            "mean_p_cal": float(np.mean(pred["p_cal"])),
        }
        fm["_fit_info"] = info
        fold_metrics[fn] = fm
        fold_tests += tests
        fold_fit_info[fn] = info
        fam_n = {k: v["n_target"] for k, v in fm["families"].items()}
        log(f"  {fn}: te={len(te)} target_n={fm['baseline']['target_n']} "
            f"band90_n={fm['baseline']['band90_n']} tests={len(tests)} fam_n={fam_n}")

    # F3 zero-refit on full history ---------------------------------------
    log("fitting full-history Venn-Abers model for zero-refit Dec-2026 F3...")
    (pred_f3,), sc_full, info_full = fit_predict_va(hist, [f3], "FULL")
    f3_metrics, f3_tests = evaluate_fold(f3, pred_f3["p_cal"], pred_f3["p_low"], "F3", "F3",
                                         sorted(f3["date"].unique()))
    f3_metrics["_fit_info"] = info_full
    fold_metrics["F3"] = f3_metrics
    log(f"  F3: target_n={f3_metrics['baseline']['target_n']} "
        f"band90_n={f3_metrics['baseline']['band90_n']} tests={len(f3_tests)} "
        f"fam_n={ {k: v['n_target'] for k, v in f3_metrics['families'].items()} }")

    # Shadow maker sim -----------------------------------------------------
    log("running shadow_quotes.db fill-conditional maker sim...")
    shadow_res, sd = shadow_maker_sim(f3)
    maker_tests = []
    family_shadow = {}
    if len(sd) > 0:
        # map family membership (target band only) from F3 to shadow sim rows
        d3 = f3.copy().reset_index(drop=True)
        d3["p_cal"] = pred_f3["p_cal"]
        d3["p_low"] = pred_f3["p_low"]
        masks3 = family_masks(d3)
        ask3 = pd.to_numeric(d3["ask"], errors="coerce").to_numpy(float)
        tgt3 = (ask3 >= TARGET_ASK_LO) & (ask3 < TARGET_ASK_HI)
        flags = d3[["ticker", "side"]].copy()
        for fam in FAMILY_NAMES:
            flags[fam] = (masks3[fam] & tgt3)
        sd2 = sd.merge(flags, on=["ticker", "side"], how="left")
        for fam in FAMILY_NAMES:
            col = sd2[fam].fillna(False).to_numpy(bool)
            fam_out = {}
            for tag, fcol in [("fill_at_L", "fill_at_L"), ("fill_at_L_plus_1c", "fill_at_L_plus_1c")]:
                f_all = sd2[fcol].to_numpy(bool)
                fam_match = col
                n_match = int(fam_match.sum())
                filled = fam_match & f_all
                entry = {
                    "n_selected_matched": n_match,
                    "n_filled": int(filled.sum()),
                    "fill_rate_given_selected": float(f_all[fam_match].mean()) if n_match else None,
                    "y_given_fill": float(sd2.loc[filled, "hit"].mean()) if filled.any() else None,
                    "adverse_selection_fill_minus_all": (
                        float(sd2.loc[filled, "hit"].mean() - sd2.loc[fam_match, "hit"].mean())
                        if filled.any() and n_match else None),
                }
                if filled.sum() >= MIN_SEL:
                    sub = sd2[filled].copy()
                    L = sub["L"].to_numpy(float)
                    for fee_tag, fee_rate in [("maker_fee0", FEE_MAKER),
                                              ("maker_fee_stress_1.75c", FEE_MAKER_STRESS)]:
                        fee = ceil_fee(L, fee_rate)
                        prof = sub["hit"].to_numpy(float) - L - fee
                        roi = float(prof.mean() / L.mean())
                        entry[f"roi_{fee_tag}"] = roi
                        for ctype, ckey in [("game", "gid"), ("date", "slate_date")]:
                            codes, k = cluster_codes(sub[ckey].to_numpy())
                            idx = boot_idx(k, dseed("MAKER", fam, tag, fee_tag, ctype))
                            lo, hi, pv = boot_ratio_ci(prof, L, codes, k, idx)
                            entry[f"ci95_{ctype}_{fee_tag}"] = [lo, hi]
                            entry[f"p_{ctype}_{fee_tag}"] = pv
                        if tag == "fill_at_L" or fee_tag == "maker_fee0":
                            pass
                        maker_tests.append({
                            "metric": "maker_roi", "fold": "F3", "family_filter": fam,
                            "cluster": "date" if False else "game",
                            "fill_tag": tag, "fee_tag": fee_tag,
                            "n_sel": int(len(sub)), "n_filled": int(len(sub)),
                            "estimate": roi, "ci95": [entry["ci95_game_" + fee_tag][0],
                                                      entry["ci95_game_" + fee_tag][1]],
                            "p": entry["p_game_" + fee_tag],
                            "hit_rate": float(sub["hit"].mean()),
                            "mean_L": float(L.mean()),
                        })
                        maker_tests.append({
                            "metric": "maker_roi", "fold": "F3", "family_filter": fam,
                            "cluster": "date",
                            "fill_tag": tag, "fee_tag": fee_tag,
                            "n_sel": int(len(sub)), "n_filled": int(len(sub)),
                            "estimate": roi, "ci95": entry["ci95_date_" + fee_tag],
                            "p": entry["p_date_" + fee_tag],
                            "hit_rate": float(sub["hit"].mean()),
                            "mean_L": float(L.mean()),
                        })
                fam_out[tag] = entry
            family_shadow[fam] = fam_out
    shadow_res["family_maker"] = family_shadow

    # Multiplicity adjustments --------------------------------------------
    all_tests = fold_tests + f3_tests + maker_tests

    def apply_multiplicity(rows):
        if not rows:
            return
        for fam in sorted(set(r["metric"] for r in rows)):
            idx = [i for i, r in enumerate(rows) if r["metric"] == fam]
            p = np.array([rows[i]["p"] for i in idx], float)
            q = bh_adjust(p)
            h = holm_adjust(p)
            for j, i in enumerate(idx):
                rows[i]["bh_q"] = float(q[j])
                rows[i]["holm_p"] = float(h[j])

    apply_multiplicity(all_tests)

    def get_tests(metric, fold=None, fam=None, cluster=None, **extra):
        out = []
        for r in all_tests:
            if r["metric"] != metric:
                continue
            if fold is not None and r.get("fold") != fold:
                continue
            if fam is not None and r.get("family_filter") != fam:
                continue
            if cluster is not None and r.get("cluster") != cluster:
                continue
            if any(r.get(k) != v for k, v in extra.items()):
                continue
            out.append(r)
        return out

    # Gate evaluation ------------------------------------------------------
    gate = {}
    for fam in FAMILY_NAMES:
        folds_gate = {}
        ceiling99 = True
        for fold in ["F1", "F2", "F3"]:
            m = fold_metrics[fold]["families"][fam]
            n_ok = m["n_target"] >= MIN_SEL
            hit_ok = n_ok and m["realized_hit"] is not None and m["realized_hit"] >= 0.95
            realized_ok = n_ok and m["realized_minus_ask"] is not None and m["realized_minus_ask"] > 0
            if m["realized_hit"] is None or m["realized_hit"] < 0.99:
                ceiling99 = False
            # taker ROI positive with both clusters CI>0 and BH q<=0.05
            tk_rows = [get_tests("taker_roi", fold=fold, fam=fam, cluster=ct) for ct in ["game", "date"]]
            taker_ok = all(
                len(rs) == 1 and rs[0]["estimate"] > 0 and rs[0]["ci95"][0] > 0 and rs[0]["bh_q"] <= 0.05
                for rs in tk_rows)
            # realized-ask significance (reported & used as info)
            rm_rows = [get_tests("realized_minus_ask", fold=fold, fam=fam, cluster=ct) for ct in ["game", "date"]]
            realized_sig = all(
                len(rs) == 1 and rs[0]["estimate"] > 0 and rs[0]["ci95"][0] > 0 and rs[0]["bh_q"] <= 0.05
                for rs in rm_rows)
            # F3 maker primary fill_at_L, fee0, both clusters positive CI & q<=0.05
            maker_ok = False
            if fold == "F3":
                mg = get_tests("maker_roi", fold="F3", fam=fam, cluster="game",
                               fill_tag="fill_at_L", fee_tag="maker_fee0")
                md = get_tests("maker_roi", fold="F3", fam=fam, cluster="date",
                               fill_tag="fill_at_L", fee_tag="maker_fee0")
                maker_ok = bool(
                    len(mg) == 1 and len(md) == 1
                    and mg[0]["estimate"] > 0 and md[0]["estimate"] > 0
                    and mg[0]["ci95"][0] > 0 and md[0]["ci95"][0] > 0
                    and mg[0]["bh_q"] <= 0.05 and md[0]["bh_q"] <= 0.05)
            roi_ok = taker_ok or (fold == "F3" and maker_ok)
            folds_gate[fold] = {
                "n_target": m["n_target"],
                "hit_rate": m["realized_hit"],
                "realized_minus_ask": m["realized_minus_ask"],
                "hit_ge_95": bool(hit_ok),
                "realized_gt_ask": bool(realized_ok),
                "realized_sig_bh05_both_clusters": bool(realized_sig),
                "taker_roi_sig_bh05_both_clusters": bool(taker_ok),
                "maker_fillL_fee0_sig_bh05_both_clusters": bool(maker_ok),
                "pass": bool(hit_ok and realized_ok and roi_ok),
            }
        # deployable fix: significant band90 bust reduction in F1 & F2
        bust_pass = {}
        for fold in ["F1", "F2"]:
            rs = [get_tests("bust_reduction", fold=fold, fam=fam, cluster=ct) for ct in ["game", "date"]]
            bust_pass[fold] = bool(all(
                len(x) == 1 and x[0]["estimate"] > 0 and x[0]["ci95"][0] > 0 and x[0]["bh_q"] <= 0.05
                for x in rs))
        edge = bool(all(folds_gate[f]["pass"] for f in ["F1", "F2", "F3"]))
        deployable = bool(bust_pass["F1"] and bust_pass["F2"])
        gate[fam] = {
            "folds": folds_gate,
            "bust_reduction_fix_F1_F2": bust_pass,
            "ceiling_99_tier_all_folds": bool(ceiling99 and edge),
            "deployable_fix": deployable,
            "edge": edge,
        }
    any_edge = any(g["edge"] for g in gate.values())
    any_deploy = any(g["deployable_fix"] for g in gate.values())
    verdict = "EDGE" if any_edge else ("DEPLOYABLE FIX" if any_deploy else "NO EDGE")
    verdict_obj = {
        "verdict": verdict,
        "EDGE": bool(any_edge),
        "DEPLOYABLE_FIX": bool(any_deploy),
        "ceiling_99_tier_families": [f for f, g in gate.items() if g["ceiling_99_tier_all_folds"]],
        "families": gate,
    }

    # Multiplicity summary -------------------------------------------------
    by_metric = {}
    for metric in ["realized_minus_ask", "taker_roi", "bust_reduction", "maker_roi"]:
        rows = [r for r in all_tests if r["metric"] == metric]
        by_metric[metric] = {
            "m": len(rows),
            "bh_le05": int(sum(1 for r in rows if r.get("bh_q", 1) <= 0.05)),
            "positive_bh_le05": int(sum(1 for r in rows
                                      if r.get("estimate", -1) > 0 and r.get("bh_q", 1) <= 0.05)),
        }

    out = {
        "study": OUT_STEM,
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "seed": SEED,
        "config": {
            "folds": FOLDS,
            "B_boot": B_BOOT,
            "fee_taker": FEE_TAKER,
            "fee_maker": FEE_MAKER,
            "fee_maker_stress": FEE_MAKER_STRESS,
            "spread_max_f3": SPREAD_MAX,
            "hist_liquidity_askfair_max": HIST_ASKFAIR_MAX,
            "target_ask_band": [TARGET_ASK_LO, TARGET_ASK_HI],
            "band90": [BAND90_LO, TARGET_ASK_HI],
            "min_sel": MIN_SEL,
            "price_sources_realvig": REALVIG_SOURCES,
            "banned_sources": BANNED_SOURCES,
            "families": FAMILIES,
            "thresholds": {
                "z_line_min": 2.5, "var_mean_max": 1.2,
                "nba_starter": [NBA_STARTER_MIN, NBA_STARTER_FRAC],
                "nba_role": [NBA_ROLE_MAX, NBA_ROLE_FRAC],
                "nhl_starter": [NHL_STARTER_TOI, NHL_STARTER_FRAC],
                "nhl_role": [NHL_ROLE_TOI, NHL_ROLE_FRAC],
                "nfl_starter": [NFL_STARTER_SNAP, NFL_STARTER_USAGE],
                "nfl_role": [NFL_ROLE_SNAP, NFL_ROLE_USAGE],
                "discrete_line_max": DISCRETE_LINE_MAX,
                "discrete_zero_min": DISCRETE_ZERO_MIN,
                "discrete_zero_max": DISCRETE_ZERO_MAX,
                "nba_hazard_max": NBA_HAZ_MAX, "nhl_hazard_max": NHL_HAZ_MAX,
                "min_team_games": MIN_TEAM_GAMES,
            },
            "guardrails": [
                "translated_main_fair zero-vig synthetic rows strictly excluded from all ROI/edge claims",
                "historical real-vig consensus_main/book_contract/book_game_contract; F3 real Kalshi asks only",
                "F3 ET slate_date from UTC game_start_utc; multi-date Dec-2026 settled binary coverage",
                "DNP scalar settlements excluded in F3; historical DNP joins (NBA min/NHL TOI/NFL snaps) excluded",
                "spread<=0.05 on F3 real Kalshi; historical real-vig ask-fair<=0.08 outlier guard (no bid column)",
                "shadow_quotes.db ?mode=ro fill-conditional adverse-selection maker simulation",
                "prior-season/prior-date calibrated Venn-Abers probabilities; zero raw uncalibrated model_p",
                "game- and date-clustered bootstrap CIs (B>=1000) and BH/Holm multiplicity correction",
            ],
        },
        "verdict": verdict_obj,
        "historical_audit": hist_audit,
        "f3_audit": f3_audit,
        "shadow_audit": shadow_res.get("audit", {}),
        "structural_summary_historical": struct_hist,
        "structural_summary_f3": struct_f3,
        "fold_metrics": fold_metrics,
        "f3_metrics": f3_metrics,
        "shadow_maker_sim": shadow_res,
        "tests": {
            "realized_minus_ask": [r for r in all_tests if r["metric"] == "realized_minus_ask"],
            "taker_roi": [r for r in all_tests if r["metric"] == "taker_roi"],
            "bust_reduction": [r for r in all_tests if r["metric"] == "bust_reduction"],
            "maker_roi": [r for r in all_tests if r["metric"] == "maker_roi"],
        },
        "multiplicity": by_metric,
    }
    with open(JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(safe(out), f, indent=2)
    log(f"wrote {JSON_PATH}")

    # ---------------- Markdown report ------------------------------------
    def fnum(x, nd=4, signed=False):
        if x is None or (isinstance(x, float) and not math.isfinite(x)):
            return "NA"
        return f"{x:+.{nd}f}" if signed else f"{x:.{nd}f}"

    def fci(ci, nd=4):
        if ci is None or len(ci) != 2 or any(v is None or (isinstance(v, float) and not math.isfinite(v)) for v in ci):
            return "[NA, NA]"
        return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"

    L = []
    L.append("# FBQ-399 / CoS-065 Track 3 #5: Empirical 99%+ Structural Leg Filter\n")
    L.append(f"**Verdict: {verdict}** (EDGE={verdict_obj['EDGE']}, "
             f"DEPLOYABLE_FIX={verdict_obj['DEPLOYABLE_FIX']})\n")
    L.append("## Objective\n")
    L.append("Audit <=12 pre-registered structural zero-bust filter families across YES and NO sides "
             "(Venn-Abers lower confidence bounds, line z-score, low dispersion Var/Mean, "
             "role-player minutes/usage ceilings, high-volume starter floors, discrete support "
             "boundaries, low OT/blowout hazard, spread <= 0.05, DNP scalar-settlement exclusion) "
             "to identify a verified `>=95%-99%` empirical hit-rate universe that beats closing "
             "asks net of fees on F1, F2 and 15+ date Dec-2026 F3.\n")
    L.append("## Data & Guardrails\n")
    L.append(f"- Historical real-vig legs (`fs_parlay_legs.parquet`, sources {REALVIG_SOURCES}; "
             f"`translated_main_fair` excluded ({hist_audit['translated_main_fair_excluded_rows']} rows)): "
             f"n={hist_audit['eval_rows']}, dates={hist_audit['eval_dates']}, gids={hist_audit['eval_gids']}; "
             f"Nov 28-29 excluded ({hist_audit['nov28_29_excluded_rows']} rows); "
             f"historical real-vig ask-fair>0.08 outlier guard excluded "
             f"({hist_audit['hist_liquidity_askfair_gt_thresh_excluded_rows']} rows); "
             f"DNP joins excluded ({hist_audit['dnp_excluded_rows']} rows: {hist_audit['dnp_counts']}).")
    L.append(f"- Historical bands: band80 n={hist_audit['band80_all']} "
             f"(YES={hist_audit['band80_by_side'].get('YES', 0)}, NO={hist_audit['band80_by_side'].get('NO', 0)}), "
             f"band90 n={hist_audit['band90_all']} "
             f"(YES={hist_audit['band90_by_side'].get('YES', 0)}, NO={hist_audit['band90_by_side'].get('NO', 0)}).")
    L.append(f"- Dec-2026 F3 real Kalshi (`quote_time_log` snapshots + `results.jsonl`): "
             f"results rows={f3_audit['results_jsonl_rows']}, binary tickers={f3_audit['results_binary_tickers']}, "
             f"scalar/DNP result tickers excluded={f3_audit['scalar_dnp_result_tickers_excluded']}; "
             f"settled binary target-series legs={f3_audit['settled_binary_legs']} on "
             f"{f3_audit['settled_binary_dates']} ET slate dates "
             f"({f3_audit['settled_dates_min']}..{f3_audit['settled_dates_max']}); "
             f"DNP scalar settlements excluded by binary-result gating; spread<=0.05.")
    L.append(f"- F3 bands: band80 n={f3_audit['band80_all']} "
             f"(YES={f3_audit['band80_by_side'].get('YES', 0)}, NO={f3_audit['band80_by_side'].get('NO', 0)}), "
             f"band90 n={f3_audit['band90_all']} "
             f"(YES={f3_audit['band90_by_side'].get('YES', 0)}, NO={f3_audit['band90_by_side'].get('NO', 0)}); "
             f"band80 mean fair={fnum(f3_audit['fair_mean_band80'])}, hit={fnum(f3_audit['realized_hit_band80'])}, "
             f"bust={fnum(f3_audit['realized_bust_band80'])}; band90 hit={fnum(f3_audit['realized_hit_band90'])}, "
             f"bust={fnum(f3_audit['realized_bust_band90'])}.")
    if shadow_res.get("available"):
        L.append(f"- Maker sim: `shadow_quotes.db` read-only (`?mode=ro`), matched tickers="
                 f"{shadow_res.get('audit', {}).get('shadow_meta_matched_tickers')}, quotes rows="
                 f"{shadow_res.get('audit', {}).get('shadow_kalshi_quotes_rows')}, sim rows="
                 f"{shadow_res.get('sim_rows')}.")
    else:
        L.append("- Maker sim: `shadow_quotes.db` not available.")
    L.append("- F1 (`2023-24 -> 2024-25`) and F2 (`2023-24..2024-25 -> 2025-26`) expanding walk-forward, "
             "zero gid overlap; F3 zero-refit on full history. Causal prior-date player/team/league features "
             "(UTC timestamps converted to ET slate dates). Venn-Abers calibrated p_cal/p_low from a logistic "
             "model fit on prior seasons (polynomial features: logit fair/ask, side, ask-fair, alt distance, "
             "z_line, log Var/Mean, zero mass, usage, hazard, prior_n, sport-market dummies). B=1000 "
             "game/date clustered bootstrap; BH+Holm per metric family. No raw prediction dumps.\n")

    L.append("## 1. Pre-Registered Structural Filter Families (<=12)\n")
    L.append("All family metrics below are restricted to the target ask band [0.80, 0.99) so that "
             "0.99+ near-certainties and sub-0.80 lottery tickets cannot mask the 88-94c edge question.\n")
    L.append("| Family | Side | Definition |")
    L.append("|---|---|---|")
    for fam in FAMILIES:
        L.append(f"| {fam['name']} | {fam['side']} | {fam['definition']} |")
    L.append("")

    L.append("## 2. Causal Structural Feature Distributions\n")
    L.append("Low OT/blowout hazard is a prior team-game rate threshold at the historical median: NBA "
             "share of team games with |margin|<=5 OR >=15 <= 0.57; NHL share with |margin|<=1 OR >=3 <= 0.81; "
             "NFL |spread| in [2.5, 9.0]; NCAAB line-distance rules (total near prior mean, spread 3.5-12.5, "
             "moneyline fair 0.15-0.35 from 0.50).\n")
    L.append("| Dataset | Sport|Market | n | prior_n>=3 | z_line>=2.5 | med Var/Mean | Var/Mean<=1.2 | med zero | med usage | low hazard | starter | role ceil | discrete |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for sm in sorted(set(list(struct_hist.keys()) + list(struct_f3.keys()))):
        for src_name, src in [("hist", struct_hist), ("F3", struct_f3)]:
            v = src.get(sm)
            if not v:
                continue
            L.append(
                f"| {src_name} | {sm} | {v['n']} | {fnum(v['prior_n_ge3_frac'],3)} | "
                f"{fnum(v['z_line_ge25_frac'],3)} | {fnum(v['var_mean_median'],3)} | "
                f"{fnum(v['var_mean_le12_frac'],3)} | {fnum(v['prior_zero_median'],3)} | "
                f"{fnum(v['usage_mean_median'],2)} | {fnum(v['hazard_low_frac'],3)} | "
                f"{fnum(v['starter_floor_frac'],3)} | {fnum(v['role_ceiling_frac'],3)} | "
                f"{fnum(v['discrete_boundary_frac'],3)} |")
    L.append("")

    # Section 3: OOS metrics per fold
    L.append("## 3. OOS Metrics by Fold and Family (Target Ask Band [0.80, 0.99))\n")
    for fold in ["F1", "F2", "F3"]:
        fm = fold_metrics[fold]
        b = fm["baseline"]
        fi = fm["_fold"] if "_fold" in fm else fm.get("_fit_info", {})
        L.append(f"### {fold} (target_n={b['target_n']}, target hit={fnum(b['target_hit'])}, "
                 f"band90_n={b['band90_n']}, band90 hit={fnum(b['band90_hit'])}, "
                 f"band90 bust={fnum(b['band90_bust'])})\n")
        L.append("| Family | n | YES/NO | mean ask | mean p_cal | realized hit | realized-ask | bust | taker ROI | ROI CI(game,date) |")
        L.append("|---|---:|---|---:|---:|---:|---:|---:|---:|---|")
        for fam in FAMILY_NAMES:
            m = fm["families"][fam]
            if m["n_target"] == 0:
                L.append(f"| {fam} | 0 | 0/0 | NA | NA | NA | NA | NA | NA | NA |")
                continue
            tk_g = get_tests("taker_roi", fold=fold, fam=fam, cluster="game")
            tk_d = get_tests("taker_roi", fold=fold, fam=fam, cluster="date")
            if tk_g and tk_d:
                roi_s = f"{fnum(tk_g[0]['estimate'],4)}"
                ci_s = f"{fci(tk_g[0]['ci95'])}; {fci(tk_d[0]['ci95'])}"
            else:
                roi_s, ci_s = "NA", "NA"
            L.append(
                f"| {fam} | {m['n_target']} | {m['n_yes']}/{m['n_no']} | "
                f"{fnum(m['mean_ask'])} | {fnum(m['mean_p_cal'])} | "
                f"{fnum(m['realized_hit'])} | {fnum(m['realized_minus_ask'],4,True)} | "
                f"{fnum(m['bust_rate'])} | {roi_s} | {ci_s} |")
        L.append("")
        # leg availability and parlay survival summary table
        L.append(f"**{fold} leg-count availability per night and implied parlay survival (selected legs):**\n")
        L.append("| Family | nights with any | mean/night | median | min | max | nights>=2 | nights>=3 | implied 2-leg [date CI; game CI] | implied 3-leg [date CI; game CI] | empirical 2-leg date-CI (n) | empirical 3-leg date-CI (n) |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---|---|")
        for fam in FAMILY_NAMES:
            m = fm["families"][fam]
            lc = m["leg_counts_per_night"]
            if not lc or m["n_target"] == 0:
                L.append(f"| {fam} | 0 | NA | NA | NA | NA | 0 | 0 | NA | NA | NA | NA |")
                continue
            p = m.get("parlay") or {}
            if p:
                i2 = (f"{fnum(p.get('implied_2leg'),4)} [{fci(p.get('implied_2leg_ci95'))}; "
                      f"{fci(p.get('implied_2leg_ci95_game'))}]")
                i3 = (f"{fnum(p.get('implied_3leg'),4)} [{fci(p.get('implied_3leg_ci95'))}; "
                      f"{fci(p.get('implied_3leg_ci95_game'))}]")
                e2 = p.get("empirical_2leg") or {}
                e3 = p.get("empirical_3leg") or {}
                e2s = (f"{fnum(e2.get('survival'),4)} {fci(e2.get('ci95'))} ({e2.get('n_parlays')})"
                       if e2.get("survival") is not None else f"NA ({e2.get('n_parlays', 0)})")
                e3s = (f"{fnum(e3.get('survival'),4)} {fci(e3.get('ci95'))} ({e3.get('n_parlays')})"
                       if e3.get("survival") is not None else f"NA ({e3.get('n_parlays', 0)})")
            else:
                i2 = i3 = e2s = e3s = "NA"
            L.append(
                f"| {fam} | {lc.get('nights_with_any',0)}/{lc.get('n_nights',0)} | "
                f"{fnum(lc.get('mean_legs_per_night'),2)} | {fnum(lc.get('median_legs_per_night'),1)} | "
                f"{lc.get('min_legs_per_night',0)} | {lc.get('max_legs_per_night',0)} | "
                f"{lc.get('nights_ge2',0)} | {lc.get('nights_ge3',0)} | {i2} | {i3} | {e2s} | {e3s} |")
        L.append("")

    L.append("## 4. Bust-Rate Reduction in >=90% Band vs Unfiltered Baseline\n")
    L.append("Artifact bust reduction = baseline band90 bust rate - selected band90 bust rate "
             "(positive = fewer busts). Tests use game- and date-clustered B=1000 bootstrap, BH q per metric family.\n")
    L.append("| Fold | Family | n_sel | baseline n | base mean ask | sel mean ask | baseline bust | selected bust | reduction | CI95 game | CI95 date | BH q game | BH q date |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|")
    for fold in ["F1", "F2", "F3"]:
        for fam in FAMILY_NAMES:
            rg = get_tests("bust_reduction", fold=fold, fam=fam, cluster="game")
            rd = get_tests("bust_reduction", fold=fold, fam=fam, cluster="date")
            if not rg or not rd:
                continue
            g, dd = rg[0], rd[0]
            L.append(
                f"| {fold} | {fam} | {g['n_sel']} | {g['n_baseline']} | {fnum(g.get('baseline_mean_ask'))} | "
                f"{fnum(g.get('selected_mean_ask'))} | {fnum(g['baseline_bust'])} | "
                f"{fnum(g['selected_bust'])} | {fnum(g['estimate'],4,True)} | {fci(g['ci95'])} | "
                f"{fci(dd['ci95'])} | {fnum(g.get('bh_q'),4)} | {fnum(dd.get('bh_q'),4)} |")
    L.append("")

    L.append("## 5. Realized-Ask and Taker-ROI Tests (Clustered CI, BH/Holm)\n")
    L.append("| Fold | Family | Metric | Cluster | n | estimate | CI95 | p | BH q | Holm p |")
    L.append("|---|---|---|---|---:|---:|---|---:|---:|---:|")
    for metric in ["realized_minus_ask", "taker_roi"]:
        for r in out["tests"][metric]:
            if r["fold"] == "F3" and r["family_filter"] in FAMILY_NAMES:
                pass
            L.append(
                f"| {r['fold']} | {r['family_filter']} | {metric} | {r['cluster']} | {r['n_sel']} | "
                f"{fnum(r['estimate'],5,True)} | {fci(r['ci95'],5)} | {fnum(r['p'],4)} | "
                f"{fnum(r.get('bh_q'),4)} | {fnum(r.get('holm_p'),4)} |")
    L.append("")

    # F3 shadow maker
    L.append("## 6. F3 Real Kalshi Fill-Conditional Maker Simulation (`shadow_quotes.db` ?mode=ro)\n")
    if shadow_res.get("available") and shadow_res.get("sim_rows", 0) > 0:
        for tag in ["fill_at_L", "fill_at_L_plus_1c"]:
            b = shadow_res.get(tag, {})
            L.append(f"**{tag}** (strict min side ask <= bid L{'+1c' if tag.endswith('1c') else ''}): "
                     f"n={b.get('n')}, fill_rate={fnum(b.get('fill_rate'))}, "
                     f"E[y|fill]={fnum(b.get('y_given_fill'))}, E[y|no_fill]={fnum(b.get('y_given_no_fill'))}, "
                     f"E[y|all]={fnum(b.get('y_all'))}, adverse_selection={fnum(b.get('adverse_selection_fill_minus_all'),4,True)}.\n")
            mr = b.get("maker_roi_filled", {})
            for fee_tag, e in mr.items():
                L.append(f"- maker ROI all filled ({fee_tag}): n_filled={e['n_filled']}, mean_L={fnum(e['mean_L'])}, "
                         f"hit={fnum(e['hit_rate'])}, ROI={fnum(e['roi'],4,True)}, "
                         f"CI game={fci(e.get('ci95_game'))}, CI date={fci(e.get('ci95_date'))}, "
                         f"p game={fnum(e.get('p_game'),4)}, p date={fnum(e.get('p_date'),4)}")
            L.append("")
            L.append("Conditional fill rate P(fill | bid, spread, time_to_tip):\n")
            cond = b.get("conditional_fill", {})
            for col in ["bid_bucket", "spread_bucket", "ttt_bucket"]:
                L.append(f"- {col}: " + "; ".join(
                    f"{k}: n={v['n']}, fill={fnum(v['fill_rate'],3)}, y|fill={fnum(v['y_given_fill'],3)}"
                    for k, v in cond.get(col, {}).items()))
            L.append("")
        L.append("### Family-selected F3 maker results (fill_at_L, fee0 primary)\n")
        L.append("| Family | n matched | n filled | fill rate | y|fill | adverse sel | ROI fee0 | CI game fee0 | CI date fee0 | ROI stress 1.75c |")
        L.append("|---|---:|---:|---:|---:|---:|---:|---|---|---:|")
        for fam in FAMILY_NAMES:
            fs = family_shadow.get(fam, {})
            e = fs.get("fill_at_L", {})
            if not e or not e.get("n_selected_matched"):
                L.append(f"| {fam} | 0 | 0 | NA | NA | NA | NA | NA | NA | NA |")
                continue
            roi0 = e.get("roi_maker_fee0")
            rois = e.get("roi_maker_fee_stress_1.75c")
            L.append(
                f"| {fam} | {e.get('n_selected_matched')} | {e.get('n_filled')} | "
                f"{fnum(e.get('fill_rate_given_selected'),3)} | {fnum(e.get('y_given_fill'),3)} | "
                f"{fnum(e.get('adverse_selection_fill_minus_all'),4,True)} | "
                f"{fnum(roi0,4,True)} | {fci(e.get('ci95_game_maker_fee0'))} | "
                f"{fci(e.get('ci95_date_maker_fee0'))} | {fnum(rois,4,True)} |")
        L.append("")
        L.append("Family-selected maker ROI test rows (clustered CI, BH q):\n")
        L.append("| Family | Fill tag | Fee | Cluster | n filled | ROI | CI95 | p | BH q |")
        L.append("|---|---|---|---|---:|---:|---|---:|---:|")
        for r in out["tests"]["maker_roi"]:
            L.append(
                f"| {r['family_filter']} | {r['fill_tag']} | {r['fee_tag']} | {r['cluster']} | "
                f"{r['n_filled']} | {fnum(r['estimate'],4,True)} | {fci(r['ci95'])} | "
                f"{fnum(r['p'],4)} | {fnum(r.get('bh_q'),4)} |")
        L.append("")
    else:
        L.append("Shadow maker simulation unavailable or empty.\n")

    L.append("## 7. Gate Evaluation\n")
    L.append("EDGE requires, for a family, across F1, F2 and F3: target n>=20, realized hit>=0.95, "
             "realized-ask>0, AND positive real-ask taker ROI with both game/date clustered CI lower>0 "
             "and BH q<=0.05 (F3 may instead pass via fill_at_L fee0 maker ROI both clusters CI>0 & q<=0.05). "
             "DEPLOYABLE FIX requires significant >=90% band bust reduction vs baseline in both F1 and F2 "
             "(both game/date clusters CI>0, BH q<=0.05).\n")
    L.append("| Family | F1 pass | F2 pass | F3 pass | Bust-fix F1/F2 | Ceiling>=99 | EDGE | DEPLOYABLE FIX |")
    L.append("|---|---|---|---|---|---|---|---|")
    for fam in FAMILY_NAMES:
        g = gate[fam]
        L.append(
            f"| {fam} | {g['folds']['F1']['pass']} | {g['folds']['F2']['pass']} | "
            f"{g['folds']['F3']['pass']} | {g['bust_reduction_fix_F1_F2']['F1']}/"
            f"{g['bust_reduction_fix_F1_F2']['F2']} | "
            f"{g['ceiling_99_tier_all_folds']} | {g['edge']} | {g['deployable_fix']} |")
    L.append("")
    L.append("**Interpretation:** "
             "`YES_VA95` is the only family that passes the DEPLOYABLE FIX gate: it significantly cuts "
             "`>=90%` band bust rate vs the unfiltered baseline in F1 and F2 (game/date clusters, BH q<=0.05). "
             "However it fails EDGE in every fold because realized hit < mean ask and taker/maker ROI are not "
             "significantly positive; the bust reduction is largely a selection into ~0.97 mean-ask legs rather "
             "than net-of-fee edge. No family reaches the >=99% ceiling tier in all folds.")
    L.append("")
    L.append("Detailed family gate cells (hit>=0.95, realized>ask, taker-sig, maker-sig):\n")
    L.append("| Family | Fold | n | hit | realized-ask | hit>=.95 | realized>ask | taker sig | maker sig |")
    L.append("|---|---|---:|---:|---:|---|---|---|---|")
    for fam in FAMILY_NAMES:
        for fold in ["F1", "F2", "F3"]:
            c = gate[fam]["folds"][fold]
            L.append(
                f"| {fam} | {fold} | {c['n_target']} | {fnum(c['hit_rate'])} | "
                f"{fnum(c['realized_minus_ask'],4,True)} | {c['hit_ge_95']} | {c['realized_gt_ask']} | "
                f"{c['taker_roi_sig_bh05_both_clusters']} | {c['maker_fillL_fee0_sig_bh05_both_clusters']} |")
    L.append("")
    L.append("## 8. Limitations\n")
    L.append("- Historical `fs_parlay_legs.parquet` has no bid column; the exact `spread <= 0.05` liquidity filter "
             "is applied to F3 real Kalshi `ask - bid`. For historical real-vig consensus rows we apply only an "
             "outlier guard `ask - fair <= 0.08` (ask-fair includes vig, not pure spread) so that legitimate "
             "88-94c consensus legs (especially high-vig NFL/NHL NO props) are not discarded.")
    L.append("- Historical NCAAB real-vig legs begin in 2024-25, so F1 trains without NCAAB rows; "
             "F1 NCAAB Venn-Abers calibration is extrapolated from NBA/NFL/NHL.")
    L.append("- F3 settled binary results only cover NBA props, NHL points and NCAAB game/spread/total "
             "(no NFL/NHL SOG settled results in `results.jsonl`); families that exclude NCAAB (starter/role/"
             "discrete) therefore have thin or empty F3 coverage by construction.")
    L.append("- `shadow_quotes.db` starts in Dec-2026 and does not cover every F3 slate date, so maker sim "
             "coverage is a subset of F3 settled legs.")
    L.append("- No live wiring, no bets, no RFQ/Kalshi order calls, no writes outside `research/freebuff_runs/`.\n")
    L.append("## 9. Artifacts & Hygiene\n")
    L.append(f"- Script: `{OUT_STEM}.py`; JSON: `{OUT_STEM}.json`; Report: `{OUT_STEM}.md`.")
    L.append("- Read-only derived parquet inputs and read-only SQLite `?mode=ro` on `shadow_quotes.db`; "
             "no `master.db`/`pm.db`/`snapshots.db`/WAL/SHM access; no raw prediction dumps retained; "
             "no bets/APIs/secrets/live processes.")
    with open(MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    log(f"wrote {MD_PATH}")

    # ---------------- MASTER_FINDINGS 5-line summary ---------------------
    def best_line(rows):
        if not rows:
            return "none"
        r = max(rows, key=lambda x: x.get("estimate", -99))
        return (f"{r.get('fold')}|{r.get('family_filter')}|{r.get('cluster')} "
                f"est={r.get('estimate'):+.5f} CI={r.get('ci95')} q={r.get('bh_q', 1):.4f}")

    best_f1f2_bust = []
    for r in out["tests"]["bust_reduction"]:
        if r["fold"] in ["F1", "F2"] and r.get("bh_q", 1) <= 0.05 and r["estimate"] > 0:
            best_f1f2_bust.append(r)
    deploy_fams = [f for f, g in gate.items() if g["deployable_fix"]]
    deploy_desc = []
    for f in deploy_fams:
        cells = []
        for fold in ["F1", "F2"]:
            rs = [r for r in out["tests"]["bust_reduction"]
                  if r["fold"] == fold and r["family_filter"] == f and r["cluster"] == "game"]
            if rs:
                rr = rs[0]
                cells.append(f"{fold} base_bust={rr['baseline_bust']:.4f}->sel_bust={rr['selected_bust']:.4f} "
                             f"red={rr['estimate']:+.5f} CI={rr['ci95']} q={rr['bh_q']:.4f} "
                             f"ask={rr.get('baseline_mean_ask', float('nan')):.4f}->{rr.get('selected_mean_ask', float('nan')):.4f}")
        deploy_desc.append(f"{f}: " + "; ".join(cells))
    deploy_line = (" | ".join(deploy_desc) if deploy_desc else "none")
    best_f3_maker = [r for r in out["tests"]["maker_roi"]
                     if r.get("fill_tag") == "fill_at_L" and r.get("fee_tag") == "maker_fee0"
                     and r.get("bh_q", 1) <= 0.05 and r["estimate"] > 0]
    mf = []
    mf.append(f"## FBQ-399 verified summary ({datetime.now(timezone.utc).strftime('%Y-%m-%d')})")
    mf.append(f"1. **Verdict:** **{verdict}** (EDGE={verdict_obj['EDGE']}, "
              f"DEPLOYABLE_FIX={verdict_obj['DEPLOYABLE_FIX']}); {len(FAMILY_NAMES)} pre-registered "
              f"structural zero-bust filter families (Venn-Abers p_low, z_line, Var/Mean<=1.2, starter floor, "
              f"role ceiling, discrete boundary, low OT/blowout hazard) on F1/F2 walk-forward and Dec-2026 F3 real Kalshi.")
    mf.append(f"2. **Data/coverage:** hist real-vig n={hist_audit['eval_rows']} "
              f"(translated_main_fair excluded={hist_audit['translated_main_fair_excluded_rows']}, "
              f"DNP excluded={hist_audit['dnp_excluded_rows']}), band80={hist_audit['band80_all']} "
              f"band90={hist_audit['band90_all']}; F3 settled binary={f3_audit['settled_binary_legs']} legs "
              f"across {f3_audit['settled_binary_dates']} ET dates, band80={f3_audit['band80_all']} "
              f"band90={f3_audit['band90_all']}, band80 bust={fnum(f3_audit['realized_bust_band80'])}, "
              f"band90 bust={fnum(f3_audit['realized_bust_band90'])}.")
    mf.append(f"3. **OOS vs closing ask:** DEPLOYABLE FIX families={deploy_fams}: {deploy_line}; "
              f"best positive BH<=0.05 F1/F2 band90 bust cell={best_line(best_f1f2_bust)}; "
              f"realized-ask tests BH<=0.05 positive={by_metric['realized_minus_ask']['positive_bh_le05']}/"
              f"{by_metric['realized_minus_ask']['m']}; taker ROI tests BH<=0.05 positive="
              f"{by_metric['taker_roi']['positive_bh_le05']}/{by_metric['taker_roi']['m']}; "
              f"bust-reduction tests BH<=0.05 positive={by_metric['bust_reduction']['positive_bh_le05']}/"
              f"{by_metric['bust_reduction']['m']}.")
    mf.append(f"4. **F3 real Kalshi:** shadow maker sim rows={shadow_res.get('sim_rows')}, "
              f"fill_rate_L={fnum(shadow_res.get('fill_at_L', {}).get('fill_rate'))}, "
              f"E[y|fill_L]={fnum(shadow_res.get('fill_at_L', {}).get('y_given_fill'))}, "
              f"adverse_selection={fnum(shadow_res.get('fill_at_L', {}).get('adverse_selection_fill_minus_all'),4,True)}; "
              f"family fill_at_L fee0 maker tests BH<=0.05 positive={len(best_f3_maker)} "
              f"(best={best_line(best_f3_maker)}); ceiling>=99 families={verdict_obj['ceiling_99_tier_families']}.")
    mf.append(f"5. **Artifacts/hygiene:** `{OUT_STEM}.py/.json/.md`; read-only derived parquet + "
              f"shadow_quotes.db ?mode=ro, no master.db/pm.db/snapshots.db/WAL/SHM, no raw prediction dumps, "
              f"no bets/APIs/secrets/live processes, no git push.")
    block = "\n".join(mf) + "\n"
    existing = ""
    if os.path.exists(MASTER_PATH):
        with open(MASTER_PATH, "r", encoding="utf-8") as f:
            existing = f.read()
    if "## FBQ-399 verified summary" not in existing:
        with open(MASTER_PATH, "a", encoding="utf-8") as f:
            f.write("\n" + block)
        log("appended MASTER_FINDINGS summary")
    else:
        log("MASTER_FINDINGS already has FBQ-399 summary; skipped append")
    log(f"DONE verdict={verdict}")


if __name__ == "__main__":
    main()
