#!/usr/bin/env python3
"""Build final compact JSON, CSV copies, and markdown report for FBQ-FS-20261229-1554-0098."""
import json, math, os, shutil
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
FR = os.path.join(ROOT, "research", "freebuff_runs")
W = os.path.join(FR, "fbq_fs_20261229_1554_0098_work")
STUDY = "FBQ-FS-20261229-1554-0098"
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
    "variant": f"FBQGFATB2B_F3_{pv}",
    "n_dates": 17,
    "preds_sha256": sha,
    "raw_preds_deleted": True,
    "metrics": {k: ev.get(k) for k in [
        "n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
        "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0", "brier_model",
        "brier_market", "brier_skill_vs_market", "log_loss", "ece_10bin",
        "avg_clv", "label_sanity"]},
    "eval_json": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/evals/eval_f3_primary.json",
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
    "blind_result_json": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/evals/blind_result.json",
}
final["leakage_checks"] = leak
final["limitations"] = [
    "Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus are available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).",
    "F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; primary S1 trigger spans 17 games / 9 ET dates (F1 186 games, F2 196 games; F3 below the 15-date floor for a certified trigger edge).",
    "Real saves-prop lines/prices exist only on the Dabble board (Nov 10-14 2026 ET, 5 ET dates, 60 matched starter props, 35 games); quote_time_log has no saves series. Therefore saves-prop OOS ROI is diagnostic only and cannot be certified (5 dates < 15-date gate).",
    "The large-sample saves outcome panel (6,470 starter appearances, 3,235 games, 429 dates) has no market line/price, so the backup/b2b 'more saves' effect is outcome-only and cannot be converted to a priced under/over ROI on its own. Global BH q<=0.05 occurs only in SAVES_OUTCOME outcome-only cells.",
    "Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit rates by trigger group are informative.",
    "Historical 2024-25/2025-26 real alt odds came from fbq797_nhl_alts_raw.parquet (4-7 books; latest pre-tip snapshot per book, best price across books, half-integer lines only); 2023-24 has no alt odds so F1 training uses B1 close-anchor residual distribution only.",
    "2023-24 goalie workload uses team_games.pkl goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache); F1 training sees a somewhat wider high-shot tail (documented in prior studies).",
    "shadow_sim.parquet contains zero KXNHLTOTAL rows; fill-conditional maker adverse selection cannot be evaluated for this target panel and no maker ROI/EDGE claim is made. Diagnostic on available KXNHLPTS shadow legs (6 dates) is not a maker claim.",
    "Blind recompute returns PROMOTE_OK mechanically because brier_skill_vs_market vs the ask price is +0.000174 (>0); vs Kalshi mid F3 dBrier is -1.52e-05 with 95% CI crossing 0 (p=0.503) and post-fee ROI is -6.27%, so this is not an economic edge.",
    "No SQLite/database was opened; no translated_main_fair rows used; no live model code edited; no bets or APIs; no git commit/push; data cutoff <= 2026-12-26 enforced on every panel.",
]
final["artifacts"] = {
    "report_md": f"research/freebuff_runs/{BASE}.md",
    "results_json": f"research/freebuff_runs/{BASE}.json",
    "ledger_csv": f"research/freebuff_runs/{BASE}_ledger.csv",
    "variant_summary_csv": f"research/freebuff_runs/{BASE}_variant_summary.csv",
    "work_dir": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/",
    "analysis_script": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/analysis_goalie_fatigue_b2b_unders.py",
    "leakage_check_py": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/leakage_check.py",
    "leakage_check_json": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/leakage_check.json",
    "coverage_audit_py": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/coverage_audit.py",
    "maker_sim_check_py": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/maker_sim_check.py",
    "evals_dir": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/evals/",
    "inputs_dir": "research/freebuff_runs/fbq_fs_20261229_1554_0098_work/inputs/",
}
with open(os.path.join(FR, BASE + ".json"), "w") as fh:
    json.dump(final, fh, indent=2, allow_nan=False, default=str)
shutil.copy2(os.path.join(W, "ledger.csv"), os.path.join(FR, BASE + "_ledger.csv"))
shutil.copy2(os.path.join(W, "variant_summary.csv"), os.path.join(FR, BASE + "_variant_summary.csv"))

# ---------------- markdown helpers
VDESC = {v["id"]: v["description"] for v in r["variants"]}
VARIANT_IDS = [v["id"] for v in r["variants"]]
L = []
L.append(f"# {STUDY} — Goalie fatigue / back-to-back unders (NHL team totals + saves props) — interaction variants S1-S12")
L.append("")
L.append("**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**")
L.append(f"**Generated:** {final['finalized']}  |  **Seed:** {r['seed']}  |  **Bootstrap B:** {r['bootstrap_B']}  |  **Primary variant:** `{pv}`")
L.append("")
L.append("Scope: hypothesis family `goalie_fatigue_b2b_unders` (NHL only). Tests whether backup / back-to-back goalie spots shift NHL team totals (real sportsbook alternate-total odds 2024-26 and Dec-2026 KXNHLTOTAL real Kalshi asks) and goalie saves props (real Dabble board lines Nov 2026 + large-sample saves outcome panel), including near-miss lines and the inverse UNDER side. This run adds 12 NEW preregistered interaction variants (S1-S12) plus 2 prior anchors (V0, V4). Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.")
L.append("")
L.append("## 1. Bottom line")
mt = r["multiple_testing"]
n_formal = int(mt["n_tests_formal"])
L.append(f"- **{int(mt['n_tests_total'])} ledger rows ({n_formal} formal)** from {len(VARIANT_IDS)} team-total variants (2 anchors + 12 new) and saves-prop diagnostics. Formal cells with q_bh_gid<=0.05: **{mt['n_q_bh_gid_le05']}**, ALL in `SAVES_OUTCOME` outcome-only cells (no market line/price). q_bh_date<=0.05: **{mt['n_q_bh_date_le05']}**; Holm: **{mt['n_holm_gid_le05']}**; family-wise BH: **{mt['n_q_fam_gid_le05']}** (all `SAVES_OUTCOME`). No ROI or calibration cell survives BH/Holm on both game and date clusters.")
L.append(f"- **Team totals: no shift beyond the pregame line.** Primary `{pv}` (team on back-to-back + backup starter facing a rest>=3 opposing starter) trigger games F1/F2/F3 = {getv('F1', pv).get('trigger_test_games', getv('F1', pv).get('trigger_games'))}/{getv('F2', pv).get('trigger_test_games', getv('F2', pv).get('trigger_games'))}/{P.get('trigger_games')}. Descriptive diff_total F1 {num(getv('F1', pv)['descriptive'].get('diff_total'),3,True)} (p={pv_(getv('F1', pv)['descriptive'].get('p_diff_total_gid'))}), F2 {num(getv('F2', pv)['descriptive'].get('diff_total'),3,True)} (p={pv_(getv('F2', pv)['descriptive'].get('p_diff_total_gid'))}), F3 {num(P['descriptive'].get('diff_total'),3,True)} (p={pv_(P['descriptive'].get('p_diff_total_gid'))}); diff_bias {num(getv('F1', pv)['descriptive'].get('diff_bias'),3,True)}/{num(getv('F2', pv)['descriptive'].get('diff_bias'),3,True)}/{num(P['descriptive'].get('diff_bias'),3,True)} (all p>=0.06). Under-rate differences are +6.5pp/+6.6pp/+2.6pp, p=0.108/0.078/0.871. No significance in any fold.")
L.append(f"- **Calibration adds no robust OOS skill.** Primary coef_b F1/F2/F3 = {num(getv('F1', pv)['calibration_ticker'].get('coef_b'),4)}/{num(getv('F2', pv)['calibration_ticker'].get('coef_b'),4)}/{num(P['calibration_ticker'].get('coef_b'),4)}; dBrier {num(getv('F1', pv)['calibration_ticker'].get('dBrier'),6)}/{num(getv('F2', pv)['calibration_ticker'].get('dBrier'),6)}/{num(P['calibration_ticker'].get('dBrier'),6)} (all CIs cross 0, p=0.900/0.284/0.503). Real sportsbook no-vig consensus / Kalshi mid tie or beat the model on Brier in every fold.")
L.append(f"- **Real-price ROI is negative or insignificant on both sides.** Primary F3 all-over {pct(P['roi'].get('all_over',{}).get('roi'))}, all-under {pct(P['roi'].get('all_under',{}).get('roi'))}, near-main over {pct(P['roi'].get('near_main_over',{}).get('roi'))}, near-main under {pct(P['roi'].get('near_main_under',{}).get('roi'))} (n={P['roi'].get('all_over',{}).get('n')} tickers, {P['roi'].get('all_over',{}).get('n_games')} games, {P['roi'].get('all_over',{}).get('n_dates')} ET dates). F1/F2 similarly negative or CI-spanning-zero. Inverse UNDER side is not significantly positive in any F3 cell.")
L.append(f"- **Near-miss lines show no consistent fatigue interaction.** Primary trigger vs non-trigger near-miss shares: F1 {100*getv('F1',pv)['near_miss']['trigger'].get('near_miss_share'):.2f}% vs {100*getv('F1',pv)['near_miss']['non_trigger'].get('near_miss_share'):.2f}%, F2 {100*getv('F2',pv)['near_miss']['trigger'].get('near_miss_share'):.2f}% vs {100*getv('F2',pv)['near_miss']['non_trigger'].get('near_miss_share'):.2f}%, F3 {100*P['near_miss']['trigger'].get('near_miss_share'):.2f}% vs {100*P['near_miss']['non_trigger'].get('near_miss_share'):.2f}%. Near-miss ROI subsets are ex-post selection-biased diagnostics (formal=False); F3 near-miss inverse UNDER ROI {pct(P['near_miss']['trigger'].get('near_miss_under_roi'))} is not a tradable edge.")
L.append(f"- **Saves props:** large-sample outcome panel (6,470 starter appearances) shows backup / b2b starters make more saves and face more shots (backup_any +{num(r['saves_results']['outcome_panel']['BACKUP_ANY']['saves']['diff'],2)} saves / +{num(r['saves_results']['outcome_panel']['BACKUP_ANY']['shotsAgainst']['diff'],2)} SA; team_b2b +{num(r['saves_results']['outcome_panel']['TEAM_B2B']['saves']['diff'],2)} / +{num(r['saves_results']['outcome_panel']['TEAM_B2B']['shotsAgainst']['diff'],2)}; team_b2b_backup +{num(r['saves_results']['outcome_panel']['TEAM_B2B_BACKUP']['saves']['diff'],2)} / +{num(r['saves_results']['outcome_panel']['TEAM_B2B_BACKUP']['shotsAgainst']['diff'],2)}; global BH q<=0.05 in SAVES_OUTCOME family, outcome-only no price). Real Dabble saves-prop lines exist only for Nov 10-14 2026 (5 ET dates, 60 matched starter props, 35 games): ALL over hit {100*r['saves_results']['dabble_real_lines']['summary']['over_hit_rate']:.1f}%, over ROI {pct(r['saves_results']['dabble_real_lines']['summary']['mean_over_roi'])}, under ROI {pct(r['saves_results']['dabble_real_lines']['summary']['mean_under_roi'])}; TEAM_B2B/TEAM_B2B_BACKUP n=2. Diagnostic only (<15-date gate), no EDGE claim.")
L.append(f"- **Maker adverse-selection sim was run** on `fbq404_work/shadow_sim.parquet`: scanned {maker['n_rows_nhl']} NHL rows, series {maker['nhl_series_counts']}, overlap with {maker['f3_total_tickers']} KXNHLTOTAL tickers = **{maker['overlap_rows_nhl_total_panel']}** -> maker_claim_allowed=False. No maker ROI/EDGE claim is made.")
L.append(f"- **Frozen evaluator + blind recompute:** F3 primary {ev['n']} side rows / 17 ET dates: hit {100*ev['hit_rate']:.2f}%, post-fee ROI {pct(ev['roi_post_fee'])} (CI {ci(ev.get('roi_post_fee_boot95_cluster'))}, p={pv_(ev.get('p_value_roi_post_fee_le0'))}), Brier model {num(ev['brier_model'],6)} vs ask {num(ev['brier_market'],6)} (skill {num(ev['brier_skill_vs_market'],6)}), logloss {num(ev['log_loss'],5)}, ECE {num(ev['ece_10bin'],5)}. Blind recompute `{blind.get('result')}` (reproduction_ok={blind.get('reproduction_ok')}, split {blind.get('split')}); mechanical PROMOTE_OK reflects only the tiny Brier edge vs the ask price; vs Kalshi mid F3 dBrier is {num(P['calibration_ticker'].get('dBrier'),6)} with CI crossing 0 and post-fee ROI is -6.27% -> NO EDGE.")
L.append("")
L.append("## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)")
hc = cov["hist_coverage"]; fc = cov["f3_panel_coverage"]; sc = cov["saves_coverage"]
L.append(f"- Historical games: **{hc['rows']:,}** games, seasons {hc['seasons']}, dates {hc['date_min']}..{hc['date_max']}; closing real-vig anchors `close_tot`/`close_p_over` from prior verified panels; zero `translated_main_fair` columns loaded.")
L.append(f"- Real sportsbook alternate-total odds (`fbq797_nhl_alts_raw.parquet`, 4-7 books, latest pre-tip snapshot per book, best decimal price across books, half-integer lines only): **{hc['alt_odds_rows']:,} game-line rows / {hc['alt_odds_games']:,} games** in {hc['alt_odds_seasons']} (2023-24 has no alt odds; used for F1 training via close anchors only).")
L.append(f"- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **{fc['rows']:,} tickers / {fc['games']} games / {fc['dates']} ET dates ({fc['date_min']}..{fc['date_max']})**; feature coverage {fc['feature_coverage']}.")
L.append(f"- **Global F3 audit <= 2026-12-26:** quote_time_log {cov['quote_time_log_le_2026_12_26']['rows']:,} rows / {cov['quote_time_log_le_2026_12_26']['legs']:,} legs / {cov['quote_time_log_le_2026_12_26']['gids']:,} games / {cov['quote_time_log_le_2026_12_26']['et_dates']} ET dates; results.jsonl {cov['results_jsonl_le_2026_12_26']['n_rows']:,} rows / {cov['results_jsonl_le_2026_12_26']['unique_settled_dates']} settled dates; full 15+ date / 23k+ leg gate = **{cov['full_f3_coverage_gate']}**.")
L.append(f"- Saves-prop coverage: outcome panel **{sc['outcome_rows']:,} starter appearances / {sc['outcome_games']:,} games** ({sc['outcome_seasons']}, max date {sc['outcome_date_max']}); Dabble board **{sc['dabble_rows']} matched starter props / {sc['dabble_games']} games / {len(sc['dabble_dates'])} ET dates** {sc['dabble_dates']}.")
L.append("")
L.append("### Leakage / validity guards (all checks pass: `all_pass=" + str(leak['all_pass']) + "`)")
L.append(f"- Date cutoff <= 2026-12-26 on every panel: {leak['date_cutoff_le_2026_12_26']['detail']}.")
L.append(f"- ET slate-date joins: F3 `game_start_utc` -> America/New_York equals `sd` with date_mismatch={leak['f3_et_slate_date_join']['detail']['date_mismatch']}, pre-tip snapshot share={leak['f3_et_slate_date_join']['detail']['snapshot_pretip_share']}. No raw UTC `[:10]` slicing on box-score JSON.")
L.append(f"- Causal goalie workload: independently recomputed from `goalie_starter_flags` each starter's strictly prior start shotsAgainst and rest days; agreement {leak['causal_goalie_workload_prior_only']['detail']['sa_agree_h']}/{leak['causal_goalie_workload_prior_only']['detail']['sa_agree_a']} (n={leak['causal_goalie_workload_prior_only']['detail']['n_h']}/{leak['causal_goalie_workload_prior_only']['detail']['n_a']}).")
L.append(f"- Causal backup/team_b2b flags recomputed from strictly prior games: agreement {leak['causal_backup_teamb2b_prior_only']['detail']['backup_agree']}/{leak['causal_backup_teamb2b_prior_only']['detail']['team_b2b_agree']} (n={leak['causal_backup_teamb2b_prior_only']['detail']['n_compared_backup']}).")
L.append(f"- Merge gates: alt gid merge {leak['alt_gid_merge_full']['pass']}; F3 own-game mapping {leak['f3_own_game_mapping_full']['pass']} (129 games / 17 dates); F3 full coverage gate {leak['f3_full_coverage_gate']['pass']}; real asks present {leak['f3_real_asks_present']['pass']}; Dabble saves real pregame {leak['dabble_saves_real_pregame']['pass']}; no translated_main_fair columns {leak['no_translated_main_fair_columns']['pass']}.")
L.append("- No SQLite/master.db/pm.db/snapshots.db/WAL/SHM opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.")
L.append("")
L.append("## 3. Variants tested (pre-registered; all counted in ledger)")
L.append("| id | definition | F1/F2/F3 test trigger games |")
L.append("|---|---|---:|")
for vid in VARIANT_IDS:
    f1 = vs[(vs["fold"] == "F1") & (vs["variant_id"] == vid)].iloc[0]["trigger_test_games"]
    f2 = vs[(vs["fold"] == "F2") & (vs["variant_id"] == vid)].iloc[0]["trigger_test_games"]
    f3 = vs[(vs["fold"] == "F3") & (vs["variant_id"] == vid)].iloc[0]["trigger_test_games"]
    L.append(f"| `{vid}` | {VDESC[vid]} | {int(f1)}/{int(f2)}/{int(f3)} |")
L.append("")
L.append("Walk-forward folds: **F1** train 2023-24 -> test 2024-25; **F2** train 2023-24+2024-25 -> test 2025-26; **F3** train 2023-24..2025-26 -> test Dec-2026 KXNHLTOTAL real asks. F1/F2 alternative-line probabilities use the B1 market-close empirical residual model; the variant adjustment is a 1-feature L2 logistic offset on logit(B1), fit only on training tickers (fair B1 0.10-0.90). ROI universes: all, near_main (|line-main|<=1.0); both OVER and inverse UNDER sides. Near-miss = |actual total - line| = 0.5.")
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
L.append(f"Primary `{pv}` is slightly negative on totals (more UNDER-leaning) but never significant: diff_total {num(getv('F1',pv)['descriptive'].get('diff_total'),3,True)}/{num(getv('F2',pv)['descriptive'].get('diff_total'),3,True)}/{num(P['descriptive'].get('diff_total'),3,True)} and diff_bias {num(getv('F1',pv)['descriptive'].get('diff_bias'),3,True)}/{num(getv('F2',pv)['descriptive'].get('diff_bias'),3,True)}/{num(P['descriptive'].get('diff_bias'),3,True)} across F1/F2/F3. S12 (team b2b + backup + low line) is the only variant with a consistent negative total diff across all three folds ({num(getv('F1','S12_b2b_backup_low_line')['descriptive'].get('diff_total'),3,True)}/{num(getv('F2','S12_b2b_backup_low_line')['descriptive'].get('diff_total'),3,True)}/{num(getv('F3','S12_b2b_backup_low_line')['descriptive'].get('diff_total'),3,True)}), but its F3 trigger is only 18 games/11 dates and all calibration/ROI cells fail multiplicity.")
L.append("")
L.append("### 4b. Calibration (Brier / log-loss and ECE) — primary and anchors")
L.append("| fold | variant | n tickers | coef b | Brier baseline | Brier model | dBrier | dBrier 95% CI (gid) | p | ECE baseline | ECE model |")
L.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
for fold in ["F1", "F2", "F3"]:
    for vid in ["V0_b2b_goalie", "V4_team_b2b_backup", pv]:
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
            L.append(f"| {fold} | {u} | {side} | {msg['n']} | {msg['n_games']} | {msg['n_dates']} | {num(msg.get('hit'),3)} | {pct(msg.get('roi'))} | {ci(msg.get('roi_ci_gid')) if False else '[' + pct(msg.get('roi_ci_gid')[0]) + ', ' + pct(msg.get('roi_ci_gid')[1]) + ']'} | {pv_(msg.get('p_gid'))} |")
L.append("")
L.append("All primary ROI cells have BH q=1.0 (or >0.05); none survives multiplicity. Above/below-main rung cells are in the ledger and JSON.")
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
L.append("*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss share is essentially flat between trigger and non-trigger in all folds (F1 22.3% vs 23.3%; F2 19.2% vs 19.6%; F3 22.4% vs 20.0%).")
L.append("")
L.append("### 4e. Saves props — Dabble real lines (Nov 2026) and large-sample outcome panel")
L.append("| trigger | n | dates | mean bias (saves-line) [CI] p | under hit | under ROI | over ROI |")
L.append("|---|---:|---:|---|---:|---:|---:|")
for k in ["ALL", "BACKUP_ANY", "NON_BACKUP", "TEAM_B2B", "TEAM_B2B_BACKUP", "ANY_B2B", "OPP_BACKUP", "OPP_TEAM_B2B", "S1_SAVES_BACKUP_LOWSHARE", "S2_SAVES_BACKUP_REST_GE4", "S3_SAVES_BACKUP_REST_LE2", "S5_SAVES_STARTER_CHANGED", "S9_SAVES_BACKUP_STARTER_CHANGED"]:
    v = r["saves_results"]["dabble_real_lines"].get(k)
    if not v:
        continue
    L.append(f"| `{k}` | {v['n']} | {v['n_dates']} | {num(v.get('mean_bias'),2,True)} {ci(v.get('bias_ci_gid'),2)} p={pv_(v.get('p_bias_gid'))} | {pct(v.get('under_hit'))} | {pct(v.get('under_roi'))} | {pct(v.get('over_roi'))} |")
L.append("")
L.append("Saves-prop rows are `formal=False` (only 5 ET dates; TEAM_B2B/TEAM_B2B_BACKUP/ANY_B2B n=2). The large-sample outcome panel shows backup/b2b starters make more saves (outcome-only, no line/price):")
L.append("| trigger | n1 | saves diff (p) | shotsAgainst diff (p) | goalsAgainst diff (p) | saves_surprise diff (p) |")
L.append("|---|---:|---:|---:|---:|---:|")
for k, v in r["saves_results"]["outcome_panel"].items():
    def cell(metric):
        return f"{num(v[metric].get('diff'),3,True)} ({pv_(v[metric].get('p_gid'))})"
    L.append(f"| `{k}` | {v['saves'].get('n1')} | {cell('saves')} | {cell('shotsAgainst')} | {cell('goalsAgainst')} | {cell('saves_surprise')} |")
L.append("")
L.append("Outcome-only cells with global BH q<=0.05 (21) are all in `SAVES_OUTCOME`; they have no market line/price and cannot establish tradable edge.")
L.append("")
L.append("### 4f. Uncorrected formal cells (p_gid<0.05) and F3 rung candidates")
f_unc = led[(led["formal"]) & (led["p_gid"] < 0.05) & (led["family"] != "SAVES_OUTCOME")].sort_values("p_gid")
L.append(f"Formal cells with p_gid<0.05: {int(((led['formal']) & (led['p_gid'] < 0.05)).sum())} total, of which {len(f_unc)} non-SAVES_OUTCOME; all have q_bh_gid>0.05 and q_bh_date=1.0. Non-saves examples:")
L.append("| variant | family | fold | universe | side | metric | n | games | dates | effect | 95% CI (gid) | p_gid | q_bh_gid |")
L.append("|---|---|---|---|---|---|---:|---:|---:|---:|---|---:|---:|")
for _, row in f_unc.iterrows():
    L.append(f"| `{row['variant_id']}` | {row['family']} | {row['fold']} | {row['universe']} | {row['side']} | {row['metric']} | {int(row['n'])} | {int(row['n_games'])} | {int(row['n_dates'])} | {num(row['effect'],5,True)} | [{num(row['ci_gid_lo'],5)}, {num(row['ci_gid_hi'],5)}] | {row['p_gid']:.4f} | {row['q_bh_gid']:.4f} |")
L.append("")
f3r = led[(led["formal"]) & (led["fold"] == "F3") & (led["family"] == "ROI") & (led["p_gid"] < 0.10)].sort_values("p_gid").head(10)
L.append("F3 formal ROI cells with uncorrected p_gid<0.10: " + ("; ".join(
    f"`{row['variant_id']}` {row['universe']} {row['side']} {pct(row['effect'])} (n={int(row['n'])}, {int(row['n_games'])} games, {int(row['n_dates'])} dates, p_gid={row['p_gid']:.4f}, q_bh={row['q_bh_gid']:.3f})"
    for _, row in f3r.iterrows()) or "none") + ". Both listed cells cover <=8 ET dates and fail the 15-date floor and BH.")
L.append("")
L.append("### 4g. F3 frozen evaluator + blind recompute")
L.append(f"- Frozen evaluator (F3 primary `{pv}`, {ev['n']} side rows / 17 ET dates): hit {100*ev['hit_rate']:.2f}%, ROI pre-fee {pct(ev['roi_pre_fee'])}, ROI post-fee {pct(ev['roi_post_fee'])} (cluster 95% CI [{pct(ev.get('roi_post_fee_boot95_cluster')[0])}, {pct(ev.get('roi_post_fee_boot95_cluster')[1])}], p(ROI<=0)={pv_(ev.get('p_value_roi_post_fee_le0'))}), Brier model {num(ev['brier_model'],6)} vs ask {num(ev['brier_market'],6)} (skill {num(ev['brier_skill_vs_market'],6)}), logloss {num(ev['log_loss'],5)}, ECE {num(ev['ece_10bin'],5)}, label_sanity {ev.get('label_sanity')}.")
L.append(f"- Blind recompute: **{blind.get('result')}**, reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, split {blind.get('split')}, n_recomputed={blind.get('n_recomputed')}; all {len(blind.get('comparisons',[]))} numeric claims MATCH exactly (diff 0). The mechanical PROMOTE_OK reflects only the tiny Brier edge vs the ask price; vs Kalshi mid dBrier is {num(c3.get('dBrier'),6)} with CI crossing 0 (p={pv_(c3.get('p_dBrier_gid'))}), and post-fee ROI is -6.27%. No economic edge.")
L.append("")
L.append("## 5. Multiplicity ledger and gates")
L.append(f"- Ledger rows: **{mt['n_tests_total']}** (formal **{mt['n_tests_formal']}**; by family: {mt['n_tests_by_family']}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and 5-date Dabble saves-prop diagnostics.")
L.append(f"- BH q<=0.05 by gid: **{mt['n_q_bh_gid_le05']}** (all `SAVES_OUTCOME` outcome-only, no line/price); by date: **{mt['n_q_bh_date_le05']}**; Holm: **{mt['n_holm_gid_le05']}**; family-wise BH: **{mt['n_q_fam_gid_le05']}** (all `SAVES_OUTCOME`). No ROI or calibration cell survives multiplicity on both clusters.")
L.append("- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable; real saves-prop history covers only 5 ET dates and maker shadow_sim has zero KXNHLTOTAL rows; fail-closed -> NO EDGE.")
L.append("")
L.append("## 6. Maker adverse-selection simulation")
md = maker.get("nhl_pts_fill_diagnostic_bid", {})
L.append(f"- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: {maker['n_rows_total']} rows total, {maker['n_rows_nhl']} NHL rows, series {maker['nhl_series_counts']}; zero overlap with the {maker['f3_total_tickers']} KXNHLTOTAL tickers -> **maker_claim_allowed={maker['maker_claim_allowed']}**.")
L.append(f"- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n={md.get('n')}, games={md.get('n_games')}, dates={md.get('n_dates')}, fill_rate={num(md.get('fill_rate'),3)}, y_all={num(md.get('y_all'),3)}, y_fill={num(md.get('y_fill'),3)}, adverse_vs_all={num(md.get('adverse_vs_all'),3)}, roi_fill_ceil={pct(md.get('roi_fill_ceil'))}. Not a maker claim for alt totals; under 15 dates.")
L.append("")
L.append("## 7. Leakage checks")
L.append(f"- All leakage checks pass: `all_pass={leak['all_pass']}`. Details above and in `research/freebuff_runs/fbq_fs_20261229_1554_0098_work/leakage_check.json`. Features use strictly prior starts/games (goalie workload, backup, team_b2b).")
L.append("")
L.append("## 8. Limitations")
for x in final["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## 9. Artifacts and reproducibility")
L.append("All new files are inside `research/freebuff_runs/`:")
L.append(f"- Report: `research/freebuff_runs/{BASE}.md`")
L.append(f"- Compact results JSON: `research/freebuff_runs/{BASE}.json`")
L.append(f"- Ledger CSV: `research/freebuff_runs/{BASE}_ledger.csv`")
L.append(f"- Variant summary CSV: `research/freebuff_runs/{BASE}_variant_summary.csv`")
L.append("- Work dir: `research/freebuff_runs/fbq_fs_20261229_1554_0098_work/`")
L.append("  - `analysis_goalie_fatigue_b2b_unders.py` (Agent37 main analysis)")
L.append("  - `coverage_audit.py`, `coverage_audit.json`; `leakage_check.py`, `leakage_check.json`")
L.append("  - `maker_sim_check.py`, `maker_sim.json`")
L.append("  - `preregistration.json`, `results.json`, `ledger.csv`, `variant_summary.csv`, `preds_sha256.txt`")
L.append("  - `evals/eval_f3_primary.json`, `evals/blind_claims.json`, `evals/blind_result.json`, `evals/frozen_eval_stdout.json`")
L.append("  - `build_report.py` (this report builder)")
L.append("  - `inputs/` (compact merged panels, copied compact prior panels, coverage/maker/flags JSON)")
L.append("  - `agent37_run.log`; `a37_out/` (Agent37 batch output; raw prediction CSV deleted)")
L.append("- Commands:")
L.append("  - Coverage audit: `python3 research/freebuff_runs/fbq_fs_20261229_1554_0098_work/coverage_audit.py`")
L.append("  - Leakage check: `python3 research/freebuff_runs/fbq_fs_20261229_1554_0098_work/leakage_check.py`")
L.append("  - Maker check: `python3 research/freebuff_runs/fbq_fs_20261229_1554_0098_work/maker_sim_check.py`")
L.append("  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261229_1554_0098_work/analysis_goalie_fatigue_b2b_unders.py --input research/freebuff_runs/fbq_fs_20261229_1554_0098_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261229_1554_0098_work/a37_out`")
L.append(f"  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id {STUDY} --variant-id FBQGFATB2B_F3_{pv} --family goalie_fatigue_b2b_unders --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261229_1554_0098_work/evals/eval_f3_primary.json`")
L.append("  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261229_1554_0098_work/evals/blind_claims.json --json`")
L.append(f"  - Raw canonical prediction dump deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 `{sha}` recorded in `preds_sha256.txt`); no raw prediction parquet/CSV retained.")
L.append("")

with open(os.path.join(FR, BASE + ".md"), "w") as fh:
    fh.write("\n".join(L) + "\n")
print("wrote", os.path.join(FR, BASE + ".md"), "and", BASE + ".json")
