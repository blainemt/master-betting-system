#!/usr/bin/env python3
"""Build compact study JSON + markdown report for FBQ-FS-20261229-1749-0129 near_m (lightweight)."""
import json, os, subprocess
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research/freebuff_runs"
W = RUNS / "fbq_fs_20261229_1749_0129_near_m_work"
STUDY = "FBQ-FS-20261229-1749-0129"
OUT_JSON = RUNS / f"{STUDY}_near_m_line_inversion.json"
OUT_MD = RUNS / f"{STUDY}_near_m_line_inversion.md"
OUT_LEDGER = RUNS / f"{STUDY}_near_m_variant_ledger.csv"

for p in [OUT_JSON, OUT_MD, OUT_LEDGER]:
    if p.exists():
        raise SystemExit(f"NO-OVERWRITE GUARD: target exists: {p}")
    r = subprocess.run(["git", "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode == 0:
        raise SystemExit(f"NO-OVERWRITE GUARD: target git-tracked: {p}")

r = json.load(open(W / "results.json"))
cover = json.load(open(W / "coverage_audit.json"))
inp = json.load(open(W / "input_audit.json"))
led = pd.read_csv(W / "multiple_testing_ledger.csv")
cal = pd.read_csv(W / "calibration_summary.csv")
ev = {tag: json.load(open(W / "evals" / f"eval_{tag}.json"))["metrics"]
      for tag in ["hgb", "glm", "ext_hgb", "ext_glm"]}
bl = {tag: json.load(open(W / "evals" / f"blind_result_{tag}.json"))
      for tag in ["hgb", "glm", "ext_hgb", "ext_glm"]}

def fair_skill(fname):
    df = pd.read_parquet(W / fname)
    y = df["outcome"].to_numpy(float)
    b_fair = float(np.mean((df["p_fair_side"].to_numpy(float) - y) ** 2))
    b_ask = float(np.mean((df["p_market"].to_numpy(float) - y) ** 2))
    out = {"n": int(len(df)), "brier_fair": b_fair, "brier_ask": b_ask}
    for col in ["p_model", "p_model_glm"]:
        b = float(np.mean((df[col].to_numpy(float) - y) ** 2))
        out[col + "_skill_vs_ask"] = float(1.0 - b / b_ask)
        out[col + "_skill_vs_fair"] = float(1.0 - b / b_fair)
    return out

fair_primary = fair_skill("oos_canonical_prior_nm_inverse_rows.parquet")
fair_ext = fair_skill("oos_canonical_extended_inverse_rows.parquet")

def clean(x):
    if isinstance(x, pd.DataFrame): return [clean(v) for v in x.to_dict("records")]
    if isinstance(x, pd.Series): return clean(x.to_dict())
    if isinstance(x, dict): return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)): return [clean(v) for v in x]
    if isinstance(x, (np.integer,)): return int(x)
    if isinstance(x, (np.floating, float)):
        xf = float(x); return None if (np.isnan(xf) or np.isinf(xf)) else xf
    if isinstance(x, np.bool_): return bool(x)
    if x is None or x is pd.NA: return None
    return x

def compact_m(m):
    keys = ["n", "hit_rate", "hit_rate_wilson95", "brier", "brier_model", "brier_market",
            "brier_skill_vs_market", "log_loss", "log_loss_market", "ece_10bin",
            "roi_pre_fee", "roi_post_fee", "roi_post_fee_boot95_row",
            "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0",
            "roi_one_contract_post_fee", "fees_total_usd", "capital_pre_fee_usd",
            "pnl_pre_fee_usd", "pnl_post_fee_usd", "date_min", "date_max", "n_clusters",
            "label_sanity"]
    return {k: m.get(k) for k in keys if k in m}

nm = r["near_miss_diagnostics"]["splits"]
hist_a = r["data_coverage"]["hist"]
f3_a = r["data_coverage"]["f3"]
caus = r["data_coverage"]["prior_box_features"]
mt = r["multiple_testing"]
leak = r["leakage_checks"]

st = led[led.family == "strategy_rules"].copy()
st_rows = st[~st.insufficient_n].sort_values("roi_post_fee", ascending=False)
def rec(row):
    d = row.to_dict() if hasattr(row, "to_dict") else dict(row)
    out = {}
    for k, v in d.items():
        if isinstance(v, (list, tuple, dict, np.ndarray)):
            out[k] = clean(v)
        elif isinstance(v, (bool, np.bool_)):
            out[k] = bool(v)
        elif v is None or v is pd.NA:
            out[k] = None
        elif isinstance(v, (int, float, np.integer, np.floating)):
            out[k] = None if (np.isnan(float(v)) or np.isinf(float(v))) else float(v)
        else:
            out[k] = str(v)
    return out
st_top = [rec(x) for x in st_rows.head(15).to_dict("records")]
st_sig = int((st.q_bh_global <= 0.05).sum())
r1_cells = [rec(x) for x in st[st.variant_id.str.contains(r"R1_low|R1_high|R1_any", regex=True)].to_dict("records")]
r5_cells = [rec(x) for x in st[st.variant_id.str.contains("R5_")].to_dict("records")]

cal_f = cal[(cal["fold"] == "F3") & (cal["target"] == "side_hit_over")]
cal_f3 = {str(row["prob_source"]): {k: rec(row).get(k) for k in ["n", "ece_10bin", "cal_slope", "brier", "mean_pred", "hit_rate"]}
          for _, row in cal_f.iterrows()}

def blind_rec(tag):
    b = bl[tag]
    return {
        "result": b.get("result"), "reproduction_ok": b.get("reproduction_ok"),
        "promotion_edge": b.get("promotion_edge"),
        "brier_skill_vs_market": b.get("brier_skill_vs_market"),
        "split": b.get("split"), "edge_notes": b.get("edge_notes", []),
        "n_claims_matched": sum(1 for c in b.get("comparisons", []) if c.get("status") == "MATCH"),
        "n_claims": len(b.get("comparisons", [])),
    }

comp = {
    "study_id": STUDY,
    "title": "Near-miss line inversion (NBA player props): fresh replication with F3 extended through 2026-12-26 (18 ET dates)",
    "verdict": "NO EDGE",
    "edge": False,
    "deployable": False,
    "date": "2026-12-29",
    "holdout_max_used_for_fitting": "2026-12-26",
    "headline": {
        "near_miss_share_hist": nm["hist_all"]["near_miss_any_share"],
        "near_miss_share_f3_main": nm["f3_main"]["near_miss_any_share"],
        "inverse_conditional_roi_post_hist": nm["hist_all"]["inverse_conditional_near_miss"]["roi_post_fee"],
        "inverse_conditional_roi_post_f3_main": nm["f3_main"]["inverse_conditional_near_miss"]["roi_post_fee"],
        "canonical_oos_n": ev["hgb"]["n"],
        "canonical_oos_roi_post_fee": ev["hgb"]["roi_post_fee"],
        "canonical_oos_roi_post_fee_ci95_cluster": ev["hgb"]["roi_post_fee_boot95_cluster"],
        "canonical_oos_hit_rate": ev["hgb"]["hit_rate"],
        "canonical_oos_brier_hgb": ev["hgb"]["brier"],
        "canonical_oos_brier_glm": ev["glm"]["brier"],
        "canonical_oos_brier_market_ask": ev["hgb"]["brier_market"],
        "canonical_oos_brier_skill_vs_market_hgb": ev["hgb"]["brier_skill_vs_market"],
        "canonical_oos_brier_skill_vs_market_glm": ev["glm"]["brier_skill_vs_market"],
        "canonical_oos_brier_skill_vs_fair_hgb": fair_primary["p_model_skill_vs_fair"],
        "canonical_oos_brier_skill_vs_fair_glm": fair_primary["p_model_glm_skill_vs_fair"],
        "extended_oos_n": ev["ext_hgb"]["n"],
        "extended_oos_roi_post_fee": ev["ext_hgb"]["roi_post_fee"],
        "extended_oos_roi_post_fee_ci95_cluster": ev["ext_hgb"]["roi_post_fee_boot95_cluster"],
        "extended_oos_hit_rate": ev["ext_hgb"]["hit_rate"],
        "extended_oos_brier_skill_vs_market_hgb": ev["ext_hgb"]["brier_skill_vs_market"],
        "extended_oos_brier_skill_vs_market_glm": ev["ext_glm"]["brier_skill_vs_market"],
        "extended_oos_brier_skill_vs_fair_glm": fair_ext["p_model_glm_skill_vs_fair"],
        "blind_primary_hgb_result": bl["hgb"].get("result"),
        "blind_primary_hgb_promotion_edge": bl["hgb"].get("promotion_edge"),
        "blind_primary_glm_result": bl["glm"].get("result"),
        "blind_extended_hgb_result": bl["ext_hgb"].get("result"),
        "blind_extended_glm_result": bl["ext_glm"].get("result"),
        "comment": "Post-game-selected inverse-side hit rate on near-miss rows is 100% by construction and NOT tradable. "
                   "Pregame inverse rules have raw hit-rate tilts but the market ask premium and taker fees absorb them. "
                   "Primary canonical OOS n=19,677 post-fee ROI -8.49% (cluster CI strictly below 0, p=1.0); "
                   "extended union n=35,133 ROI -8.09% (CI strictly below 0, p=1.0). GLM Brier skill vs real ask is small "
                   "positive (+0.368% primary / +0.250% extended) but only +0.061% / -0.033% vs no-vig fair; no economic edge.",
    },
    "data_coverage": {
        "hist": hist_a,
        "f3": f3_a,
        "f3_input_audit": inp,
        "f3_coverage_audit": cover,
        "prior_box_features": caus,
    },
    "near_miss_diagnostics": {
        "splits": nm,
        "by_market": r["near_miss_diagnostics"]["by_market"],
        "by_line_top": r["near_miss_diagnostics"]["by_line_top"][:12],
    },
    "prior_gap_rule_R1": {
        "definition": "R1: prior played-game stat == today line - 0.5 -> bet UNDER today; == today line + 0.5 -> bet OVER today; any = either. "
                      "Extended: R1t tight spread<=0.03, R2 last-2-game mean gap +/-0.5, R3 both last two games at gap +/-0.5 same side, "
                      "R4 prior gap +/-1.5, R5 prior near-miss x injury flag (F3 only).",
        "R1_cells": r1_cells,
        "R5_cells": r5_cells,
        "all_rule_cells": r["prior_gap_rules"],
        "differential_tests": r["prior_gap_tests"],
        "subgroup_tests": r["subgroup_tests"],
    },
    "model_oos": {
        "folds": "F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test Dec-2026 F3 main (zero refit). F3_all = all rungs sensitivity.",
        "models": "GLM logistic (standardized, L2) and HistGradientBoostingClassifier (150 iters) wrapped in CalibratedClassifierCV cv=3 sigmoid; baselines: market fair for side_hit, smoothed market x line empirical (alpha=20) for near_miss_any.",
        "records": [rec(x) for x in r["model_records"]],
        "calibration_f3_side_hit": cal_f3,
    },
    "feature_candidates": {
        "rows": int((led.family == "feature_candidates").sum()),
        "significant_global_bh": [rec(x) for x in led[(led.family == "feature_candidates") & (led.q_bh_global <= 0.05)][
            ["variant_id", "split", "dbrier", "p_value", "q_bh_global", "note"]].to_dict("records")],
        "note": "120 residual tests (20 features x 2 targets x 3 folds); injury_flag constant in training folds is skipped with p=1.0. "
                "Five global-BH hits, all economically negligible: rest_days F1 worse (+0.001065), prior_nm_low F3 (-0.000138), "
                "last2_nm_low F3 (-0.000166), both_nm_low F3 (-0.000184), team_pace10 F3 (+0.000006).",
    },
    "strategies_oos": {
        "n_ledger_rows": int(len(st)),
        "n_with_n_ge_30": int((~st.insufficient_n).sum()),
        "n_insufficient": int(st.insufficient_n.sum()),
        "description": "Rules R1 prior-game near-miss, R1t tight spread<=0.03, R2 last-2-game mean gap, R3 both last two games gap, "
                       "R4 prior gap +/-1.5, R5 prior near-miss x injury flag (F3 only), across F1/F2/OOS_hist/F3_main/F3_all; "
                       "plus model edge rules R2/R3. Price band 0.10-0.90, spread<=0.05, flat-$1 exact Kalshi taker fee, cluster bootstrap by game (B=1500).",
        "top_cells_by_roi_post_fee": st_top,
        "BH_significant_cells": st_sig,
        "min_global_bh_q_strategy": float(st.q_bh_global.min()),
        "conclusion": "No strategy cell survives multiple testing (all strategy BH q >= 0.303). Positive cells are tiny R5 injury cells "
                      "(F3_main n<25, F3_all any n=40, p=0.091, q=0.435) and small F3_main R3_both_low (+6.88%, n=168, p=0.149, q=0.619) "
                      "that have no OOS_hist support. All OOS_hist simple-rule cells except tiny R1t_tight_high (n=5) are negative. No EDGE.",
    },
    "canonical_oos_slice": {
        "definition": "F1(2024-25)+F2(2025-26)+F3_main(Dec-2026), prior_nm_low/high inverse side at real ask, price band 0.10-0.90, spread<=0.05; "
                      f"taker fees only; n={ev['hgb']['n']} rows / {ev['hgb']['n_clusters']} games.",
        "frozen_evaluator_hgb": compact_m(ev["hgb"]),
        "frozen_evaluator_glm": compact_m(ev["glm"]),
        "fair_vs_ask_brier": fair_primary,
        "raw_fair_rule_comparison": r["canonical_oos_slice"],
        "blind_recompute_hgb": blind_rec("hgb"),
        "blind_recompute_glm": dict(blind_rec("glm"), note="Reproduction matches exactly (10/10 claims). Promotion edge flag is PASS only because GLM Brier is slightly below the real ask Brier; vs no-vig fair skill is only +0.061% and post-fee ROI is -8.49% with cluster CI strictly below 0 (p=1.0), so this is NOT an economic edge."),
        "promotion_note": "Frozen evaluator logged four discard rows in research/freebuff_runs/experiment_log.jsonl (primary HGB/GLM, extended HGB/GLM). "
                          "Blind recompute reproduces all claims exactly (10/10 each, split CLEAN); HGB returns REPRO_OK_NO_EDGE, GLM reproduces with positive Brier skill vs ask only. Verdict remains NO EDGE / not deployable.",
    },
    "canonical_extended_slice": {
        "definition": "OOS F1+F2+F3_main union of R1/R2/R3/R4 inverse rules, one bet per leg, real ask, price band 0.10-0.90, spread<=0.05; "
                      f"n={ev['ext_hgb']['n']} rows / {ev['ext_hgb']['n_clusters']} games.",
        "frozen_evaluator_hgb": compact_m(ev["ext_hgb"]),
        "frozen_evaluator_glm": compact_m(ev["ext_glm"]),
        "fair_vs_ask_brier": fair_ext,
        "raw_fair_rule_comparison": r["canonical_extended_slice"],
        "blind_recompute_hgb": blind_rec("ext_hgb"),
        "blind_recompute_glm": blind_rec("ext_glm"),
    },
    "multiple_testing": mt,
    "calibration": {
        "summary_csv": str(W / "calibration_summary.csv"),
        "f3_side_hit": cal_f3,
        "note": "Market fair is well calibrated on side hit in F3 (ECE 0.0136, slope 1.038); GLM ECE 0.0173, slope 1.097; "
                "HGB F3 ECE 0.0951, slope 1.767 (overfit). Side-hit model gains do not beat market fair.",
    },
    "leakage_checks": leak,
    "guardrails": {
        "research_only": True, "no_orders_or_bets": True, "no_databases_opened": True,
        "no_live_model_edits": True, "no_git_commit_or_push": True,
        "writes_only_in_research_freebuff_runs": True,
        "synthetic_ask_ban": "No translated_main_fair rows used; hist fair_eq_ask_rate=0.0 (real-vig consensus_main, fair != ask); F3 real Kalshi bids/asks.",
        "et_slate_date_and_f3_coverage": "F3 slate_date from America/New_York conversion of game_start_ts; mismatch 0; "
                                          "full multi-date quote_time_log+results.jsonl Dec-2026 F3 coverage gate TRUE "
                                          "(623 snapshots, 565,078 matched pregame leg rows, 18 ET dates 2026-12-03..2026-12-26).",
        "maker_adverse_selection_sim": "Not applicable: this study makes no maker-priced ROI/EDGE claim; all ROI uses real taker asks and exact taker fees.",
        "compute_offload": "Agent37 Tier 2 batch job bcd25801206342e9b21f9f6d0ce50665 (instance jn2h38zbxf), 4 vCPU/8GB, 29.38s job, ~$0.00244; local Python only lightweight prep/coverage audit/frozen evaluator/blind recompute/formatting.",
        "disk_hygiene": "Raw canonical prediction parquets deleted after frozen_evaluator and blind_recompute; compact eval JSONs, blind claims/results, results.json, ledger CSV, calibration CSV, scripts, logs remain. Input snapshot copies kept in work/inputs; shared inputs untouched.",
        "no_overwrite_guard": "New report/JSON/ledger paths checked with git ls-files --error-unmatch: not tracked and absent before write. Prior studies untouched.",
        "artifacts": {
            "work_dir": str(W),
            "report_md": str(OUT_MD),
            "results_json": str(OUT_JSON),
            "ledger_csv": str(OUT_LEDGER),
            "eval_hgb": str(W / "evals/eval_hgb.json"),
            "eval_glm": str(W / "evals/eval_glm.json"),
            "eval_ext_hgb": str(W / "evals/eval_ext_hgb.json"),
            "eval_ext_glm": str(W / "evals/eval_ext_glm.json"),
            "blind_result_hgb": str(W / "evals/blind_result_hgb.json"),
            "blind_result_glm": str(W / "evals/blind_result_glm.json"),
            "blind_result_ext_hgb": str(W / "evals/blind_result_ext_hgb.json"),
            "blind_result_ext_glm": str(W / "evals/blind_result_ext_glm.json"),
            "run_all_script": str(W / "run_all.py"),
            "coverage_audit": str(W / "coverage_audit.json"),
            "calibration": str(W / "calibration_summary.csv"),
            "ledger_work": str(W / "multiple_testing_ledger.csv"),
            "full_results": str(W / "results.json"),
        },
    },
    "limitations": [
        "Half-point NBA player-prop lines only; no whole-number/push lines or NBA team markets.",
        "F3 panel is 18 ET dates 2026-12-03..2026-12-26 (main 5,597 rows; all rungs 14,625); 5 outcome-mismatch rows excluded (0.03%).",
        "Near-miss rate shifts lower in Dec-2026 F3 main (26.7% vs 36.9% historical), causing the historical market x line baseline to overpredict; model near-miss gains partly reflect this distribution shift.",
        "Injury status is only available in F3 (mostly Not listed), so injury-conditional rules are tiny and not fitted in historical folds.",
        "Team pace / opponent-allowed features cover 99.5% of legs (box coverage ends 2026-12-23; some F3 late games lack opponent mapping) and are noisy proxies.",
        "No lineup/odds-movement/closing-line features; no closing-line value; no live execution.",
        "Post-game inverse-side conditional ROI is mechanically 100% hit by construction and cannot be traded.",
        "All variants (327 ledger rows; 286 hypothesis tests) counted; multiple testing leaves no positive fee-adjusted strategy result.",
    ],
}

json.dump(clean(comp), open(OUT_JSON, "w"), indent=2)
led.to_csv(OUT_LEDGER, index=False)

# ---------------- markdown report ----------------
def pct(x, d=2):
    return "n/a" if x is None else f"{100*x:.{d}f}%"
def fnum(x, d=4):
    return "n/a" if x is None else f"{x:.{d}f}"
def pp(x, d=2):
    return "n/a" if x is None else f"{x:+.{d}f}pp"

ns = nm
lines = []
lines.append(f"# {STUDY} — Near-miss line inversion (NBA player props): fresh replication, F3 extended through 2026-12-26\n")
lines.append("**Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=false, deployable=false; high confidence for NO EDGE).")
lines.append(f"**Date:** 2026-12-29. **Holdout max used for fitting:** 2026-12-26. Research only: no bets/orders, no trading APIs, no database opened, no live model edits, no git commit/push. This is a fresh independent run under study id {STUDY}; the earlier near-miss studies (FBQ-FS-20261228-0809-0009 and FBQ-FS-20261228-1901-0033) are untouched.\n")
lines.append("**Strongest result first:** near-miss losses are common on half-point NBA player-prop lines — **"
             f"{pct(ns['hist_all']['near_miss_any_share'])}** of all 2023-24..2025-26 legs ({hist_a['rows']:,}) finish exactly 0.5 from the line "
             f"({hist_a['near_miss_any_n']:,} rows; {ns['hist_all']['inverse_conditional_near_miss']['n']:,} with a valid inverse ask), and "
             f"**{pct(r['near_miss_diagnostics']['by_market']['hist_all']['tpm']['near_miss_any_share'])}** of 3-pointers-made legs do. "
             "Conditional on a near-miss loss, the inverse side at the same line wins **100%** by construction and post-fee conditional ROI is "
             f"**{pct(ns['hist_all']['inverse_conditional_near_miss']['roi_post_fee'])}** (hist) / "
             f"**{pct(ns['f3_main']['inverse_conditional_near_miss']['roi_post_fee'])}** (Dec-2026 F3 main). "
             "That is a **post-game-selected mechanical diagnostic, not a tradable edge**. Every pregame-observable inversion rule tested "
             "(prior-game gap, tight-spread, last-2-game mean gap, repeat 2-game near-miss, ±1.5 gap, injury-flagged near-miss) shows some raw hit-rate tilt "
             "but the market ask premium and taker fees absorb it: primary canonical OOS slice "
             f"n={ev['hgb']['n']:,} gives hit rate **{pct(ev['hgb']['hit_rate'])}**, post-fee ROI **{pct(ev['hgb']['roi_post_fee'])}** "
             f"(game-cluster 95% CI [{pct(ev['hgb']['roi_post_fee_boot95_cluster'][0])}, {pct(ev['hgb']['roi_post_fee_boot95_cluster'][1])}], p=1.0); "
             f"extended union OOS slice n={ev['ext_hgb']['n']:,} gives ROI **{pct(ev['ext_hgb']['roi_post_fee'])}** "
             f"(CI [{pct(ev['ext_hgb']['roi_post_fee_boot95_cluster'][0])}, {pct(ev['ext_hgb']['roi_post_fee_boot95_cluster'][1])}], p=1.0). "
             "Blind recompute reproduces all claims exactly for HGB and GLM on both slices; HGB returns REPRO_OK_NO_EDGE, GLM's Brier is only "
             f"+{100*ev['glm']['brier_skill_vs_market']:.3f}%/+{100*ev['ext_glm']['brier_skill_vs_market']:.3f}% below the real ask "
             f"(and only {100*fair_primary['p_model_glm_skill_vs_fair']:+.3f}%/{100*fair_ext['p_model_glm_skill_vs_fair']:+.3f}% vs no-vig fair), with ROI deeply negative. "
             f"No strategy cell survives multiple testing (all strategy BH q ≥ {st.q_bh_global.min():.3f}).\n")

lines.append("## 1. Data, coverage, and fixed splits\n")
lines.append(f"- **Historical prop panel (`hist_panel.parquet`, 2023-24..2025-26):** {hist_a['rows']:,} rows / {hist_a['dates']} dates / {hist_a['gids']:,} games; "
             f"dates {hist_a['date_min']}..{hist_a['date_max']}; seasons 2023-24 ({hist_a['seasons'].get('2023-24',0):,}), "
             f"2024-25 ({hist_a['seasons'].get('2024-25',0):,}), 2025-26 ({hist_a['seasons'].get('2025-26',0):,}); markets pts "
             f"{hist_a['markets'].get('pts',0):,}, reb {hist_a['markets'].get('reb',0):,}, ast {hist_a['markets'].get('ast',0):,}, tpm {hist_a['markets'].get('tpm',0):,}; all half-point lines. "
             f"Real-vig `consensus_main` prices: fair over `p_market = yes_ask/(yes_ask+no_ask)`; side prices used for betting are the real asks (`yes_ask` for over, `no_ask` for under). "
             f"`y == (actual > line)` consistency **{hist_a['y_consistency']:.4f}**; `fair_eq_ask_rate = {hist_a['fair_eq_ask_rate']}` (no zero-vig synthetic-ask rows).")
lines.append(f"- **Dec-2026 F3 Kalshi prop panel (`f3_panel.parquet`):** {f3_a['rows_raw']:,} raw rows / {f3_a['rows_scored']:,} scored; "
             f"**{f3_a['dates']} ET dates** {f3_a['date_min']}..{f3_a['date_max']}; {f3_a['gids']} games; real Kalshi bids/asks/mids and ET `slate_date`. "
             "Actuals joined from `batch19_box.parquet` (preferred, includes 2026-12-26) and 2026-27 `box_compact.parquet` fallback, matched on `gid+pid` with box date equal to the leg ET slate date; DNP/min≤0 excluded. "
             f"Exclusions: unmatched box {f3_a['excluded_unmatched_box']}, date mismatch {f3_a['excluded_date_mismatch']}, DNP {f3_a['excluded_dnp']}, "
             f"**outcome mismatch {f3_a['excluded_outcome_mismatch']}** (over 0.03%, Kalshi settlement vs box score; excluded); ET `slate_date` mismatch vs `game_start_ts` **{f3_a['et_date_mismatch_vs_game_start_ts']}**. "
             f"Main-line subset (per game+player+market, line closest to 50c mid): **{f3_a['main_rows']:,} rows**; all-rungs sensitivity: **{f3_a['rows_scored']:,} rows**.")
lines.append(f"- **F3 coverage audit (`coverage_audit.json`):** `results.jsonl` settled {cover['results_total_settled']:,} (NBA prop {cover['results_nba_prop_settled']:,}); "
             f"`quote_time_log` Dec-2026 F3 global coverage: {cover['f3_global']['n_snapshots']} snapshots, **{cover['f3_global']['matched_pregame_legs_rows']:,} matched pregame leg rows**, "
             f"**{cover['f3_global']['n_et_dates']} ET dates** {cover['f3_global']['date_min']}..{cover['f3_global']['date_max']} → gate 15+ dates / 23k+ legs **{cover['f3_global']['f3_global_gate_15dates_23klegs']}**; "
             f"NBA main prop series (`KXNBAPTS/KXNBAREB/KXNBAAST/KXNBA3PT`) {cover['f3_nba_main_props']['nba_prop_rows_pregame_seen']:,} pregame-seen rows, "
             f"{cover['f3_nba_main_props']['unique_tickers']:,} unique tickers, {cover['f3_nba_main_props']['n_games']} games. Not a single-date `real_kalshi_combos.jsonl` slice.")
lines.append(f"- **Strictly-prior features:** last-5/10 game rolling stats, std, minutes, rest days, back-to-back, games-in-7-days, over rates at today's line, line gap/z-score, prior-minus-line, prior near-miss flags, starter rate, last-2-game mean gap, prior-2 gap, repeat 2-game near-miss, ±1.5 gap, minutes trend, team pace / opponent-allowed rolling 10-game means. "
             f"All use only box games with ET date strictly before the leg's ET date (left `searchsorted`; **violations = {caus['prior_box_violations']}**; {caus['legs_with_prior_box']:,} / {caus['legs_total']:,} legs have a prior box row). "
             "Injury status is available only in F3.")
lines.append("- **Walk-forward splits (strictly chronological):** F1 train 2023-24 → test 2024-25; F2 train 2023-24+2024-25 → test 2025-26; F3 train 2023-24..2025-26 → test Dec-2026 F3 main with **zero refit** (max train date 2026-04-12 ≤ 2026-12-26).\n")

lines.append("## 2. Near-miss and inverse-side diagnostics (descriptive; post-game selected)\n")
lines.append("Half-point lines have no pushes. Definitions: over-side near-miss loss = `actual = line − 0.5` (`y=0` → inverse under wins); under-side near-miss loss = `actual = line + 0.5` (`y=1` → inverse over wins). The inverse side at the same line wins **100%** of near-miss rows by construction; its conditional ROI is computed from the real inverse ask.\n")
lines.append("| Split | n | Near-miss any | Over-loss near-miss | Under-loss near-miss | Inverse cond. n | Inverse cond. post-fee ROI |")
lines.append("|---|---:|---:|---:|---:|---:|---:|")
for k in ["hist_all", "hist_2023-24", "hist_2024-25", "hist_2025-26", "oos_hist", "f3_main", "f3_all"]:
    b = ns[k]; inv = b["inverse_conditional_near_miss"]
    lines.append(f"| {k} | {b['n']:,} | {pct(b['near_miss_any_share'])} | {pct(b['over_loss_near_miss_share'])} | {pct(b['under_loss_near_miss_share'])} | {inv['n']:,} | {pct(inv['roi_post_fee'])} |")
lines.append("")
bmh = r["near_miss_diagnostics"]["by_market"]["hist_all"]
bmf = r["near_miss_diagnostics"]["by_market"]["f3_main"]
lines.append("- **By market (hist_all / f3_main near-miss share):** pts "
             f"{pct(bmh['pts']['near_miss_any_share'])} / {pct(bmf['pts']['near_miss_any_share'])}; reb "
             f"{pct(bmh['reb']['near_miss_any_share'])} / {pct(bmf['reb']['near_miss_any_share'])}; ast "
             f"{pct(bmh['ast']['near_miss_any_share'])} / {pct(bmf['ast']['near_miss_any_share'])}; tpm "
             f"{pct(bmh['tpm']['near_miss_any_share'])} / {pct(bmf['tpm']['near_miss_any_share'])}.")
tl = r["near_miss_diagnostics"]["by_line_top"][:4]
lines.append("- **Highest near-miss lines (hist_all):** " + "; ".join(
    f"{x['market']} {x['line']} (n={x['n']:,}) {pct(x['near_miss_share'])}" for x in tl) + ".")
lines.append("- **Caveat:** these inverse-conditional numbers select rows after the final stat is known. They are diagnostics only, are excluded from EDGE claims and from multiplicity testing, and cannot be traded.\n")

lines.append("## 3. Pregame-observable inverse rules (R1 replication + extensions R1t/R2-R5)\n")
lines.append("All rules bet the inverse side at the same line at the real ask, price band 0.10–0.90, spread ≤ 0.05, flat-$1 exact Kalshi taker fee, cluster bootstrap by game (B=1500). Definitions: **R1** prior played-game stat = today's line − 0.5 → under, or + 0.5 → over; **R1t** same with spread ≤ 0.03; **R2** last-2-game mean stat = line ± 0.5; **R3** both of last two games at line ± 0.5 on the same side; **R4** prior stat = line ± 1.5; **R5** R1 × injury flag (F3 only).\n")
lines.append("| Strategy cell | Split | n | Hit | Mean ask | Post-fee ROI | p(ROI≤0) | BH q |")
lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
for row in st_top[:10]:
    lines.append(f"| {row['variant_id'].replace('strategy_','')} | {row['split']} | {int(row['n'])} | {pct(row['hit_rate'])} | {fnum(row['mean_price'])} | {pct(row['roi_post_fee'])} | {fnum(row['p_value'],3)} | {fnum(row['q_bh_global'],3)} |")
lines.append("")
lines.append(f"- Raw differential hit-rate tests show significant tilts (e.g. F3_main prior_nm_low under-hit +{r['prior_gap_tests'][[x['split'] for x in r['prior_gap_tests']].index('f3_main')]['diff_pp']:.2f}pp; "
             f"prior_nm_high over-hit +{[x['diff_pp'] for x in r['prior_gap_tests'] if x['split']=='f3_main' and x['rule']=='prior_nm_high_over_hit'][0]:.2f}pp), but these do not adjust for price and are mostly already in the ask. "
             f"No strategy cell survives multiple testing (min strategy global BH q = {st.q_bh_global.min():.3f}); positive cells are tiny R5 injury cells and small F3_main cells without OOS_hist support. "
             "All OOS_hist simple-rule cells except a 5-row R1t_tight_high cell are negative post-fee. No EDGE.\n")

lines.append("## 4. Model OOS results and calibration\n")
lines.append("| Fold | Target | Model | n | Brier | Base Brier | ΔBrier vs base | p | Brier skill vs ask | ECE | Slope |")
lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for m in r["model_records"]:
    if m["target"] == "side_hit_over":
        lines.append(f"| {m['fold']} | side_hit_over | {m['model']} | {m['n']:,} | {m['brier']:.5f} | {m['brier_base']:.5f} | {m['dbrier']:+.6f} | {fnum(m['dbrier_p_two'],4)} | {pct(m.get('brier_skill_vs_ask'))} | {fnum(m.get('ece_10bin'),4)} | {fnum(m.get('cal_slope'),3)} |")
lines.append("")
lines.append("| Fold | Target | Model | n | Brier | Base Brier | ΔBrier vs base | p |")
lines.append("|---|---|---|---:|---:|---:|---:|---:|")
for m in r["model_records"]:
    if m["target"] == "near_miss_any":
        lines.append(f"| {m['fold']} | near_miss_any | {m['model']} | {m['n']:,} | {m['brier']:.5f} | {m['brier_base']:.5f} | {m['dbrier']:+.6f} | {fnum(m['dbrier_p_two'],4)} |")
lines.append("")
lines.append(f"- **Side hit:** no OOS Brier gain vs market fair. F1 GLM +0.00031 worse / HGB +0.00054 worse; F2 GLM -0.00008 p=0.63 / HGB -0.00033 p=0.04; F3 GLM +0.00041 p=0.05 / HGB +0.01292 worse (ECE {fnum(cal_f3['hgb']['ece_10bin'],4)}, slope {fnum(cal_f3['hgb']['cal_slope'],3)} overfit).")
lines.append(f"- **Near-miss-any:** mixed tiny statistical signal only; GLM worse F1/F2 (+0.0049/+0.0055) but better F3_main (-0.00216 p=0.18) and F3_all (-0.02155, distribution shift); HGB F1 -0.00044 p=0.02, F2 -0.00009 p=0.57, F3_main -0.00125 p=0.08, F3_all -0.00748. No direction predictability.")
lines.append(f"- **Calibration (`calibration_summary.csv`):** F3 side-hit market fair ECE {fnum(cal_f3['market_fair']['ece_10bin'],4)}, slope {fnum(cal_f3['market_fair']['cal_slope'],3)}; GLM ECE {fnum(cal_f3['glm']['ece_10bin'],4)}, slope {fnum(cal_f3['glm']['cal_slope'],3)}; HGB ECE {fnum(cal_f3['hgb']['ece_10bin'],4)}, slope {fnum(cal_f3['hgb']['cal_slope'],3)}.\n")

lines.append("## 5. Frozen evaluator and blind recompute results\n")
lines.append(f"**Frozen evaluator canonical primary (R1 low/high inverse, OOS F1+F2+F3_main, real ask, taker fees, n={ev['hgb']['n']:,} / {ev['hgb']['n_clusters']} games):**\n")
lines.append("| Metric | HGB | GLM |")
lines.append("|---|---:|---:|")
lines.append(f"| Hit rate | {pct(ev['hgb']['hit_rate'])} | {pct(ev['glm']['hit_rate'])} |")
lines.append(f"| Brier | {ev['hgb']['brier']:.6f} | {ev['glm']['brier']:.6f} |")
lines.append(f"| Brier market (ask) | {ev['hgb']['brier_market']:.6f} | {ev['glm']['brier_market']:.6f} |")
lines.append(f"| Brier skill vs ask | {100*ev['hgb']['brier_skill_vs_market']:+.3f}% | {100*ev['glm']['brier_skill_vs_market']:+.3f}% |")
lines.append(f"| Brier skill vs no-vig fair ({fair_primary['brier_fair']:.6f}) | {100*fair_primary['p_model_skill_vs_fair']:+.3f}% | {100*fair_primary['p_model_glm_skill_vs_fair']:+.3f}% |")
lines.append(f"| Log loss | {ev['hgb']['log_loss']:.5f} | {ev['glm']['log_loss']:.5f} |")
lines.append(f"| ECE (10 bins) | {ev['hgb']['ece_10bin']:.4f} | {ev['glm']['ece_10bin']:.4f} |")
lines.append(f"| ROI pre-fee | {pct(ev['hgb']['roi_pre_fee'])} | {pct(ev['glm']['roi_pre_fee'])} |")
lines.append(f"| ROI post-fee | {pct(ev['hgb']['roi_post_fee'])} | {pct(ev['glm']['roi_post_fee'])} |")
lines.append(f"| Cluster 95% CI post-fee | [{pct(ev['hgb']['roi_post_fee_boot95_cluster'][0])}, {pct(ev['hgb']['roi_post_fee_boot95_cluster'][1])}] | [{pct(ev['glm']['roi_post_fee_boot95_cluster'][0])}, {pct(ev['glm']['roi_post_fee_boot95_cluster'][1])}] |")
lines.append(f"| p(ROI≤0) | {ev['hgb']['p_value_roi_post_fee_le0']} | {ev['glm']['p_value_roi_post_fee_le0']} |")
lines.append(f"| Label sanity | {ev['hgb'].get('label_sanity')} | {ev['glm'].get('label_sanity')} |")
lines.append("")
lines.append(f"**Frozen evaluator canonical extended (union R1/R2/R3/R4, one bet per leg, n={ev['ext_hgb']['n']:,} / {ev['ext_hgb']['n_clusters']} games):**\n")
lines.append("| Metric | HGB | GLM |")
lines.append("|---|---:|---:|")
lines.append(f"| Hit rate | {pct(ev['ext_hgb']['hit_rate'])} | {pct(ev['ext_glm']['hit_rate'])} |")
lines.append(f"| Brier | {ev['ext_hgb']['brier']:.6f} | {ev['ext_glm']['brier']:.6f} |")
lines.append(f"| Brier market (ask) | {ev['ext_hgb']['brier_market']:.6f} | {ev['ext_glm']['brier_market']:.6f} |")
lines.append(f"| Brier skill vs ask | {100*ev['ext_hgb']['brier_skill_vs_market']:+.3f}% | {100*ev['ext_glm']['brier_skill_vs_market']:+.3f}% |")
lines.append(f"| Brier skill vs no-vig fair ({fair_ext['brier_fair']:.6f}) | {100*fair_ext['p_model_skill_vs_fair']:+.3f}% | {100*fair_ext['p_model_glm_skill_vs_fair']:+.3f}% |")
lines.append(f"| ROI pre-fee | {pct(ev['ext_hgb']['roi_pre_fee'])} | {pct(ev['ext_glm']['roi_pre_fee'])} |")
lines.append(f"| ROI post-fee | {pct(ev['ext_hgb']['roi_post_fee'])} | {pct(ev['ext_glm']['roi_post_fee'])} |")
lines.append(f"| Cluster 95% CI post-fee | [{pct(ev['ext_hgb']['roi_post_fee_boot95_cluster'][0])}, {pct(ev['ext_hgb']['roi_post_fee_boot95_cluster'][1])}] | [{pct(ev['ext_glm']['roi_post_fee_boot95_cluster'][0])}, {pct(ev['ext_glm']['roi_post_fee_boot95_cluster'][1])}] |")
lines.append(f"| p(ROI≤0) | {ev['ext_hgb']['p_value_roi_post_fee_le0']} | {ev['ext_glm']['p_value_roi_post_fee_le0']} |")
lines.append("")
lines.append("- **Blind recompute:** all 4 claims sets reproduce exactly (10/10 numeric claims each; split status CLEAN). "
             "HGB returns `REPRO_OK_NO_EDGE` on both slices (`promotion_edge FAIL`, Brier skill vs ask negative). "
             "GLM returns `PROMOTE_OK` because its Brier is slightly below the real ask Brier, but versus no-vig fair the skill is only "
             f"{100*fair_primary['p_model_glm_skill_vs_fair']:+.3f}% (primary) / {100*fair_ext['p_model_glm_skill_vs_fair']:+.3f}% (extended), "
             f"and post-fee ROI is {pct(ev['glm']['roi_post_fee'])} / {pct(ev['ext_glm']['roi_post_fee'])} with cluster CI strictly below 0 and p=1.0. "
             "This is not an economic edge. Frozen evaluator appended four discard rows for this study id to `research/freebuff_runs/experiment_log.jsonl`.\n")

lines.append("## 6. Multiple testing, calibration, and leakage checks\n")
lines.append(f"- **Multiple-testing ledger (`{OUT_LEDGER.name}`):** {mt['n_ledger_rows']} rows total = {mt['n_hypothesis_tests']} hypothesis tests + {mt['n_diagnostic_rows']} diagnostics. "
             f"Families: feature_candidates {mt['families']['feature_candidates']['rows']}, strategy_rules {mt['families']['strategy_rules']['rows']}, "
             f"model_oos {mt['families']['model_oos']['rows']}, prior_gap_tests {mt['families']['prior_gap_tests']['rows']}, "
             f"prior_gap_subgroups {mt['families']['prior_gap_subgroups']['rows']}, near_miss_diagnostic {mt['families']['near_miss_diagnostic']['rows']} (diagnostics excluded from multiplicity but listed). "
             f"Global BH q≤0.05: {mt['global_bh_q_le_005']} (mostly raw differential hit-rate tests and known worse model rows); global Holm q≤0.05: {mt['global_holm_q_le_005']}. "
             f"Zero strategy-rule cells significant (min strategy global BH q = {st.q_bh_global.min():.3f}).")
lines.append(f"- **Calibration (`calibration_summary.csv`):** market fair is well calibrated on side hit in F3 (ECE {fnum(cal_f3['market_fair']['ece_10bin'],4)}, slope {fnum(cal_f3['market_fair']['cal_slope'],3)}); "
             f"GLM ECE {fnum(cal_f3['glm']['ece_10bin'],4)}, slope {fnum(cal_f3['glm']['cal_slope'],3)}; HGB F3 ECE {fnum(cal_f3['hgb']['ece_10bin'],4)}, slope {fnum(cal_f3['hgb']['cal_slope'],3)} (overfit). "
             "Side-hit model gains do not survive calibration and do not beat market fair.")
lines.append(f"- **Leakage checks:** all dates ≤ 2026-12-26 (hist max {leak['hist_max_date']}, F3 max {leak['f3_max_date']}); folds strictly chronological with zero train/test game-id overlap; "
             f"prior-box violations {caus['prior_box_violations']}/{caus['legs_total']:,} legs; team pace/opponent-allowed use only team games strictly before the leg date; "
             f"F3 outcome mismatches excluded {leak['f3_outcome_mismatch_excluded']}; F3 ET date mismatch vs `game_start_ts` {leak['f3_et_date_mismatch_vs_game_start_ts']}; "
             f"hist outcome consistency {hist_a['y_consistency']:.4f}; no synthetic/translated_main_fair rows (`fair_eq_ask_rate = {hist_a['fair_eq_ask_rate']}`); "
             "no maker-priced claim so maker adverse-selection simulator is not applicable; no SQLite database opened.\n")

lines.append("## 7. Limitations\n")
for x in comp["limitations"]:
    lines.append(f"- {x}")
lines.append("")

lines.append("## 8. Artifacts and reproducibility\n")
lines.append("All new files are inside `research/freebuff_runs/`:\n")
lines.append(f"- Report: `{OUT_MD.name}`")
lines.append(f"- Compact results: `{OUT_JSON.name}`")
lines.append(f"- Ledger: `{OUT_LEDGER.name}`")
lines.append(f"- Work dir: `{W.name}/`")
lines.append("  - `prepare_inputs.py`, `run_all.py`, `coverage_audit.py`, `write_report.py`")
lines.append("  - `results.json`, `multiple_testing_ledger.csv`, `calibration_summary.csv`, `coverage_audit.json`, `input_audit.json`, `agent37_run_v2.log`")
lines.append("  - `evals/eval_hgb.json`, `evals/eval_glm.json`, `evals/eval_ext_hgb.json`, `evals/eval_ext_glm.json`")
lines.append("  - `evals/blind_claims_*.json`, `evals/blind_result_*.json`")
lines.append("  - `inputs/` snapshot copies of the 4 derived input parquets (`hist_panel.parquet`, `f3_panel.parquet`, `box_compact.parquet`, `batch19_box.parquet`)")
lines.append("- Commands:")
lines.append(f"  - Input prep: `python3 {W}/prepare_inputs.py`")
lines.append(f"  - Coverage audit: `python3 {W}/coverage_audit.py`")
lines.append(f"  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script {W}/run_all.py --input {W}/inputs --pip numpy --pip pandas --pip scikit-learn --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir {W}/agent37_out_v2`")
lines.append(f"  - Frozen eval (primary HGB): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <canonical dump> --study-id {STUDY} --variant-id oos_canonical_r1_prior_nm_hgb --family nba_near_miss_line_inversion --status discard --liquidity taker --stake dollar --bootstrap 2000 --log research/freebuff_runs/experiment_log.jsonl --out {W}/evals/eval_hgb.json` (GLM adds `--col p_model=p_model_glm`; extended variants use `oos_canonical_extended_*` and `eval_ext_*`).")
lines.append("  - Blind: `python3 research/freebuff_runs/blind_recompute.py --preds <canonical dump> --claimed <claims.json> --json`")
lines.append("  - Raw canonical prediction dumps were deleted after frozen_evaluator and blind_recompute per disk hygiene; their SHA-256 values are recorded in the four discard rows of `research/freebuff_runs/experiment_log.jsonl`.\n")
lines.append("**Guardrails:** research only; no orders/bets/APIs; no SQLite opened; no live model code edits; no git commit/push; "
             "real-vig consensus_main / real Kalshi asks only (no synthetic translated_main_fair); ET slate dates and full F3 coverage gate TRUE; "
             "maker adverse-selection sim not applicable (no maker-priced ROI/EDGE claim); compute offloaded to Agent37 Tier 2; new files only under `research/freebuff_runs/`; prior reports untouched.\n")

OUT_MD.write_text("\n".join(lines))
print("wrote", OUT_JSON, OUT_JSON.stat().st_size, "bytes")
print("wrote", OUT_MD, OUT_MD.stat().st_size, "bytes")
print("wrote", OUT_LEDGER, OUT_LEDGER.stat().st_size, "bytes")
