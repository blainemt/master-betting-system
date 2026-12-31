# FBQ-989 — Cross-sport transfer of the tight-width NO-side 95c gate

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). **Confidence: high** that the frozen NCAAF gate does not transfer as a positive real-ask edge to NBA/NCAAB/NFL/NHL; the failure is consistent across pre-holdout seasonal walk-forward, Dec-2026 F3 Design B, and the 2026-12-28+ holdout. Caveat: the settled quote+results holdout has only **2 ET dates** (2026-12-28/29; Dec 30–31 unsettled) and **NFL game-market outcomes are absent** from `research/forward_tracker/results.jsonl`, so the NFL holdout row is un-evaluable from that source.

**Strongest counterargument first:** The parent NCAAF result (`N22_narrow<=2c_side=no_ask>=0.95`: n=366, hit 96.72% vs 95.00c ask, folds 3/3, NOT CONFIRMED for lack of NCAAF holdout) could be a real sport-specific tight-quote favorite-longshot mechanism, and with only 2 settled holdout dates the pooled cross-sport holdout test has low power; a small sport-specific effect (e.g., NBA +1.65pp on n=98 or NHL n=19) cannot be excluded with high precision. Even so, the pre-holdout OOS panels have ample power and are decisively negative.

Preregistration: `fbq989_preregistration.json` (frozen gate, primary test, placebo, multiplicity plan; SHA-256 stored in the JSON metrics).

## Data and fixed split (verified)

- **Pre-holdout multi-sport panel:** `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` — 50,022 real Kalshi legs, 2025-11-03..2026-12-26, ask 0.85–0.95, columns `date, sport, game, player, team, stat_family, leg_type, kalshi_ticker, side, bid, ask, quote_minutes_before_start, outcome_hit`. Available seasons are **2025-26** (2,004 rows; only NCAAB with gate rows n=77) and **2026-27** (48,018 rows); 2023-24/2024-25 are not present in local derived files. Walk-forward: train 2025-26 → test 2026-08-01..10-31 (W1); train through 10-31 → test 11-01..11-30 (W2); train through 11-30 → test 12-01..12-26 (W3). **Never fit on 2026-11-28/29 or on holdout dates.**
- **Holdout / F3 panel:** `research/model_continuous/quote_time_log/log/*.parquet` (real Kalshi quotes) joined on `ticker` to `research/forward_tracker/results.jsonl` (settled binary `yes/no`). Canonical quote = pregame `ask_valid` snapshot with complete `bid` and `ask`, `minutes_to_tip >= 0`, closest to 60 min before tip per ticker+side. ET slate date = `game_date_pt`. Coverage in the F3 window 2026-12-03..12-27: **33,736 tickers / 22 dates / 67,455 side-rows** (gate passed: >=15 dates and >=23k legs); all-Dec joined: 37,534 tickers / 24 dates. Holdout 2026-12-28/29: 7,596 side-rows, 3,798 tickers, 114 games. The brief's `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet` path is absent; local verified Kalshi quote panels exist at `research/freebuff_runs/fbq920_work/upload_input/data/` and `research/model_continuous/quote_time_log/`; real asks/bids from quote_time_log were used, no synthetic prices.
- **Blaine's selected tickets (selection-bias diagnostics only):** `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` holdout rows 663 (CBB 263, NBA 307, NFL 31, NHL 62), and `research/claude_handoff/real_ticket_legs_export.csv` (24,798 rows; joined to quote_time_log by ticker and ET slate date `game_date_pt`, not placement UTC date). `data/real_kalshi_combos.jsonl` verified row types: 2,881 rows = 1,366 ticket-like + 1,093 `leg_grades` + 422 leg_grades-like; 1,515 rows carry `legs`; 64,546 leg entries; `side_ask` 59,000, `side_bid` 11,564, `outcome` 46,729, ticker-dated holdout entries 21,843 (repeated grading rows, not distinct legs). Most legs lack a bid, so width cannot be formed for most; no synthetic price was substituted.
- **Controls:** no database opened or modified; no bets/APIs; no git commit/push.

## Frozen gate and primary holdout test

Gate (unchanged from GB200-035-R1): `width = ask - bid <= 0.02` AND `side == 'no'` AND `ask >= 0.95`. Primary test preregistered: pooled transfer-sport hit rate above ask on ET dates >= 2026-12-28, price-matched placebo `width > 0.02, side='no', ask >= 0.95`. Fee per contract = `ceil(0.07*p*(1-p)*100)/100` with p=ask; ROI = sum(hit − cost)/sum(cost).

**Holdout gate/placebo (quote_time_log + results):**

| Cell | n | ET dates | Games | Hit | Mean ask | Mean mid | Hit−Ask | Hit−Mid | Fee ROI | ROI date CI | ROI game CI | p(edge) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| Gate ALL_TRANSFER | 333 | 2 | 82 | 96.09% | 96.95c | 96.17c | **−0.86pp** | −0.07pp | **−1.90%** | [−2.22%, −0.57%] | [−5.12%, +0.62%] | 0.344 |
| Placebo ALL_TRANSFER | 97 | 2 | 50 | 93.81% | 97.30c | 94.81c | −3.48pp | −0.99pp | −4.56% | [−5.38%, +1.18%] | [−11.17%, +0.70%] | 0.243 |
| Gate NBA | 98 | 2 | 13 | 97.96% | 96.31c | 95.57c | +1.65pp | +2.39pp | +0.67% | [−0.88%, +1.33%] | [−2.70%, +2.81%] | 0.316 |
| Gate NCAAB | 216 | 2 | 58 | 95.37% | 97.39c | 96.58c | −2.02pp | −1.21pp | −3.07% | [−3.87%, +2.15%] | [−7.51%, +0.31%] | 0.381 |
| Gate NHL | 19 | 2 | 11 | 94.74% | 95.37c | 94.53c | −0.63pp | +0.21pp | −1.69% | [−9.44%, +3.97%] | [−18.58%, +3.98%] | 0.936 |
| Gate NFL | 0 | 0 | 0 | — | — | — | — | — | — | — | — | — |
| Gate ask==0.95 (sensitivity) | 76 | 2 | 48 | 96.05% | 95.00c | 94.27c | +1.05pp | +1.78pp | +0.05% | [−0.87%, +4.17%] | [−5.06%, +4.17%] | 0.601 |

Ask distribution of holdout gate legs: 0.95 n=76 hit 96.05%; 0.96 n=60 hit 93.33%; 0.97 n=55 hit 98.18%; 0.98 n=87 hit 96.55%; 0.99 n=55 hit 96.36%. The pooled hit−ask is negative because the canonical ask is 96.95c; the `ask==0.95` slice is essentially flat (+1.05pp raw, +0.05% after fees) and its CIs include negative. **NFL holdout is missing because 0 of 2,282 Dec-2026 NFL tickers in quote_time_log (`KXNFLSPREAD/TOTAL/GAME`) join `results.jsonl`.**

## Pre-holdout seasonal walk-forward (frozen gate)

Descriptive overall (all pre-holdout rows): gate NBA n=781 hit 92.96% (−2.04pp vs 95c); NCAAB n=548 93.80% (−1.20pp); NFL n=606 94.22% (−0.78pp); NHL n=75 92.00% (−3.00pp); NCAAF reference n=366 96.72% (+1.72pp, parent); ALL_TRANSFER n=2,010 93.53% (−1.47pp). 2025-26 NCAAB gate n=77 hit 96.10% (training season only).

| WF fold (test window) | Pooled gate n | Dates | Hit | Mean ask | Hit−Ask | Fee ROI |
|---|---:|---:|---:|---:|---:|---:|
| W1 2026-08-01..10-31 | 385 | 19 | 93.51% | 95.00c | −1.49pp | −2.60% |
| W2 2026-11-01..11-30 | 716 | 30 | 94.13% | 95.00c | −0.87pp | −1.94% |
| W3 2026-12-01..12-26 | 832 | 24 | 92.79% | 95.00c | −2.21pp | −3.35% |
| **WF pooled OOS** | **1,933** | **73** | **93.43%** | **95.00c** | **−1.57pp** | **−2.68%** |

WF pooled OOS: ROI date CI [−3.79%, −1.55%], game CI [−3.92%, −1.53%], edge date CI [−2.64pp, −0.49pp], p(edge)=0.0076; **folds positive 0/3** (also 0/3 on each sport with evaluable rows). Gate fails ROI, CI, direction-consistency, and multiplicity.

## Dec-2026 F3 Design B execution check

Canonical rolling-origin folds from `fbq911_canonical_dec2026_date_folds.csv` (train ≤12-06 → test 12-07..13; train ≤12-13 → test 12-14..19; train ≤12-19 → test 12-21..27; only earlier dates fitted). Coverage passes: 33,736 tickers / 22 ET dates / 67,455 side-rows in the F3 window; 18 test dates.

| F3 test cell | n | ET dates | Hit | Mean ask | Hit−Ask | Fee ROI |
|---|---:|---:|---:|---:|---:|---:|
| Fold 1 ALL_TRANSFER gate | 725 | 7 | 94.76% | 96.86c | −2.10pp | −3.17% |
| Fold 2 ALL_TRANSFER gate | 454 | 4 | 96.70% | 96.74c | −0.04pp | −1.06% |
| Fold 3 ALL_TRANSFER gate | 838 | 6 | 96.54% | 96.97c | −0.43pp | −1.46% |
| **F3 pooled gate** | **2,017** | **17** | **95.93%** | **96.88c** | **−0.94pp** | **−1.98%** |

F3 pooled gate ROI date CI [−3.19%, −1.06%], game CI [−3.03%, −1.10%], edge date CI [−2.11pp, −0.04pp], p(edge)=0.093. F3 placebo is also negative (Fold 2 ALL_TRANSFER −4.26pp, BH q=0.022; Fold 2 NCAAB −5.23pp, BH q=0.013).

## Model comparison (Brier / log-loss)

Logistic calibration model on training dates only: features `ask, mid, width, side_no, width<=2c, sport dummies`. Returned probabilities beat neither market measure.

| Panel | n | Dates | Brier model / ask / mid / B1close | Log-loss model / ask / mid / B1close |
|---|---:|---:|---|---|
| Seasonal WF transfer (85–95) | 37,202 | 73 | 0.09598 / 0.09590 / 0.09587 / 0.09587 (B1=mid proxy) | 0.33982 / 0.33988 / 0.33883 / 0.33883 |
| Seasonal WF gate rows | 1,933 | 73 | 0.06151 / 0.06163 / 0.06142 / 0.06142 | 0.24353 / 0.24475 / 0.24264 / 0.24264 |
| F3 Design B transfer | 55,045 | 18 | 0.12813 / 0.12814 / 0.12748 / 0.12729 | 0.41375 / 0.41350 / 0.41009 / 0.40954 |
| F3 gate rows | 2,017 | 17 | 0.04015 / 0.03892 / 0.03885 / 0.03880 | 0.17976 / 0.16990 / 0.16825 / 0.16756 |

Seasonal: no Brier/log-loss win vs ask or mid (all p≥0.051; beats flags False). F3: model is significantly **worse** than Kalshi mid and B1 close on log-loss (Δ = −0.00366 and −0.00421, p=3e−5 and 2e−5; Holm q=0.0037 and 0.0022) and on Brier vs B1 (Holm q=0.0369). `beats_market` check fails.

## Zero-miss P0 for K=5/10/15 one-leg-per-game same-slate tickets

Gross taker-ask diagnostic (product of single-leg asks; not executable combo ROI; fees/liquidity not modeled).

| Panel / scope | K | Tickets n | Dates | P0 | Implied P0 | Edge | Median payout | ROI (gross) | p |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Holdout ALL_TRANSFER | 5 | 400 | 2 | 75.0% | 88.7% | −13.7pp | 1.13x | −15.5% | 0.0022 |
| Holdout ALL_TRANSFER | 10 | 400 | 2 | 51.7% | 78.8% | −27.0pp | 1.28x | −34.6% | 0.063 |
| Holdout ALL_TRANSFER | 15 | 400 | 2 | 32.5% | 70.1% | −37.6pp | 1.46x | −54.4% | 0.091 |
| Pre-holdout ALL_TRANSFER | 5 | 9,584 | 68 | 71.7% | 77.4% | −5.66pp | 1.29x | −7.3% | 0.070 |
| Pre-holdout ALL_TRANSFER | 10 | 7,110 | 44 | 53.7% | 59.9% | −6.19pp | 1.67x | −10.3% | 0.198 |
| Pre-holdout ALL_TRANSFER | 15 | 5,593 | 33 | 35.4% | 46.3% | −10.91pp | 2.16x | −23.5% | 0.055 |
| F3 ALL_TRANSFER | 5 | 3,001 | 16 | 77.5% | 89.1% | −11.60pp | 1.12x | −13.2% | 0.0038 |
| F3 ALL_TRANSFER | 10 | 3,000 | 15 | 56.2% | 79.4% | −23.19pp | 1.25x | −30.0% | 0.0022 |
| F3 ALL_TRANSFER | 15 | 2,290 | 15 | 49.6% | 72.4% | −22.84pp | 1.38x | −33.5% | 0.0231 |

Holdout per-sport: NBA K5 n=126 (1 date) P0 100.0% vs 89.4% implied, ROI +11.9%; NBA K10/K15 n=0 (need ≥K distinct games/date); NCAAB K5 85.0% vs 90.6% (−5.8% ROI), K10 47.3% vs 85.3% (−44.4%), K15 29.5% vs 78.9% (−62.4%); NHL K5 n=7 85.7% vs 78.4%; NHL K10/K15 n=0. Pre-holdout NCAAB K15 n=1,002 P0 17.0% vs 46.3% (−63.4%, p=0.0037) is BH-significant negative. F3 K5/K10/K15 pooled cells are all BH-significant negative. No ticket cell passes ROI/CI/multiplicity.

## Multiplicity

Global ledger: **162 rows** (141 with finite p; 21 skipped/not evaluable). BH q ≤ 0.05: **14**; Holm ≤ 0.05: **4**. The 4 Holm-significant cells are all **against** the gate/model: F3 model log-loss vs mid (q=0.0037), F3 model log-loss vs B1close (q=0.0022), F3 model Brier vs B1close (q=0.0369), and `kalshi_spread_skew` high-vs-low edge contrast (effect −2.30pp, Holm=0.018). BH-only significant cells include two tiny positive NHL F3 gate cells (F3_2 n=13 +4.62pp, F3_3 n=35 +4.63pp; both fail Holm and contradict NHL pre-holdout −3.00pp and holdout −0.63pp), negative ticket cells, negative placebo cells, and negative model/feature tests. No gate or primary cell passes both BH and Holm with positive direction.

## Mandatory autonomous feature discovery (10 candidates, strict WF)

All candidates were invented before scoring and WF-tested with threshold/standardization/coefficients fitted only on earlier dates; every test is in the global BH/Holm ledger. **0 of 10 candidates improves OOS log-loss with positive p≤0.05.** The only BH-significant feature result is negative: higher `kalshi_spread_skew` (ask−mid at the 60m quote) predicts a lower residual hit−ask by −2.30pp (p=0.00013, BH q=0.006, Holm p=0.018).

| Candidate | Verified source & columns | Population | n | Dates | OOS Δlog-loss (base − feat) | p | Edge high−low | p | BH q / Holm |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `nba_player_q1_minutes_prior` | `feature_mart/pbp/nba_player_box.parquet`: `player_name, slate_date_et, q1_minutes, team_abbrev` | NBA player legs (PBP Dec 20–26; WF Dec21–23→23, Dec21–23→25–26) | 793 | 2 | −0.00181 | 0.353 | +1.09pp | 0.675 | 0.677 / 1.0 |
| `nba_player_q4_share_prior` | same: `player_name, slate_date_et, q4_minutes, minutes_box, team_abbrev` | NBA player legs | 793 | 2 | −0.00203 | 0.274 | +2.63pp | 0.438 | 0.577 / 1.0 |
| `nba_team_3pa_rate_prior` | same: `team_abbrev, slate_date_et, tpa, fga` | NBA team/player legs | 1,072 | 3 | −0.00124 | 0.0042 | −0.89pp | 0.766 | 0.042 / 0.537 (negative effect) |
| `nfl_team_proe_prior3` | `feature_mart/pbp/nfl_team_opportunity.parquet`: `team, game_date, team_pass_oe` | NFL legs | 2,809 | 25 | −0.00028 | 0.599 | +0.80pp | 0.648 | 0.883 / 1.0 |
| `nfl_team_rz_pass_share_prior3` | same: `team, game_date, team_red_zone_passes, team_red_zone_plays` | NFL legs | 2,809 | 25 | −0.00025 | 0.705 | −1.30pp | 0.426 | 0.929 / 1.0 |
| `nfl_team_air_yards_prior3` | same: `team, game_date, team_air_yards, team_plays` | NFL legs | 2,809 | 25 | −0.00050 | 0.633 | −0.10pp | 0.960 | 0.900 / 1.0 |
| `kalshi_micro_std` | `model_continuous/quote_time_log/log/*.parquet`: `ticker, side, ask, minutes_to_tip, snapshot_ts_utc, game_date_pt` (earlier-only window) | F3 transfer legs 0.85–0.99 | 14,563 | 18 | −0.00001 | 0.768 | −0.62pp | 0.194 | 0.941 / 1.0 |
| `kalshi_staleness` | same: `minutes_to_tip` | F3 transfer legs | 15,190 | 18 | −0.00227 | 0.339 | +0.69pp | 0.118 | 0.673 / 1.0 |
| `kalshi_spread_skew` | same: `bid, ask` | F3 transfer legs | 15,190 | 18 | −0.00001 | 0.216 | −2.30pp | 0.00013 | 0.499 / 1.0 (edge contrast BH 0.006 / Holm 0.018) |
| `kalshi_ask_momentum` | same: `ask` vs earlier-window mean ask | F3 transfer legs | 14,563 | 18 | −0.00014 | 0.234 | −0.65pp | 0.136 | 0.519 / 1.0 |

Notes: NBA PBP (`research/feature_mart/pbp/nba_player_box.parquet`) covers only 2026-12-20..26 (51 games), so NBA PBP tests have only 2–3 test dates; NHL PBP TOI/shift files cover only 2026-03-28..29 and do not overlap the 2026-27 Kalshi legs; `research/feature_mart/prop_lines` ends 2026-01-04 (NFL), 2026-04-12 (NBA), 2026-10-20 (NHL) and cannot join Dec-2026. These are coverage limitations, not substituted inputs.

## Holdout selection-bias diagnostics (not EDGE inputs)

- `real_distinct_legs.parquet` holdout rows (placed_date ≥12-28): 663 (CBB 263, NBA 307, NFL 31, NHL 62). Only 206 match the quote panel (all 2026-12-29); gate rows n=7 (CBB), hit 6/7=85.7% vs ask 95.29% (−9.57pp), fee ROI −10.98%, 1 date. Blaine's selected ticket legs are non-representative.
- `real_ticket_legs_export.csv` matched to quote panel holdout settled rows: 570 rows on 2026-12-29; gate n=14 (NCAAB), hit 13/14=92.86% vs ask 95.14% (−2.29pp), fee ROI −3.42%, 1 date. Selection-biased diagnostic only.
- `data/real_kalshi_combos.jsonl` field audit above: most legs lack `side_bid`, so width cannot be applied to all; no synthetic prices were used.

## Guardrails and limitations

- **Real Kalshi asks/bids only**; `translated_main_fair` synthetic rows used = **0**. Exact ceil fee applied per contract for all ROI cells. Spread-proxy diagnostics are not maker claims; no maker ROI claim is made (no maker-fill simulation run; shadow_quotes was offloaded/empty per brief).
- **ET dates:** D1 `date` is the ET slate date; quote panel uses `game_date_pt`; export/rdl joins use quote_time_log's `game_date_pt` (not UTC placement strings); no box-score UTC slicing.
- **No fitting on 2026-11-28/29 and no fitting on 2026-12-28+**; holdout rows were scored once with the frozen gate. F3 folds fit only on earlier dates.
- **B1_market_close:** quote panel uses the closing pregame snapshot (nearest tip) mid; D1 has no separate close quote, so B1 proxy = quote mid (stated in JSON); this makes the seasonal B1 check identical to Kalshi mid.
- **Missing data:** NFL holdout/F3 outcomes absent from `results.jsonl` (0/2,282 Dec NFL tickers joined; series KXNFLSPREAD/KXNFLTOTAL/KXNFLGAME); 2023-24/2024-25 seasons absent locally; holdout settled dates = 2 (Dec 28–29); NCAAF has zero holdout rows (parent remains unconfirmed).
- **No database opened or modified; no bets/order/RFQ calls; no live files or running processes touched; no raw prediction dumps created (not EDGE/DEPLOYABLE FIX → preds CSV not kept).**

## Why NO EDGE and next branches

The frozen gate produces a **negative hit−ask gap pooled in every OOS evaluation** (holdout −0.86pp; seasonal WF −1.57pp; F3 −0.94pp), **negative fee-adjusted ROI with CIs crossing or below zero** (holdout −1.90%, date CI lower −2.22%; WF −2.68%, both CI lower bounds <0; F3 −1.98%, both CI lower bounds <0), **0/3 positive seasonal folds**, **no model win over Kalshi mid/B1 close** (F3 log-loss significantly worse), and **no BH+Holm pass in the positive direction**. The price-matched placebo is also negative (−3.48pp holdout; F3 negative). The tight-width NO-side 95c gate does not transfer to NBA/NCAAB/NFL/NHL at real asks.

Next branches:
1. Re-run the frozen gate unchanged on >=15 settled post-2026-12-30 ET dates once forward results accumulate (NBA/NCAAB/NHL/NFL), restoring a results source that covers NFL game markets; do not re-tune the 2c/95c/NO thresholds.
2. Test the parent mechanism only on game-line/team legs (`Spread`/`ML`) at real asks <=0.95 with a fill-conditional maker simulation before any ROI claim; drop >=0.96c asks where the payoff ceiling and ceil fees force non-positive ROI.

## Artifacts

- Report: `research/freebuff_runs/fbq989_corr_tight_width_no_side_gate_cross_sport_transfer.md`
- Metrics (compact JSON, full ledger): `research/freebuff_runs/fbq989_corr_tight_width_no_side_gate_cross_sport_transfer.json`
- Script: `research/freebuff_runs/fbq989_corr_tight_width_no_side_gate_cross_sport_transfer.py`
- Preregistration: `research/freebuff_runs/fbq989_preregistration.json`
- OOS predictions CSV: not written (verdict not EDGE/DEPLOYABLE FIX). No raw prediction dumps kept.
