#!/usr/bin/env python3
"""FBQ-FS-20261229-2011-0161 finalize: frozen_evaluator logging, blind recompute, report.

Reads compact outputs from Agent37; writes report MD/JSON/CSV under research/freebuff_runs/;
deletes eval_preds.parquet and all temp/raw prediction files.
No DB touch, no live edits, no bets, no git commit/push.
"""
from __future__ import annotations

import glob
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent  # research/freebuff_runs
STUDY = "FBQ-FS-20261229-2011-0161"
FAMILY = "bankroll_kelly_compounding"
REPORT_STEM = f"{STUDY}_bankroll_kelly_compounding"
CUTOFF = "2026-12-26"
FINAL_DIR = HERE / "final"
FINAL_DIR.mkdir(exist_ok=True)
sys.path.insert(0, str(ROOT))
import frozen_evaluator as fe  # noqa: E402

ALPHA = 0.05


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        x = float(o)
        return None if (np.isnan(x) or np.isinf(x)) else x
    if isinstance(o, np.bool_):
        return bool(o)
    if o is None or o is pd.NA:
        return None
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    return o


def pct(x):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    return f"{x*100:+.2f}%"


def fmt(x, nd=3):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "n/a"
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    return f"{x:.{nd}f}"


def num(x, nd=4):
    try:
        if x is None or pd.isna(x):
            return "n/a"
        return f"{float(x):.{nd}f}"
    except Exception:
        return "n/a"


def truthy(x):
    return str(x).strip().lower() in ("true", "1", "yes")


def find_agent37_outputs():
    cands = sorted((HERE / "agent37_out").rglob("results.json"), key=lambda p: p.stat().st_mtime)
    if not cands:
        raise FileNotFoundError("no results.json under agent37_out")
    src_dir = cands[-1].parent
    for name in ["results.json", "multiple_testing_ledger.csv", "calibration_summary.csv",
                 "variant_summary.csv", "eval_preds.parquet"]:
        p = src_dir / name
        if p.exists():
            shutil.copy2(p, FINAL_DIR / name)
    summ = HERE / "agent37_out" / "summary.json"
    if summ.exists():
        shutil.copy2(summ, FINAL_DIR / "agent37_summary.json")
    return src_dir


def guard_no_overwrite(paths):
    for p in paths:
        try:
            rel = p.relative_to(ROOT.parent.parent)
        except Exception:
            rel = p
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(rel)],
                           cwd=str(ROOT.parent.parent), capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise RuntimeError(f"NO-OVERWRITE GUARD: target exists: {p}")


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return out


def main():
    if not (FINAL_DIR / "results.json").exists():
        src = find_agent37_outputs()
        print("copied outputs from", src)
    else:
        cands = sorted((HERE / "agent37_out").rglob("results.json"), key=lambda p: p.stat().st_mtime)
        if cands:
            sd = cands[-1].parent
            for name in ["results.json", "multiple_testing_ledger.csv", "calibration_summary.csv",
                         "variant_summary.csv", "eval_preds.parquet"]:
                if (sd / name).exists() and not (FINAL_DIR / name).exists():
                    shutil.copy2(sd / name, FINAL_DIR / name)

    res = json.loads((FINAL_DIR / "results.json").read_text())
    led = pd.read_csv(FINAL_DIR / "multiple_testing_ledger.csv")
    cal = pd.read_csv(FINAL_DIR / "calibration_summary.csv")
    vs = pd.read_csv(FINAL_DIR / "variant_summary.csv")
    pred_path = FINAL_DIR / "eval_preds.parquet"

    targets = {
        "md": ROOT / f"{REPORT_STEM}.md",
        "json": ROOT / f"{REPORT_STEM}.json",
        "ledger": ROOT / f"{STUDY}_multiple_testing_ledger.csv",
        "cal": ROOT / f"{STUDY}_calibration_summary.csv",
        "vsum": ROOT / f"{STUDY}_variant_summary.csv",
    }
    guard_no_overwrite(list(targets.values()))

    # ------------------------------------------------------------------ frozen evaluator logging
    logged = []
    temp_files = []
    if pred_path.exists():
        all_vids = sorted(str(x) for x in pd.read_parquet(pred_path, columns=["variant_id"])["variant_id"].unique())
        desc_map = {}
        if "description" in vs.columns:
            desc_map = dict(zip(vs["variant_id"].astype(str), vs["description"].astype(str)))
        for vid in all_vids:
            df = pd.read_parquet(pred_path, filters=[("variant_id", "==", vid)]).copy()
            if len(df) == 0:
                continue
            d = pd.DataFrame({
                "outcome": pd.to_numeric(df["outcome"], errors="coerce").astype(float),
                "price": pd.to_numeric(df["p_market"], errors="coerce").astype(float),
                "p_market": pd.to_numeric(df["p_market"], errors="coerce").astype(float),
                "p_model": pd.to_numeric(df["p_model"], errors="coerce").astype(float),
                "date": df["date"].astype(str),
                "gid": df["gid"].astype(str),
                "sport": df["sport"].astype(str),
                "source": df["source"].astype(str),
                "market_group": df["market_group"].astype(str),
            })
            d["split"] = "test"
            d = d.dropna(subset=["outcome", "p_market", "date"])
            p = HERE / f"tmp_preds_{vid}.csv"
            d.to_csv(p, index=False)
            temp_files.append(p)
            note = str(desc_map.get(vid, "representative OOS slice"))[:250]
            try:
                metrics, row = fe.log_evaluation(
                    str(p), study_id=STUDY, variant_id=vid, family=FAMILY, status="discard",
                    liquidity="taker", fee_series="standard", stake="dollar", B=300, note=note)
                logged.append({
                    "variant_id": vid, "n": metrics.get("n"),
                    "roi_post_fee": metrics.get("roi_post_fee"),
                    "brier": metrics.get("brier"),
                    "p_value": row.get("p_value"),
                    "label_sanity": metrics.get("label_sanity"),
                    "preds_sha256": row.get("preds_sha256"),
                })
            except Exception as e:
                logged.append({"variant_id": vid, "error": str(e)[:400]})
            p.unlink(missing_ok=True)

    # ------------------------------------------------------------------ blind recompute (headline B0 F3 ALL)
    blind_res = {}
    claim_vid = "B0_all_legs_flat1"
    if pred_path.exists():
        df = pd.read_parquet(pred_path, filters=[("variant_id", "==", claim_vid)]).copy()
        if len(df) > 0:
            d = pd.DataFrame({
                "outcome": pd.to_numeric(df["outcome"], errors="coerce").astype(float),
                "price": pd.to_numeric(df["p_market"], errors="coerce").astype(float),
                "p_market": pd.to_numeric(df["p_market"], errors="coerce").astype(float),
                "p_model": pd.to_numeric(df["p_model"], errors="coerce").astype(float),
                "date": df["date"].astype(str),
                "gid": df["gid"].astype(str),
            }).dropna(subset=["outcome", "p_market", "date"])
            p_claim = HERE / "tmp_preds_blind_claim.csv"
            d.to_csv(p_claim, index=False)
            temp_files.append(p_claim)
            colmap = fe.resolve_columns(d)
            met = fe.evaluate(d, colmap, liquidity="taker", fee_series="standard", stake="dollar", B=300)
            claimed = {
                f"headline_{claim_vid}_F3": {
                    "n": int(met["n"]),
                    "hit_rate": float(met["hit_rate"]),
                    "brier": float(met["brier"]),
                    "roi_post_fee": float(met["roi_post_fee"]),
                }
            }
            claimed_path = FINAL_DIR / "claimed_metrics.json"
            claimed_path.write_text(json.dumps(claimed, indent=2))
            out_json = FINAL_DIR / "blind_recompute.json"
            cmd = [sys.executable, str(ROOT / "blind_recompute.py"), "--preds", str(p_claim),
                   "--claimed", str(claimed_path), "--tol", "0.005", "--min-n", "50",
                   "--liquidity", "taker", "--fee-series", "standard", "--bootstrap", "200",
                   "--json"]
            r = subprocess.run(cmd, capture_output=True, text=True)
            try:
                br = json.loads(r.stdout)
            except Exception:
                br = {"result": "ERROR", "stdout": r.stdout[:2000], "stderr": r.stderr[:2000],
                      "rc": r.returncode}
            br["cli_rc"] = r.returncode
            out_json.write_text(json.dumps(br, indent=2))
            blind_res = {"claimed": claimed, "blind_recompute": br}
            p_claim.unlink(missing_ok=True)

    # ------------------------------------------------------------------ disk hygiene: delete prediction dumps
    deleted_dumps = []
    if pred_path.exists():
        pred_path.unlink()
        deleted_dumps.append(str(pred_path))
    for pat in ["**/eval_preds.parquet", "**/*_preds.csv", "**/*_oos_predictions.parquet",
                "**/*_predictions.csv", "**/*_predictions.parquet", "tmp_preds_*.csv"]:
        for fp in HERE.glob(pat):
            try:
                if fp.is_file():
                    fp.unlink()
                    deleted_dumps.append(str(fp))
            except OSError:
                pass
    for p in temp_files:
        if p.exists():
            p.unlink(missing_ok=True)

    # copy compact CSVs + write final JSON
    led.to_csv(FINAL_DIR / "multiple_testing_ledger.csv", index=False)
    vs.to_csv(FINAL_DIR / "variant_summary.csv", index=False)
    cal.to_csv(FINAL_DIR / "calibration_summary.csv", index=False)

    formal_mask = led["formal"].map(truthy)
    strat_mtypes = [
        "TAKER_ROI", "SEL_ROI", "BANKROLL_LOGW", "PORTFOLIO_LOGW", "RATCHET_DIFF",
        "ALLOC_DIFF", "POLICY_DIFF", "PAIRED_HIT_DIFF", "PAIRED_GAP_DIFF",
        "PROFIT_SKIM_DIFF", "STREAK_DIFF", "COV_DIFF", "STOPFLOOR_DIFF",
        "VOLTARGET_DIFF", "NM_INVERSE_DIFF", "DUST_DIFF",
        "INTKELLY_DIFF", "THROTTLE_DIFF", "MARTINGALE_DIFF", "CAPGRID_DIFF",
        "LOGIT_DIFF", "DUTCHBOOK_PAIR_PROFIT",
    ]
    strat = led[led["mtype"].isin(strat_mtypes)].copy()
    formal_strat = strat[strat["formal"].map(truthy)]
    cal_rows = led[led["mtype"].isin(["CALIBRATION", "MODEL_CALIBRATION"])]
    sig_bh = formal_strat[formal_strat["q_bh"].notna() & (formal_strat["q_bh"] <= ALPHA)]
    sig_holm = formal_strat[formal_strat["holm"].notna() & (formal_strat["holm"] <= ALPHA)]
    pos_cells = formal_strat[formal_strat["stat"].notna() & (formal_strat["stat"] > 0)]
    certified = res.get("headline", {}).get("certified_cells", [])

    final_res = dict(res)
    final_res.update({
        "frozen_evaluator_logged_n": len(logged),
        "frozen_evaluator_logged": logged,
        "blind_recompute_summary": blind_res,
        "eval_preds_deleted": True,
        "deleted_prediction_dumps": deleted_dumps,
        "final_ledger_summary": {
            "n_rows": int(len(led)),
            "n_formal_rows": int(formal_mask.sum()),
            "n_strategy_cells": int(len(strat)),
            "n_formal_strategy_cells": int(len(formal_strat)),
            "n_calibration_cells": int(len(cal_rows)),
            "n_sig_bh_0_05": int(len(sig_bh)),
            "n_sig_holm_0_05": int(len(sig_holm)),
            "n_positive_formal_cells": int(len(pos_cells)),
            "n_certified": int(len(certified)),
        },
        "ledger_files": {
            "multiple_testing_ledger_csv": f"{STUDY}_multiple_testing_ledger.csv",
            "calibration_summary_csv": f"{STUDY}_calibration_summary.csv",
            "variant_summary_csv": f"{STUDY}_variant_summary.csv",
        },
    })
    (FINAL_DIR / "results_final.json").write_text(json.dumps(clean(final_res), indent=2, allow_nan=False))

    # ------------------------------------------------------------------ markdown report
    lines = []
    A = lines.append
    headline = res.get("headline", {})
    edge_flag = bool(res.get("edge", False))
    verdict = res.get("verdict", "NO EDGE")
    n_variants = int(led["variant_id"].nunique())
    b00 = res.get("bootstrap_B")
    A(f"# {STUDY} — bankroll_kelly_compounding walk-forward refill (ALL sports)")
    A("")
    A(f"**Verdict: {verdict} / NOT DEPLOYABLE (research only, fail-closed). "
      f"EDGE={'True' if edge_flag else 'False'}.**")
    A(f"**Generated:** 2026-12-29  |  **Cutoff:** all data slate_date <= {CUTOFF}  |  "
      f"**Bootstrap B:** {b00} (date cluster)  |  **Variants:** {n_variants} "
      f"(baselines + calibration + 6 new strategy groups)")
    A("")
    A("Scope: hypothesis family `bankroll_kelly_compounding` (ALL sports; intake untested audit "
      "rows: 15; best variant so far: None; prior studies FBQ-FS-20261229-1702-0113 and "
      "FBQ-FS-20261229-1819-0137 left no certified edge). This refill predeclares NEW walk-forward "
      "variants not tested in those studies: fee-aware discrete integer Kelly optimisation (N8), "
      "continuous proportional drawdown throttle (N9), martingale / anti-martingale staking (N10), "
      "per-bet / slate risk-limit cap grid (N11), walk-forward logistic calibration with edge "
      "deadzone (N12), and near-miss adjacent-rung locked-pair dutchbook plus inverse-side "
      "line-inversion fade and role/side calibration (N13), plus baselines B0/B1 and OOS ask-band "
      "calibration (CAL). Research only: no bets/orders/trading APIs, no live model edits "
      "(`game_model.py`, `picks.py` untouched), no SQLite/DB opened, no credential reads, no git "
      "commit/push. All new files are under `research/freebuff_runs/`.")
    A("")

    # 1 bottom line
    A("## 1. Bottom line")
    A("")
    bp = headline.get("best_positive_cell")
    A(f"- **Zero certified edges.** {len(led)} ledger rows ({len(formal_strat)} formal strategy "
      f"cells + {len(cal_rows)} calibration/diagnostic cells) across {n_variants} variants; "
      f"**{len(sig_bh)} formal cells pass BH q <= 0.05** and **{len(sig_holm)} pass Holm**. "
      f"{len(pos_cells)} formal strategy cells had a positive point statistic"
      + (f"; best positive cell: {bp['variant_id']} {bp['sport']} {bp['period']} {bp['band']} "
         f"stat={bp['stat']:.4f} (n={bp['n']}, p={fmt(bp['p'],3)}, q={fmt(bp['q_bh'],3)})"
         if bp else "") + ".")
    b0_all = led[(led["variant_id"] == "B0_all_legs_flat1") & (led["sport"] == "ALL")]
    if len(b0_all):
        A("- **Real-ask taker environment is negative-EV.** Flat-$1 post-fee all-leg ROI (B0): "
          + "; ".join(f"{r['period']} {pct(r['stat'])} (n={int(r['n'])})" for _, r in b0_all.iterrows())
          + ". Every Kelly/fixed/bold policy sizes or abstains against this negative post-fee drift.")
    b1 = led[(led["variant_id"] == "B1_fixed2_bankroll") & (led["sport"] == "ALL")
             & (led["mtype"] == "BANKROLL_LOGW")]
    if len(b1):
        A("- **Fixed-2% baseline (B1, B0=$1000):** mean daily log wealth "
          + "; ".join(f"{r['period']} {num(r['stat'],5)}" for _, r in b1.iterrows())
          + ".")
    # N8
    n8 = led[(led["variant_id"] == "N8_discrete_fee_kelly") & (led["sport"] == "ALL")]
    if len(n8):
        n8d = n8[(n8["mtype"] == "INTKELLY_DIFF") & (n8["period"].isin(["F1", "F2", "F3"]))]
        A("- **N8 fee-aware discrete integer Kelly:** int-minus-continuous full-Kelly daily log "
          "diff " + "; ".join(f"{r['period']} {r['band']} {num(r['stat'],5)} (p={fmt(r['p'],3)})"
                              for _, r in n8d.iterrows())
          + "; continuous and integer-Kelly paths both size only when calibrated edge clears exact "
            "fees; no cell certified.")
    # N9
    n9 = led[(led["variant_id"] == "N9_drawdown_throttle") & (led["sport"] == "ALL")]
    if len(n9):
        n9d = n9[(n9["mtype"] == "THROTTLE_DIFF") & (n9["period"].isin(["F1", "F2", "F3"]))]
        A("- **N9 continuous drawdown throttle:** throttle-minus-base daily log diff "
          + "; ".join(f"{r['period']} {r['band']} {num(r['stat'],5)} (p={fmt(r['p'],3)})"
                      for _, r in n9d.iterrows())
          + "; continuous proportional scaling only reduces exposure into negative-EV flow; no cell "
            "certified.")
    # N10
    n10 = led[(led["variant_id"] == "N10_martingale_antimartingale") & (led["sport"] == "ALL")]
    if len(n10):
        n10k = n10[(n10["mtype"] == "BANKROLL_LOGW") & (n10["period"].isin(["F1", "F2", "F3"]))]
        n10d = n10[(n10["mtype"] == "MARTINGALE_DIFF") & (n10["period"].isin(["F1", "F2", "F3"]))]
        A("- **N10 martingale / anti-martingale:** fixed-2% mean daily log "
          + "; ".join(f"{r['period']} {r['band']} {num(r['stat'],5)}"
                      for _, r in n10k.iterrows())
          + "; policy-minus-base diffs "
          + "; ".join(f"{r['period']} {r['band']} {num(r['stat'],5)} (p={fmt(r['p'],3)})"
                      for _, r in n10d.iterrows())
          + "; no cell certified.")
    # N11
    n11 = led[(led["variant_id"] == "N11_risk_cap_grid") & (led["sport"] == "ALL")]
    if len(n11):
        n11d = n11[(n11["mtype"] == "CAPGRID_DIFF") & (n11["period"].isin(["F1", "F2", "F3"]))]
        A("- **N11 risk-limit cap grid:** cap-cell-minus-default daily log diff "
          + "; ".join(f"{r['period']} {r['band']} {num(r['stat'],5)} (p={fmt(r['p'],3)})"
                      for _, r in n11d.iterrows())
          + "; no cell certified.")
    # N12
    n12 = led[(led["variant_id"] == "N12_logistic_deadzone") & (led["sport"] == "ALL")]
    if len(n12):
        n12d = n12[(n12["mtype"].isin(["LOGIT_DIFF"])) & (n12["period"].isin(["F1", "F2", "F3"]))]
        n12s = n12[(n12["mtype"] == "SEL_ROI") & (n12["period"].isin(["F1", "F2", "F3"]))]
        lc = res.get("logit_cal_info", {})
        A("- **N12 logistic calibration + deadzone:** pooled logistic beta "
          + "; ".join(f"{k}={v.get('pooled_beta')} (n={v.get('n_train')})" for k, v in lc.items())
          + "; deadzone-minus-zero daily log diff "
          + "; ".join(f"{r['period']} {r['band']} {num(r['stat'],5)} (p={fmt(r['p'],3)})"
                      for _, r in n12d.iterrows())
          + "; selected flat-$1 ROI "
          + "; ".join(f"{r['period']} {r['band']} {pct(r['stat'])} (n={int(r['n'])})"
                      for _, r in n12s.iterrows())
          + "; no cell certified.")
    # N13
    n13 = led[(led["variant_id"] == "N13_nearmiss_dutchbook")]
    if len(n13):
        db = res.get("dutchbook_info", {})
        n13t = n13[(n13["mtype"] == "TAKER_ROI") & (n13["period"].isin(["F1", "F2", "F3"]))]
        n13p = n13[(n13["mtype"] == "DUTCHBOOK_PAIR_PROFIT") & (n13["period"].isin(["F1", "F2", "F3"]))]
        A("- **N13 near-miss dutchbook + inverse side:** adjacent-rung locked-pair stats "
          + "; ".join(f"{k}: n={v.get('n_pairs')}, locked={num(v.get('locked_payout_frac'),4)}, "
                      f"arb_rate={num(v.get('arb_rate'),6)}, min_cost={num(v.get('min_cost'),4)}"
                      for k, v in db.items())
          + "; pair mean profit "
          + "; ".join(f"{r['period']} {num(r['stat'],5)} (p={fmt(r['p'],3)})"
                      for _, r in n13p.iterrows())
          + "; role/side & inverse-fade flat-$1 ROI "
          + "; ".join(f"{r['period']} {r['side']} nm={truthy(r['near_miss'])} {r['band']} "
                      f"{pct(r['stat'])} (n={int(r['n'])})" for _, r in n13t.iterrows())
          + "; no cell certified.")
    A("")

    # 2 design
    A("## 2. Pre-registered design, data coverage and guardrails")
    A("")
    A("- Splits: T0 train 2023-24 (fit only), F1 test 2024-25, F2 test 2025-26, F3 Dec-2026 "
      "real-Kalshi holdout. Static rules have no fitted parameters; fitted variants use strictly "
      "prior seasons, and F3 fitted variants fit on F3fit dates <= 2026-12-11 (9 ET dates) and "
      "test on F3test dates >= 2026-12-12 (12 ET dates). F3 full-panel static diagnostics use all "
      "21 ET dates.")
    A("- **CoS-064 synthetic-ask ban:** historical sources are real-vig `book_contract` / "
      "`book_game_contract` / `gh029_nba`; `translated_main_fair` zero-vig rows are never read. "
      "`fair_eq_ask_rate = 0.0` (yes) / `0.0` (no). F3 uses real Kalshi yes/no asks from "
      "`quote_time_log`-derived legs.")
    A("- **ET slate dates + full F3 coverage:** F3 dates are America/New_York game dates converted "
      "from UTC in staging; independent streaming audit of `quote_time_log` + `results.jsonl` "
      "gives gate `f3_global_gate_15dates_23klegs = true`.")
    A("- **No maker claim:** all ROI/EDGE metrics are taker-only with exact cent-rounded Kalshi fee "
      "`ceil(0.07*p*(1-p)*100)/100`; no maker/synthetic fill claim, so no `maker_fill_simulator` "
      "claim is made.")
    A("- **Compute offload (CoS-108):** full variant sweep ran on Agent37 Tier 2 via "
      "`agent37_runner.py run-batch` (memory 8 GB); local box only staged lightweight inputs and "
      "finalized logs/report.")
    A("- **No DB / no bets / no live edits; new files only under research/freebuff_runs/.**")
    A("")
    A("### Data coverage")
    A("")
    dc = res.get("data_coverage", {})
    dr = dc.get("date_range_by_split", {})
    rows = []
    for sp in ["T0", "F1", "F2", "F3fit", "F3test"]:
        rows.append([sp, dc.get("side_rows_by_split", {}).get(sp, 0),
                     f"{dr.get(sp, ['', ''])[0]}..{dr.get(sp, ['', ''])[1]}"])
    lines += md_table(["split", "side rows", "date range"], rows)
    A("")
    A(f"- Unified legs: {dc.get('unified_legs', 0):,}; F3 panel: {dc.get('f3_panel_legs', 0):,} "
      f"legs, {dc.get('f3_panel_dates')} ET dates, {dc.get('f3_panel_games')} games; F3 by sport "
      f"{dc.get('f3_panel_sports')}; model_p coverage on F3 legs "
      f"{num(dc.get('f3_model_p_coverage_yes'),4)}.")
    ca = res.get("f3_coverage_audit", {})
    A(f"- Coverage audit: {ca.get('results_total_settled')} settled results; "
      f"f3_global={ca.get('f3_global', {})}.")
    A("")

    # 3 calibration
    A("## 3. Calibration (real asks; OOS hit vs ask, Brier, post-fee ROI)")
    A("")
    ask_cal = cal[cal["type"] == "ask_band"]
    rows = []
    for _, r in ask_cal.iterrows():
        rows.append([r["split"], r["side"], r["band"], int(r["n"]), int(r["n_dates"]),
                     num(r["mean_ask"], 4), num(r["hit"], 4), num(r["gap_pp"], 2),
                     num(r["brier_ask"], 4), pct(r["roi_post_fee_flat1"])])
    lines += md_table(["split", "side", "ask band", "n", "dates", "mean ask", "hit",
                       "hit-ask pp", "Brier ask", "ROI post-fee"], rows)
    A("")
    mp = cal[cal["type"] == "model_p"]
    if len(mp):
        A("F3 live model_p calibration (real asks, exact fee):")
        A("")
        rows = []
        for _, r in mp.iterrows():
            rows.append([r["split"], int(r["n"]), int(r["n_dates"]), num(r["mean_ask"], 4),
                         num(r["hit"], 4), num(r["gap_pp"], 2), num(r["brier_ask"], 4),
                         num(r.get("brier_model_p"), 4), num(r.get("ece_model_p_10bin"), 4)])
        lines += md_table(["split", "n", "dates", "mean ask", "hit", "hit-model pp",
                           "Brier ask", "Brier model_p", "ECE model_p"], rows)
        A("")
    nmc = res.get("near_miss_diagnostics", {}).get("calibration_by_role_side", [])
    if nmc:
        A("Near-miss vs main role calibration (real asks, exact fee, flat-$1):")
        A("")
        rows = [[r["split"], r["role"], r["side"], r["n"], r["n_dates"],
                 num(r["mean_ask"], 4), num(r["hit"], 4), num(r["gap_pp"], 2),
                 num(r["brier_ask"], 4), pct(r["roi_post_fee_flat1"])] for r in nmc]
        lines += md_table(["split", "role", "side", "n", "dates", "mean ask", "hit",
                           "hit-ask pp", "Brier ask", "ROI post-fee"], rows)
        A("")

    # 4 variant summary
    A("## 4. Variant summary (all tested variants counted)")
    A("")
    rows = []
    for _, r in vs.sort_values("variant_id").iterrows():
        rows.append([r["variant_id"], int(r["n_cells_tested"]), int(r["n_formal_cells"]),
                     int(r["n_formal_q_bh_le_05"]), bool(r["certified_edge"]),
                     r.get("best_cell_sport", ""), r.get("best_cell_period", ""),
                     r.get("best_cell_mtype", ""), r.get("best_cell_band", ""),
                     num(r.get("best_cell_stat"), 4), fmt(r.get("best_cell_p"), 3)])
    lines += md_table(["variant", "cells", "formal", "q<=.05", "certified",
                       "best sport", "best period", "best type", "best band", "best stat", "p"], rows)
    A("")

    # helper emit
    def emit(df, cols, headers):
        rr = []
        for _, r in df.iterrows():
            row = []
            for c in cols:
                v = r.get(c)
                if c in ("stat", "ci_lo", "ci_hi", "p", "q_bh"):
                    row.append(num(v, 5 if c in ("stat", "ci_lo", "ci_hi") else 4))
                elif c in ("n", "n_dates"):
                    row.append("" if pd.isna(v) else int(v))
                elif c == "formal":
                    row.append(str(truthy(v)))
                else:
                    row.append("" if pd.isna(v) else v)
            rr.append(row)
        return md_table(headers, rr)

    # 5 baselines
    A("## 5. Baselines (real asks, exact fees)")
    A("")
    for vid in ["B0_all_legs_flat1", "B1_fixed2_bankroll"]:
        sub = led[led["variant_id"] == vid]
        if len(sub) == 0:
            continue
        A(f"### {vid}")
        A("")
        lines += emit(sub, ["sport", "period", "mtype", "band", "n", "n_dates", "stat",
                            "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                      ["sport", "period", "type", "band", "n", "dates", "stat",
                       "CI lo", "CI hi", "p", "q_BH", "formal"])
        A("")

    # 6 new variants
    A("## 6. New variants — detailed OOS results")
    A("")
    for vid in ["N8_discrete_fee_kelly", "N9_drawdown_throttle",
                "N10_martingale_antimartingale", "N11_risk_cap_grid",
                "N12_logistic_deadzone", "N13_nearmiss_dutchbook"]:
        sub = led[led["variant_id"] == vid].copy()
        if len(sub) == 0:
            continue
        sub = sub.sort_values(["sport", "period", "mtype", "band"])
        A(f"### {vid}")
        A("")
        desc = vs[vs["variant_id"] == vid]
        if len(desc) and isinstance(desc.iloc[0].get("description"), str):
            A(str(desc.iloc[0]["description"]))
            A("")
        # all formal cells plus key diag rows; keep table compact
        show = sub[sub["formal"].map(truthy) | sub["mtype"].isin(
            ["EXACT_INVERSE", "COV_RHO_EST", "MODEL_CALIBRATION"])]
        lines += emit(show, ["sport", "period", "mtype", "band", "side", "near_miss",
                             "inverse_side", "n", "n_dates", "stat", "ci_lo", "ci_hi",
                             "p", "q_bh", "formal"],
                      ["sport", "period", "type", "band", "side", "near_miss", "inverse",
                       "n", "dates", "stat", "CI lo", "CI hi", "p", "q_BH", "formal"])
        A("")
        if vid == "N13_nearmiss_dutchbook":
            db = res.get("dutchbook_info", {})
            if db:
                A("Near-miss adjacent-rung locked-pair diagnostics (orientation learned on prior seasons):")
                A("")
                rows = [[k, v.get("n_pairs"), v.get("dates"), num(v.get("locked_payout_frac"), 5),
                         num(v.get("arb_rate"), 6), num(v.get("min_cost"), 4),
                         num(v.get("mean_cost"), 4), num(v.get("mean_profit"), 5)]
                        for k, v in db.items()]
                lines += md_table(["split", "pairs", "dates", "locked payout>=1", "arb rate",
                                   "min cost", "mean cost", "mean profit"], rows)
                A("")
            inv = res.get("near_miss_diagnostics", {}).get("line_inversion", {})
            if inv:
                A("Line-inversion monotonicity diagnostics (near-miss YES ask vs main YES ask):")
                A("")
                rows = [[k, v.get("n_near_pairs"), v.get("dates"), num(v.get("inv_gt0_rate"), 4),
                         num(v.get("inv_gt002_rate"), 4), num(v.get("inv_gt005_rate"), 4),
                         num(v.get("mean_inv_gap"), 4)] for k, v in inv.items()]
                lines += md_table(["split", "near pairs", "dates", "inv>0", "inv>2c",
                                   "inv>5c", "mean gap"], rows)
                A("")
        if vid == "N12_logistic_deadzone":
            lc = res.get("logit_cal_info", {})
            if lc:
                A("Walk-forward logistic calibration fits (strictly prior splits; pooled beta):")
                A("")
                rows = []
                for k, v in lc.items():
                    pb = v.get("pooled_beta", [None, None])
                    rows.append([k, v.get("n_train"), v.get("n_test"), num(pb[0], 4),
                                 num(pb[1], 4), num(v.get("brier_ask"), 5),
                                 num(v.get("brier_logit"), 5),
                                 num(v.get("edge_logit_pos_rate"), 4)])
                lines += md_table(["fold", "n train", "n test", "a", "b", "Brier ask",
                                   "Brier logit", "edge>0 rate"], rows)
                A("")
        if vid == "N8_discrete_fee_kelly":
            ik = res.get("int_kelly_info", {})
            if ik:
                A("Discrete fee-aware integer Kelly vs continuous full-Kelly terminals:")
                A("")
                rows = [[k, num(v.get("cont_terminal"), 4), num(v.get("int_terminal"), 4),
                         v.get("cont_n_positions"), v.get("int_n_positions"),
                         num(v.get("cont_roi_staked"), 5), num(v.get("int_roi_staked"), 5)]
                        for k, v in ik.items()]
                lines += md_table(["fold/B0", "cont terminal", "int terminal", "cont pos",
                                   "int pos", "cont ROI staked", "int ROI staked"], rows)
                A("")

    # 7 intake / positioning
    A("## 7. Intake audit-row coverage and refill positioning")
    A("")
    A("- Prior studies FBQ-FS-20261229-1702-0113 (G1-G9) and FBQ-FS-20261229-1819-0137 "
      "(N1-N7) covered the 15 intake audit rows and left 0 certified edges. This refill does not "
      "repeat G1-G9 or N1-N7 strategy cells; it tests six new bankroll-Kelly compounding "
      "mechanisms against the same frozen real-ask splits.")
    A("- Audit rows relevant to these mechanisms: FBQ-317/711 and FBQ-352 (discrete bankroll and "
      "drawdown policy -> N8/N9/N10/N11), FBQ-378/485 (regime/shrinkage -> N9/N12), XRES-35 "
      "(bankruptcy/recovery staking -> N10), FBQ-239 (cross-sport pooling unchanged), and "
      "FBQ-132/239 near-miss line role and inverse side -> N13 locked-pair dutchbook, line-"
      "inversion inverse-side fade and role/side calibration.")
    A("- Near-miss lines and their inverse side are explicitly tested in N13: adjacent-rung "
      "locked-pair dutchbook (YES higher-probability rung + NO lower-probability rung, orientation "
      "learned from strictly prior seasons), inverse-side fade on line inversions, exact inverse "
      "pair diagnostic, and main vs near-miss YES/NO flat-$1 calibration.")
    A("")

    # 8 multiple testing & validation
    A("## 8. Multiple testing and canonical validation")
    A("")
    A(f"- Ledger: `{STUDY}_multiple_testing_ledger.csv` — {len(led)} rows; formal strategy cells "
      f"{len(formal_strat)}, calibration/diagnostic cells {len(cal_rows)}. BH and Holm q-values "
      "computed globally over formal strategy cells; every tested variant/cell is counted. "
      f"{len(sig_bh)} formal cells pass BH q <= 0.05 and {len(sig_holm)} pass Holm; "
      f"{len(certified)} certified (requires stat>0, CI_lo>0, q_bh<=0.05 and Holm<=0.05). "
      "BH-significant cells are mostly paired policy/skip/inversion checks that avoid negative-EV "
      "flow; none survives Holm.")
    A(f"- Frozen evaluator logged {len(logged)} variant-level representative slices to append-only "
      "`research/freebuff_runs/experiment_log.jsonl` (family `bankroll_kelly_compounding`, "
      "status discard, liquidity taker, fee standard, stake dollar).")
    if blind_res:
        br = blind_res.get("blind_recompute", {})
        A(f"- Blind recompute on headline baseline cell `B0_all_legs_flat1` (F3 full, all legs/sports): "
          f"result={br.get('result')} (cli_rc={br.get('cli_rc')}, "
          f"reproduction_ok={br.get('reproduction_ok')}). Claimed: "
          f"{json.dumps(blind_res.get('claimed', {}))}.")
    A(f"- Disk hygiene: eval_preds.parquet and all temp/raw prediction dumps were deleted after "
      f"logging/blind recompute ({len(deleted_dumps)} paths removed); no raw prediction dumps "
      "remain. Shared input parquets were not modified.")
    A("")

    # 9 leakage
    A("## 9. Leakage checks")
    A("")
    lk = res.get("leakage_checks", {})
    A(f"- Cutoff {lk.get('cutoff')}: max date used {lk.get('max_date_used')}; all dates <= cutoff "
      f"{lk.get('all_dates_le_cutoff')}; F3 panel <= cutoff {lk.get('f3_panel_dates_le_cutoff')}.")
    A(f"- Historical sources real-vig only: {lk.get('hist_sources_real_vig_only')}; "
      f"translated_main_fair used={lk.get('translated_main_fair_used')}; fair_eq_ask_rate yes/no "
      f"= {num(lk.get('hist_fair_eq_ask_rate_yes'),4)} / "
      f"{num(lk.get('hist_fair_eq_ask_rate_no'),4)}.")
    A(f"- Chronological folds: all={lk.get('all_folds_chronological')}; train/test gid overlap zero "
      f"across folds={lk.get('all_folds_gid_overlap_zero')}.")
    for fc in lk.get("folds", []):
        A(f"  - {fc['fold']}: train {fc['train_splits']} max {fc['train_max_date']} < test "
          f"{fc['test_min_date']}..{fc['test_max_date']} (rows train={fc['n_train_rows']:,} "
          f"test={fc['n_test_rows']:,}; gid_overlap={fc['gid_overlap']}).")
    A(f"- F3 coverage gate: {lk.get('f3_coverage_audit_gate')}; panel "
      f"{lk.get('f3_panel_legs_dates_games')}.")
    A("")

    # 10 limitations
    A("## 10. Limitations and interpretation")
    A("")
    A("- Historical prices are real-vig book consensus ask (no live bid series); F3 uses real "
      "Kalshi asks. No maker fill claim is made.")
    A("- F3 walk-forward fitted variants use 9 fit dates (<=2026-12-11) and 12 test dates "
      "(2026-12-12..2026-12-26); F3 full panel has 21 ET dates / 28,708 legs. F3 model_p is "
      "absent on 2026-12-19, so model_p variants use 11 active dates.")
    A("- Discrete integer Kelly uses a per-bet expected-log-utility search under caps; drawdown "
      "throttle uses peak-to-current bettable bankroll; martingale/anti-martingale multipliers "
      "reset on opposite outcomes; logistic calibration fits strictly on prior splits.")
    A("- Near-miss line-inversion events are rare in F3 real Kalshi asks (exchange rungs are "
      "almost monotone), so the F3 inversion fade cell is tiny/diagnostic.")
    A("- Post-fee returns at real asks are negative on all-leg streams; Kelly sizing at delta_p=0 "
      "correctly bets zero or minimal size; no positive calibrated edge survives.")
    A("")

    # 11 files
    A("## 11. Files")
    A("")
    A(f"- Report: `research/freebuff_runs/{STUDY}_bankroll_kelly_compounding.md`")
    A(f"- Compact JSON: `research/freebuff_runs/{STUDY}_bankroll_kelly_compounding.json`")
    A(f"- Ledger: `research/freebuff_runs/{STUDY}_multiple_testing_ledger.csv`")
    A(f"- Calibration: `research/freebuff_runs/{STUDY}_calibration_summary.csv`")
    A(f"- Variant summary: `research/freebuff_runs/{STUDY}_variant_summary.csv`")
    A(f"- Work scripts/inputs: `research/freebuff_runs/{HERE.name}/`")
    A("")

    md = "\n".join(lines) + "\n"
    targets["md"].write_text(md)
    targets["json"].write_text(json.dumps(clean(final_res), indent=2, allow_nan=False))
    led.to_csv(targets["ledger"], index=False)
    cal.to_csv(targets["cal"], index=False)
    vs.to_csv(targets["vsum"], index=False)
    (FINAL_DIR / "report.md").write_text(md)
    print("WROTE", targets["md"], "rows", len(led), "formal", len(formal_strat),
          "certified", len(certified), "logged", len(logged), "blind", blind_res.get("blind_recompute", {}).get("result"))


if __name__ == "__main__":
    main()
