# FBQ-FS-20261229-1856-0150 — 1Q/1H team total mispricing (NBA) at 85-90c vs full-game lines

**Verdict: CERTIFIED OOS GATE-PASS CANDIDATE — research only, forward-shadow required, NOT DEPLOYABLE.** The predeclared gate produced **1 certified cell** out of 72 formal new variants: `NBA|1H|TEAMTOTAL|85-90|YES|hist1hshare_low` (n=89 OOS legs, 21 dates, 74 games, hit 95.5% vs mean ask 87.2%, post-fee ROI +8.32% one-contract / +8.35% flat-$1, date-cluster t=4.05, BH q=0.0223). It passes frozen evaluator + blind recompute (`PROMOTE_OK`, 8/8 claims MATCH, split CLEAN). `DEPLOYABLE_FIX=False`: small train n (20 legs), only 11 OOS teams, single cell in a 72-variant family; forward-shadow only on ET dates after 2026-12-26. All other new variants and the 1Q TOTAL proxy show no reliable edge.
Research only. No orders, bets, trading APIs, live-model edits, DB writes, or git commit/push.

## 1. Scope, data and the 1Q team-total data limitation
- **Data**: real Kalshi pre-tip top-of-book quotes from the frozen derived period panel `research/strategy_lab/leg_selection_grid_data/periods/snapshots.json` + settled outcomes/`floor_strike` from `mk_*.json` (read-only derived files; no DB opened).
- **Panel**: 79,340 raw ticker rows, 49 ET dates, 2026-11-06..2026-12-26. After bid-ask <= 5c filter: 61,484 rows. NBA early target+control legs (1H TEAMTOTAL, 1H TOTAL control, 1Q TOTAL, both sides): 28,478; 1,957 legs in 85-90c; 1,206 target-market legs (1H TEAMTOTAL + 1Q TOTAL) in 85-90c.
- **1Q team-total limitation**: the frozen Kalshi period family set has `KXNBA1HTEAMTOTAL` but **no `KXNBA1QTEAMTOTAL` family** (rows=0). 1Q team totals cannot be tested directly; 1Q is tested on **NBA 1Q TOTAL** (game total) as the early-period proxy. This is a genuine data gap, not a silent substitution.
- **Full-game lines**: `research/freebuff_runs/matchup_rating_work/consensus_games.parquet` (NBA, opening lines only: `open_total`, `open_home_spread`; no closing lines). Join: 319/328 games (97.3%).
- **New pregame inputs (no leakage):**
  - Pre-2026 historical team scoring from study 0809-0006 derived files, seasons <= 2025-26 only: 2025-26 1H team scoring/share (82 team-games/team) and 2023-26 Q1 team scoring/share (246 team-games/team); 30 NBA teams mapped to period codes.
  - 2026-27 ET-dated score panel (`rolling_2026_panel.parquet`, 466 games / 64 dates, 2026-10-20..2026-12-26); ET date verified 100% from `date_utc` UTC -> America/New_York. Rolling 1H/Q1/rest/defense stats use only rows with `et_date < slate_date`, last 10 games, min 3.
- **Guardrails**: ET slate date via `tip_ts` UTC -> America/New_York (loader-date match share=0.935); max date 2026-12-26; Nov 28-29 excluded (rows after filter=0); `quote_ts < tip_ts`=True; `0 < bid <= ask < 1`=True; spread <= 5c; real asks/bids only (no `translated_main_fair`/zero-vig synthetic asks); exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; no maker-priced ROI/EDGE claim (taker ROI only, so no maker adverse-selection simulator claim is made).
- **Walk-forward folds**: F1 train <=11-30 / test 12-01..12-10; F2 train <=12-10 / test 12-11..12-18; F3 train <=12-18 / test 12-19..12-26. All split thresholds and calibration coefficients fitted on train dates <= 2026-11-30 only.

## 2. Predeclared variants and multiple-testing ledger
All 140 ledger rows are in `FBQ-FS-20261229-1856-0150_1q_1h_team_total_mispricing_multiple_testing_ledger.csv`. **Primary BH family = 72 new predeclared real-ask variants** (NBA target markets at 85-90c, both sides, exact same-ticker inverse):
- **D1_hist_1h_scoring_ctx (16)**: pre-2026 (2025-26) team 1H scoring level/share on 1H TEAMTOTAL; pre-2026 (2023-26) matchup Q1 scoring sum/share on 1Q TOTAL.
- **D2_rolling_1h_scoring_ctx (20)**: 2026-27 in-season rolling prior-10 team 1H scoring level/share and opponent 1H points allowed (1H TEAMTOTAL); matchup Q1 pace and Q1 offense sum (1Q TOTAL).
- **D4_schedule_rest_ctx (11 passed min-n of 16 attempted)**: strictly-prior-date opponent back-to-back flag and rest differential (1H TEAMTOTAL; 1Q TOTAL).
- **D5_opponent_defense_ctx (4)**: opponent prior-10 full-game points allowed (1H TEAMTOTAL).
- **D6_price_microbands (13 passed min-n of 20 attempted)**: 1c sub-bands 85-86..89-90 inside 85-90c (1H TEAMTOTAL, 1Q TOTAL, both sides).
- **D7_nearmiss_fine (8)**: finer near-miss bands 83-85 and 90-91 (1H TEAMTOTAL, 1Q TOTAL, both sides), exact inverse checked.
- **Predeclared min-n filter**: 13 attempted cells failed (n_oos<30 or dates<6); they are listed in results JSON `skipped_min_n` and are not in the BH family.
- **Baseline/reproduction (not in primary BH)**: 6 coarse 85-90 cells (MA-01 + 1H TOTAL control + 1Q TOTAL), band grid 70-95c, boundary near-miss reproduction (80-85, 82-85, 90-92, 92-95), and 3 strict walk-forward selector folds.
- **BH**: primary over 72 formal variants: **q<=0.05: 1**. Conservative BH over all 140 ledger rows: **q<=0.05: 1**. **Certification gate pass: 1**.
- **Train split thresholds (<=2026-11-30):** winner `hist1hshare` YES thr=0.5002 (train_n=40; NO side thr=0.5047, train_n=105).

## 3. Out-of-sample results — primary 85-90c hypothesis (real asks, exact fee)
| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA\|1H\|TEAMTOTAL\|85-90\|NO | 264 | 24 | 0.871 | 0.8561 | -1.45 | -2.78% | +0.69 | -15.03% | 0.1439 |
| NBA\|1H\|TEAMTOTAL\|85-90\|YES | 265 | 24 | 0.871 | 0.9019 | +3.05 | +2.32% | -0.55 | -41.04% | 0.0981 |
| NBA\|1H\|TOTAL\|85-90\|NO | 185 | 24 | 0.870 | 0.8757 | +0.57 | -0.49% | +0.96 | -22.77% | 0.1243 |
| NBA\|1H\|TOTAL\|85-90\|YES | 193 | 24 | 0.871 | 0.8705 | -0.03 | -1.16% | -0.77 | -19.74% | 0.1295 |
| NBA\|1Q\|TOTAL\|85-90\|NO | 145 | 24 | 0.871 | 0.8345 | -3.67 | -5.30% | +0.11 | +5.96% | 0.1655 |
| NBA\|1Q\|TOTAL\|85-90\|YES | 137 | 23 | 0.870 | 0.8905 | +2.06 | +1.20% | -0.69 | -31.73% | 0.1095 |

- **MA-01 reproduction** (`NBA|1H|TEAMTOTAL|85-90|YES`): OOS n=265, 24 dates, mean ask 0.871, hit 0.9019 (+3.05pp), ROI +2.32%, date t=-0.55, exact inverse ROI -41.04%. The unconditional 1H TEAMTOTAL 85-90 YES effect replicates prior runs; still not certified on its own.
- **1Q TOTAL proxy** (`85-90`): YES +1.20% (n=137, t=-0.69) and NO -5.30% (n=145, t=0.11); no systematic 1Q proxy mispricing after fee. 1H TOTAL control: YES -1.16%, NO -0.49%.

### 3.1 New predeclared variants — top OOS cells (all 72 in ledger)
| family | variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | BH q | train n | train ROI | fold+ | exact-inverse ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D1_hist_1h_scoring_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|hist1hshare_low | 89 | 21 | 0.872 | 0.9551 | +8.34 | +8.32% | +4.05 | 0.0223 | 20 | +2.97% | 1.00 | -72.92% |
| D6_price_microbands | NBA\|1H\|TEAMTOTAL\|85-86\|YES\|microband | 53 | 20 | 0.850 | 0.9245 | +7.45 | +7.50% | +1.26 | 0.9046 | 13 | -1.61% | 1.00 | -61.35% |
| D2_rolling_1h_scoring_ctx | NBA\|1Q\|TOTAL\|85-90\|YES\|rollq1off_high | 56 | 20 | 0.871 | 0.9464 | +7.59 | +7.48% | +0.93 | 0.9046 | 62 | -13.75% | 1.00 | -66.44% |
| D1_hist_1h_scoring_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|hist1hoff_low | 100 | 18 | 0.873 | 0.9300 | +5.74 | +5.37% | +0.17 | 0.9046 | 19 | +8.37% | 0.67 | -57.47% |
| D2_rolling_1h_scoring_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|NO\|roll1hoppdef_high | 65 | 21 | 0.871 | 0.9231 | +5.22 | +4.79% | +3.17 | 0.0865 | 53 | -7.86% | 1.00 | -54.38% |
| D6_price_microbands | NBA\|1H\|TEAMTOTAL\|86-87\|YES\|microband | 44 | 17 | 0.860 | 0.9091 | +4.91 | +4.49% | +1.98 | 0.4692 | 10 | +3.45% | 0.67 | -49.17% |
| D6_price_microbands | NBA\|1H\|TEAMTOTAL\|87-88\|YES\|microband | 47 | 18 | 0.870 | 0.9149 | +4.49 | +3.97% | +0.36 | 0.9046 | 7 | +13.64% | 0.67 | -49.30% |
| D2_rolling_1h_scoring_ctx | NBA\|1Q\|TOTAL\|85-90\|YES\|rollq1pace_high | 58 | 20 | 0.870 | 0.9138 | +4.41 | +3.88% | +0.26 | 0.9046 | 62 | -11.75% | 0.67 | -46.29% |
| D5_opponent_defense_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|NO\|oppfgdef_high | 78 | 19 | 0.869 | 0.9103 | +4.15 | +3.59% | +0.06 | 0.9046 | 53 | -9.93% | 1.00 | -47.60% |
| D4_schedule_rest_ctx | NBA\|1Q\|TOTAL\|85-90\|YES\|restdiffg_high | 102 | 23 | 0.870 | 0.9118 | +4.16 | +3.59% | +0.65 | 0.9046 | 97 | -3.93% | 1.00 | -44.82% |
| D2_rolling_1h_scoring_ctx | NBA\|1H\|TEAMTOTAL\|85-90\|YES\|roll1hoff_high | 78 | 19 | 0.873 | 0.9103 | +3.74 | +3.11% | -0.31 | 0.9046 | 20 | +2.56% | 1.00 | -46.48% |
| D6_price_microbands | NBA\|1H\|TEAMTOTAL\|86-87\|NO\|microband | 58 | 21 | 0.860 | 0.8966 | +3.66 | +3.05% | +2.62 | 0.1952 | 31 | -11.01% | 0.67 | -43.66% |

Across all 72 formal new cells: mean OOS ROI **-1.15%**, 30/72 positive; BH q<=0.05: **1/72**; certified gate-pass: **1**. The second-ranked `NBA|1H|TEAMTOTAL|85-90|NO|roll1hoppdef_high` (ROI +4.79%, t=3.17, q=0.0865) fails BH and has negative train ROI (-7.86%).

### 3.2 Certified cell — `NBA|1H|TEAMTOTAL|85-90|YES|hist1hshare_low`
- **Rule (predeclared)**: buy YES at the real Kalshi ask when the leg's NBA 1H TEAMTOTAL price is 85-90c AND the team's 2025-26 first-half share of final points is below the train median (threshold 0.5002, computed on train legs <= 2026-11-30).
- **OOS**: n=89 legs / 21 dates / 74 games, mean ask 0.872, hit 0.9551 (+8.34pp), post-fee ROI +8.32% (one-contract; frozen-eval flat-$1 +8.35%), date-cluster t=+4.05 (p=0.00031), game-cluster t=+2.96, team-cluster t=3.99 (11 teams).
- **Walk-forward folds**: F1 +4.50% (n=25), F2 +6.67% (n=34), F3 +13.38% (n=30); 3/3 positive. Train n=20 legs, train ROI +2.97%. Full-sample n=109, ROI +7.35%.
- **BH**: primary q=0.0223; conservative all-ledger q=0.0434.
- **Exact same-ticker inverse** (buy NO at 1-bid): ROI -72.92%, hit 0.0449 vs mean inverse price 0.154. The opposite side pays the spread plus a second taker fee and is strongly negative; this is a one-sided conditional mispricing, not a two-way arbitrage.
- **Frozen evaluator** (`frozen_evaluator/1.0.1`): n=89, hit=0.9551 (Wilson95 [0.8901, 0.9824]), Brier model 0.04596 vs market 0.05060 (skill +9.19%), exact-fee ROI post-fee +8.35% (flat $1; one-contract +8.32%), cluster bootstrap 95% [+3.04%, +12.36%], p(ROI<=0)=0.0030; label sanity SKIPPED (tight price std 0.0144 < 0.02 threshold). Logged `keep` to `experiment_log.jsonl`; canonical sha256 `e3461935fb3384195e078e6e46b79bc465cf2f92a770fce9826938a156228f5b`.
- **Blind recompute**: **PROMOTE_OK**, reproduction_ok=True, promotion_edge=PASS, 8 claims all MATCH, split CLEAN (dates 2026-12-01..2026-12-26). `p_model` = train-only low-group empirical hit rate 0.90 (n=20 train legs); Brier edge is vs the real ask price (which includes vigorish), not no-vig fair.
- **Robustness diagnostics (winner only; no new variants selected):**
  - OOS low group spans **11 teams**; 9/11 have positive net; 7 teams hit 100% (WAS, CHI, TOR, HOU, LAC, MIN, GSW), 4 teams are flat/slightly negative (DAL, DEN, UTA, CLE). Top-1 team net share 17.6%, top-3 49.8%.
  - Leave-one-team-out ROI range: +7.73% (drop WAS, t=3.68) to +9.24% (drop UTA). Leave-one-date-out range: +7.69% to +10.69%. Leave-one-game-out range: +8.14% to +9.58%.
  - Feature-definition stability: mean-ratio and sum-ratio team 1H share give the same 89-row OOS group (thresholds 0.50015 vs 0.50007, identical metrics). Across teams, 2025-26 1H share has Spearman 0.41 with 2023-26 Q1 share.
- **Why the gate passes but deployment is withheld**: train depth is only 20 legs (threshold fit on 40 YES train legs), the OOS evidence is 89 legs across 11 teams, and the cell is 1 of 72 formal variants (conservative all-ledger q=0.0434). This is a **forward-shadow candidate only** on ET dates after 2026-12-26 with pre-registered BH across the full grid; do not deploy or size on this evidence.

## 4. Near-miss lines and exact inverse side
- **Near-miss summary (boundary reproduction 80-85/82-85/90-92/92-95 + D7 fine 83-85/90-91): 26 cells; mean OOS ROI -1.30% (9/26 positive); mean exact-inverse OOS ROI -25.70%.**
| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | BH q | exact-inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA\|1H\|TEAMTOTAL\|83-85\|NO\|nearmiss_fine | 82 | 20 | 0.835 | 0.7561 | -7.94 | -10.57% | -1.00 | 0.9244 | +14.55% | 0.2439 |
| NBA\|1H\|TEAMTOTAL\|90-91\|NO\|nearmiss_fine | 54 | 20 | 0.900 | 0.9074 | +0.74 | -0.28% | +2.17 | 0.3895 | -32.07% | 0.0926 |
| NBA\|1H\|TEAMTOTAL\|83-85\|YES\|nearmiss_fine | 98 | 23 | 0.835 | 0.8367 | +0.14 | -1.01% | +0.12 | 0.9046 | -22.63% | 0.1633 |
| NBA\|1H\|TEAMTOTAL\|90-91\|YES\|nearmiss_fine | 64 | 20 | 0.900 | 0.9062 | +0.62 | -0.41% | -0.36 | 0.9046 | -29.99% | 0.0938 |
| NBA\|1Q\|TOTAL\|83-85\|NO\|nearmiss_fine | 64 | 22 | 0.836 | 0.8281 | -0.75 | -2.07% | -0.80 | 0.9111 | -12.07% | 0.1719 |
| NBA\|1Q\|TOTAL\|90-91\|NO\|nearmiss_fine | 39 | 18 | 0.900 | 0.9231 | +2.31 | +1.44% | +1.35 | 0.9046 | -41.63% | 0.0769 |
| NBA\|1Q\|TOTAL\|83-85\|YES\|nearmiss_fine | 50 | 19 | 0.836 | 0.8400 | +0.44 | -0.66% | -1.23 | 0.9468 | -20.48% | 0.1600 |
| NBA\|1Q\|TOTAL\|90-91\|YES\|nearmiss_fine | 35 | 17 | 0.900 | 0.9143 | +1.43 | +0.47% | +0.04 | 0.9046 | -32.89% | 0.0857 |

Selected boundary near-miss cells (80-85 / 82-85 / 90-92 / 92-95; full grid in ledger):
| variant | n_oos | dates | mean ask | hit | hit-ask pp | OOS ROI | date t | exact-inverse ROI | inverse hit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA\|1H\|TOTAL\|90-92\|YES\|nearmiss_boundary | 90 | 21 | 0.905 | 0.9444 | +3.90 | +3.17% | -0.06 | -55.95% | 0.0556 |
| NBA\|1H\|TEAMTOTAL\|92-95\|YES\|nearmiss_boundary | 99 | 20 | 0.928 | 0.9596 | +3.14 | +2.28% | +0.37 | -62.83% | 0.0404 |
| NBA\|1Q\|TOTAL\|90-92\|NO\|nearmiss_boundary | 73 | 21 | 0.905 | 0.9315 | +2.68 | +1.84% | +2.38 | -45.36% | 0.0685 |
| NBA\|1H\|TEAMTOTAL\|90-92\|YES\|nearmiss_boundary | 111 | 23 | 0.904 | 0.9279 | +2.37 | +1.50% | -0.53 | -44.48% | 0.0721 |
| NBA\|1H\|TOTAL\|92-95\|YES\|nearmiss_boundary | 174 | 24 | 0.930 | 0.9540 | +2.38 | +1.47% | -0.56 | -55.51% | 0.0460 |
| NBA\|1H\|TOTAL\|80-85\|YES\|nearmiss_boundary | 162 | 24 | 0.821 | 0.8395 | +1.87 | +0.35% | -0.47 | -26.64% | 0.1605 |
| NBA\|1Q\|TOTAL\|90-92\|YES\|nearmiss_boundary | 69 | 22 | 0.905 | 0.8841 | -2.09 | -3.37% | -0.89 | -7.19% | 0.1159 |
| NBA\|1Q\|TOTAL\|92-95\|NO\|nearmiss_boundary | 127 | 24 | 0.930 | 0.8976 | -3.23 | -4.50% | -0.43 | +2.12% | 0.1024 |
| NBA\|1H\|TOTAL\|90-92\|NO\|nearmiss_boundary | 91 | 23 | 0.905 | 0.8681 | -3.65 | -5.08% | -0.45 | +3.27% | 0.1319 |
| NBA\|1H\|TEAMTOTAL\|80-85\|NO\|nearmiss_boundary | 213 | 23 | 0.820 | 0.7793 | -4.04 | -6.77% | +0.06 | -3.47% | 0.2207 |

- **Exact same-ticker inverse** (YES at ask p <-> NO at 1-bid on the same contract) is negative in nearly every near-miss cell: it pays the spread plus a second taker fee plus fee drag; positive high-price YES gaps are not a two-way mispricing.
- **Strict walk-forward train-only top-8 selector on the boundary grid:**
  - F1: n=295 (9 dates), OOS ROI -2.44% (t=+0.41), exact-inverse ROI -19.91%.
  - F2: n=387 (8 dates), OOS ROI +0.59% (t=+1.23), exact-inverse ROI -31.54%.
  - F3: n=383 (7 dates), OOS ROI -5.83% (t=-0.88), exact-inverse ROI +1.67%.
  Train-selected cells were negative/flat in 2 of 3 folds, confirming the hindsight-selection trap in near-miss grids.

## 5. Calibration
OOS pooled target-market calibration by side and band (real asks, exact fee):
| market | side | band | n | mean price | hit | hit-price pp | ROI post-fee | Brier |
|---|---|---|---:|---:|---:|---:|---:|---:|
| 1H\|TEAMTOTAL | YES | 80-85 | 211 | 0.822 | 0.8199 | -0.23 | -2.11% | 0.1479 |
| 1H\|TEAMTOTAL | YES | 85-87 | 97 | 0.855 | 0.9175 | +6.30 | +6.13% | 0.0797 |
| 1H\|TEAMTOTAL | YES | 87-90 | 168 | 0.881 | 0.8929 | +1.17 | +0.19% | 0.0961 |
| 1H\|TEAMTOTAL | YES | 90-93 | 151 | 0.908 | 0.9338 | +2.54 | +1.67% | 0.0622 |
| 1H\|TEAMTOTAL | NO | 80-85 | 213 | 0.820 | 0.7793 | -4.04 | -6.77% | 0.1745 |
| 1H\|TEAMTOTAL | NO | 85-87 | 99 | 0.856 | 0.8485 | -0.74 | -2.01% | 0.1281 |
| 1H\|TEAMTOTAL | NO | 87-90 | 165 | 0.879 | 0.8606 | -1.87 | -3.23% | 0.1202 |
| 1H\|TEAMTOTAL | NO | 90-93 | 178 | 0.913 | 0.9157 | +0.26 | -0.80% | 0.0770 |
| 1Q\|TOTAL | YES | 80-85 | 110 | 0.821 | 0.8091 | -1.23 | -3.31% | 0.1532 |
| 1Q\|TOTAL | YES | 85-87 | 54 | 0.855 | 0.8519 | -0.28 | -1.48% | 0.1263 |
| 1Q\|TOTAL | YES | 87-90 | 83 | 0.880 | 0.9157 | +3.58 | +2.90% | 0.0784 |
| 1Q\|TOTAL | YES | 90-93 | 111 | 0.911 | 0.8829 | -2.77 | -4.10% | 0.1045 |
| 1Q\|TOTAL | NO | 80-85 | 131 | 0.822 | 0.8321 | +0.97 | -0.65% | 0.1405 |
| 1Q\|TOTAL | NO | 85-87 | 55 | 0.855 | 0.8364 | -1.82 | -3.26% | 0.1368 |
| 1Q\|TOTAL | NO | 87-90 | 90 | 0.881 | 0.8333 | -4.80 | -6.51% | 0.1417 |
| 1Q\|TOTAL | NO | 90-93 | 158 | 0.916 | 0.9051 | -1.05 | -2.22% | 0.0866 |

Full 42-row calibration table (all 3 markets, all bands, both sides) is in the results JSON `calibration_oos`. At the 85-90c band, 1H TEAMTOTAL YES is positive (85-87 +6.13%, 87-90 +0.19%) while NO is negative (-2.01%, -3.23%); 1Q TOTAL YES is -1.48% (85-87) and +2.90% (87-90), NO is -3.26%/-6.51%. The calibrated hit gaps are small relative to fee/spread except the 1H TEAMTOTAL 85-87 YES tail.

Logistic calibration diagnostic (target markets, 70-95c legs, train <=11-30 only; features standardised on train):
| market | n_train | n_oos | Brier market | Brier price-only | Brier price+new | delta (full - price) |
|---|---:|---:|---:|---:|---:|---:|
| 1H\|TEAMTOTAL | 436 | 1938 | 0.13430 | 0.13472 | 0.14001 | +0.00530 |
| 1Q\|TOTAL | 1183 | 1265 | 0.13523 | 0.13569 | 0.13640 | +0.00071 |

- Adding the new linear features **worsens** OOS Brier in both target markets (1H TEAMTOTAL +0.00530, 1Q TOTAL +0.00071). In the pooled both-side 1H model the `hist_1h_share` coefficient is +0.387 (z=+2.46, p=0.014), i.e. the opposite sign to the low-share YES split cell; the pooled model mixes YES and NO legs with side-specific prices, so the linear calibration does not confirm the split and the split effect is a nonlinear/tail conditional, not a broad linear correction.

## 6. Leakage and validation checks
- [x] No protected DB opened (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal/-shm`); only derived JSON/parquet/pkl inputs read.
- [x] ET slate dates derived from `tip_ts` UTC -> America/New_York; match with loader date = 0.935; 2026-27 rolling panel ET date verified 100% from `date_utc`; no raw UTC slicing.
- [x] All rows satisfy `quote_ts < tip_ts` (True) and `0 < bid <= ask < 1` (True); spread <= 5c applied.
- [x] Max date 2026-12-26; Nov 28-29 excluded (after filter=0); no future fitting data.
- [x] Full-game context uses opening consensus lines only; no closing lines enter the test.
- [x] Pre-2026 historical features use seasons <= 2025-26 only; rolling 2026-27 1H/Q1/rest/opponent-defense features use strictly `et_date < slate_date`, last 10, min 3.
- [x] All split thresholds and logistic coefficients fitted on train dates <= 2026-11-30 only.
- [x] Real Kalshi asks/bids only; `synthetic_ask_used=False`; no `translated_main_fair`/zero-vig asks; no maker-priced ROI/EDGE claim (taker fee only; maker adverse-selection simulator not claimed).
- [x] Every tested variant is counted: 72 formal new variants + baseline/band/boundary/selector rows = 140 ledger rows; 13 underpowered attempts listed in `skipped_min_n`; primary and conservative-all BH reported.
- [x] No-overwrite guard checked: all target output paths absent and untracked in git before write; prior 1Q/1H reports and ledgers were not modified.
- [x] Disk hygiene: no non-winner raw prediction dumps created; the certified candidate's 89-row canonical OOS predictions are gzipped and kept (`winner_oos_preds.parquet.gz`, sha256 recorded); copied Agent37 input bundle removed after the run; shared input parquets untouched.

## 7. Compute
- Full scan ran on Agent37 Tier 2 (`agent37_runner.py run-batch`, 4 vCPU / 8 GB): initial study batch `0832028cf3c243fe96ab0481d98c9c98` (job 41.3 s, runtime 72.1 s, ~$0.00244); winner diagnostics batch `2f95d46af6bf415599054cea2c707fc5` (job 43.5 s, runtime 57.2 s, ~$0.00163); corrected D7 study rerun batch `10eceb13f4634864b31fd7b18978beb4` (job 46.8 s, runtime 77.1 s, ~$0.00244). Local Python only prepared small inputs and formatted this report.
- Two script bugs were caught and fixed before finalizing: (1) an initial winner diagnostic crashed on a duplicate `n` key and was rerun; (2) D7 fine near-miss selection had sliced the 85-90 subset and was corrected to all-price legs and rerun (winner unchanged; final formal count 72, BH q 0.0223).

## 8. Disposition and files
- **Disposition**: **1 certified OOS gate-pass candidate** (`NBA 1H TEAMTOTAL 85-90 YES | pre-2026 team 1H share < 0.5002`) held for forward-shadow only on ET dates after 2026-12-26 with pre-registered BH across the full grid. **Do not deploy or size.** Keep MA-01 as WATCH. 1Q team totals remain directly untestable (no `KXNBA1QTEAMTOTAL` family). No other new variant certifies; near-miss and exact-inverse sides are negative.
- `research/freebuff_runs/FBQ-FS-20261229-1856-0150_1q_1h_team_total_mispricing_report.md` (this report)
- `research/freebuff_runs/FBQ-FS-20261229-1856-0150_1q_1h_team_total_mispricing_results.json` (consolidated results JSON)
- `research/freebuff_runs/FBQ-FS-20261229-1856-0150_1q_1h_team_total_mispricing_multiple_testing_ledger.csv` (all 140 ledger rows)
- `research/freebuff_runs/fbq_fs_20261229_1856_0150_work/` (study/diag/prep/build scripts, Agent37 logs and outputs, evals JSONs, gzipped winner predictions)
