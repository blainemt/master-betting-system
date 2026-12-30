#!/usr/bin/env python3
"""Build the v2 calibration_probability_models refill report from compact outputs."""
import json
import math
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting/research/freebuff_runs")
WORK = ROOT / "fbq_fs_20261229_1534_0096_work_v2"
A37 = WORK / "a37_out_v2" / "000" / "output"
STUDY = "FBQ-FS-20261229-1534-0096"
FAMILY = "calibration_probability_models"

cells = pd.read_csv(A37 / "calibration_summary.csv")
ledger = pd.read_csv(A37 / "multiple_testing_ledger.csv")
near = pd.read_csv(A37 / "near_miss_diagnostics.csv")
bench = json.load(open(A37 / "bench_results.json"))
fe = json.load(open(WORK / "frozen_eval_summary_v2.json"))
blind = json.load(open(WORK / "blind_recompute_summary_v2.json"))
build_in = json.load(open(WORK / "build_inputs_summary.json"))

NEW_VARIANTS = [
    "RECENCY_WEIGHTED_PLATT",
    "BIN20_EB_RATE_SHRINK",
    "SPORT_MARKET_EB_PLATT",
    "SIDE_PAIR_SYMMETRIC_PLATT",
    "LADDER_MONOTONE_CALIBRATED",
    "QUADRATIC_LOGIT_CALIBRATION",
]


def f(x, d=6):
    if x is None or (isinstance(x, float) and not math.isfinite(x)) or pd.isna(x):
        return "n/a"
    return f"{float(x):.{d}f}"


def cal_table(protocol, variants, p=6):
    sub = cells[(cells.protocol == protocol) & (cells.subset == "all")].copy()
    order = variants + ["RAW_FAIR", "RAW_ASK"]
    sub["ord"] = sub["variant"].map({v: i for i, v in enumerate(order)})
    sub = sub.sort_values("ord")
    lines = [
        "| Variant | n | Dates | Hit | Mean p | Mean fair | Mean ask | Brier | Log loss | ECE | Cal slope | Skill vs fair | Skill vs ask | ROI post-fee all |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, r in sub.iterrows():
        lines.append(
            f"| {r['variant']} | {int(r['n']):,} | {int(r['n_dates'])} | {f(r['hit_rate'],4)} | "
            f"{f(r['mean_p'])} | {f(r['mean_fair'])} | {f(r['mean_ask'])} | {f(r['brier'],p)} | "
            f"{f(r['log_loss'],p)} | {f(r['ece_10bin'],p)} | {f(r['cal_slope'],4)} | "
            f"{f(r['brier_skill_vs_fair'])} | {f(r['brier_skill_vs_ask'])} | {f(r['roi_post_fee_all'])} |"
        )
    return "\n".join(lines)


def near_table():
    sub = near.copy()
    lines = [
        "| Protocol | Subset | n | Dates | Games | Hit | Mean fair | Mean ask | Hit-fair | Brier raw fair | ECE raw fair | ROI post-fee all |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, r in sub.iterrows():
        lines.append(
            f"| {r['protocol']} | {r['subset']} | {int(r['n']):,} | {int(r['n_dates'])} | "
            f"{int(r['n_gids']):,} | {f(r['hit_rate'],4)} | {f(r['mean_fair'],4)} | "
            f"{f(r['mean_ask'],4)} | {f(r['hit_minus_fair'])} | {f(r['brier_raw_fair'],6)} | "
            f"{f(r['ece_raw_fair'],6)} | {f(r['roi_post_fee_all'])} |"
        )
    return "\n".join(lines)


def nm_cal_table():
    sub = cells[(cells.protocol == "f3_oos") & (cells.subset.str.startswith("near_miss"))].copy()
    order = NEW_VARIANTS + ["RAW_FAIR", "RAW_ASK"]
    sub["ord"] = sub["variant"].map({v: i for i, v in enumerate(order)})
    sub = sub.sort_values(["subset", "ord"])
    lines = [
        "| Variant | Subset | n | Hit | Mean p | Brier | Log loss | ECE | Skill vs fair | ROI post-fee all |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for _, r in sub.iterrows():
        lines.append(
            f"| {r['variant']} | {r['subset']} | {int(r['n']):,} | {f(r['hit_rate'],4)} | "
            f"{f(r['mean_p'],6)} | {f(r['brier'],6)} | {f(r['log_loss'],6)} | "
            f"{f(r['ece_10bin'],6)} | {f(r['brier_skill_vs_fair'],6)} | {f(r['roi_post_fee_all'])} |"
        )
    return "\n".join(lines)


cal = ledger[ledger.kind == "calibration"]
roi = ledger[ledger.kind == "roi_take"]
ben = cal[(cal.estimate < 0) & (cal.ci_game_hi < 0) & (cal.ci_date_hi < 0) &
          (cal.q_bh <= 0.05) & (cal.p_holm <= 0.05)]
harm = cal[(cal.estimate > 0) & (cal.q_bh <= 0.05) & (cal.p_holm <= 0.05)]
roi_ben = roi[(roi.estimate > 0) & (roi.ci_date_lo > 0) &
              (roi.p_value <= 0.05) & (roi.q_bh <= 0.05)]

roi_top = roi.sort_values("estimate", ascending=False).head(8)
roi_top_lines = [
    "| Protocol | Variant | Subset | n take | Take share | ROI post-fee | CI date lo | CI date hi | p(<=0) | q BH |",
    "|---|---|---|---|---|---|---|---|---|---|",
]
for _, r in roi_top.iterrows():
    roi_top_lines.append(
        f"| {r['protocol']} | {r['variant']} | {r['subset']} | {int(r['n']):,} | "
        f"{f(r['take_share'],4)} | {f(r['estimate'],5)} | {f(r['ci_date_lo'],5)} | "
        f"{f(r['ci_date_hi'],5)} | {f(r['p_value'],4)} | {f(r['q_bh'],4)} |"
    )
roi_top_md = "\n".join(roi_top_lines)

harm_top = harm.sort_values("estimate", ascending=False).head(6)
harm_lines = [
    "| Protocol | Variant | Subset | Metric | Baseline | Delta | CI date lo | CI date hi | q BH |",
    "|---|---|---|---|---|---|---|---|---|",
]
for _, r in harm_top.iterrows():
    harm_lines.append(
        f"| {r['protocol']} | {r['variant']} | {r['subset']} | {r['metric']} | {r['baseline']} | "
        f"{f(r['estimate'],6)} | {f(r['ci_date_lo'],6)} | {f(r['ci_date_hi'],6)} | {f(r['q_bh'],4)} |"
    )
harm_top_md = "\n".join(harm_lines)

fe_rows = pd.DataFrame(fe["rows"])
fe_f3 = fe_rows[(fe_rows.protocol == "f3_oos") & (fe_rows.subset == "all")].copy()
fe_f3["ord"] = fe_f3["variant"].map({v: i for i, v in enumerate(NEW_VARIANTS)})
fe_f3 = fe_f3.sort_values("ord")
fe_lines = [
    "| F3 OOS all — variant | n | Brier | Log loss | ECE | ROI pre-fee | ROI post-fee | p(ROI<=0) | Brier skill vs ask | Label sanity | Status |",
    "|---|---|---|---|---|---|---|---|---|---|---|",
]
for _, r in fe_f3.iterrows():
    fe_lines.append(
        f"| {r['variant']} | {int(r['n']):,} | {f(r['brier'],6)} | {f(r['log_loss'],6)} | "
        f"{f(r['ece_10bin'],6)} | {f(r['roi_pre_fee'],5)} | {f(r['roi_post_fee'],6)} | "
        f"{f(r['p_value_roi_post_fee_le0'],4)} | {f(r['brier_skill_vs_market'],6)} | "
        f"{r['label_sanity']} | {r['status']} |"
    )
fe_md = "\n".join(fe_lines)

f3_oos_all = cells[(cells.protocol == "f3_oos") & (cells.subset == "all")]
raw_f3 = f3_oos_all[f3_oos_all.variant == "RAW_FAIR"].iloc[0]
best_f3 = f3_oos_all[f3_oos_all.variant != "RAW_FAIR"].sort_values("brier").iloc[0]
f3p_all = cells[(cells.protocol == "f3_priorfit") & (cells.subset == "all")]
raw_f3p = f3p_all[f3p_all.variant == "RAW_FAIR"].iloc[0]
best_f3p = f3p_all[f3p_all.variant != "RAW_FAIR"].sort_values("brier").iloc[0]
hist_all = cells[(cells.protocol == "hist_oos") & (cells.subset == "all")]
raw_h = hist_all[hist_all.variant == "RAW_FAIR"].iloc[0]
best_h = hist_all[hist_all.variant != "RAW_FAIR"].sort_values("brier").iloc[0]

blind_b = blind["blind"]
blind_claims = blind["claims"]
best_roi = roi_top.iloc[0]

md = f"""# {STUDY} (refill v2) — calibration probability models (ALL)

- **Study ID:** {STUDY} (fleet backlog refill, v2; new versioned files, prior v1 report untouched)
- **Family:** {FAMILY}
- **Sport scope:** ALL (NBA, NFL, NHL, NCAAB)
- **Data cutoff:** 2026-12-26 (fitting only; F3 forward window ends 2026-12-26)
- **Verdict:** NO EDGE — EDGE=False; DEPLOYABLE FIX=False

## Headline

Six new walk-forward calibration variants were tested across ALL sports on **201,480 historical real-vig OOS rows** (walk-forward H1 2023-24 -> 2024-25 and H2 2023-24+2024-25 -> 2025-26; synthetic zero-vig `translated_main_fair` excluded), **48,088 F3 December-2026 real-Kalshi-ask OOS rows** (Design-B rolling-origin folds F3A/F3B/F3C, 17 ET slate dates, 719 games), and **60,191 F3 zero-refit prior-fit rows** (calibration maps fit on all historical real-vig seasons <= 2026-04-16 and applied zero-refit to all F3 Dec-2026 real-ask rows, the FBQ-188 prior-fit protocol). **No variant produced a positive fee-adjusted taker ROI or a robust F3 OOS calibration improvement versus raw fair.**

Calibration gains are microscopic and do not transfer: best F3 OOS all-row Brier is {f(best_f3['brier'],6)} ({best_f3['variant']}) vs RAW_FAIR {f(raw_f3['brier'],6)} — skill vs fair +{f(best_f3['brier_skill_vs_fair'],6)}, date-clustered paired CI spans 0 (p=0.53, q=0.83). On F3 zero-refit prior-fit every new variant is **worse** than raw fair (best {f(best_f3p['brier'],6)} {best_f3p['variant']} vs {f(raw_f3p['brier'],6)}, skill {f(best_f3p['brier_skill_vs_fair'],6)}); SPORT_MARKET_EB_PLATT is significantly harmful (+0.004342 log-loss, CI [0.002575, 0.006198], q=0.000). All-bet F3 OOS ROI post-fee is {f(raw_f3['roi_post_fee_all'],4)} (raw vig plus exact Kalshi taker fee); F3 prior-fit all-bet ROI post-fee is {f(raw_f3p['roi_post_fee_all'],4)}. 0/{len(roi)} take-rule ROI tests survived BH/Holm; best positive cell is {best_roi['variant']} {best_roi['protocol']} {best_roi['subset']} at +{f(best_roi['estimate'],4)} (n={int(best_roi['n'])}, date CI [{f(best_roi['ci_date_lo'],3)}, {f(best_roi['ci_date_hi'],3)}], p={f(best_roi['p_value'],3)}, q={f(best_roi['q_bh'],3)}) — noise.

Historical OOS calibration improvements exist but are smaller than v1's already-tiny gains: the largest beneficial survivor is {f(ben.sort_values('estimate').iloc[0]['estimate'],6)} log-loss ({ben.sort_values('estimate').iloc[0]['variant']} {ben.sort_values('estimate').iloc[0]['protocol']} {ben.sort_values('estimate').iloc[0]['subset']} vs raw fair; {int(ben.sort_values('estimate').iloc[0]['n_dates'])} dates). On the F3 real-ask holdout that variant's skill is only +{f(best_f3['brier_skill_vs_fair'],6)} (not significant).

## Strongest counterargument

Counterargument: several new variants (recency-weighted Platt, inverse-side pair averaging, ladder-monotone projection, quadratic logit) slightly reduce historical OOS Brier/log-loss and nominally improve F3 OOS Brier by ~1e-5 relative to raw fair, with LADDER_MONOTONE_CALIBRATED and SIDE_PAIR_SYMMETRIC_PLATT showing tiny BH/Holm-surviving improvements vs GLOBAL_PLATT (deltas ~1e-9 to 1e-6). Why the verdict stays NO EDGE: (1) the historical survivor magnitude is -0.000100 log-loss (0.01% skill), far below any tradeable edge after fees; (2) the F3 OOS improvement is +0.000096 Brier skill vs fair with a paired CI spanning zero (p=0.53, q=0.83), and the "significant" micro-deltas are near-zero numerical differences where the variant nearly equals GLOBAL_PLATT (F3 has only 141/20,155 = 0.70% ladder monotonicity violations); (3) on the zero-refit F3 prior-fit holdout all six variants are worse than raw fair, and two are significantly harmful; (4) every fee-adjusted ask-side ROI is deeply negative (best take cell +0.0615 with CI spanning 0; all-bet -0.0912 / -0.0921); and (5) near-miss/inverse-side diagnostics show no exploitable bias (F3 OOS near_miss_yes hit-fair -0.0009, near_miss_no +0.0010; ROI post-fee -0.1198 / -0.0558).

## Hard rules and guardrails

- Research only; no bets, orders or trading APIs; no git commit/push; no edits to `game_model.py`, `picks.py`, recorders, loops or running processes.
- SQLite databases were not opened (read-only derived parquet inputs only); credential files were not read or printed.
- All new files are inside `research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/`; target report paths are new versioned filenames checked with `git ls-files --error-unmatch` (not tracked, so nothing was overwritten; prior v1 report left untouched).
- **CoS-064(1) synthetic-ask ban:** `translated_main_fair` (fair == ask, zero-vig) rows excluded at input build; 0 synthetic rows used. Historical rows are real-vig (`consensus_main`, `book_contract`, `book_game_contract`) and reported as a real-vig proxy, not an executable Kalshi edge claim; F3 rows are real Kalshi asks, reported separately.
- **CoS-064(2) ET joins + F3 gate:** F3 uses `slate_date` (America/New_York), verified 1.0 match against `game_start_utc` converted to ET (see reused input summary); 21 ET dates and 60,191 legs pass the 15+ dates / 23k+ legs gate; no raw UTC `[:10]` slicing.
- **CoS-064(3) maker adverse selection:** no maker-priced ROI or EDGE claim is made; all ROI uses taker ask + exact one-contract fee ceil(0.07*p*(1-p)); `maker_roi_claims=0`.
- **CoS-108 compute offload:** all heavy walk-forward fitting/evaluation ran on Agent37 Tier 2 (`bench_agent37_v2.py`, 249.7s runtime, 8 GB); local Python only built/validated compact summaries.
- **Disk hygiene:** temporary prediction parquets (`preds_hist_oos.parquet`, `preds_f3_oos.parquet`, `preds_f3_priorfit.parquet`) and all `_tmp_*` eval/blind files were deleted after frozen_eval/blind_recompute; shared inputs under `fbq_fs_20261229_1534_0096_work/agent37_in` were reused read-only and not modified.

## Data provenance and coverage

| Item | Value |
|---|---|
| Historical real-vig panel (input) | {build_in['hist_rows_realvig']:,} rows; sources {build_in['hist_by_source']}; max date {build_in['hist_max_date']} |
| Historical sport counts | {build_in['hist_by_sport_season']} |
| F3 real-ask panel (input) | {build_in['f3_rows']:,} rows, {build_in['f3_tickers']:,} tickers, {build_in['f3_et_dates']} ET dates ({build_in['f3_date_min']}..{build_in['f3_date_max']}); sports {build_in['f3_by_sport']} |
| F3 filters | pregame, ask_valid, bid>0, ask in (0,1), spread<=0.05, minutes_to_tip>0, hit in (0,1); sides no 30,155 / yes 30,036; ET match 1.0 |
| F3 full-coverage gate | dates>=15: True (21 dates); legs>=23k: True (60,191 legs) |
| Excluded dates | 2026-11-28, 2026-11-29 |
| Historical OOS rows (walk-forward) | 201,480 rows; 390 dates; 7,198 games; H1 train 82,728 -> test 84,232; H2 train 201,302 -> test 117,248 |
| F3 Design-B folds | F3A train 12-03..12-06 -> test 12-07..12-13 (20,451 rows, 7 dates); F3B train 12-03..12-13 -> test 12-14..12-19 (11,864 rows, 5 dates); F3C train 12-03..12-19 -> test 12-21..12-26 (15,773 rows, 5 dates) |
| F3 OOS total | 48,088 rows; 17 ET dates; 719 games; gid overlap 0 across folds; all train_after_test false |
| F3 prior-fit protocol | train all hist real-vig (318,550 rows, max 2026-04-16) -> all F3 rows (60,191 rows, 2026-12-03..2026-12-26); zero refit; gid overlap 0 |
| Pregame-only framing | Ladder roles and mid/ask/fair are pregame snapshots; hit is the resolved binary outcome. |

## Variants and definitions

| Variant | Definition |
|---|---|
| RECENCY_WEIGHTED_PLATT | New. 2-param Platt on logit(p_mkt) weighted by exponential date recency (half-life 90 days, age from train max date), EB-shrunk toward unweighted global Platt with K=100. |
| BIN20_EB_RATE_SHRINK | New. 20 equal-width p_mkt bins; per-bin empirical hit rate shrunk toward global Platt prediction with Beta pseudo-count K=200; PAVA non-decreasing projection across bins. |
| SPORT_MARKET_EB_PLATT | New. Platt fit per (sport x market) segment, EB-shrunk toward global Platt with K=250. |
| SIDE_PAIR_SYMMETRIC_PLATT | New. Global Platt, then YES/NO calibrated estimates averaged on the same (date, ladder, line) snapshot (inverse-side symmetrization); no outcome use. |
| LADDER_MONOTONE_CALIBRATED | New. Global Platt, then per-ladder PAVA non-increasing projection across sorted unique lines on YES-equivalent probabilities (fixes the 141 F3 adjacent monotonicity violations); no outcome use. |
| QUADRATIC_LOGIT_CALIBRATION | New. L2 logistic regression on standardized logit(p_mkt) and its squared term (curvature/asymmetry beyond Platt). |
| GLOBAL_PLATT | Reference only (paired baseline in ledger). Global 2-param logistic Platt on logit(mid/fair), fit per fold / all hist for prior-fit. |
| RAW_FAIR | Reference. Raw real-vig fair (hist) / mid (F3). |
| RAW_ASK | Reference. Raw real-vig consensus ask (historical proxy) / real Kalshi ask (F3). |

All six new variants use only features present in both historical and F3 panels, so all six run on hist_oos, f3_oos and f3_priorfit. Every tested variant and reference is counted in the multiple-testing ledger.

## Near-miss lines and inverse-side diagnostics (OOS)

{near_table()}

Near-miss/inverse-side readout: F3 OOS near-miss YES hit-minus-fair is -0.000923 and near-miss NO is +0.000960; near-miss YES all-bet ROI post-fee is -0.119806 vs near-miss NO -0.055811. Both sides lose after fees, so there is no exploitable inverse-side bias in the F3 real-ask holdout. The inverse-side / ladder variants do not improve near-miss calibration (all near-miss skill vs fair <= 0, differences <0.001 Brier) and do not flip ROI.

## Calibration results — all subsets (OOS / walk-forward)

### Historical walk-forward OOS (real-vig; ask is proxy)

{cal_table('hist_oos', NEW_VARIANTS)}

### F3 Design-B OOS (real Kalshi asks)

{cal_table('f3_oos', NEW_VARIANTS)}

### F3 zero-refit prior-fit (real Kalshi asks)

{cal_table('f3_priorfit', NEW_VARIANTS)}

### Near-miss subsets calibration (F3 OOS, all variants)

{nm_cal_table()}

## Paired deltas and multiple-testing ledger

Ledger rows: **{len(ledger)}** ({len(cal)} calibration tests, {len(roi)} take-rule ROI tests); variants covered: 6 new plus GLOBAL_PLATT / RAW_FAIR / RAW_ASK. BH q<=0.05 rows: {int((ledger.q_bh <= 0.05).sum())}; Holm p<=0.05 rows: {int((ledger.p_holm <= 0.05).sum())}; minimum p: {f(ledger.p_value.min(),6)}; minimum BH q: {f(ledger.q_bh.min(),6)}. Paired deltas use game-cluster and date-cluster bootstrap (B=300, seed 20261229); ROI uses one-sided p(ROI<=0); BH/Holm cover all ledger rows including references.

Beneficial calibration survivor rows (negative delta, both game/date 95% CIs below 0, BH q<=0.05, Holm p<=0.05): **{len(ben)}** — 8 are hist_oos (including the largest -0.000100 log-loss and -0.000034 Brier, LADDER_MONOTONE_CALIBRATED vs raw fair), while 3 are f3_priorfit and 2 are f3_oos but all 5 are near-zero deltas vs GLOBAL_PLATT (|delta|<=6.6e-7). None is a meaningful F3 real-ask gain. Harmful survivor rows: **{len(harm)}** — largest +0.004342 log-loss ({harm.sort_values('estimate', ascending=False).iloc[0]['variant']} {harm.sort_values('estimate', ascending=False).iloc[0]['protocol']} {harm.sort_values('estimate', ascending=False).iloc[0]['subset']} vs raw fair, date CI [{f(harm.sort_values('estimate', ascending=False).iloc[0]['ci_date_lo'],6)}, {f(harm.sort_values('estimate', ascending=False).iloc[0]['ci_date_hi'],6)}], q=0.000), i.e. prior-fit segment/tail overfit. Take-rule ROI survivors (positive, date CI>0, p<=0.05, q<=0.05): **{len(roi_ben)}**.

Top harmful calibration survivors:

{harm_top_md}

Best take-rule ROI cells (none significant):

{roi_top_md}

F3 OOS take-rule ROI is negative in every cell except two insignificant noise cells (BIN20 near_miss_yes +0.0615, SPORT_MARKET near_miss_yes +0.0039); F3 prior-fit take-rule ROI is negative in every cell; historical real-vig proxy take cells are mostly negative. No take cell becomes a significant positive after exact fee.

## Frozen evaluator logging

`frozen_evaluator.py` evaluated every new candidate variant x protocol x subset with n>=50: **{fe['calls']} calls**, {sum(1 for r in fe['rows'] if r.get('status') != 'crash')} ok, {sum(1 for r in fe['rows'] if r.get('status') == 'crash')} crashes; all logged to `experiment_log.jsonl` as `discard` (study_id {STUDY}, family {FAMILY}). Brier/ROI were recomputed from the raw OOS prediction rows; the evaluator's market baseline is the ask price (including vig), so its `brier_skill_vs_market` (+0.001078 on the primary F3 OOS cell) is not a fair-price skill score: versus raw fair the same cell has skill +0.000096.

{fe_md}

## Blind recomputation check

Primary canonical cell: **{blind['primary_variant']} / {blind['primary_protocol']} / {blind['primary_subset']}** (temporary prediction CSV deleted after the check). Summary of frozen claims: n={int(blind_claims['n']):,}, Brier={f(blind_claims['brier'],6)}, log_loss={f(blind_claims['log_loss'],6)}, ROI post-fee={f(blind_claims['roi_post_fee'],6)}, ECE={f(blind_claims['ece_10bin'],6)}. `blind_recompute.py` result: **{blind_b.get('result')}** (reproduction_ok={blind_b.get('reproduction_ok')}; label_sanity={blind_b.get('label_sanity')}; split={blind_b.get('split', {}).get('status')}; claim comparisons all MATCH). The PROMOTE_OK label is a reproduction-gate result, not an economic-edge verdict: versus raw fair the cell improves Brier by only 0.000013 (skill +0.000096, paired CI spans 0) and post-fee ROI is deeply negative. Study verdict stays NO EDGE.

## Leakage and guardrail checks

| Check | Result |
|---|---|
| Cutoff 2026-12-26 | hist_max_date={bench['leakage_checks']['hist_max_date']}; f3_max_date={bench['leakage_checks']['f3_max_date']} |
| Chronological splits | hist_train_after_test={bench['leakage_checks']['hist_train_after_test']}; f3_train_after_test={bench['leakage_checks']['f3_train_after_test']}; priorfit_train_after_test={bench['leakage_checks']['priorfit_train_after_test']} |
| ID separation | zero_gid_overlap_hist={bench['leakage_checks']['zero_gid_overlap_hist']}; zero_gid_overlap_f3={bench['leakage_checks']['zero_gid_overlap_f3']} |
| Causal variants | Recency weights/bins/segments fit on strictly earlier dates within folds; side-pair and ladder projections use only same-snapshot market probabilities, no outcomes |
| Synthetic ask ban | synthetic_translated_main_fair_rows_used={bench['leakage_checks']['synthetic_translated_main_fair_rows_used']} |
| Real asks F3 / maker | real_kalshi_asks_f3={bench['leakage_checks']['real_kalshi_asks_f3']}; maker_roi_claims={bench['leakage_checks']['maker_roi_claims']} |
| SQLite / live changes | sqlite_opened={bench['leakage_checks']['sqlite_opened']}; no live model edits; no bets/orders; no git commit/push |
| F3 ET date verification | slate_date matches America/New_York date from game_start_utc: {build_in['f3_et_date_match_from_game_start_utc']} |
| F3 coverage gate | dates>=15 True (21); legs>=23k True (60,191) |
| Report overwrite guard | v2 report paths were new/untracked; prior v1 report not modified |

## Artifacts and disk hygiene

Compact artifacts kept in `research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/`:

| Artifact | Purpose |
|---|---|
| bench_agent37_v2.py | Agent37 bench script (6 new variants, roles, folds, ledger) |
| build_inputs.py / build_inputs_summary.json | Reused input-build script and coverage/ET audit summary (inputs reused read-only from v1 agent37_in) |
| a37_out_v2/000/output/bench_results.json | Compact bench summary (coverage, split audits, leakage, survivor counts) |
| a37_out_v2/000/output/calibration_summary.csv | Calibration metrics for all variants/protocols/subsets |
| a37_out_v2/000/output/multiple_testing_ledger.csv | Full multiple-testing ledger ({len(ledger)} rows) |
| a37_out_v2/000/output/near_miss_diagnostics.csv | Near-miss/inverse-side diagnostics |
| bench_summary_v2.json | Compact extracted results summary |
| finalize_eval_v2.py | Frozen evaluator + blind recompute runner |
| frozen_eval_summary_v2.json | {fe['calls']} frozen evaluator calls/rows |
| blind_recompute_summary_v2.json | Blind recompute result (PROMOTE_OK, reproduction only) |

Temporary prediction parquets (`preds_hist_oos.parquet`, `preds_f3_oos.parquet`, `preds_f3_priorfit.parquet`) and `_tmp_*` directories were deleted after evaluation; shared input parquets and other studies' files were not touched.

## Six-line summary

1. Tested 6 new calibration variants walk-forward across ALL sports on 201,480 hist real-vig OOS, 48,088 F3 Dec-2026 real-ask OOS, and 60,191 F3 prior-fit zero-refit rows.
2. Best F3 OOS Brier is 0.128555 (LADDER_MONOTONE_CALIBRATED) vs raw fair 0.128568 (skill +0.000096, p=0.53, q=0.83, not significant).
3. On F3 prior-fit, all 6 variants are worse than raw fair (best skill -0.000582); SPORT_MARKET_EB_PLATT is significantly harmful (+0.004342 log-loss).
4. 0/43 take-rule ROI tests survived BH/Holm; all-bet F3 OOS ROI post-fee is -0.0912 (-0.0921 prior-fit).
5. Near-miss/inverse-side: F3 OOS hit-fair -0.0009 YES / +0.0010 NO; ROI post-fee -0.1198 / -0.0558 — no exploitable bias.
6. Verdict: NO EDGE, EDGE=False, DEPLOYABLE FIX=False; frozen evaluator {fe['calls']}/{fe['calls']} logged discard, blind recompute PROMOTE_OK (reproduction only).
"""

out_md = ROOT / f"{STUDY}_calibration_probability_models_v2.md"
out_json = ROOT / f"{STUDY}_calibration_probability_models_v2.json"
out_md.write_text(md)

payload = {
    "study_id": STUDY,
    "study_version": "refill_v2",
    "family": FAMILY,
    "sport_scope": ["NBA", "NFL", "NHL", "NCAAB"],
    "data_cutoff": "2026-12-26",
    "generated": "2026-12-29",
    "verdict": "NO EDGE",
    "edge": False,
    "deployable_fix": False,
    "headline": {
        "historical_real_vig_oos_rows": 201480,
        "f3_real_ask_oos_rows": 48088,
        "f3_priorfit_rows": 60191,
        "f3_et_dates": 21,
        "f3_games_oos": 719,
        "variants_new": len(NEW_VARIANTS),
        "ledger_rows": int(len(ledger)),
        "calibration_tests": int(len(cal)),
        "roi_take_tests": int(len(roi)),
        "roi_survivors": int(len(roi_ben)),
        "beneficial_cal_survivors": int(len(ben)),
        "harmful_cal_survivors": int(len(harm)),
        "best_roi_cell": {
            "protocol": best_roi["protocol"],
            "variant": best_roi["variant"],
            "subset": best_roi["subset"],
            "n_take": int(best_roi["n"]),
            "roi_post_fee": float(best_roi["estimate"]),
            "ci_date": [float(best_roi["ci_date_lo"]), float(best_roi["ci_date_hi"])],
            "p_le0": float(best_roi["p_value"]),
            "significant": False,
        },
        "best_f3_oos_brier_vs_fair": {
            "variant": str(best_f3["variant"]),
            "brier": float(best_f3["brier"]),
            "raw_fair_brier": float(raw_f3["brier"]),
            "skill_vs_fair": float(best_f3["brier_skill_vs_fair"]),
        },
        "best_f3_priorfit_brier_vs_fair": {
            "variant": str(best_f3p["variant"]),
            "brier": float(best_f3p["brier"]),
            "raw_fair_brier": float(raw_f3p["brier"]),
            "skill_vs_fair": float(best_f3p["brier_skill_vs_fair"]),
        },
        "best_hist_oos_brier_vs_fair": {
            "variant": str(best_h["variant"]),
            "brier": float(best_h["brier"]),
            "raw_fair_brier": float(raw_h["brier"]),
            "skill_vs_fair": float(best_h["brier_skill_vs_fair"]),
        },
        "all_bet_f3_oos_roi_post_fee": float(raw_f3["roi_post_fee_all"]),
        "all_bet_f3_priorfit_roi_post_fee": float(raw_f3p["roi_post_fee_all"]),
        "largest_beneficial_cal_delta": float(ben["estimate"].min()) if len(ben) else None,
        "largest_harmful_cal_delta": float(harm["estimate"].max()) if len(harm) else None,
    },
    "variants_new": NEW_VARIANTS,
    "references": ["RAW_FAIR", "RAW_ASK", "GLOBAL_PLATT"],
    "protocols": ["hist_oos_H1", "hist_oos_H2", "f3_oos_F3A", "f3_oos_F3B", "f3_oos_F3C", "f3_priorfit"],
    "coverage": {
        "hist_rows": 318550,
        "hist_dates": 590,
        "hist_max_date": "2026-04-16",
        "hist_by_sport": {"NBA": 147886, "NFL": 82076, "NCAAB": 68286, "NHL": 20302},
        "hist_sources": build_in["hist_by_source"],
        "synthetic_translated_main_fair_rows_used": 0,
        "f3_rows": 60191,
        "f3_tickers": 30183,
        "f3_dates": 21,
        "f3_date_min": "2026-12-03",
        "f3_date_max": "2026-12-26",
        "f3_by_sport": {"NBA": 29252, "NCAAB": 26144, "NHL": 4795},
        "f3_et_date_match_from_game_start_utc": 1.0,
        "f3_gate_dates_ge15": True,
        "f3_gate_legs_ge23k": True,
    },
    "near_miss_f3_oos": {
        row["subset"]: {
            "n": int(row["n"]),
            "hit_rate": float(row["hit_rate"]),
            "mean_fair": float(row["mean_fair"]),
            "mean_ask": float(row["mean_ask"]),
            "hit_minus_fair": float(row["hit_minus_fair"]),
            "roi_post_fee_all": float(row["roi_post_fee_all"]),
        }
        for _, row in near[(near.protocol == "f3_oos") &
                           (near.subset.isin(["near_miss_yes", "near_miss_no"]))].iterrows()
    },
    "guardrails": {
        "cutoff_2026_12_26": True,
        "hist_train_after_test": False,
        "f3_train_after_test": False,
        "priorfit_train_after_test": False,
        "zero_gid_overlap_hist": True,
        "zero_gid_overlap_f3": True,
        "synthetic_ask_rows_used": 0,
        "real_kalshi_asks_f3": True,
        "maker_roi_claims": 0,
        "sqlite_opened": False,
        "no_live_model_edits": True,
        "no_bets_or_orders": True,
        "no_git_commit_or_push": True,
        "prior_v1_report_untouched": True,
    },
    "validation": {
        "frozen_evaluator_calls": int(fe["calls"]),
        "frozen_evaluator_crashes": sum(1 for r in fe["rows"] if r.get("status") == "crash"),
        "blind_recompute": blind_b.get("result"),
        "blind_primary_cell": f"{blind['primary_variant']} / {blind['primary_protocol']} / {blind['primary_subset']}",
        "blind_reproduction_ok": bool(blind_b.get("reproduction_ok")),
        "blind_label_sanity": blind_b.get("label_sanity"),
        "blind_split": blind_b.get("split", {}).get("status"),
        "blind_claims": {
            "n": int(blind_claims["n"]),
            "brier": float(blind_claims["brier"]),
            "log_loss": float(blind_claims["log_loss"]),
            "roi_post_fee": float(blind_claims["roi_post_fee"]),
            "ece_10bin": float(blind_claims["ece_10bin"]),
        },
        "experiment_log": f"research/freebuff_runs/experiment_log.jsonl ({fe['calls']} discard rows appended)",
    },
    "artifacts": [
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/bench_agent37_v2.py",
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/a37_out_v2/000/output/bench_results.json",
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/a37_out_v2/000/output/calibration_summary.csv",
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/a37_out_v2/000/output/multiple_testing_ledger.csv",
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/a37_out_v2/000/output/near_miss_diagnostics.csv",
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/bench_summary_v2.json",
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/finalize_eval_v2.py",
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/frozen_eval_summary_v2.json",
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/blind_recompute_summary_v2.json",
        "research/freebuff_runs/fbq_fs_20261229_1534_0096_work_v2/build_report_v2.py",
    ],
    "notes": [
        "All six new variants are tested on hist_oos, f3_oos and f3_priorfit; no F3-only variant in this refill.",
        "Historical calibration gains are microscopic (largest -0.000100 log-loss, LADDER_MONOTONE_CALIBRATED hist all) and do not transfer to F3 real asks.",
        "F3 prior-fit all six variants are worse than raw fair; SPORT_MARKET_EB_PLATT is significantly harmful (+0.004342 log-loss, q=0.000).",
        "F3 OOS brier_skill_vs_market (+0.001078 primary cell) reflects ask-vig flattering; versus raw fair the same cell skill is +0.000096 and not significant.",
        "All ROI is taker at ask plus exact Kalshi one-contract fee ceil(0.07*p*(1-p)); no maker-priced claim is made.",
        "Temporary prediction parquets deleted after frozen_evaluator/blind_recompute; shared inputs and other studies' files untouched.",
    ],
}
out_json.write_text(json.dumps(payload, indent=2))
print("wrote", out_md)
print("wrote", out_json)
