#!/usr/bin/env python3
"""Build final compact JSON, CSV copies, and markdown report for FBQ-FS-20261229-1735-0122."""
import json, math, os, shutil
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
FR = os.path.join(ROOT, "research", "freebuff_runs")
W = os.path.join(FR, "fbq_fs_20261229_1735_0122_work")
STUDY = "FBQ-FS-20261229-1735-0122"
BASE = f"{STUDY}_goalie_fatigue_b2b_unders"
ET = ZoneInfo("America/New_York")

r = json.load(open(os.path.join(W, "results.json")))
led = pd.read_csv(os.path.join(W, "ledger.csv"))
vs = pd.read_csv(os.path.join(W, "variant_summary.csv"))
ev = json.load(open(os.path.join(W, "evals", "eval_f3_primary.json")))["metrics"]
blind = json.load(open(os.path.join(W, "evals", "blind_result.json")))
leak = json.load(open(os.path.join(W, "leakage_check.json")))
maker = json.load(open(os.path.join(W, "maker_sim.json")))
cov = json.load(open(os.path.join(W, "coverage_audit.json")))
prereg = json.load(open(os.path.join(W, "preregistration.json")))
sha = open(os.path.join(W, "preds_sha256.txt")).read().strip().split()[0]
pv = r["primary_variant"]
P = r["f3_results"]["variants"][pv]


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def num(x, nd=3, plus=False):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v:+.{nd}f}" if plus else f"{v:.{nd}f}"
    except Exception:
        return "NA"


def pct(x, nd=2):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v*100:+.{nd}f}%"
    except Exception:
        return "NA"


def ci(c, nd=3):
    if not c or c[0] is None or c[1] is None:
        return "[NA, NA]"
    return f"[{num(c[0], nd)}, {num(c[1], nd)}]"


def pv_(x):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v:.4f}"
    except Exception:
        return "NA"


def getv(fold, vid):
    if fold == "F3":
        return r["f3_results"]["variants"][vid]
    return r["hist_results"]["folds"][fold]["variants"][vid]


# ---------------- final JSON
final = clean(dict(r))
final["study"] = STUDY
final["finalized"] = datetime.now(ET).isoformat(timespec="seconds")
final["preregistration"] = prereg
final["frozen_evaluator"] = {
    "preds_rows": int(ev["n"]),
    "variant": f"FBQGFATU_F3_{pv}",
    "n_dates": 17,
    "preds_sha256": sha,
    "raw_preds_deleted": True,
    "metrics": {k: ev.get(k) for k in [
        "n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
        "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0", "brier_model",
        "brier_market", "brier_skill_vs_market", "log_loss", "ece_10bin",
        "avg_clv", "label_sanity"]},
    "eval_json": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/evals/eval_f3_primary.json",
}
final["blind_recompute"] = {
    "result": blind.get("result"),
    "reproduction_ok": blind.get("reproduction_ok"),
    "promotion_edge": blind.get("promotion_edge"),
    "tol": blind.get("tol"),
    "n_recomputed": blind.get("n_recomputed"),
    "split": blind.get("split"),
    "preds_sha256": sha,
    "comparisons": [{k: c.get(k) for k in ["claim_path", "metric", "claimed", "recomputed", "diff", "status"]}
                    for c in blind.get("comparisons", [])],
    "blind_result_json": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/evals/blind_result.json",
}
final["leakage_checks"] = leak
P_roi_all = P["roi"].get("all_over", {})
P_trig = P.get("trigger_games")
P_dates = P_roi_all.get("n_dates")
F1t = getv("F1", pv).get("trigger_test_games", getv("F1", pv).get("trigger_games"))
F2t = getv("F2", pv).get("trigger_test_games", getv("F2", pv).get("trigger_games"))
F1_roi = getv("F1", pv)["roi"].get("all_over", {}).get("n_games")
F2_roi = getv("F2", pv)["roi"].get("all_over", {}).get("n_games")
final["limitations"] = [
    "Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus are available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).",
    f"F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; primary {pv} trigger spans {P_trig} games / {P_dates} ET dates (F1 {F1t} games, F2 {F2t} games; F3 below the 15-date floor for a certified trigger edge).",
    "Real saves-prop lines/prices exist only on the Dabble board (Nov 10-14 2026 ET, 5 ET dates, 60 matched starter props, 35 games); quote_time_log has no saves series. Therefore saves-prop OOS ROI is diagnostic only and cannot be certified (5 dates < 15-date gate).",
    "The large-sample saves outcome panel (6,470 starter appearances, 3,235 games) has no market line/price, so the backup/b2b 'more saves' effect is outcome-only and cannot be converted to a priced under/over ROI on its own. Global BH q<=0.05 occurs only in SAVES_OUTCOME outcome-only cells.",
    "Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit rates by trigger group are informative.",
    "Historical 2024-25/2025-26 real alt odds came from fbq797_nhl_alts_raw.parquet (4-7 books; latest pre-tip snapshot per book, best price across books, half-integer lines only); 2023-24 has no alt odds so F1 training uses B1 close-anchor residual distribution only.",
    "2023-24 goalie workload uses prior reconstruction and F1 training sees a somewhat wider high-shot tail (documented in prior studies; features are strictly prior-start verified).",
    "Confirmed pre-tip starter identity is sparse in the F3 panel (conf_ticker share 0.14); the confirmed pre-tip primary subset has n=9 side rows / 1 game and is not interpretable.",
    "shadow_sim.parquet contains zero KXNHLTOTAL rows; fill-conditional maker adverse selection cannot be evaluated for this target panel and no maker ROI/EDGE claim is made. Diagnostic on available KXNHLPTS shadow legs (6 dates) is not a maker claim.",
    f"Frozen evaluator Brier skill vs the Kalshi ask is {num(ev.get('brier_skill_vs_market'),6)} (negative/tiny); vs Kalshi mid F3 dBrier is {num(P['calibration_ticker'].get('dBrier'),6)} with 95% CI crossing 0 (p={pv_(P['calibration_ticker'].get('p_dBrier_gid'))}) and post-fee ROI is {pct(ev.get('roi_post_fee'))}, so this is not an economic edge.",
    "No SQLite/database was opened; no translated_main_fair rows used; no live model code edited; no bets or APIs; no git commit/push; data cutoff <= 2026-12-26 enforced on every panel.",
]
final["artifacts"] = {
    "report_md": f"research/freebuff_runs/{BASE}.md",
    "results_json": f"research/freebuff_runs/{BASE}.json",
    "ledger_csv": f"research/freebuff_runs/{BASE}_ledger.csv",
    "variant_summary_csv": f"research/freebuff_runs/{BASE}_variant_summary.csv",
    "work_dir": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/",
    "analysis_script": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/analysis_goalie_fatigue_b2b_unders_u.py",
    "leakage_check_py": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/leakage_check.py",
    "leakage_check_json": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/leakage_check.json",
    "coverage_audit_py": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/coverage_audit.py",
    "maker_sim_check_py": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/maker_sim_check.py",
    "evals_dir": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/evals/",
    "inputs_dir": "research/freebuff_runs/fbq_fs_20261229_1735_0122_work/inputs/",
}
with open(os.path.join(FR, BASE + ".json"), "w") as fh:
    json.dump(final, fh, indent=2, allow_nan=False, default=str)
shutil.copy2(os.path.join(W, "ledger.csv"), os.path.join(FR, BASE + "_ledger.csv"))
shutil.copy2(os.path.join(W, "variant_summary.csv"), os.path.join(FR, BASE + "_variant_summary.csv"))

# ---------------- markdown
VDESC = {v["id"]: v["description"] for v in r["variants"]}
VARIANT_IDS = [v["id"] for v in r["variants"]]
L = []
L.append(f"# {STUDY} — Goalie workload/congestion and back-to-back unders (NHL team totals + saves props) — new variants U1-U12")
L.append("")
L.append("**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**")
L.append(f"**Generated:** {final['finalized']}  |  **Seed:** {r['seed']}  |  **Bootstrap B:** {r['bootstrap_B']}  |  **Primary variant:** `{pv}`")
L.append("")
L.append("Scope: hypothesis family `goalie_fatigue_b2b_unders` (NHL only). Tests whether backup / back-to-back goalie spots and workload-congestion shift NHL team totals (real sportsbook alternate-total odds 2024-26 and Dec-2026 KXNHLTOTAL real Kalshi asks) and goalie saves props (real Dabble board lines Nov 2026 + large-sample saves outcome panel), including near-miss lines and the inverse UNDER side. This run adds 12 NEW preregistered workload/congestion variants (U1-U12) plus 2 prior anchors (V0, S1). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.")
L.append("")
L.append("## 1. Bottom line")
mt = r["multiple_testing"]
n_formal = int(mt["n_tests_formal"])
led_q = led[led["formal"].astype(bool) & (pd.to_numeric(led["q_bh_gid"], errors="coerce") <= 0.05)]
q_non_saves = int((led_q["family"] != "SAVES_OUTCOME").sum())
fam_q = int((pd.to_numeric(led["q_fam_bh_gid"], errors="coerce") <= 0.05).sum())
L.append(f"- **{int(mt['n_tests_total'])} ledger rows ({n_formal} formal)** from {len(VARIANT_IDS)} team-total variants (2 anchors + 12 new) and saves-prop diagnostics. Formal cells with q_bh_gid<=0.05: **{mt['n_q_bh_gid_le05']}** ({q_non_saves} outside `SAVES_OUTCOME`); q_bh_date<=0.05: **{mt['n_q_bh_date_le05']}**; Holm: **{mt['n_holm_gid_le05']}**; family-wise BH: **{fam_q}**. No ROI or calibration cell survives BH/Holm on both game and date clusters.")
L.append(f"- **Team totals: no shift beyond the pregame line.** Primary `{pv}` trigger games F1/F2/F3 = {F1t}/{F2t}/{P_trig} (F3 {P_dates} ET dates). Descriptive diff_total F1 {num(getv('F1',pv)['descriptive'].get('diff_total'),3,True)} (p={pv_(getv('F1',pv)['descriptive'].get('p_diff_total_gid'))}), F2 {num(getv('F2',pv)['descriptive'].get('diff_total'),3,True)} (p={pv_(getv('F2',pv)['descriptive'].get('p_diff_total_gid'))}), F3 {num(P['descriptive'].get('diff_total'),3,True)} (p={pv_(P['descriptive'].get('p_diff_total_gid'))}); diff_bias {num(getv('F1',pv)['descriptive'].get('diff_bias'),3,True)}/{num(getv('F2',pv)['descriptive'].get('diff_bias'),3,True)}/{num(P['descriptive'].get('diff_bias'),3,True)} (p={pv_(getv('F1',pv)['descriptive'].get('p_diff_bias_gid'))}/{pv_(getv('F2',pv)['descriptive'].get('p_diff_bias_gid'))}/{pv_(P['descriptive'].get('p_diff_bias_gid'))}). Under-rate differences {pct(getv('F1',pv)['descriptive'].get('diff_under_rate'))}/{pct(getv('F2',pv)['descriptive'].get('diff_under_rate'))}/{pct(P['descriptive'].get('diff_under_rate'))} (p={pv_(getv('F1',pv)['descriptive'].get('p_diff_under_rate_gid'))}/{pv_(getv('F2',pv)['descriptive'].get('p_diff_under_rate_gid'))}/{pv_(P['descriptive'].get('p_diff_under_rate_gid'))}). No significance in any fold.")
L.append(f"- **Calibration adds no robust OOS skill.** Primary coef_b F1/F2/F3 = {num(getv('F1',pv)['calibration_ticker'].get('coef_b'),4)}/{num(getv('F2',pv)['calibration_ticker'].get('coef_b'),4)}/{num(P['calibration_ticker'].get('coef_b'),4)}; dBrier {num(getv('F1',pv)['calibration_ticker'].get('dBrier'),6)}/{num(getv('F2',pv)['calibration_ticker'].get('dBrier'),6)}/{num(P['calibration_ticker'].get('dBrier'),6)} (p={pv_(getv('F1',pv)['calibration_ticker'].get('p_dBrier_gid'))}/{pv_(getv('F2',pv)['calibration_ticker'].get('p_dBrier_gid'))}/{pv_(P['calibration_ticker'].get('p_dBrier_gid'))}); no positive BH-significant dBrier/dLogLoss cell. Real sportsbook no-vig consensus / Kalshi mid tie or beat the model on Brier in every fold.")
L.append(f"- **Real-price ROI is negative or insignificant on both sides.** Primary F3 all-over {pct(P['roi'].get('all_over',{}).get('roi'))}, all-under {pct(P['roi'].get('all_under',{}).get('roi'))}, near-main over {pct(P['roi'].get('near_main_over',{}).get('roi'))}, near-main under {pct(P['roi'].get('near_main_under',{}).get('roi'))} (n={P_roi_all.get('n')} tickers, {P_roi_all.get('n_games')} games, {P_roi_all.get('n_dates')} ET dates). F1/F2 similarly negative or CI-spanning-zero. Inverse UNDER side is not significantly positive in any F3 cell.")
L.append(f"- **Near-miss lines show no consistent fatigue interaction.** Primary trigger vs non-trigger near-miss shares: F1 {100*getv('F1',pv)['near_miss']['trigger'].get('near_miss_share'):.2f}% vs {100*getv('F1',pv)['near_miss']['non_trigger'].get('near_miss_share'):.2f}%, F2 {100*getv('F2',pv)['near_miss']['trigger'].get('near_miss_share'):.2f}% vs {100*getv('F2',pv)['near_miss']['non_trigger'].get('near_miss_share'):.2f}%, F3 {100*P['near_miss']['trigger'].get('near_miss_share'):.2f}% vs {100*P['near_miss']['non_trigger'].get('near_miss_share'):.2f}%. Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False); F3 near-miss inverse UNDER ROI {pct(P['near_miss']['trigger'].get('near_miss_under_roi'))} is not a tradable edge.")
out_panel = r["saves_results"]["outcome_panel"]
svs = r["saves_results"]["dabble_real_lines"]["summary"]
L.append(f"- **Saves props:** large-sample outcome panel (6,470 starter appearances) shows backup / b2b starters make more saves and face more shots (backup_any +{num(out_panel['BACKUP_ANY']['saves']['diff'],2)} saves / +{num(out_panel['BACKUP_ANY']['shotsAgainst']['diff'],2)} SA; team_b2b +{num(out_panel['TEAM_B2B']['saves']['diff'],2)} / +{num(out_panel['TEAM_B2B']['shotsAgainst']['diff'],2)}; team_b2b_backup +{num(out_panel['TEAM_B2B_BACKUP']['saves']['diff'],2)} / +{num(out_panel['TEAM_B2B_BACKUP']['shotsAgainst']['diff'],2)}; global BH q<=0.05 in SAVES_OUTCOME family, outcome-only no price). Real Dabble saves-prop lines exist only for Nov 10-14 2026 (5 ET dates, 60 matched starter props, 35 games): ALL over hit {100*svs['over_hit_rate']:.1f}%, over ROI {pct(svs['mean_over_roi'])}, under ROI {pct(svs['mean_under_roi'])}, near-miss share (|saves-line|=0.5) {pct(svs.get('near_miss_share_half_line'))}; TEAM_B2B/TEAM_B2B_BACKUP n=2. Diagnostic only (<15-date gate), no EDGE claim.")
L.append(f"- **Maker adverse-selection sim was run** on `fbq404_work/shadow_sim.parquet`: scanned {maker['n_rows_nhl']} NHL rows, series {maker['nhl_series_counts']}, overlap with {maker['f3_total_tickers']} KXNHLTOTAL tickers = **{maker['overlap_rows_nhl_total_panel']}** -> maker_claim_allowed={maker['maker_claim_allowed']}. No maker ROI/EDGE claim is made.")
L.append(f"- **Frozen evaluator + blind recompute:** F3 primary {ev['n']} side rows / 17 ET dates: hit {pct(ev.get('hit_rate'))}, post-fee ROI {pct(ev.get('roi_post_fee'))} (CI {ev.get('roi_post_fee_boot95_cluster')}, p={pv_(ev.get('p_value_roi_post_fee_le0'))}), Brier model {num(ev.get('brier_model'),6)} vs ask {num(ev.get('brier_market'),6)} (skill {num(ev.get('brier_skill_vs_market'),6)}), logloss {num(ev.get('log_loss'),5)}, ECE {num(ev.get('ece_10bin'),5)}. Blind recompute `{blind.get('result')}` (reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, split {blind.get('split')}); post-fee ROI is strongly negative and Brier skill vs ask is negative -> NO EDGE.")
L.append("")
L.append("## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)")
hg_cov = cov["hist_coverage"]
f3_cov = cov["f3_panel_coverage"]
sav_cov = cov["saves_coverage"]
L.append(f"- Historical games: **{hg_cov['games']}** games, seasons {hg_cov['seasons']}, dates {hg_cov['date_min']}..{hg_cov['date_max']}; closing real-vig anchors `close_tot`/`close_p_over` from prior verified panels; zero `translated_main_fair` columns loaded.")
L.append(f"- Real sportsbook alternate-total odds (`fbq797_nhl_alts_raw.parquet`, 4-7 books, latest pre-tip snapshot per book, best decimal price across books, half-integer lines only): **{hg_cov['alt_odds_rows']:,} game-line rows / {hg_cov['alt_odds_games']:,} games** in {hg_cov['alt_odds_seasons']} (2023-24 has no alt odds; used for F1 training via close anchors only).")
L.append(f"- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **{f3_cov['tickers']} tickers / {f3_cov['games']} games / {f3_cov['dates']} ET dates ({f3_cov['date_min']}..{f3_cov['date_max']})**; feature coverage {f3_cov['feature_coverage']}.")
L.append(f"- **Global F3 audit <= 2026-12-26:** quote_time_log {cov['quote_time_log_le_2026_12_26']['rows']:,} rows / {cov['quote_time_log_le_2026_12_26']['legs']:,} legs / {cov['quote_time_log_le_2026_12_26']['gids']:,} games / {cov['quote_time_log_le_2026_12_26']['et_dates']} ET dates; results.jsonl {cov['results_jsonl_le_2026_12_26']['n_rows']:,} rows / {cov['results_jsonl_le_2026_12_26']['unique_settled_dates']} settled dates; full 15+ date / 23k+ leg gate = **{cov['full_f3_coverage_gate']}**.")
L.append(f"- Saves-prop coverage: outcome panel **{sav_cov['outcome_rows']:,} starter appearances / {sav_cov['outcome_games']:,} games** ({sav_cov['outcome_seasons']}, max date {sav_cov['outcome_date_max']}); Dabble board **{sav_cov['dabble_rows']} matched starter props / {sav_cov['dabble_games']} games / {len(sav_cov['dabble_dates'])} ET dates** {sav_cov['dabble_dates']}.")
L.append("")
L.append("### Leakage / validity guards (all checks pass: `all_pass=True`)")
L.append("- Date cutoff <= 2026-12-26 on every panel: " + str(leak["date_cutoff_le_2026_12_26"]["detail"]) + ".")
L.append("- ET slate-date joins: F3 `game_start_utc` -> America/New_York equals `sd` with date_mismatch=0, pre-tip snapshot share=1.0. No raw UTC `[:10]` slicing on box-score JSON.")
L.append(f"- Causal goalie workload: independently recomputed from `goalie_starter_flags` each starter's strictly prior start shotsAgainst and rest days; agreement {leak['causal_goalie_workload_prior_only']['detail']['sa_agree_h']}/{leak['causal_goalie_workload_prior_only']['detail']['sa_agree_a']} (n={leak['causal_goalie_workload_prior_only']['detail']['n_h']}/{leak['causal_goalie_workload_prior_only']['detail']['n_a']}).")
L.append(f"- Causal backup/team_b2b flags recomputed from strictly prior games: agreement {leak['causal_backup_teamb2b_prior_only']['detail']['backup_agree']}/{leak['causal_backup_teamb2b_prior_only']['detail']['team_b2b_agree']} (n={leak['causal_backup_teamb2b_prior_only']['detail']['n_compared_backup']}).")
L.append(f"- Merge gates: alt gid merge {leak['alt_gid_merge_full']['pass']}; F3 own-game mapping {leak['f3_own_game_mapping_full']['pass']} ({leak['f3_own_game_mapping_full']['detail']['f3_gids']} games / {leak['f3_own_game_mapping_full']['detail']['f3_dates']} dates); F3 full coverage gate {leak['f3_full_coverage_gate']['pass']}; real asks present {leak['f3_real_asks_present']['pass']}; Dabble saves real pregame {leak['dabble_saves_real_pregame']['pass']}; no translated_main_fair columns {leak['no_translated_main_fair_columns']['pass']}.")
L.append("- No SQLite/master.db/pm.db/snapshots.db/WAL/SHM opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.")
L.append("")
L.append("## 3. Variants tested (pre-registered; all counted in ledger)")
L.append("| id | definition | F1/F2/F3 test trigger games |")
L.append("|---|---|---:|")
for vid in VARIANT_IDS:
    a = getv("F1", vid); b = getv("F2", vid); c = getv("F3", vid)
    g1 = a.get("trigger_test_games", a.get("trigger_games")); g2 = b.get("trigger_test_games", b.get("trigger_games")); g3 = c.get("trigger_games")
    L.append(f"| `{vid}` | {VDESC.get(vid,'')} | {g1}/{g2}/{g3} |")
L.append("")
L.append("Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. F1/F2 alternative-line probabilities use the B1 market-close empirical residual model; the variant adjustment is a 1-feature L2 logistic offset on logit(B1), fit only on training tickers (fair B1 0.10-0.90). ROI universes: all, near_main (|line-main|<=1.0); both OVER and inverse UNDER sides. Near-miss = |actual total - line| = 0.5; thresholds are fixed constants preregistered before test evaluation.")
L.append("")
L.append("## 4. Out-of-sample results")
L.append("### 4a. Descriptive total-goal effect vs pregame line (all variants)")
L.append("| variant | F1 trig | F1 diff_total [CI] p | F1 diff_bias (p) | F2 trig | F2 diff_total [CI] p | F2 diff_bias (p) | F3 trig | F3 diff_total [CI] p | F3 diff_bias (p) |")
L.append("|---|---:|---|---|---:|---|---|---:|---|---|")
for vid in VARIANT_IDS:
    cells = []
    for fold in ["F1", "F2", "F3"]:
        v = getv(fold, vid)
        g = v.get("trigger_games", v.get("trigger_test_games"))
        d = v["descriptive"]
        cells.append(f"{g} | {num(d.get('diff_total'),3,True)} {ci(d.get('diff_total_ci_gid'),2)} p={pv_(d.get('p_diff_total_gid'))} | {num(d.get('diff_bias'),3,True)} ({pv_(d.get('p_diff_bias_gid'))})")
    L.append(f"| `{vid}` | " + " | ".join(cells) + " |")
L.append("")
L.append(f"Primary `{pv}` is slightly negative on totals in F1/F2 but positive in F3 and never significant: diff_total {num(getv('F1',pv)['descriptive'].get('diff_total'),3,True)}/{num(getv('F2',pv)['descriptive'].get('diff_total'),3,True)}/{num(P['descriptive'].get('diff_total'),3,True)} and diff_bias {num(getv('F1',pv)['descriptive'].get('diff_bias'),3,True)}/{num(getv('F2',pv)['descriptive'].get('diff_bias'),3,True)}/{num(P['descriptive'].get('diff_bias'),3,True)} across F1/F2/F3. No variant shows a significant total-goal shift consistent across folds after multiplicity.")
L.append("")
L.append("### 4b. Calibration (Brier / log-loss and ECE) — primary and anchors")
L.append("| fold | variant | n tickers | coef b | Brier baseline | Brier model | dBrier | dBrier 95% CI (gid) | p | ECE baseline | ECE model |")
L.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
for fold in ["F1", "F2", "F3"]:
    for vid in ["V0_b2b_goalie", "S1_b2b_backup_fresh_opp", pv]:
        c = getv(fold, vid)["calibration_ticker"]
        base_b = c.get("brier_b1") if fold != "F3" else c.get("brier_market_mid")
        ece0 = c.get("ece_b1") if fold != "F3" else c.get("ece_market_mid")
        L.append(f"| {fold} | `{vid}` | {c['n']} | {num(c.get('coef_b'),4)} | {num(base_b,5)} | {num(c.get('brier_model'),5)} | {num(c.get('dBrier'),6)} | {ci(c.get('dBrier_ci_gid'),5)} | {pv_(c.get('p_dBrier_gid'))} | {num(ece0,4)} | {num(c.get('ece_model'),4)} |")
L.append("")
L.append(f"Real-price calibration comparison (primary `{pv}`):")
for fold in ["F1", "F2"]:
    c = getv(fold, pv)["calibration_real_alt"]
    L.append(f"- {fold} real alt rows (n={c['n']:,}): Brier market consensus {num(c.get('brier_market_consensus'),5)} vs B1 {num(c.get('brier_b1'),5)} vs model {num(c.get('brier_model'),5)}; dBrier_vs_consensus {num(c.get('dBrier_vs_consensus'),6)} CI {ci(c.get('dBrier_ci_gid'),5)}; logloss consensus {num(c.get('logloss_market_consensus'),5)} vs model {num(c.get('logloss_model'),5)}.")
c3 = P["calibration_ticker"]
L.append(f"- F3 KXNHLTOTAL tickers (n={c3['n']}, primary): Brier Kalshi mid {num(c3.get('brier_market_mid'),5)} vs model {num(c3.get('brier_model'),5)}; dBrier {num(c3.get('dBrier'),6)} CI {ci(c3.get('dBrier_ci_gid'),5)} p={pv_(c3.get('p_dBrier_gid'))}; logloss mid {num(c3.get('logloss_market_mid'),5)} vs model {num(c3.get('logloss_model'),5)}; ECE mid {num(c3.get('ece_market_mid'),4)} vs model {num(c3.get('ece_model'),4)} — no improvement over market mid.")
L.append("")
L.append(f"### 4c. Out-of-sample real-price ROI (primary `{pv}`; OVER and inverse UNDER)")
L.append("Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game.")
L.append("| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |")
L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|")
for fold in ["F1", "F2", "F3"]:
    v = getv(fold, pv)
    for u in ["all", "near_main"]:
        for side in ["over", "under"]:
            msg = v["roi"].get(f"{u}_{side}")
            if not msg:
                continue
            _cig = msg.get('roi_ci_gid') or [None, None]
            _cistr = f"[{pct(_cig[0])}, {pct(_cig[1])}]"
            L.append(f"| {fold} | {u} | {side} | {msg['n']} | {msg['n_games']} | {msg['n_dates']} | {num(msg.get('hit'),3)} | {pct(msg.get('roi'))} | {_cistr} | {pv_(msg.get('p_gid'))} |")
L.append("")
L.append("All primary ROI cells fail the multiplicity gate (q_bh_gid>0.05). Above/below-main rung cells are in the ledger and JSON.")
L.append("")
L.append("### 4d. Primary near-miss lines and inverse side (trigger vs non-trigger)")
L.append("| fold | group | n lines | games | near-miss share | near-miss over hit | near-miss over ROI* | near-miss under ROI* |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|")
for fold in ["F1", "F2", "F3"]:
    nm = getv(fold, pv)["near_miss"]
    for grp in ["trigger", "non_trigger"]:
        g = nm.get(grp, {})
        L.append(f"| {fold} | {grp} | {g.get('n_lines')} | {g.get('n_games')} | {pct(g.get('near_miss_share'))} | {pct(g.get('near_miss_over_hit'))} | {pct(g.get('near_miss_over_roi'))} | {pct(g.get('near_miss_under_roi'))} |")
L.append("")
L.append("*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Only near-miss shares and hit rates by trigger group are informative.")
L.append("")
L.append("### 4e. Saves props — Dabble real lines (Nov 2026) and large-sample outcome panel")
L.append("| trigger | n | dates | near-miss share | mean bias (saves-line) [CI] p | under hit | under ROI | over ROI |")
L.append("|---|---:|---:|---:|---|---:|---:|---:|")
for k, v in r["saves_results"]["dabble_real_lines"].items():
    if k == "summary" or k.startswith("DIFF_") or isinstance(v, dict) and "mean_bias" not in v:
        continue
    L.append(f"| `{k}` | {v['n']} | {v['n_dates']} | {pct(v.get('near_miss_share_half_line'))} | {num(v.get('mean_bias'),2,True)} {ci(v.get('bias_ci_gid'),2)} p={pv_(v.get('p_bias_gid'))} | {pct(v.get('under_hit'))} | {pct(v.get('under_roi'))} | {pct(v.get('over_roi'))} |")
L.append("")
di = r["saves_results"]["dabble_real_lines"]
di_txt = "; ".join(f"{k} {num(v.get('diff'),2,True)} (p={pv_(v.get('p_gid'))})" for k, v in di.items() if k.startswith("DIFF_") and k in ["DIFF_U1_SAVES_BACKUP_TEAM_B2B_LOWSHARE_vs_NON", "DIFF_U2_SAVES_BACKUP_OPP_TEAM_B2B_vs_NON", "DIFF_U3_SAVES_BACKUP_OPP_BACKUP_vs_NON"] and isinstance(v, dict))
L.append(f"Saves-prop rows are `formal=False` (only 5 ET dates; TEAM_B2B/TEAM_B2B_BACKUP/ANY_B2B n=2). New Dabble trigger diffs vs non-trigger: {di_txt or 'low support'}. The large-sample outcome panel shows backup/b2b starters make more saves (outcome-only, no line/price):")
L.append("| trigger | n1 | saves diff (p) | shotsAgainst diff (p) | goalsAgainst diff (p) | saves_surprise diff (p) |")
L.append("|---|---:|---:|---:|---:|---:|")
for k, v in out_panel.items():
    def cell(metric):
        return f"{num(v[metric].get('diff'),3,True)} ({pv_(v[metric].get('p_gid'))})"
    L.append(f"| `{k}` | {v['saves'].get('n1')} | {cell('saves')} | {cell('shotsAgainst')} | {cell('goalsAgainst')} | {cell('saves_surprise')} |")
L.append("")
n_sav_q = int(((pd.to_numeric(led["q_bh_gid"], errors="coerce") <= 0.05) & (led["family"] == "SAVES_OUTCOME")).sum())
L.append(f"Outcome-only cells with global BH q<=0.05 ({n_sav_q}) are in `SAVES_OUTCOME`; they have no market line/price and cannot establish tradable edge.")
L.append("")
L.append("### 4f. Uncorrected formal cells (p_gid<0.05) and F3 rung candidates")
f_unc = led[(led["formal"]) & (led["p_gid"] < 0.05) & (led["family"] != "SAVES_OUTCOME")].sort_values("p_gid")
L.append(f"Formal cells with p_gid<0.05: {int(((led['formal']) & (led['p_gid'] < 0.05)).sum())} total, of which {len(f_unc)} non-SAVES_OUTCOME; none has q_bh_gid<=0.05 (min q_bh_gid={pv_(pd.to_numeric(f_unc['q_bh_gid'], errors='coerce').min()) if len(f_unc) else 'NA'}). Non-saves examples:")
if len(f_unc):
    L.append("| variant | family | fold | universe | side | metric | n | games | dates | effect | 95% CI (gid) | p_gid | q_bh_gid |")
    L.append("|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|")
    for _, row in f_unc.head(20).iterrows():
        L.append(f"| `{row['variant_id']}` | {row['family']} | {row['fold']} | {row['universe']} | {row['side']} | {row['metric']} | {int(row['n'])} | {int(row['n_games'])} | {int(row['n_dates'])} | {num(row['effect'],5,True)} | [{num(row['ci_gid_lo'],5)}, {num(row['ci_gid_hi'],5)}] | {row['p_gid']:.4f} | {row['q_bh_gid']:.4f} |")
else:
    L.append("- None (no non-SAVES_OUTCOME formal cell has uncorrected p_gid<0.05).")
L.append("")
f3r = led[(led["formal"]) & (led["fold"] == "F3") & (led["family"] == "ROI")].sort_values("p_gid")
L.append("Best formal F3 ROI cells by uncorrected p_gid (none survives BH; all cover <=11 ET dates):")
L.append("| variant | universe | side | n | games | dates | ROI | 95% CI (gid) | p_gid | q_bh_gid |")
L.append("|---|---|---|---:|---:|---:|---:|---|---:|---:|")
for _, row in f3r.head(8).iterrows():
    L.append(f"| `{row['variant_id']}` | {row['universe']} | {row['side']} | {int(row['n'])} | {int(row['n_games'])} | {int(row['n_dates'])} | {pct(row['effect'])} | [{pct(row['ci_gid_lo'])}, {pct(row['ci_gid_hi'])}] | {row['p_gid']:.4f} | {row['q_bh_gid']:.4f} |")
L.append("")
conf = r["f3_results"].get("confirmed_pretip_primary", {})
L.append(f"Confirmed pre-tip starter secondary check for primary `{pv}`: n={conf.get('n')}, games={conf.get('n_games')}, dates={conf.get('n_dates')} (under ROI {pct(conf.get('under_roi'))}); too small to interpret, diagnostic only.")
L.append("")
L.append("### 4g. F3 frozen evaluator + blind recompute")
L.append(f"- Frozen evaluator (F3 primary `{pv}`, {ev['n']} side rows / 17 ET dates): hit {pct(ev.get('hit_rate'))}, ROI pre-fee {pct(ev.get('roi_pre_fee'))}, ROI post-fee {pct(ev.get('roi_post_fee'))} (cluster 95% CI {ev.get('roi_post_fee_boot95_cluster')}, p(ROI<=0)={pv_(ev.get('p_value_roi_post_fee_le0'))}), Brier model {num(ev.get('brier_model'),6)} vs ask {num(ev.get('brier_market'),6)} (skill {num(ev.get('brier_skill_vs_market'),6)}), logloss {num(ev.get('log_loss'),5)}, ECE {num(ev.get('ece_10bin'),5)}, label_sanity {ev.get('label_sanity')}.")
L.append(f"- Blind recompute: **{blind.get('result')}**, reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, split {blind.get('split')}, n_recomputed={blind.get('n_recomputed')}; all numeric claims checked against `blind_claims.json`. Brier skill vs the Kalshi ask is {num(ev.get('brier_skill_vs_market'),6)} and post-fee ROI is {pct(ev.get('roi_post_fee'))}. No economic edge.")
L.append("")
L.append("## 5. Multiplicity ledger and gates")
L.append(f"- Ledger rows: **{mt['n_tests_total']}** (formal **{n_formal}**; by family: {mt['n_tests_by_family']}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and 5-date Dabble saves-prop diagnostics.")
L.append(f"- BH q<=0.05 by gid: **{mt['n_q_bh_gid_le05']}** ({n_sav_q} SAVES_OUTCOME outcome-only, {q_non_saves} other); by date: **{mt['n_q_bh_date_le05']}**; Holm: **{mt['n_holm_gid_le05']}**; family-wise BH: **{fam_q}**. No ROI or calibration cell survives multiplicity on both clusters.")
L.append("- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable; real saves-prop history covers only 5 ET dates and maker shadow_sim has zero KXNHLTOTAL rows; fail-closed -> NO EDGE.")
L.append("")
L.append("## 6. Maker adverse-selection simulation")
md = maker.get("nhl_pts_fill_diagnostic_bid", {})
L.append(f"- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: {maker['n_rows_total']} rows total, {maker['n_rows_nhl']} NHL rows, series {maker['nhl_series_counts']}; zero overlap with the {maker['f3_total_tickers']} KXNHLTOTAL tickers -> **maker_claim_allowed={maker['maker_claim_allowed']}**.")
L.append(f"- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n={md.get('n')}, games={md.get('n_games')}, dates={md.get('n_dates')}, fill_rate={num(md.get('fill_rate'),3)}, y_all={num(md.get('y_all'),3)}, y_fill={num(md.get('y_fill'),3)}, adverse_vs_all={num(md.get('adverse_vs_all'),3)}, roi_fill_ceil={pct(md.get('roi_fill_ceil'))}. Not a maker claim for alt totals; under 15 dates.")
L.append("")
L.append("## 7. Leakage checks")
L.append(f"- All leakage checks pass: `all_pass={leak['all_pass']}`. Details above and in `research/freebuff_runs/fbq_fs_20261229_1735_0122_work/leakage_check.json`. Features use strictly prior starts/games (goalie workload, backup, team_b2b); new workload/congestion features (gw_prev_sa3/sa5, gw_high_sa_cnt3, gw_fatigue_severity, three_in_four, total_mean, gw_prev_sv3) come from the verified rich panels and are pregame/prior-only.")
L.append("")
L.append("## 8. Why it missed / Next hypothesis")
L.append("- **Why it missed:** adding schedule congestion (3-in-4), cumulative 3/5-start shot workload, repeated high-shot starts, fatigue severity flags, both-backup matchups, weak-opponent save%, cold prior save%, low-scoring environment and backup-vs-tired-opponent interactions does not produce a stable total-goal shift beyond the pregame line. Primary U1 diff_total is -0.179/-0.213/+0.159 across F1/F2/F3 (all p>=0.27), calibration dBrier is +0.000003/+0.000035/-0.000321 (p=0.037/0.365/0.737; F1 uncorrected tiny, fails BH), and F3 real-price ROI is +2.02% all-over / -12.01% all-under after fee (n=158 tickers, 18 games, 10 ET dates; both p>=0.42). F3 has no formal non-saves cell with p_gid<0.05; best uncorrected F3 ROI is V0 all-over +18.30% (10 games, 6 dates, q=0.643).")
L.append("- **Next hypothesis:** (1) require confirmed pre-tip starter identity across a multi-month panel once quote_time_log has enough confirmed-starter dates (current F3 confirmed subset is 1 game); (2) test cross-market relative value between KXNHLTOTAL and KXNHLTSPREAD when a fatigued/confirmed backup starter is known; (3) add team travel/timezone/trip features on F3 (present only in historical rich panels) and test road-trip fatigue interactions; (4) wait for KXNHLTOTAL shadow maker rows to price fill-conditional adverse selection (`maker_claim_allowed=False`); (5) any above/below-main rung signal needs a powered preregistered forward test before a claim.")
L.append("")
L.append("## 9. Limitations")
for x in final["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## 10. Artifacts and reproducibility")
L.append("All new files are inside `research/freebuff_runs/`:")
L.append(f"- Report: `research/freebuff_runs/{BASE}.md`")
L.append(f"- Compact results JSON: `research/freebuff_runs/{BASE}.json`")
L.append(f"- Ledger CSV: `research/freebuff_runs/{BASE}_ledger.csv`")
L.append(f"- Variant summary CSV: `research/freebuff_runs/{BASE}_variant_summary.csv`")
L.append("- Work dir: `research/freebuff_runs/fbq_fs_20261229_1735_0122_work/`")
L.append("  - `analysis_goalie_fatigue_b2b_unders_u.py` (Agent37 main analysis)")
L.append("  - `coverage_audit.py`, `coverage_audit.json`; `leakage_check.py`, `leakage_check.json`")
L.append("  - `maker_sim_check.py`, `maker_sim.json`")
L.append("  - `preregistration.json`, `results.json`, `ledger.csv`, `variant_summary.csv`, `preds_sha256.txt`")
L.append("  - `evals/eval_f3_primary.json`, `evals/blind_claims.json`, `evals/blind_result.json`, `evals/frozen_eval_stdout.json`")
L.append("  - `build_report.py` (this report builder)")
L.append("  - `inputs/` (compact merged panels with rich workload/congestion features, coverage/maker/flags JSON)")
L.append("  - `agent37_run.log`; `a37_out/` (Agent37 batch output; raw prediction CSV deleted)")
L.append("- Commands:")
L.append("  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_1735_0122_work/coverage_audit.py`")
L.append("  - Leakage check: `python3 research/freebuff_runs/fbq_fs_20261229_1735_0122_work/leakage_check.py`")
L.append("  - Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_1735_0122_work/maker_sim_check.py`")
L.append("  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1735_0122_work/analysis_goalie_fatigue_b2b_unders_u.py --input research/freebuff_runs/fbq_fs_20261229_1735_0122_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_1735_0122_work/a37_out`")
L.append(f"  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id {STUDY} --variant-id FBQGFATU_F3_{pv} --family goalie_fatigue_b2b_unders --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261229_1735_0122_work/evals/eval_f3_primary.json`")
L.append("  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261229_1735_0122_work/evals/blind_claims.json --json`")
L.append(f"  - Raw canonical prediction dump deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 `{sha}` recorded in `preds_sha256.txt`); no raw prediction parquet/CSV retained.")
L.append("")

with open(os.path.join(FR, BASE + ".md"), "w") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote", os.path.join(FR, BASE + ".md"), "and", BASE + ".json")
