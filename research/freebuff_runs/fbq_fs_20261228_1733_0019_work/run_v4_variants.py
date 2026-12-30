#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0019 v4 — sport-ALL pooled near-miss / inverse-side variants.

Research only. Reads the existing entry panel (read-only). New variants target,
with sport ALL (no sport filter):
  - near-miss bucket rows (bucket=='near') on both sides, pooled over sports
  - the immediate adjacent rung (main_line_rank==2) on both sides
  - near-miss NO side with cheap (no_ask<=0.40) / expensive (no_ask>=0.60) asks
  - shape rule on spread rows (sigma_ratio>=1.25 -> NO; sigma_ratio<=0.75 -> YES)
  - walk-forward (expanding window, prior-ROI gate) versions of the above

Evaluation conventions copied from run_variants.py (v1):
  fee(p)   = ceil(0.07*p*(1-p)*100 - 1e-12)/100
  leg roi  = (hit - ask - fee)/ask
  p_value  = two-sided t on per-leg ROI clustered by ET slate date
Outputs (new files only):
  - research/freebuff_runs/FBQ-FS-20261228-1733-0019_variant_ledger_v4.csv
  - research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v4/variant_results_v4.json
  - research/freebuff_runs/fbq_fs_20261228_1733_0019_work/v4/diag_nearmiss.json
"""
from __future__ import annotations

import itertools
import json
import os
import sys

import numpy as np
import pandas as pd

WORK = os.path.dirname(os.path.abspath(__file__))
if WORK not in sys.path:
    sys.path.insert(0, WORK)
import run_variants as R

FR = R.FR
PANEL = os.path.join(WORK, "entry_panel.parquet")
STUDY = "FBQ-FS-20261228-1733-0019"
FAMILY = "game_lines_spread_total"
LATE_CUT = "2026-12-13"
LEDGER = FR / "FBQ-FS-20261228-1733-0019_variant_ledger_v4.csv"
V4DIR = os.path.join(WORK, "v4")

NUMCOLS = ["yes_ask", "no_ask", "yes_bid", "no_bid", "y", "depth", "sigma_ratio",
           "model_p_hist", "main_line_rank", "line_num"]


def near_spread(d):
    return (d["market_type"] == "spread") & (d["bucket"] == "near")


def near_total(d):
    return (d["market_type"] == "total") & (d["bucket"] == "near")


def near_pooled(d):
    return d["bucket"] == "near"


def rank2(d):
    return d["main_line_rank"] == 2


def near_spread_lo(d):
    return near_spread(d) & (d["no_ask"] <= 0.40)


def near_spread_hi(d):
    return near_spread(d) & (d["no_ask"] >= 0.60)


def near_total_lo(d):
    return near_total(d) & (d["no_ask"] <= 0.40)


def near_total_hi(d):
    return near_total(d) & (d["no_ask"] >= 0.60)


def spread_sig_hi(d):
    return (d["market_type"] == "spread") & (d["sigma_ratio"] >= 1.25)


def spread_sig_lo(d):
    return (d["market_type"] == "spread") & (d["sigma_ratio"] <= 0.75)


def near_spread_sig_hi(d):
    return near_spread(d) & (d["sigma_ratio"] >= 1.25)


SPECS = [
    ("V81", "static", "NO", "near & spread (sport ALL, near-miss rung)", near_spread),
    ("V82", "static", "YES", "near & spread (sport ALL, near-miss rung)", near_spread),
    ("V83", "static", "NO", "near & total (sport ALL, near-miss rung)", near_total),
    ("V84", "static", "YES", "near & total (sport ALL, near-miss rung)", near_total),
    ("V85", "static", "NO", "near (spread+total pooled)", near_pooled),
    ("V86", "static", "YES", "near (spread+total pooled)", near_pooled),
    ("V87", "static", "NO", "main_line_rank==2 (adjacent-to-main rung)", rank2),
    ("V88", "static", "YES", "main_line_rank==2 (adjacent-to-main rung)", rank2),
    ("V89", "static", "NO", "near & spread & no_ask<=0.40 (cheap NO)", near_spread_lo),
    ("V90", "static", "NO", "near & spread & no_ask>=0.60 (expensive NO)", near_spread_hi),
    ("V91", "static", "NO", "near & total & no_ask<=0.40 (cheap NO)", near_total_lo),
    ("V92", "static", "NO", "near & total & no_ask>=0.60 (expensive NO)", near_total_hi),
    ("V93", "static", "NO", "spread & sigma_ratio>=1.25 (shape high)", spread_sig_hi),
    ("V94", "static", "YES", "spread & sigma_ratio<=0.75 (shape low)", spread_sig_lo),
    ("V95", "static", "NO", "near & spread & sigma_ratio>=1.25", near_spread_sig_hi),
    ("V96", "walk_forward", "NO", "WF: near & spread (prior-ROI gate)", near_spread),
    ("V97", "walk_forward", "NO", "WF: near & total (prior-ROI gate)", near_total),
    ("V98", "walk_forward", "NO", "WF: near (spread+total pooled)", near_pooled),
    ("V99", "walk_forward", "YES", "WF: near & spread (prior-ROI gate)", near_spread),
    ("V100", "walk_forward", "YES", "WF: near & total (prior-ROI gate)", near_total),
    ("V101", "walk_forward", "NO", "WF: spread & sigma_ratio>=1.25", spread_sig_hi),
]


def load_panel():
    df = pd.read_parquet(PANEL)
    for c in NUMCOLS:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    assert "translated_main_fair" not in df.columns, "synthetic ask column present"
    assert str(df["sd"].max()) <= "2026-12-26", "holdout breach"
    return df


def eval_variant(df, vid, kind, side, rule, mask):
    side = side.lower()
    if kind == "static":
        m = mask(df)
        sub = df[m & df["y"].notna()]
        trades = R.apply_side(sub, side) if len(sub) else sub
    else:
        trades = R.wf_mask_rule(df, mask, side)
        trades = R.apply_side(trades, side) if len(trades) else trades
    mres = R.leg_metrics(trades)
    late = trades[trades["sd"] >= LATE_CUT] if len(trades) else trades
    mlate = R.leg_metrics(late)
    return dict(
        variant_id=vid, family=FAMILY, study=STUDY, kind=kind, side=side,
        rule=rule, fit_params={}, sample="entry_panel.parquet", note=rule,
        n=mres["n"], games=mres["games"], dates=mres["dates"],
        ask=mres["ask"], hit=mres["hit"], overpricing=mres["overpricing"],
        fee=mres["fee"], roi=mres["roi"],
        cluster_t_date=mres["cluster_t_date"], cluster_t_game=mres["cluster_t_game"],
        roi_boot95_date=mres["roi_boot95_date"], p_value=mres["p_value"],
        n_late=mlate["n"], dates_late=mlate["dates"], roi_late=mlate["roi"],
        cluster_t_date_late=mlate["cluster_t_date"],
    )


def boot_str(v):
    if v is None:
        return None
    lo, hi = v
    return None if lo is None else f"{lo:.4f},{hi:.4f}"


def add_verdicts(results):
    pvals = [r["p_value"] for r in results]
    q, h = R.adjust(pvals)
    for r, qi, hi in zip(results, q, h):
        r["q_value_bh"] = qi
        r["p_value_holm"] = hi
        roi, t = r["roi"], r["cluster_t_date"]
        if roi is None or not np.isfinite(roi):
            r["verdict"] = "NO BETS"
        elif r["n"] < 30 or (r["dates"] or 0) < 6:
            r["verdict"] = "INSUFFICIENT SAMPLE"
        elif roi > 0 and t is not None and t >= 3.0 and qi is not None and qi < 0.05:
            r["verdict"] = "CANDIDATE (promotion bar met)"
        elif roi > 0:
            r["verdict"] = "POSITIVE but not significant"
        else:
            r["verdict"] = "NO EDGE"


def diag_nearmiss(df):
    """Per-cell (market x bucket) calibration and YES/NO inverse-side asymmetry,
    plus the adjacent-to-main rung (main_line_rank==2)."""
    rows = []
    cells = [(mt, b) for mt, b in itertools.product(["spread", "total"], ["main", "near", "far"])]
    cell_roi = {}
    for mt, b in cells:
        sub = df[(df["market_type"] == mt) & (df["bucket"] == b) & df["y"].notna()]
        per_side = {}
        for side in ("yes", "no"):
            g = R.apply_side(sub, side)
            mm = R.leg_metrics(g)
            per_side[side] = mm
            rows.append(dict(market_type=mt, bucket=b, side=side, n=mm["n"],
                             ask=mm["ask"], hit=mm["hit"],
                             overpricing=mm["overpricing"], fee=mm["fee"],
                             roi=mm["roi"], t=mm["cluster_t_date"],
                             dates=mm["dates"]))
        if len(sub):
            cell_roi[(mt, b)] = (per_side["yes"]["roi"], per_side["no"]["roi"],
                                  per_side["yes"]["overpricing"],
                                  per_side["no"]["overpricing"])
    rank2sub = df[(df["main_line_rank"] == 2) & df["y"].notna()]
    for side in ("yes", "no"):
        g = R.apply_side(rank2sub, side)
        mm = R.leg_metrics(g)
        rows.append(dict(market_type="spread/total", bucket="near(rank2)", side=side,
                         n=mm["n"], ask=mm["ask"], hit=mm["hit"],
                         overpricing=mm["overpricing"], fee=mm["fee"],
                         roi=mm["roi"], t=mm["cluster_t_date"], dates=mm["dates"]))
    inv = {}
    for k, (ry, rn, oy, on) in cell_roi.items():
        inv[f"{k[0]}|{k[1]}"] = dict(roi_diff=rn - ry, overpricing_diff=on - oy)
    return dict(rows=rows, inverse=inv)


def main():
    df = load_panel()
    # sanity: real Kalshi asks only, valid bid/ask ranges
    g = df[df["y"].notna()]
    for c in ["yes_ask", "no_ask"]:
        assert g[c].notna().all() and (g[c] > 0).all() and (g[c] < 1).all(), c

    results = []
    for vid, kind, side, rule, mask in SPECS:
        r = eval_variant(df, vid, kind, side, rule, mask)
        results.append(r)
        print(vid, side, "n=", r["n"], "roi=", None if r["roi"] is None else round(r["roi"], 4),
              "t=", r["cluster_t_date"], "p=", r["p_value"])
    add_verdicts(results)

    os.makedirs(V4DIR, exist_ok=True)
    cols = ["variant_id", "family", "study", "kind", "side", "rule", "fit_params",
            "sample", "note", "n", "games", "dates", "ask", "hit", "overpricing",
            "fee", "roi", "cluster_t_date", "cluster_t_game", "roi_boot95_date",
            "p_value", "q_value_bh", "p_value_holm", "n_late", "dates_late",
            "roi_late", "cluster_t_date_late", "verdict"]
    out = pd.DataFrame([{c: r.get(c) for c in cols} for r in results])
    out.to_csv(LEDGER, index=False)
    with open(os.path.join(V4DIR, "variant_results_v4.json"), "w") as f:
        json.dump(results, f, indent=1, default=str)
    diag = diag_nearmiss(df)
    with open(os.path.join(V4DIR, "diag_nearmiss.json"), "w") as f:
        json.dump(diag, f, indent=1, default=str)

    n_cand = sum(1 for r in results if r["verdict"] == "CANDIDATE (promotion bar met)")
    n_pos = sum(1 for r in results if r["roi"] is not None and np.isfinite(r["roi"]) and r["roi"] > 0)
    n_bh = sum(1 for r in results if r["q_value_bh"] is not None and np.isfinite(r["q_value_bh"]) and r["q_value_bh"] < 0.05)
    summary = dict(
        study=STUDY, family=FAMILY, variants=len(results),
        by_verdict={v: sum(1 for r in results if r["verdict"] == v)
                    for v in sorted({r["verdict"] for r in results})},
        n_positive=n_pos, n_bh_sig=n_bh, n_candidates=n_cand,
        panel_rows=int(len(df)), panel_games=int(df["game_key"].nunique()),
        panel_dates=int(df["sd"].nunique()),
        max_sd=str(df["sd"].max()),
        synthetic_ask_used=False,
        outputs=[str(LEDGER), os.path.join(V4DIR, "variant_results_v4.json"),
                 os.path.join(V4DIR, "diag_nearmiss.json")],
    )
    print(json.dumps(summary, indent=1))
    print("diag cells:")
    for row in diag["rows"]:
        print(row)


if __name__ == "__main__":
    main()
