#!/usr/bin/env python3
"""Assemble final compact JSON, CSV copies, and markdown report for FBQ-FS-20261228-2351-0050."""
import json, math, os, shutil
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas as pd, numpy as np

ROOT = "/workspace/master-betting"
FR = os.path.join(ROOT, "research", "freebuff_runs")
W = os.path.join(FR, "fbq_fs_20261228_2351_0050_work")
STUDY = "FBQ-FS-20261228-2351-0050"
BASE = "FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders"
ET = ZoneInfo("America/New_York")

j = json.load(open(os.path.join(W, "results.json")))
ev = json.load(open(os.path.join(W, "evals", "eval_f3_primary.json")))
blind = json.load(open(os.path.join(W, "evals", "blind_result.json")))
leak = json.load(open(os.path.join(W, "leakage_check.json")))
sha = open(os.path.join(W, "preds_sha256.txt")).read().strip().split()[0]
led = pd.read_csv(os.path.join(W, "ledger.csv"))
vsum = pd.read_csv(os.path.join(W, "variant_summary.csv"))
maker = j["maker_sim"]

VARIANT_IDS = [v["id"] for v in j["variants"]]
VDESC = {v["id"]: v["description"] for v in j["variants"]}
PRIMARY = j["primary_variant"]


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


def pctu(x, nd=2):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not math.isfinite(v):
            return "NA"
        return f"{v*100:.{nd}f}%"
    except Exception:
        return "NA"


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


def ci(c, nd=3):
    if not c or c[0] is None or c[1] is None:
        return "[NA, NA]"
    return f"[{num(c[0],nd)},{num(c[1],nd)}]"


def cipct(c, nd=2):
    if not c or c[0] is None or c[1] is None:
        return "[NA, NA]"
    return f"[{pct(c[0],nd)},{pct(c[1],nd)}]"


def pv(x):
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
        return j["f3_results"]["variants"][vid]
    return j["hist_results"]["folds"][fold]["variants"][vid]


# ---------------- final JSON
final = dict(j)
final["study"] = STUDY
final["finalized"] = datetime.now(ET).isoformat(timespec="seconds")
final["frozen_evaluator"] = {
    "preds_rows": ev["metrics"]["n"],
    "variant": f"FBQGFATB2B_F3_{PRIMARY}",
    "n_dates": 17,
    "preds_sha256": sha,
    "raw_preds_deleted": True,
    "metrics": {k: ev["metrics"].get(k) for k in [
        "n", "n_priced", "hit_rate", "roi_pre_fee", "roi_post_fee",
        "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0", "brier_model",
        "brier_market", "brier_skill_vs_market", "log_loss", "ece_10bin",
        "avg_clv", "label_sanity"]},
    "eval_json": "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/evals/eval_f3_primary.json",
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
    "blind_result_json": "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/evals/blind_result.json",
}
final["leakage_checks"] = leak
final["limitations"] = [
    "Historical F1/F2 have no real Kalshi alt-rung asks/mid; only B1_market_close (real-vig closing totals/over) and real sportsbook alternate_totals best decimal odds/fair consensus are available, so the strict dual-baseline (B1_market_close AND Kalshi mid) cannot be verified and EDGE/DEPLOYABLE_FIX is never certified (fail-closed).",
    "F3 Dec-2026 KXNHLTOTAL real-ask panel is small: 129 games / 17 ET dates; primary trigger spans 24 games / 11 ET dates (F1 246 games, F2 266 games; F3 below 15-date minimum for a certified trigger edge). Above/below-main rung subsets can be very small.",
    "Real saves-prop lines/prices exist only on the Dabble board (Nov 10-14 2026 ET, 5 ET dates, 60 matched starter props, 35 games); quote_time_log has no saves series, and odds_api_historical/odds_hist have no goaltender saves market. Therefore saves-prop OOS ROI is diagnostic only and cannot be certified (5 dates < 15-date gate).",
    "The large-sample saves outcome panel (6,470 starter appearances, 3,235 games, 429 dates) has no market line/price, so the backup/b2b 'more saves' effect is outcome-only and cannot be converted to a priced under/over ROI on its own. Global BH q is 0.053-0.074 (not <=0.05); only family-wise BH within the SAVES_OUTCOME family is <=0.05.",
    "Near-miss ROI rows are an ex-post diagnostic subset (|actual total - line| = 0.5); both over and under ROI are inflated by outcome-dependent line selection and cross-book best-price selection, so those rows are marked formal=False and are NOT tradable or EDGE evidence. Only near-miss shares and hit rates by trigger group are informative.",
    "Historical 2024-25/2025-26 real alt odds came from fbq797_nhl_alts_raw.parquet (4-7 books; latest pre-tip snapshot per book, best price across books, half-integer lines only); 2023-24 has no alt odds so F1 training uses B1 close-anchor residual distribution only.",
    "2023-24 goalie workload uses team_games.pkl goalie/goalie_sa reconstruction (no 2023-24 goalie_games JSON cache); F1 train sees a somewhat wider high-shot tail (documented limitation).",
    "shadow_sim.parquet contains zero KXNHLTOTAL rows; fill-conditional maker adverse selection cannot be evaluated for this target panel and no maker ROI/EDGE claim is made. Diagnostic on available KXNHLPTS shadow legs (6 dates) is not a maker claim.",
    "Blind recompute returns PROMOTE_OK mechanically because brier_skill_vs_market vs the ask price is +0.00028 (>0); vs Kalshi mid the model dBrier is +0.000008 with 95% CI crossing 0 (p=0.46) and post-fee ROI is -6.27%, so this is not an economic edge.",
    "No SQLite/database was opened; no translated_main_fair rows used; no live model code edited; no bets or APIs; no git commit/push; data cutoff <= 2026-12-26 enforced on every panel.",
]
final["artifacts"] = {
    "report_md": f"research/freebuff_runs/{BASE}.md",
    "results_json": f"research/freebuff_runs/{BASE}.json",
    "ledger_csv": f"research/freebuff_runs/{BASE}_ledger.csv",
    "variant_summary_csv": f"research/freebuff_runs/{BASE}_variant_summary.csv",
    "work_dir": "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/",
    "analysis_script": "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/analysis_goalie_fatigue_b2b_unders.py",
    "build_panels_reference": "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/build_panels_reference.py (original panel build script from prior 0026 attempt; inputs copied unchanged)",
    "leakage_check_py": "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/leakage_check.py",
    "leakage_check_json": "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/leakage_check.json",
    "evals_dir": "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/evals/",
    "inputs_dir": "research/freebuff_runs/fbq_fs_20261228_2351_0050_work/inputs/",
}
final = clean(final)
with open(os.path.join(FR, BASE + ".json"), "w") as fh:
    json.dump(final, fh, indent=2, allow_nan=False, default=str)
shutil.copy2(os.path.join(W, "ledger.csv"), os.path.join(FR, BASE + "_ledger.csv"))
shutil.copy2(os.path.join(W, "variant_summary.csv"), os.path.join(FR, BASE + "_variant_summary.csv"))

# ---------------- markdown
L = []
L.append(f"# {STUDY} — Goalie fatigue / back-to-back unders (NHL team totals + saves props)")
L.append("")
L.append("**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**")
L.append(f"**Generated:** {final['finalized']}  |  **Seed:** {j['seed']}  |  **Bootstrap B:** {j['bootstrap_B']}  |  **Primary variant:** `{PRIMARY}`")
L.append("")
L.append("Scope: hypothesis family `goalie_fatigue_b2b_unders` (NHL only). Tests whether backup / back-to-back goalie spots shift NHL team totals (real sportsbook alternate-total odds 2024-26 and Dec-2026 KXNHLTOTAL real Kalshi asks) and goalie saves props (real Dabble board lines Nov 2026 + large-sample saves outcome panel), including near-miss lines and the inverse UNDER side. Research only: no bets/orders/APIs, no live model edits, no SQLite opened, no git commit/push. All new files were written under `research/freebuff_runs/`.")
L.append("")
L.append("## 1. Bottom line")
L.append(f"- **12 preregistered variants (V0..V11) were tested walk-forward** on real sportsbook alt-total prices (2024-25, 2025-26) and Dec-2026 KXNHLTOTAL real Kalshi asks. Ledger rows: **{j['multiple_testing']['n_tests_total']}** (**{j['multiple_testing']['n_tests_formal']}** formal; by family: {j['multiple_testing']['n_tests_by_family']}). Global BH q<=0.05 by game = **0**, by date = **0**, Holm = **0**. Family-wise BH q<=0.05 = **11**, all in the outcome-only `SAVES_OUTCOME` family (no market line/price).")
L.append("- **Team totals / alt totals: no shift beyond the pregame line.** Primary `V4_team_b2b_backup` (either team on a back-to-back and its starter is a backup) descriptive total-goal diff vs non-trigger is -0.115 (F1, p=0.48), -0.004 (F2, p=0.99), -0.207 (F3, p=0.70); bias vs line diff is -0.20/-0.13/-0.22 (all p>=0.23); under-rate diff is +6.1pp/+2.9pp/+3.4pp (p=0.085/0.39/0.79). Calibration dBrier is ~0 or negative (F1 -0.000291, F2 -4e-06, F3 +8e-06; CIs cross 0). Real-price ROI for the primary is negative in 11 of 12 all/near-main cells (only F1 near-main under +5.9%, p=0.17).")
L.append("- **One uncorrected formal ROI positive:** V2_backup_both F1 all-over +12.7% (n=1,707, 216 games, CI [-1.9%, +28.7%], p=0.043, q_bh=1.0); one other uncorrected formal DESC positive is V2_backup_both F1 diff_total +0.48 (p=0.007, q_bh=0.21). Neither survives multiplicity.")
L.append("- **Near-miss lines and inverse side:** near-miss shares (trigger vs non-trigger) are F1 22.59% vs 23.34%, F2 19.16% vs 19.69%, F3 22.38% vs 19.85%; near-miss over/under hit rates are ~50% both sides. Near-miss ROI subsets are selection-biased (`formal=False`); for F3 the near-miss inverse UNDER is -2.6% (CI [-20.5%, +25.3%]), not positive. F1/F2 near-miss ROI appears inflated on both sides (e.g., F2 primary near-miss over +56.5% and under +26.6%) by outcome-conditioned line selection and cross-book best-price selection, not tradable.")
L.append("- **Saves props:** the large-sample outcome panel (2024-26, 6,470 starter appearances) shows backup / b2b starters make more saves and face more shots: backup_any +0.54 saves / +0.66 SA, team_b2b +0.88 / +1.00, team_b2b_backup +1.15 / +1.31 (p~0.001, global BH q 0.053-0.074; outcome-only, no line/price). Real Dabble saves-prop lines exist only for Nov 10-14 2026 (5 ET dates, 60 matched starter props, 35 games): ALL over hit 56.7%, over ROI +14.6% (p_gid=0.086), under ROI -13.4%; BACKUP_ANY under ROI -3.0%; TEAM_B2B_BACKUP n=2. Diagnostic only (5 dates < 15-date gate), no EDGE claim.")
L.append(f"- **Maker adverse-selection sim was run** (`maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`) but shadow_sim has **zero KXNHLTOTAL rows** (only KXNHLPTS, 564 rows / 6 dates): **maker_claim_allowed=False**; no maker ROI/EDGE claim is made.")
em = ev["metrics"]
L.append(f"- **Frozen evaluator + blind recompute:** F3 primary (V4) 2,264 side rows / 17 ET dates: hit {pctu(em.get('hit_rate'))}, ROI pre-fee {pct(em.get('roi_pre_fee'))}, post-fee {pct(em.get('roi_post_fee'))} (cluster 95% CI {cipct(em.get('roi_post_fee_boot95_cluster'))}, p(ROI<=0)={pv(em.get('p_value_roi_post_fee_le0'))}), Brier model {num(em.get('brier_model'),6)} vs ask {num(em.get('brier_market'),6)} (skill {num(em.get('brier_skill_vs_market'),6)}), logloss {num(em.get('log_loss'),5)}, ECE {num(em.get('ece_10bin'),5)}. Blind recompute: **{blind.get('result')}**, reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, split {blind.get('split')}, all {len(blind.get('comparisons',[]))} numeric claims MATCH exactly (diff 0). The mechanical PROMOTE_OK only reflects the tiny Brier edge vs the ask price; vs Kalshi mid F3 dBrier is +8.04e-06 with CI crossing 0 (p=0.46) and post-fee ROI is -6.27% -> NO EDGE.")
L.append("")
L.append("## 2. Data and coverage (read-only derived files, all data <= 2026-12-26)")
cov = j["data_coverage"]
hc = cov["hist_coverage"]
fc = cov["f3_panel_coverage"]
qc = cov["quote_time_log_le_2026_12_26"]
rc = cov["results_jsonl_le_2026_12_26"]
sc = cov["saves_prop_coverage"]
fv = cov["flags_validation"]
L.append(f"- Historical games: **{hc['rows']:,}** regular-season games, seasons {hc['seasons']}, dates {hc['date_min']}..{hc['date_max']}; closing real-vig anchors `close_tot`/`close_p_over` from `games_analysis.pkl`; zero `translated_main_fair` rows loaded. Flag merge coverage h/a = {hc['flag_merge_h']:.4f}/{hc['flag_merge_a']:.4f}; trigger game counts {hc['trigger_game_counts']}.")
L.append(f"- Real sportsbook alternate-total odds (`fbq797_nhl_alts_raw.parquet`, 4-7 books, latest pre-tip snapshot per book, best decimal price across books, half-integer lines only): **{hc['alt_odds_rows']:,} game-line rows / {hc['alt_odds_games']:,} games** in {hc['alt_odds_seasons']} (2023-24 has no alt odds; used for F1 training via close anchors only).")
L.append(f"- F3 Dec-2026 KXNHLTOTAL from `quote_time_log` (ET slate_date, real asks, spread<=0.05): **{fc['rows']:,} total tickers / {fc['games']} games / {fc['dates']} ET dates ({fc['date_min']}..{fc['date_max']})**; flag merge h/a = {fc['flag_merge_h']:.4f}/{fc['flag_merge_a']:.4f}, date_mismatch={fc['date_mismatch']}, confirmed pre-tip ticker share={fc['conf_pretip_ticker_share']:.4f}. Trigger game counts: {fc['trigger_game_counts']}.")
L.append(f"- **Global F3 audit <= 2026-12-26:** quote_time_log {qc['rows']:,} rows / {qc['legs']:,} legs / {qc['gids']:,} games / {qc['et_dates']} ET dates; results.jsonl {rc['n_rows']:,} rows / {rc['unique_settled_dates']} settled dates; full 15+ date / 23k+ leg gate = **{cov['full_f3_coverage_gate']}**. (Files after 2026-12-26 excluded from analysis.)")
L.append(f"- Saves-prop coverage: Dabble board files {sc['dabble_board_files']}, raw pregame rows {sc['raw_pregame_rows']}, matched starter rows {sc['matched_starter_rows']}, DNP/void rows {sc['dnp_or_void_rows']}, games {sc['games']}, ET dates {sc['et_dates']}; outcome panel rows (2024+) **{sc['outcome_rows_2024plus']:,}**; Kalshi saves series present = {sc['kalshi_saves_series_present']}; historical sportsbook saves odds present = {sc['historical_sportsbook_saves_odds_present']}.")
L.append(f"- Flags validated against `team_goalie_flags.pkl`: overlap {fv['overlap_rows']:,}; backup agree {fv['backup_agree']:.4f} (ref mean {fv['backup_ref_mean']:.4f}, ours {fv['backup_our_mean']:.4f}); team_b2b agree {fv['team_b2b_agree']:.4f}; g_b2b agree {fv['g_b2b_agree']:.4f}.")
L.append("")
L.append("### Leakage / validity checks (all pass)")
L.append(f"- `leakage_check.py` all_pass = **{leak['all_pass']}**.")
L.append(f"- Date cutoff <= 2026-12-26 on every panel: {leak['date_cutoff_le_2026_12_26']['detail']}.")
L.append(f"- F3 ET slate-date joins: {leak['f3_et_slate_date_join']['detail']}; F3 date==sd mismatch = {leak['f3_date_col_equals_sd']['detail']['mismatch']}. No raw UTC `[:10]` slicing on box-score JSON.")
L.append(f"- Causal flags independently recomputed from strictly prior rows (backup modal-starter prior 10, team_b2b prior calendar day, g_b2b prior appearance incl. relief, prev5 shift 1): {leak['causal_flags_prior_only']['detail']}.")
L.append(f"- No synthetic-ask / `translated_main_fair` columns in any input: bad_cols={leak['no_translated_main_fair_columns']['detail']['bad_cols']}.")
L.append(f"- Dabble saves props are pregame snapshots on real ET dates: {leak['dabble_saves_real_pregame']['detail']}.")
L.append("- No `master.db`, `pm.db`, `snapshots.db`, WAL/SHM, or other SQLite opened; no credential files read; no live model code edited; no bets or APIs; no git commit/push.")
L.append("")
L.append("## 3. Variants tested (pre-registered; all counted in ledger)")
L.append("| id | definition | F1/F2/F3 test trigger games |")
L.append("|---|---|---|")
for vid in VARIANT_IDS:
    f1 = getv("F1", vid)["trigger_test_games"]
    f2 = getv("F2", vid)["trigger_test_games"]
    f3 = getv("F3", vid)["trigger_games"]
    L.append(f"| `{vid}` | {VDESC[vid]} | {f1}/{f2}/{f3} |")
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
        cells.append(f"{g} | {num(d.get('diff_total'),3,True)} {ci(d.get('diff_total_ci_gid'),2)} p={pv(d.get('p_diff_total_gid'))} | {num(d.get('diff_bias'),3,True)} ({pv(d.get('p_diff_bias_gid'))})")
    L.append(f"| `{vid}` | " + " | ".join(cells) + " |")
L.append("")
L.append("Primary V4 direction is slightly negative on totals (more UNDER-leaning) but never significant: diff_total -0.115/-0.004/-0.207 and diff_bias -0.203/-0.132/-0.223 across F1/F2/F3. Under-rate diff is +6.1pp (p=0.085) in F1, +2.9pp (p=0.39) F2, +3.4pp (p=0.79) F3. Control V5 (team b2b with normal starter) flips sign in F3 (+1.42 total, p=0.10, 8 games).")
L.append("")
L.append("### 4b. Calibration (Brier / log-loss and ECE) — primary and key variants")
L.append("| fold | variant | n tickers | coef b | Brier baseline | Brier model | dBrier | dBrier 95% CI (gid) | p | ECE baseline | ECE model |")
L.append("|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
for fold in ["F1", "F2"]:
    for vid in ["V1_backup_any", "V2_backup_both", "V3_team_b2b", PRIMARY]:
        c = getv(fold, vid)["calibration_ticker"]
        L.append(f"| {fold} | `{vid}` | {c['n']} | {num(c.get('coef_b'),4)} | {num(c.get('brier_b1'),5)} | {num(c.get('brier_model'),5)} | {c.get('dBrier',0):+.6f} | {ci(c.get('dBrier_ci_gid'),5)} | {pv(c.get('p_dBrier_gid'))} | {num(c.get('ece_b1'),4)} | {num(c.get('ece_model'),4)} |")
for vid in ["V1_backup_any", "V2_backup_both", "V3_team_b2b", PRIMARY]:
    c = getv("F3", vid)["calibration_ticker"]
    L.append(f"| F3 | `{vid}` | {c['n']} | {num(c.get('coef_b'),4)} | {num(c.get('brier_market_mid'),5)} | {num(c.get('brier_model'),5)} | {c.get('dBrier',0):+.6f} | {ci(c.get('dBrier_ci_gid'),5)} | {pv(c.get('p_dBrier_gid'))} | {num(c.get('ece_market_mid'),4)} | {num(c.get('ece_model'),4)} |")
L.append("")
L.append("Real-price calibration comparison (primary V4):")
for fold in ["F1", "F2"]:
    c = getv(fold, PRIMARY)["calibration_real_alt"]
    L.append(f"- {fold} real alt rows (n={c['n']:,}): Brier market consensus {num(c.get('brier_market_consensus'),5)} vs B1 {num(c.get('brier_b1'),5)} vs model {num(c.get('brier_model'),5)}; dBrier_vs_consensus {num(c.get('dBrier_vs_consensus'),6)} CI {ci(c.get('dBrier_ci_gid'),5)}; logloss consensus {num(c.get('logloss_market_consensus'),5)} vs model {num(c.get('logloss_model'),5)}.")
L.append("- F3 KXNHLTOTAL tickers (n=785, primary): Brier Kalshi mid 0.182978 vs model 0.182970; dBrier +8.04e-06 CI [-0.000162, +0.000192] p=0.463; logloss mid 0.548228 vs model 0.548217; ECE mid 0.02073 vs model 0.02046 — no improvement over market mid.")
L.append("")
L.append("### 4c. Out-of-sample real-price ROI (primary V4; OVER and inverse UNDER)")
L.append("Historical F1/F2: real sportsbook best decimal odds, half-integer lines; F3: real Kalshi ask + exact ceil 7% taker fee. `near_main` = |line - main_line| <= 1.0. Cluster bootstrap p is one-sided p(ROI<=0) by game. All cells have BH q=1.0.")
L.append("| fold | universe | side | n | games | dates | hit | ROI | 95% CI (gid) | p (gid) |")
L.append("|---|---|---|---:|---:|---:|---:|---:|---|---:|")
for fold in ["F1", "F2", "F3"]:
    v = getv(fold, PRIMARY)
    for u in ["all", "near_main"]:
        for side in ["over", "under"]:
            msg = v["roi"].get(f"{u}_{side}")
            if not msg:
                continue
            L.append(f"| {fold} | {u} | {side} | {msg['n']} | {msg['n_games']} | {msg['n_dates']} | {num(msg.get('hit'),3)} | {pct(msg.get('roi'))} | [{pct(msg['roi_ci_gid'][0])}, {pct(msg['roi_ci_gid'][1])}] | {pv(msg.get('p_gid'))} |")
L.append("")
L.append("The only uncorrected formal ROI p<0.05 across all variants/folds is V2_backup_both F1 all-over (n=1,707, 216 games, 113 dates, ROI +12.71%, CI [-1.86%, +28.72%], p=0.043, q_bh=1.0); CI crosses 0. F3 primary all-over ROI -4.29% (n=210, 24 games, 11 dates), all-under -3.58%; near-main over -4.40%, under -5.28% — all negative with wide CIs.")
L.append("")
L.append("### 4d. Near-miss lines and inverse side (primary V4; trigger vs non-trigger)")
L.append("| fold | group | n lines | near-miss share | just-miss over | just-make over | near-miss over hit | near-miss over ROI* | near-miss under hit | near-miss under ROI* |")
L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
for fold in ["F1", "F2", "F3"]:
    v = getv(fold, PRIMARY)
    nm = v["near_miss"]
    for grp in ["trigger", "non_trigger"]:
        g = nm.get(grp) or {}
        if not g or g.get("n_lines", 0) == 0:
            continue
        L.append(f"| {fold} | {grp} | {g.get('n_lines')} | {pctu(g.get('near_miss_share'))} | {pctu(g.get('just_miss_over_share'))} | {pctu(g.get('just_make_over_share'))} | {pctu(g.get('near_miss_over_hit'))} | {pct(g.get('near_miss_over_roi'))} | {pctu(g.get('near_miss_under_hit'))} | {pct(g.get('near_miss_under_roi'))} |")
L.append("")
L.append("*Near-miss ROI is an ex-post outcome-conditioned subset diagnostic (`formal=False`): both OVER and UNDER sides are inflated by selecting lines that finished within 0.5 goals of the total and by cross-book best-price selection; it is NOT tradable or EDGE evidence. Near-miss OVER/UNDER hit rates are ~50% in every group and fold; F3 near-miss inverse UNDER ROI is -2.6% (CI [-20.5%, +25.3%]), not positive.")
L.append("")
L.append("### 4e. F3 confirmed pre-tip secondary check (primary V4)")
L.append(f"- {json.dumps(j['f3_results'].get('confirmed_pretip_primary'))}")
L.append("")
L.append("### 4f. Saves props — large-sample outcome panel + real Dabble lines")
L.append("Large-sample outcome panel (2024-26, 6,470 starter appearances, 3,235 games, 429 dates; no line/price available):")
L.append("| trigger | n1 | saves diff [CI] p | shotsAgainst diff [CI] p | goalsAgainst diff [CI] p | saves_surprise diff [CI] p |")
L.append("|---|---:|---|---|---|---|")
for k, v in j["saves_results"]["outcome_panel"].items():
    def cell(m):
        x = v[m]
        return f"{num(x.get('diff'),3,True)} {ci(x.get('ci_gid'),2)} p={pv(x.get('p_gid'))}"
    L.append(f"| `{k}` | {v['saves']['n1']} | {cell('saves')} | {cell('shotsAgainst')} | {cell('goalsAgainst')} | {cell('saves_surprise')} |")
L.append("")
L.append(f"Real Dabble saves-prop lines ({sc['et_dates']}, {sc['matched_starter_rows']} matched starter props, {sc['games']} games; decimal odds, no Kalshi fee): ALL mean bias actual-line {num(j['saves_results']['dabble_real_lines']['summary']['mean_bias_saves_minus_line'],3,True)}, over hit {pctu(j['saves_results']['dabble_real_lines']['summary']['over_hit_rate'])}, under ROI {pct(j['saves_results']['dabble_real_lines']['summary']['mean_under_roi'])}, over ROI {pct(j['saves_results']['dabble_real_lines']['summary']['mean_over_roi'])}.")
L.append("| trigger | n | n dates | mean bias (saves-line) [CI] p | under hit | under ROI | over ROI |")
L.append("|---|---:|---:|---|---:|---:|---:|")
for k in ["ALL", "BACKUP_ANY", "NON_BACKUP", "TEAM_B2B", "TEAM_B2B_BACKUP", "ANY_B2B", "OPP_BACKUP"]:
    v = j["saves_results"]["dabble_real_lines"].get(k)
    if not v:
        continue
    L.append(f"| `{k}` | {v['n']} | {v['n_dates']} | {num(v.get('mean_bias'),2,True)} {ci(v.get('bias_ci_gid'),2)} p={pv(v.get('p_bias_gid'))} | {pctu(v.get('under_hit'))} | {pct(v.get('under_roi'))} | {pct(v.get('over_roi'))} |")
L.append("")
L.append("Saves-prop rows are `formal=False` (only 5 ET dates; TEAM_B2B/TEAM_B2B_BACKUP/ANY_B2B n=2). The large-sample outcome panel shows backup/b2b starters make more saves, but that is outcome-only with no line/price, and the tiny real prop panel shows no reliable under/over edge.")
L.append("")
L.append("### 4g. F3 frozen evaluator + blind recompute")
L.append(f"- Frozen evaluator (F3 primary V4, 2,264 side rows / 17 ET dates): hit {pctu(em.get('hit_rate'))}, ROI pre-fee {pct(em.get('roi_pre_fee'))}, ROI post-fee {pct(em.get('roi_post_fee'))} (cluster 95% CI {cipct(em.get('roi_post_fee_boot95_cluster'))}, p(ROI<=0)={pv(em.get('p_value_roi_post_fee_le0'))}), Brier model {num(em.get('brier_model'),6)} vs ask {num(em.get('brier_market'),6)} (skill {num(em.get('brier_skill_vs_market'),6)}), logloss {num(em.get('log_loss'),5)}, ECE {num(em.get('ece_10bin'),5)}, label_sanity {em.get('label_sanity')}.")
L.append(f"- Blind recompute: **{blind.get('result')}**, reproduction_ok={blind.get('reproduction_ok')}, promotion_edge={blind.get('promotion_edge')}, split {blind.get('split')}, n_recomputed={blind.get('n_recomputed')}; all {len(blind.get('comparisons',[]))} numeric claims MATCH exactly (diff 0). Mechanical PROMOTE_OK reflects only the tiny Brier edge vs ask price; vs Kalshi mid dBrier is +8.04e-06 with CI crossing 0 (p=0.46), and post-fee ROI is -6.27%.")
L.append("")
L.append("## 5. Multiplicity ledger and gates")
mt = j["multiple_testing"]
L.append(f"- Ledger rows: **{mt['n_tests_total']}** (formal **{mt['n_tests_formal']}**; by family: {mt['n_tests_by_family']}). Non-formal rows are low-support cells (n<20 or <10 games), ex-post near-miss diagnostics, and the 5-date Dabble saves-prop diagnostics.")
L.append(f"- BH q<=0.05 by gid: **{mt['n_q_bh_gid_le05']}**; by date: **{mt['n_q_bh_date_le05']}**; Holm: **{mt['n_holm_gid_le05']}**; family-wise BH: **{mt['n_q_fam_gid_le05']}** (all 11 are `SAVES_OUTCOME` outcome-only cells with no line/price; global q_bh 0.053-0.074). Formal cells with uncorrected p_gid<0.05 are listed in 4c/4a/4f; all have q_bh=1.0 or >0.05.")
L.append("- Gates: **EDGE=False**, **DEPLOYABLE_FIX=False**, verdict **NO EDGE**. Strict gate requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered 95% CI > 0, BH q<=0.05) AND positive net-of-fee F3 real-ask ROI (15+ ET dates, clustered 95% CI > 0, BH q<=0.05). Historical Kalshi mid is absent locally (quote_time_log starts Dec-2026), so F1/F2 Kalshi-mid baseline is unverifiable; real saves-prop history covers only 5 ET dates and maker shadow_sim has zero KXNHLTOTAL rows; fail-closed -> NO EDGE.")
L.append("")
L.append("## 6. Maker adverse-selection simulation")
L.append(f"- Ran `maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet`: {maker['n_rows_total']} rows total, {maker['n_rows_nhl']} NHL rows, series {maker['nhl_series_counts']}; zero overlap with the {maker['f3_total_tickers']} KXNHLTOTAL tickers -> **maker_claim_allowed={maker['maker_claim_allowed']}**.")
if maker.get("nhl_pts_fill_diagnostic_bid"):
    d = maker["nhl_pts_fill_diagnostic_bid"]
    L.append(f"- Diagnostic only on available KXNHLPTS shadow legs (bid, fill-conditional): n={d.get('n',0):.0f}, games={d.get('n_games',0):.0f}, dates={d.get('n_dates',0):.0f}, fill_rate={num(d.get('fill_rate'),3)}, y_all={num(d.get('y_all'),3)}, y_fill={num(d.get('y_fill'),3)}, adverse_vs_all={num(d.get('adverse_vs_all'),3)}, roi_fill_ceil={pct(d.get('roi_fill_ceil'))}. Not a maker claim for alt totals; under 15 dates.")
L.append("")
L.append("## 7. Why it missed / Next hypothesis")
L.append("- **Why it missed:** the team-total effect of backup / back-to-back goalie spots is tiny relative to hockey total variance and is already embedded in the real total/alt-total price; point estimates are slightly UNDER-leaning but unstable and insignificant across seasons; real-price ROI is negative after vig/fee; F3 primary triggers cover only 24 games / 11 ET dates (below the 15-date gate). The saves-prop effect (backup/b2b starters make ~+0.5 to +1.3 more saves) is real in outcome data but has no historical real market line/price to trade against (only 5 Dabble dates), and the small Dabble panel shows no reliable under/over edge.")
L.append("- **Next hypothesis:** (1) build a longer real saves-prop market panel (or Kalshi/other book saves series) and test backup/b2b vs pregame saves line with proper dual baseline; (2) test cross-market relative value (team total UNDER + goalie saves OVER) when a backup starter on a back-to-back is confirmed pre-tip; (3) keep shadow maker simulation for KXNHLTOTAL once shadow rows exist; (4) any further team-total variants must wait for a larger F3 window (15+ trigger dates).")
L.append("")
L.append("## 8. Limitations")
for x in final["limitations"]:
    L.append(f"- {x}")
L.append("")
L.append("## 9. Artifacts and reproducibility")
L.append("All new files are inside `research/freebuff_runs/`:")
L.append("")
L.append(f"- Report: `research/freebuff_runs/{BASE}.md`")
L.append(f"- Compact results JSON: `research/freebuff_runs/{BASE}.json`")
L.append(f"- Ledger CSV: `research/freebuff_runs/{BASE}_ledger.csv`")
L.append(f"- Variant summary CSV: `research/freebuff_runs/{BASE}_variant_summary.csv`")
L.append("- Work dir: `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/analysis_goalie_fatigue_b2b_unders.py` (Agent37 main analysis)")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/build_panels_reference.py` (original panel-build script from prior 0026 attempt; inputs copied unchanged)")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/leakage_check.py`, `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/leakage_check.json`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/results.json`, `ledger.csv`, `variant_summary.csv`, `build_report.py`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/agent37_run.log`, `agent37_run2.log`, `agent37_stdout.log`, `preds_sha256.txt`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/evals/eval_f3_primary.json`, `blind_claims.json`, `blind_result.json`, `frozen_eval_stdout.json`")
L.append("  - `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/inputs/` (copied compact panels + coverage_audit.json + maker_sim.json + flags_validation.json)")
L.append("- Commands:")
L.append("  - Leakage/validity check: `python3 research/freebuff_runs/fbq_fs_20261228_2351_0050_work/leakage_check.py`")
L.append("  - Full compute on Agent37: `python3 research/agent37_fleet/agent37_runner.py run-batch --script research/freebuff_runs/fbq_fs_20261228_2351_0050_work/analysis_goalie_fatigue_b2b_unders.py --input research/freebuff_runs/fbq_fs_20261228_2351_0050_work/inputs --pip numpy --pip pandas --pip pyarrow --memory 8 --type performance --timeout 1800 --output-dir research/freebuff_runs/fbq_fs_20261228_2351_0050_work/a37_out2`")
L.append("  - Frozen eval (primary): `python3 research/freebuff_runs/frozen_evaluator.py eval --preds <temporary f3 side-level dump> --study-id FBQ-FS-20261228-2351-0050 --variant-id FBQGFATB2B_F3_V4_team_b2b_backup --family goalie_fatigue_b2b_unders --status discard --liquidity taker --stake dollar --bootstrap 2000 --out research/freebuff_runs/fbq_fs_20261228_2351_0050_work/evals/eval_f3_primary.json`")
L.append("  - Blind recompute: `python3 research/freebuff_runs/blind_recompute.py --preds <temporary f3 side-level dump> --claimed research/freebuff_runs/fbq_fs_20261228_2351_0050_work/evals/blind_claims.json --json`")
L.append(f"  - Raw canonical prediction dump was deleted after frozen_evaluator and blind_recompute per disk hygiene (sha256 `{sha}` recorded in `research/freebuff_runs/fbq_fs_20261228_2351_0050_work/preds_sha256.txt`); no raw prediction parquet/CSV retained in study outputs.")
L.append("")
open(os.path.join(FR, BASE + ".md"), "w").write("\n".join(L) + "\n")
print("WROTE", os.path.join(FR, BASE + ".md"), len(L), "lines")
print("WROTE", os.path.join(FR, BASE + ".json"))
