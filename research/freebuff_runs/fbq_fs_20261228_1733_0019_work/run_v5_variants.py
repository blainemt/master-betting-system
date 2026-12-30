#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0019 v5 refill — game_lines_spread_total (sport ALL).

Research only. Reads the existing read-only entry panel (31,015 rows, ET slate
dates <= 2026-12-26, real Kalshi yes/no bid/ask only; no synthetic ask column).
Adds 18 NEW variants V102-V119 continuing V01-V101 (v1-v4, all NO EDGE):

  Untouched angles (thresholds are natural/pre-declared, fixed before any ROI
  was computed in this battery; only row counts were inspected):
   - bid-ask width on near rungs: tight (width<=1c) vs wide (width>=2c), NO side
     (panel 'spread' == yes_ask-yes_bid == overround; width is the vig proxy)
   - entry-time conditioning on near rungs: minutes_to_tip<=45 (near tip) vs
     >=55 (farther out), NO side
   - near rungs with yes_mid in [0.45,0.55], both sides
   - model-vs-MID edge (model_p_hist - yes_mid >= 0.03 -> YES; <= -0.03 -> NO)
     on spread+total depth>=1: static diagnostic + WF-gated OOS versions
     (v1/v3 tested model-vs-ASK edge; vs-mid selection is new)
   - composite shape DECISION rule as ONE variant: sigma_ratio>=1.25 -> NO,
     sigma_ratio<=0.75 -> YES (spread+total, depth>=1); static + WF
   - WF interactions: shape x tight-width, tight-width x near-tip entry

Evaluation copied from run_variants.py (v1):
  fee(p) = ceil(0.07*p*(1-p)*100 - 1e-12)/100 ; leg roi = (hit-ask-fee)/ask
  p = two-sided cluster-robust t by ET slate date; 1500x date-cluster bootstrap
  WF: expanding window, min 6 prior ET dates, >=200 prior panel rows,
      gate requires >=30 prior selected legs with prior mean ROI > 0.
Promotion bar (primary, conservative): roi>0 AND cluster_t_date>=3.0 AND
  BH q<0.05 across ALL 119 study-series variants (V01-V119 global p-values
  recombined from the v1-v4 ledgers). Within-v5-battery q also reported.

Outputs (new files only; script refuses to overwrite):
  - research/freebuff_runs/FBQ-FS-20261228-1733-0019_refill_v5_tightwidth_entrytime_midedge.csv
  - .../fbq_fs_20261228_1733_0019_work/v5/variant_results_v5.json
  - .../fbq_fs_20261228_1733_0019_work/v5/diag_v5.json
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

WORK = os.path.dirname(os.path.abspath(__file__))
if WORK not in sys.path:
    sys.path.insert(0, WORK)
import run_variants as R  # noqa: E402

FR = R.FR
PANEL = os.path.join(WORK, "entry_panel.parquet")
STUDY = "FBQ-FS-20261228-1733-0019"
FAMILY = "game_lines_spread_total"
LATE_CUT = "2026-12-13"
LEDGER = FR / "FBQ-FS-20261228-1733-0019_refill_v5_tightwidth_entrytime_midedge.csv"
V5DIR = os.path.join(WORK, "v5")

NUMCOLS = ["yes_ask", "no_ask", "yes_bid", "no_bid", "y", "depth", "sigma_ratio",
           "model_p_hist", "main_line_rank", "line_num", "minutes_to_tip", "spread"]

GLOBAL_LEDGERS = [
    FR / "FBQ-FS-20261228-1733-0019_variant_ledger.csv",          # V01-V53
    FR / "FBQ-FS-20261228-1733-0019_variant_ledger_v2.csv",       # V54-V59
    FR / "fbq_fs_20261228_1733_0019_work/refill/variant_ledger_v3.csv",  # V60-V80
    FR / "FBQ-FS-20261228-1733-0019_variant_ledger_v4.csv",       # V81-V101
]


def width(d):
    return pd.to_numeric(d["yes_ask"], errors="coerce") - pd.to_numeric(d["yes_bid"], errors="coerce")


def yes_mid(d):
    return (pd.to_numeric(d["yes_bid"], errors="coerce") +
            pd.to_numeric(d["yes_ask"], errors="coerce")) / 2.0


def near(d):
    return d["bucket"] == "near"


def near_tight(d):
    return near(d) & (width(d) <= 0.015)


def near_spread_tight(d):
    return near_tight(d) & (d["market_type"] == "spread")


def near_total_tight(d):
    return near_tight(d) & (d["market_type"] == "total")


def near_wide(d):
    return near(d) & (width(d) >= 0.015)


def near_late(d):
    return near(d) & (pd.to_numeric(d["minutes_to_tip"], errors="coerce") <= 45)


def near_far_entry(d):
    return near(d) & (pd.to_numeric(d["minutes_to_tip"], errors="coerce") >= 55)


def near_midband(d):
    return near(d) & yes_mid(d).between(0.45, 0.55)


def ladder(d):
    return d["market_type"].isin(["spread", "total"]) & (pd.to_numeric(d["depth"], errors="coerce") >= 1)


def model_mid_yes(d):
    return ladder(d) & d["model_p_hist"].notna() & ((d["model_p_hist"] - yes_mid(d)) >= 0.03)


def model_mid_no(d):
    return ladder(d) & d["model_p_hist"].notna() & ((yes_mid(d) - d["model_p_hist"]) >= 0.03)


def near_spread_sig_tight(d):
    return near_spread_tight(d) & (pd.to_numeric(d["sigma_ratio"], errors="coerce") >= 1.25)


def near_tight_late(d):
    return near_tight(d) & (pd.to_numeric(d["minutes_to_tip"], errors="coerce") <= 45)


SPECS = [
    ("V102", "static", "no", "near & width(yes_ask-yes_bid)<=1c tight", near_tight),
    ("V103", "static", "no", "near & width>=2c wide (contrast)", near_wide),
    ("V104", "static", "no", "near & spread & tight<=1c", near_spread_tight),
    ("V105", "static", "no", "near & total & tight<=1c", near_total_tight),
    ("V106", "static", "no", "near & minutes_to_tip<=45 (near tip)", near_late),
    ("V107", "static", "no", "near & minutes_to_tip>=55 (far entry)", near_far_entry),
    ("V108", "static", "no", "near & yes_mid in [0.45,0.55]", near_midband),
    ("V109", "static", "yes", "near & yes_mid in [0.45,0.55]", near_midband),
    ("V110", "static", "yes", "ladder depth>=1 & model_p_hist-yes_mid>=0.03 (mid-edge)", model_mid_yes),
    ("V111", "static", "no", "ladder depth>=1 & yes_mid-model_p_hist>=0.03 (mid-edge)", model_mid_no),
    # V112 composite inserted in main()
    ("V113", "walk_forward", "no", "WF: near & tight<=1c (prior-ROI gate)", near_tight),
    ("V114", "walk_forward", "no", "WF: near & minutes_to_tip<=45 (prior-ROI gate)", near_late),
    ("V115", "walk_forward", "yes", "WF: model-vs-mid YES edge>=0.03 (prior-ROI gate)", model_mid_yes),
    ("V116", "walk_forward", "no", "WF: model-vs-mid NO edge>=0.03 (prior-ROI gate)", model_mid_no),
    # V117 composite WF inserted in main()
    ("V118", "walk_forward", "no", "WF: near & spread & sigma_ratio>=1.25 & tight<=1c", near_spread_sig_tight),
    ("V119", "walk_forward", "no", "WF: near & tight<=1c & minutes_to_tip<=45", near_tight_late),
]


def composite_legs(d):
    """One decision rule: sigma>=1.25 -> buy NO; sigma<=0.75 -> buy YES.
    Returns legs with per-leg ask/hit/fee for the chosen side."""
    sr = pd.to_numeric(d["sigma_ratio"], errors="coerce")
    base = ladder(d) & sr.notna() & d["y"].notna()
    out = []
    hi = d[base & (sr >= 1.25)]
    lo = d[base & (sr <= 0.75)]
    if len(hi):
        out.append(R.apply_side(hi, "no"))
    if len(lo):
        out.append(R.apply_side(lo, "yes"))
    if not out:
        return d.iloc[0:0].copy()
    return pd.concat(out, ignore_index=True)


def wf_composite(df):
    dates = sorted(df["sd"].unique())
    picked = []
    for i, dte in enumerate(dates):
        prior = df[df["sd"] < dte]
        if i < R.MIN_PRIOR_DATES or len(prior) < R.MIN_PRIOR_ROWS:
            continue
        plegs = composite_legs(prior)
        if len(plegs) < 30:
            continue
        proi = (plegs["hit"] - plegs["ask"] - plegs["fee"]) / plegs["ask"]
        if not (proi.mean() > 0):
            continue
        clegs = composite_legs(df[df["sd"] == dte])
        if len(clegs):
            picked.append(clegs)
    if not picked:
        return df.iloc[0:0].copy()
    return pd.concat(picked, ignore_index=True)


def load_panel():
    df = pd.read_parquet(PANEL)
    for c in NUMCOLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    assert "translated_main_fair" not in df.columns, "synthetic ask column present"
    assert str(df["sd"].max()) <= "2026-12-26", "holdout breach by ET slate date"
    g = df[df["y"].notna()]
    for c in ["yes_ask", "no_ask", "yes_bid", "no_bid"]:
        assert g[c].notna().all() and (g[c] > 0).all() and (g[c] < 1).all(), c
    # width identity check: panel 'spread' should equal yes_ask-yes_bid
    wdiff = (g["spread"] - (g["yes_ask"] - g["yes_bid"])).abs()
    return df, float(wdiff.max())


def eval_trades(trades):
    mres = R.leg_metrics(trades)
    late = trades[trades["sd"] >= LATE_CUT] if len(trades) else trades
    mlate = R.leg_metrics(late)
    return mres, mlate


def make_row(vid, kind, side, rule, trades, note=""):
    mres, mlate = eval_trades(trades)
    return dict(
        variant_id=vid, family=FAMILY, study=STUDY, kind=kind, side=side,
        rule=rule, fit_params={}, sample="entry_panel.parquet", note=note or rule,
        n=mres["n"], games=mres["games"], dates=mres["dates"],
        ask=mres["ask"], hit=mres["hit"], overpricing=mres["overpricing"],
        fee=mres["fee"], roi=mres["roi"],
        cluster_t_date=mres["cluster_t_date"], cluster_t_game=mres["cluster_t_game"],
        roi_boot95_date=mres["roi_boot95_date"], p_value=mres["p_value"],
        n_late=mlate["n"], dates_late=mlate["dates"], roi_late=mlate["roi"],
        cluster_t_date_late=mlate["cluster_t_date"])


def add_verdicts(results, pvals_all_for_global):
    q_batt, h_batt = R.adjust([r["p_value"] for r in results])
    q_glob, _ = R.adjust(pvals_all_for_global)
    n_prior = len(pvals_all_for_global) - len(results)
    for j, r in enumerate(results):
        r["q_value_bh"] = q_batt[j]
        r["p_value_holm"] = h_batt[j]
        r["q_global_bh"] = q_glob[n_prior + j]
        roi, t = r["roi"], r["cluster_t_date"]
        if roi is None or not np.isfinite(roi):
            r["verdict"] = "NO BETS"
        elif r["n"] < 30 or (r["dates"] or 0) < 6:
            r["verdict"] = "INSUFFICIENT SAMPLE"
        elif roi > 0 and t is not None and t >= 3.0 and r["q_global_bh"] is not None and r["q_global_bh"] < 0.05:
            r["verdict"] = "CANDIDATE (promotion bar met)"
        elif roi > 0:
            r["verdict"] = "POSITIVE but not significant"
        else:
            r["verdict"] = "NO EDGE"


def load_prior_pvals():
    # v2 ledger is cumulative (V01-V59, duplicating V01-V53 with identical p);
    # dedupe by variant_id, first occurrence wins -> 101 unique priors.
    seen, ps, ids = set(), [], []
    for path in GLOBAL_LEDGERS:
        t = pd.read_csv(path)
        for vid, p in zip(t["variant_id"], t["p_value"]):
            if vid in seen:
                continue
            seen.add(vid)
            ids.append(vid)
            ps.append(None if pd.isna(p) else float(p))
    return ids, ps


def diag_v5(df):
    """Calibration diagnostics for the new conditioning variables (near rungs):
    width tight/wide x side, entry-time band x side, plus mid-edge buckets."""
    rows = []
    near_df = df[near(df) & df["y"].notna()]
    groups = {
        "near|tight<=1c": near_tight(near_df),
        "near|wide>=2c": near_wide(near_df),
        "near|mtt<=45": near_late(near_df),
        "near|mtt>=55": near_far_entry(near_df),
        "near|midband": near_midband(near_df),
    }
    for label, m in groups.items():
        sub = near_df[m]
        for side in ("yes", "no"):
            mm = R.leg_metrics(R.apply_side(sub, side)) if len(sub) else R.leg_metrics(sub)
            rows.append(dict(cell=label, side=side, n=mm["n"], ask=mm["ask"], hit=mm["hit"],
                             overpricing=mm["overpricing"], fee=mm["fee"], roi=mm["roi"],
                             t=mm["cluster_t_date"], dates=mm["dates"]))
    # model-vs-mid edge buckets on ladder rows: realized YES hit vs mid
    lad = df[ladder(df) & df["model_p_hist"].notna() & df["y"].notna()].copy()
    lad["edge"] = lad["model_p_hist"] - yes_mid(lad)
    buckets = []
    for lo, hi, lab in [(-9, -0.05, "edge<=-0.05"), (-0.05, -0.03, "-0.05<edge<-0.03"),
                        (-0.03, 0.0, "-0.03<=edge<0"), (0.0, 0.03, "0<=edge<0.03"),
                        (0.03, 0.05, "0.03<=edge<0.05"), (0.05, 9, "edge>=0.05")]:
        sub = lad[(lad["edge"] >= lo) & (lad["edge"] < hi)]
        if len(sub):
            buckets.append(dict(bucket=lab, n=int(len(sub)),
                                mean_edge=float(sub["edge"].mean()),
                                mean_mid=float(yes_mid(sub).mean()),
                                hit=float(sub["y"].mean()),
                                hit_minus_mid=float(sub["y"].mean() - yes_mid(sub).mean())))
    return dict(width_identity_max_abs_diff=None, cells=rows, model_mid_edge_buckets=buckets,
                lad_n=int(len(lad)))


def main():
    for target in [LEDGER, os.path.join(V5DIR, "variant_results_v5.json"),
                   os.path.join(V5DIR, "diag_v5.json")]:
        if os.path.exists(target):
            raise SystemExit(f"NO-OVERWRITE guard: refusing existing target {target}")
    df, wmax = load_panel()
    results = []
    for vid, kind, side, rule, mask in SPECS:
        if vid == "V113":
            results.append(make_row("V112", "static", "yes+no",
                                    "composite shape decision: sigma_ratio>=1.25 -> NO; "
                                    "sigma_ratio<=0.75 -> YES (spread+total, depth>=1)",
                                    composite_legs(df),
                                    note="single decision-rule variant (both trigger legs pooled)"))
        sl = side.lower()
        if kind == "static":
            sub = df[mask(df) & df["y"].notna()]
            trades = R.apply_side(sub, sl) if len(sub) else sub
        else:
            trades = R.wf_mask_rule(df, mask, sl)
            trades = R.apply_side(trades, sl) if len(trades) else trades
        results.append(make_row(vid, kind, side, rule, trades))
        if vid == "V116":
            results.append(make_row("V117", "walk_forward", "yes+no",
                                    "WF composite shape decision (prior composite-ROI gate)",
                                    wf_composite(df),
                                    note="expanding window; gate on prior pooled composite ROI>0"))
    results.sort(key=lambda r: int(r["variant_id"][1:]))

    prior_ids, prior_ps = load_prior_pvals()
    add_verdicts(results, prior_ps + [r["p_value"] for r in results])

    os.makedirs(V5DIR, exist_ok=True)
    cols = ["variant_id", "family", "study", "kind", "side", "rule", "fit_params",
            "sample", "note", "n", "games", "dates", "ask", "hit", "overpricing",
            "fee", "roi", "cluster_t_date", "cluster_t_game", "roi_boot95_date",
            "p_value", "q_value_bh", "p_value_holm", "n_late", "dates_late",
            "roi_late", "cluster_t_date_late", "verdict", "q_global_bh"]
    out = pd.DataFrame([{c: r.get(c) for c in cols} for r in results])
    out.to_csv(LEDGER, index=False)
    with open(os.path.join(V5DIR, "variant_results_v5.json"), "w") as f:
        json.dump(results, f, indent=1, default=str)
    diag = diag_v5(df)
    diag["width_identity_max_abs_diff"] = wmax
    with open(os.path.join(V5DIR, "diag_v5.json"), "w") as f:
        json.dump(diag, f, indent=1, default=str)

    summary = dict(
        study=STUDY, family=FAMILY, variants=len(results),
        prior_variants=len(prior_ids), prior_ids_range=[prior_ids[0], prior_ids[-1]],
        by_verdict={v: sum(1 for r in results if r["verdict"] == v)
                    for v in sorted({r["verdict"] for r in results})},
        n_positive=sum(1 for r in results if r["roi"] is not None and np.isfinite(r["roi"]) and r["roi"] > 0),
        n_bh_sig_global=sum(1 for r in results if r["q_global_bh"] is not None and r["q_global_bh"] < 0.05),
        n_bh_sig_battery=sum(1 for r in results if r["q_value_bh"] is not None and r["q_value_bh"] < 0.05),
        n_candidates=sum(1 for r in results if r["verdict"] == "CANDIDATE (promotion bar met)"),
        panel_rows=int(len(df)), panel_games=int(df["game_key"].nunique()),
        panel_dates=int(df["sd"].nunique()), max_sd=str(df["sd"].max()),
        graded=int(df["y"].notna().sum()),
        width_identity_max_abs_diff=wmax,
        synthetic_ask_used=False,
        outputs=[str(LEDGER), os.path.join(V5DIR, "variant_results_v5.json"),
                 os.path.join(V5DIR, "diag_v5.json")])
    print(json.dumps(summary, indent=1))
    for r in results:
        print(r["variant_id"], r["kind"], r["side"], "n=", r["n"], "dates=", r["dates"],
              "roi=", None if r["roi"] is None else round(r["roi"], 4),
              "t=", None if r["cluster_t_date"] is None else round(r["cluster_t_date"], 2),
              "q_glob=", None if r["q_global_bh"] is None else round(r["q_global_bh"], 4),
              r["verdict"])


if __name__ == "__main__":
    main()
