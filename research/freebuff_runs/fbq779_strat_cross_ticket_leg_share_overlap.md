# FBQ-779: Cross-ticket leg-share and overlap: near-copy slips on the same slate and the effect of a leg-share cap

**Study:** FBQ-779 | **Idea:** IDEA-2026-12-26-409 | **Verdict: NO EDGE**

## Strongest counterargument (first)

IDEA-227 / Strategy Lab Exp 333 lost: disjoint tickets add zero EV; overlap control can only reshape variance and a cap may drop good legs. A cap on archived tickets can also mechanically reduce ticket count/stake, and for fixed marginal probabilities removing tickets cannot raise the union probability of at least one win. Tested EV and variance separately.

IDEA-227 and Strategy Lab Exp 333 found that disjoint tickets add zero EV. Overlap control is not a source of EV: it can only reshape variance, and a leg-share cap may drop good legs. In addition, a cap applied to archived tickets can mechanically lower ticket count and stake, and for fixed marginal probabilities removing tickets cannot increase the union probability of at least one win. This study therefore reports EV (dollars / ROI) and variance/survival separately and makes no profitable-ROI claim.

## Verdict and confidence

**NO EDGE.** EDGE=False, DEPLOYABLE FIX=False. The archive of actual ticket receipts starts 2026-09-23 (2026-27 only), so F1/F2 ticket-level cap folds are structurally **INCONCLUSIVE** (no multi-season ticket receipt history), and ticket-level Kalshi mid is absent from quote_time_log because combo tickers are KXMVECROSSCATEGORY (no nth-root synthesis allowed), so the ticket-level dual-baseline gate cannot be certified. On the testable forward receipts the cap does not improve survival or E[log wealth] after chronological selection; the raw daily dollar variance is lower for cap 0.33 only mechanically because it accepts far fewer tickets and less stake, while equal-budget variance is not reduced (ratio ~1.04, CI includes 1). The leg-level F1/F2/F3 candidate sweeps fail OOS after BH/Holm correction. No maker-ROI claim (shadow_quotes.db 0 bytes; no maker simulation needed because no maker claim is made).

## Data, coverage and guardrails

| Item | Value |
|---|---|
| Ticket receipt tickets (unique tickers) | 571 |
| Primary tickets (exclude Nov 28-29) | 528 |
| Flagged Nov 28-29 tickets excluded | 43 |
| Receipt dates total / primary | 69 / 67 |
| Dates with >=2 primary tickets | 55 |
| Winning tickets total / primary | 11 / 11 |
| Winning dates (primary) | 2026-10-21, 2026-10-29, 2026-11-14, 2026-11-22, 2026-11-23, 2026-12-01, 2026-12-15, 2026-12-16 |
| Date source counts | {"legmin_ticker_date": 269, "timestamp": 28, "meta_slate": 60, "sett_slate": 214} |
| Tickets with archived combo implied p | 500 / 528 |
| translated_main_fair rows banned/excluded | 631421 |
| Real-vig consensus_main rows used | 142250 |
| F3 quote_time_log + results coverage | 61892 rows / 30946 tickers / 20 ET dates (2026-12-03 00:00:00..2026-12-25 00:00:00); gate>=15=True |
| F3 rows after spread<=0.06 & features | 52331 rows / 20 ET dates |
| SQLite opened | False |
| Maker ROI claim / shadow_quotes used | False / False |
| Nth-root/synthetic combo prices | False |

All receipt values (legs, archived stakes, realized P/L, combo implied price) are read-only archives. Leg-level historical prices are real-vig consensus_main only; all 631,421 translated_main_fair rows (fair==ask synthetic) are banned and excluded from every claim. ET dates are used for quote-time-log joins; Nov 28-29 are excluded from fitting and scoring.

## 1. Same-day pairwise Jaccard overlap and leg share

Primary dates: 67 (55 with >=2 tickets); pairs total 3949; pairs J>=0.5: 190 (0.048); pairs J>=0.8: 57 (0.014).

| Metric | n | mean | p10 | p25 | median | p75 | p90 | max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Pairwise Jaccard (all same-day pairs) | 3949 | 0.0788 | 0.0000 | 0.0000 | 0.0000 | 0.0615 | 0.2609 | 0.9744 |
| Date mean Jaccard (dates>=2) | 55 | 0.1229 | 0.0000 | 0.0243 | 0.0753 | 0.1398 | 0.2833 | 0.8333 |
| Date max Jaccard (dates>=2) | 55 | 0.5712 | 0.0000 | 0.2030 | 0.6889 | 0.8722 | 0.9337 | 0.9744 |
| Leg share of day's tickets (all legs) | 9637 | 0.1775 | 0.0370 | 0.0556 | 0.1250 | 0.2222 | 0.3750 | 1.0000 |
| Date max leg share | 67 | 0.5920 | 0.2389 | 0.3750 | 0.5000 | 0.9444 | 1.0000 | 1.0000 |

Dates where max leg share > 0.5: 33; > 0.33: 55 (of 67 primary dates).

Top same-day overlap pairs:

| date | ticket A | ticket B | nA | nB | inter | union | Jaccard |
|---|---|---|---:|---:|---:|---:|---:|
| 2026-10-21 | KXMVECROSSCATEGORY-S2026DU6PNKBMI7FP7E5K-J4OKHGBFB | KXMVECROSSCATEGORY-S2026YZD2DKOO6QHX2FCZ-KQL3L7KLC | 39 | 38 | 38 | 39 | 0.974 |
| 2026-12-03 | MAa | MFa | 39 | 38 | 38 | 39 | 0.974 |
| 2026-12-03 | MFa | MGa | 38 | 37 | 37 | 38 | 0.974 |
| 2026-12-16 | D16_LIVE_HI | U16_TEIRXGR6S | 35 | 34 | 34 | 35 | 0.971 |
| 2026-10-20 | KXMVECROSSCATEGORY-S2026RRZUG2UB54GABJ4Z-ISSLRZ2D3 | KXMVECROSSCATEGORY-S2026XKPA7JZ76T2KUVXT-BNQMHGLLX | 22 | 21 | 21 | 22 | 0.955 |
| 2026-12-03 | RDa | TFa | 19 | 20 | 19 | 20 | 0.950 |
| 2026-12-03 | MAa | MGa | 39 | 37 | 37 | 39 | 0.949 |
| 2026-12-17 | D17_NFLTD15 | U17_WX5MU5Y62 | 15 | 16 | 15 | 16 | 0.938 |
| 2026-11-25 | KXMVECROSSCATEGORY-S2026DOHTM2GSSABBN2VI-FJ44SSM6J | KXMVECROSSCATEGORY-S2026DOHTM2GSSABBN2VI-BBZ4BJ56O | 30 | 30 | 29 | 31 | 0.935 |
| 2026-12-26 | D26EVE_PROT_250X | D26EVE_PROT_500X | 86 | 82 | 81 | 87 | 0.931 |
| 2026-12-22 | D22_TODAY_500 | D22_TODAY_1000 | 72 | 67 | 67 | 72 | 0.931 |
| 2026-11-05 | KXMVECROSSCATEGORY-S2026JI7DD2IF6OE7OIB7-A4YZ4RSC5 | KXMVECROSSCATEGORY-S2026QAUEP3YO7XUB27VZ-PFYITBZEV | 13 | 12 | 12 | 13 | 0.923 |

## 2. Same-day ticket outcome correlation versus overlap

Co-winning same-day pairs observed: 4 (mean Jaccard 0.0833 vs all same-day pairs 0.0788). Because only 11 tickets won across 67 dates, the test has very low power.

| Jaccard bin | pairs | both-win | both-win rate | mean expected p_i*p_j | co-win lift | n with p_imp |
|---|---:|---:|---:|---:|---:|---:|
| [0,.05) | 2864 | 2 | 0.0007 | 0.00171 | 0.409 | 2526 |
| [.05,.2) | 579 | 1 | 0.0017 | 0.00064 | 2.694 | 528 |
| [.2,.4) | 253 | 1 | 0.0040 | 0.00094 | 4.192 | 249 |
| [.4,.6) | 119 | 0 | 0.0000 | 0.00362 | 0.000 | 116 |
| [.6,.8) | 77 | 0 | 0.0000 | 0.00535 | 0.000 | 72 |
| [.8,1] | 57 | 0 | 0.0000 | 0.00060 | 0.000 | 55 |

Within-date permutation test (shuffle winners preserving wins/date, B=10000): observed mean co-win-pair Jaccard 0.0833, permutation mean 0.1025, 95th pct 0.2438, one-sided p=0.4969. Direction is positive but the sample has only 4 co-winning pairs; the association is not strong enough to certify anything after multiplicity.

Daily wins: total 11 across 67 dates (8 win dates); observed win-day rate 0.119 vs mean independence-expected any-win probability 0.223 (using archived combo implied p). Expected sum of ticket probabilities 19.12 vs observed 11. Daily win variance 0.26, mean 0.164, dispersion index 1.59.

## 3. Requote-retry copies versus deliberately different tickets

| Pair class (same date) | pairs | mean Jaccard | median Jaccard |
|---|---:|---:|---:|
| retry_near_copy_same_wave | 9 | 0.871 | 0.876 |
| same_wave_variant | 103 | 0.217 | 0.119 |
| cross_wave_deliberate | 1101 | 0.051 | 0.000 |
| unknown_meta | 2736 | 0.082 | 0.000 |

Explicit requote metadata tickets (n_requotes>1 or requote_round>1): 0. Near-copy same-wave retry clusters would drop 8 tickets if collapsed to the earliest copy. Receipts without wave/request metadata cannot separate retries from deliberate tickets (classified unknown_meta).

Near-copy same-wave examples: 2026-12-26 D26_80_500X vs D26_80_1000X J=0.821; 2026-12-26 D26W2B_F80_17X vs D26W2B_F85_15X J=0.808; 2026-12-26 D26W4_100X vs D26W4_MAX99X J=0.907; 2026-12-26 D26_80_50X vs D26_85_50X J=0.816; 2026-12-26 D26_PROT_250X vs D26_PROT_500X J=0.876; 2026-12-26 D26_PROT_500X vs D26_PROT_1000X J=0.897; 2026-12-26 D26EVE_PROT_250X vs D26EVE_PROT_500X J=0.931; 2026-12-26 D26EVE_PROT_250X vs D26EVE_PROT_1000X J=0.915

## 4. Paper replay under leg-share caps (archived ticket prices only)

Chronological same-day greedy acceptance: accept ticket if for every leg, prospective count in accepted ladder <= max(1, floor(cap * prospective_n_accepted)). Uses archived ticket stake/pnl/won; caps 0.5 and 0.33; no synthetic prices. Selection dates <2026-12-01; scoring dates >=2026-12-01 (Nov28-29 excluded). E[log wealth] uses equal-weight ticket return mean(pnl/stake) with f=0.10 bankroll fraction per day.

Chronological split: selection dates 2026-09-23..2026-11-30 (44 dates); scoring dates 2026-12-01..2026-12-26 (23 dates). Rule chosen on selection by max E[log wealth]: **as_played** (selection scores: {"as_played": -0.086987, "cap_0.5": -0.087579, "cap_0.33": -0.090055}).

### Selection slice (<2026-12-01)

| Rule | dates | tickets | stake $ | P/L $ | ROI | win dates | P(any win/day) | daily P/L var $ | E[log wealth] mean/day | final wealth x | eq-budget P/L var $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| as_played | 44 | 228 | 711.01 | -521.47 | -0.733 | 5 | 0.114 | 625.929 | -0.086987 | 0.02177 | 625.929 |
| cap_0.5 | 44 | 153 | 527.00 | -372.61 | -0.707 | 3 | 0.068 | 542.365 | -0.087579 | 0.02121 | 714.387 |
| cap_0.33 | 44 | 132 | 405.35 | -335.49 | -0.828 | 3 | 0.068 | 188.588 | -0.090055 | 0.01902 | 691.958 |

### Scoring slice (>=2026-12-01, forward check)

| Rule | dates | tickets | stake $ | P/L $ | ROI | win dates | P(any win/day) | daily P/L var $ | E[log wealth] mean/day | final wealth x | eq-budget P/L var $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| as_played | 23 | 300 | 723.13 | -646.26 | -0.894 | 3 | 0.130 | 2251.522 | -0.079315 | 0.16134 | 2251.522 |
| cap_0.5 | 23 | 218 | 544.41 | -467.54 | -0.859 | 3 | 0.130 | 1163.714 | -0.074837 | 0.17884 | 2311.113 |
| cap_0.33 | 23 | 137 | 239.33 | -205.60 | -0.859 | 2 | 0.087 | 163.440 | -0.075141 | 0.17759 | 2341.633 |

### Full primary sample

| Rule | dates | tickets | stake $ | P/L $ | ROI | win dates | P(any win/day) | daily P/L var $ | E[log wealth] mean/day | final wealth x | eq-budget P/L var $ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| as_played | 67 | 528 | 1434.14 | -1167.73 | -0.814 | 8 | 0.119 | 1218.716 | -0.084353 | 0.00351 | 1218.716 |
| cap_0.5 | 67 | 371 | 1071.41 | -840.15 | -0.784 | 6 | 0.090 | 773.452 | -0.083205 | 0.00379 | 1288.998 |
| cap_0.33 | 67 | 269 | 644.68 | -541.09 | -0.839 | 5 | 0.075 | 177.743 | -0.084935 | 0.00338 | 1282.404 |

Paired scoring-slice differences (cap minus as-played; date bootstrap B=5000):

| Contrast | observed | 95% CI | one-sided p |
|---|---:|---|---:|
| cap 0.5: P(any win/day) delta | 0.00000 | [0.00000, 0.00000] | 1.0000 |
| cap 0.5: E[log wealth] delta | 0.00448 | [0.00000, 0.01323] | 0.1234 |
| cap 0.5: daily P/L $ delta | 7.77028 | [2.46117, 16.38935] | 0.0002 |
| cap 0.5: equal-budget daily P/L $ delta | 0.37686 | [-0.00000, 1.04982] | 0.0952 |
| cap 0.5: daily P/L var ratio | 0.51686 | [0.32115, 0.97660] | 0.0154 |
| cap 0.5: equal-budget P/L var ratio | 1.02647 | [0.98856, 1.12424] | 0.7710 |
| cap 0.33: P(any win/day) delta | -0.04348 | [-0.13043, 0.00000] | 1.0000 |
| cap 0.33: E[log wealth] delta | 0.00417 | [-0.00183, 0.01435] | 0.3521 |
| cap 0.33: daily P/L $ delta | 19.15913 | [4.83851, 37.90344] | 0.0008 |
| cap 0.33: equal-budget daily P/L $ delta | 0.02732 | [-0.86870, 0.95066] | 0.3909 |
| cap 0.33: daily P/L var ratio | 0.07259 | [0.02088, 0.31807] | 0.0002 |
| cap 0.33: equal-budget P/L var ratio | 1.04002 | [1.00000, 1.17238] | 0.9578 |

Retry-collapse sensitivity: dropped 8 near-copy retry-cluster tickets; chosen rule as_played; scoring P(any win/day) as_played=0.130 (tickets 292, P/L $-606.99), cap_0.5=0.130 (tickets 214, P/L $-447.88), cap_0.33=0.087 (tickets 137, P/L $-205.60).

Mechanism reading: the cap keeps only the first ticket on many overlapping days and therefore reduces the number of tickets, stake and variance mechanically; it does not raise P(at least one win) and does not improve E[log wealth] or ROI out of sample. Daily P/L is negative in every rule on the scoring slice. This is consistent with the counterargument: overlap control reshapes variance/ticket count, not EV.

## 5. Ticket-level forward model (chronological receipt split)

Features: prior_overlap (causal mean Jaccard with earlier same-day tickets); same_game_share (fraction of ticket legs in modal game key). Selection 2026-09-23..2026-11-30 (n=228, wins=6); scoring 2026-12-01..2026-12-26 (n=272, wins=5).

Brier model=0.01810 vs archived combo price baseline=0.02124; delta(model-base)=-0.00315 (date CI [-0.00691, 0.00019], one-sided p=0.0323). Log-loss delta=-0.00933 (p=0.0716). Candidate taker bets at archived combo all-in: {"n_bets": 0, "stake_dollars": 0.0, "pnl_dollars": 0.0, "roi_realized_net": null}. Baseline is archived combo all-in implied probability (stake/potential payout, fee-inclusive); not B1_market_close and not Kalshi mid (combo tickers absent from quote_time_log; no nth-root synthesis).

## 6. Leg-level feature discovery sweeps

### 6a. Historical F1/F2 (fs_parlay_legs, real-vig consensus_main only)

Rows after drop/Nov28-29 exclusion: 142250; sports=['NBA']; seasons=['2023-24', '2024-25', '2025-26']; translated_main_fair excluded/banned=631421. Features: NV1=f_three_in_four (schedule/fatigue/physicality; 0/1), oriented by side sign (+1 YES, -1 NO); NV2=f_prior_over (prior-season over rate / opportunity-quality-luck proxy), oriented by side sign (+1 YES, -1 NO).

| Fold | Model | n train/test | gid overlap | Brier model | Brier B1 fair | delta Brier [gid CI; date CI] | p Brier | delta LogLoss [gid CI; date CI] | p LogLoss |
|---|---|---:|---:|---:|---:|---|---:|---|---:|
| F1 | NV1_fatigue_tif | 45474/49878 | 0 | 0.24469 | 0.24477 | -0.00009 [-0.00026,0.00008; -0.00027,0.00009] | 0.1538 | -0.00020 [-0.00056,0.00015; -0.00058,0.00017] | 0.1319 |
| F1 | NV2_prior_over | 45474/49878 | 0 | 0.24457 | 0.24477 | -0.00020 [-0.00044,0.00004; -0.00044,0.00005] | 0.0629 | -0.00043 [-0.00093,0.00007; -0.00094,0.00009] | 0.0539 |
| F1 | BOTH_NV1_NV2 | 45474/49878 | 0 | 0.24458 | 0.24477 | -0.00020 [-0.00045,0.00005; -0.00045,0.00007] | 0.0689 | -0.00042 [-0.00093,0.00008; -0.00094,0.00012] | 0.0589 |
| F2 | NV1_fatigue_tif | 95352/46898 | 0 | 0.24527 | 0.24543 | -0.00015 [-0.00033,0.00001; -0.00034,0.00004] | 0.0370 | -0.00031 [-0.00068,0.00004; -0.00070,0.00009] | 0.0400 |
| F2 | NV2_prior_over | 95352/46898 | 0 | 0.24521 | 0.24543 | -0.00022 [-0.00045,0.00000; -0.00047,0.00004] | 0.0280 | -0.00045 [-0.00092,0.00001; -0.00096,0.00007] | 0.0330 |
| F2 | BOTH_NV1_NV2 | 95352/46898 | 0 | 0.24519 | 0.24543 | -0.00024 [-0.00047,-0.00001; -0.00049,0.00002] | 0.0180 | -0.00048 [-0.00096,-0.00002; -0.00100,0.00005] | 0.0170 |

### 6b. F3 Dec-2026 leg-level sweep (quote_time_log + results.jsonl, ET dates)

Coverage: 61892 rows / 30946 tickers / 20 ET dates (2026-12-03 00:00:00..2026-12-25 00:00:00); gate>=15=True; after spread<=0.06 & features non-null: 52331 rows / 20 ET dates. Split: selection first 10 ET dates ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12']; test later dates ['2026-12-13', '2026-12-14', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25']. Zero refit on test.

| Model | n test | Brier model | Brier Kalshi mid | delta Brier [gid CI; date CI] | p Brier | delta LogLoss [gid CI; date CI] | p LogLoss | taker ROI at real ask (n bets) |
|---|---:|---:|---:|---|---:|---|---:|---|
| NV3_spread | 23983 | 0.12852 | 0.12855 | -0.00003 [-0.00010,0.00003; -0.00008,0.00002] | 0.1558 | -0.00009 [-0.00037,0.00021; -0.00027,0.00011] | 0.2687 | NA (n=0; CI_gid [NA,NA]) |
| NV4_model_age | 23983 | 0.12851 | 0.12855 | -0.00004 [-0.00010,0.00003; -0.00008,0.00001] | 0.1479 | -0.00010 [-0.00038,0.00020; -0.00028,0.00010] | 0.2567 | NA (n=0; CI_gid [NA,NA]) |
| BOTH_NV3_NV4 | 23983 | 0.12852 | 0.12855 | -0.00003 [-0.00010,0.00003; -0.00008,0.00002] | 0.1558 | -0.00009 [-0.00037,0.00021; -0.00027,0.00011] | 0.2697 | NA (n=0; CI_gid [NA,NA]) |

Feature descriptions: NV3_spread=ask - bid, real Kalshi pregame spread (market microstructure); NV4_model_age=served model age in minutes (model staleness); BOTH_NV3_NV4=spread + model_age_min. No candidate beats Kalshi mid OOS after multiplicity; taker ROI CIs include 0 or have insufficient bets.

## 7. Multiplicity, formal cells and gate

Formal cells tested: 29; BH q<=0.05: 1; Holm q<=0.05: 1. Gate: EDGE=False, DEPLOYABLE FIX=False, verdict=NO EDGE.

| Cell | fold | effect | p | q_BH | q_Holm |
|---|---|---:|---:|---:|---:|
| TICKET_overlap_pair_perm_co_win | F3_TICKET | 0.08333 | 0.49685 | 0.5763 | 1.0000 |
| F3_TICKET_model_brier_vs_archived_combo | F3_TICKET | -0.00315 | 0.03232 | 0.1484 | 0.8727 |
| F3_TICKET_model_logloss_vs_archived_combo | F3_TICKET | -0.00933 | 0.07164 | 0.1484 | 1.0000 |
| TICKET_CAP_0.5_any_win_improvement | F3_TICKET | 0.00000 | 1.00000 | 1.0000 | 1.0000 |
| TICKET_CAP_0.5_log_wealth_improvement | F3_TICKET | 0.00448 | 0.12338 | 0.2260 | 1.0000 |
| TICKET_CAP_0.5_daily_pnl_var_reduction | F3_TICKET | 0.51686 | 0.01540 | 0.1484 | 0.4311 |
| TICKET_CAP_0.5_equal_budget_var_reduction | F3_TICKET | 1.02647 | 0.77105 | 0.8600 | 1.0000 |
| TICKET_CAP_0.33_any_win_improvement | F3_TICKET | -0.04348 | 1.00000 | 1.0000 | 1.0000 |
| TICKET_CAP_0.33_log_wealth_improvement | F3_TICKET | 0.00417 | 0.35213 | 0.4255 | 1.0000 |
| TICKET_CAP_0.33_daily_pnl_var_reduction | F3_TICKET | 0.07259 | 0.00020 | 0.0058 | 0.0058 |
| TICKET_CAP_0.33_equal_budget_var_reduction | F3_TICKET | 1.04002 | 0.95781 | 1.0000 | 1.0000 |
| F1_NV1_fatigue_tif_brier_vs_B1 | F1 | -0.00009 | 0.15385 | 0.2260 | 1.0000 |
| F1_NV1_fatigue_tif_logloss_vs_B1 | F1 | -0.00020 | 0.13187 | 0.2260 | 1.0000 |
| F1_NV2_prior_over_brier_vs_B1 | F1 | -0.00020 | 0.06294 | 0.1484 | 1.0000 |
| F1_NV2_prior_over_logloss_vs_B1 | F1 | -0.00043 | 0.05395 | 0.1484 | 1.0000 |
| F1_BOTH_NV1_NV2_brier_vs_B1 | F1 | -0.00020 | 0.06893 | 0.1484 | 1.0000 |
| F1_BOTH_NV1_NV2_logloss_vs_B1 | F1 | -0.00042 | 0.05894 | 0.1484 | 1.0000 |
| F2_NV1_fatigue_tif_brier_vs_B1 | F2 | -0.00015 | 0.06294 | 0.1484 | 1.0000 |
| F2_NV1_fatigue_tif_logloss_vs_B1 | F2 | -0.00031 | 0.06494 | 0.1484 | 1.0000 |
| F2_NV2_prior_over_brier_vs_B1 | F2 | -0.00022 | 0.04196 | 0.1484 | 1.0000 |
| F2_NV2_prior_over_logloss_vs_B1 | F2 | -0.00045 | 0.04396 | 0.1484 | 1.0000 |
| F2_BOTH_NV1_NV2_brier_vs_B1 | F2 | -0.00024 | 0.03497 | 0.1484 | 0.9091 |
| F2_BOTH_NV1_NV2_logloss_vs_B1 | F2 | -0.00048 | 0.03896 | 0.1484 | 0.9740 |
| F3_NV3_spread_brier_vs_mid | F3 | -0.00003 | 0.15584 | 0.2260 | 1.0000 |
| F3_NV3_spread_logloss_vs_mid | F3 | -0.00009 | 0.26873 | 0.3401 | 1.0000 |
| F3_NV4_model_age_brier_vs_mid | F3 | -0.00004 | 0.14785 | 0.2260 | 1.0000 |
| F3_NV4_model_age_logloss_vs_mid | F3 | -0.00010 | 0.25674 | 0.3401 | 1.0000 |
| F3_BOTH_NV3_NV4_brier_vs_mid | F3 | -0.00003 | 0.15584 | 0.2260 | 1.0000 |
| F3_BOTH_NV3_NV4_logloss_vs_mid | F3 | -0.00009 | 0.26973 | 0.3401 | 1.0000 |

Gate detail: {"F1_F2_ticket_receipts_available": false, "F1_F2_ticket_cap_status": "INCONCLUSIVE", "F3_ticket_combo_kalshi_mid_available": false, "dual_baseline_consensusmain_F1F2_satisfied": false, "hist_B1_beat_pass_cells": [], "F3_beats_kalshi_mid_pass_cells": [], "F3_taker_roi_pass_cells": [], "ticket_cap_chosen_rule_on_selection": "as_played", "ticket_cap_risk_or_survival_pass_cells": [], "ticket_cap_raw_dollar_variance_pass_cells_mechanical_only": ["TICKET_CAP_0.33_daily_pnl_var_reduction"], "ticket_cap_raw_var_note": "Raw daily dollar P/L variance falls when a cap accepts fewer tickets and less stake (e.g. cap 0.33 keeps ~46% of tickets); equal-budget variance is not reduced (ratio ~1.04, CI includes 1), survival P(any win/day) does not improve, and E[log wealth] CI includes 0. Raw dollar variance reduction alone is mechanical, not a deployable risk fix.", "ticket_cap_meaningful_fix_requires": "chosen cap rule on selection AND significant equal-budget variance reduction or survival/log-wealth improvement AND dual-baseline + multiplicity pass; none holds.", "blind_reproduction_ok": true, "blind_tool_result": "PROMOTE_OK", "blind_tool_promote_flag_note": "blind_recompute returns PROMOTE_OK on reproduction/mid-skill sanity only; it does not apply the FBQ-779 clustered-CI / BH-q / dual-baseline / taker-ROI gate. The study verdict remains NO EDGE.", "EDGE": false, "DEPLOYABLE_FIX": false, "verdict": "NO EDGE"}

## 8. Frozen evaluator and blind recompute

| Frozen evaluator item | Value |
|---|---|
| n | 23983 |
| Brier model / Brier real-ask market | 0.12852 / 0.12867 |
| Brier skill vs real ask | 0.00118 |
| Log-loss model / market | 0.41354 / 0.41430 |
| Taker ROI post-fee (contracts=$1 notional at ask) | -0.0925 |
| ROI 95% cluster CI / p(ROI<=0) | [-0.1178, -0.0652] / 1.000 |

Blind recompute (p_market=Kalshi mid): result=PROMOTE_OK, reproduction_ok=True, promotion_edge=PASS, recomputed n=23983, brier_skill_vs_market=0.00027.

blind_recompute reproduction_ok=true (claimed metrics reproduce exactly) and its tool result PROMOTE_OK is only its label-sanity/mid-skill promotion check; it does not test the FBQ-779 clustered-CI / BH-q / dual-baseline / fee-adjusted real-ask ROI gate. Frozen evaluator on F3 n=23983 shows Brier 0.12852 vs real-ask market 0.12867 (skill 0.00118), but delta_brier clustered 95% CI includes 0 and BH q=0.32; its post-fee taker ROI on all panel rows at real ask is -0.0925 (CI [-0.1178,-0.0652], p(ROI<=0)=1.0), and under the model>ask+1c-fee threshold the candidate has n_bets=0 (<50), so no EDGE.
Frozen-evaluator taker ROI is on all 23983 panel rows at the real ask (flat $1 notional, post-fee), not only thresholded candidate bets; the model>ask+fee rule selected 0 bets (<50 minimum).

- Temp prediction files were removed after the checks. Because the verdict is not EDGE/DEPLOYABLE FIX, the OOS prediction panel was deleted per FBQ-667 hygiene (rows built=121031).

## 9. Limitations and what would change the verdict

- Ticket receipts cover one season (2026-27, 69 dates, 571 tickets, 11 wins); F1/F2 ticket-level cap folds need multi-season ticket receipts that do not exist locally. F1/F2 leg-level sweeps are available and fail OOS.
- Ticket-level Kalshi mid is unavailable for KXMVECROSSCATEGORY combos; synthesizing a combo mid from leg mids with nth roots is banned, so the F3 ticket-level dual baseline is absent.
- Outcomes are extreme longshots; only 11 wins and 4 co-winning pairs, so same-day outcome-correlation tests are low power.
- The cap replay is an acceptance/subset replay of archived tickets; it does not create new diversified tickets. A true diversification cap would require a new ticket-construction policy with archived quotes, which this study does not claim.
- No DEPLOYABLE FIX/EDGE is claimed; no maker-ROI claim; no cash-out recommendation; no betting or live API calls.

## Five-line summary
1. FBQ-779 measured same-day cross-ticket overlap and leg shares on 528 primary archived tickets across 67 dates (69 total, Nov 28-29 excluded; 571 receipts with 11 wins), and replayed leg-share caps 0.5/0.33 using only archived ticket stakes/P&L.
2. Primary dates had 33/67 dates with max leg share >0.5; 57/3949 same-day ticket pairs had Jaccard>=0.8; 0.083 mean co-win-pair Jaccard vs 0.079 all pairs (permutation p=0.497, low power with 4 co-win pairs).
3. Chronological selection chose as_played; on scoring dates >=2026-12-01, as-played P(any win/day)=0.130, P/L $-646.26, daily var $2251.52 vs cap0.5 0.130, $-467.54; cap0.33 0.087, $-205.60; E[log wealth] -0.07932 vs -0.07484 / -0.07514.
4. Leg-level feature sweeps (F1/F2 real-vig consensus_main NV1=f_three_in_four, NV2=f_prior_over oriented by side sign; F3 Kalshi quote NV3=spread, NV4=model_age_min) produced 29 formal cells with BH q<=0.05=1 and Holm q<=0.05=1; no candidate beat both baselines or produced a positive-ROI clustered CI pass.
5. Verdict NO EDGE (EDGE=False, DEPLOYABLE_FIX=False): F1/F2 ticket-level folds INCONCLUSIVE (no multi-season ticket receipts); F3 ticket combo mid absent (no nth-root synthesis); cap reduces ticket count/stake and does not improve survival or equal-budget variance or E[log wealth] (raw dollar variance drop is mechanical); frozen_evaluator + blind_recompute run (reproduction_ok=True), temp drops deleted; research only, no maker claim, no bets/API/secrets/live wiring/git push.

