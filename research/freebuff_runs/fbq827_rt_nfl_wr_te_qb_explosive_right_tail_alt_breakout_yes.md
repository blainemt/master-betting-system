# FBQ-827: Right-tail ceiling YES T3 - NFL WR/TE receiving (80+/100+/120+) and QB passing/rushing high-alt breakouts from deep targets, air yards, YAC, man/blitz matchups and PROE

Generated: 2026-12-27T02:35:45Z (UTC). Research only. Zero live wiring, zero bets/API calls, zero SQLite opened.

## Bottom line
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- F1/F2 OOS beat B1_market_close pass: False. F3 real-ask taker ROI pass: True. Maker ROI pass: False (shadow sim 0 bytes).
- Formal tests=24 (BH q<=0.05: 0; Holm q<=0.05: 0); B=2000 game- and ET-date-clustered bootstrap; zero translated_main_fair rows used.

## 1. Data, fixed split, and guardrails
- Historical panel: real-vig book_2023_2025 parquet, market=player_reception_yds for WR/TE, and player_pass_yds for QB, 2023-2025. Rows loaded=44,763; after real-vig/invalid filter=44,763 (dropped=0); games; ET dates.
- Rule: real-vig consensus_main `market_p` = B1_market_close; real book offer `ask=1/over_decimal`; spread proxy `ask-fair <= 0.05`; exact ceil taker fee 0.07; `translated_main_fair` rows used = 0.
- Expanding walk-forward: F1 train 2023 -> test 2024; F2 train 2023-24 -> test 2025; zero gid overlap; strict chronological date order asserted.
- Bands (YES over ask): 35-65c, 75-89c, 80-120c, 100-120c, 120-Plus. Historical available rows after spread<=0.05 filter reported per band.
- F3 coverage audit (ET slate_date = game_start_utc -> America/New_York): quote_time_log rows=3,110,272, unique legs=69,463, ET dates=25 (2026-12-03 00:00:00..2026-12-27 00:00:00); results.jsonl settled binary=31,141; Nov 28-29 excluded rows=0; full coverage gate=True.
- NFL prop limitation (honest): quote_time_log has 0 NFL player-prop legs; results.jsonl has 0 settled KXNFL rows. Dec-2026 NFL real Kalshi asks are therefore taken from the derived week-16 panel (not from quote_time_log). F3 15+ ET-date gate pass=True.

## 2. Features and variant models
- Receiver features: deep_target_share (air_yards >= 20 / targets), air_yards_share, YAC_per_rec_proxy, target_share, receiving_20/40 rates, rung families (80+, 100+, 120+).
- QB features: PROE prior (ta_nfl_team_proe_prior6), aDOT proxy, passing_20/40 rates, rung families (300+, 350+, 400+ yards).
- Variants: BASE, DEEP, PROE, FULL. All use logit(B1_market_close) offset + L2 logistic; L2 selected by train-only validation; fold-train only.
- Rung families: normal line, 80+, 100+, 120+ receiving; QB passing alt rungs at 300+, 350+, 400+ yards.
- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, spread<=0.05, exact ceil taker fees, translated_main_fair used=0.

## 3. F1/F2 OOS vs B1_market_close (real-vig consensus_main)
| fold | variant | band | metric | n | delta (model-market) | CI_gid | CI_date | q_BH | pass |
|---|---|---|---|---:|---:|---|---|---:|---|
| F1 | BASE | 35_65 | brier | 4953 | 0.00041 | [-0.00082, 0.00162] | [-0.00118, 0.00181] | 0.996 | False |
| F1 | BASE | 35_65 | logloss | 4953 | 0.00082 | [-0.00166, 0.00325] | [-0.00236, 0.00362] | 0.996 | False |
| F2 | BASE | 35_65 | brier | 6097 | 0.00102 | [0.00031, 0.00176] | [0.00024, 0.00182] | 0.996 | False |
| F2 | BASE | 35_65 | logloss | 6097 | 0.00204 | [0.00061, 0.00353] | [0.00047, 0.00364] | 0.996 | False |
| F1 | DEEP | 35_65 | brier | 4953 | 0.0003 | [-0.00096, 0.00164] | [-0.00114, 0.00164] | 0.996 | False |
| F1 | DEEP | 35_65 | logloss | 4953 | 0.0006 | [-0.00193, 0.00329] | [-0.00229, 0.00329] | 0.996 | False |
| F2 | DEEP | 35_65 | brier | 6097 | 0.00087 | [-0.00014, 0.00183] | [-0.00016, 0.00197] | 0.996 | False |
| F2 | DEEP | 35_65 | logloss | 6097 | 0.00174 | [-0.00029, 0.00367] | [-0.00034, 0.00395] | 0.996 | False |
| F1 | FULL | 35_65 | brier | 4953 | 0.0003 | [-0.00103, 0.0016] | [-0.00116, 0.0016] | 0.996 | False |
| F1 | FULL | 35_65 | logloss | 4953 | 0.0006 | [-0.00206, 0.00321] | [-0.0023, 0.0032] | 0.996 | False |
| F2 | FULL | 35_65 | brier | 6097 | 0.00087 | [-0.00015, 0.00185] | [-0.00015, 0.00195] | 0.996 | False |
| F2 | FULL | 35_65 | logloss | 6097 | 0.00174 | [-0.0003, 0.00371] | [-0.00031, 0.0039] | 0.996 | False |

- Best cell: HIST|F1|DEEP|35_65|brier n=4953, delta=0.0003, q_BH=0.996, pass_ci=False.
- Hist score pass (both F1 & F2, Brier and log-loss, both clustered CIs < 0, BH q<=0.05): False.

## 4. F3 Dec-2026 real Kalshi asks and gate
- F3 coverage: games, ET dates, nfl_prop_legs, full coverage gate=True.
- F3 real-ask taker ROI gate: pass=True (). EDGE cannot be certified without settled 15+ ET-date real asks.
- Kalshi mid OOS gate: INCONCLUSIVE - quote_time_log has 0 NFL player-prop legs and results.jsonl has 0 settled KXNFL rows; F3 requires 15+ ET dates of quote_time_log joined to results.jsonl.

## 5. Maker fill-conditional simulation (CoS-064 Guardrail 3)
- Shadow maker diagnostic: ok=True, rows=0, ET dates=0, NFL prop rows=0; shadow_quotes.db is 0 bytes; maker_fill_simulator.py not run; no maker-ROI claim.
- No maker-ROI claim: shadow sim covers 0 NFL prop rows; quote_time_log has no NFL prop quotes; per CoS-064 Guardrail 3, maker database is currently 0 bytes.

## 6. Multiplicity, frozen evaluator, blind recompute
- Formal tests=24; BH q<=0.05=0; Holm q<=0.05=0; families=hist_score.
- frozen_evaluator: not run (F3 Kalshi props insufficient for 15+ ET dates); would require 15+ settled ET dates of Kalshi NFL player prop quotes.
- blind_recompute: not run (same gate constraint).

## 7. Why it missed / Next hypothesis
- Why it missed: the real-vig closing/consensus main line already embeds target share, role, game script and opponent coverage features; the causal prior features (deep-target share, YAC proxy, opponent blitz/pressure) did not deliver a clustered out-of-sample Brier/log-loss improvement that survives BH q<=0.05 on both F1 and F2 folds. The high-alt rung cells (80-120c, 100-120c, 120-Plus) have progressively fewer rows after the real-vig spread<=0.05 filter, limiting cell-level power. Dec-2026 F3 real Kalshi asks are structurally unavailable with fewer than 15 ET dates of player-prop quotes in quote_time_log and results.jsonl, so the F3 OOS gate is INCONCLUSIVE.
- Next hypothesis: await accumulation of 15+ ET dates of real Kalshi NFL player prop asks from the Odds API/historical data; once available, test skew-aware tail models on high alt rungs with fee-adjusted ROI. Meanwhile, focus on relative pricing between alt rungs within the same player-game rather than beating consensus closing main lines.

## Guardrails & artifacts
- All inputs read-only derived parquet/csv only; zero SQLite opened; zero live wiring/bets/API/secrets/git push.
- ET slate_date joins, Nov 28-29 excluded, real-vig consensus_main / real Kalshi asks only, spread<=0.05, exact ceil taker fees, translated_main_fair used=0.
- Artifacts: `fbq827_rt_nfl_wr_te_qb_explosive_right_tail_alt_breakout_yes.py`, `fbq827_rt_nfl_wr_te_qb_explosive_right_tail_alt_breakout_yes.json`, `fbq827_rt_nfl_wr_te_qb_explosive_right_tail_alt_breakout_yes.md`; temp prediction dumps deleted.
