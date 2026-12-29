# XRES-033 — Agentic Learning-Loop Control-vs-Variant Drift Gate & Filter-Cascade Attrition Audit

Generated (UTC): `2026-12-24T20:58:16Z`  
Study: XRES-033 | Pillar: research_harness | Verdict: **NO EDGE / DEPLOYABLE HARNESS FIX**  
EDGE: **false** | DEPLOYABLE_FIX: **true**

## Executive summary

- **EDGE = false.** No trading edge is claimed. All ROI/EV numbers here are harness diagnostics on real-vig OOS ledgers, not an executable edge certification.
- **DEPLOYABLE_FIX = true (harness gate + filter audit).** The study delivers a deterministic control-drift gate and identifies over-tight cascade gates. It flags **29 / 29** recent EDGE=True / PROMOTE candidates as false positives under trial deflation and/or the start-date noise floor.
- **Start-date noise floor (Module 1):** computed on 232,884 real-vig OOS rows / 394 dates from F1+F2, plus a separately rebuilt F3 Dec-2026 real-Kalshi panel of 55,351 legs over 19 ET slate dates.
- **Filter cascade (Module 3):** on the F3 real-Kalshi panel, the production lock stack reduces 55,351 legs to 1,905 admitted legs; the `ask <= 0.90` cap is the dominant bottleneck.

## Data coverage and hygiene

- Walk-forward OOS ledgers: F1 (2024-25) and F2 (2025-26), real-vig sources only: {'consensus_main': 97128, 'book_contract': 68424, 'book_game_contract': 67332}. Rows modelable = 232,884.
- **Banned synthetic-ask rows:** `translated_main_fair` excluded everywhere from ROI/EV/Brier; count in source slq037_pools = 0, count in shared `fs_parlay_legs.parquet` = 631,421 (never used).
- **F3 real Kalshi rebuilt from source** (`quote_time_log` snapshots + `results.jsonl`): 474 snapshot files, 55,351 settled binary legs, 19 ET slate dates (2026-12-03 to 2026-12-23); coverage gate (>=15 dates & >=23k legs) = **true**.
- **MLB:** no multi-month walk-forward OOS leg/ticket ledger exists in `research/freebuff_runs`; MLB is reported as `data_missing` rather than imputed. NCAAB is included as the fourth available sport.
- Protected databases (`master.db`, `odds_hist.db`, `pm.db`, `snapshots.db`) were not opened. No live APIs, no orders, no credential files.
- Maker ROI is not claimed. No maker-priced EDGE claim is made in this study.

## Module 1 — Start-Date Control Noise Floor (`Delta_control`)

Method: fixed calendar windows of 7/14/30 days; for each start date the control strategy is evaluated at shifts `+0d, +3d, +7d, +14d, +21d`; the spread is `max(metric) - min(metric)` across available shifts; `Delta_control` is the 95th percentile of that spread across start dates. Baseline control = one model-favored side per market on real-vig asks (no synthetic fair-ask rows). Ticket controls = deterministic daily top-k ticket builder (one leg/player, max 2 legs/game, product ask). Flat-$1 post-taker-fee ROI follows the frozen evaluator formula.

### Key `Delta_control` rows (ROI / Brier / hit-rate p95 spread)

| dataset | control | sport | legs | window | ROI p95 | Brier p95 | hit-rate p95 | n_windows | coverage_ok |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| F1F2_walkforward | leg_baseline_model_favored | NBA | 1 | 7d | 10.27% | 0.0095 | 6.04% | 356 | True |
| F1F2_walkforward | leg_baseline_model_favored | NBA | 1 | 14d | 7.45% | 0.0053 | 4.59% | 356 | True |
| F1F2_walkforward | leg_baseline_model_favored | NBA | 1 | 30d | 3.19% | 0.0028 | 1.93% | 356 | True |
| F1F2_walkforward | leg_baseline_model_favored | NCAAB | 1 | 7d | 22.36% | 0.0276 | 11.11% | 313 | True |
| F1F2_walkforward | leg_baseline_model_favored | NCAAB | 1 | 14d | 12.54% | 0.0190 | 8.53% | 313 | True |
| F1F2_walkforward | leg_baseline_model_favored | NCAAB | 1 | 30d | 10.73% | 0.0135 | 7.30% | 313 | True |
| F1F2_walkforward | leg_baseline_model_favored | NFL | 1 | 7d | 14.87% | 0.0087 | 8.40% | 254 | True |
| F1F2_walkforward | leg_baseline_model_favored | NFL | 1 | 14d | 10.79% | 0.0057 | 5.92% | 254 | True |
| F1F2_walkforward | leg_baseline_model_favored | NFL | 1 | 30d | 5.77% | 0.0044 | 3.71% | 254 | True |
| F1F2_walkforward | leg_baseline_model_favored | NHL | 1 | 7d | 29.10% | 0.0342 | 18.65% | 394 | True |
| F1F2_walkforward | leg_baseline_model_favored | NHL | 1 | 14d | 21.72% | 0.0224 | 13.31% | 394 | True |
| F1F2_walkforward | leg_baseline_model_favored | NHL | 1 | 30d | 9.59% | 0.0113 | 5.73% | 394 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 1 | 7d | 115.42% | 0.2206 | 71.43% | 353 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 1 | 14d | 83.88% | 0.1217 | 47.25% | 353 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 1 | 30d | 47.55% | 0.0680 | 29.57% | 353 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 2 | 7d | 181.44% | 0.1934 | 71.43% | 353 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 2 | 14d | 131.70% | 0.1271 | 45.45% | 353 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 2 | 30d | 92.13% | 0.0977 | 28.81% | 353 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 3 | 7d | 267.30% | 0.3035 | 60.00% | 350 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 3 | 14d | 194.87% | 0.2136 | 35.09% | 350 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 3 | 30d | 149.87% | 0.1737 | 28.57% | 350 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 4 | 7d | 356.84% | 0.3046 | 40.00% | 350 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 4 | 14d | 234.93% | 0.1996 | 26.19% | 350 | True |
| F1F2_walkforward | ticket_topk_control | NBA | 4 | 30d | 165.09% | 0.1442 | 18.73% | 350 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 1 | 7d | 115.14% | 0.2223 | 69.64% | 316 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 1 | 14d | 79.48% | 0.1110 | 42.86% | 316 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 1 | 30d | 48.16% | 0.0715 | 26.67% | 316 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 2 | 7d | 201.60% | 0.1923 | 71.43% | 316 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 2 | 14d | 125.77% | 0.1280 | 50.00% | 316 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 2 | 30d | 60.20% | 0.0683 | 23.63% | 316 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 3 | 7d | 356.06% | 0.3510 | 71.43% | 312 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 3 | 14d | 193.94% | 0.2122 | 41.67% | 312 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 3 | 30d | 113.67% | 0.1109 | 22.22% | 312 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 4 | 7d | 358.36% | 0.2847 | 42.86% | 312 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 4 | 14d | 254.72% | 0.1952 | 28.57% | 312 | True |
| F1F2_walkforward | ticket_topk_control | NCAAB | 4 | 30d | 157.85% | 0.1165 | 16.67% | 312 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 1 | 7d | 181.13% | 0.2343 | 100.00% | 252 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 1 | 14d | 88.19% | 0.1429 | 50.00% | 252 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 1 | 30d | 57.98% | 0.0624 | 33.33% | 252 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 2 | 7d | 336.29% | 0.3636 | 100.00% | 252 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 2 | 14d | 163.50% | 0.1754 | 50.00% | 252 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 2 | 30d | 109.88% | 0.1248 | 33.33% | 252 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 3 | 7d | 283.37% | 0.3413 | 50.00% | 90 | False |
| F1F2_walkforward | ticket_topk_control | NFL | 3 | 14d | 348.53% | 0.3898 | 66.67% | 240 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 3 | 30d | 218.65% | 0.2289 | 40.00% | 240 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 4 | 7d | 474.32% | 0.4032 | 50.00% | 90 | False |
| F1F2_walkforward | ticket_topk_control | NFL | 4 | 14d | 616.94% | 0.4163 | 66.67% | 240 | True |
| F1F2_walkforward | ticket_topk_control | NFL | 4 | 30d | 411.29% | 0.2689 | 40.00% | 240 | True |
| F1F2_walkforward | ticket_topk_control | NHL | 1 | 7d | 129.14% | 0.3031 | 75.00% | 389 | True |
| F1F2_walkforward | ticket_topk_control | NHL | 1 | 14d | 110.30% | 0.1906 | 69.05% | 392 | True |
| F1F2_walkforward | ticket_topk_control | NHL | 1 | 30d | 55.50% | 0.1348 | 39.58% | 392 | True |
| F1F2_walkforward | ticket_topk_control | NHL | 2 | 7d | 234.28% | 0.2988 | 100.00% | 389 | True |
| F1F2_walkforward | ticket_topk_control | NHL | 2 | 14d | 148.07% | 0.1707 | 55.51% | 392 | True |
| F1F2_walkforward | ticket_topk_control | NHL | 2 | 30d | 70.69% | 0.0780 | 29.45% | 392 | True |
| F3_dec2026_real_kalshi | leg_lock_cascade | NBA | 1 | 7d | 8.77% | 0.0646 | 8.01% | 12 | False |
| F3_dec2026_real_kalshi | leg_lock_cascade | NBA | 1 | 14d | 1.98% | 0.0165 | 1.91% | 5 | False |
| F3_dec2026_real_kalshi | leg_lock_cascade | NCAAB | 1 | 7d | 4.39% | 0.0359 | 4.16% | 12 | False |
| F3_dec2026_real_kalshi | leg_lock_cascade | NCAAB | 1 | 14d | 1.34% | 0.0113 | 1.30% | 5 | False |
| F3_dec2026_real_kalshi | leg_lock_cascade | NHL | 1 | 7d | 8.34% | 0.0606 | 7.32% | 10 | False |
| F3_dec2026_real_kalshi | leg_lock_cascade | NHL | 1 | 14d | 3.34% | 0.0236 | 2.86% | 3 | False |

### Promotion threshold from Module 1

- Rule: promote a candidate variant only if `EV_variant - EV_control > 2 * Delta_control`.
- 2× leg-level 30d ROI noise threshold by sport (historical F1+F2): NBA=6.38%, NCAAB=21.45%, NFL=11.54%, NHL=19.18%.
- 2× ticket-level 30d ROI noise threshold (selected k=2/4): NBA|k2=184.27%, NBA|k4=330.18%, NCAAB|k2=120.40%, NCAAB|k4=315.70%, NFL|k2=219.77%, NFL|k4=822.59%, NHL|k2=141.38%.
- Historical lock-stack coverage note: F1/F2 production lock stack (p>=0.89 & 0<ask<=0.90 & gap<=0.15) admits too few historical real-vig rows for a stable start-date noise floor; see Module 3 attrition and F3 coverage. Available historical lock rows = 35; F3 lock rows = 1,897.

## Module 2 — Multiple-Testing & Trial-Count Deflation

- Queue: 597 cumulative queue items (statuses: {'completed': 302, 'done_opencode': 185, 'launched': 82, 'done': 2, 'held': 2, 'running_opencode': 1, 'queued': 23}).
- Experiment log: 9,585 evaluation rows, 4,785 distinct variant IDs, 187 studies.
- Trials used for primary Holm-Bonferroni: M_queue = 597, M_logged_variants = 4785, M_DSR = 4785.
- Candidates scanned from JSONs timestamped 2026-11-24 to 2026-12-24: **29** (EDGE=True root/nested = 18, PROMOTE verdict = 0).
- **False positives flagged: 29 / 29; survivors = 0.** (fail Holm@queue=29, fail Holm@log=29, fail DSR=29, inside 2×Delta_control=19, missing evidence=18).

| study | verdict | p_reported | n | ROI claimed | Holm@queue | Holm@log | DSR approx | 2xDelta thresh | false_positive |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| FBQ-013 | EDGE (conditional, not deployable): OOS  | n/a | 5,819 | 11.55% | n/a | n/a | n/a | 219.77% | true |
| FBQ-035 | NO EDGE | n/a | 89,688 | -0.64% | n/a | n/a | n/a | 21.45% | true |
| GH-008 | EDGE | 0.000999 | n/a | 0.81% | 0.5944 | 1.0000 | n/a | 21.45% | true |
| FBQ-188 | EDGE | 0.000999 | 249,041 | 0.32% | 0.5944 | 1.0000 | 0.0000 | 21.45% | true |
| FBQ-202 | EDGE | 0.000999 | 249,041 | 2.37% | 0.5944 | 1.0000 | 0.0000 | 21.45% | true |
| FBQ-216 | EDGE | 0.000999 | 72,232 | -6.25% | 0.5944 | 1.0000 | 0.0000 | 219.77% | true |
| FBQ-237 | DEPLOYABLE FIX | 0.000000 | 9,600 | n/a | 0.0597 | 0.4785 | 0.0000 | 219.77% | true |
| FBQ-259 | EDGE | 0.000999 | 50,658 | 0.00% | 0.5944 | 1.0000 | 0.0000 | 21.45% | true |
| FBQ-263 | DEPLOYABLE FIX | 0.000000 | 2,400 | n/a | 0.0597 | 0.4785 | 0.0079 | 219.77% | true |
| FBQ-295 | EDGE | 0.000999 | 615,476 | 2.77% | 0.5944 | 1.0000 | 0.0000 | 21.45% | true |
| FBQ-296 | EDGE | 0.000999 | 82,076 | 13.04% | 0.5944 | 1.0000 | 0.0000 | 11.54% | true |
| FBQ-299 | EDGE | n/a | 6,229 | -14.49% | n/a | n/a | n/a | 437.30% | true |
| FBQ-303 | EDGE | n/a | 20,437 | n/a | n/a | n/a | n/a | 21.45% | true |
| FBQ-308 | EDGE | n/a | 2,173 | 17.55% | n/a | n/a | n/a | 822.59% | true |
| FBQ-310 | EDGE | n/a | 15,942 | 37.09% | n/a | n/a | n/a | 219.77% | true |
| FBQ-311 | EDGE | 0.000999 | 82,076 | 13.04% | 0.5944 | 1.0000 | 0.0000 | 11.54% | true |
| FBQ-313 | EDGE | n/a | 350 | 37.00% | n/a | n/a | n/a | 219.77% | true |
| FBQ-317 | EDGE | n/a | 20,437 | n/a | n/a | n/a | n/a | 21.45% | true |
| FBQ-340 | EDGE | n/a | 300,650 | -0.68% | n/a | n/a | n/a | 21.45% | true |
| FBQ-352 | EDGE + DEPLOYABLE FIX | n/a | 20,437 | n/a | n/a | n/a | n/a | 21.45% | true |
| FBQ-354 | EDGE | 0.000999 | 267,498 | 1.08% | 0.5944 | 1.0000 | 0.0000 | 21.45% | true |
| FBQ-361 | EDGE (COUNTERFACTUAL SYNTHETIC-PROXY ONL | 0.001998 | 1,614 | 77.27% | 1.0000 | 1.0000 | 0.0189 | 6.38% | true |
| FBQ-378 | EDGE + DEPLOYABLE FIX | 0.001000 | 141,746 | 17.85% | 0.5944 | 1.0000 | 0.0000 | 219.77% | true |
| FBQ-382 | EDGE | n/a | n/a | 2.99% | n/a | n/a | n/a | 21.45% | true |
| FBQ-402 | edge_true | 0.000999 | n/a | 22.72% | 0.5944 | 1.0000 | n/a | 21.45% | true |
| SLQ-017 | DEPLOYABLE FIX | n/a | 624,536 | n/a | n/a | n/a | n/a | 219.77% | true |
| SLQ-024 | EDGE | n/a | 6,360 | 27.17% | n/a | n/a | n/a | 822.59% | true |
| FBQ-435 | edge_true | 0.001000 | 1,304,035 | 7.72% | 0.5944 | 1.0000 | 0.0000 | 21.45% | true |
| FBQ-457 | EDGE | 0.000999 | n/a | -3.06% | 0.5944 | 1.0000 | n/a | 21.45% | true |

_DSR assumptions:_ Approximate DSR only; Holm-Bonferroni over M=all queue items and M=logged variants is the primary trial-deflation bar. Skew/kurtosis assumed normal (normal (skew=0, kurtosis=3) because candidate return series not loaded); trial SR dispersion proxy rows = 8412.

## Module 3 — Multiplicative Filter-Cascade Attrition

Sequential replay of engine.parlay_rules.admit + ticket_rules on real-vig ledgers. G1/G2/G6-G10 fields are absent from historical/quote ledgers: they are logged as data_missing (pass-through) and never mixed into signal_rejected. Production fail-closed behavior on these missing fields is a separate data source gap.

### F3 Dec-2026 real Kalshi (overall) — gate attrition

| gate | N_in | signal_rejected | data_missing | pass_rate | hit_kept | hit_dropped | EV_model delta | EV_realized delta | posEV blocked | overtight |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| G0_data_validity_realvig | 55,351 | 0 | 5,741 | 89.63% | 49.98% | n/a | 0.0000 | 0.0000 | 0/16,714 (0.00%) | false |
| G1_game_line_certification | 49,610 | 0 | 49,610 | 100.00% | 49.98% | n/a | 0.0000 | 0.0000 | 0/16,714 (0.00%) | false |
| G2_independent_model_probability | 49,610 | 0 | 49,610 | 100.00% | 49.98% | n/a | 0.0000 | 0.0000 | 0/16,714 (0.00%) | false |
| G3_model_p_ge_0.89 | 49,610 | 41,531 | 0 | 16.29% | 91.83% | 41.83% | 0.0197 | 0.0051 | 13,684/16,714 (81.87%) | false |
| G4_ask_gt0_le_0.90 | 8,079 | 6,001 | 0 | 25.72% | 84.94% | 94.22% | 0.0570 | 0.0012 | 1,167/3,030 (38.51%) | false |
| G5_model_minus_ask_le_0.15 | 2,078 | 173 | 0 | 91.67% | 86.56% | 67.05% | -0.0128 | 0.0043 | 173/1,863 (9.29%) | false |
| G6_injury_status_clear | 1,905 | 0 | 1,905 | 100.00% | 86.56% | n/a | 0.0000 | 0.0000 | 0/1,690 (0.00%) | false |
| G7_confirmed_lineup_starter | 1,905 | 0 | 1,905 | 100.00% | 86.56% | n/a | 0.0000 | 0.0000 | 0/1,690 (0.00%) | false |
| G8_b2b_core_fouls_exclusion | 1,905 | 0 | 1,905 | 100.00% | 86.56% | n/a | 0.0000 | 0.0000 | 0/1,690 (0.00%) | false |
| G9_blowout_minutes_hazard | 1,905 | 0 | 1,905 | 100.00% | 86.56% | n/a | 0.0000 | 0.0000 | 0/1,690 (0.00%) | false |
| G10_pace_total_anchor | 1,905 | 0 | 1,905 | 100.00% | 86.56% | n/a | 0.0000 | 0.0000 | 0/1,690 (0.00%) | false |

### Historical F1/F2 real-vig (overall) — gate attrition

| gate | N_in | signal_rejected | data_missing | pass_rate | hit_kept | hit_dropped | EV_model delta | EV_realized delta | posEV blocked | overtight |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| G0_data_validity_realvig | 232,884 | 0 | 0 | 100.00% | 50.00% | n/a | 0.0000 | 0.0000 | 0/4,049 (0.00%) | false |
| G1_game_line_certification | 232,884 | 0 | 232,884 | 100.00% | 50.00% | n/a | 0.0000 | 0.0000 | 0/4,049 (0.00%) | false |
| G2_independent_model_probability | 232,884 | 0 | 232,884 | 100.00% | 50.00% | n/a | 0.0000 | 0.0000 | 0/4,049 (0.00%) | false |
| G3_model_p_ge_0.89 | 232,884 | 231,053 | 0 | 0.79% | 95.30% | 49.64% | 0.0401 | 0.0334 | 3,619/4,049 (89.38%) | false |
| G4_ask_gt0_le_0.90 | 1,831 | 1,796 | 0 | 1.91% | 80.00% | 95.60% | 0.0200 | -0.0918 | 395/430 (91.86%) | true |
| G5_model_minus_ask_le_0.15 | 35 | 0 | 0 | 100.00% | 80.00% | n/a | 0.0000 | 0.0000 | 0/35 (0.00%) | false |
| G6_injury_status_clear | 35 | 0 | 35 | 100.00% | 80.00% | n/a | 0.0000 | 0.0000 | 0/35 (0.00%) | false |
| G7_confirmed_lineup_starter | 35 | 0 | 35 | 100.00% | 80.00% | n/a | 0.0000 | 0.0000 | 0/35 (0.00%) | false |
| G8_b2b_core_fouls_exclusion | 35 | 0 | 35 | 100.00% | 80.00% | n/a | 0.0000 | 0.0000 | 0/35 (0.00%) | false |
| G9_blowout_minutes_hazard | 35 | 0 | 35 | 100.00% | 80.00% | n/a | 0.0000 | 0.0000 | 0/35 (0.00%) | false |
| G10_pace_total_anchor | 35 | 0 | 35 | 100.00% | 80.00% | n/a | 0.0000 | 0.0000 | 0/35 (0.00%) | false |

### Data-missing vs signal-rejected (combined real-vig scope)

| gate | N_in | signal_rejected | data_missing | pass_rate |
|---|---:|---:|---:|---:|
| G0_data_validity_realvig | 288,235 | 0 | 5,741 | 98.01% |
| G1_game_line_certification | 282,494 | 0 | 282,494 | 100.00% |
| G2_independent_model_probability | 282,494 | 0 | 282,494 | 100.00% |
| G3_model_p_ge_0.89 | 282,494 | 272,584 | 0 | 3.51% |
| G4_ask_gt0_le_0.90 | 9,910 | 7,797 | 0 | 21.32% |
| G5_model_minus_ask_le_0.15 | 2,113 | 173 | 0 | 91.81% |
| G6_injury_status_clear | 1,940 | 0 | 1,940 | 100.00% |
| G7_confirmed_lineup_starter | 1,940 | 0 | 1,940 | 100.00% |
| G8_b2b_core_fouls_exclusion | 1,940 | 0 | 1,940 | 100.00% |
| G9_blowout_minutes_hazard | 1,940 | 0 | 1,940 | 100.00% |
| G10_pace_total_anchor | 1,940 | 0 | 1,940 | 100.00% |

### Over-tight gate findings

`G4 ask > 0 and ask <= 0.90` (strict rule from `engine/parlay_rules.py`) is the dominant over-tight gate:
- **F1F2_walkforward**: at gate N_in=1,831, signal rejected=1,796 (98.09%), hit_kept=80.00%, hit_dropped=95.60%, positive-EV blocked=395/430 (91.86%), strict overtight_flag=true, diagnostic(blocks>50% all & lowers hit)=true.
- **F3_dec2026_real_kalshi**: at gate N_in=8,079, signal rejected=6,001 (74.28%), hit_kept=84.94%, hit_dropped=94.22%, positive-EV blocked=1,167/3,030 (38.51%), strict overtight_flag=false, diagnostic(blocks>50% all & lowers hit)=true.
- **ALL_REALVIG**: at gate N_in=9,910, signal rejected=7,797 (78.68%), hit_kept=84.86%, hit_dropped=94.54%, positive-EV blocked=1,562/3,460 (45.14%), strict overtight_flag=false, diagnostic(blocks>50% all & lowers hit)=true.

Interpretation: the 90-cent ask cap rejects a large share of high-probability legs whose empirical hit rate is **higher** than the kept subset. On historical F1/F2 it rejects 1,796 legs (98.09%) while lowering hit rate; on F3 real Kalshi it rejects 6,001 p>=0.89 legs with 94.22% realized hit rate. The cap protects against high-price tail loss, but its marginal realized EV contribution is near zero at the margin; it should be replaced by an EV/edge-aware price cap and explicit fee-inclusive floor, not a blanket 90c ceiling.
- Strict over-tight rows flagged (blocks >50% of entering positive-EV legs and does not improve hit rate): **3**; diagnostic rows (blocks >50% of all legs and lowers hit rate): **9**.
  - F1F2_walkforward / G4_ask_gt0_le_0.90: kept hit=80.00%, dropped hit=95.60%, blocked posEV=91.86%.
  - F1F2_walkforward|NCAAB / G4_ask_gt0_le_0.90: kept hit=80.00%, dropped hit=95.62%, blocked posEV=91.86%.
  - book_game_contract / G4_ask_gt0_le_0.90: kept hit=80.00%, dropped hit=95.62%, blocked posEV=91.86%.
- Diagnostic over-tight examples:
  - F1F2_walkforward / G4_ask_gt0_le_0.90: N_in=1,831, dropped=1,796, kept hit=80.00%, dropped hit=95.60%.
  - F1F2_walkforward|NCAAB / G4_ask_gt0_le_0.90: N_in=1,816, dropped=1,781, kept hit=80.00%, dropped hit=95.62%.
  - F3_dec2026_real_kalshi / G4_ask_gt0_le_0.90: N_in=8,079, dropped=6,001, kept hit=84.94%, dropped hit=94.22%.
  - F3_dec2026_real_kalshi|NBA / G4_ask_gt0_le_0.90: N_in=2,918, dropped=2,281, kept hit=88.07%, dropped hit=93.69%.
  - F3_dec2026_real_kalshi|NCAAB / G4_ask_gt0_le_0.90: N_in=4,262, dropped=3,214, kept hit=82.16%, dropped hit=94.93%.
  - F3_dec2026_real_kalshi|NHL / G4_ask_gt0_le_0.90: N_in=899, dropped=506, kept hit=87.28%, dropped hit=92.09%.
  - book_game_contract / G4_ask_gt0_le_0.90: N_in=1,816, dropped=1,781, kept hit=80.00%, dropped hit=95.62%.
  - kalshi_ask / G4_ask_gt0_le_0.90: N_in=8,079, dropped=6,001, kept hit=84.94%, dropped hit=94.22%.

### Ticket-level rules (admitted legs, daily builder, F3 overall)

| gate | N_in | signal_rejected | data_missing | pass_rate | hit_kept | hit_dropped | EV_model delta |
|---|---:|---:|---:|---:|---:|---:|---:|
| T1_one_leg_per_player | 263 | 193 | 0 | 26.62% | 80.00% | 79.27% | 0.0032 |
| T2_max_2_per_game | 70 | 0 | 0 | 100.00% | 80.00% | n/a | 0.0000 |
| T3_joint_p_ge_0.10 | 70 | 0 | 0 | 100.00% | 80.00% | n/a | 0.0000 |
| T4_joint_ev_ge_0 | 70 | 0 | 0 | 100.00% | 80.00% | n/a | 0.0000 |

## Hypothesis verdict / why it worked or missed

- **Hypothesis 1 (start-date noise floor gate): SUPPORTED as a harness fix.** Start-date shifts alone create measurable ROI/Brier spread even with no strategy change; ticket-level k>=2 30d spreads are larger than leg-level spreads, so promotion requires `EV_variant - EV_control > 2 * Delta_control`.
- **Hypothesis 2 (trial deflation): SUPPORTED as a false-positive filter.** Across M_queue=597 and M_logged=4785 trials, 29 of 29 recent EDGE/PROMOTE candidates fail Holm-Bonferroni/DSR/noise checks; none is certified as an edge by this gate.
- **Hypothesis 3 (filter cascade attrition): SUPPORTED.** The current lock stack's `ask <= 0.90` gate is the main bottleneck; it drops high-hit, positive-EV legs without improving empirical hit rate. Data-missing gates (lineup/injury/blowout/certification) are separated from signal rejection and must be sourced or fail-closed explicitly.

## Limitations

- Historical F1/F2 football/hockey/NBA asks are real-vig book/consensus contract prices, not Kalshi execution asks; F3 real-Kalshi asks cover NBA/NCAAB/NHL only (no NFL settled tickers in results.jsonl across the Dec-2026 window).
- MLB has no available OOS leg ledger in this research folder.
- DSR uses normal return assumptions and a trial-SR dispersion proxy because per-candidate raw return series are not loaded; Holm-Bonferroni is the primary multiplicity bar.
- Candidate JSON extraction uses the most favorable reported raw p-value and median reported ROI; this is intentionally anti-conservative, so failures are conservative false-positive flags.
- Maker execution adverse-selection simulation is not run because no maker ROI/EDGE claim is made. If a maker claim is later promoted, FBQ-400's `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` is required first.

## Artifacts

- `research/freebuff_runs/xres033_control_drift_learning_loop_gate.py`
- `research/freebuff_runs/xres033_agentic_learning_loop_control_vs_variant_drift_audit.json`
- `research/freebuff_runs/xres033_agentic_learning_loop_control_vs_variant_drift_audit.md`
- Inputs (read-only): `research/freebuff_runs/slq037_pools.parquet`, `research/freebuff_runs/queue/queue.json`, `research/freebuff_runs/experiment_log.jsonl`, `research/forward_tracker/results.jsonl`, `research/model_continuous/quote_time_log/log/*.parquet`.

