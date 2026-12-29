#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0019 — walk-forward / static variant battery.

Research only. Reads the entry panel built by build_panel.py, evaluates every
planned variant once, BH/Holm-adjusts across the whole battery, and writes
  - research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger.csv  (new file)
  - work/variant_results.json, work/calibration.csv, work/coverage_gate.json

Metric conventions copied verbatim from
research/freebuff_runs/fbq840_strat_w4_leg_level_bleed_attribution.py:
  fee(p)   = ceil(0.07*p*(1-p)*100 - 1e-12)/100
  leg roi  = (hit - ask - fee)/ask
  cluster_t by slate_date and by game_key (cluster-robust t)
  cluster_boot_ci B=1500 by slate_date
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
WORK = FR / "fbq_fs_20261228_1733_0019_work"
PANEL = WORK / "entry_panel.parquet"
LEDGER = FR / "FBQ-FS-20261228-1733-0019_variant_ledger.csv"

STUDY = "FBQ-FS-20261228-1733-0019"
FAMILY = "game_lines_spread_total"
SEED = 20261228
LATE_CUT = "2026-12-13"          # matches fbq840 TEST_START
MIN_PRIOR_DATES = 6
MIN_PRIOR_ROWS = 200
CELL_MIN_N = 40
CELL_MIN_DATES = 4


# ---------------------------------------------------------------- conventions
def fee_combo(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(0.07 * a * (1 - a) * 100 - 1e-12) / 100.0


def cluster_t(x, groups):
    x = np.asarray(x, float)
    g = np.asarray(groups)
    n = len(x)
    if n < 2:
        return np.nan, 0
    m = x.mean()
    d = pd.DataFrame({"x": x, "g": g})
    S = d.groupby("g")["x"].agg(["sum", "count"])
    G = len(S)
    if G < 2:
        return np.nan, G
    T = S["sum"] - S["count"] * m
    var = (G / (G - 1)) * float((T ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var, 1e-18))
    return float(m / se if se > 0 else np.nan), G


def p_from_t(t, nclust):
    if t is None or not np.isfinite(t) or nclust is None or nclust < 2:
        return None
    return float(2 * stats.t.sf(abs(t), df=max(nclust - 1, 1)))


def cluster_boot_ci(vals, dates, B=1500, seed=SEED):
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return [None, None]
    df = pd.DataFrame({"v": vals, "g": np.asarray(dates).astype(str)})
    S = df.groupby("g")["v"].agg(["sum", "count"])
    sums = S["sum"].to_numpy(float)
    cnts = S["count"].to_numpy(float)
    G = len(S)
    if G < 2:
        return [None, None]
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    stats_b = sums[idx].sum(1) / cnts[idx].sum(1)
    lo, hi = np.percentile(stats_b, [2.5, 97.5])
    return [float(lo), float(hi)]


def leg_metrics(g, date_col="sd"):
    if g is None or len(g) == 0:
        return dict(n=0, games=0, dates=0, ask=None, hit=None, overpricing=None,
                    fee=None, loss_per_contract=None, roi=None,
                    cluster_t_date=None, cluster_t_game=None,
                    roi_boot95_date=[None, None], p_value=None)
    ask = g["ask"].to_numpy(float)
    hit = g["hit"].to_numpy(float)
    fee = g["fee"].to_numpy(float)
    over = ask - hit
    loss = over + fee
    roi = (hit - ask - fee) / ask
    t_d, G_d = cluster_t(roi, g[date_col].astype(str).to_numpy())
    t_g, G_g = cluster_t(roi, g["game_key"].astype(str).to_numpy())
    return dict(
        n=int(len(g)), games=int(g["game_key"].nunique()),
        dates=int(g[date_col].nunique()),
        ask=float(ask.mean()), hit=float(hit.mean()),
        overpricing=float(over.mean()), fee=float(fee.mean()),
        loss_per_contract=float(loss.mean()),
        roi=float(roi.mean()),
        cluster_t_date=float(t_d) if t_d == t_d else None,
        cluster_t_game=float(t_g) if t_g == t_g else None,
        roi_boot95_date=cluster_boot_ci(roi, g[date_col].astype(str).to_numpy()),
        p_value=p_from_t(t_d, G_d),
    )


# ---------------------------------------------------------------- side helpers
def apply_side(df, side):
    """Return a copy with ask/hit/fee for the traded side (yes or no)."""
    out = df.copy()
    if side == "yes":
        out["ask"] = pd.to_numeric(out["yes_ask"], errors="coerce")
        out["hit"] = pd.to_numeric(out["y"], errors="coerce")
    else:
        out["ask"] = pd.to_numeric(out["no_ask"], errors="coerce")
        out["hit"] = 1.0 - pd.to_numeric(out["y"], errors="coerce")
    out["fee"] = fee_combo(out["ask"].to_numpy(float))
    out["side"] = side
    return out


def roi_col(df, side):
    a = (pd.to_numeric(df["yes_ask"], errors="coerce") if side == "yes"
         else pd.to_numeric(df["no_ask"], errors="coerce"))
    h = (pd.to_numeric(df["y"], errors="coerce") if side == "yes"
         else 1.0 - pd.to_numeric(df["y"], errors="coerce"))
    f = fee_combo(a.to_numpy(float))
    return pd.Series((h - a - f) / a, index=df.index)


# ---------------------------------------------------------------- BH / Holm
def adjust(pvals):
    n = len(pvals)
    q = [None] * n
    h = [None] * n
    idx = [i for i, p in enumerate(pvals) if p is not None and np.isfinite(p)]
    if not idx:
        return q, h
    order = sorted(idx, key=lambda i: pvals[i])
    m = len(order)
    prev = 1.0
    for k in range(m - 1, -1, -1):
        i = order[k]
        val = min(prev, pvals[i] * m / (k + 1))
        q[i] = float(min(val, 1.0))
        prev = q[i]
    # Holm
    prev = 1.0
    for k in range(m - 1, -1, -1):
        i = order[k]
        val = min(prev, pvals[i] * (m - k))
        h[i] = float(min(val, 1.0))
        prev = h[i]
    return q, h


# ---------------------------------------------------------------- WF engines
def wf_mask_rule(df, mask_fn, side, gate="roi"):
    dates = sorted(df["sd"].unique())
    picked = []
    for i, d in enumerate(dates):
        prior = df[df["sd"] < d]
        if i < MIN_PRIOR_DATES or len(prior) < MIN_PRIOR_ROWS:
            continue
        psel = prior[mask_fn(prior) & prior["y"].notna()]
        if gate == "roi":
            if len(psel) < 30:
                continue
            if not (roi_col(psel, side).mean() > 0):
                continue
        cur = df[df["sd"] == d]
        csel = cur[mask_fn(cur) & cur["y"].notna()]
        if len(csel):
            picked.append(csel)
    if not picked:
        return df.iloc[0:0].copy()
    return pd.concat(picked, ignore_index=True)


def wf_cell_rule(df, side, min_n=CELL_MIN_N, min_dates=CELL_MIN_DATES):
    cell = ["market_type", "bucket", "ask_band"]
    df = df[df["y"].notna()]
    dates = sorted(df["sd"].unique())
    picked = []
    for i, d in enumerate(dates):
        prior = df[df["sd"] < d]
        if i < MIN_PRIOR_DATES or len(prior) < MIN_PRIOR_ROWS:
            continue
        p = prior.copy()
        p["_roi"] = roi_col(p, side)
        st = p.groupby(cell).agg(n=("_roi", "size"), dates=("sd", "nunique"),
                                 roi=("_roi", "mean"))
        good = st[(st["n"] >= min_n) & (st["dates"] >= min_dates) &
                  (st["roi"] > 0)].index
        if len(good) == 0:
            continue
        cur = df[df["sd"] == d]
        key = pd.MultiIndex.from_frame(cur[cell])
        csel = cur[key.isin(good)]
        if len(csel):
            picked.append(csel)
    if not picked:
        return df.iloc[0:0].copy()
    return pd.concat(picked, ignore_index=True)


# ---------------------------------------------------------------- pairs
def build_notclose_pairs(df):
    """Two-leg 'game is not close' pair: each team's tightest spread rung.

    Kalshi spread rungs are unsigned 'team wins by over L' for BOTH teams, so
    YES(A over L) and YES(B over M) are disjoint (L,M>0) but do NOT cover the
    middle band -- this is a real two-leg bet, not a riskless arb.  The arb scan
    below is what proves no riskless pair exists.
    """
    sp = df[(df["market_type"] == "spread") & df["y"].notna() &
            df["line_num"].notna()].copy()
    sp["ln"] = pd.to_numeric(sp["line_num"], errors="coerce")
    rows = []
    for gk, g in sp.groupby("game_key"):
        best = g.groupby("team", sort=False).apply(
            lambda x: x.loc[x["ln"].idxmin()], include_groups=False)
        if len(best) != 2:
            continue
        a, b = best.iloc[0], best.iloc[1]
        a1, a2 = float(a["yes_ask"]), float(b["yes_ask"])
        rows.append(dict(
            game_key=gk, sd=a["sd"], sport=a["sport"],
            ticker=f"{a['ticker']}+{b['ticker']}",
            ask=a1 + a2, hit=float(a["y"]) + float(b["y"]),
            fee=float(fee_combo(a1) + fee_combo(a2)),
            line=float(a["ln"]) + float(b["ln"])))
    return pd.DataFrame(rows)


def arb_scan(df):
    """Count riskless candidate pairs (expected 0).

    (i) same-rung YES+NO: cost = yes_ask + no_ask = yes_ask + 1 - yes_bid >= 1
        by construction, so never below 1 + fees.
    (ii) cross-team: Kalshi rungs are unsigned for both teams, so the two events
        are disjoint but leave the middle band uncovered -> not complementary.
    """
    d = df[df["y"].notna()]
    ya = pd.to_numeric(d["yes_ask"], errors="coerce")
    na = pd.to_numeric(d["no_ask"], errors="coerce")
    cost = ya + na + fee_combo(ya.to_numpy(float)) + fee_combo(na.to_numpy(float))
    same = d[cost < 1.0]
    cross = 0
    for gk, g in d[d["market_type"] == "spread"].groupby("game_key"):
        g = g.assign(ln=pd.to_numeric(g["line_num"], errors="coerce"))
        for _, a in g.iterrows():
            m = g[(np.isclose(g["ln"], -float(a["ln"]))) &
                  (g["team"].astype(str) != str(a["team"]))]
            if len(m):
                cross += 1
    # moneyline YES(A) + YES(B) ARE complementary (no ties in these sports)
    ml_arb, ml_min = 0, None
    for gk, g in d[d["market_type"] == "moneyline"].groupby("game_key"):
        if len(g) != 2:
            continue
        a1 = pd.to_numeric(g["yes_ask"], errors="coerce").to_numpy(float)
        if not np.all(np.isfinite(a1)):
            continue
        c = float(a1.sum() + fee_combo(a1[0]) + fee_combo(a1[1]))
        ml_min = c if ml_min is None else min(ml_min, c)
        if c < 1.0:
            ml_arb += 1
    return dict(same_rung_cost_plus_fees_below_1=int(len(same)),
                cross_team_signed_mirror_pairs=int(cross),
                moneyline_pair_cost_plus_fees_below_1=int(ml_arb),
                min_moneyline_pair_cost_plus_fees=ml_min,
                riskless_pairs_found=int(len(same) + cross + ml_arb),
                max_same_rung_cost_plus_fees=float(cost.max()) if len(cost) else None,
                min_same_rung_cost_plus_fees=float(cost.min()) if len(cost) else None)


def build_samerung_pairs(df):
    """Control: same rung YES + NO (complementary, always cost >= 1)."""
    sub = df[(df["y"].notna()) & df["yes_ask"].notna() & df["no_ask"].notna()].copy()
    sub = sub.assign(ask=pd.to_numeric(sub["yes_ask"]) + pd.to_numeric(sub["no_ask"]),
                     hit=1.0,
                     fee=fee_combo(pd.to_numeric(sub["yes_ask"]).to_numpy(float)) +
                         fee_combo(pd.to_numeric(sub["no_ask"]).to_numpy(float)))
    return sub[["game_key", "sd", "sport", "ticker", "ask", "hit", "fee"]]


# ---------------------------------------------------------------- main
def main():
    df = pd.read_parquet(PANEL)
    df["ask_band"] = (np.floor(pd.to_numeric(df["ask"], errors="coerce") * 20) / 20)
    df["ask_band"] = df["ask_band"].clip(0, 0.95)
    assert str(df["sd"].max()) <= "2026-12-26", "holdout breach"
    assert str(df["sd"].min()) >= "2026-12-03"

    results = []

    def add(vid, kind, side, rule, sample, trades, note="", fit="none"):
        m = leg_metrics(trades)
        late = trades[trades["sd"] >= LATE_CUT] if len(trades) else trades
        ml = leg_metrics(late)
        results.append(dict(
            variant_id=vid, family=FAMILY, study=STUDY, kind=kind, side=side,
            rule=rule, fit_params=fit, sample=sample, note=note,
            n=m["n"], games=m["games"], dates=m["dates"],
            ask=m["ask"], hit=m["hit"], overpricing=m["overpricing"],
            fee=m["fee"], roi=m["roi"], cluster_t_date=m["cluster_t_date"],
            cluster_t_game=m["cluster_t_game"],
            roi_boot95_date=m["roi_boot95_date"], p_value=m["p_value"],
            n_late=ml["n"], dates_late=ml["dates"], roi_late=ml["roi"],
            cluster_t_date_late=ml["cluster_t_date"],
        ))

    # ---- static taker rules -------------------------------------------------
    static = [
        ("V01", "yes", df["bucket"] == "main", "bucket==main"),
        ("V02", "no", df["bucket"] == "main", "bucket==main"),
        ("V03", "yes", df["bucket"] == "near", "bucket==near"),
        ("V04", "no", df["bucket"] == "near", "bucket==near"),
        ("V05", "yes", df["bucket"] == "far", "bucket==far"),
        ("V06", "no", df["bucket"] == "far", "bucket==far"),
        ("V07", "yes", (df["bucket"] == "near") & (df["market_type"] == "spread"),
         "near & spread"),
        ("V08", "yes", (df["bucket"] == "near") & (df["market_type"] == "total"),
         "near & total"),
        ("V09", "no", (df["bucket"] == "near") & (df["market_type"] == "spread"),
         "near & spread"),
        ("V10", "no", (df["bucket"] == "near") & (df["market_type"] == "total"),
         "near & total"),
        ("V11", "yes", (df["bucket"] == "near") & (df["sport"] == "NBA"), "near & NBA"),
        ("V12", "yes", (df["bucket"] == "near") & (df["sport"] == "NHL"), "near & NHL"),
        ("V13", "yes", (df["bucket"] == "near") & (df["sport"] == "NFL"), "near & NFL"),
        ("V14", "yes", (df["bucket"] == "near") & (df["sport"] == "NCAAB"), "near & NCAAB"),
        ("V15", "no", (df["bucket"] == "near") & (df["sport"] == "NBA"), "near & NBA"),
        ("V16", "no", (df["bucket"] == "near") & (df["sport"] == "NHL"), "near & NHL"),
        ("V17", "no", (df["bucket"] == "near") & (df["sport"] == "NFL"), "near & NFL"),
        ("V18", "no", (df["bucket"] == "near") & (df["sport"] == "NCAAB"), "near & NCAAB"),
    ]
    for vid, side, mask, rule in static:
        sub = df[mask & df["y"].notna()]
        if len(sub) == 0:
            add(vid, "static", side, rule, "full", df.iloc[0:0],
                note="empty selection")
            continue
        add(vid, "static", side, rule, "full", apply_side(sub, side),
            note="no fitted parameters; full window is out-of-sample by construction")

    # ---- walk-forward cell rules ------------------------------------------
    for vid, side, tag in (("V19", "yes", "cell YES"), ("V20", "no", "cell NO")):
        trades = wf_cell_rule(df, side)
        add(vid, "walk_forward", side,
            "prior-dates cell rule: market x bucket x 5c ask band, "
            f"n>={CELL_MIN_N}, dates>={CELL_MIN_DATES}, prior roi>0",
            "oos", apply_side(trades, side) if len(trades) else trades,
            note="expanding window, evaluated date-by-date; cells failing the "
                 "prior-n / prior-dates / prior-roi gate are not traded that date",
            fit="prior dates")

    # ---- walk-forward model-edge ------------------------------------------
    TAUS = [0.02, 0.05, 0.08, 0.10, 0.15]

    def raw_count(mask_fn):
        return int((mask_fn(df) & df["y"].notna()).sum())

    for i, tau in enumerate(TAUS, 1):
        mask = lambda d, t=tau: (d["model_p_hist"].notna() & d["y"].notna() &
                                 ((d["model_p_hist"] - pd.to_numeric(d["yes_ask"])) >= t))
        trades = wf_mask_rule(df, mask, "yes", gate="roi")
        add(f"V{20 + i}", "walk_forward", "yes",
            f"model_p_hist - yes_ask >= {tau} (gate: prior roi>0)",
            "oos", apply_side(trades, "yes") if len(trades) else trades,
            note=f"raw rule matches on full window = {raw_count(mask)}; "
                 "gate drops dates where the prior-window rule was not profitable",
            fit="prior dates")
    for i, tau in enumerate(TAUS, 1):
        mask = lambda d, t=tau: (d["model_p_hist"].notna() & d["y"].notna() &
                                 ((pd.to_numeric(d["yes_bid"]) - d["model_p_hist"]) >= t))
        trades = wf_mask_rule(df, mask, "no", gate="roi")
        add(f"V{25 + i}", "walk_forward", "no",
            f"yes_bid - model_p_hist >= {tau} (NO edge; gate: prior roi>0)",
            "oos", apply_side(trades, "no") if len(trades) else trades,
            note=f"raw rule matches on full window = {raw_count(mask)}; "
                 "gate drops dates where the prior-window rule was not profitable",
            fit="prior dates")
    for i, tau in enumerate([0.05, 0.10, 0.15], 1):
        mask = lambda d, t=tau: (d["bucket"] == "near") & d["model_p_hist"].notna() & \
            d["y"].notna() & ((d["model_p_hist"] - pd.to_numeric(d["yes_ask"])) >= t)
        trades = wf_mask_rule(df, mask, "yes", gate="roi")
        add(f"V{30 + i}", "walk_forward", "yes",
            f"near bucket & model_p_hist - yes_ask >= {tau} (gate: prior roi>0)",
            "oos", apply_side(trades, "yes") if len(trades) else trades,
            note=f"raw rule matches on full window = {raw_count(mask)}; "
                 "gate drops dates where the prior-window rule was not profitable",
            fit="prior dates")

    # ---- shape rules (a-priori thresholds, no fitting) --------------------
    shape = df["market_type"].isin(["spread", "total"]) & df["sigma_ratio"].notna() & \
        df["y"].notna() & (df["depth"] >= 1)
    for i, tau in enumerate([0.05, 0.10, 0.15, 0.20, 0.25], 1):
        mask = shape & (df["sigma_ratio"] >= 1 + tau)
        add(f"V{33 + i}", "static", "no",
            f"depth>=1 & sigma_kalshi/sigma_hist >= 1+{tau} -> buy NO",
            "full", apply_side(df[mask], "no") if mask.sum() else df.iloc[0:0],
            note="a-priori threshold; ladder shape vs pre-12/01 dispersion")
    for i, tau in enumerate([0.05, 0.10, 0.15, 0.20, 0.25], 1):
        mask = shape & (df["sigma_ratio"] <= 1 - tau)
        add(f"V{38 + i}", "static", "yes",
            f"depth>=1 & sigma_kalshi/sigma_hist <= 1-{tau} -> buy YES",
            "full", apply_side(df[mask], "yes") if mask.sum() else df.iloc[0:0],
            note="a-priori threshold; ladder shape vs pre-12/01 dispersion")

    # ---- live model edge ---------------------------------------------------
    live = df["live_model_ok"] & df["model_p_log"].notna() & df["y"].notna()
    for i, tau in enumerate([0.05, 0.10, 0.15], 1):
        mask = live & ((df["model_p_log"] - pd.to_numeric(df["yes_ask"])) >= tau)
        add(f"V{43 + i}", "static", "yes",
            f"live model_p_log - yes_ask >= {tau} (generated<=snapshot)",
            "full", apply_side(df[mask], "yes") if mask.sum() else df.iloc[0:0],
            note="live model already frozen; no refit")
    for i, tau in enumerate([0.05, 0.10, 0.15], 1):
        mask = live & ((pd.to_numeric(df["yes_bid"]) - df["model_p_log"]) >= tau)
        add(f"V{46 + i}", "static", "no",
            f"yes_bid - model_p_log >= {tau} (NO edge, generated<=snapshot)",
            "full", apply_side(df[mask], "no") if mask.sum() else df.iloc[0:0],
            note="live model already frozen; no refit")

    # ---- pairs -------------------------------------------------------------
    pairs = build_notclose_pairs(df)
    if len(pairs):
        add("V50", "pair", "yes+yes",
            "two-leg 'not close' pair: each team's tightest spread rung "
            "(YES(A over L) + YES(B over M)); disjoint, middle band uncovered",
            "full", pairs, note="two-leg binary bet, NOT riskless; "
            "payoff is 0/1")
    ctrl = build_samerung_pairs(df)
    add("V51", "control", "yes+no",
        "same-rung YES + NO (complementary, cost = yes_ask + no_ask >= 1)",
        "full", ctrl, note="fee-floor control; expected strictly negative")

    # ---- moneyline-only baselines (bucket==main mixes ML with ladder rank-1)
    mlm = (df["market_type"] == "moneyline") & df["y"].notna()
    add("V52", "static", "yes", "market_type==moneyline (both teams)",
        "full", apply_side(df[mlm], "yes"),
        note="no fitted parameters; full window is out-of-sample by construction")
    add("V53", "static", "no", "market_type==moneyline (both teams)",
        "full", apply_side(df[mlm], "no"),
        note="no fitted parameters; full window is out-of-sample by construction")

    # ---- BH / Holm ---------------------------------------------------------
    pvals = [r["p_value"] for r in results]
    q, h = adjust(pvals)
    for r, qi, hi in zip(results, q, h):
        r["q_value_bh"] = qi
        r["p_value_holm"] = hi
        roi = r["roi"]
        t = r["cluster_t_date"]
        if r["kind"] == "control":
            r["verdict"] = "CONTROL (expected negative)"
        elif roi is None or not np.isfinite(roi):
            r["verdict"] = "NO BETS"
        elif r["n"] < 30 or (r["dates"] or 0) < 6:
            r["verdict"] = "INSUFFICIENT SAMPLE"
        elif roi > 0 and t is not None and t >= 3.0 and qi is not None and qi < 0.05:
            r["verdict"] = "CANDIDATE (promotion bar met)"
        elif roi > 0 and qi is not None and qi < 0.05:
            r["verdict"] = "POSITIVE, below t>=3 bar"
        elif roi > 0:
            r["verdict"] = "POSITIVE, not significant"
        else:
            r["verdict"] = "NO EDGE"

    # ---- calibration -------------------------------------------------------
    cal = []
    d2 = df[df["y"].notna()].copy()
    d2["ask_yes"] = pd.to_numeric(d2["yes_ask"])
    d2["ask_no"] = pd.to_numeric(d2["no_ask"])
    for (mt, bk), g in d2.groupby(["market_type", "bucket"]):
        for side in ("yes", "no"):
            a = g["ask_yes"] if side == "yes" else g["ask_no"]
            hh = g["y"] if side == "yes" else 1 - g["y"]
            f = fee_combo(a.to_numpy(float))
            roi = (hh - a - f) / a
            t, G = cluster_t(roi.to_numpy(float), g["sd"].astype(str).to_numpy())
            cal.append(dict(market_type=mt, bucket=bk, side=side, n=int(len(g)),
                            games=int(g["game_key"].nunique()),
                            ask=float(a.mean()), hit=float(hh.mean()),
                            overpricing=float((a - hh).mean()), fee=float(f.mean()),
                            roi=float(roi.mean()),
                            cluster_t_date=float(t) if t == t == t else None,
                            clusters=int(G)))
    caldf = pd.DataFrame(cal)
    caldf.to_csv(WORK / "calibration.csv", index=False)

    # model calibration (Brier / ECE) vs the market's own price
    md = d2[d2["model_p_hist"].notna()].copy()
    ece = None
    if len(md):
        bins = pd.qcut(md["model_p_hist"], 10, duplicates="drop")
        tb = md.groupby(bins, observed=True).agg(p=("model_p_hist", "mean"),
                                                 y=("y", "mean"), n=("y", "size"))
        ece = float((tb["n"] / tb["n"].sum() * (tb["p"] - tb["y"]).abs()).sum())

    def _brier(p, y):
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        return float(np.mean((p - np.asarray(y, float)) ** 2))

    def _logloss(p, y):
        p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
        y = np.asarray(y, float)
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

    yv = md["y"].to_numpy(float)
    mid = (pd.to_numeric(md["yes_bid"]) + pd.to_numeric(md["yes_ask"])) / 2.0
    model_cal = dict(
        rows=int(len(md)),
        brier_model=_brier(md["model_p_hist"], yv),
        brier_ask=_brier(md["yes_ask"], yv),
        brier_mid=_brier(mid, yv),
        logloss_model=_logloss(md["model_p_hist"], yv),
        logloss_ask=_logloss(md["yes_ask"], yv),
        logloss_mid=_logloss(mid, yv),
        base_brier=float(yv.mean() * (1 - yv.mean())),
        mean_p=float(md["model_p_hist"].mean()),
        mean_y=float(yv.mean()),
        mean_ask=float(pd.to_numeric(md["yes_ask"]).mean()),
        ece_decile=ece,
        beats_ask_on_brier=bool(_brier(md["model_p_hist"], yv) <
                                _brier(md["yes_ask"], yv)),
    )

    # ---- coverage gate -----------------------------------------------------
    gate = dict(
        et_dates=int(df["sd"].nunique()),
        date_min=str(df["sd"].min()), date_max=str(df["sd"].max()),
        panel_rows=int(len(df)),
        graded_rows=int(df["y"].notna().sum()),
        graded_games=int(df.loc[df["y"].notna(), "game_key"].nunique()),
        holdout_respected=str(df["sd"].max()) <= "2026-12-26",
        dates_ge_15=bool(df["sd"].nunique() >= 15),
        legs_ge_23k=bool(int(df["y"].notna().sum()) >= 23000),
        model_cal=model_cal,
        arb_scan=arb_scan(df),
    )

    # ---- write -------------------------------------------------------------
    out = pd.DataFrame(results)
    out.to_csv(LEDGER, index=False)
    (WORK / "variant_results.json").write_text(
        json.dumps(results, indent=1, default=str))
    (WORK / "coverage_gate.json").write_text(json.dumps(gate, indent=1))

    print(json.dumps(dict(
        variants=int(len(out)),
        verdicts=out["verdict"].value_counts().to_dict(),
        bh_q_le_005=int((out["q_value_bh"].apply(
            lambda x: x is not None and np.isfinite(x) and x <= 0.05)).sum()),
        positive=int((out["roi"].apply(
            lambda x: x is not None and np.isfinite(x) and x > 0)).sum()),
        gate=gate,
    ), indent=1, default=str))
    print("\nTop by roi:")
    cols = ["variant_id", "kind", "side", "n", "dates", "roi", "cluster_t_date",
            "p_value", "q_value_bh", "verdict"]
    print(out.sort_values("roi", ascending=False)[cols].head(20).to_string(index=False))


if __name__ == "__main__":
    main()
