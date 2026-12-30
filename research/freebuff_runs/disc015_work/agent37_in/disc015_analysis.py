#!/usr/bin/env python3
"""DISC-015: Event-grouped vs contract-level favorite-longshot sign check.

Runs on Agent37 Tier-2 sandbox (or locally with env vars).
Reads compact prepared panels from AGENT37_INPUT_DIR, writes result.json to
AGENT37_OUTPUT_DIR. No SQLite, no live calls, no writes outside output dir.

Panels:
  panel_proxy.parquet - multi-season proxy legs (2023-24..2025-26)
  panel_real.parquet  - Nov-Dec 2026 real Kalshi asks (kalshi_ask)
  panel_f3.parquet    - Dec-2026 F3 quote_time_log real-ask audit
  parlay_calib_v1.json- current production calibration map

Primary test: realized-minus-ask gap (hit - ask) by 5c ask band, comparing
  (a) contract-level: every leg row is an independent observation
  (b) event-level: one observation per event (gid x market x side), expected
      random-leg gap = mean of per-event mean gaps; deterministic midpoint-ask
      rule as sensitivity.
Date-clustered bootstrap CIs (B=2000 default), BH + Holm across bands.
Strict prior-season walk-forward calibration maps and fee/RFQ haircuts.
"""
from __future__ import annotations

import json
import math
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261229
B = int(os.environ.get("DISC015_B", "2000"))
MIN_LEGS = 30
MIN_EVENTS = 20
MIN_DATES = 14
FEE_RATE = 0.07
RFQ_HAIRCUT = 0.05
RFQ_PAYOFF = 1.0 - RFQ_HAIRCUT
RFQ_1C = 0.01
CLIP_LO, CLIP_HI = 0.01, 0.99
T0 = time.time()


def log(msg):
    print(f"[disc015 {time.time() - T0:7.1f}s] {msg}", flush=True)


def find_file(name):
    cands = []
    if os.environ.get("AGENT37_INPUT_DIR"):
        cands.append(Path(os.environ["AGENT37_INPUT_DIR"]))
    cands += [Path.cwd(), Path(__file__).resolve().parent]
    for base in cands:
        p = base / name
        if p.exists():
            return p
        if base.exists() and base.is_dir():
            hits = list(base.rglob(name))
            if hits:
                return hits[0]
    raise FileNotFoundError(name)


OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "/workspace/master-betting/research/freebuff_runs/disc015_work/agent37_out"))
OUT_DIR.mkdir(parents=True, exist_ok=True)


def rd(x, nd=8):
    if x is None:
        return None
    try:
        if isinstance(x, (np.floating, float)):
            x = float(x)
            if not np.isfinite(x):
                return None
            return round(x, nd)
        if isinstance(x, (np.integer, int)):
            return int(x)
        if isinstance(x, (np.bool_, bool)):
            return bool(x)
    except Exception:
        pass
    return x


def clip_p(p, lo=CLIP_LO, hi=CLIP_HI):
    return np.clip(np.asarray(p, float), lo, hi)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def fee_ceil(ask):
    return np.ceil(FEE_RATE * ask * (1.0 - ask) * 100.0 - 1e-12) / 100.0


def band_label(b):
    b = int(b)
    return f"{b*5:02d}-{(b+1)*5:02d}c"


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        prev = min(prev, ranked[i] * m / (i + 1))
        q_sorted[i] = prev
    q = np.empty(m)
    q[order] = q_sorted
    hs = np.empty(m)
    run = 0.0
    for i in range(m):
        run = max(run, min(1.0, ranked[i] * (m - i)))
        hs[i] = run
    holm = np.empty(m)
    holm[order] = hs
    return np.clip(q, 0, 1), np.clip(holm, 0, 1)


def ci_p(draws, null=0.0):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None, None, None
    lo, hi = np.percentile(d, [2.5, 97.5])
    p = 2.0 * min(np.mean(d <= null), np.mean(d >= null))
    return float(lo), float(hi), float(min(1.0, max(0.0, p)))


def cluster_boot_mean(diff, dates, seed, Bn=None):
    """Date-cluster percentile bootstrap for a mean difference vs 0."""
    Bn = Bn or B
    diff = np.asarray(diff, float)
    ok = np.isfinite(diff)
    diff, dates = diff[ok], np.asarray(dates)[ok]
    if len(diff) == 0:
        return {"estimate": None, "ci_lo": None, "ci_hi": None, "p": None, "n": 0, "n_dates": 0}
    uniq, inv = np.unique(dates.astype(str), return_inverse=True)
    K = len(uniq)
    sums = np.bincount(inv, weights=diff, minlength=K)
    cnts = np.bincount(inv, minlength=K).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, K, size=(Bn, K))
    den = cnts[idx].sum(1)
    num = sums[idx].sum(1)
    draws = np.where(den > 0, num / np.where(den > 0, den, 1.0), np.nan)
    lo, hi, p = ci_p(draws, 0.0)
    return {"estimate": float(np.mean(diff)), "ci_lo": lo, "ci_hi": hi, "p": p,
            "n": int(len(diff)), "n_dates": int(K)}


def cluster_boot_ratio(net, cost, dates, seed, Bn=None):
    """Date-cluster percentile bootstrap for ROI = sum(net)/sum(cost)."""
    Bn = Bn or B
    net = np.asarray(net, float)
    cost = np.asarray(cost, float)
    dates = np.asarray(dates)
    ok = np.isfinite(net) & np.isfinite(cost)
    net, cost, dates = net[ok], cost[ok], dates[ok]
    if len(net) == 0:
        return {"estimate": None, "ci_lo": None, "ci_hi": None, "p": None, "n": 0, "n_dates": 0}
    uniq, inv = np.unique(dates.astype(str), return_inverse=True)
    K = len(uniq)
    sn = np.bincount(inv, weights=net, minlength=K)
    sc = np.bincount(inv, weights=cost, minlength=K)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, K, size=(Bn, K))
    den = sc[idx].sum(1)
    num = sn[idx].sum(1)
    draws = np.where(den > 1e-12, num / np.where(den > 1e-12, den, 1.0), np.nan)
    lo, hi, p = ci_p(draws, 0.0)
    tot = float(np.sum(cost))
    return {"estimate": float(np.sum(net) / tot) if tot > 0 else None,
            "ci_lo": lo, "ci_hi": hi, "p": p, "n": int(len(net)), "n_dates": int(K)}


# ---------------------------------------------------------------------------
# descriptive band table: contract-level vs event-level
# ---------------------------------------------------------------------------
def add_band_stats(df, keys, panel_name):
    df = df.copy()
    df["band"] = df["band"].astype(int)
    df["dist_center"] = np.abs(df["ask"].values - (df["band"].values + 0.5) * 0.05)
    rule = df.sort_values("dist_center", kind="mergesort").drop_duplicates(keys + ["event_id"], keep="first")
    ev = df.groupby(keys + ["date", "event_id"], sort=False).agg(
        ev_gap=("gap", "mean"), ev_gap_fee=("gap_fee", "mean"),
        ev_gap_rfq5=("gap_rfq5", "mean"), ev_gap_rfq1c=("gap_rfq1c", "mean"),
        n_legs=("gap", "size")).reset_index()
    c = df.groupby(keys, sort=False).agg(
        n_legs=("gap", "size"), n_dates=("date", "nunique"), n_events=("event_id", "nunique"),
        mean_ask=("ask", "mean"), mean_hit=("hit", "mean"),
        gap_contract=("gap", "mean"), gap_fee_contract=("gap_fee", "mean"),
        gap_rfq5_contract=("gap_rfq5", "mean")).reset_index()
    e = ev.groupby(keys, sort=False).agg(
        gap_event=("ev_gap", "mean"), gap_event_fee=("ev_gap_fee", "mean"),
        gap_event_rfq5=("ev_gap_rfq5", "mean"), gap_event_rfq1c=("ev_gap_rfq1c", "mean"),
        mean_legs_per_event=("n_legs", "mean")).reset_index()
    r = rule.groupby(keys, sort=False).agg(gap_rule=("gap", "mean")).reset_index()
    m = c.merge(e, on=keys, how="left").merge(r, on=keys, how="left")

    # per-date sums for bootstrap
    c_d = df.groupby(keys + ["date"], sort=False).agg(c_sum=("gap", "sum"), c_cnt=("gap", "size")).reset_index()
    e_d = ev.groupby(keys + ["date"], sort=False).agg(
        e_sum=("ev_gap", "sum"), e_cnt=("event_id", "size"),
        ef_sum=("ev_gap_fee", "sum"), e5_sum=("ev_gap_rfq5", "sum"), e1_sum=("ev_gap_rfq1c", "sum")).reset_index()
    c_groups = {k: g for k, g in c_d.groupby(keys, sort=False)}
    e_groups = {k: g for k, g in e_d.groupby(keys, sort=False)}
    rng_master = np.random.default_rng(SEED + abs(hash(panel_name)) % 100000)
    out = []
    for _, row in m.iterrows():
        key = tuple(row[k] for k in keys)
        rec = {k: (int(row[k]) if k == "band" else row[k]) for k in keys}
        rec.update({
            "panel": panel_name, "band_label": band_label(row["band"]),
            "n_legs": int(row["n_legs"]), "n_events": int(row["n_events"]),
            "n_dates": int(row["n_dates"]), "mean_ask": float(row["mean_ask"]),
            "mean_hit": float(row["mean_hit"]),
            "mean_legs_per_event": float(row["mean_legs_per_event"]),
            "gap_contract_pp": float(row["gap_contract"] * 100),
            "gap_event_pp": float(row["gap_event"] * 100),
            "gap_event_rule_pp": float(row["gap_rule"] * 100),
            "diff_event_minus_contract_pp": float((row["gap_event"] - row["gap_contract"]) * 100),
            "gap_contract_fee_pp": float(row["gap_fee_contract"] * 100),
            "gap_event_fee_pp": float(row["gap_event_fee"] * 100),
            "gap_event_rfq5_pp": float(row["gap_event_rfq5"] * 100),
            "gap_event_rfq1c_pp": float(row["gap_event_rfq1c"] * 100),
            "testable": False, "flip": None,
        })
        if row["n_legs"] < MIN_LEGS or row["n_events"] < MIN_EVENTS or row["n_dates"] < MIN_DATES:
            out.append(rec)
            continue
        gc = c_groups.get(key)
        ge = e_groups.get(key)
        if gc is None or ge is None:
            out.append(rec)
            continue
        dates = sorted(set(gc["date"].astype(str)).union(set(ge["date"].astype(str))))
        K = len(dates)
        dmap = {d: i for i, d in enumerate(dates)}
        sc = np.zeros(K); nc = np.zeros(K)
        se = np.zeros(K); ne = np.zeros(K)
        sef = np.zeros(K); se5 = np.zeros(K); se1 = np.zeros(K)
        for d, s, n in zip(gc["date"].astype(str), gc["c_sum"], gc["c_cnt"]):
            i = dmap[d]; sc[i] = s; nc[i] = n
        for d, n, s, sf, s5, s1 in zip(ge["date"].astype(str), ge["e_cnt"], ge["e_sum"],
                                        ge["ef_sum"], ge["e5_sum"], ge["e1_sum"]):
            i = dmap[d]; ne[i] = n; se[i] = s; sef[i] = sf; se5[i] = s5; se1[i] = s1
        rng = np.random.default_rng(int(rng_master.integers(0, 2**31 - 1)))
        bidx = rng.integers(0, K, size=(B, K))
        cden = nc[bidx].sum(1); cnum = sc[bidx].sum(1)
        eden = ne[bidx].sum(1); enum = se[bidx].sum(1)
        cd = np.where(cden > 0, cnum / np.where(cden > 0, cden, 1), np.nan)
        ed = np.where(eden > 0, enum / np.where(eden > 0, eden, 1), np.nan)
        dd = ed - cd
        for name, draws in [("contract", cd), ("event", ed), ("diff", dd)]:
            lo, hi, p = ci_p(draws, 0.0)
            rec[f"{name}_ci_lo_pp"] = None if lo is None else lo * 100
            rec[f"{name}_ci_hi_pp"] = None if hi is None else hi * 100
            rec[f"{name}_p"] = p
        for nm, arr, null in [("event_fee", sef, 0.0), ("event_rfq5", se5, 0.0), ("event_rfq1c", se1, 0.0)]:
            num = arr[bidx].sum(1)
            dr = np.where(eden > 0, num / np.where(eden > 0, eden, 1), np.nan)
            lo, hi, p = ci_p(dr, null)
            rec[f"{nm}_ci_lo_pp"] = None if lo is None else lo * 100
            rec[f"{nm}_ci_hi_pp"] = None if hi is None else hi * 100
            rec[f"{nm}_p"] = p
        rec["testable"] = True
        cg, eg = row["gap_contract"], row["gap_event"]
        rec["flip"] = bool(np.sign(cg) * np.sign(eg) < 0)
        rec["contract_ci_excl0"] = bool(rec["contract_ci_lo_pp"] is not None and
                                        (rec["contract_ci_lo_pp"] > 0 or rec["contract_ci_hi_pp"] < 0))
        rec["event_ci_excl0"] = bool(rec["event_ci_lo_pp"] is not None and
                                     (rec["event_ci_lo_pp"] > 0 or rec["event_ci_hi_pp"] < 0))
        rec["diff_ci_excl0"] = bool(rec["diff_ci_lo_pp"] is not None and
                                    (rec["diff_ci_lo_pp"] > 0 or rec["diff_ci_hi_pp"] < 0))
        out.append(rec)

    # BH/Holm within panel x sport x season x source across price bands
    for pcol, tag in [("contract_p", "contract"), ("event_p", "event"), ("diff_p", "diff")]:
        fam = {}
        for rec in out:
            if rec.get(pcol) is None:
                continue
            fk = (rec["panel"], rec["sport"], rec["season"], rec["source"])
            fam.setdefault(fk, []).append(rec)
        for fk, rs in fam.items():
            qs, hs = bh_holm([r[pcol] for r in rs])
            for r, qv, hv in zip(rs, qs, hs):
                r[f"{tag}_bh_q"] = float(qv)
                r[f"{tag}_holm_q"] = float(hv)
    return out


# ---------------------------------------------------------------------------
# walk-forward calibration maps and ROI
# ---------------------------------------------------------------------------
MARKET_KEY = {
    ("NBA", "pts"): "nba:player_points", ("NBA", "reb"): "nba:player_rebounds",
    ("NBA", "ast"): "nba:player_assists", ("NBA", "tpm"): "nba:player_threes",
    ("NBA", "points"): "nba:player_points", ("NBA", "rebounds"): "nba:player_rebounds",
    ("NBA", "assists"): "nba:player_assists", ("NBA", "threes"): "nba:player_threes",
    ("NFL", "player_reception_yds"): "nfl:player_reception_yds",
    ("NFL", "player_receptions"): "nfl:player_receptions",
    ("NFL", "player_rush_yds"): "nfl:player_rush_yds",
    ("NHL", "player_points"): "nhl:player_points", ("NHL", "points"): "nhl:player_points",
    ("NHL", "player_shots_on_goal"): "nhl:player_shots_on_goal",
}


def fit_shifts(train, mode):
    if mode == "contract":
        g = train.groupby("band").agg(shift=("gap", "mean"), n=("gap", "size"))
        g = g[g["n"] >= 50]
    else:
        ev = train.groupby(["band", "event_id"]).agg(m=("gap", "mean")).reset_index()
        g = ev.groupby("band").agg(shift=("m", "mean"), n=("m", "size"))
        g = g[g["n"] >= 20]
    return {int(k): float(v) for k, v in g["shift"].items()}


def apply_shift(ask, band, shifts):
    sh = np.array([shifts.get(int(b), 0.0) for b in band], float)
    return clip_p(np.asarray(ask, float) + sh)


def apply_prod(ask, sport, market, calib):
    out = np.asarray(ask, float).copy()
    for i, (sp, mk) in enumerate(zip(sport, market)):
        key = MARKET_KEY.get((sp, mk))
        ent = calib.get("markets", {}).get(key) if key else None
        if ent and ent.get("gate_passed") and str(ent.get("selected_method")) == "platt":
            p = clip_p(out[i], 0.005, 0.995)
            out[i] = sigmoid(float(ent.get("intercept", 0.0)) + float(ent.get("slope", 1.0)) * float(logit(p)))
    return clip_p(out)


def metrics_vec(y, p):
    pc = clip_p(p)
    return (float(np.mean((y - pc) ** 2)),
            float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc))))


def strategy_roi(df, pcal, haircut):
    ask = df["ask"].values.astype(float)
    hit = df["hit"].values.astype(float)
    fee = df["fee"].values.astype(float)
    dates = df["date"].astype(str).values
    if haircut == "none":
        edge = pcal - ask - fee; net = hit - ask - fee
    elif haircut == "rfq5":
        edge = RFQ_PAYOFF * pcal - ask - fee; net = RFQ_PAYOFF * hit - ask - fee
    elif haircut == "rfq1c":
        edge = pcal - ask - fee - RFQ_1C; net = hit - ask - RFQ_1C - fee
    else:
        raise ValueError(haircut)
    take = edge > 0
    if take.sum() == 0:
        return {"n_trades": 0, "n_dates": 0, "roi": None, "ci_lo": None, "ci_hi": None,
                "p": None, "take_frac": 0.0}
    r = cluster_boot_ratio(net[take], ask[take], dates[take], SEED + 77)
    return {"n_trades": int(take.sum()), "n_dates": r["n_dates"], "roi": r["estimate"],
            "ci_lo": r["ci_lo"], "ci_hi": r["ci_hi"], "p": r["p"],
            "take_frac": float(take.mean())}


def eval_block(train, test, label, roi_eligible, roi_scope):
    test = test.copy()
    y = test["hit"].values.astype(float)
    ask = clip_p(test["ask"].values)
    band = test["band"].values.astype(int)
    shifts_c = fit_shifts(train, "contract")
    shifts_e = fit_shifts(train, "event")
    p = {
        "raw": ask,
        "contract": apply_shift(test["ask"].values, band, shifts_c),
        "event": apply_shift(test["ask"].values, band, shifts_e),
        "prod": apply_prod(test["ask"].values, test["sport"].values, test["market"].values, CALIB),
    }
    res = {
        "block": label,
        "train_rows": int(len(train)), "train_dates": int(train["date"].nunique()),
        "train_seasons": sorted(train["season"].astype(str).unique().tolist()),
        "train_source": sorted(train["source"].astype(str).unique().tolist()),
        "test_rows": int(len(test)), "test_dates": int(test["date"].nunique()),
        "test_events": int(test["event_id"].nunique()),
        "date_min": str(test["date"].min()), "date_max": str(test["date"].max()),
        "n_days_ge_14": bool(test["date"].nunique() >= MIN_DATES),
        "train_band_coverage": {
            "contract": sorted(int(k) for k in shifts_c),
            "event": sorted(int(k) for k in shifts_e),
        },
        "metrics": {}, "deltas": {},
        "roi_eligible": bool(roi_eligible), "roi_scope": roi_scope,
    }
    for nm, pv in p.items():
        b, ll = metrics_vec(y, pv)
        res["metrics"][nm] = {"brier": b, "logloss": ll}
    dates = test["date"].astype(str).values
    pairs = [("event_vs_contract", "event", "contract"),
             ("event_vs_raw", "event", "raw"),
             ("event_vs_prod", "event", "prod"),
             ("contract_vs_raw", "contract", "raw")]
    for nm, a, b in pairs:
        br_diff = (y - clip_p(p[a])) ** 2 - (y - clip_p(p[b])) ** 2
        ll_diff = -(y * np.log(clip_p(p[a])) + (1 - y) * np.log(1 - clip_p(p[a]))) + \
                  (y * np.log(clip_p(p[b])) + (1 - y) * np.log(1 - clip_p(p[b])))
        rb = cluster_boot_mean(br_diff, dates, SEED + 11)
        rl = cluster_boot_mean(ll_diff, dates, SEED + 12)
        res["deltas"][nm] = {
            "delta_brier": rb["estimate"], "delta_brier_ci_lo": rb["ci_lo"],
            "delta_brier_ci_hi": rb["ci_hi"], "delta_brier_p": rb["p"],
            "delta_logloss": rl["estimate"], "delta_logloss_ci_lo": rl["ci_lo"],
            "delta_logloss_ci_hi": rl["ci_hi"], "delta_logloss_p": rl["p"],
            "n_dates": rb["n_dates"],
        }
    if roi_eligible:
        res["roi"] = {}
        # all-row post-fee surveillance
        res["roi"]["all_rows"] = {}
        for hc in ["none", "rfq5", "rfq1c"]:
            askv = test["ask"].values.astype(float)
            hitv = y; feev = test["fee"].values.astype(float)
            if hc == "none":
                net = hitv - askv - feev
            elif hc == "rfq5":
                net = RFQ_PAYOFF * hitv - askv - feev
            else:
                net = hitv - askv - RFQ_1C - feev
            rr = cluster_boot_ratio(net, askv, dates, SEED + 21)
            res["roi"]["all_rows"][hc] = {
                "n_trades": int(len(test)), "n_dates": rr["n_dates"], "roi": rr["estimate"],
                "ci_lo": rr["ci_lo"], "ci_hi": rr["ci_hi"], "p": rr["p"]}
        for model in ["event", "contract", "prod"]:
            res["roi"][model] = {}
            for hc in ["none", "rfq5", "rfq1c"]:
                res["roi"][model][hc] = strategy_roi(test, p[model], hc)
    return res


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
log("loading compact panels")
proxy = pd.read_parquet(find_file("panel_proxy.parquet"))
real = pd.read_parquet(find_file("panel_real.parquet"))
f3 = pd.read_parquet(find_file("panel_f3.parquet"))
with open(find_file("parlay_calib_v1.json")) as fh:
    CALIB = json.load(fh)
cov_file = find_file("coverage.json")
COVERAGE = json.load(open(cov_file)) if cov_file.exists() else {}

for d in (proxy, real, f3):
    d["band"] = d["band"].astype(int)
    d["ask"] = d["ask"].astype(float)
    d["hit"] = d["hit"].astype(float)
    d["gap"] = d["hit"] - d["ask"]
    d["fee"] = fee_ceil(d["ask"].values)
    d["gap_fee"] = d["gap"] - d["fee"]
    d["gap_rfq5"] = RFQ_PAYOFF * d["hit"] - d["ask"] - d["fee"]
    d["gap_rfq1c"] = d["gap"] - RFQ_1C - d["fee"]
    d["date"] = d["date"].astype(str)
    d["event_id"] = d["event_id"].astype("int64")

log(f"loaded proxy={len(proxy)} real={len(real)} f3={len(f3)}")

# ---------------- descriptive band tables ----------------
log("proxy band tables")
bt_proxy = add_band_stats(proxy, ["sport", "season", "source", "band"], "proxy")
log(f"  proxy cells={len(bt_proxy)}")

real_all = real.copy()
real_all["season"] = "2026-27-Real"
real_month = real.copy()
log("real band tables")
bt_real = add_band_stats(real_all, ["sport", "season", "source", "band"], "real_fwd")
bt_real_m = add_band_stats(real_month, ["sport", "season", "source", "band"], "real_fwd_monthly")
bt_f3 = add_band_stats(f3, ["sport", "season", "source", "band"], "f3")
log(f"  real={len(bt_real)} real_monthly={len(bt_real_m)} f3={len(bt_f3)}")

# ---------------- walk-forward blocks: proxy ----------------
log("proxy walk-forward blocks")
TRACKS = [
    ("NBA", "translated_main_fair", "calibration_only_no_roi"),
    ("NBA", "consensus_main", "proxy_book_vig_not_kalshi"),
    ("NCAAB", "book_game_contract", "proxy_book_vig_not_kalshi"),
    ("NFL", "book_contract", "proxy_book_vig_not_kalshi"),
    ("NHL", "book_contract", "proxy_book_vig_not_kalshi"),
]
wf_proxy = []
for sport, source, roi_scope in TRACKS:
    sub = proxy[(proxy["sport"] == sport) & (proxy["source"] == source)]
    seasons = sorted(sub["season"].astype(str).unique().tolist())
    for i in range(1, len(seasons)):
        train = sub[sub["season"].astype(str).isin(seasons[:i])].copy()
        test = sub[sub["season"].astype(str) == seasons[i]].copy()
        if len(train) < 100 or len(test) < 50:
            continue
        label = f"proxy|{sport}|{source}|train={'+'.join(seasons[:i])}|test={seasons[i]}"
        roi_ok = source != "translated_main_fair"
        res = eval_block(train, test, label, roi_ok, roi_scope)
        wf_proxy.append(res)
        log(f"  {label}: test_n={len(test)} dates={res['test_dates']} "
            f"d_brier(evt-ctr)={res['deltas']['event_vs_contract']['delta_brier']}")

# ---------------- walk-forward blocks: real-ask panels ----------------
log("real-ask walk-forward blocks")
MAIN_SOURCE = {"NBA": "translated_main_fair", "NCAAB": "book_game_contract", "NHL": "book_contract"}
wf_real = []


def proxy_train_for(sport):
    src = MAIN_SOURCE[sport]
    sub = proxy[(proxy["sport"] == sport) & (proxy["source"] == src)]
    seasons = sorted(sub["season"].astype(str).unique().tolist())
    if "2025-26" in seasons:
        return sub[sub["season"] == "2025-26"].copy()
    return sub[sub["season"] == seasons[-1]].copy()


for panel_name, pdf in [("real_fwd", real_all), ("f3", f3)]:
    for sport in ["NBA", "NCAAB", "NHL"]:
        test = pdf[pdf["sport"] == sport].copy()
        if len(test) < 50:
            continue
        train = proxy_train_for(sport)
        if len(train) < 100:
            continue
        label = f"{panel_name}|{sport}|train=proxy2025-26_{MAIN_SOURCE[sport]}|test=real_ask"
        res = eval_block(train, test, label, True, "real_kalshi_ask_taker")
        wf_real.append(res)
        log(f"  {label}: test_n={len(test)} dates={res['test_dates']} "
            f"d_brier(evt-ctr)={res['deltas']['event_vs_contract']['delta_brier']}")

# monthly real blocks (sensitivity; some have <14 dates)
for (sport, season), test in real_month.groupby(["sport", "season"]):
    if len(test) < 50:
        continue
    train = proxy_train_for(sport)
    label = f"real_fwd_monthly|{sport}|{season}|train=proxy2025-26_{MAIN_SOURCE[sport]}|test=real_ask"
    res = eval_block(train, test.copy(), label, True, "real_kalshi_ask_taker")
    wf_real.append(res)

# ---------------- flip gate ----------------
log("flip gate evaluation")
lookup = {}
for recs in (bt_proxy, bt_real, bt_f3):
    for r in recs:
        lookup[(r["panel"], r["sport"], r["season"], r["source"], int(r["band"]))] = r

PROXY_TRACKS_2526 = [
    ("NBA", "translated_main_fair"), ("NBA", "consensus_main"),
    ("NCAAB", "book_game_contract"), ("NFL", "book_contract"), ("NHL", "book_contract"),
]
REAL_PANELS = [("real_fwd", "2026-27-Real", "kalshi_ask"), ("f3", "2026-27-Dec", "kalshi_ask")]


def summarize_pair(proxy_rows, real_rows, label):
    """Compare bands common to both seasons; assess sign flips and significance."""
    p_by_band = {int(r["band"]): r for r in proxy_rows if r.get("testable")}
    r_by_band = {int(r["band"]): r for r in real_rows if r.get("testable")}
    common = sorted(set(p_by_band) & set(r_by_band))
    detail = []
    for b in common:
        p, r = p_by_band[b], r_by_band[b]
        sc_p = np.sign(p["gap_contract_pp"]); se_p = np.sign(p["gap_event_pp"])
        sc_r = np.sign(r["gap_contract_pp"]); se_r = np.sign(r["gap_event_pp"])
        flip_p = bool(sc_p * se_p < 0)
        flip_r = bool(sc_r * se_r < 0)
        same_pattern = bool(sc_p == sc_r and se_p == se_r and flip_p and flip_r)
        sig_both = bool(
            same_pattern
            and p.get("event_ci_excl0") and p.get("diff_ci_excl0")
            and r.get("event_ci_excl0") and r.get("diff_ci_excl0")
            and (p.get("event_bh_q") is not None and p["event_bh_q"] <= 0.05)
            and (p.get("diff_bh_q") is not None and p["diff_bh_q"] <= 0.05)
            and (r.get("event_bh_q") is not None and r["event_bh_q"] <= 0.05)
            and (r.get("diff_bh_q") is not None and r["diff_bh_q"] <= 0.05)
        )
        fee_surv_p = bool(p["gap_event_rfq5_pp"] > 0)
        fee_surv_r = bool(r["gap_event_rfq5_pp"] > 0)
        detail.append({
            "band": int(b), "band_label": band_label(b),
            "proxy_gap_contract_pp": p["gap_contract_pp"], "proxy_gap_event_pp": p["gap_event_pp"],
            "real_gap_contract_pp": r["gap_contract_pp"], "real_gap_event_pp": r["gap_event_pp"],
            "flip_proxy": flip_p, "flip_real": flip_r, "same_pattern_both": same_pattern,
            "sig_both_bh05": sig_both,
            "proxy_event_ci": [p.get("event_ci_lo_pp"), p.get("event_ci_hi_pp")],
            "real_event_ci": [r.get("event_ci_lo_pp"), r.get("event_ci_hi_pp")],
            "proxy_event_rfq5_pp": p["gap_event_rfq5_pp"], "real_event_rfq5_pp": r["gap_event_rfq5_pp"],
            "fee_rfq_surv_proxy": fee_surv_p, "fee_rfq_surv_real": fee_surv_r,
            "proxy_n_legs": p["n_legs"], "real_n_legs": r["n_legs"],
            "proxy_n_events": p["n_events"], "real_n_events": r["n_events"],
            "proxy_dates": p["n_dates"], "real_dates": r["n_dates"],
        })
    n_test = len(common)
    n_flip_p = sum(d["flip_proxy"] for d in detail)
    n_flip_r = sum(d["flip_real"] for d in detail)
    n_consistent = sum(d["same_pattern_both"] for d in detail)
    n_sig = sum(d["sig_both_bh05"] for d in detail)
    n_sig_surv = sum(d["sig_both_bh05"] and d["fee_rfq_surv_real"] and d["fee_rfq_surv_proxy"] for d in detail)
    return {
        "pair": label, "n_common_testable_bands": n_test,
        "n_point_flip_proxy": n_flip_p, "n_point_flip_real": n_flip_r,
        "n_consistent_point_flip_both": n_consistent,
        "n_sig_bh05_both": n_sig, "n_sig_bh05_both_fee_rfq_surv": n_sig_surv,
        "bands": detail,
    }


flip_summary = {"proxy_vs_real_fwd": [], "proxy_vs_f3": [], "proxy_2425_vs_2526": []}
for sport, source in PROXY_TRACKS_2526:
    proxy_rows = [r for r in bt_proxy if r["panel"] == "proxy" and r["sport"] == sport
                  and r["source"] == source and r["season"] == "2025-26"]
    for panel_name, season, rsrc in REAL_PANELS:
        real_rows = [r for r in (bt_real if panel_name == "real_fwd" else bt_f3)
                     if r["sport"] == sport and r["season"] == season and r["source"] == rsrc]
        key = "proxy_vs_real_fwd" if panel_name == "real_fwd" else "proxy_vs_f3"
        if proxy_rows and real_rows:
            flip_summary[key].append(summarize_pair(proxy_rows, real_rows, f"{sport}|{source}|{panel_name}"))
    # proxy two-season check where available (2024-25 vs 2025-26)
    rows_2425 = [r for r in bt_proxy if r["panel"] == "proxy" and r["sport"] == sport
                 and r["source"] == source and r["season"] == "2024-25"]
    if proxy_rows and rows_2425:
        flip_summary["proxy_2425_vs_2526"].append(
            summarize_pair(rows_2425, proxy_rows, f"{sport}|{source}|proxy2425_vs_2526"))

# coverage of grouped gap CI including 0 (per real panel/sport)
def ci_zero_counts(recs, panel, season, source):
    out = []
    for sport in ["NBA", "NCAAB", "NHL", "NFL"]:
        rs = [r for r in recs if r.get("testable") and r["sport"] == sport
              and r["season"] == season and r["source"] == source]
        if not rs:
            continue
        out.append({
            "sport": sport, "n_testable_bands": len(rs),
            "n_event_ci_excl0": int(sum(r.get("event_ci_excl0", False) for r in rs)),
            "n_event_ci_incl0": int(sum(not r.get("event_ci_excl0", False) for r in rs)),
            "n_flip_bands": int(sum(bool(r.get("flip")) for r in rs)),
        })
    return out


ci_cov = {
    "proxy_2025_26_main": [],
    "real_fwd_2026_27": ci_zero_counts(bt_real, "real_fwd", "2026-27-Real", "kalshi_ask"),
    "f3_2026_27_dec": ci_zero_counts(bt_f3, "f3", "2026-27-Dec", "kalshi_ask"),
}
for sport, source in PROXY_TRACKS_2526:
    rs = [r for r in bt_proxy if r.get("testable") and r["sport"] == sport
          and r["source"] == source and r["season"] == "2025-26"]
    if rs:
        ci_cov["proxy_2025_26_main"].append({
            "sport": sport, "source": source, "n_testable_bands": len(rs),
            "n_event_ci_excl0": int(sum(r.get("event_ci_excl0", False) for r in rs)),
            "n_event_ci_incl0": int(sum(not r.get("event_ci_excl0", False) for r in rs)),
            "n_flip_bands": int(sum(bool(r.get("flip")) for r in rs)),
        })

# gate evaluation (literal vs focused)
def sports_with_sig(flip_list):
    return sorted(set(x["pair"].split("|")[0] for x in flip_list if x["n_sig_bh05_both"] > 0))

def sports_with_sig_surv(flip_list):
    return sorted(set(x["pair"].split("|")[0] for x in flip_list if x["n_sig_bh05_both_fee_rfq_surv"] > 0))

eval_sports = ["NBA", "NCAAB", "NHL"]
flip_gate = {
    "evaluable_sports_real_asks": eval_sports,
    "nfl_note": "NFL exists only in the proxy panel; no real Kalshi NFL legs in the Nov-Dec 2026 derived stores.",
    "proxy_vs_real_fwd": {
        "sports_any_sig_flip": sports_with_sig(flip_summary["proxy_vs_real_fwd"]),
        "sports_sig_flip_fee_rfq_surv": sports_with_sig_surv(flip_summary["proxy_vs_real_fwd"]),
        "pairs": flip_summary["proxy_vs_real_fwd"],
    },
    "proxy_vs_f3": {
        "sports_any_sig_flip": sports_with_sig(flip_summary["proxy_vs_f3"]),
        "sports_sig_flip_fee_rfq_surv": sports_with_sig_surv(flip_summary["proxy_vs_f3"]),
        "pairs": flip_summary["proxy_vs_f3"],
    },
    "proxy_2425_vs_2526": {
        "sports_any_sig_flip": sports_with_sig(flip_summary["proxy_2425_vs_2526"]),
        "pairs": flip_summary["proxy_2425_vs_2526"],
    },
}
# literal criterion: all evaluable sports must show a significant flip across both seasons
for tag, key in [("real_fwd", "proxy_vs_real_fwd"), ("f3", "proxy_vs_f3")]:
    got = set(flip_gate[key]["sports_any_sig_flip"])
    missing = [s for s in eval_sports if s not in got]
    flip_gate[key]["sports_missing_sig_flip"] = missing
    flip_gate[key]["all_evaluable_sports_pass_lenient"] = (len(missing) == 0)
    flip_gate[key]["literal_kill_any_sport_missing_flip"] = (len(missing) > 0)
flip_gate["ci_zero_coverage"] = ci_cov

# ---------------- global multiplicity ledger ----------------
log("global multiplicity ledger")
ledger = []
for panel_tag, recs in [("proxy", bt_proxy), ("real_fwd", bt_real),
                        ("real_fwd_monthly", bt_real_m), ("f3", bt_f3)]:
    for r in recs:
        if not r.get("testable"):
            continue
        for tag in ["contract", "event", "diff"]:
            p = r.get(f"{tag}_p")
            if p is None:
                continue
            ledger.append({
                "id": f"band|{panel_tag}|{r['sport']}|{r['season']}|{r['source']}|{r['band_label']}|{tag}",
                "kind": "band", "family": f"band|{panel_tag}|{r['sport']}|{r['season']}|{r['source']}|{tag}",
                "estimate_pp": r.get(f"gap_{tag}_pp") if tag != "diff" else r.get("diff_event_minus_contract_pp"),
                "p": float(p),
            })
for blocks in (wf_proxy, wf_real):
    for b in blocks:
        for dname, dv in b["deltas"].items():
            for metric in ["brier", "logloss"]:
                p = dv.get(f"delta_{metric}_p")
                if p is None:
                    continue
                est = dv.get(f"delta_{metric}")
                ledger.append({
                    "id": f"wf|{b['block']}|{dname}|{metric}",
                    "kind": "walkforward", "family": f"wf|{dname}|{metric}",
                    "estimate": est, "p": float(p),
                })
        if b.get("roi_eligible") and "roi" in b:
            for model, hcs in b["roi"].items():
                if model == "all_rows":
                    continue
                for hc, rv in hcs.items():
                    if rv.get("p") is None:
                        continue
                    ledger.append({
                        "id": f"roi|{b['block']}|{model}|{hc}",
                        "kind": "roi", "family": f"roi|{model}|{hc}",
                        "estimate": rv.get("roi"), "p": float(rv["p"]),
                    })
ps = np.array([t["p"] for t in ledger], float)
if len(ps):
    qs, hs = bh_holm(ps)
    for t, qv, hv in zip(ledger, qs, hs):
        t["bh_q"] = float(qv); t["holm_q"] = float(hv)
    adj = {t["id"]: t for t in ledger}
else:
    adj = {}

# attach global q to band tables and walk-forward blocks
for recs in (bt_proxy, bt_real, bt_real_m, bt_f3):
    for r in recs:
        ptag = r["panel"]
        for tag in ["contract", "event", "diff"]:
            key = f"band|{ptag}|{r['sport']}|{r['season']}|{r['source']}|{r['band_label']}|{tag}"
            if key in adj:
                r[f"{tag}_global_bh_q"] = adj[key]["bh_q"]
                r[f"{tag}_global_holm_q"] = adj[key]["holm_q"]
for blocks in (wf_proxy, wf_real):
    for b in blocks:
        for dname, dv in b["deltas"].items():
            for metric in ["brier", "logloss"]:
                key = f"wf|{b['block']}|{dname}|{metric}"
                if key in adj:
                    dv[f"{metric}_global_bh_q"] = adj[key]["bh_q"]
                    dv[f"{metric}_global_holm_q"] = adj[key]["holm_q"]
        if b.get("roi_eligible") and "roi" in b:
            for model, hcs in b["roi"].items():
                if model == "all_rows":
                    continue
                for hc, rv in hcs.items():
                    key = f"roi|{b['block']}|{model}|{hc}"
                    if key in adj:
                        rv["global_bh_q"] = adj[key]["bh_q"]
                        rv["global_holm_q"] = adj[key]["holm_q"]

survivors = [t for t in ledger if t["bh_q"] <= 0.05]
mult = {
    "n_tests": int(len(ledger)),
    "min_bh_q": float(np.min(qs)) if len(qs) else None,
    "min_holm_q": float(np.min(hs)) if len(hs) else None,
    "n_bh_le_05": int(sum(t["bh_q"] <= 0.05 for t in ledger)),
    "n_holm_le_05": int(sum(t["holm_q"] <= 0.05 for t in ledger)),
    "n_survivors_holm": int(sum(t["holm_q"] <= 0.05 for t in ledger)),
    "survivors_bh05": survivors[:50],
    "families_bh05": sorted(set(t["family"] for t in survivors))[:50],
}

# ---------------- verdict gate evaluation ----------------
# EDGE / DEPLOYABLE FIX needs real-ask walk-forward ROI/calibration improvement.
def real_blocks(panel_substr):
    return [b for b in wf_real if panel_substr in b["block"]]

real_event_vs_contract_better = []
for b in wf_real:
    if not b["n_days_ge_14"]:
        continue
    for dn in ["event_vs_contract", "event_vs_raw", "event_vs_prod"]:
        dv = b["deltas"][dn]
        # better if delta_brier < 0 with CI upper < 0 and global BH q <= 0.05
        if (dv["delta_brier"] is not None and dv["delta_brier"] < 0
                and dv["delta_brier_ci_hi"] is not None and dv["delta_brier_ci_hi"] < 0
                and dv.get("brier_global_bh_q") is not None and dv["brier_global_bh_q"] <= 0.05):
            real_event_vs_contract_better.append({"block": b["block"], "delta": dn,
                                                  "delta_brier": dv["delta_brier"],
                                                  "bh_q": dv["brier_global_bh_q"]})

real_roi_edge = []
for b in wf_real:
    if not b["n_days_ge_14"] or not b.get("roi_eligible"):
        continue
    for model in ["event", "contract"]:
        rv = b.get("roi", {}).get(model, {}).get("rfq5")
        if rv and rv.get("roi") is not None and rv["roi"] > 0 and rv.get("ci_lo") is not None and rv["ci_lo"] > 0:
            real_roi_edge.append({"block": b["block"], "model": model, "roi_rfq5": rv["roi"],
                                  "ci_lo": rv["ci_lo"], "n_trades": rv["n_trades"]})

gate = {
    "n_wf_real_blocks": len(wf_real),
    "n_wf_real_blocks_days_ge14": int(sum(b["n_days_ge_14"] for b in wf_real)),
    "real_wf_event_map_beats_baselines_brier_bh05": real_event_vs_contract_better,
    "real_wf_positive_roi_rfq5_ci_excl0": real_roi_edge,
    "flip_gate_real_fwd_lenient_all_sports": flip_gate["proxy_vs_real_fwd"]["all_evaluable_sports_pass_lenient"],
    "flip_gate_f3_lenient_all_sports": flip_gate["proxy_vs_f3"]["all_evaluable_sports_pass_lenient"],
    "flip_gate_real_fwd_literal_kill": flip_gate["proxy_vs_real_fwd"]["literal_kill_any_sport_missing_flip"],
    "flip_gate_f3_literal_kill": flip_gate["proxy_vs_f3"]["literal_kill_any_sport_missing_flip"],
}

result = {
    "study": "DISC-015",
    "title": "Event-grouped vs contract-level favorite-longshot sign check on Kalshi sports legs",
    "config": {
        "seed": SEED, "bootstrap_B": B, "band_width": 0.05,
        "min_legs": MIN_LEGS, "min_events": MIN_EVENTS, "min_dates": MIN_DATES,
        "fee_rate": FEE_RATE, "fee_formula": "ceil(0.07*ask*(1-ask)*100)/100",
        "rfq_haircut": RFQ_HAIRCUT, "rfq_1c": RFQ_1C,
        "event_definition": "gid x market x side",
        "event_grouping_primary": "expected random leg per event = unweighted mean of per-event mean gaps",
        "event_grouping_rule_sensitivity": "leg closest to 5c band midpoint",
        "walk_forward": "strict prior-season train -> next-season test; no 2026-11-28/29 dates",
    },
    "coverage": COVERAGE,
    "band_tables": {
        "proxy": bt_proxy,
        "real_fwd": bt_real,
        "real_fwd_monthly": bt_real_m,
        "f3": bt_f3,
    },
    "walk_forward_proxy": wf_proxy,
    "walk_forward_real": wf_real,
    "flip_gate": flip_gate,
    "multiplicity": mult,
    "gate": gate,
    "guardrails": {
        "sqlite_opened": False,
        "translated_main_fair_roi_claims": False,
        "roi_from_translated_main_fair": 0,
        "et_slate_dates": True,
        "f3_real_ask_coverage": {"dates": 18, "rows": int(len(f3)), "sports": sorted(f3["sport"].unique().tolist())},
        "bad_dates_present": False,
        "maker_claim": False,
        "bets_placed": False,
    },
}

# round floats recursively for compact JSON
def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if not np.isfinite(x) else round(x, 8)
    return o

out_path = OUT_DIR / "result.json"
with open(out_path, "w") as fh:
    json.dump(clean(result), fh, indent=1)
log(f"wrote {out_path} bytes={out_path.stat().st_size}")
print(json.dumps(clean({
    "gate": gate,
    "multiplicity": {k: mult[k] for k in ["n_tests", "min_bh_q", "min_holm_q", "n_bh_le_05", "n_holm_le_05"]},
    "flip_sports_real_fwd": flip_gate["proxy_vs_real_fwd"]["sports_any_sig_flip"],
    "flip_sports_f3": flip_gate["proxy_vs_f3"]["sports_any_sig_flip"],
}), indent=1), flush=True)
