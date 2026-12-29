# GH-011 — Injury-report timestamp hazard for late scratches in NBA/NCAAB high-prob legs

Study ID: GH-011 (Code Scout source: `research/discovery/github_scout/2026-12-21.md`).

## Source and data (read-only)

- Injury reports: official NBA injury-report PDFs published at `https://ak-static.cms.nba.com/referee/injury/Injury-Report_<date>_<HH>PM.pdf` (the `nbainjuries` source repo, `mxufc29/nbainjuries`). Reports were fetched for the NBA game dates of the derived leg tables plus the forward dates, parsed with `pdftotext`, and the raw PDFs were deleted immediately. No API keys, no betting, no RFQs.
- Joins: derived leg tables (`fs_parlay_legs.parquet`, `gh011_work/gh011_hist_hp_legs.parquet`, `gh011_work/gh011_forward_legs.parquet`, `fs_nba_base.parquet`) plus `data/odds_hist.db` opened read-only via `sqlite3.connect('file:/workspace/master-betting/data/odds_hist.db?mode=ro', uri=True)`.
- Scope: NBA only. NCAAB legs were not evaluated because no NBA-format official injury-report source exists for NCAAB in this environment (documented limitation).
- Universe: high-prob legs (ask >= 0.80). Historical: 354,741 leg rows (seasons 2023-24, 2024-25, 2025-26); forward: 4,828 leg rows (2026-27 real Kalshi asks, dates 2026-12-01..16).
- Secondary sources: `machina-sports/sports-skills` (MIT) and `BenCully/parlay-slate` were reviewed for ingestion context (zero-key public tools for injury/news snapshots and injury-note checks). No additional usable injury-note signal was available offline; the official NBA report PDFs were the operative source.


## Feature engineering (hazard features)

Freeze = tip - 60 minutes. Status at freeze = last report edition strictly before freeze. Late changes = editions in [freeze, tip]. Engineered per leg/player/game: `status_at_freeze`, `status_pre_tip`, transition types (`late_to_out_final`, `late_out_from_q`, `late_out_from_d`, `late_out_new`, `late_upgrade_after_freeze`, `late_qd_after_freeze`, `any_change_after_freeze`), `hours_since_last_change_at_freeze`, first-out time before tip, and team injury-load counts. Static availability flags: `st_out_freeze`, `st_q_freeze`, `static_restricted`, `gtd_freeze`.

## OOS evaluation design

Prediction frames (columns `date`, `gid`, `outcome`, `price`, `p_model`):
- `base`: p_model = price (ask) — static availability baseline (no model).
- `model`: p_model = fair (player-stat model probability).
- `hazard`: p_model = fair flipped to 1-fair for rows with `late_to_out_final = 1`.

Windows:
- `hist`: frozen harness walk_forward, n_folds=2 on `date`, group `gid`. OOS test rows: 2024-11-30..2026-04-12, n=213,927 (fold1 n=109,484; fold2 n=104,443). Train max = 2024-11-29 (zero fitting on Nov 28-29). Split check: CLEAN, no shared game ids.
- `fwd`: date_range 2026-12-01..2026-12-16, n=4,828 (all rows are after the training period).

Metrics per variant: Brier, log-loss, hit rate, ECE(10), fee-adjusted ROI (taker fee = ceil(0.07*C*P*(1-P)*100)/100, stake = flat $1 per leg at the ask), bootstrap 95% CI on ROI (row bootstrap; game-clustered with cluster `gid`; date-clustered with cluster `date`), and one-sided bootstrap p-value P(ROI <= 0).

## Results

Historical window (OOS test n=213,927; hit rate 0.9023):

| variant | n | Brier | log-loss | ROI pre-fee | ROI post-fee (95% CI, game) | AUC |
|---|---|---|---|---|---|---|
| base (p_model=ask) | 213,927 | 0.085327 | 0.304289 | -0.0106 | -0.0227 [-0.0252,-0.0202] | 0.6777 |
| model (p_model=fair) | 213,927 | 0.085327 | 0.304290 | -0.0106 | -0.0227 [-0.0252,-0.0202] | 0.6778 |
| hazard (flip on late_to_out_final=1) | 213,927 | 0.089717 | 0.331219 | -0.0106 | -0.0227 [-0.0252,-0.0202] | 0.6777 |

Forward window (n=4,828; hit rate 0.8697):

| variant | n | Brier | log-loss | ROI pre-fee | ROI post-fee (95% CI, game) | AUC |
|---|---|---|---|---|---|---|
| base | 4,828 | 0.110972 | 0.380764 | -0.0204 | -0.0328 [-0.0460,-0.0198] | 0.6309 |
| model | 4,828 | 0.110972 | 0.380764 | -0.0204 | -0.0328 [-0.0460,-0.0198] | 0.6309 |
| hazard | 4,828 | 0.110964 | 0.380707 | -0.0204 | -0.0328 [-0.0460,-0.0198] | 0.6319 |

- base vs model: brier_skill_vs_market = 0.0000 (hist), log-loss difference negligible → the model adds no calibration beyond the ask.
- hazard vs base/model: Brier worsens (0.0897 vs 0.0853; log-loss 0.3312 vs 0.3043 in the historical window) → the flip rule destroys calibration.
- All ROI p-values = 1.0; BH/Holm over the 6 ROI tests: all adjusted p = 1.0 (no test crosses alpha = 0.05).

## Hazard diagnostic (descriptive)

Late-to-out rows (`late_to_out_final=1`, n=2,020 of 354,741): hit rate 0.810 vs 0.901 overall; within-group AUC 0.759 vs 0.675 overall. Other late-transition groups show the same pattern (q->out: 0.814 vs 0.901; d->out: 0.849 vs 0.900; new->out: 0.774 vs 0.901). Status at freeze = Out: hit rate 0.805. So the late-scratch signal exists in the data, but none of the candidate probability variants (base, model, flip) exploits it without degrading Brier/log-loss.

## Verdict: NO EDGE

The late-scratch hazard does not add incremental calibration (Brier/log-loss no better than base/model) and does not add executable-price value (fee-adjusted ROI negative in both windows with 95% bootstrap CIs entirely below 0).
