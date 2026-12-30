#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0019 refill — new walk-forward variants for game_lines_spread_total.

Research only. Read-only inputs (entry_panel.parquet from build_panel.py). All outputs
under research/freebuff_runs/fbq_fs_20261228-1733-0019_work/refill/.

Adds 6 new variants (V54-V59) to the existing 53-variant battery and recomputes
BH/Holm across ALL 59 variants so the multiple-testing ledger stays consistent.

New variants:
  V54 walk_forward NO  shape sigma_ratio >= 1+0.25, depth>=1, spread+total,
                        date-by-date OOS, sigma_hist fixed pre-12-01 (tau pre-registered
                        from 0019's V38), prior-roi gate per date.
  V55 walk_forward NO  same as V54 but spread only.
  V56 static     NO  near & spread & depth==1 (adjacent near rung, inverse side).
  V57 static     NO  near & spread & depth in 2..5 (further near rungs, inverse side).
  V58 walk_forward NO  near & spread & depth>=1 & sigma_ratio >= 1+0.10, prior-roi gate.
  V59 static     NO  near & total & depth>=1 (near-total inverse side).

Metric conventions identical to run_variants.py:
  fee(p) = ceil(0.07*p*(1-p)*100 - 1e-12)/100
  leg roi = (hit - ask - fee)/ask
  cluster-robust t by slate_date and by game_key; B=1500 date bootstrap CI.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
WORK = FR / "fbq_fs_20261228_1733_0019_work"
PANEL = WORK / "entry_panel.parquet"
LEDGER_V1 = FR / "FBQ-FS-20261228-1733-0019_variant_ledger.csv"
OUT_DIR = WORK / "refill"
LEDGER_V2 = FR / "FBQ-FS-20261228-1733-0019_variant_ledger_v2.csv"

STUDY = "FBQ-FS-20261228-1733-0019"
FAMILY = "game_lines_spread_total"
SEED = 20261228
LATE_CUT = "2026-12-13"
MIN_PRIOR_DATES = 6
MIN_PRIOR_ROWS = 200

sys.path.insert(0, str(WORK))
import run_variants as rv  # noqa: E402


def late_mask(trades):
    return trades[trades["sd"] >= LATE_CUT] if len(trades) else trades


def add(results, vid, kind, side, trades, sample, note, fit="none"):
    m = rv.leg_metrics(trades)
    ml = rv.leg_metrics(late_mask(trades))
    results.append(dict(
        variant_id=vid, family=FAMILY, study=STUDY, kind=kind, side=side,
        rule="", fit_params=fit, sample=sample, note=note,
        n=m["n"], games=m["games"], dates=m["dates"],
        ask=m["ask"], hit=m["hit"], overpricing=m["overpricing"],
        fee=m["fee"], roi=m["roi"], cluster_t_date=m["cluster_t_date"],
        cluster_t_game=m["cluster_t_game"],
        roi_boot95_date=m["roi_boot95_date"], p_value=m["p_value"],
        n_late=ml["n"], dates_late=ml["dates"], roi_late=ml["roi"],
        cluster_t_date_late=ml["cluster_t_date"],
    ))


def wf_mask(df, mask_fn, side):
    """Date-by-date OOS with prior-roi gate; sigma_hist fixed pre-12-01 (no refit)."""
    dates = sorted(df["sd"].unique())
    picked = []
    for i, d in enumerate(dates):
        prior = df[df["sd"] < d]
        if i < MIN_PRIOR_DATES or len(prior) < MIN_PRIOR_ROWS:
            continue
        psel = prior[mask_fn(prior) & prior["y"].notna()]
        if len(psel) < 30:
            continue
        if not (rv.roi_col(psel, side).mean() > 0):
            continue
        cur = df[df["sd"] == d]
        csel = cur[mask_fn(cur) & cur["y"].notna()]
        if len(csel):
            picked.append(csel)
    if not picked:
        return df.iloc[0:0].copy()
    return pd.concat(picked, ignore_index=True)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(PANEL)
    assert str(df["sd"].max()) <= "2026-12-26", "holdout breach"
    assert str(df["sd"].min()) >= "2026-12-03"

    # ---- load v1 ledger rows ----
    v1 = pd.read_csv(LEDGER_V1, dtype={"variant_id": str})
    v1_records = v1.to_dict("records")

    results = []

    shape_st = lambda d: (d["depth"] >= 1) & d["sigma_ratio"].notna() & \
        d["market_type"].isin(["spread", "total"]) & (d["sigma_ratio"] >= 1.25)
    shape_sp = lambda d: (d["depth"] >= 1) & d["sigma_ratio"].notna() & \
        (d["market_type"] == "spread") & (d["sigma_ratio"] >= 1.25)
    near_sp_110 = lambda d: (d["bucket"] == "near") & (d["market_type"] == "spread") \
        & (d["depth"] >= 1) & d["sigma_ratio"].notna() & (d["sigma_ratio"] >= 1.10)

    add(results, "V54", "walk_forward", "no",
        rv.apply_side(wf_mask(df, shape_st, "no"), "no"), "oos",
        "shape sigma_ratio>=1+0.25 (tau pre-registered from v1 V38), depth>=1, spread+total; "
        "date-by-date OOS; sigma_hist fixed pre-12-01 (no refit); prior-roi gate per date",
        fit="prior dates")
    add(results, "V55", "walk_forward", "no",
        rv.apply_side(wf_mask(df, shape_sp, "no"), "no"), "oos",
        "shape sigma_ratio>=1+0.25 (tau pre-registered), depth>=1, spread only; "
        "date-by-date OOS; sigma_hist fixed pre-12-01; prior-roi gate per date",
        fit="prior dates")
    add(results, "V58", "walk_forward", "no",
        rv.apply_side(wf_mask(df, near_sp_110, "no"), "no"), "oos",
        "near & spread & depth>=1 & sigma_ratio>=1+0.10; date-by-date OOS; prior-roi gate per date",
        fit="prior dates")

    add(results, "V56", "static", "no",
        rv.apply_side(df[(df["bucket"] == "near") & (df["market_type"] == "spread") &
                         (df["depth"] == 1) & df["y"].notna()], "no"), "full",
        "near spread depth==1 (adjacent rung), NO side; no fitted parameters",
        fit="none")
    add(results, "V57", "static", "no",
        rv.apply_side(df[(df["bucket"] == "near") & (df["market_type"] == "spread") &
                         (df["depth"] >= 2) & (df["depth"] <= 5) & df["y"].notna()], "no"), "full",
        "near spread depth 2..5, NO side; no fitted parameters",
        fit="none")
    add(results, "V59", "static", "no",
        rv.apply_side(df[(df["bucket"] == "near") & (df["market_type"] == "total") &
                         (df["depth"] >= 1) & df["y"].notna()], "no"), "full",
        "near total depth>=1, NO side; no fitted parameters",
        fit="none")

    # ---- combine v1 + new and recompute BH/Holm across ALL 59 ----
    pvals = [r["p_value"] for r in v1_records] + [r["p_value"] for r in results]
    q, h = rv.adjust(pvals)

    def verdict(r):
        roi = r["roi"]; t = r["cluster_t_date"]; qi = r["q_value_bh"]
        if r["kind"] == "control":
            return "CONTROL (expected negative)"
        if roi is None or not np.isfinite(roi):
            return "NO BETS"
        if r["n"] < 30 or (r["dates"] or 0) < 6:
            return "INSUFFICIENT SAMPLE"
        if roi > 0 and t is not None and t >= 3.0 and qi is not None and qi < 0.05:
            return "CANDIDATE (promotion bar met)"
        if roi > 0 and qi is not None and qi < 0.05:
            return "POSITIVE, below t>=3 bar"
        if roi > 0:
            return "POSITIVE, not significant"
        return "NO EDGE"

    for r, qi, hi in zip(v1_records, q[:len(v1_records)], h[:len(v1_records)]):
        r["q_value_bh"] = qi; r["p_value_holm"] = hi; r["verdict"] = verdict(r)
    for r, qi, hi in zip(results, q[len(v1_records):], h[len(v1_records):]):
        r["q_value_bh"] = qi; r["p_value_holm"] = hi; r["verdict"] = verdict(r)

    all_rows = [dict(r) for r in v1_records] + [dict(r) for r in results]
    out = pd.DataFrame(all_rows)
    out.to_csv(LEDGER_V2, index=False)
    (OUT_DIR / "variant_results_v2.json").write_text(json.dumps(all_rows, indent=1, default=str))

    print(json.dumps(dict(
        variants_total=int(len(out)), variants_new=6,
        verdicts=out["verdict"].value_counts().to_dict(),
        bh_q_le_005=int(out["q_value_bh"].apply(
            lambda x: x is not None and np.isfinite(x) and x <= 0.05).sum()),
        positive=int(out["roi"].apply(
            lambda x: x is not None and np.isfinite(x) and x > 0).sum()),
        candidates=int((out["verdict"] == "CANDIDATE (promotion bar met)").sum()),
    ), indent=1, default=str))
    print("\nNew variants (V54-V59):")
    cols = ["variant_id", "kind", "side", "n", "dates", "roi", "cluster_t_date",
            "p_value", "q_value_bh", "verdict"]
    new = out[out["variant_id"].isin([f"V{i}" for i in range(54, 60)])]
    print(new.sort_values("variant_id")[cols].to_string(index=False))
    print("\nwrote", LEDGER_V2)


if __name__ == "__main__":
    main()
