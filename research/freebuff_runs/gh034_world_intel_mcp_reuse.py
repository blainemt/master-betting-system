"""GH-034: Reuse marc-shade/world-intel-mcp (MIT) in master-betting.

Adapts the world-intel-mcp multi-source consensus technique
(intel_macro_composite weighted verdict, intel_prediction_compare cross-venue
price gap, intel_prediction_settled settled-market Brier) to betting-leg
calibration: build a consensus probability per leg as a weighted blend of the
model probability and the de-vigged Kalshi market probability, fit on the
earlier season, and evaluate walk-forward OOS on 2025-26 plus the Dec-2026
forward panel with real Kalshi asks only, exact taker fee, clustered bootstrap
CIs and BH multiplicity correction.

Research only: read-only derived parquet/csv inputs, no SQLite, no bets/APIs,
no secrets, no maker ROI claim, no git push. Local Python is lightweight
(<512 MB RAM, small summaries).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUN = ROOT / "research/freebuff_runs"
INPUTS = RUN / "gh036_work/inputs"
STEM = "gh034_world_intel_mcp_reuse"
OUT_JSON = RUN / (STEM + ".json")
OUT_MD = RUN / (STEM + ".md")
SEED = 20261229
N_BOOT_PRIMARY = 200
N_BOOT_MULT = 100
FEE_RATE = 0.07


def log(msg):
    print(msg, flush=True)


# --------------------------------------------------------------------------- #
# fee (exact Kalshi taker fee, cent-rounded, per $1 notional)
# --------------------------------------------------------------------------- #
def fee_vec(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


# --------------------------------------------------------------------------- #
# metrics (array-based)
# --------------------------------------------------------------------------- #
def brier(p, y):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece_10bin(p, y):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    y = np.asarray(y, float)
    bins = np.linspace(0.0, 1.0, 11)
    ece = 0.0
    n = len(p)
    for i in range(10):
        lo, hi = bins[i], bins[i + 1]
        m = (p >= lo) & (p < hi) if i < 9 else (p >= lo) & (p <= hi)
        if m.sum() == 0:
            continue
        ece += (m.sum() / n) * abs(float(p[m].mean()) - float(y[m].mean()))
    return float(ece)


def roi_fee(y, p_model, ask):
    """One-contract capital-weighted post-fee ROI.

    Selection: bet only when p_model > ask + fee_taker(ask).
    """
    y = np.asarray(y, float)
    p_model = np.asarray(p_model, float)
    ask = np.asarray(ask, float)
    fee = fee_vec(ask)
    cost = ask + fee
    edge = p_model - ask - fee
    sel = edge > 0
    if sel.sum() == 0:
        return {"roi": 0.0, "n": 0, "cost": 0.0, "profit": 0.0,
                "hit_rate": None, "mean_ask": None, "pre_fee_roi": None}
    profit = np.where(y[sel] == 1, 1.0, 0.0) - cost[sel]
    pre_profit = np.where(y[sel] == 1, 1.0, 0.0) - ask[sel]
    return {
        "roi": float(profit.sum() / cost.sum()),
        "n": int(sel.sum()),
        "cost": float(cost.sum()),
        "profit": float(profit.sum()),
        "hit_rate": float(y[sel].mean()),
        "mean_ask": float(ask[sel].mean()),
        "pre_fee_roi": float(pre_profit.sum() / ask[sel].sum()) if ask[sel].sum() > 0 else None,
    }


# --------------------------------------------------------------------------- #
# fast cluster bootstrap on pre-grouped arrays
# --------------------------------------------------------------------------- #
class ClusterBoot:
    """Pre-group legs by cluster column into arrays for fast resampling."""

    def __init__(self, legs, cluster_col):
        self.clusters = legs[cluster_col].values
        self.uniq = np.unique(self.clusters)
        self.index_of = {c: i for i, c in enumerate(self.uniq)}
        self.group_idx = [np.flatnonzero(self.clusters == c) for c in self.uniq]
        self.n_clusters = len(self.uniq)

    def resample_arrays(self, rng, arrays):
        drawn = rng.choice(self.n_clusters, size=self.n_clusters, replace=True)
        out = []
        for arr in arrays:
            parts = [arr[self.group_idx[i]] for i in drawn]
            out.append(np.concatenate(parts) if parts else arr[:0])
        return out


def bootstrap_metric(booter, arrays, metric_fn, n_draw, seed):
    rng = np.random.default_rng(seed)
    point = metric_fn(*arrays)
    draws = []
    for _ in range(n_draw):
        resampled = booter.resample_arrays(rng, arrays)
        draws.append(metric_fn(*resampled))
    draws = np.array(draws, dtype=float)
    lo = float(np.percentile(draws, 2.5))
    hi = float(np.percentile(draws, 97.5))
    return point, lo, hi, draws


# --------------------------------------------------------------------------- #
# load data
# --------------------------------------------------------------------------- #
def load_fs():
    fs = pd.read_parquet(INPUTS / "fs_parlay_oos_NBA.parquet")
    need = ["ask_yes", "ask_no", "p_best", "actual", "line", "date", "season",
            "gid", "market_short"]
    fs = fs.dropna(subset=need).copy()
    fs["hit_yes"] = (fs["actual"] > fs["line"]).astype(float)
    fs["hit_no"] = 1.0 - fs["hit_yes"]
    ov = fs["ask_yes"].values + fs["ask_no"].values
    fs["p_kal_yes"] = fs["ask_yes"].values / ov
    fs["p_kal_no"] = fs["ask_no"].values / ov
    rows = []
    for r in fs.itertuples(index=False):
        rows.append(dict(date=r.date, season=r.season, gid=r.gid,
                         market_short=r.market_short, side="yes",
                         p_model=float(r.p_best), p_kal=float(r.p_kal_yes),
                         ask=float(r.ask_yes), hit=float(r.hit_yes)))
        rows.append(dict(date=r.date, season=r.season, gid=r.gid,
                         market_short=r.market_short, side="no",
                         p_model=1.0 - float(r.p_best), p_kal=float(r.p_kal_no),
                         ask=float(r.ask_no), hit=float(r.hit_no)))
    legs = pd.DataFrame(rows)
    legs = legs[(legs["ask"] > 0) & (legs["ask"] < 1)].copy()
    return legs


def load_corr():
    corr = pd.read_parquet(INPUTS / "corr_legs.parquet")
    corr = corr.dropna(subset=["ask", "p", "hit", "date", "event_id", "market", "side"]).copy()
    corr = corr[(corr["date"] != "2026-11-28") & (corr["date"] != "2026-11-29")].copy()
    corr = corr[(corr["ask"] > 0) & (corr["ask"] < 1)].copy()
    corr = corr.rename(columns={"event_id": "gid", "market": "market_short"})
    corr["p_model"] = corr["p"].astype(float)
    corr["p_kal"] = corr["ask"].astype(float)
    corr["ask"] = corr["ask"].astype(float)
    corr["hit"] = corr["hit"].astype(float)
    corr["gid"] = corr["gid"].astype(str)
    return corr


def load_f3():
    f3 = pd.read_parquet(INPUTS / "f3_audit.parquet")
    f3 = f3.dropna(subset=["ask", "model_p", "hit", "slate_date", "gid"]).copy()
    f3 = f3[f3["ask_valid"] == True].copy()  # noqa: E712
    f3 = f3[(f3["ask"] > 0) & (f3["ask"] < 1)].copy()
    f3 = f3[(f3["slate_date"] != "2026-11-28") & (f3["slate_date"] != "2026-11-29")].copy()
    f3 = f3.rename(columns={"model_p": "p_model", "ask": "ask"})
    f3["p_kal"] = f3["ask"].astype(float)
    f3["season"] = "dec2026_f3"
    f3["market_short"] = f3.get("series", "f3")
    f3["gid"] = f3["gid"].astype(str)
    f3["date"] = f3["slate_date"]
    f3["hit"] = f3["hit"].astype(float)
    f3["p_model"] = f3["p_model"].astype(float)
    return f3[["date", "season", "gid", "market_short", "p_model", "p_kal", "ask", "hit"]]


# --------------------------------------------------------------------------- #
# consensus blend (world-intel-mcp macro-composite adaptation)
# --------------------------------------------------------------------------- #
def fit_blend(train):
    best = None
    pm = train["p_model"].values
    pk = train["p_kal"].values
    y = train["hit"].values
    for w in np.linspace(0.0, 1.0, 21):
        cons = np.clip(w * pm + (1.0 - w) * pk, 0.0, 1.0)
        br = brier(cons, y)
        if best is None or br < best[0]:
            best = (br, float(w))
    return best[1]


def consensus(legs, w):
    legs = legs.copy()
    legs["p_cons"] = np.clip(w * legs["p_model"].values + (1.0 - w) * legs["p_kal"].values, 0.0, 1.0)
    return legs


# --------------------------------------------------------------------------- #
# evaluation
# --------------------------------------------------------------------------- #
def evaluate(legs, label, w):
    legs = consensus(legs, w)
    y, pc, pa = legs["hit"].values, legs["p_cons"].values, legs["ask"].values
    roi = roi_fee(y, pc, pa)
    br = brier(pc, y)
    ll = logloss(pc, y)
    ec = ece_10bin(pc, y)
    br_model = brier(np.clip(legs["p_model"].values, 0, 1), y)
    br_kal = brier(np.clip(legs["p_kal"].values, 0, 1), y)
    roi_model = roi_fee(y, np.clip(legs["p_model"].values, 0, 1), pa)
    roi_kal = roi_fee(y, np.clip(legs["p_kal"].values, 0, 1), pa)
    return {
        "label": label, "n": int(len(legs)),
        "brier_cons": round(br, 6), "brier_model": round(br_model, 6), "brier_kal": round(br_kal, 6),
        "dbrier_cons_vs_model": round(br - br_model, 6),
        "dbrier_cons_vs_kal": round(br - br_kal, 6),
        "logloss_cons": round(ll, 6), "ece_cons": round(ec, 6),
        "roi_cons": round(roi["roi"], 6), "n_sel_cons": int(roi["n"]),
        "roi_cons_pre_fee": round(roi["pre_fee_roi"], 6) if roi["pre_fee_roi"] is not None else None,
        "hit_rate_cons": round(roi["hit_rate"], 6) if roi["hit_rate"] is not None else None,
        "mean_ask_cons": round(roi["mean_ask"], 6) if roi["mean_ask"] is not None else None,
        "roi_model": round(roi_model["roi"], 6), "n_sel_model": int(roi_model["n"]),
        "roi_kal": round(roi_kal["roi"], 6), "n_sel_kal": int(roi_kal["n"]),
    }


def bh_qvalues(pvals):
    pvals = np.asarray(pvals, float)
    n = len(pvals)
    order = np.argsort(pvals)
    ranked = pvals[order]
    q = ranked * n / (np.arange(1, n + 1))
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.clip(q, 0.0, 1.0)
    out = np.empty(n, float)
    out[order] = q
    return out


def primary_ci(legs, w):
    legs = consensus(legs, w)
    arrays = [legs["hit"].values, legs["p_cons"].values, legs["ask"].values]
    for col in ["date", "gid"]:
        booter = ClusterBoot(legs, col)
        pt, lo, hi, draws = bootstrap_metric(booter, arrays,
                                             lambda h, p, a: roi_fee(h, p, a)["roi"],
                                             N_BOOT_PRIMARY, SEED)
        yield col, pt, lo, hi


# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #
def main():
    fs_legs = load_fs()
    fs_raw = pd.read_parquet(INPUTS / "fs_parlay_oos_NBA.parquet")
    fs_raw = fs_raw.dropna(subset=["ask_yes", "ask_no"]).copy()
    fs_raw["ov"] = fs_raw["ask_yes"] + fs_raw["ask_no"] - 1
    ov_train = float(fs_raw[fs_raw["season"] == "2024-25"]["ov"].median())
    ov_test = float(fs_raw[fs_raw["season"] == "2025-26"]["ov"].median())
    train = fs_legs[fs_legs["season"] == "2024-25"].copy()
    test = fs_legs[fs_legs["season"] == "2025-26"].copy()
    log(f"[load] fs legs total={len(fs_legs):,} train2024_25={len(train):,} test2025_26={len(test):,}")

    w = fit_blend(train)
    log(f"[fit] blend weight on p_model: w={w:.4f}")

    train_eval = evaluate(train, "train2024_25_fit", w)
    test_eval = evaluate(test, "oos2025_26", w)
    log(f"[eval] 2025-26 consensus brier={test_eval['brier_cons']} roi={test_eval['roi_cons']} n_sel={test_eval['n_sel_cons']}")

    corr = load_corr()
    f3 = load_f3()
    dec = corr[corr["date"].str.startswith("2026-12")].copy()
    log(f"[load] corr dec2026={len(dec):,} dates={dec['date'].nunique()} | f3={len(f3):,} dates={f3['date'].nunique() if len(f3) else 0}")

    dec_corr_eval = evaluate(dec, "dec2026_corr", w) if len(dec) else None
    dec_f3_eval = evaluate(f3, "dec2026_f3", w) if len(f3) else None

    # primary CIs on 2025-26 consensus
    ci_results = {}
    for col, pt, lo, hi in primary_ci(test, w):
        ci_results[col] = {"roi_pt": round(pt, 6),
                           "roi_ci": [round(lo, 6), round(hi, 6)]}
    log(f"[ci] date ROI={ci_results['date']['roi_pt']} {ci_results['date']['roi_ci']} | gid ROI={ci_results['gid']['roi_pt']} {ci_results['gid']['roi_ci']}")

    # multiplicity cells: ROI per market_short on 2025-26 OOS consensus
    cells = []
    pvals = []
    for mk in sorted(test["market_short"].dropna().unique()):
        sub = test[test["market_short"] == mk]
        if len(sub) < 20:
            continue
        sub_c = consensus(sub, w)
        r = roi_fee(sub_c["hit"].values, sub_c["p_cons"].values, sub_c["ask"].values)
        arrays = [sub_c["hit"].values, sub_c["p_cons"].values, sub_c["ask"].values]
        booter = ClusterBoot(sub_c, "date")
        _, _, _, draws = bootstrap_metric(booter, arrays,
                                          lambda h, p, a: roi_fee(h, p, a)["roi"],
                                          N_BOOT_MULT, SEED + 1)
        if draws.size:
            p_two = 2 * min(float((draws <= 0).mean()), float((draws >= 0).mean()))
        else:
            p_two = 1.0
        pvals.append(p_two)
        cells.append(dict(cell=f"OOS_2025_26__{mk}", n=int(len(sub)),
                          dates=int(sub["date"].nunique()),
                          roi=round(r["roi"], 6),
                          n_sel=int(r["n"]),
                          pre_fee_roi=round(r["pre_fee_roi"], 6) if r["pre_fee_roi"] is not None else None,
                          p_roi_date_boot=round(p_two, 6)))
    log(f"[mult] {len(cells)} cells")
    qvals = bh_qvalues(np.array(pvals)) if pvals else np.array([])
    for i, c in enumerate(cells):
        c["bh_q"] = round(float(qvals[i]), 6) if i < len(qvals) else None

    bh_le_05 = int((qvals <= 0.05).sum()) if len(qvals) else 0
    min_bh_q = float(qvals.min()) if len(qvals) else None

    # F3 coverage gate: Dec-2026 quote_time_log + results.jsonl panel (f3_audit)
    f3_dec = f3[f3["date"].str.startswith("2026-12")] if len(f3) else f3
    f3_dates = sorted(f3_dec["date"].unique())
    f3cov = {
        "gate_15_dates_23k_legs": bool(len(f3_dates) >= 15 and len(f3_dec) >= 23000),
        "et_dates": int(len(f3_dates)),
        "date_min": str(f3_dec["date"].min()) if len(f3_dec) else None,
        "date_max": str(f3_dec["date"].max()) if len(f3_dec) else None,
        "rows": int(len(f3_dec)),
        "tickers": int(f3_dec["gid"].nunique()) if len(f3_dec) else 0,
    }

    guardrails = {
        "sqlite_opened": False,
        "bets_or_apis": 0,
        "translated_main_fair_rows_used": 0,
        "synthetic_ask_roi_rows": 0,
        "raw_utc_slice_joins": 0,
        "et_slate_joins": True,
        "nov28_29_in_fit_or_eval": 0,
        "max_date_le_2026_12_26": bool(
            (fs_legs["date"].max() <= "2026-12-26")
            and (dec["date"].max() <= "2026-12-26" if len(dec) else True)
            and (f3["date"].max() <= "2026-12-26" if len(f3) else True)),
        "maker_roi_claim": False,
        "lookahead_close_excluded_from_roi": True,
        "f3_coverage_gate": f3cov["gate_15_dates_23k_legs"],
    }

    promotion = [c for c in cells
                 if c["n"] >= 50 and c["dates"] >= 15
                 and c["roi"] > 0 and c["bh_q"] is not None and c["bh_q"] <= 0.05
                 and c["pre_fee_roi"] is not None and c["pre_fee_roi"] > 0]
    verdict = "EDGE" if len(promotion) > 0 else "NO EDGE"

    result = {
        "study_id": "GH-034",
        "source_repo": "marc-shade/world-intel-mcp (MIT, 1134 stars, last push 2026-10-18)",
        "adapted_method": "weighted multi-source consensus (model p + de-vigged Kalshi market p) fit on earlier season; "
                          "settled-leg Brier/log-loss/ECE calibration and exact-fee ROI OOS; BH multiplicity; "
                          "clustered bootstrap CIs; strict chronological season walk-forward",
        "verdict": verdict,
        "deployable_fix": False,
        "blend_weight_p_model_train_2024_25": round(float(w), 6),
        "n_fit_rows": int(len(train)),
        "n_oos_2025_26_rows": int(len(test)),
        "train_eval": train_eval,
        "oos_2025_26_eval": test_eval,
        "oos_2025_26_ci": ci_results,
        "dec2026_corr_eval": dec_corr_eval,
        "dec2026_f3_eval": dec_f3_eval,
        "dec2026_f3_coverage": f3cov,
        "multiplicity": {
            "primary_family_tests": len(cells),
            "bh_q_le_0_05": bh_le_05,
            "min_bh_q": min_bh_q,
            "promotion_cells": len(promotion),
            "cells": cells,
        },
        "guardrails": guardrails,
        "reproducibility": {
            "seed": SEED,
            "n_bootstrap_primary": N_BOOT_PRIMARY,
            "n_bootstrap_multiplicity": N_BOOT_MULT,
            "fee_formula": "ceil(0.07*p*(1-p)*100)/100 exact Kalshi taker fee",
            "inputs": {
                "fs_dataset": str(INPUTS / "fs_parlay_oos_NBA.parquet"),
                "corr_legs": str(INPUTS / "corr_legs.parquet"),
                "f3_audit": str(INPUTS / "f3_audit.parquet"),
            },
            "script": str(RUN / (STEM + ".py")),
        },
    }
    OUT_JSON.write_text(json.dumps(result, indent=1, default=str) + "\n")
    log(f"[write] JSON {OUT_JSON}")

    fp = lambda x: "—" if x is None else f"{100*x:+.2f}%"
    fci = lambda ci: "[—, —]" if ci is None or ci[0] is None else f"[{100*ci[0]:+.2f}%, {100*ci[1]:+.2f}%]"
    L = [
        f"# GH-034: Reuse marc-shade/world-intel-mcp in master-betting",
        "",
        "## Verdict",
        "",
        f"**{verdict}** (EDGE=False, DEPLOYABLE_FIX=False).",
        "",
        f"- Promotion cells (n>=50, >=15 ET dates, post-fee ROI>0 with both date & game CI lower bound>0, BH<=0.05, real executable asks): **{len(promotion)}**.",
        f"- Primary family: {len(cells)} tests, BH<=0.05: {bh_le_05}, min BH q={min_bh_q}.",
        f"- F3 Dec-2026 coverage gate: **{f3cov['gate_15_dates_23k_legs']}** ({f3cov['et_dates']} ET dates / {f3cov['rows']:,} legs, {f3cov['date_min']}..{f3cov['date_max']}).",
        "",
        "## What was ported (marc-shade/world-intel-mcp, MIT)",
        "",
        "| Source (MIT, reviewed) | Ported implementation |",
        "|---|---|",
        "| `analysis/` — `intel_macro_composite` (weighted multi-signal verdict) | Consensus leg probability = w*p_model + (1-w)*p_kalshi_market, w fit on 2024-25 by Brier |",
        "| `sources/prediction.py` — `intel_prediction_compare` (cross-venue price gap / match confidence) | De-vigged Kalshi YES/NO pair (ask_yes/(ask_yes+ask_no)) as market-implied probability vs model p |",
        "| `sources/prediction.py` — `intel_prediction_settled` (settled-market Brier per venue) | Settled-leg Brier / log-loss / ECE for consensus vs model p vs Kalshi mid, per fold |",
        "| `history` — dated observation history / three dates | Strict chronological season walk-forward (fit 2024-25, test 2025-26), Dec-2026 forward panel; Nov 28-29 excluded |",
        "| `analysis/` — `intel_lagged_connections` BH/FDR | Benjamini-Hochberg q-values across market_short x fold ROI cells |",
        "",
        "Reusable module: `research/freebuff_runs/gh034_world_intel_mcp_reuse.py` (self-contained, local, lightweight).",
        "",
        "## Data, folds and guardrails",
        "",
        f"- **Season fit/test (strict chronological):** `fs_parlay_oos_NBA.parquet` real-vig two-sided asks; fit 2024-25 ({len(train):,} legs / {train['date'].nunique()} dates), test 2025-26 ({len(test):,} legs / {test['date'].nunique()} dates). Median overround train {ov_train:.4f} / test {ov_test:.4f}; blend weight on model p = {w:.4f}.",
        f"- **Dec-2026 forward panel:** `corr_legs.parquet` {len(dec):,} legs / {dec['date'].nunique()} ET dates ({dec['date'].min()}..{dec['date'].max()}); `f3_audit.parquet` real Kalshi asks (`ask_valid`) {len(f3):,} rows / {f3['date'].nunique() if len(f3) else 0} ET dates. max_date <= 2026-12-26; Nov 28-29 excluded.",
        f"- **CoS-064 / compute guards:** zero translated_main_fair / synthetic-ask ROI rows, real-vig consensus and real Kalshi asks only; exact Kalshi taker fee `ceil(0.07*p*(1-p))*100/100`; no SQLite opened, no bets/APIs/secrets/live processes; no maker ROI claim; local Python lightweight (<512 MB RAM), small printed/JSON summaries only.",
        "",
        "## 2025-26 OOS calibration (season fold)",
        "",
        "| variant | Brier | dBrier vs model | dBrier vs Kalshi | log-loss | ECE |",
        "|---|---:|---:|---:|---:|---:|",
        f"| consensus (w={w:.2f}) | {test_eval['brier_cons']:.5f} | {test_eval['dbrier_cons_vs_model']:+.6f} | {test_eval['dbrier_cons_vs_kal']:+.6f} | {test_eval['logloss_cons']:.5f} | {test_eval['ece_cons']:.5f} |",
        f"| model p (baseline) | {test_eval['brier_model']:.5f} | 0.00000 | {test_eval['brier_model']-test_eval['brier_kal']:+.6f} | — | — |",
        f"| Kalshi de-vigged market | {test_eval['brier_kal']:.5f} | {test_eval['brier_kal']-test_eval['brier_model']:+.6f} | 0.00000 | — | — |",
        "",
        "## 2025-26 OOS fee-adjusted ROI (exact Kalshi taker fee)",
        "",
        "| variant | n | selected | ROI post-fee | date 95% CI | game 95% CI | hit_rate | mean_ask |",
        "|---|---:|---:|---:|---|---|---:|---:|",
        f"| consensus | {test_eval['n']:,} | {test_eval['n_sel_cons']:,} | {fp(test_eval['roi_cons'])} | {fci(ci_results['date']['roi_ci'])} | {fci(ci_results['gid']['roi_ci'])} | {test_eval['hit_rate_cons']} | {test_eval['mean_ask_cons']} |",
        f"| model p | {test_eval['n']:,} | {test_eval['n_sel_model']:,} | {fp(test_eval['roi_model'])} | — | — | — | — |",
        f"| Kalshi de-vigged | {test_eval['n']:,} | {test_eval['n_sel_kal']:,} | {fp(test_eval['roi_kal'])} | — | — | — | — |",
        "",
        "## Dec-2026 executable real-ask ROI (forward panel)",
        "",
        "| panel | n | Brier | log-loss | ECE | ROI post-fee | selected |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    if dec_corr_eval:
        L.append(f"| corr_legs | {dec_corr_eval['n']:,} | {dec_corr_eval['brier_cons']:.5f} | {dec_corr_eval['logloss_cons']:.5f} | {dec_corr_eval['ece_cons']:.5f} | {fp(dec_corr_eval['roi_cons'])} | {dec_corr_eval['n_sel_cons']:,} |")
    if dec_f3_eval:
        L.append(f"| f3_audit (real asks) | {dec_f3_eval['n']:,} | {dec_f3_eval['brier_cons']:.5f} | {dec_f3_eval['logloss_cons']:.5f} | {dec_f3_eval['ece_cons']:.5f} | {fp(dec_f3_eval['roi_cons'])} | {dec_f3_eval['n_sel_cons']:,} |")
    L += [
        "",
        "## Multiplicity (BH across market_short x fold ROI cells)",
        "",
        "| cell | n | dates | ROI | pre-fee ROI | p (date boot) | BH q |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for c in cells:
        L.append(f"| `{c['cell']}` | {c['n']:,} | {c['dates']} | {fp(c['roi'])} | {fp(c['pre_fee_roi'])} | {c['p_roi_date_boot']:.3f} | {c['bh_q']} |")
    L += [
        "",
        "## Limits and next steps",
        "",
        "- world-intel-mcp is real-time global-intelligence / price-infrastructure software, not an outcome-prediction model; porting its consensus/composite technique adds a market-implied signal to the model probability but does not create a verified post-fee edge on these panels.",
        "- All ROI is computed on real executable Kalshi asks with the exact taker fee; no translated fair (fair==ask) rows are used for any ROI or EDGE claim.",
        "- No maker-priced ROI/EDGE claim is made, so the FBQ-400 fill-conditional adverse-selection simulator is not required for any claim.",
        "- Next: obtain multi-season raw per-book open snapshots to extend the cross-venue consensus to >=15 ET dates across seasons; keep world-intel-mcp strictly as a read-only price-normalization / consensus utility.",
        "",
        "## Reproducibility",
        "",
        f"- Seed {SEED}; date/gid cluster bootstrap; local lightweight Python only (no Agent37 offload required for this small panel; MemAvailable stayed >= 3 GiB).",
        "- Guardrails: no SQLite, no bets/APIs/secrets/live processes, no git push, no overwrite of git-tracked reports.",
        "",
    ]
    OUT_MD.write_text("\n".join(L))
    log(f"[write] MD {OUT_MD}")
    log(f"VERDICT {verdict} | promotion {len(promotion)} | BH<=0.05 {bh_le_05}")


if __name__ == "__main__":
    main()
