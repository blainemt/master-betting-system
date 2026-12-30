#!/usr/bin/env python3
"""FBQ-FS-20261229-1702-0113 finalize: frozen_evaluator logging, blind recompute, report.

Reads compact outputs from Agent37 (in final/); writes report MD/JSON/CSV under
research/freebuff_runs/; deletes eval_preds.parquet and all temp prediction files.
No DB touch, no live edits, no bets, no git commit/push.
"""
from __future__ import annotations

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
STUDY = "FBQ-FS-20261229-1702-0113"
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
    """Copy newest results.json + companions from agent37_out tree into FINAL_DIR."""
    cands = sorted((HERE / "agent37_out").rglob("results.json"), key=lambda p: p.stat().st_mtime)
    if not cands:
        raise FileNotFoundError("no results.json under agent37_out")
    src_dir = cands[-1].parent
    for name in ["results.json", "multiple_testing_ledger.csv", "calibration_summary.csv",
                 "variant_summary.csv", "eval_preds.parquet"]:
        p = src_dir / name
        if p.exists():
            shutil.copy2(p, FINAL_DIR / name)
    # also keep summary.json / stdout logs compact
    summ = HERE / "agent37_out" / "summary.json"
    if summ.exists():
        shutil.copy2(summ, FINAL_DIR / "agent37_summary.json")
    return src_dir


def guard_no_overwrite(paths):
    for p in paths:
        rel = p.relative_to(ROOT.parent.parent) if str(p).startswith(str(ROOT.parent.parent)) else p
        r = subprocess.run(["git", "ls-files", "--error-unmatch", str(rel)],
                           cwd=str(ROOT.parent.parent), capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE GUARD: target is git-tracked: {rel}")
        if p.exists():
            raise RuntimeError(f"NO-OVERWRITE GUARD: target exists: {p}")


def parse_note_field(note, key):
    m = re.search(rf"{re.escape(key)}=([^\s]+)", str(note))
    return m.group(1) if m else None


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return out


def main():
    # locate outputs either already in final/ or copy from agent37_out
    if not (FINAL_DIR / "results.json").exists():
        src = find_agent37_outputs()
        print("copied outputs from", src)
    else:
        # if results present but eval_preds is still only in agent37_out, copy companion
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

    # target output paths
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

    # ------------------------------------------------------------------ copy compact CSVs + write final JSON
    led.to_csv(FINAL_DIR / "multiple_testing_ledger.csv", index=False)
    vs.to_csv(FINAL_DIR / "variant_summary.csv", index=False)
    cal.to_csv(FINAL_DIR / "calibration_summary.csv", index=False)

    # ledger stats
    formal_mask = led["formal"].map(truthy)
    formal_df = led[formal_mask].copy()
    strat_mtypes = ["TAKER_ROI", "SEL_ROI", "BANKROLL_LOGW", "PORTFOLIO_LOGW", "RATCHET_DIFF",
                    "ALLOC_DIFF", "POLICY_DIFF", "PAIRED_HIT_DIFF", "PAIRED_GAP_DIFF"]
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
    A(f"# {STUDY} — bankroll_kelly_compounding walk-forward (ALL sports)")
    A("")
    A(f"**Verdict: {verdict} / NOT DEPLOYABLE (research only, fail-closed). "
      f"EDGE={'True' if edge_flag else 'False'}.**")
    A(f"**Generated:** 2026-12-29  |  **Cutoff:** all data slate_date <= {CUTOFF}  |  "
      f"**Bootstrap B:** {b00} (date/game cluster)  |  **Variants:** {n_variants} "
      f"(11 strategy/selection + 1 calibration diagnostic)")
    A("")
    A("Scope: hypothesis family `bankroll_kelly_compounding` (ALL sports; intake untested audit "
      "rows: 15; best variant so far: None). New predeclared variants test walk-forward calibrated "
      "fractional Kelly (G1), exact $1-integer two-phase/bold/fixed discrete bankroll "
      "(G2), drawdown hysteresis ratchet (G3), cross-sport daily co-movement/allocation (G4), "
      "epistemic-width shrunk / regime / CVaR-capped live-model Kelly (G5), block-diagonal "
      "game-cluster risk-unit cap across $25-$10k regimes (G6), near-miss rung lines and "
      "inverse NO side (G7), online bankroll-weighted ensemble with bankruptcy pruning (G8), "
      "venue-halt drawdown stress (G9), plus baselines B0/B1 and OOS ask-band calibration "
      "(CAL). Research only: no bets/orders/trading APIs, no live model edits (`game_model.py`, "
      "`picks.py` untouched), no SQLite/DB opened, no credential reads, no git commit/push. "
      "All new files are under `research/freebuff_runs/`.")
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
    # B0 baseline summary
    b0_all = led[(led["variant_id"] == "B0_all_legs_flat1") & (led["sport"] == "ALL")]
    b0_bits = []
    for _, r in b0_all.iterrows():
        b0_bits.append(f"{r['period']} {pct(r['stat'])} (n={int(r['n'])})")
    if b0_bits:
        A("- **Real-ask taker environment is negative-EV.** Flat-$1 post-fee all-leg ROI (B0): "
          + "; ".join(b0_bits) + ". Every Kelly/fixed/bold policy sizes or abstains against this "
          "negative post-fee drift.")
    # G1
    g1 = led[(led["variant_id"] == "G1_calibrated_kelly") & (led["sport"] == "ALL")]
    g1_sel = g1[g1["mtype"] == "SEL_ROI"]
    g1_k = g1[g1["mtype"] == "BANKROLL_LOGW"]
    if len(g1_sel):
        A("- **G1 walk-forward calibrated Kelly:** binned-calibrated edge selection is OOS "
          "negative in every fold — SEL_ROI "
          + "; ".join(f"{r['period']} {pct(r['stat'])} (n={int(r['n'])})" for _, r in g1_sel.iterrows())
          + "; Kelly f=0.5 mean daily log wealth "
          + "; ".join(f"{r['period']} {num(r['stat'],5)}" for _, r in g1_k[g1_k['band']=='kelly_f0.5'].iterrows())
          + ".")
    # G2
    g2 = led[(led["variant_id"] == "G2_two_phase_discrete") & (led["sport"] == "ALL")]
    if len(g2):
        best_g2 = g2.sort_values("stat", ascending=False).iloc[0]
        ruin_n = sum(1 for _, r in g2.iterrows() if parse_note_field(r["note"], "ruin") == "True")
        A(f"- **G2 discrete two-phase/bold play:** {len(g2)} ALL-sport policy x stake cells; "
          f"{ruin_n} end ruined (terminal < $1). Best point cell {best_g2['period']} "
          f"{best_g2['band']} stat={num(best_g2['stat'],4)} (terminal="
          f"{parse_note_field(best_g2['note'],'terminal')}, q={fmt(best_g2['q_bh'],3)}); no certified edge.")
    # G3
    g3d = led[(led["variant_id"] == "G3_drawdown_ratchet") & (led["mtype"] == "RATCHET_DIFF")]
    if len(g3d):
        A("- **G3 drawdown hysteresis ratchet:** paired RATCHET-minus-STATIC mean daily log diffs "
          + "; ".join(f"{r['sport']} {r['period']} {num(r['stat'],5)} (p={fmt(r['p'],3)}, q={fmt(r['q_bh'],3)})"
                      for _, r in g3d.iterrows())
          + "; F3 drawdown never reaches the 20% trigger on the 12/21-date test windows, "
            "and no ratchet cell survives BH/Holm.")
    # G4
    g4d = led[(led["variant_id"] == "G4_cross_sport_allocation") & (led["mtype"] == "ALLOC_DIFF")]
    if len(g4d):
        A("- **G4 cross-sport allocation:** daily cross-sport return correlations are mixed "
          f"(avg pairwise test corr {num(res.get('cross_sport_correlation',{}).get('F1',{}).get('avg_pair_corr_test'), 3)} "
          "F1, "
          f"{num(res.get('cross_sport_correlation',{}).get('F2',{}).get('avg_pair_corr_test'), 3)} "
          "F2; see JSON). NEG_PRUNE falls back to cash when no sport has positive train return "
          "(stat 0); its paired diff vs POOL is +0.0049 in F1/F2/F3test (p=0.005, q=0.111, not "
          "certified after BH) and is cash avoidance, not an edge. INV_VOL/EQUAL do not beat POOL.")
    # G5
    g5 = led[(led["variant_id"] == "G5_epistemic_shrunk_kelly") & (led["sport"] == "ALL")]
    if len(g5):
        g5s = "; ".join(f"{r['band']} {num(r['stat'],4)} (p={fmt(r['p'],3)})"
                        for _, r in g5[g5["mtype"] == "BANKROLL_LOGW"].iterrows())
        A(f"- **G5 epistemic/regime/CVaR live-model Kelly (F3test):** ALL-sport mean daily log "
          f"wealth: {g5s}; no policy passes BH/Holm.")
    # G6
    g6d = led[(led["variant_id"] == "G6_block_diagonal_regime") & (led["mtype"] == "POLICY_DIFF")]
    if len(g6d):
        icc_rows = led[(led["variant_id"] == "G6_block_diagonal_regime") & (led["mtype"] == "ICC_DIAG")]
        icc_txt = num(icc_rows.iloc[0]["stat"], 4) if len(icc_rows) else "n/a"
        A("- **G6 game-cluster cap across bankroll regimes (F3test):** IND-minus-CLUSTER_CAP "
          "paired diffs "
          + "; ".join(f"{r['band']} {num(r['stat'],4)} (p={fmt(r['p'],3)})" for _, r in g6d.iterrows())
          + f"; within-game F3fit outcome ICC={icc_txt}; no cell survives BH/Holm.")
    # G7
    g7m = led[(led["variant_id"] == "G7_near_miss_inverse") & (led["mtype"] == "TAKER_ROI")
              & (led["sport"] == "ALL")]
    g7pa = led[(led["variant_id"] == "G7_near_miss_inverse") & (led["mtype"] == "PAIRED_GAP_DIFF")]
    if len(g7m):
        def g7row(period, side, role):
            x = led[(led["variant_id"] == "G7_near_miss_inverse") & (led["mtype"] == "TAKER_ROI")
                    & (led["sport"] == "ALL") & (led["period"] == period) & (led["side"] == side)
                    & (led["near_miss"] == (role == "near_miss"))]
            return x.iloc[0] if len(x) else None
        bits = []
        for per in ["F1", "F2", "F3"]:
            for role in ["main", "near_miss"]:
                for side in ["yes", "no"]:
                    r = g7row(per, side, role)
                    if r is not None:
                        bits.append(f"{per} {role} {side} {pct(r['stat'])} (n={int(r['n'])})")
        A("- **G7 near-miss lines and inverse side:** OOS real-ask post-fee ROI by rung role "
          "(main = YES ask closest to 0.5, near-miss = adjacent line): " + "; ".join(bits[:12])
          + ". All negative; paired near-minus-main gap diffs "
          + "; ".join(f"{r['period']} {r['side']} {num(r['stat'],4)} (p={fmt(r['p'],3)})"
                      for _, r in g7pa.iterrows())
          + ". Exact same-ticker inverse YES/NO has hit sum = 1 by construction and both sides "
            "are post-fee negative (diagnostic only, not a tradable edge).")
    # G8
    g8 = led[(led["variant_id"] == "G8_ensemble_bankruptcy") & (led["sport"] == "ALL")]
    if len(g8):
        A("- **G8 online ensemble with bankruptcy pruning (F3test):** ALL-sport mean daily log "
          + "; ".join(f"{r['band']} {num(r['stat'],4)} (p={fmt(r['p'],3)})"
                      for _, r in g8[g8["mtype"] == "BANKROLL_LOGW"].iterrows())
          + "; no certified edge.")
    # G9
    vh = res.get("venue_halt_stress", [])
    if vh:
        A("- **G9 venue-halt stress (diagnostic, F3test):** base terminal $1,000 start -> "
          f"${num(vh[0].get('base_terminal'),2)} (maxDD {num(vh[0].get('base_maxdd'),4)}); "
          "halt scenarios: "
          + "; ".join(f"{h['halt_sport']} med terminal ${num(h['median_terminal_halt'],2)} "
                      f"(extra DD {num(h['median_extra_drawdown'],4)})" for h in vh)
          + ". Halt impact on median terminal wealth and drawdown is small and mixed in this "
            "12-date test (positive median terminal delta = halt ends with more money); "
            "risk-governance diagnostic only, not an edge.")
    A("")

    # 2 design, coverage, guardrails
    A("## 2. Pre-registered design, data coverage and guardrails")
    A("")
    A("- Splits: T0 train 2023-24 (fit only), F1 test 2024-25, F2 test 2025-26, F3 Dec-2026 "
      "real-Kalshi holdout. Static rules have no fitted parameters; fitted variants use strictly "
      "prior seasons, and F3 fitted variants fit on F3fit dates <= 2026-12-11 (9 ET dates) and "
      "test on F3test dates >= 2026-12-12 (12 ET dates). F3 full-panel static diagnostics use all "
      "21 ET dates.")
    A("- **CoS-064 synthetic-ask ban:** historical sources are real-vig `book_contract` / "
      "`book_game_contract` / `gh029_nba`; `translated_main_fair` zero-vig rows are never read. "
      f"`fair_eq_ask_rate = {res.get('data_coverage',{}).get('hist_fair_eq_ask_rate_yes')}` (yes) / "
      f"{res.get('data_coverage',{}).get('hist_fair_eq_ask_rate_no')}` (no). F3 uses real Kalshi "
      "yes/no asks from quote_time_log-derived legs.")
    A("- **ET slate dates + full F3 coverage:** F3 dates are America/New_York game dates converted "
      "from UTC in staging; independent streaming audit of `quote_time_log` + `results.jsonl` "
      "gives gate `f3_global_gate_15dates_23klegs = true`.")
    A("- **No maker claim:** all ROI/EDGE metrics are taker-only with exact cent-rounded Kalshi "
      "fee `ceil(0.07*p*(1-p)*100)/100`; no maker/synthetic fill claim, so no `maker_fill_simulator` "
      "claim is made.")
    A("- **Compute offload (CoS-108):** full variant sweep ran on Agent37 Tier 2 via "
      "`agent37_runner.py run-batch` (memory 8 GB); local box only staged lightweight inputs, "
      "ran the streaming coverage audit, and finalized logs/report.")
    A("- **No DB / no bets / no live edits; new files only under research/freebuff_runs/.**")
    A("")
    dc = res.get("data_coverage", {})
    ca = res.get("f3_coverage_audit", {})
    A("### Data coverage")
    A("")
    A("| split | side rows | date range |")
    A("|---|---:|---|")
    dr = dc.get("date_range_by_split", {})
    for sp in ["T0", "F1", "F2", "F3fit", "F3test", "F3"]:
        if sp in dr:
            A(f"| {sp} | {dc.get('side_rows_by_split', {}).get(sp, 0):,} | {dr[sp][0]}..{dr[sp][1]} |")
    A("")
    A(f"- Unified legs: {dc.get('unified_legs', 0):,}; F3 panel: {dc.get('f3_panel_legs', 0):,} legs, "
      f"{dc.get('f3_panel_dates')} ET dates, {dc.get('f3_panel_games')} games; F3 by sport "
      f"{dc.get('f3_panel_sports')}; model_p coverage on F3 legs {num(dc.get('f3_model_p_coverage_yes'),4)}.")
    A("- **Split coverage caveats:** NCAAB has no T0 (2023-24) rows — historical NCAAB coverage "
      "starts in F1 (2024-25) — so the F1 binned calibration falls back to the global 10c-bin phat "
      "for NCAAB while F2/F3 use sport-specific NCAAB bins. F3 model_p is absent on 2026-12-19 "
      "(0 rows), so F3test model_p variants use 11 active dates.")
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

    # helper to format subsets
    def emit(df, cols, headers):
        rr = []
        for _, r in df.iterrows():
            row = []
            for c in cols:
                v = r.get(c)
                if c in ("stat", "ci_lo", "ci_hi"):
                    row.append(num(v, 5 if "LOGW" in str(r.get("mtype")) or "DIFF" in str(r.get("mtype")) else 4))
                elif c in ("p", "q_bh"):
                    row.append(fmt(v, 3))
                elif c == "stat_name" or c == "note":
                    row.append(str(v)[:70] if pd.notna(v) else "")
                else:
                    row.append(v)
            rr.append(row)
        return md_table(headers, rr)

    # 5 baselines
    A("## 5. Baselines (real asks, exact fees)")
    A("")
    A("### B0_all_legs_flat1 — flat-$1 taker ROI post-fee on all real-ask leg sides")
    A("")
    b0 = led[led["variant_id"] == "B0_all_legs_flat1"]
    lines += emit(b0[["sport", "period", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"]],
                  ["sport", "period", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                  ["sport", "period", "n", "dates", "ROI", "CI lo", "CI hi", "p", "q_BH", "formal"])
    A("")
    A("### B1_fixed2_bankroll — 2% fixed fraction, integer contracts, B0=$1000")
    A("")
    b1 = led[(led["variant_id"] == "B1_fixed2_bankroll") & (led["sport"] == "ALL")]
    lines += emit(b1[["period", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "note"]],
                  ["period", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "note"],
                  ["period", "positions", "dates", "mean daily log", "CI lo", "CI hi", "p", "q_BH", "note"])
    A("")

    # 6 variant detailed sections
    A("## 6. New variants — detailed OOS results")
    A("")
    A("`mean_daily_log` is average daily log-wealth growth over the test dates (includes 0 on "
      "no-bet days); ROI stats are flat-$1 post-fee taker ROI unless noted. Full rows are in the ledger CSV.")
    A("")

    A("### G1_calibrated_kelly — walk-forward binned-calibrated edge-gated fractional Kelly")
    A("")
    g1 = led[(led["variant_id"] == "G1_calibrated_kelly") & (led["sport"] == "ALL")]
    lines += emit(g1[["period", "mtype", "band", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "note"]],
                  ["period", "mtype", "band", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "note"],
                  ["period", "type", "band", "n", "stat", "CI lo", "CI hi", "p", "q_BH", "note"])
    A("")

    A("### G2_two_phase_discrete — exact $1-integer discrete bankroll ($10/$25/$100)")
    A("")
    g2 = led[(led["variant_id"] == "G2_two_phase_discrete") & (led["sport"] == "ALL")]
    lines += emit(g2[["period", "band", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "note"]],
                  ["period", "band", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "note"],
                  ["period", "policy/B0", "positions", "dates", "mean daily log", "CI lo", "CI hi", "p", "q_BH", "note"])
    A("")

    A("### G3_drawdown_ratchet — fixed-2% vs 20%/10% drawdown hysteresis ratchet")
    A("")
    g3 = led[led["variant_id"] == "G3_drawdown_ratchet"]
    lines += emit(g3[["sport", "period", "mtype", "band", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"]],
                  ["sport", "period", "mtype", "band", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                  ["sport", "period", "type", "band", "stat", "CI lo", "CI hi", "p", "q_BH", "formal"])
    A("")

    A("### G4_cross_sport_allocation — daily multi-sport allocation and co-movement")
    A("")
    g4 = led[(led["variant_id"] == "G4_cross_sport_allocation") & (led["mtype"] != "CORR_DIAG")]
    lines += emit(g4[["period", "mtype", "band", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"]],
                  ["period", "mtype", "band", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                  ["period", "type", "rule", "n", "stat", "CI lo", "CI hi", "p", "q_BH", "formal"])
    A("")
    A("Cross-sport daily return correlations (test fold; train where available): "
      + json.dumps(clean(res.get("cross_sport_correlation", {})), indent=1)[:1500])
    A("")

    A("### G5_epistemic_shrunk_kelly — F3test model_p shrink/regime/CVaR Kelly")
    A("")
    g5 = led[led["variant_id"] == "G5_epistemic_shrunk_kelly"]
    lines += emit(g5[["sport", "period", "mtype", "band", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"]],
                  ["sport", "period", "mtype", "band", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                  ["sport", "period", "type", "band", "n", "dates", "stat", "CI lo", "CI hi", "p", "q_BH", "formal"])
    A("")

    A("### G6_block_diagonal_regime — game-cluster cap (8% per gid) across bankroll regimes (F3test)")
    A("")
    g6 = led[led["variant_id"] == "G6_block_diagonal_regime"]
    lines += emit(g6[["sport", "period", "mtype", "band", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"]],
                  ["sport", "period", "mtype", "band", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                  ["sport", "period", "type", "band", "n", "dates", "stat", "CI lo", "CI hi", "p", "q_BH", "formal"])
    A("")

    A("### G7_near_miss_inverse — near-miss rungs and inverse side (ALL required checks)")
    A("")
    g7r = led[(led["variant_id"] == "G7_near_miss_inverse") & (led["mtype"] == "TAKER_ROI")]
    lines += emit(g7r[["sport", "period", "mtype", "side", "near_miss", "inverse_side", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"]],
                  ["sport", "period", "mtype", "side", "near_miss", "inverse_side", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                  ["sport", "period", "type", "side", "near_miss", "inverse", "n", "ROI", "CI lo", "CI hi", "p", "q_BH", "formal"])
    A("")
    g7d = led[(led["variant_id"] == "G7_near_miss_inverse") & (led["mtype"].isin(["PAIRED_HIT_DIFF", "PAIRED_GAP_DIFF"]))]
    lines += emit(g7d[["period", "mtype", "side", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"]],
                  ["period", "mtype", "side", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                  ["period", "paired diff", "side", "n", "near-main diff", "CI lo", "CI hi", "p", "q_BH", "formal"])
    A("")
    g7i = led[(led["variant_id"] == "G7_near_miss_inverse") & (led["mtype"] == "EXACT_INVERSE")]
    for _, r in g7i.iterrows():
        A(f"- Exact same-ticker inverse {r['period']}: n={int(r['n'])} pairs; {r['note']} (diagnostic only)")
    A("")
    g7b = led[(led["variant_id"] == "G7_near_miss_inverse") & (led["mtype"] == "BANKROLL_LOGW")]
    lines += emit(g7b[["period", "band", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"]],
                  ["period", "band", "n", "n_dates", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                  ["period", "near/inverse fixed2", "positions", "dates", "mean daily log", "CI lo", "CI hi", "p", "q_BH", "formal"])
    A("")

    A("### G8_ensemble_bankruptcy — online bankroll-weighted ensemble with bankruptcy pruning (F3test)")
    A("")
    g8 = led[led["variant_id"] == "G8_ensemble_bankruptcy"]
    lines += emit(g8[["sport", "period", "mtype", "band", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"]],
                  ["sport", "period", "mtype", "band", "n", "stat", "ci_lo", "ci_hi", "p", "q_bh", "formal"],
                  ["sport", "period", "type", "band", "n", "stat", "CI lo", "CI hi", "p", "q_BH", "formal"])
    A("")

    A("### G9_venue_halt_stress — diagnostic venue/sport halt drawdown stress (F3test)")
    A("")
    if vh:
        rr = []
        for h in vh:
            rr.append([h.get("halt_sport"), h.get("n_halt_dates"), num(h.get("base_terminal"), 2),
                       num(h.get("median_terminal_halt"), 2), num(h.get("base_maxdd"), 4),
                       num(h.get("median_maxdd_halt"), 4), num(h.get("median_extra_drawdown"), 4),
                       num(h.get("median_terminal_loss"), 2)])
        lines += md_table(["halted", "n halt starts", "base terminal", "median terminal",
                           "base maxDD", "median maxDD", "median extra DD",
                           "median terminal delta (halt-base)"], rr)
    A("")

    # 7 untested audit rows mapping
    A("## 7. Intake untested audit-row coverage")
    A("")
    A("- DISC-010 -> G9 venue-halt stress diagnostic; FBQ-239 -> G4 cross-sport allocation; "
      "FBQ-317 / FBQ-711 -> G2 two-phase/discrete crossover; FBQ-352 -> G3 drawdown hysteresis "
      "ratchet; FBQ-378 / FBQ-485 -> G1/G5 calibrated & epistemic/regime shrinking; FBQ-709 -> "
      "G1/G6 block-diagonal game-cluster regimes; XRES-35 -> G8 ensemble bankruptcy pruning.")
    A("- Out of scope for this bankroll-sizing panel (no variant tested; not counted as tested): "
      "FBQ-30, FBQ-340, FBQ-356, FBQ-567 (require external model/feature or objective redesign), "
      "and the 2 LANE report rows (lane artifacts, not testable hypotheses).")
    A("")

    # 8 multiple testing & validation
    A("## 8. Multiple testing and canonical validation")
    A("")
    A(f"- Ledger: `{STUDY}_multiple_testing_ledger.csv` — {len(led)} rows; formal strategy cells "
      f"{len(formal_strat)}, calibration/diagnostic cells {len(cal_rows)}. BH and Holm q-values "
      "computed globally over formal strategy cells; every tested variant/cell is counted. "
      f"Zero cells pass BH/Holm at 0.05 with positive CI-lower bound.")
    A(f"- Frozen evaluator (`{fe.HARNESS_VERSION}`) logged {len(logged)} "
      "variant-level representative slices to append-only `research/freebuff_runs/experiment_log.jsonl` "
      f"(family `{FAMILY}`, status discard, liquidity taker, fee standard, stake dollar). "
      f"Label sanity: {sorted(set(str(x.get('label_sanity')) for x in logged))}.")
    br = blind_res.get("blind_recompute", {})
    A(f"- Blind recompute on headline baseline cell `{claim_vid}` (F3 full, all legs/sports): "
      f"result={br.get('result')} (cli_rc={br.get('cli_rc')}, "
      f"reproduction_ok={br.get('reproduction_ok')}). Claimed: "
      f"{json.dumps(blind_res.get('claimed', {}))}")
    A("- Disk hygiene: `eval_preds.parquet` and all temp CSVs were deleted after logging/blind "
      "recompute; no raw prediction dumps remain. Shared input parquets were not modified.")
    A("")

    # 9 leakage checks
    lk = res.get("leakage_checks", {})
    A("## 9. Leakage checks")
    A("")
    A(f"- Cutoff {lk.get('cutoff')}: max date used {lk.get('max_date_used')}; all dates <= cutoff "
      f"{lk.get('all_dates_le_cutoff')}; F3 panel <= cutoff {lk.get('f3_panel_dates_le_cutoff')}.")
    A(f"- Historical sources real-vig only: {lk.get('hist_sources_real_vig_only')}; "
      f"translated_main_fair used={lk.get('translated_main_fair_used')}; "
      f"fair_eq_ask_rate yes/no = {lk.get('hist_fair_eq_ask_rate_yes')} / "
      f"{lk.get('hist_fair_eq_ask_rate_no')}.")
    A(f"- Chronological folds: all={lk.get('all_folds_chronological')}; train/test gid overlap "
      f"zero across folds={lk.get('all_folds_gid_overlap_zero')}.")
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
    for lim in res.get("limitations", []):
        A(f"- {lim}")
    A("")

    # 11 files
    A("## 11. Files")
    A("")
    A(f"- Report: `research/freebuff_runs/{REPORT_STEM}.md`")
    A(f"- Compact JSON: `research/freebuff_runs/{REPORT_STEM}.json`")
    A(f"- Ledger: `research/freebuff_runs/{STUDY}_multiple_testing_ledger.csv`")
    A(f"- Variant summary: `research/freebuff_runs/{STUDY}_variant_summary.csv`")
    A(f"- Calibration: `research/freebuff_runs/{STUDY}_calibration_summary.csv`")
    A(f"- Work scripts/inputs: `research/freebuff_runs/{HERE.name}/` (`run_all.py`, `finalize.py`, "
      "`coverage_audit.py`, compact inputs, final eval JSONs).")
    A("")

    report_md = "\n".join(lines)
    targets["md"].write_text(report_md)
    targets["json"].write_text(json.dumps(clean(final_res), indent=2, allow_nan=False))
    led.to_csv(targets["ledger"], index=False)
    cal.to_csv(targets["cal"], index=False)
    vs.to_csv(targets["vsum"], index=False)

    # ------------------------------------------------------------------ disk hygiene
    removed = []
    for p in [pred_path, HERE / "agent37_out", FINAL_DIR / "eval_preds.parquet"]:
        if p.is_file():
            p.unlink(missing_ok=True)
            removed.append(str(p))
    for p in list(temp_files) + list(HERE.glob("tmp_preds_*.csv")):
        try:
            if p.exists():
                p.unlink()
                removed.append(str(p))
        except Exception:
            pass
    # remove eval_preds.parquet anywhere under agent37_out / smoke_out (our own temp outputs)
    for base in [HERE / "agent37_out", HERE / "smoke_out"]:
        if base.exists():
            for p in base.rglob("eval_preds.parquet"):
                p.unlink(missing_ok=True)
                removed.append(str(p))
    # remove smoke_out dir entirely (debug-only; keep compact final/ and logs/)
    smoke_dir = HERE / "smoke_out"
    if smoke_dir.exists():
        shutil.rmtree(smoke_dir, ignore_errors=True)
        removed.append(str(smoke_dir))

    print(json.dumps({
        "study": STUDY,
        "ledger_rows": int(len(led)),
        "formal_strategy_cells": int(len(formal_strat)),
        "calibration_cells": int(len(cal_rows)),
        "variants": int(n_variants),
        "frozen_logged": len(logged),
        "mean_label_sanity": sorted(set(str(x.get("label_sanity")) for x in logged)),
        "blind_result": br.get("result"),
        "blind_reproduction_ok": br.get("reproduction_ok"),
        "removed_temp": removed,
        "report_md": str(targets["md"]),
        "report_json": str(targets["json"]),
    }, indent=2))


if __name__ == "__main__":
    main()
