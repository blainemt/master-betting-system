# FBQ-804 — Role-Locked NBA Assists NO Ceilings for Non-Passing Bigs and Rim-Runners

## Strongest counterargument first
The market already prices the role. In the Dec-2026 Kalshi `KXNBAAST` 85-98c NO band the price-matched placebo (all NBA assists NO, n=1005) hit 0.9035 at mean ask 0.9152 (hit-ask -0.0117, fee-adjusted ROI -2.34%). The role-locked non-passing big cell (n=70) hit 0.8429 at mean ask 0.9160 (hit-ask -0.0731, fee-adjusted ROI -8.98%). The role lock lowers the hit rate faster than the ask: role-locked bigs are priced even tighter relative to their true ceiling than the placebo. Historical real-vig NBA assist NO quotes never reach 85c (max real-vig NO ask 0.709 with spread<=0.06; 0 legs in 0.85-0.98 for F1/F2), so the historical fold of the booster band is INCONCLUSIVE. FBQ-662 (no edge from potential-assist and opportunity features) and FBQ-629 (high-ask NBA STD NO negative after fees) both point the same way.

**Verdict: INCONCLUSIVE.** EDGE=False; DEPLOYABLE_FIX=False. Historical real-vig NBA assist NO quotes never reach the 85-98c booster band (max real-vig NO ask 0.709 with spread<=0.06; 0 legs in 0.85-0.98 for F1/F2), so required historical price field is absent; F3 has full 17-date coverage and independently evaluates to NO EDGE on every cell.

## Data, fixed split and guardrails
- **Historical real-vig prices:** `data/odds_hist.db` (read-only `?mode=ro`) NBA `player_assists`, de-vigged per book across 17677 multi-book groups; spread<=0.06 rows=14068; max ask=0.7333; rows in 0.85-0.98 (any spread)=0. `translated_main_fair` rows in fs_parlay_legs=631421 (NBA ast=115525); used=0.
- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 fit -> Dec-2026 Kalshi. No season substituted; Nov 28-29 excluded; all box features strictly prior (shifted pre-game), ET `slate_date` from UTC timestamps.
- **F3 Dec-2026 Kalshi coverage:** quote_time_log pregame-valid unique tickers=60966 (ET dates 2026-12-03..2026-12-26), results.jsonl settled yes/no tickers=31153, matched tickers=28741; KXNBAAST clean NO quotes=5006, settled=2732, band 0.85-0.98 n=1005, ET dates=17 (15+ date gate=True), 23k+ legs gate=True. Scalar/void (DNP) settlements excluded=387.
- **Role definition (fit on training seasons only):** big = posg `C` or arch_pf `big`; non-passing = prior ast/36 <= 3.3838 (training-big median; core variant <= 2.8341), prior usage <= 0.5139; stable role = prior games>=8, starter rate>=0.5, prior 10-game minutes>=18. F3 band big=157, role_locked_core=52, role_locked_big=70, loose(two-condition only)=83; band legs without prior-season role metadata (not classified, never counted as big)=78.
- **Guardrails:** exact ceil taker fee `ceil(7*p*(1-p))/100`; spread<=0.05/0.06; Kalshi de-vig mid baseline; real-vig consensus main baseline for F1/F2; no paid-feed lookahead; no maker-ROI claim (maker simulator run as diagnostic only on shadow_sim.parquet); no bets, RFQs, live APIs or SQLite writes.

## F1/F2 formal booster band (85-98c) and available-band secondary diagnostic
| Fold | Test season | 85-98c real-vig NO legs | Max real-vig NO ask | Formal band status |
|---|---|---:|---:|---|
| F1 | 2024-25 | 0 | 0.7093 | INCONCLUSIVE |
| F2 | 2025-26 | 0 | 0.7059 | INCONCLUSIVE |

Secondary diagnostic on the available real-vig NO band (all spread<=0.06 real-vig legs):
| Fold | Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee-adj ROI | ROI CI gid | ROI CI date | d Brier vs B1 | d LL vs B1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| F1 | placebo_all_nba_ast_no | 4554 | 432 | 160 | 0.5217 | 0.5233 | -0.0016 | -3.97% | [-0.0645,-0.0143] | [-0.0667,-0.0144] | 0.0036 | 0.0072 |
| F1 | big_all | 730 | 380 | 159 | 0.4795 | 0.5268 | -0.0474 | -12.32% | [-0.1921,-0.0494] | [-0.1869,-0.0588] | 0.0038 | 0.0076 |
| F1 | role_locked_core | 149 | 134 | 97 | 0.4564 | 0.5298 | -0.0734 | -16.99% | [-0.3111,-0.0247] | [-0.3191,-0.0319] | 0.0004 | 0.0010 |
| F1 | role_locked_big | 222 | 186 | 121 | 0.4685 | 0.5307 | -0.0622 | -14.93% | [-0.2630,-0.0346] | [-0.2689,-0.0248] | 0.0035 | 0.0071 |
| F1 | role_locked_loose | 283 | 225 | 129 | 0.4594 | 0.5343 | -0.0749 | -17.12% | [-0.2691,-0.0724] | [-0.2735,-0.0764] | 0.0021 | 0.0044 |
| F2 | placebo_all_nba_ast_no | 4504 | 420 | 158 | 0.5282 | 0.5266 | 0.0016 | -3.37% | [-0.0606,-0.0065] | [-0.0640,-0.0045] | 0.0038 | 0.0077 |
| F2 | big_all | 608 | 341 | 154 | 0.5263 | 0.5263 | -0.0000 | -3.66% | [-0.1116,+0.0323] | [-0.1172,+0.0517] | 0.0052 | 0.0106 |
| F2 | role_locked_core | 132 | 113 | 84 | 0.5455 | 0.5275 | 0.0179 | -0.38% | [-0.1589,+0.1530] | [-0.1453,+0.1565] | 0.0077 | 0.0155 |
| F2 | role_locked_big | 159 | 134 | 98 | 0.5472 | 0.5241 | 0.0231 | 0.56% | [-0.1294,+0.1433] | [-0.1319,+0.1525] | 0.0056 | 0.0112 |
| F2 | role_locked_loose | 203 | 164 | 106 | 0.5419 | 0.5277 | 0.0142 | -1.06% | [-0.1288,+0.1023] | [-0.1319,+0.1205] | 0.0056 | 0.0114 |

## F3 Dec-2026 Kalshi KXNBAAST NO 85-98c booster cells (real asks, exact taker fee)
| Cell | Bets | Games | ET dates | Hit | Ask | Hit-ask | Fee-adj ROI | ROI CI gid | ROI CI date | Blowup | Brier model | Brier mid | d Brier | d LL | Stake $ | P&L $ |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---:|
| placebo_all_nba_ast_no | 1005 | 109 | 17 | 0.9035 | 0.9152 | -0.0117 | -2.34% | [-0.0418,-0.0050] | [-0.0380,-0.0069] | 0.0965 | 0.1710 | 0.0856 | 0.0854 | 0.2235 | 929.78 | -21.78 |
| big_all | 157 | 90 | 17 | 0.8790 | 0.9192 | -0.0402 | -5.40% | [-0.1057,-0.0016] | [-0.1125,-0.0056] | 0.1210 | 0.1825 | 0.1060 | 0.0765 | 0.1837 | 145.88 | -7.88 |
| role_locked_loose | 83 | 64 | 17 | 0.8554 | 0.9163 | -0.0608 | -7.65% | [-0.1686,+0.0014] | [-0.1688,+0.0053] | 0.1446 | 0.1930 | 0.1236 | 0.0694 | 0.1572 | 76.88 | -5.88 |
| role_locked_core | 52 | 46 | 12 | 0.8462 | 0.9227 | -0.0765 | -9.28% | [-0.2003,-0.0057] | [-0.1829,-0.0162] | 0.1538 | 0.1902 | 0.1287 | 0.0615 | 0.1491 | 48.50 | -4.50 |
| role_locked_big | 70 | 58 | 16 | 0.8429 | 0.9160 | -0.0731 | -8.98% | [-0.1944,+0.0016] | [-0.1821,-0.0104] | 0.1571 | 0.1959 | 0.1329 | 0.0629 | 0.1370 | 64.82 | -5.82 |
| role_locked_big_minus_promotion_surge | 62 | 52 | 16 | 0.8548 | 0.9153 | -0.0605 | -7.62% | [-0.1895,+0.0130] | [-0.1936,+0.0245] | 0.1452 | 0.1945 | 0.1224 | 0.0720 | 0.1645 | 57.37 | -4.37 |
| role_locked_big_minus_minutes_spike | 68 | 57 | 16 | 0.8382 | 0.9160 | -0.0778 | -9.48% | [-0.2002,-0.0035] | [-0.1848,-0.0133] | 0.1618 | 0.1965 | 0.1366 | 0.0599 | 0.1280 | 62.97 | -5.97 |
| role_locked_big_minus_creator_out | 61 | 51 | 16 | 0.8361 | 0.9174 | -0.0813 | -9.85% | [-0.2188,+0.0030] | [-0.2152,-0.0019] | 0.1639 | 0.1993 | 0.1380 | 0.0613 | 0.1287 | 56.57 | -5.57 |
| role_locked_big_minus_all_vetoes | 53 | 45 | 16 | 0.8302 | 0.9164 | -0.0862 | -10.39% | [-0.2261,+0.0108] | [-0.2451,+0.0146] | 0.1698 | 0.2006 | 0.1412 | 0.0593 | 0.1245 | 49.10 | -5.10 |
| big_all_minus_all_vetoes | 109 | 74 | 17 | 0.8624 | 0.9216 | -0.0592 | -7.43% | [-0.1448,-0.0101] | [-0.1538,-0.0102] | 0.1376 | 0.1854 | 0.1177 | 0.0678 | 0.1581 | 101.54 | -7.54 |

## Veto diagnostics (unvetoed vs vetoed, F3 85-98c)
| Fold | Base cell | Veto | Unv n | Unv hit | Unv ROI | Unv blowup | Vet n | Vet hit | Vet ROI | Vet blowup | Legs removed | Blowup rel removed | Avoided loss $/$ | Foregone profit $/$ | Net delta $/$ | p blowup | p ROI not lower |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F3 | role_locked_big | playmaking_promotion_surge | 70 | 0.8429 | -8.98% | 0.1571 | 62 | 0.8548 | -7.62% | 0.1452 | 11.43% | 0.0762 | 0.0287 | 0.0063 | 0.0224 | 0.4246 | 0.5840 |
| F3 | role_locked_big | minutes_spike_3v10 | 70 | 0.8429 | -8.98% | 0.1571 | 68 | 0.8382 | -9.48% | 0.1618 | 2.86% | -0.0294 | 0.0000 | 0.0023 | -0.0023 | 0.5293 | 0.4630 |
| F3 | role_locked_big | primary_creator_out_prev_game | 70 | 0.8429 | -8.98% | 0.1571 | 61 | 0.8361 | -9.85% | 0.1639 | 12.86% | -0.0432 | 0.0140 | 0.0102 | 0.0039 | 0.5416 | 0.4380 |
| F3 | role_locked_big | ALL_VETOES | 70 | 0.8429 | -8.98% | 0.1571 | 53 | 0.8302 | -10.39% | 0.1698 | 24.29% | -0.0806 | 0.0287 | 0.0176 | 0.0111 | 0.5737 | 0.4200 |
| F3 | big_all | playmaking_promotion_surge | 157 | 0.8790 | -5.40% | 0.1210 | 122 | 0.8770 | -5.72% | 0.1230 | 22.29% | -0.0160 | 0.0255 | 0.0160 | 0.0095 | 0.5194 | 0.4630 |
| F3 | big_all | minutes_spike_3v10 | 157 | 0.8790 | -5.40% | 0.1210 | 154 | 0.8766 | -5.65% | 0.1234 | 1.91% | -0.0195 | 0.0000 | 0.0014 | -0.0014 | 0.5252 | 0.4610 |
| F3 | big_all | primary_creator_out_prev_game | 157 | 0.8790 | -5.40% | 0.1210 | 143 | 0.8741 | -6.10% | 0.1259 | 8.92% | -0.0401 | 0.0062 | 0.0079 | -0.0016 | 0.5506 | 0.4420 |
| F3 | big_all | ALL_VETOES | 157 | 0.8790 | -5.40% | 0.1210 | 109 | 0.8624 | -7.43% | 0.1376 | 30.57% | -0.1371 | 0.0255 | 0.0232 | 0.0023 | 0.6528 | 0.3180 |

## New candidate variables (walk-forward OOS, 4 invented box/rotation variables)
| Variable | Mechanism | Train tau (q75) | F3 model-add d Brier | CI gid | p | Kept n | Kept hit | Kept ask | Kept ROI | Removed ROI | F1 add d Brier | F2 add d Brier |
|---|---|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| short_roll_ast_surge | playmaking_promotion_box | 0.8779 | 0.0004 | [+0.0003,+0.0005] | 1.0000 | 799 | 0.9061 | 0.9153 | -2.07% | -3.39% | -0.0000 | 0.0001 |
| teammate_assist_concentration | coach_rotation_microstructure | 0.5339 | 0.0009 | [+0.0002,+0.0016] | 1.0000 | 767 | 0.9035 | 0.9151 | -2.33% | -2.38% | -0.0004 | -0.0000 |
| primary_creator_out_prev_game | lineup_role_promotion | 0.0000 | -0.0000 | [-0.0000,+0.0000] | 0.4890 | 888 | 0.9065 | 0.9160 | -2.10% | -4.19% | -0.0001 | 0.0000 |
| minutes_spike_3v10 | schedule_fatigue_rotation | 2.0000 | -0.0036 | [-0.0042,-0.0030] | 0.0000 | 766 | 0.8982 | 0.9139 | -2.78% | -0.94% | -0.0002 | -0.0002 |

## Multiplicity and gates
- Formal tests=108; BH q<=0.05=1; Holm p<=0.05=1; ROI pass cells=0; dual-baseline score pass cells=0; EDGE=False; DEPLOYABLE_FIX=False.
- BH-significant score tests=0; BH-significant ROI tests=0. Kalshi mid (F3) and B1_market_close (F1/F2) dual baseline cannot be passed when the historical 85-98c band has 0 real-vig quotes.
- BH q<=0.05 tests: NEWVAR|minutes_spike_3v10|F3_model_add_d_brier (metric=d_brier, delta=-0.0036, n=1005, q=0.0000). This is a model-vs-base-model Brier improvement only; both models are far worse than Kalshi mid (see cell table), the high-minutes-spike filter lowers ROI (kept -2.78% vs removed -0.94%), and the test is not a score pass vs the market baseline, so it does not support EDGE or DEPLOYABLE FIX.
- **Maker adverse-selection diagnostic:** maker_fill_simulator.py ran on shadow_sim.parquet (rows=9989, dates=10, diagnostic_only_lt15_dates=True); matched F3 band legs=100 across 7 dates; maker_claim=false (no maker-ROI claim).
- **Frozen evaluator / blind recompute:** primary F3 panel n=1005 (games=109, dates=17); frozen rc=0 brier=0.1710 brier_market_vs_real_ask=0.0857 skill=-0.9945 log_loss=0.5318 roi_post_fee=-0.0234; blind rc=0 status=None promotion_edge=FAIL blocks=[].

## Artifacts and hygiene
- Script `research/freebuff_runs/fbq804_ee_t2_nba_nonpassing_big_assists_no_ceiling.py`; report `fbq804_ee_t2_nba_nonpassing_big_assists_no_ceiling.md`; metrics `fbq804_ee_t2_nba_nonpassing_big_assists_no_ceiling.json`. Intermediate prediction panel `*_preds.csv` was emitted for the frozen evaluator and then deleted because the verdict is not EDGE/DEPLOYABLE FIX (disk hygiene); work parquets removed. No existing git-tracked report overwritten; no shared input deleted; no bets/APIs/secrets/live wiring/git push; verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
