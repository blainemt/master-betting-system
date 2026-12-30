#!/usr/bin/env python3
"""Build the FBQ-FS-20261229-1749-0127 report (MD + compact JSON), ledger CSV and variant summary."""
import json, os, re
import numpy as np, pandas as pd

HERE = "/workspace/master-betting/research/freebuff_runs"
SID = "FBQ-FS-20261229-1749-0127"
WORK = os.path.join(HERE, "fbq_fs_20261229_1749_0127_work")
INP = os.path.join(WORK, "inputs")
OUT = os.path.join(WORK, "out")
EV = os.path.join(WORK, "evals")

R = json.load(open(os.path.join(OUT, "results.json")))
led = pd.read_csv(os.path.join(OUT, "multiple_testing_ledger.csv"))
maker = json.load(open(os.path.join(OUT, "maker_sim.json")))
ev = json.load(open(os.path.join(EV, "eval_f3_primary.json")))["metrics"]
blind = json.load(open(os.path.join(EV, "blind_result.json")))
psha = json.load(open(os.path.join(EV, "preds_sha256.json")))
coverage = json.load(open(os.path.join(INP, "coverage_audit.json")))


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


# ---------------- candidate diagnostics (all positive OOS tradable BH rejects) ----------------
f3p = pd.read_parquet(os.path.join(INP, "f3_pts_panel.parquet"))
f3p = f3p[f3p["actual_pts"].notna() & f3p["valid_ask"].astype(bool)].copy()
f3p["date_et"] = f3p["date_et"].astype(str)
f3p["split"] = np.where(f3p["date_et"] <= "2026-12-12", "fit",
                        np.where(f3p["date_et"] >= "2026-12-13", "oos", "other"))
f3p["coach_agg_diff"] = f3p["own_coach_agg"].astype(float) - f3p["opp_coach_agg"].astype(float)

trad = led[led.tradable & led.p.notna()]
pos_sig = trad[(trad.split == "oos") & trad.bh_reject_tradable_05 & (trad.value > 0)].sort_values("p")
neg_sig_n = int(len(trad[(trad.split == "oos") & trad.bh_reject_tradable_05 & (trad.value < 0)]))

candidates = []
for _, row in pos_sig.iterrows():
    var = str(row.variant)
    fit_var = var[:-4] + "_fit" if var.endswith("_oos") else None
    fit_row = led[(led.family == row.family) & (led.variant == fit_var)]
    fit_roi = float(fit_row.iloc[0].value) if len(fit_row) else None
    fit_p = float(fit_row.iloc[0].p) if len(fit_row) and pd.notna(fit_row.iloc[0].p) else None
    feat = None
    rule = None
    m = re.match(r"^(?P<feat>.+?)_(?P<rule>line05_yes_high|line05_yes_low|line05_no_low|line05_no_high|all_no_low)_(?P<sp>fit|oos)$", var)
    if m:
        feat, rule = m.group("feat"), m.group("rule")
    qlo = qhi = None
    if len(fit_row) and isinstance(fit_row.iloc[0].notes, str):
        mm = re.search(r"q25=([-0-9.eE]+),q75=([-0-9.eE]+)", fit_row.iloc[0].notes)
        if mm:
            qlo, qhi = float(mm.group(1)), float(mm.group(2))
    oos_n_games = oos_n_dates = None
    if feat in f3p.columns:
        d = f3p.copy()
        side = "yes" if "yes" in (rule or "") else "no"
        if rule and "line05" in rule:
            d = d[d["line"] == 0.5]
        d = d[d["side"] == side]
        q_lo = float(np.quantile(f3p.loc[f3p.split == "fit", feat], 0.25))
        q_hi = float(np.quantile(f3p.loc[f3p.split == "fit", feat], 0.75))
        if rule and rule.endswith("_high"):
            d = d[d[feat] >= q_hi]
        elif rule and ("low" in rule):
            d = d[d[feat] <= q_lo]
        d = d[d["split"] == "oos"]
        oos_n_games = int(d["gid"].nunique())
        oos_n_dates = int(d["date_et"].nunique())
    inc_row = led[led.variant.str.contains(f"logit_inc_{feat}_delta_brier_oos", na=False)] if feat else led.iloc[0:0]
    hist_row = led.iloc[0:0]
    if feat:
        hist_all = led[(led.family == "hist_player_points") & (led.variant.str.contains(f"^{re.escape(feat)}_", regex=True, na=False)) & (led.variant.str.endswith("_oos"))]
        if rule and "no_low" in rule:
            hist_row = hist_all[hist_all.variant.str.contains("under_low")]
        elif rule and "no_high" in rule:
            hist_row = hist_all[hist_all.variant.str.contains("under_high")]
        else:
            hist_row = hist_all
    inc_info = None
    if len(inc_row):
        ir = inc_row.iloc[0]
        inc_info = {"delta_brier_oos": float(ir.value), "p": float(ir.p) if pd.notna(ir.p) else None,
                    "notes": str(ir.notes)}
    cand = {
        "variant": var, "family": str(row.family),
        "oos_n": int(row.n), "oos_value": float(row.value),
        "oos_roi_taker_fee": float(row.value), "oos_p": float(row.p),
        "oos_q_bh": float(row.q_bh), "oos_q_bh_family": float(row.q_bh_family),
        "oos_q_bh_tradable_subset": float(row.q_bh_tradable_subset),
        "oos_games": oos_n_games, "oos_dates": oos_n_dates,
        "fit_n": int(fit_row.iloc[0].n) if len(fit_row) else None,
        "fit_roi_taker_fee": fit_roi, "fit_p": fit_p,
        "logit_incremental": inc_info,
        "historical_analog_oos": ({"variant": str(hist_row.iloc[0].variant), "n": int(hist_row.iloc[0].n),
                                   "value": float(hist_row.iloc[0].value),
                                   "p": float(hist_row.iloc[0].p) if pd.notna(hist_row.iloc[0].p) else None}
                                  if len(hist_row) else None),
        "notes": str(row.notes),
    }
    # stability assessment
    unstable = False
    reasons = []
    if fit_roi is not None and fit_roi <= 0:
        unstable = True
        reasons.append(f"fit-period ROI is negative ({100*fit_roi:.2f}%)")
    if cand["historical_analog_oos"] and cand["historical_analog_oos"]["value"] <= 0:
        unstable = True
        reasons.append(f"historical analog OOS is negative ({100*cand['historical_analog_oos']['value']:.2f}%)")
    if inc_info and inc_info["delta_brier_oos"] is not None and inc_info["delta_brier_oos"] <= 0:
        unstable = True
        reasons.append(f"OOS logit incremental Brier gain is non-positive ({inc_info['delta_brier_oos']:.6f})")
    if oos_n_dates is not None and oos_n_dates <= 7:
        reasons.append(f"only {oos_n_dates} OOS dates / {oos_n_games} games")
    cand["robust"] = (not unstable) and (oos_n_dates is not None and oos_n_dates >= 10)
    cand["why_not_edge"] = ("; ".join(reasons) if reasons else "fails robustness checks") + \
        f"; one of {int(len(pos_sig))} positive OOS BH rejections among {int(len(trad[(trad.split=='oos')]))} tradable OOS tests."
    candidates.append(cand)

cand_diag = candidates[0] if candidates else {}

# Feature incremental summary
feat_inc = {}
for sec in ["hist_team_totals", "hist_player_points", "kalshi_f3_totals", "kalshi_f3_pts"]:
    feat_inc[sec] = {}
    for feat, v in R[sec]["features"].items():
        inc = v.get("logit_inc") or {}
        feat_inc[sec][feat] = {
            "delta_brier_oos": inc.get("delta_brier_oos"),
            "p_boot_oos": (inc.get("delta_brier_oos_boot") or {}).get("p"),
            "p_wald_fit": inc.get("p_wald_fit"),
            "coef_feat_std": inc.get("coef_feat_std"),
            "n_fit": inc.get("n_fit"), "n_oos": inc.get("n_oos"),
        }

# Positive OOS rules top 30
pos_oos = trad[(trad.split == "oos") & (trad.value > 0) & trad.p.notna()].sort_values("p")
pos_oos_rows = []
for _, r in pos_oos.head(30).iterrows():
    pos_oos_rows.append({
        "family": r.family, "variant": r.variant, "metric": r.metric, "n": int(r.n),
        "value": float(r.value), "p": float(r.p), "q_bh": float(r.q_bh),
        "q_bh_family": float(r.q_bh_family), "q_bh_tradable_subset": float(r.q_bh_tradable_subset),
        "tradable": bool(r.tradable), "bh_reject_tradable_05": bool(r.bh_reject_tradable_05),
        "notes": r.notes,
    })

# Calibration table
cal = {}
for sec in ["hist_team_totals", "hist_player_points", "kalshi_f3_totals", "kalshi_f3_pts"]:
    b = R[sec]["baseline"]
    for sp in ["fit", "oos", "full"]:
        c = b.get(f"calibration_{sp}") or b.get(f"calibration_mid_{sp}")
        if c:
            cal.setdefault(sec, {})[sp] = c

# Near-miss compact
nm_out = {}
for sec in ["hist_team_totals", "hist_player_points", "kalshi_f3_totals", "kalshi_f3_pts"]:
    nm = R[sec].get("near_miss", {})
    keep = {}
    for k, v in nm.items():
        if isinstance(v, dict) and "n" in v:
            keep[k] = {kk: v.get(kk) for kk in ["n", "hit", "roi", "p", "ci", "mean_dec", "mean_ask", "mean_cost", "n_clusters"] if kk in v}
        else:
            keep[k] = v
    nm_out[sec] = keep

nm_trigger = {}
for k, v in R.get("near_miss_trigger", {}).items():
    nm_trigger[k] = {sp: {
        "hi_n": vv["hi_n"], "lo_n": vv["lo_n"], "hi_share": vv["hi_share"],
        "lo_share": vv["lo_share"], "diff": vv["diff"]["point"], "ci": vv["diff"]["ci"],
        "p": vv["diff"]["p"], "n_clusters": vv["diff"].get("n_clusters"),
    } for sp, vv in v.items()}

mt = {k: v for k, v in R["multiple_testing"].items() if k != "top_bh_rejects"}
mt["family_row_counts"] = {str(k): int(v) for k, v in led.groupby("family").size().items()}
mt["bh_rejects_global_q05"] = int(led["bh_reject_05"].sum())
mt["bh_rejects_family_q05"] = int(led["bh_reject_family_05"].sum())
mt["bh_rejects_tradable_q05"] = int(led["bh_reject_tradable_05"].sum())
mt["tradable_significant_positive_oos"] = int(len(pos_sig))
mt["tradable_significant_negative_oos"] = neg_sig_n

frozen = {
    "variant_id": "FBQFS1749_F3_TOTALS_COACH_RATE_SUM",
    "preds_sha256": psha["sha256"],
    "raw_preds_deleted": True,
    "rows": int(psha["rows"]), "games": int(psha["games"]), "dates": int(psha["dates"]),
    "oos_window": psha["oos"], "fit_window": psha["fit"],
    "metrics": {k: ev.get(k) for k in ["n", "hit_rate", "brier_model", "brier_market",
                                       "brier_skill_vs_market", "log_loss", "ece_10bin",
                                       "roi_pre_fee", "roi_post_fee", "fees_total_usd"]},
    "blind": {k: blind.get(k) for k in ["result", "reproduction_ok", "promotion_edge",
                                        "brier_skill_vs_market", "preds_sha256", "tol", "split"]},
}

report = {
    "study_id": SID,
    "topic": "NHL empty-net / goalie-pull timing: team totals, player points, near-miss lines and inverse side",
    "created_utc": "2026-12-29",
    "research_only": True,
    "verdict": "NO EDGE",
    "auto_rule_verdict": R["verdict"],
    "verdict_detail": (
        f"Research verdict: NO EDGE (not deployable). {mt['n_pvalue_tests']} p-value tests across {len(led)} ledger rows; "
        f"{len(pos_sig)} of {mt['tradable_pvalue_tests']} tradable tests are positive OOS BH rejects. "
        "Both positive rules are unstable (negative fit-period ROI and/or negative OOS logit incremental Brier gain), "
        "and the coach-pull timing features do not improve OOS calibration over market prices."
    ),
    "candidate_diagnostics": candidates,
    "candidate_diagnostic": cand_diag,
    "guards": {
        "synthetic_ask_used": False,
        "translated_main_fair_used": False,
        "fs_parlay_legs_used": False,
        "sqlite_opened": False,
        "live_model_edited": False,
        "bet_or_trading_api_called": False,
        "et_slate_dates_only": True,
        "f3_full_coverage_gate": bool(coverage.get("full_f3_coverage_gate")),
        "maker_claim_allowed": bool(maker.get("maker_claim_allowed")),
        "raw_prediction_dumps_deleted": True,
    },
    "audits": R["audits"],
    "calibration": cal,
    "feature_logit_incremental": feat_inc,
    "combined_hist_player_points_logit": R["hist_player_points"].get("combined_logit"),
    "positive_oos_rules_top30": pos_oos_rows,
    "near_miss_inverse": nm_out,
    "near_miss_trigger": nm_trigger,
    "mechanism": R.get("mechanism", {}),
    "multiple_testing": mt,
    "frozen_evaluator": frozen,
    "maker_diagnostic": maker,
    "artifacts": {
        "report_md": f"{SID}_empty_net_and_goalie_pull_timing.md",
        "report_json": f"{SID}_empty_net_and_goalie_pull_timing.json",
        "ledger_csv": f"{SID}_multiple_testing_ledger.csv",
        "variant_summary_csv": f"{SID}_variant_summary.csv",
        "compute_script": "fbq_fs_20261229_1749_0127_compute.py",
        "maker_check_script": "fbq_fs_20261229_1749_0127_maker_check.py",
        "primary_preds_script": "fbq_fs_20261229_1749_0127_primary_preds.py",
        "build_report_script": "fbq_fs_20261229_1749_0127_build_report.py",
        "eval_f3_primary": "fbq_fs_20261229_1749_0127_work/evals/eval_f3_primary.json",
        "blind_result": "fbq_fs_20261229_1749_0127_work/evals/blind_result.json",
        "preds_sha256": "fbq_fs_20261229_1749_0127_work/evals/preds_sha256.json",
    },
}

out_json = os.path.join(HERE, f"{SID}_empty_net_and_goalie_pull_timing.json")
with open(out_json, "w") as fh:
    json.dump(clean(report), fh, indent=2, default=str)

out_led = os.path.join(HERE, f"{SID}_multiple_testing_ledger.csv")
led.to_csv(out_led, index=False)
vs = led.copy()
vs["is_oos"] = vs["split"].astype(str).str.lower().eq("oos")
vs["is_positive"] = vs["value"] > 0
vs["significant_bh_tradable"] = vs["bh_reject_tradable_05"].astype(bool)
vs = vs[["family", "variant", "metric", "split", "n", "value", "p", "q_bh", "q_bh_family",
         "q_bh_tradable_subset", "tradable", "bh_reject_05", "bh_reject_family_05",
         "bh_reject_tradable_05", "is_oos", "is_positive", "significant_bh_tradable", "notes"]]
vs.to_csv(os.path.join(HERE, f"{SID}_variant_summary.csv"), index=False)

# ---------------- markdown ----------------
def fmt(x, nd=4):
    if x is None: return "NA"
    if isinstance(x, (bool, np.bool_)): return str(bool(x))
    try:
        v = float(x)
        if not np.isfinite(v): return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)

def pct(x, nd=2):
    if x is None: return "NA"
    return f"{100*float(x):.{nd}f}%"

def roi_cell(v):
    if not isinstance(v, dict): return "NA"
    ci = v.get("ci") or [None, None]
    return f"n={v.get('n')}, ROI={pct(v.get('roi'))}, CI=[{pct(ci[0])}, {pct(ci[1])}], p={fmt(v.get('p'),3)}"

L = []
L.append(f"# {SID}: NHL empty-net / goalie-pull timing, near-miss lines and inverse side")
L.append("")
L.append("**Research verdict: NO EDGE (not deployable).** Research-only study; no bets, no trading APIs, no live-model edits, no SQLite opened.")
L.append("")
L.append(f"- Data cutoff: **<= 2026-12-26** (all inputs asserted). Historical fit <= 2025-06-30, historical OOS >= 2025-10-01; Kalshi F3 fit <= 2026-12-12, OOS >= 2026-12-13.")
L.append(f"- Mechanical compute rule verdict: **{R['verdict']}** ({len(pos_sig)} rules pass the mechanical positive-OOS BH gate; see candidate scrutiny below; the research verdict is NO EDGE because they fail fit consistency and robustness).")
L.append(f"- Every tested variant is counted in the ledger ({len(led)} rows, {mt['n_pvalue_tests']} p-value tests).")
L.append("")
L.append("## 1. Data and coverage")
L.append("")
a = R["audits"]
L.append("| Panel | Rows | Games | Dates | Range | Splits / notes |")
L.append("|---|---:|---:|---:|---|---|")
p = a["panels"]
L.append(f"| Historical team totals (real vig) | {p['hist_team_totals']['n']} | {p['hist_team_totals']['games']} | {p['hist_team_totals']['dates']} | {p['hist_team_totals']['date_min']}..{p['hist_team_totals']['date_max']} | fit={p['hist_team_totals']['splits'].get('fit')}, oos={p['hist_team_totals']['splits'].get('oos')}, push={p['hist_team_totals']['push']} |")
L.append(f"| Historical player points (sportsbook consensus, real vig) | {p['hist_player_points']['n']} | {p['hist_player_points']['games']} | {p['hist_player_points']['dates']} | {p['hist_player_points']['date_min']}..{p['hist_player_points']['date_max']} | fit={p['hist_player_points']['splits'].get('fit')}, oos={p['hist_player_points']['splits'].get('oos')}, mean vig={pct(p['hist_player_points']['vig_mean'])} |")
L.append(f"| Kalshi F3 KXNHLTOTAL real ask/mid | {p['f3_totals']['tickers']} tickers | {p['f3_totals']['games']} | {p['f3_totals']['dates']} | {p['f3_totals']['date_min']}..{p['f3_totals']['date_max']} | outcome mismatch={p['f3_totals']['outcome_mismatch_vs_box']}, date_et mismatch={p['f3_totals']['date_et_mismatch']} |")
L.append(f"| Kalshi F3 KXNHLPTS real ask (side-level) | {p['f3_pts']['valid_rows']} valid / {p['f3_pts']['rows']} rows | {p['f3_pts']['games']} | {p['f3_pts']['dates']} | {p['f3_pts']['date_min']}..{p['f3_pts']['date_max']} | tickers={p['f3_pts']['tickers']}, actual missing games={p['f3_pts']['actual_missing_games']} |")
L.append(f"| PBP team-games | {p['pbp']['team_games']} | {p['pbp']['games']} | - | {p['pbp']['date_min']}..{p['pbp']['date_max']} | pull rate={pct(p['pbp']['pull_rate'])}, mean first pull remaining (pulled)={fmt(p['pbp']['mean_first_pull_rem_pulled'],1)}s |")
L.append(f"| Player-games joined | {p['player_games']['rows']} | {p['player_games']['games']} | {p['player_games']['dates']} | - | PBP matched games={p['player_games']['pbp_matched_games']} |")
L.append("")
L.append(f"- F3 coverage gate: **{coverage.get('full_f3_coverage_gate')}**; quote_time_log <= 2026-12-26: {coverage.get('quote_time_log_le_2026_12_26', {})}.")
L.append(f"- ET slate-date joins; no UTC `[:10]` slicing for slate dates.")
L.append("")
L.append("## 2. Leakage and validation checks")
L.append("")
lc = a["leakage_checks"]
L.append(f"- All input panels date max <= 2026-12-26: **{lc['all_inputs_date_max_le_cutoff']}**.")
L.append(f"- Strict-prior coach check on first-date rows: coach_n_prior==0 on {lc['strict_prior_coach_first_date_n_zero']} of {lc['strict_prior_coach_first_date_rows']} rows (first-date rows stay zero if no prior history exists).")
L.append(f"- Same-game `pull_secs` correlation with same-game pull time: r={fmt(lc['pull_secs_corr_same_game_pull_time'])}; with prior team pull time: r={fmt(lc['pull_secs_corr_prior_team_pull_time'])}.")
L.append(f"- F3 player-points grade agreement vs existing settled: **{pct(lc['f3_pts_grade_agree_vs_existing_settled'])}** (n={lc['f3_pts_grade_agree_n']}; excluded games {lc['f3_pts_grade_excluded_games']}).")
L.append(f"- Max absolute pregame feature-vs-outcome correlation in Kalshi totals: {fmt(lc['max_feature_outcome_corr_kalshi_totals'],5)}.")
L.append(f"- Synthetic ask used: **{lc['synthetic_ask_used']}**; SQLite opened: **{lc['sqlite_opened']}**; live model edited: **{lc['live_model_code_edited']}**; bet/trading API called: **{lc['bet_or_trading_api_called']}**.")
L.append("")
L.append("## 3. Market calibration (baseline real-vig / mid probabilities)")
L.append("")
L.append("| Family | Split | n | Brier | Logloss | ECE(10) | Bias (hit - mean_p) | Cal slope | Cal intercept |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
for sec in ["hist_team_totals", "hist_player_points", "kalshi_f3_totals", "kalshi_f3_pts"]:
    for sp in ["fit", "oos", "full"]:
        c = cal.get(sec, {}).get(sp)
        if c:
            L.append(f"| {sec} | {sp} | {c['n']} | {fmt(c['brier'])} | {fmt(c['logloss'])} | {fmt(c['ece'])} | {fmt(c['bias'])} | {fmt(c.get('cal_slope'),3)} | {fmt(c.get('cal_intercept'),3)} |")
L.append("")
L.append("## 4. Out-of-sample trading results (real prices, taker fee where applicable)")
L.append("")
L.append("### 4.1 Baseline over/under or yes/no")
L.append("| Family | OOS side | Result |")
L.append("|---|---|---|")
for sec, b in [("hist_team_totals", R["hist_team_totals"]["baseline"]),
               ("hist_player_points", R["hist_player_points"]["baseline"]),
               ("kalshi_f3_totals", R["kalshi_f3_totals"]["baseline"]),
               ("kalshi_f3_pts", R["kalshi_f3_pts"]["baseline"])]:
    for side in (["over", "under"] if "hist" in sec else ["yes", "no"]):
        v = b.get(f"{side}_oos")
        if isinstance(v, dict) and "n" in v:
            L.append(f"| {sec} | {side} | n={v.get('n')}, ROI={pct(v.get('roi'))}, CI=[{pct((v.get('ci') or [None,None])[0])}, {pct((v.get('ci') or [None,None])[1])}], p={fmt(v.get('p'),3)} |")
for side in ["over", "under"]:
    v = R["hist_player_points"]["baseline"].get(f"line05_{side}_oos")
    if isinstance(v, dict):
        L.append(f"| hist_player_points (line 0.5) | {side} | n={v.get('n')}, ROI={pct(v.get('roi'))}, CI=[{pct((v.get('ci') or [None,None])[0])}, {pct((v.get('ci') or [None,None])[1])}], p={fmt(v.get('p'),3)} |")
L.append("")
L.append("### 4.2 Coach / team pull-timing feature logit incremental (fit -> OOS)")
L.append("| Family | Feature | Fit n / OOS n | Coef (std) | Ward p (fit) | OOS delta Brier | OOS boot p |")
L.append("|---|---|---|---:|---:|---:|---:|")
for sec, d in feat_inc.items():
    for feat, v in d.items():
        L.append(f"| {sec} | {feat} | {v['n_fit']} / {v['n_oos']} | {fmt(v['coef_feat_std'])} | {fmt(v['p_wald_fit'],4)} | {fmt(v['delta_brier_oos'],6)} | {fmt(v['p_boot_oos'],4)} |")
L.append("")
cl = R["hist_player_points"].get("combined_logit", {})
if cl:
    L.append(f"- Historical player-points combined logit (own/opp coach agg + own pull time + usage controls): delta Brier OOS = {fmt(cl.get('delta_brier_oos'),6)} (boot p={fmt((cl.get('delta_brier_oos_boot') or {}).get('p'),4)}); coach 2-df Wald p={fmt(cl.get('p_wald_coach_2df'),4)}.")
L.append("")
L.append("### 4.3 Positive OOS rules (top 30 by p; complete ledger in CSV)")
L.append("| Family | Variant | Metric | n | Value | p | q BH | q BH family | q BH tradable | Tradable |")
L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---|")
for row in pos_oos_rows:
    L.append(f"| {row['family']} | {row['variant']} | {row['metric']} | {row['n']} | {fmt(row['value'])} | {fmt(row['p'],4)} | {fmt(row['q_bh'],4)} | {fmt(row['q_bh_family'],4)} | {fmt(row['q_bh_tradable_subset'],4)} | {row['tradable']} |")
L.append("")
L.append("## 5. Near-miss lines and inverse side")
L.append("")
L.append("Outcome-defined near-miss/inverse rows are selected on realized outcomes and are **descriptive only** (not tradable); pregame near-line, near-coinflip and prior-game near-miss rules are the tradable checks.")
L.append("")
for sec in ["hist_team_totals", "hist_player_points", "kalshi_f3_totals", "kalshi_f3_pts"]:
    L.append(f"### {sec}")
    for k, v in nm_out[sec].items():
        if isinstance(v, dict) and "n" in v and "roi" in v:
            L.append(f"- {k}: {roi_cell(v)}")
        elif isinstance(v, dict) and "n" in v:
            L.append(f"- {k}: n={v.get('n')}, hit={fmt(v.get('hit'))}, roi={fmt(v.get('roi'))}, p={fmt(v.get('p'),4)}")
        else:
            L.append(f"- {k}: {v}")
    L.append("")
L.append("### Near-miss occurrence by coach-pull timing (hi vs lo quartile, outcome-defined near-miss |actual-line|==0.5)")
L.append("")
L.append("| Family / feature | Split | hi share (n) | lo share (n) | Diff (hi-lo) | 95% CI | p |")
L.append("|---|---|---:|---:|---:|---|---:|---|")
for k, v in nm_trigger.items():
    for sp, x in v.items():
        L.append(f"| {k} | {sp} | {pct(x['hi_share'])} ({x['hi_n']}) | {pct(x['lo_share'])} ({x['lo_n']}) | {fmt(x['diff'])} | [{fmt(x['ci'][0])}, {fmt(x['ci'][1])}] | {fmt(x['p'],4)} |")
L.append("")
L.append("## 6. Mechanism (descriptive same-game PBP and pregame correlations)")
L.append("")
m = R.get("mechanism", {})
L.append("### Same-game / pregame team-level correlations")
L.append("| Pair | n | Pearson r | p |")
L.append("|---|---:|---:|---:|")
for k, v in (m.get("correlations") or {}).items():
    L.append(f"| {k} | {v.get('n')} | {fmt(v.get('r'))} | {fmt(v.get('p'),4)} |")
L.append("")
L.append("### Player-level correlations")
L.append("| Pair | n | Pearson r | p |")
L.append("|---|---:|---:|---:|")
for k, v in (m.get("player_level") or {}).items():
    L.append(f"| {k} | {v.get('n')} | {fmt(v.get('r'))} | {fmt(v.get('p'),4)} |")
L.append("")
L.append("Same-game pull timing is tied to empty-net and score state (lookahead mechanism). Pregame coach/team priors correlate only weakly with realized pull timing and totals.")
L.append("")
L.append("## 7. Multiple-testing ledger and candidate scrutiny")
L.append("")
L.append(f"- Ledger rows: {len(led)}; p-value tests: {mt['n_pvalue_tests']}; global BH rejects q<0.05: {mt['bh_rejects_global_q05']}; family BH rejects: {mt['bh_rejects_family_q05']}; tradable rows: {mt['tradable_rows']}; tradable BH rejects: {mt['bh_rejects_tradable_q05']}.")
L.append(f"- Tradable significant OOS: {len(pos_sig)} positive and {neg_sig_n} negative.")
L.append(f"- Family row counts: {mt['family_row_counts']}")
L.append("")
for c in candidates:
    L.append(f"**Candidate:** `{c['variant']}`: OOS n={c['oos_n']}, ROI after taker fee={pct(c['oos_value'])}, p={fmt(c['oos_p'],4)}, global q={fmt(c['oos_q_bh'],4)}, family q={fmt(c['oos_q_bh_family'],4)}, tradable q={fmt(c['oos_q_bh_tradable_subset'],4)}; fit ROI={pct(c['fit_roi_taker_fee'])} (p={fmt(c['fit_p'],4)}); OOS games/dates={c['oos_games']}/{c['oos_dates']}; logit incremental={json.dumps(c['logit_incremental'])}. Classified unstable/noise: {c['why_not_edge']}")
    L.append("")
L.append("## 8. Frozen evaluator and blind recompute (primary F3 totals variant)")
L.append("")
L.append(f"- Variant: `{frozen['variant_id']}` (F3 KXNHLTOTAL OOS, logistic incremental `coach_rate_sum`, fit <= 2026-12-12, OOS >= 2026-12-13).")
L.append(f"- Rows={frozen['rows']}, games={frozen['games']}, dates={frozen['dates']}; raw prediction dump deleted after eval; sha256 `{frozen['preds_sha256']}` stored in `preds_sha256.json`.")
L.append(f"- Frozen evaluator: Brier model={fmt(ev.get('brier_model'))}, Brier market={fmt(ev.get('brier_market'))}, Brier skill vs market={fmt(ev.get('brier_skill_vs_market'))}, logloss={fmt(ev.get('log_loss'))}, ECE={fmt(ev.get('ece_10bin'))}, ROI post-fee (all rows)= {pct(ev.get('roi_post_fee'))}.")
L.append(f"- Blind recompute result: **{blind.get('result')}**, reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, split={(blind.get('split') or {}).get('status')}.")
L.append("")
L.append("## 9. Maker adverse-selection guardrail")
L.append("")
L.append(f"- Simulator `fbq732_work/maker_fill_simulator.py` run on `fbq404_work/shadow_sim.parquet`: total {maker['n_rows_total']} rows, NHL {maker['n_rows_nhl']} rows (all KXNHLPTS), overlap with target KXNHLTOTAL panel = {maker['overlap_rows_nhl_total_panel']}.")
L.append(f"- **maker_claim_allowed = {maker['maker_claim_allowed']}**. No maker ROI/EDGE claim is made; KXNHLTOTAL has zero shadow_sim rows. KXNHLPTS fill diagnostic: fill_rate={pct(maker.get('nhl_pts_fill_diagnostic_bid',{}).get('fill_rate'))}, y_fill={pct(maker.get('nhl_pts_fill_diagnostic_bid',{}).get('y_fill'))}, adverse_vs_all={pct(maker.get('nhl_pts_fill_diagnostic_bid',{}).get('adverse_vs_all'))}.")
L.append("")
L.append("## 10. Artifacts and reproduction")
L.append("")
L.append(f"- Report MD: `{report['artifacts']['report_md']}`; JSON: `{report['artifacts']['report_json']}`")
L.append(f"- Ledger CSV: `{report['artifacts']['ledger_csv']}`; variant summary: `{report['artifacts']['variant_summary_csv']}`")
L.append(f"- Compute: `python3 research/freebuff_runs/{report['artifacts']['compute_script']}`")
L.append(f"- Maker check: `python3 research/freebuff_runs/{report['artifacts']['maker_check_script']}`")
L.append(f"- Primary frozen eval output: `fbq_fs_20261229_1749_0127_work/evals/eval_f3_primary.json`; blind: `fbq_fs_20261229_1749_0127_work/evals/blind_result.json`.")
L.append(f"- Intermediate raw prediction CSV deleted per disk hygiene; inputs retained only in work/inputs; no shared input files deleted.")
L.append("")
L.append("## 11. Limitations")
L.append("")
L.append("- The Kalshi F3 panel has only 17 dates (fit 10 dates, OOS 7 dates), so cluster bootstrap p-values are coarse and multiple-testing significance is fragile.")
L.append("- Historical player-points panel ends 2026-10-20; Kalshi F3 player-points OOS uses Dec 2026 only.")
L.append("- Same-game pull variables are descriptive lookahead; only pregame coach/team priors are used for trading tests.")
L.append("- No edge was found that survives fit/OOS consistency, historical analogs, calibration checks and the multiple-testing ledger.")

out_md = os.path.join(HERE, f"{SID}_empty_net_and_goalie_pull_timing.md")
with open(out_md, "w") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote", out_md, os.path.getsize(out_md))
print("wrote", out_json, os.path.getsize(out_json))
print("wrote", out_led, os.path.getsize(out_led))
print("wrote", os.path.join(HERE, f"{SID}_variant_summary.csv"))
print("verdict", report["verdict"], "auto", report["auto_rule_verdict"], "ledger", len(led))
print("candidates", len(candidates))
print(json.dumps(candidates, indent=2, default=str))
