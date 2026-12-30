#!/usr/bin/env python3
"""FBQ-FS-20261229-1749-0126 -- NBA 1Q/1H team-total mispricing at 85-90c vs full-game lines.

Research only. Read-only derived inputs (period snapshots + settled results,
consensus opening lines, pre-2026-27 historical period models). No DB opened,
no bets, no APIs, no live edits. Runs on Agent37 Tier 2: reads AGENT37_INPUT_DIR
and writes AGENT37_OUTPUT_DIR.

Hypothesis: NBA 1H TEAMTOTAL and 1Q team-total contracts quoted at 85-90c show
systematic mispricing vs full-game lines; near-miss bands and the exact
same-ticker inverse side are also checked.

Data limitation: the frozen Kalshi period family set has KXNBA1HTEAMTOTAL but
NO KXNBA1QTEAMTOTAL family (0 rows). 1Q is therefore tested on NBA 1Q TOTAL
(game total) as the early-period proxy, plus a derived 1Q-total-vs-full-game
parity context. This limitation is reported, not hidden.

Predeclared new formal variant families (not in prior 1q/1h ledgers; all on
NBA 1H TEAMTOTAL and 1Q TOTAL 85-90c, both sides, real asks + exact taker fee):
  C1_strike_gap_open   : 85-90c leg split by train-median difficulty gap of the
                         contract strike vs naive full-game half/quarter anchor
                         (0.5*fg team total for 1H TEAMTOTAL, 0.25*fg total for
                         1Q TOTAL), side-consistent direction.
  C2_market_vs_model   : 85-90c leg split by train-median of (real ask minus
                         historical full-game-line model fair probability).
  C3_home_away         : NBA 1H TEAMTOTAL 85-90c split by home vs away team.
  C4_ladder_distance   : 85-90c leg split by train-median distance of the
                         contract strike from the same-game Kalshi ladder-implied
                         median (side-consistent direction).

Plus reproduction/baseline cells (logged in ledger, not in primary BH):
  A_band_cell_repro    : NBA 1H TEAMTOTAL, 1Q TOTAL, 1H TOTAL control band
                         cells 70-95c both sides + coarse 85-90c (MA-01 repro).
  A_nearmiss_boundary  : boundary near-miss bands 82-85c and 90-92c both sides.
  W_selector           : strict walk-forward train-only top-8 boundary
                         near-miss selector (3 OOS folds) with exact inverse.

Guardrails: real Kalshi bid/ask only; no translated_main_fair / zero-vig
synthetic asks; exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100 per contract;
ET slate date via tip_ts UTC -> America/New_York (never raw UTC slicing);
max date 2026-12-26; Nov 28-29 excluded; spread <= 5c; quote_ts < tip_ts;
3 expanding ET-date OOS folds; thresholds fitted on train dates <= 2026-11-30
only; opening consensus full-game lines only (no closing lines); historical
period models fitted on seasons <= 2025-26 only; no maker-priced ROI/EDGE
claim (taker ROI only, so no maker-fill simulator claim is made).

ROI definition: OOS ROI = sum(y - price - fee) / sum(price + fee) over legs;
date-cluster t uses per-ET-date aggregate ROI; exact same-ticker inverse is
computed for every variant (YES ask p <-> NO at 1-bid on the same contract).
"""
from __future__ import annotations

import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

IN_DIR = Path(os.environ.get(
    "AGENT37_INPUT_DIR",
    str(Path(__file__).resolve().parent / "agent37_in"),
))
OUT_DIR = Path(os.environ.get(
    "AGENT37_OUTPUT_DIR",
    str(Path(__file__).resolve().parent / "agent37_out"),
))
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(IN_DIR))
import period_loader as PL  # noqa: E402

PL.PERIOD_DIR = str(IN_DIR / "periods")
CONSENSUS = IN_DIR / "consensus_games.parquet"
HIST_CACHE = IN_DIR / "hist_model_cache.json"
STUDY = "FBQ-FS-20261229-1749-0126"
MAX_DATE = "2026-12-26"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
TRAIN_END = "2026-11-30"
FOLDS = [
    ("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
    ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
    ("F3", "2026-12-18", "2026-12-19", "2026-12-26"),
]
BANDS = [
    (0.70, 0.75, "70-75"),
    (0.75, 0.80, "75-80"),
    (0.80, 0.85, "80-85"),
    (0.85, 0.87, "85-87"),
    (0.87, 0.90, "87-90"),
    (0.90, 0.93, "90-93"),
    (0.93, 0.95, "93-95"),
]
NEARMISS_BANDS = {"70-75", "75-80", "80-85", "90-93", "93-95"}
BOUNDARY_BANDS = [("82-85", 0.82, 0.85), ("90-92", 0.90, 0.92)]
TARGETS = [("1H", "TEAMTOTAL"), ("1Q", "TOTAL")]
CONTROL_MARKETS = [("1H", "TOTAL")]
ALL_MARKETS = TARGETS + CONTROL_MARKETS
Z_CACHE_FOR_SIGMA = 0.67448975


def log(msg):
    print(f"[{STUDY}] {msg}", flush=True)


def fee1(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def bh(pvals):
    p = np.asarray([1.0 if (x is None or not np.isfinite(x)) else x for x in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    o = np.argsort(p)
    q = np.empty(n)
    run = 1.0
    for i in range(n - 1, -1, -1):
        run = min(run, p[o[i]] * n / (i + 1))
        q[o[i]] = min(1.0, run)
    return q


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if o is pd.NA:
        return None
    return o


def cluster_t(net, cost, groups):
    d = pd.DataFrame({"g": np.asarray(groups), "net": np.asarray(net, float),
                      "cost": np.asarray(cost, float)})
    dg = d.groupby("g").agg(net=("net", "sum"), cost=("cost", "sum"))
    r = (dg["net"] / dg["cost"]).to_numpy(float)
    k = len(r)
    if k < 3 or np.std(r, ddof=1) <= 1e-12:
        return 0.0, 1.0, k
    t = float(np.mean(r) / (np.std(r, ddof=1) / math.sqrt(k)))
    pv = float(stats.t.sf(t, df=k - 1))
    return t, pv, k


def metrics(price, y, dates, games):
    p = np.asarray(price, float)
    yy = np.asarray(y, float)
    if len(p) == 0:
        return None
    fee = fee1(p)
    net = yy - p - fee
    cost = p + fee
    roi = float(net.sum() / cost.sum())
    t, pv, D = cluster_t(net, cost, np.asarray(dates))
    gt, _, G = cluster_t(net, cost, np.asarray(games))
    # per-contract unit ROI for paired comparisons
    unit = net / cost
    inv_fee = fee1(1.0 - p)  # placeholder unused
    return dict(
        n=int(len(p)), dates=int(D), games=int(G),
        mean_price=float(p.mean()), hit=float(yy.mean()),
        hit_minus_price_pp=float((yy.mean() - p.mean()) * 100.0),
        roi_post_fee=roi, date_t=t, date_p=pv, game_t=gt,
        brier=float(np.mean((p - yy) ** 2)),
        mean_fee=float(fee.mean()),
        _unit_sum=float(unit.sum()),
    )


def band_of(p):
    for lo, hi, lab in BANDS:
        if lo <= p < hi:
            return lab
    return None


def boundary_of(p):
    for lab, lo, hi in BOUNDARY_BANDS:
        if lo <= p < hi:
            return lab
    return None


def unit_roi(price, y):
    p = np.asarray(price, float)
    f = fee1(p)
    return (np.asarray(y, float) - p - f) / (p + f)


def pair_metrics(g):
    hi = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
    inv = metrics(g["inv_price"], g["inv_y"], g["et_date"], g["game_key"])
    diff = unit_roi(g["price"], g["y"]) - unit_roi(g["inv_price"], g["inv_y"])
    d = pd.DataFrame({"date": g["et_date"].to_numpy(), "diff": diff})
    dg = d.groupby("date")["diff"].mean().to_numpy(float)
    if len(dg) >= 3 and np.std(dg, ddof=1) > 1e-12:
        t = float(np.mean(dg) / (np.std(dg, ddof=1) / math.sqrt(len(dg))))
        pv = float(stats.t.sf(t, df=len(dg) - 1))
    else:
        t, pv = 0.0, 1.0
    return dict(
        hi=hi, exact_inverse=inv, paired_roi_diff=float(np.mean(diff)),
        paired_date_t=t, paired_date_p=pv,
    )


def fold_positives(g):
    out = {}
    for fid, _, ts, te in FOLDS:
        sub = g[(g["et_date"] >= ts) & (g["et_date"] <= te)]
        if len(sub) == 0:
            out[fid] = None
        else:
            m = metrics(sub["price"], sub["y"], sub["et_date"], sub["game_key"])
            out[fid] = m["roi_post_fee"] if m else None
    vals = [v for v in out.values() if v is not None]
    return out, (sum(1 for v in vals if v > 0) / len(vals) if vals else 0.0), len(vals)


def ladder_level(g, target):
    """Strike where ladder mid probability crosses target."""
    g = g.sort_values("strike")
    s = g["strike"].to_numpy(float)
    m = ((g["bid"].to_numpy(float) + g["ask"].to_numpy(float)) / 2.0)
    ok = np.isfinite(s) & np.isfinite(m)
    s, m = s[ok], m[ok]
    if len(s) < 2:
        return float("nan")
    for i in range(len(s)):
        if abs(m[i] - target) < 1e-9:
            return float(s[i])
    for i in range(len(s) - 1):
        if (m[i] - target) * (m[i + 1] - target) < 0 and abs(m[i + 1] - m[i]) > 1e-12:
            return float(s[i] + (target - m[i]) * (s[i + 1] - s[i]) / (m[i + 1] - m[i]))
    return float("nan")


def logistic_fit(X, y, iters=50, ridge=1e-4):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        z = X @ b
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        W = p * (1 - p) + 1e-9
        H = X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1])
        grad = X.T @ (y - p) - ridge * b
        step = np.linalg.solve(H, grad)
        b = b + step
        if np.max(np.abs(step)) < 1e-8:
            break
    z = X @ b
    p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
    W = p * (1 - p) + 1e-9
    cov = np.linalg.inv(X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1]))
    return b, cov


def main():
    data_all = PL.load_period_panel()
    assert data_all["et_date"].max() <= MAX_DATE
    assert (data_all["quote_ts"] < data_all["tip_ts"]).all()
    assert (data_all["bid"] <= data_all["ask"]).all()
    # raw family inventory diagnostics
    raw_families = data_all["family"].value_counts().to_dict()
    fam_1q_tt = int(sum(v for k, v in raw_families.items() if "1QTEAMTOTAL" in k))
    raw_fam_all = {str(k): int(v) for k, v in raw_families.items()}

    n_raw = len(data_all)
    raw_dates = int(data_all["et_date"].nunique())
    nov_rows = int(data_all["et_date"].isin(NOV_EXCL).sum())
    df = data_all[data_all["spread"] <= 0.05].copy()

    # ET slate date from tip_ts UTC -> America/New_York (guardrail; no UTC slicing)
    df["loader_et_date"] = df["et_date"]
    df["et_date"] = (pd.to_datetime(df["tip_ts"], unit="s", utc=True)
                     .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))
    assert df["et_date"].max() <= MAX_DATE
    date_match_share = float((df["et_date"] == df["loader_et_date"]).mean())
    nov_after = int(df["et_date"].isin(NOV_EXCL).sum())

    df["fold"] = ""
    for fid, _, ts, te in FOLDS:
        df.loc[(df["et_date"] >= ts) & (df["et_date"] <= te), "fold"] = fid

    # ------------------------------------------------------------------
    # Full-game opening-line context (NBA only)
    # ------------------------------------------------------------------
    nba_all = data_all[data_all["sport"] == "NBA"].copy()
    ev_teams = (nba_all[nba_all["team"].notna() & (nba_all["team"] != "TIE")]
                .groupby("game_key")["team"]
                .apply(lambda s: tuple(sorted(set(s)))).to_dict())
    gm = nba_all[["game_key", "et_date"]].drop_duplicates("game_key").copy()
    gm["pair"] = gm["game_key"].map(ev_teams)
    gm = gm[gm["pair"].map(lambda x: len(x) if x else 0).eq(2)]
    cg = pd.read_parquet(CONSENSUS)
    cg = cg[(cg["sport"] == "NBA") & (cg["et_date"] >= "2026-11-06")
            & (cg["et_date"] <= MAX_DATE)].copy()
    cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
    gm = gm.merge(
        cg[["et_date", "pair", "home_code", "away_code", "open_total", "open_home_spread"]],
        on=["et_date", "pair"], how="left",
    )
    join_diag = dict(
        n_games=int(len(gm)),
        n_games_joined=int(gm["open_total"].notna().sum()),
        join_share=float(gm["open_total"].notna().mean()),
        context_lines="opening consensus lines (open_total/open_home_spread) only; no closing lines",
    )
    fg_meta = gm.drop_duplicates("game_key").set_index("game_key")[
        ["home_code", "away_code", "open_total", "open_home_spread"]
    ].to_dict("index")
    log(f"full-game open-line join={join_diag}")

    # ------------------------------------------------------------------
    # Kalshi ladder-implied medians / sigmas (spread<=5c quote ladders)
    # ------------------------------------------------------------------
    nba_sp = df[df["sport"] == "NBA"].copy()
    med_rows = []
    ht = nba_sp[nba_sp["mtype"] == "TEAMTOTAL"]
    for (gk, team), g in ht.groupby(["game_key", "team"]):
        if len(g) < 2:
            continue
        med = ladder_level(g, 0.5)
        k25, k75 = ladder_level(g, 0.25), ladder_level(g, 0.75)
        sig = ((k25 - k75) / (2 * Z_CACHE_FOR_SIGMA)
               if (np.isfinite(k25) and np.isfinite(k75) and k25 > k75) else np.nan)
        med_rows.append(dict(game_key=gk, team=team, med=med, sigma=sig))
    team_med_df = pd.DataFrame(med_rows)
    q1 = nba_sp[(nba_sp["mtype"] == "TOTAL") & (nba_sp["period"] == "1Q")]
    med_rows_q = []
    for gk, g in q1.groupby("game_key"):
        if len(g) < 2:
            continue
        med = ladder_level(g, 0.5)
        k25, k75 = ladder_level(g, 0.25), ladder_level(g, 0.75)
        sig = ((k25 - k75) / (2 * Z_CACHE_FOR_SIGMA)
               if (np.isfinite(k25) and np.isfinite(k75) and k25 > k75) else np.nan)
        med_rows_q.append(dict(game_key=gk, med=med, sigma=sig))
    q1_med_df = pd.DataFrame(med_rows_q)
    h1t = nba_sp[(nba_sp["mtype"] == "TOTAL") & (nba_sp["period"] == "1H")]
    med_rows_h = []
    for gk, g in h1t.groupby("game_key"):
        if len(g) < 2:
            continue
        med = ladder_level(g, 0.5)
        k25, k75 = ladder_level(g, 0.25), ladder_level(g, 0.75)
        sig = ((k25 - k75) / (2 * Z_CACHE_FOR_SIGMA)
               if (np.isfinite(k25) and np.isfinite(k75) and k25 > k75) else np.nan)
        med_rows_h.append(dict(game_key=gk, med=med, sigma=sig))
    h1_med_df = pd.DataFrame(med_rows_h)

    team_med = {(r.game_key, r.team): float(r.med) for r in team_med_df.itertuples()
                if np.isfinite(r.med)} if len(team_med_df) else {}
    team_sig = {(r.game_key, r.team): float(r.sigma) for r in team_med_df.itertuples()
                if np.isfinite(r.sigma)} if len(team_med_df) else {}
    q1_med = {r.game_key: float(r.med) for r in q1_med_df.itertuples()
              if np.isfinite(r.med)} if len(q1_med_df) else {}
    q1_sig = {r.game_key: float(r.sigma) for r in q1_med_df.itertuples()
              if np.isfinite(r.sigma)} if len(q1_med_df) else {}
    h1_med = {r.game_key: float(r.med) for r in h1_med_df.itertuples()
              if np.isfinite(r.med)} if len(h1_med_df) else {}
    h1_sig = {r.game_key: float(r.sigma) for r in h1_med_df.itertuples()
              if np.isfinite(r.sigma)} if len(h1_med_df) else {}

    # historical full-game-line period models (fit on seasons <= 2025-26)
    MODELS = json.loads(Path(HIST_CACHE).read_text())
    h1_team = MODELS["h1_team"]
    q1_game = MODELS["q1_game"]
    h1_game = MODELS["h1_game"]

    # ------------------------------------------------------------------
    # Build both-side legs for target + control markets
    # ------------------------------------------------------------------
    mk_idx = pd.MultiIndex.from_arrays([nba_sp["period"], nba_sp["mtype"]])
    nba = nba_sp[mk_idx.isin(ALL_MARKETS)].copy()
    frames = []
    for side, price, y, inv_price, inv_y in [
        ("YES", nba["ask"].to_numpy(float), nba["y"].to_numpy(float),
         1.0 - nba["bid"].to_numpy(float), 1 - nba["y"].to_numpy(float)),
        ("NO", 1.0 - nba["bid"].to_numpy(float), 1 - nba["y"].to_numpy(float),
         nba["ask"].to_numpy(float), nba["y"].to_numpy(float)),
    ]:
        t = nba.copy()
        t["side"] = side
        t["price"] = price
        t["y"] = y
        t["inv_price"] = inv_price
        t["inv_y"] = inv_y
        frames.append(t)
    legs = pd.concat(frames, ignore_index=True)
    legs["band"] = [band_of(x) for x in legs["price"]]
    legs["boundary_band"] = [boundary_of(x) for x in legs["price"]]
    f_hi = fee1(legs["price"].to_numpy(float))
    f_inv = fee1(legs["inv_price"].to_numpy(float))
    legs["hi_post"] = (legs["y"] - legs["price"] - f_hi) / (legs["price"] + f_hi)
    legs["inv_post"] = (legs["inv_y"] - legs["inv_price"] - f_inv) / (legs["inv_price"] + f_inv)
    legs["is_85_90"] = (legs["price"] >= 0.85) & (legs["price"] < 0.90)
    log(f"panel rows={n_raw} dates={raw_dates} spread<=5c rows={len(df)} "
        f"target+control legs={len(legs)}")

    # ------------------------------------------------------------------
    # Attach full-game context per leg
    # ------------------------------------------------------------------
    ctx_rows = []
    for r in legs.itertuples(index=False):
        key = (r.period, r.mtype)
        if key not in ALL_MARKETS:
            continue
        info = fg_meta.get(r.game_key)
        if not info or pd.isna(info.get("open_total")) or pd.isna(info.get("open_home_spread")):
            continue
        ot = float(info["open_total"])
        sp = float(info["open_home_spread"])
        if r.mtype == "TEAMTOTAL":
            if r.team == info["home_code"]:
                fg_team = (ot - sp) / 2.0
                home_away = "home"
            elif r.team == info["away_code"]:
                fg_team = (ot + sp) / 2.0
                home_away = "away"
            else:
                continue
            if r.period == "1H":
                anchor = 0.5 * fg_team
                med_l = team_med.get((r.game_key, r.team), np.nan)
                sig_l = team_sig.get((r.game_key, r.team), np.nan)
                model = h1_team
                mu_model = float(model["a"] + model["b"] * fg_team)
                sigma_model = float(model["sigma"])
            else:
                continue
            fg_team_val = fg_team
        else:
            if r.period == "1Q":
                anchor = 0.25 * ot
                med_l = q1_med.get(r.game_key, np.nan)
                sig_l = q1_sig.get(r.game_key, np.nan)
                model = q1_game
                mu_model = float(model["a"] + model["b"] * ot)
                sigma_model = float(model["sigma"])
            elif r.period == "1H":
                anchor = 0.5 * ot
                med_l = h1_med.get(r.game_key, np.nan)
                sig_l = h1_sig.get(r.game_key, np.nan)
                model = h1_game
                mu_model = float(model["a"] + model["b"] * ot)
                sigma_model = float(model["sigma"])
            else:
                continue
            fg_team_val = np.nan
            home_away = None
        strike = float(r.strike)
        p_yes_model = float(1.0 - stats.norm.cdf((strike - mu_model) / sigma_model))
        side_model_p = p_yes_model if r.side == "YES" else (1.0 - p_yes_model)
        stair_open = strike - anchor
        stair_model = strike - mu_model
        # side-consistent "difficulty" gaps: positive = strike harder for this side
        if r.side == "YES":
            diff_gap_open = stair_open
            diff_gap_model = stair_model
            ladder_gap_side = strike - med_l if np.isfinite(med_l) else np.nan
        else:
            diff_gap_open = -stair_open
            diff_gap_model = -stair_model
            ladder_gap_side = (med_l - strike) if np.isfinite(med_l) else np.nan
        ladder_gap_sig = (ladder_gap_side / sig_l) if (np.isfinite(ladder_gap_side)
                                                     and np.isfinite(sig_l) and sig_l > 0) else np.nan
        rr = r._asdict()
        rr.update(dict(
            fg_team_total=fg_team_val,
            open_total_ctx=ot,
            open_spread_ctx=sp,
            open_anchor=anchor,
            period_implied_med=med_l,
            period_implied_sigma=sig_l,
            parity_resid=(med_l - anchor) if np.isfinite(med_l) else np.nan,
            parity_ratio=((med_l / anchor) if (np.isfinite(med_l) and anchor > 0) else np.nan),
            strike_gap_open=stair_open,
            strike_gap_model=stair_model,
            difficulty_gap_open=diff_gap_open,
            difficulty_gap_model=diff_gap_model,
            model_mu=mu_model,
            model_p_yes=p_yes_model,
            side_model_p=side_model_p,
            market_minus_model=float(r.price - side_model_p),
            model_edge_pp=float((side_model_p - r.price - fee1(r.price)) * 100.0),
            ladder_gap_side=ladder_gap_side,
            ladder_gap_sig=ladder_gap_sig,
            home_away=home_away,
        ))
        ctx_rows.append(rr)
    ctx = pd.DataFrame(ctx_rows)
    log(f"context legs={len(ctx)} of {len(legs)}; "
        f"1H_TT med finite={int(ctx[ctx.mtype=='TEAMTOTAL']['period_implied_med'].notna().sum())} "
        f"1Q_TOT med finite={int(ctx[ctx.mtype=='TOTAL']['period_implied_med'].notna().sum())}")

    ctx_diag = dict(
        event_date_min=str(ctx["et_date"].min()) if len(ctx) else None,
        event_date_max=str(ctx["et_date"].max()) if len(ctx) else None,
        context_legs=int(len(ctx)),
        total_legs=int(len(legs)),
        context_share=float(len(ctx) / max(len(legs), 1)),
        n_1h_team_medians=int(team_med_df["med"].notna().sum()) if len(team_med_df) else 0,
        n_1q_total_medians=int(q1_med_df["med"].notna().sum()) if len(q1_med_df) else 0,
        n_1h_total_medians=int(h1_med_df["med"].notna().sum()) if len(h1_med_df) else 0,
        parity_resid_mean_by_market={
            f"{p}|{m}": float(g["parity_resid"].mean())
            for (p, m), g in ctx.groupby(["period", "mtype"]) if g["parity_resid"].notna().any()
        },
        market_minus_model_mean_by_market={
            f"{p}|{m}": float(g["market_minus_model"].mean())
            for (p, m), g in ctx.groupby(["period", "mtype"])
        },
    )

    # ------------------------------------------------------------------
    # Ledger / variant machinery
    # ------------------------------------------------------------------
    ledger = []
    formal = []

    def add_variant(phase, family, variant, g, include_bh=True, reproduction=False, note=""):
        oos = g[g["fold"] != ""]
        train = g[g["et_date"] <= TRAIN_END]
        if len(oos) < 30 or oos["et_date"].nunique() < 6:
            return None
        pm = pair_metrics(oos)
        hi = pm["hi"]
        if hi is None or hi["n"] < 30:
            return None
        tm = (metrics(train["price"], train["y"], train["et_date"], train["game_key"])
              if len(train) else None)
        f_roi, f_pos_frac, f_n = fold_positives(g)
        full_m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
        inv = pm["exact_inverse"]
        rec = dict(
            phase=phase, family=family, variant=variant,
            n_oos=int(hi["n"]), dates_oos=int(hi["dates"]), games_oos=int(hi["games"]),
            mean_price=hi["mean_price"], hit=hi["hit"],
            hit_minus_price_pp=hi["hit_minus_price_pp"],
            roi_oos=hi["roi_post_fee"], t_oos=hi["date_t"], p_oos=hi["date_p"],
            game_t_oos=hi["game_t"], brier_oos=hi["brier"],
            train_n=(tm["n"] if tm else 0),
            train_roi=(tm["roi_post_fee"] if tm else None),
            train_t=(tm["date_t"] if tm else None),
            fold_rois=json.dumps(f_roi), fold_pos_frac=f_pos_frac, fold_n=f_n,
            full_n=(full_m["n"] if full_m else 0),
            full_roi=(full_m["roi_post_fee"] if full_m else None),
            full_t=(full_m["date_t"] if full_m else None),
            inv_n=(inv["n"] if inv else 0),
            inv_roi=(inv["roi_post_fee"] if inv else None),
            inv_t=(inv["date_t"] if inv else None),
            inv_hit=(inv["hit"] if inv else None),
            inv_mean_price=(inv["mean_price"] if inv else None),
            paired_roi_diff=pm["paired_roi_diff"],
            paired_date_t=pm["paired_date_t"],
            paired_date_p=pm["paired_date_p"],
            in_primary_bh=bool(include_bh),
            reproduction=bool(reproduction),
            note=note,
        )
        if include_bh:
            formal.append(rec)
        ledger.append(rec)
        return rec

    # ------------------------------------------------------------------
    # Baseline/reproduction: band cells + coarse 85-90 + boundary near-miss
    # ------------------------------------------------------------------
    n_base = 0
    n_bound = 0
    for (period, mtype), gg in legs.groupby(["period", "mtype"]):
        if (period, mtype) not in ALL_MARKETS:
            continue
        is_control = (period, mtype) in CONTROL_MARKETS
        mk = f"NBA|{period}|{mtype}"
        if not is_control:
            for band, gb in gg[gg["band"].notna()].groupby("band"):
                for side, gs in gb.groupby("side"):
                    key = f"{mk}|{band}|{side}"
                    rec = add_variant(
                        "A_band_cell_repro", "band_cell_repro", key, gs,
                        include_bh=False, reproduction=True,
                        note=f"reproduction real-ask band cell {band} side={side}"
                             + (" [1H TOTAL control]" if is_control else ""),
                    )
                    if rec:
                        n_base += 1
            for side, gs in gg[gg["is_85_90"]].groupby("side"):
                key = f"{mk}|85-90|{side}"
                note = ("MA-01 reproduction NBA 1H TEAMTOTAL 85-90 YES"
                        if (period == "1H" and mtype == "TEAMTOTAL" and side == "YES")
                        else f"primary 85-90c coarse cell side={side}")
                rec = add_variant("A_band_cell_repro", "band_cell_repro", key, gs,
                                  include_bh=False, reproduction=True, note=note)
                if rec:
                    n_base += 1
        else:
            # control: coarse 85-90 + band cells
            for band, gb in gg[gg["band"].notna()].groupby("band"):
                for side, gs in gb.groupby("side"):
                    key = f"{mk}|{band}|{side}"
                    rec = add_variant(
                        "A_band_cell_repro", "band_cell_repro", key, gs,
                        include_bh=False, reproduction=True,
                        note=f"reproduction real-ask band cell {band} side={side} [1H TOTAL control]",
                    )
                    if rec:
                        n_base += 1
            for side, gs in gg[gg["is_85_90"]].groupby("side"):
                key = f"{mk}|85-90|{side}"
                rec = add_variant("A_band_cell_repro", "band_cell_repro", key, gs,
                                  include_bh=False, reproduction=True,
                                  note=f"primary 85-90c coarse cell side={side} [1H TOTAL control]")
                if rec:
                    n_base += 1
        # boundary near-miss 82-85 / 90-92 both sides (all markets)
        for bnd, gb in gg[gg["boundary_band"].notna()].groupby("boundary_band"):
            for side, gs in gb.groupby("side"):
                key = f"{mk}|{bnd}|{side}|nearmiss_boundary"
                rec = add_variant(
                    "A_nearmiss_boundary", "boundary_nearmiss_repro", key, gs,
                    include_bh=False, reproduction=True,
                    note=f"boundary near-miss band {bnd} side={side} exact-inverse checked"
                         + (" [1H TOTAL control]" if is_control else ""),
                )
                if rec:
                    n_bound += 1
    log(f"baseline band cells={n_base} boundary near-miss={n_bound}")

    # ------------------------------------------------------------------
    # New predeclared formal variants (85-90c, NBA 1H TEAMTOTAL + 1Q TOTAL)
    # ------------------------------------------------------------------
    nC = {"C1_strike_gap_open": 0, "C2_market_vs_model": 0,
          "C3_home_away": 0, "C4_ladder_distance": 0}
    split_diag = {}
    ctx_mk = pd.MultiIndex.from_arrays([ctx["period"], ctx["mtype"]])
    ctx["is_target"] = ctx_mk.isin(TARGETS)
    prim_ctx = ctx[ctx["is_85_90"] & ctx["is_target"]].copy()

    def train_median_split(gg, col):
        tr = gg[(gg["et_date"] <= TRAIN_END) & gg[col].notna()]
        if len(tr) < 10:
            return None
        return float(tr[col].median()), int(len(tr))

    for (period, mtype), gg in prim_ctx.groupby(["period", "mtype"]):
        mk = f"NBA|{period}|{mtype}"
        # C1: strike gap vs naive full-game anchor
        for side, gs in gg.groupby("side"):
            tv = train_median_split(gs, "difficulty_gap_open")
            if tv is None:
                continue
            thr, trn = tv
            split_diag[f"C1|{period}|{mtype}|{side}"] = dict(train_thr=thr, train_n=trn)
            for lab, mask in [("deep", gs["difficulty_gap_open"] >= thr),
                              ("shallow", gs["difficulty_gap_open"] < thr)]:
                g2 = gs[mask & gs["difficulty_gap_open"].notna()]
                key = f"{mk}|85-90|{side}|gap_{lab}"
                rec = add_variant(
                    "C1_strike_gap_open", "strike_gap_open", key, g2,
                    include_bh=True, note=f"strike vs naive full-game anchor {lab} threshold={thr:.2f}",
                )
                if rec:
                    nC["C1_strike_gap_open"] += 1
        # C2: market price vs historical full-game model fair probability
        for side, gs in gg.groupby("side"):
            tv = train_median_split(gs, "market_minus_model")
            if tv is None:
                continue
            thr, trn = tv
            split_diag[f"C2|{period}|{mtype}|{side}"] = dict(train_thr=thr, train_n=trn)
            for lab, mask in [("rich", gs["market_minus_model"] >= thr),
                              ("cheap", gs["market_minus_model"] < thr)]:
                g2 = gs[mask & gs["market_minus_model"].notna()]
                key = f"{mk}|85-90|{side}|mkt_{lab}_vs_model"
                rec = add_variant(
                    "C2_market_vs_model", "market_vs_model", key, g2,
                    include_bh=True, note=f"real ask minus pre-2026-27 full-game model p {lab} threshold={thr:.3f}",
                )
                if rec:
                    nC["C2_market_vs_model"] += 1
        # C3: home vs away (1H TEAMTOTAL only)
        if mtype == "TEAMTOTAL":
            for side, gs in gg.groupby("side"):
                for lab in ["home", "away"]:
                    g2 = gs[gs["home_away"] == lab]
                    key = f"{mk}|85-90|{side}|team_{lab}"
                    rec = add_variant(
                        "C3_home_away", "home_away", key, g2,
                        include_bh=True, note=f"team role {lab} (opening-line home/away)",
                    )
                    if rec:
                        nC["C3_home_away"] += 1
        # C4: strike distance from same-game Kalshi ladder median (side-consistent)
        for side, gs in gg.groupby("side"):
            tv = train_median_split(gs, "ladder_gap_side")
            if tv is None:
                continue
            thr, trn = tv
            split_diag[f"C4|{period}|{mtype}|{side}"] = dict(train_thr=thr, train_n=trn)
            for lab, mask in [("far", gs["ladder_gap_side"] >= thr),
                              ("near", gs["ladder_gap_side"] < thr)]:
                g2 = gs[mask & gs["ladder_gap_side"].notna()]
                key = f"{mk}|85-90|{side}|ladder_{lab}_med"
                rec = add_variant(
                    "C4_ladder_distance", "ladder_distance", key, g2,
                    include_bh=True, note=f"strike distance from Kalshi ladder median {lab} threshold={thr:.2f}",
                )
                if rec:
                    nC["C4_ladder_distance"] += 1
    log(f"new formal variants={dict(nC)} total={len(formal)}")

    # ------------------------------------------------------------------
    # BH primary over new formal variants
    # ------------------------------------------------------------------
    q = bh([r["p_oos"] for r in formal])
    for r, qq in zip(formal, q):
        r["bh_q"] = float(qq)
        r["certified_winner"] = bool(
            qq <= 0.05 and r["t_oos"] >= 3.0 and r["n_oos"] >= 50
            and r["dates_oos"] >= 10 and r["roi_oos"] > 0
            and (r["fold_pos_frac"] or 0) >= 2 / 3 - 1e-9
            and (r["train_roi"] or -1) > 0
        )
    bh_hits = int(sum(1 for r in formal if r["bh_q"] <= 0.05))
    winners = int(sum(1 for r in formal if r["certified_winner"]))
    formal_sorted = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)
    top_oos = formal_sorted[:12]
    top_t = sorted(formal, key=lambda r: r["t_oos"], reverse=True)[:10]

    # ------------------------------------------------------------------
    # Strict walk-forward train-only top-8 boundary near-miss selector
    # ------------------------------------------------------------------
    selector_rows = []
    bound_cells = {}
    for (period, mtype, bnd, side), g in legs[legs["boundary_band"].notna()].groupby(
            ["period", "mtype", "boundary_band", "side"]):
        if (period, mtype) not in TARGETS:
            continue
        key = f"NBA|{period}|{mtype}|{bnd}|{side}"
        if len(g[g["fold"] != ""]) >= 30 and g[g["fold"] != ""]["et_date"].nunique() >= 6:
            bound_cells[key] = g
    for fid, tr_end, ts, te in FOLDS:
        ranked = []
        for key, g in bound_cells.items():
            tr = g[g["et_date"] <= tr_end]
            if len(tr) < 20:
                continue
            m = metrics(tr["price"], tr["y"], tr["et_date"], tr["game_key"])
            if m:
                ranked.append((key, m["roi_post_fee"]))
        ranked.sort(key=lambda x: x[1], reverse=True)
        sel = [k for k, _ in ranked[:8]]
        sub = pd.concat([bound_cells[k] for k in sel]) if sel else pd.DataFrame()
        sub = sub[(sub["et_date"] >= ts) & (sub["et_date"] <= te)] if len(sub) else sub
        if len(sub) == 0:
            continue
        pm = pair_metrics(sub)
        hi = pm["hi"]
        inv = pm["exact_inverse"]
        row = dict(
            phase="W_selector", family="boundary_nearmiss_selector",
            variant=f"top8_boundary_{fid}",
            n_oos=int(hi["n"]), dates_oos=int(hi["dates"]), games_oos=int(hi["games"]),
            mean_price=hi["mean_price"], hit=hi["hit"],
            hit_minus_price_pp=hi["hit_minus_price_pp"],
            roi_oos=hi["roi_post_fee"], t_oos=hi["date_t"], p_oos=hi["date_p"],
            game_t_oos=hi["game_t"], brier_oos=hi["brier"],
            train_n=int(len(sel)), train_roi=None, train_t=None,
            fold_rois=json.dumps({fid: hi["roi_post_fee"]}),
            fold_pos_frac=(1.0 if hi["roi_post_fee"] > 0 else 0.0), fold_n=1,
            full_n=None, full_roi=None, full_t=None,
            inv_n=int(inv["n"]) if inv else 0,
            inv_roi=(inv["roi_post_fee"] if inv else None),
            inv_t=(inv["date_t"] if inv else None),
            inv_hit=(inv["hit"] if inv else None),
            inv_mean_price=(inv["mean_price"] if inv else None),
            paired_roi_diff=pm["paired_roi_diff"],
            paired_date_t=pm["paired_date_t"],
            paired_date_p=pm["paired_date_p"],
            in_primary_bh=False, reproduction=True,
            bh_q=None, certified_winner=False, bh_q_conservative_all=None,
            note=f"walk-forward train-only top-8 boundary near-miss cells: {sel}",
        )
        selector_rows.append(row)
        ledger.append(row)
    log(f"selector folds={len(selector_rows)}")

    # conservative sensitivity BH over ALL ledger rows with an OOS p-value
    all_p = [r.get("p_oos") for r in ledger if r.get("p_oos") is not None]
    if all_p:
        qc = bh(all_p)
        qi = 0
        for r in ledger:
            if r.get("p_oos") is not None:
                r["bh_q_conservative_all"] = float(qc[qi])
                qi += 1
            else:
                r["bh_q_conservative_all"] = None
    for r in ledger:
        r.setdefault("bh_q", None)
        r.setdefault("certified_winner", False)
        r.setdefault("bh_q_conservative_all", None)
    bh_all_hits = int(sum(1 for r in ledger if (r.get("bh_q_conservative_all") or 1.0) <= 0.05))

    # ------------------------------------------------------------------
    # Calibration table (OOS pooled target legs by market/band/side)
    # ------------------------------------------------------------------
    calib = []
    oos_tgt = ctx[(ctx["fold"] != "") & ctx["is_target"]].copy()
    for (period, mtype, band, side), g in oos_tgt.groupby(["period", "mtype", "band", "side"]):
        m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
        if m:
            calib.append(dict(
                period=period, mtype=mtype, side=side, band=band,
                n=m["n"], mean_price=m["mean_price"], hit=m["hit"],
                hit_minus_price_pp=m["hit_minus_price_pp"],
                roi_post_fee=m["roi_post_fee"], brier=m["brier"],
            ))

    # Logistic calibration diagnostic (train<=11-30, OOS folds)
    calib_model = {}
    try:
        tr_all = ctx[(ctx["et_date"] <= TRAIN_END) & ctx["is_target"] & ctx["band"].notna()].copy()
        cc_all = oos_tgt[oos_tgt["band"].notna()].copy()
        extra_specs = {
            "price_only": [],
            "price_plus_parity": ["parity_resid"],
            "price_plus_model": ["market_minus_model"],
            "price_plus_ladder": ["ladder_gap_side"],
        }
        for tag, need in extra_specs.items():
            tr = tr_all.dropna(subset=need) if need else tr_all
            cc = cc_all.dropna(subset=need) if need else cc_all
            if len(tr) < 200 or len(cc) < 200:
                calib_model[tag] = dict(n_train=int(len(tr)), n_oos=int(len(cc)),
                                        skipped="insufficient_rows")
                continue
            lp_tr = np.log(tr["price"] / (1 - tr["price"]))
            lp_cc = np.log(cc["price"] / (1 - cc["price"]))
            mu_p, sd_p = float(lp_tr.mean()), float(lp_tr.std(ddof=1)) or 1.0
            Xtr = [np.ones(len(tr)), ((lp_tr - mu_p) / sd_p).to_numpy(float)]
            Xte = [np.ones(len(cc)), ((lp_cc - mu_p) / sd_p).to_numpy(float)]
            for col in need:
                v_tr = tr[col].to_numpy(float)
                v_cc = cc[col].to_numpy(float)
                mu, sd = float(v_tr.mean()), float(v_tr.std(ddof=1)) or 1.0
                Xtr.append((v_tr - mu) / sd)
                Xte.append((v_cc - mu) / sd)
            Xtr = np.column_stack(Xtr)
            Xte = np.column_stack(Xte)
            b, cov = logistic_fit(Xtr, tr["y"])
            p = 1.0 / (1.0 + np.exp(-np.clip(Xte @ b, -30, 30)))
            brier = float(np.mean((p - cc["y"].to_numpy(float)) ** 2))
            trp = 1.0 / (1.0 + np.exp(-np.clip(Xtr @ b, -30, 30)))
            out = dict(
                n_train=int(len(tr)), n_oos=int(len(cc)),
                coeffs=[float(v) for v in b],
                se=[float(math.sqrt(max(cov[i, i], 0))) for i in range(len(b))],
                train_brier=float(np.mean((trp - tr["y"].to_numpy(float)) ** 2)),
                oos_brier=brier,
                oos_brier_vs_market=float(
                    brier - np.mean((cc["price"].to_numpy(float) - cc["y"].to_numpy(float)) ** 2)
                ),
            )
            if need:
                z = b[-1] / (math.sqrt(max(cov[-1, -1], 1e-12)))
                out["extra_coef_z"] = float(z)
                out["extra_coef_p"] = float(2 * stats.norm.sf(abs(z)))
            calib_model[tag] = out
    except Exception as e:
        calib_model = dict(error=str(e))
    log(f"calibration_model={calib_model}")

    # Near-miss & inverse summary from baseline reproduction ledger rows
    nm_rows = [r for r in ledger if r["family"] in ("band_cell_repro", "boundary_nearmiss_repro")
               and r["variant"].startswith("NBA|") and "1H|TOTAL" not in r["variant"]]
    # primary near-miss = bands 70-75,75-80,80-85,90-93,93-95,82-85,90-92 (exclude control & 85-90)
    def is_nm(r):
        if r["family"] == "boundary_nearmiss_repro":
            return True
        parts = r["variant"].split("|")
        return len(parts) >= 4 and parts[3] in NEARMISS_BANDS
    nm = [r for r in nm_rows if is_nm(r)]
    near_inv = dict(
        n_cells=len(nm),
        mean_roi_oos=float(np.mean([r["roi_oos"] for r in nm])) if nm else None,
        pos_cells=int(sum(1 for r in nm if r["roi_oos"] > 0)),
        mean_inv_roi_oos=float(np.mean([r["inv_roi"] for r in nm
                                        if r["inv_roi"] is not None])) if nm else None,
        cells=[dict(variant=r["variant"], n_oos=r["n_oos"], dates_oos=r["dates_oos"],
                    mean_price=r["mean_price"], hit=r["hit"],
                    hit_minus_price_pp=r["hit_minus_price_pp"],
                    roi_oos=r["roi_oos"], t_oos=r["t_oos"], p_oos=r["p_oos"],
                    inv_n=r["inv_n"], inv_roi=r["inv_roi"], inv_t=r["inv_t"],
                    inv_hit=r["inv_hit"], inv_mean_price=r["inv_mean_price"],
                    paired_roi_diff=r["paired_roi_diff"])
               for r in sorted(nm, key=lambda r: r["variant"])],
    )

    # Primary 85-90 cells table
    prim_cells = [r for r in ledger if r["variant"].endswith("85-90|YES") or r["variant"].endswith("85-90|NO")]
    prim_cells = [r for r in prim_cells if r["phase"] == "A_band_cell_repro"]
    primary_repro = dict(
        cells=[dict(variant=r["variant"], n_oos=r["n_oos"], dates_oos=r["dates_oos"],
                    mean_price=r["mean_price"], hit=r["hit"],
                    hit_minus_price_pp=r["hit_minus_price_pp"],
                    roi_oos=r["roi_oos"], t_oos=r["t_oos"], p_oos=r["p_oos"],
                    fold_rois=r["fold_rois"], fold_pos_frac=r["fold_pos_frac"],
                    inv_n=r["inv_n"], inv_roi=r["inv_roi"], inv_hit=r["inv_hit"],
                    inv_mean_price=r["inv_mean_price"],
                    paired_roi_diff=r["paired_roi_diff"], paired_date_t=r["paired_date_t"],
                    paired_date_p=r["paired_date_p"], note=r["note"])
               for r in sorted(prim_cells, key=lambda r: r["variant"])],
    )

    # Decide verdict
    if winners > 0:
        verdict = dict(edge=True, deployable_fix=True,
                       headline="CERTIFIED OOS EDGE CANDIDATE (research only; forward-shadow required)")
    elif bh_hits > 0:
        verdict = dict(edge=False, deployable_fix=False,
                       headline="NO DEPLOYABLE EDGE (BH hits fragile/un-certified; WATCH only)")
    else:
        verdict = dict(edge=False, deployable_fix=False,
                       headline="NO DEPLOYABLE EDGE (WATCH only)")

    results = dict(
        study=STUDY,
        title="1Q/1H team total mispricing (NBA) at 85-90c vs full-game lines",
        generated_utc=datetime.now(timezone.utc).isoformat(),
        verdict=verdict,
        data=dict(
            panel_rows=n_raw, panel_et_dates=raw_dates,
            panel_date_min=str(data_all["et_date"].min()),
            panel_date_max=str(data_all["et_date"].max()),
            nov_excluded_rows_raw=nov_rows,
            nov_excluded_rows_after=nov_after,
            spread_le_5c_rows=int(len(df)),
            family_inventory_nba_period=raw_fam_all,
            n_1q_team_total_rows=fam_1q_tt,
            one_q_team_total_note=(
                "Frozen Kalshi period panel has KXNBA1HTEAMTOTAL but no KXNBA1QTEAMTOTAL family "
                f"(rows={fam_1q_tt}); 1Q is tested via KXNBA1QTOTAL as early-period proxy with "
                "an explicit data-gap note, not a silent substitution."),
            targets=[f"{p}|{m}" for p, m in TARGETS],
            control_markets=[f"{p}|{m}" for p, m in CONTROL_MARKETS],
            full_game_join=join_diag,
            consensus_source="research/freebuff_runs/matchup_rating_work/consensus_games.parquet",
            historical_model_source="fbqfs2026122818410030_work/hist_model_cache.json "
                                    "(fitted on seasons <= 2025-26 only)",
        ),
        guardrails=dict(
            protected_db_opened=False,
            synthetic_ask_used=False,
            translated_main_fair_used=False,
            maker_priced_roi_or_edge_claim=False,
            maker_fill_simulator_required=False,
            maker_fill_note=("All ROI/EDGE metrics in this study use real Kalshi asks/bids and the "
                             "exact taker fee; no maker-priced ROI/EDGE claim is made, so no "
                             "maker adverse-selection simulation is claimed."),
            fee_rule="exact Kalshi taker fee ceil(0.07*p*(1-p)*100)/100 per contract",
            roi_definition="sum(y - real_ask - fee) / sum(real_ask + fee) over legs",
            et_slate_date_rule="tip_ts UTC -> America/New_York date (slate_date), no raw UTC slicing",
            et_tip_vs_loader_date_match_share=date_match_share,
            max_date=MAX_DATE,
            nov_excluded_dates=sorted(NOV_EXCL),
            all_quote_ts_lt_tip_ts=bool((df["quote_ts"] < df["tip_ts"]).all()),
            all_bid_le_ask=bool((df["bid"] <= df["ask"]).all()),
            spread_filter="bid-ask <= 5c",
            context_lines="opening consensus lines only (no closing lines)",
            thresholds_train_only="<= 2026-11-30",
            folds=[dict(fold=f, train_end=te, test_start=ts, test_end=tee)
                   for f, te, ts, tee in FOLDS],
            historical_fit_max_date="<= 2025-26 (2026-04-12)",
            primary_bh_family="all new C1-C4 formal variants, OOS ET-date-cluster p-values",
            certification_rule=("BH q<=0.05, OOS date-t>=3, n>=50, dates>=10, OOS ROI>0, "
                                ">=2/3 positive folds, positive train ROI"),
            conservative_bh_note="bh_q_conservative_all applies BH over all ledger rows with OOS p-values",
        ),
        context_diag=ctx_diag,
        split_thresholds=split_diag,
        new_variant_counts=nC,
        n_formal_new_variants=len(formal),
        bh_q_le_005=bh_hits,
        bh_q_le_005_conservative_all=bh_all_hits,
        certified_winners=winners,
        calibration_model=calib_model,
        calibration_oos=calib,
        primary_85_90_reproduction=primary_repro,
        near_miss_and_inverse=near_inv,
        selector_folds=selector_rows,
        top_new_oos=[
            dict(variant=r["variant"], family=r["family"], n_oos=r["n_oos"],
                 dates_oos=r["dates_oos"], mean_price=r["mean_price"], hit=r["hit"],
                 hit_minus_price_pp=r["hit_minus_price_pp"], roi_oos=r["roi_oos"],
                 t_oos=r["t_oos"], p_oos=r["p_oos"], bh_q=r["bh_q"],
                 fold_rois=r["fold_rois"], fold_pos_frac=r["fold_pos_frac"],
                 train_roi=r["train_roi"], inv_roi=r["inv_roi"],
                 inv_hit=r["inv_hit"], note=r["note"])
            for r in top_oos
        ],
        top_new_t=[
            dict(variant=r["variant"], n_oos=r["n_oos"], roi_oos=r["roi_oos"],
                 t_oos=r["t_oos"], p_oos=r["p_oos"], bh_q=r["bh_q"],
                 inv_roi=r["inv_roi"], note=r["note"])
            for r in top_t
        ],
        ledger_rows=ledger,
    )
    (OUT_DIR / "result.json").write_text(json.dumps(sanitize(results), indent=1))
    if ledger:
        cols = ["phase", "family", "variant", "n_oos", "dates_oos", "games_oos",
                "mean_price", "hit", "hit_minus_price_pp", "roi_oos", "t_oos", "p_oos",
                "game_t_oos", "brier_oos", "train_n", "train_roi", "train_t",
                "fold_rois", "fold_pos_frac", "fold_n", "full_n", "full_roi", "full_t",
                "inv_n", "inv_roi", "inv_t", "inv_hit", "inv_mean_price",
                "paired_roi_diff", "paired_date_t", "paired_date_p",
                "in_primary_bh", "reproduction", "bh_q", "certified_winner",
                "bh_q_conservative_all", "note"]
        pd.DataFrame([{c: r.get(c) for c in cols} for r in ledger]).to_csv(
            OUT_DIR / "multiple_testing_ledger.csv", index=False)

    lines = []
    lines.append(f"# {STUDY} Agent37 result summary")
    lines.append(f"Formal new variants: {len(formal)} | BH q<=0.05: {bh_hits} | "
                 f"conservative-all BH hits: {bh_all_hits} | certified winners: {winners}")
    lines.append(f"Counts: {nC}")
    lines.append("")
    lines.append("## Primary 85-90c reproduction")
    lines.append("| variant | n | dates | mean ask | hit | gap pp | ROI | t | inv ROI | inv hit |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in primary_repro["cells"]:
        lines.append(
            f"| {c['variant']} | {c['n_oos']} | {c['dates_oos']} | {c['mean_price']:.3f} | "
            f"{c['hit']:.4f} | {c['hit_minus_price_pp']:+.2f} | {c['roi_oos']*100:+.2f}% | "
            f"{c['t_oos']:+.2f} | {(c['inv_roi']*100 if c['inv_roi'] is not None else float('nan')):+.2f}% | "
            f"{(c['inv_hit'] if c['inv_hit'] is not None else float('nan')):.4f} |"
        )
    lines.append("")
    lines.append("## Top new OOS variants")
    lines.append("| family | variant | n | dates | mean ask | hit | gap pp | ROI | t | q | inv ROI |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in top_oos:
        lines.append(
            f"| {r['family']} | {r['variant']} | {r['n_oos']} | {r['dates_oos']} | "
            f"{r['mean_price']:.3f} | {r['hit']:.4f} | {r['hit_minus_price_pp']:+.2f} | "
            f"{r['roi_oos']*100:+.2f}% | {r['t_oos']:+.2f} | {r['bh_q']:.3g} | "
            f"{(r['inv_roi']*100 if r['inv_roi'] is not None else float('nan')):+.2f}% |"
        )
    lines.append("")
    lines.append("## Calibration OOS")
    lines.append("| period | mtype | side | band | n | mean price | hit | gap pp | ROI | brier |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|")
    for c in calib:
        lines.append(
            f"| {c['period']} | {c['mtype']} | {c['side']} | {c['band']} | {c['n']} | "
            f"{c['mean_price']:.3f} | {c['hit']:.4f} | {c['hit_minus_price_pp']:+.2f} | "
            f"{c['roi_post_fee']*100:+.2f}% | {c['brier']:.4f} |"
        )
    (OUT_DIR / "summary.md").write_text("\n".join(lines) + "\n")
    log(f"DONE {verdict['headline']} formal={len(formal)} bh_hits={bh_hits} winners={winners}")
    for r in top_oos[:8]:
        log(f"  {r['variant']} n={r['n_oos']} roi={r['roi_oos']*100:+.2f}% "
            f"t={r['t_oos']:+.2f} q={r['bh_q']:.3g} "
            f"inv={r['inv_roi']*100:+.2f}%")


if __name__ == "__main__":
    main()
