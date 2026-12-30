# FBQ-FS-20261228-1733-0019 refill v3 — game_lines_spread_total (near-miss + inverse side)

**Status:** RESEARCH ONLY. No bets/orders. No DB writes. No live model/code edits. No git push.
**Date (PT):** 2026-12-28. **Data cap:** ET slate_date <= 2026-12-26 (panel max 2026-12-26).
**Family:** `game_lines_spread_total` (ALL sports). Existing family state (hypothesis_families.jsonl row 11): versions_tested 34, dead_end 28, untested 6, verdict NO EDGE/inconclusive; not edited (committed file).

## What was tested (new this refill)
Built on existing read-only panel `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/entry_panel.parquet` (31,015 rows, 958 games, 20 ET dates 2026-12-03..2026-12-26; real Kalshi yes/no bid/ask only; pregame; spread<=5c; ET slate dates from game_start_utc; graded 98.0%; sigma_hist fit pre-2026-12-01 only; live model rows require model_generated_utc<=snapshot_ts_utc). No new DB access.

21 new variants (V60–V80) targeting the remaining untested/under-tested angles:
- Walk-forward (date-by-date OOS, prior-ROI gate; no refit/leak) NO-side inverse on near-miss rungs: spread depth==1 (V60/V70 strict), spread depth 2-5 (V61), total depth==1 (V62), total depth 2-5 (V63), combined near (V64), NCAAB depth==1 (V77).
- Static NO-side depth/ask-band splits for adjacent spread near-miss rung (V65 mid asks, V66 cheap NO <=0.40, V67 expensive NO >=0.60) and total depth==1 (V79).
- Main-rung NO inverse controls (V68 spread, V69 total) to confirm vig symmetry.
- Model-based NO edge on near spread (V71/V72 static thresholds on 1-model_p_hist-no_ask; V73 WF-gated) — diagnostic only; model_p_hist is leak-free by construction but this is not a promoted signal.
- Sport splits / controls: NCAAB near spread NO (V74), NBA near spread NO (V75), YES controls depth==1 spread/total (V76/V80), tight-ladder sigma_ratio<=0.90 YES WF (V78, tau pre-registered 0.10).

Evaluation: taker at real ask (YES=yes_ask, NO=no_ask); net ROI after exact Kalshi ceil fee `ceil(0.07*P*(1-P)*100)/100`; cluster-robust t by ET date (primary) and by game; 500x cluster bootstrap 95% CI by date; BH/Holm across the 21 v3 variants (reported per-variant). Promotion bar (pre-registered): ROI>0 AND cluster_t_date>=3.0 AND BH q<0.05 AND n>=30.

## Results (V60–V80)
| id | side | n | dates | roi_net | t_date | p | q_BH | verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| V60 | NO | 0 | 0 | n/a | n/a | n/a | n/a | INSUFFICIENT (WF gate never opened) |
| V61 | NO | 167 | 12 | -2.04% | n/a | n/a | n/a | INSUFFICIENT/NO EDGE |
| V62 | NO | 237 | 18 | -12.21% | -2.33 | 0.0198 | 0.099 | NO EDGE |
| V63 | NO | 116 | 12 | -24.06% | n/a | n/a | n/a | INSUFFICIENT/NO EDGE |
| V64 | NO | 438 | 13 | -11.01% | n/a | n/a | n/a | NO EDGE (WF-selected but negative) |
| V65 | NO | 1688 | 20 | -3.39% | -1.43 | 0.154 | 0.257 | NO EDGE |
| V66 | NO | 255 | 20 | -6.27% | -0.94 | 0.347 | 0.416 | NO EDGE |
| V67 | NO | 800 | 20 | -3.55% | -1.57 | 0.116 | 0.232 | NO EDGE |
| V68 | NO | 907 | 20 | -4.45% | -1.57 | 0.116 | 0.232 | NO EDGE |
| V69 | NO | 896 | 20 | -6.83% | -1.68 | 0.093 | 0.224 | NO EDGE |
| V70 | NO | 0 | 0 | n/a | n/a | n/a | n/a | INSUFFICIENT (strict WF gate never opened) |
| V71 | NO | 412 | 20 | -10.13% | -2.27 | 0.023 | 0.099 | NO EDGE |
| V72 | NO | 21 | 9 | +6.73% | 0.27 | 0.789 | 0.789 | INSUFFICIENT (n=21) |
| V73 | NO | 0 | 0 | n/a | n/a | n/a | n/a | INSUFFICIENT (WF gate never opened) |
| V74 | NO | 2497 | 20 | -6.87% | -2.64 | 0.0083 | 0.075 | NO EDGE (closest negative) |
| V75 | NO | 468 | 20 | +2.14% | 0.38 | 0.707 | 0.771 | POSITIVE but not significant |
| V76 | YES | 1778 | 20 | -7.76% | -2.73 | 0.0063 | 0.075 | NEGATIVE control |
| V77 | NO | 0 | 0 | n/a | n/a | n/a | n/a | INSUFFICIENT (WF gate never opened) |
| V78 | YES | 0 | 0 | n/a | n/a | n/a | n/a | INSUFFICIENT (WF gate never opened) |
| V79 | NO | 1781 | 20 | -5.01% | -1.37 | 0.171 | 0.257 | NO EDGE |
| V80 | YES | 1781 | 20 | -6.47% | -1.76 | 0.078 | 0.224 | NO EDGE (control) |

**Summary:** TOTAL 21, POS (n>=30) 1 (V75 +2.14%), BH-sig 0, PROMO 0.

## Interpretation
- **No edge.** The only positive n>=30 variant (V75 NBA near-spread NO, +2.14%) is far from significant (t=0.38, q=0.77) and is a post-hoc sport slice; it does not survive multiple-testing context (59 prior variants in v1/v2 all non-promoting).
- **Inverse-side hypothesis fails after vig.** Adjacent spread near-miss rung: NO = -3.23% (V56, v2) vs YES = -7.76% (V76) — NO is *less bad* but still negative; the vig consumes both sides. Same pattern for totals depth==1 (NO -5.01% vs YES -6.47%). This is consistent with efficient-ish pricing plus fee/spread, not a mispriced inverse.
- **Walk-forward gates do not rescue it.** All WF-gated near-miss inverse variants either never opened (insufficient prior positive evidence) or opened on negative OOS (V62 -12.21%, V64 -11.01%). This is the expected outcome under no-edge.
- **Model edge filter does not rescue it.** Model NO edge>=0.02 on near spread is -10.13% (V71, n=412); stronger threshold has n=21 only.
- **Main-rung NO controls are also negative** (V68 -4.45%, V69 -6.83%), confirming the baseline vig drag.

## Guardrails / compliance
- **No synthetic-ask ROI claims:** all prices are real Kalshi `yes_bid/yes_ask/no_bid/no_ask` from quote_time_log-derived panel; no `translated_main_fair`/zero-vig rows used. 
- **ET slate-date joins:** panel uses ET `sd` (America/New_York) from game_start_utc; no UTC `[:10]` slicing. Max date 2026-12-26.
- **Coverage:** 20 ET dates, 31,015 rows, 958 games (full available Dec 2026 entry panel per 0019 build). This is not a single-date `real_kalshi_combos.jsonl` study.
- **No maker-ROI claim / no maker fill sim:** all ROIs are taker-at-real-ask with exact ceil fee; no maker fill/adverse-selection simulation invoked (not needed since no positive candidate).
- **Leakage:** sigma_hist fit pre-2026-12-01 only; WF variants use prior-date-only gate; live model rows filtered to model_generated_utc<=snapshot_ts_utc in panel build.
- **No DB writes / no live model edits / no bets / no git push.** No recursive grep over data/ or *.db.
- **Disk:** outputs small (<1 MB).

## Verdict
**NO EDGE / INCONCLUSIVE (negative).** No variant passes the promotion bar. The near-miss rung inverse-side angle is not exploitable on this panel after real asks + exact fees. Recommend keeping family `game_lines_spread_total` as NO EDGE/inconclusive; do not promote.

## Artifacts
- `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/run_v3_variants.py` (this refill script)
- `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/refill/variant_results_v3.json`
- `research/freebuff_runs/fbq_fs_20261228_1733_0019_work/refill/variant_ledger_v3.csv`
- this report
