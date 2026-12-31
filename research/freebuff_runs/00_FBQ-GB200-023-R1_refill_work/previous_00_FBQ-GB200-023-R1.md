# 00_FBQ-GB200-023-R1 — G_minutes_rest (NCAAB) lane report

**Lane:** GB200-023 / FBQ-GB200-023-R1 (refill pass 1)
**Sport:** NCAAB only (no pooling)
**Date run:** 2026-12-30 (America/Los_Angeles)
**Method:** Research-only filter scan on real Kalshi pregame asks (80–95% band). Discovery candidates frozen by rule; holdout scored once.

## Summary (measured, not certified)

- **Data gap (minutes/role):** The supplied NCAAB extracts contain **no player minutes/role/rest/B2B/three-in-four/blowout fields**. `real_distinct_legs.parquet` CBB rows have 0 non-null for `base_l5_min/base_l10_min/base_season_min/base_start_rate_l10/rest_days/b2b/opp_b2b/act_min/act_starter/blowout20/game_margin/proj_min_logged` (943 CBB rows total; 721 in 80–95 band). `fs_parlay_legs.parquet` NCAAB has no `f_min_mean/f_rest/f_b2b/f_three_in_four/f_blowout` etc. (68,286 rows; those columns are NBA-only). `real_legs_preholdout.jsonl` CBB has `minutes/l5_min/season_min/starter/dnp/n_prior` all null. Therefore **player-minutes/role effects cannot be tested** from these extracts.
- **What was testable (pregame-knowable proxies):** Schedule-derived team rest / back-to-back / 3-in-4 / prior-game margin (blowout) computed from `ncaab/fc_finals.parquet` (team-game schedule + final scores) and joined to priced NCAAB game-contract legs (`ncaab/oos_priced_legs.parquet`, `ncaab/holdout_priced_legs.parquet`). These are game/team context proxies, not player-minute features.
- **Discovery universe (real Kalshi asks):** `oos_priced_legs.parquet` 80–95% band = **5,532 legs / 517 games / 16 ET dates (2026-12-01..2026-12-16)**. Baseline hit 87.31% vs mean ask 88.67% (**-1.36pp**, Wilson lo 0.864, bootstrap p=0.0053). Ask source: real Kalshi pregame quotes per `research/gb200_zero_miss/ncaab/ncaab_calib.py` (oos_legs joined to forecasts; not synthetic fair==ask).
- **Holdout (untouched for selection):** `holdout_priced_legs.parquet` 80–95% band = **885 legs / 79 games / 2 ET dates (2026-12-28, 2026-12-29)**. Baseline 88.25% hit vs 88.56% ask (**-0.31pp**). Holdout was scored once after candidates were frozen.
- **Coverage caveat:** schedule rest features are missing for the first 5 discovery dates (2026-12-01..05 have no prior game in fc_finals window), so rest/B2B masks are evaluated on 4,017/5,532 OOS band legs (dates 2026-12-06..16) where `min_rest` is known; holdout has full coverage (885/885). All joins use ET game dates (`gd`/`game_day` strings) — no raw UTC `[:10]` slicing.
- **Multiple testing:** 72 filter variants + 8 contrast checks = **80 variants** in final ledger (`research/freebuff_runs/00_FBQ-GB200-023-R1_work/discovery_ledger_v2.csv`, `contrasts.csv`). BH q=0.10 applied within-family and overall (reported). No claim passes Bonferroni (not required here; BH used as screen). Fold stability = 4 date folds on OOS discovery.

## Candidate filters (frozen before holdout)

Freeze rule (pre-registered in code): `n>=100, dates>=5, games>=30, BH_pass_family_q10, fold_same_sign, |edge_pp|>=1.0`. 14 candidates froze; all were **negative-edge** (overpriced / avoid) signals, not positive edge.

| Sport | Rule (pregame-knowable) | Disc n / hit / ask | Disc edge | Disc fold edges (pp, 4 folds) | Holdout n / hit / ask | Holdout edge | Verdict |
|---|---|---:|---:|---:|---:|---:|---|
| NCAAB | `min_rest>=4` (both teams rested >=4d) | 1522 / 85.35% / 88.70% | -3.35pp (BHq=0.000, 4/4 folds neg) | [-3.42,-4.34,-3.52,-2.11] | 862 / 88.17% / 88.54% | -0.38pp | WEAK_CONFIRM (same sign, |edge|<0.5pp) |
| NCAAB | `min_rest>=3` | 3328 / 86.51% / 88.66% | -2.15pp (BHq=0.000, 4/4) | [-2.17,-2.34,-2.23,-1.87] | 862 / 88.17% / 88.54% | -0.38pp | WEAK_CONFIRM |
| NCAAB | `no_three_in_four` (game-level) | 4007 / 87.07% / 88.68% | -1.61pp (BHq=0.000, 4/4) | [-1.63,-1.46,-4.73,-1.30] | 885 / 88.25% / 88.56% | -0.31pp | WEAK_CONFIRM |
| NCAAB | `no_b2b` (no team on B2B) | 3940 / 87.11% / 88.68% | -1.57pp (BHq=0.008, 4/4) | [-1.52,-1.37,-3.56,-0.27] | 862 / 88.17% / 88.54% | -0.38pp | WEAK_CONFIRM |
| NCAAB | `min_games_matchup_ge10` (season-depth proxy) | 1536 / 85.68% / 88.66% | -2.99pp (BHq=0.000, 4/4) | [-3.58,-1.40,-3.13,-3.44] | 753 / 88.98% / 88.79% | +0.18pp | NOT_CONFIRMED (sign flipped) |
| NCAAB | `tempo_lt68` (slow predicted tempo) | 1805 / 86.21% / 88.71% | -2.50pp (BHq=0.000, 4/4) | [-2.31,-2.14,-2.39,-3.14] | 304 / 91.12% / 88.79% | +2.33pp | NOT_CONFIRMED (sign flipped) |
| NCAAB | `TOTAL & min_rest>=3` | 2028 / 85.36% / 88.72% | -3.36pp (BHq=0.000, 4/4) | [-11.56,-1.31,-2.01,-0.45] | 539 / 88.13% / 88.45% | -0.32pp | WEAK_CONFIRM |
| NCAAB | `min_games_matchup_lt8` (early-season proxy) | 887 / 85.34% / 88.54% | -3.20pp (BHq=0.005, 4/4) | [-20.13,-2.07,-1.71,-0.95] | 132 / 84.09% / 87.21% | -3.12pp | CONFIRMED_DIRECTION (same sign) |
| NCAAB | `baseline_all` (80–95 band) | 5532 / 87.31% / 88.67% | -1.36pp (BHq=0.005, 4/4) | [-2.01,-1.03,-1.21,-1.18] | 885 / 88.25% / 88.56% | -0.31pp | WEAK_CONFIRM |
| NCAAB | `any_prev_blowout15` (either team prior abs margin>=15) | 2667 / 86.69% / 88.56% | -1.87pp (BHq=0.008, 4/4) | [-3.04,-0.21,-3.31,-1.22] | 610 / 87.70% / 88.42% | -0.72pp | CONFIRMED_DIRECTION (same sign) |
| NCAAB | `band_90_95_no_b2b` (90–95c, no B2B) | 1905 / 90.97% / 92.65% | -1.68pp (BHq=0.016, 4/4) | [-2.33,-1.58,-0.78,-2.02] | 417 / 92.09% / 92.61% | -0.53pp | CONFIRMED_DIRECTION (same sign) |
| NCAAB | `nonconf_game` | 4411 / 87.51% / 88.59% | -1.08pp (BHq=0.050, 4/4) | [-1.28,-0.65,-1.83,-0.79] | 592 / 89.02% / 88.72% | +0.30pp | NOT_CONFIRMED (sign flipped) |
| NCAAB | `min_continuity_lt0_20` (low roster continuity proxy) | 3274 / 87.54% / 88.70% | -1.16pp (BHq=0.080, 4/4) | [-1.21,-0.52,-1.62,-1.27] | 471 / 87.90% / 88.65% | -0.75pp | CONFIRMED_DIRECTION (same sign) |
| NCAAB | `rested_ge3_no_blowout` | 1426 / 86.96% / 88.69% | -1.74pp (BHq=0.082, 4/4) | [-1.65,-0.60,-4.79,-0.66] | 341 / 89.15% / 88.89% | +0.26pp | NOT_CONFIRMED (sign flipped) |

**Verdict counts (frozen candidates):** CONFIRMED_DIRECTION=4, WEAK_CONFIRM=5, NOT_CONFIRMED=5, INCONCLUSIVE=0 (by rule). No positive-edge candidate passed the freeze screen.

## Contrast checks (descriptive)

| Contrast | OOS n1/hit/edge | OOS n2/hit/edge | OOS delta | Hold n1/hit/edge | Hold n2/hit/edge | Hold delta |
|---|---:|---:|---:|---:|---:|---:|
| any B2B vs no B2B | 77 / 87.01% / -2.10pp | 3940 / 87.11% / -1.57pp | -0.54pp | 23 / 91.30% / +2.22pp | 862 / 88.17% / -0.38pp | +2.59pp (n1 tiny) |
| min_rest<=2 vs >=3 | 689 / 89.99% / +1.19pp | 3328 / 86.51% / -2.15pp | +3.34pp | 23 / 91.30% / +2.22pp | 862 / 88.17% / -0.38pp | +2.59pp (n1 tiny) |
| min_rest==2 vs >=4 | 612 / 90.36% / +1.60pp | 1522 / 85.35% / -3.35pp | +4.95pp | 0 / NA | 862 / 88.17% / -0.38pp | NA (no holdout min_rest==2 rows) |
| any 3-in-4 vs none | 10 / 100% / +10.60pp | 4007 / 87.07% / -1.61pp | +12.21pp | 0 / NA | 885 / 88.25% / -0.31pp | NA (no holdout 3-in-4 rows) |
| any blowout20 vs none | 2115 / 86.24% / -2.40pp | 1902 / 88.07% / -0.67pp | -1.73pp | 544 / 87.68% / -0.67pp | 341 / 89.15% / +0.26pp | -0.93pp |
| prev abs margin >=20 vs <=10 | 2115 / 86.24% / -2.40pp | 864 / 87.15% / -1.46pp | -0.94pp | 544 / 87.68% / -0.67pp | 161 / 86.96% / -1.70pp | +1.03pp |
| TOTAL any B2B vs no B2B | 46 / 84.78% / -4.41pp | 2409 / 86.43% / -2.28pp | -2.13pp | 13 / 100% / +10.77pp | 539 / 88.13% / -0.32pp | +11.09pp (n1 tiny) |
| SPREAD any B2B vs no B2B | 27 / 88.89% / -0.22pp | 1376 / 88.52% / -0.27pp | +0.04pp | 10 / 80.00% / -8.90pp | 295 / 87.12% / -1.40pp | -7.50pp (n1 tiny) |

Contrast read: the only stable direction is **blowout20 prior game looks worse than no-blowout** on both OOS (-1.73pp delta) and holdout (-0.93pp delta), but both sides are still negative-vs-ask in OOS and mixed in holdout; this is not an actionable positive edge. B2B/rest contrasts are underpowered on holdout (only 23 B2B legs, 1 date slice) and flip sign.

## Interpretation / limits

- **No minutes/role confirmation possible.** The lane prompt asked for minutes/role/rest/B2B/3-in-4/blowout effects on 80–95% legs. Minutes/role: untestable with supplied NCAAB extracts (all-null). Rest/B2B/3-in-4/blowout: partially testable via schedule proxy on game-contract legs.
- **No positive edge found.** Every frozen candidate is negative edge vs ask (overpriced) or fails to replicate. The 4 "CONFIRMED_DIRECTION" results confirm *negative/near-zero* edge, not a taker edge.
- **Rest signal is confounded / unstable.** OOS shows worse hit-vs-ask for long rest (>=4d: -3.35pp, n=1522) than B2B (-2.10pp, n=77), which is counterintuitive and likely confounded by early-season schedule composition (missing-rest dates are 2026-12-01..05; rest>=4 dominates later OOS). Holdout has almost no B2B/short-rest sample (23 legs, 1 date) so rest comparisons do not replicate.
- **Holdout is thin (2 dates, 79 games).** Per instructions this is an untouched holdout scored once; small N means CONFIRMED_DIRECTION is directional only, not a tradable edge claim.
- **No ROI/EDGE claim.** Real Kalshi ask prices were used (not synthetic fair==ask). No maker-fill simulation was run; no maker ROI claimed. All edges are pre-fee/slippage directional diagnostics.
- **F3 coverage note:** OOS uses 16 unique ET dates from `oos_priced_legs.parquet` (real Kalshi pregame quotes, settled). Holdout uses 2 dates. This is not the quote_time_log+results.jsonl F3 universe; it is the existing NCAAB calibration/pricing extract.

## Bottom line

For NCAAB 80–95% game-contract legs (Dec 2026 OOS + Dec 28–29 holdout), **no pregame-knowable minutes/role/rest/B2B/3-in-4/blowout filter produced a confirmed positive edge**. The only replicated directions were small negative/near-zero effects (low-continuity, min_games<8, any prior 15+ blowout, 90–95 no-B2B) — useful only as caution flags, not as "bet this" rules. Minutes/role remains untestable until NCAAB player-minute features exist in derived extracts.

## Artifacts

- `research/freebuff_runs/00_FBQ-GB200-023-R1_work/run_023.py` (intermediate, team-side only)
- `research/freebuff_runs/00_FBQ-GB200-023-R1_work/run_023_v2.py` (final; game-level + team-side)
- `research/freebuff_runs/00_FBQ-GB200-023-R1_work/discovery_ledger_v2.csv` (72 filter rows)
- `research/freebuff_runs/00_FBQ-GB200-023-R1_work/frozen_candidates_v2.csv` (14 rows)
- `research/freebuff_runs/00_FBQ-GB200-023-R1_work/holdout_results_v2.csv` (14 rows)
- `research/freebuff_runs/00_FBQ-GB200-023-R1_work/holdout_all_filters_v2.csv` (72 rows)
- `research/freebuff_runs/00_FBQ-GB200-023-R1_work/contrasts.csv` (8 contrasts x 2 splits)
- `research/freebuff_runs/00_FBQ-GB200-023-R1_work/summary_v2.json`
