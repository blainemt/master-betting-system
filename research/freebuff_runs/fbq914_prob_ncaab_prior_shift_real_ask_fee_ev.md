# FBQ-914: fee-adjusted EV of DISC-012 NCAAB p_shift on real Kalshi 90%+ asks

**Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False).  Confidence: high that frozen p_shift cannot clear the taker fee on NCAAB 90%+ asks; formal gate inconclusive because selected n=0<50 and test window has 11 settled ET dates (<15).

**Strongest counterargument first:** At 90%+ prices the 1-cent exact taker fee (~1.0pp) and 2-3c spread eat the sub-1pp prior-shift calibration gain; frozen p_shift = ask - 0.545pp on every leg, so p_shift - ask never exceeds fee and the edge>fee selection takes zero bets.

## Scope, data, and guardrails

- Research only; no bets, no trading API, no RFQs, no live model/recorder/watchdog/port 8787/forever2.sh touched, no credentials read, no SQLite database opened, no git commit/push.
- Primary real-ask panel: NCAAB legs from `research/model_continuous/quote_time_log/log/snap_*.parquet` at fixed **T-60 minutes_to_tip** (last pregame snapshot with `minutes_to_tip >= 60`, earliest fallback for 0.68% of rows), both sides, real Kalshi side asks, `ask >= 0.90` and `< 1.0`, side spread `ask - bid <= 0.05`; outcomes joined from `research/forward_tracker/results.jsonl` (`result in yes/no`); ET `slate_date` computed from `game_start_utc` with `America/New_York` (no UTC string slicing).
- Historical NCAAB walk-forward uses `fs_parlay_legs.parquet` `book_game_contract` (real-vig book game proxy; not a Kalshi ask, no real-ask ROI claim); parent forward replication uses `fs_parlay_forward_legs.parquet` `kalshi_ask`.
- Guardrail 1: `translated_main_fair` rows used = 0. Guardrail 2: ET slate dates used; full F3 coverage audit = 33,736 joined tickers / 22 ET dates (2026-12-03 -> 2026-12-27), full F3 gate = True. Guardrail 3: no maker-priced ROI/EDGE claim and no maker simulation run.
- Frozen DISC-012 NCAAB_2026-27 p_shift: `p_shift = clip(ask + lambda * delta, 0.01, 0.99)`, `lambda = 0.523213`, `delta_yes = -0.010441`, `delta_no = -0.010415`; hence `p_shift - ask = -0.00545` (YES) / `-0.00545` (NO) on every leg.
- Exact taker fee: `ceil(0.07*ask*(1-ask)*100)/100` dollars per contract; fee is $0.01 on every ask>=0.90 row. Selection rule: `p_shift - ask > exact fee`.
- Fixed split: Dec-2026 Kalshi train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date (2026-12-23); zero game overlap; no Nov 28-29 fitting or scoring.

## 1. Coverage audit

| Panel | Rows | Games | ET dates | Date range | Mean ask | Mean hit |
|---|---:|---:|---:|---|---:|---:|
| Fixed-T60 real Kalshi NCAAB 90%+ legs (settled join) | 6,002 | 694 | 19 | 2026-12-03 -> 2026-12-23 | 0.9498 | 0.9375 |
| Train 2026-12-03..2026-12-10 | 2,482 | 292 | 8 | 2026-12-03 -> 2026-12-10 | 0.9482 | 0.9351 |
| Test 2026-12-11..2026-12-23 | 3,520 | 402 | 11 | 2026-12-11 -> 2026-12-23 | 0.9510 | 0.9392 |

Test ET dates (11): 2026-12-11, 2026-12-12, 2026-12-13, 2026-12-14, 2026-12-16, 2026-12-17, 2026-12-18, 2026-12-19, 2026-12-21, 2026-12-22, 2026-12-23.  Train/test game overlap = 0; bad Nov 28-29 dates present = []. Test window has **11 ET dates (< 15)** because NCAAB has no settled games on Dec 15/20 and no result rows after Dec 23; the next NCAAB games (Dec 28-29) are not settled in `results.jsonl` yet.

F3 cross-check: full multi-date quote_time_log x results.jsonl joins **33,736 tickers over 22 ET dates** (2026-12-03 -> 2026-12-27); guardrail gate (>=15 dates, >=23k legs) = **True**. By sport: NCAAB 14,590 tickers/19 dates; NBA 16,567 tickers/19 dates; NHL 2,579 tickers/16 dates.

## 2. Main results — frozen p_shift fee-adjusted EV (test dates only)

| Metric | Value |
|---|---:|
| Test legs / games / ET dates | 3,520 / 402 / 11 |
| Mean ask / mean hit | 0.9510 / 0.9392 |
| Mean p_shift / p_shift - ask | 0.9455 / -0.545 pp |
| Exact taker fee (mean) | $0.0100 |
| **Selected bets (p_shift - ask > fee)** | **0** |
| All-row post-fee edge / ROI | -2.176 pp / -0.0226 |
| All-row post-fee ROI 95% CI (ET-date cluster) | [-0.0356, -0.0138] |
| All-row post-fee ROI 95% CI (game cluster) | [-0.0337, -0.0119] |
| All-row p_shift ECE90 / Brier / log-loss | 0.631 pp / 0.05589 / 0.21756 |
| Raw ask ECE90 / Brier / log-loss | 1.176 pp / 0.05598 / 0.21849 |
| Kalshi mid ECE90 / Brier / log-loss | 0.097 pp / 0.05575 / 0.21696 |
| cap95 ECE90 / Brier / log-loss | 0.166 pp / 0.05630 / 0.22265 |

**Selection is structurally empty.** Frozen `p_shift` is 0.545 pp *below* the ask on every leg, while the exact taker fee is 1.00 cent (on asks 0.90-0.99). Thus `p_shift - ask > fee` is false on all 3,520 test legs (`n_take = 0`); no selected-bet ROI or clustered CI exists, and the formal gate says INCONCLUSIVE when selected n < 50 or test ET dates < 15. The all-row post-fee ROI is negative with a clustered CI below 0.

Predictor comparison on test legs (all rows, fee-adjusted ROI, selection by edge > fee):

| Predictor | n_take | mean model edge (pp) | all-row post-fee ROI | 95% CI (date) | ECE90 (pp) | Brier | log-loss |
|---|---:|---:|---:|---|---:|---:|---:|
| p_raw | 0 | +0.000 | -0.0226 | [-0.0353, -0.0142] | 1.176 | 0.05598 | 0.21849 |
| p_shift | 0 | -0.545 | -0.0226 | [-0.0353, -0.0142] | 0.631 | 0.05589 | 0.21756 |
| p_shift_lam1 | 0 | -1.042 | -0.0226 | [-0.0353, -0.0142] | 0.134 | 0.05585 | 0.21749 |
| cap95 | 0 | -1.342 | -0.0226 | [-0.0353, -0.0142] | 0.166 | 0.05630 | 0.22265 |
| mid | 0 | -1.273 | -0.0226 | [-0.0353, -0.0142] | 0.097 | 0.05575 | 0.21696 |

**B1_market_close comparison (covered subset only, n=70 test legs; book_game_snapshots_dec covers Dec 14-23 main lines and the team-name matcher matched 70 test legs):** B1 ECE90 4.223 pp / Brier 0.07403 / log-loss 0.26782; p_shift on the same subset ECE90 1.382 pp / Brier 0.05094. B1 coverage is too partial to certify the EDGE gate; the primary gate already fails on n_take=0 and <15 ET dates.

### Price-matched placebo / price-band cells

Primary-predictor selection cells with a price-matched placebo: **0** (raw / p_shift / p_shift_lam1 / cap95 / mid all have n_take=0, so primary selection-vs-placebo ROI is not estimable). All test-row price bands have n_take=0; all-row post-fee ROI by market x side x price band is in the JSON (`price_band_cells_test`). Feature-model selection cells with takes do have price-matched placebo comparisons (Section 4).

### Model comparison with clustered bootstrap (p_shift vs raw / mid / cap95 / B1)

| Candidate vs baseline | Metric | n | Δ (positive = candidate better) | 95% CI (date) | p_two (date) | Better? |
|---|---|---:|---:|---|---:|---|
| p_shift vs p_raw | brier | 3520 | +0.000098 | [0.0000, 0.0002] | 0.0352 | True |
| p_shift vs p_raw | logloss | 3520 | +0.000929 | [-0.0004, 0.0028] | 0.2068 | False |
| p_shift vs mid | brier | 3520 | -0.000130 | [-0.0003, -0.0000] | 0.0108 | False |
| p_shift vs mid | logloss | 3520 | -0.000604 | [-0.0032, 0.0011] | 0.5187 | False |
| mid vs p_raw | brier | 3520 | +0.000229 | [0.0000, 0.0006] | 0.0096 | True |
| mid vs p_raw | logloss | 3520 | +0.001533 | [-0.0015, 0.0060] | 0.3527 | False |
| cap95 vs p_raw | brier | 3520 | -0.000312 | [-0.0006, 0.0000] | 0.0884 | False |
| cap95 vs p_raw | logloss | 3520 | -0.004160 | [-0.0089, 0.0018] | 0.1892 | False |
| p_shift vs cap95 | brier | 3520 | +0.000411 | [0.0001, 0.0006] | 0.0068 | True |
| p_shift vs cap95 | logloss | 3520 | +0.005090 | [0.0007, 0.0086] | 0.0236 | True |
| p_shift vs b1_close | brier | 70 | +0.023091 | [0.0025, 0.0608] | 0.0004 | True |
| p_shift vs b1_close | logloss | 70 | +0.080775 | [0.0216, 0.2066] | 0.0004 | True |
| mid vs b1_close | brier | 70 | +0.023046 | [0.0025, 0.0608] | 0.0004 | True |
| mid vs b1_close | logloss | 70 | +0.080503 | [0.0217, 0.2066] | 0.0004 | True |
| p_shift vs mid | brier | 70 | +0.000044 | [-0.0000, 0.0001] | 0.0888 | False |
| p_shift vs mid | logloss | 70 | +0.000272 | [-0.0002, 0.0012] | 0.5979 | False |

## 3. Historical NCAAB walk-forward and parent forward replication

- **NCAAB 2025-26 walk-forward (train 2024-25; book_game_contract proxy; 2023-24 absent):** n_train=1201, n_test=1130, test dates=129, games=1130, fitted lambda=0.2903. raw ECE90 0.862 pp / Brier 0.05182; p_shift ECE90 0.510 pp / Brier 0.05177; n_take=0; all-row proxy post-fee ROI -0.0193 [-0.0341, -0.0060]. book_game_contract is real-vig book proxy, not a Kalshi real ask; no real-ask ROI/EDGE claim.
- **Parent DISC-012 forward NCAAB replication (real kalshi_ask, Nov 1-Dec 16, 43 ET dates, not fixed-T60):** n=16,080, dates=43, games=1681, mean ask=0.9511, mean hit=0.9302, mean p_shift-ask=-0.545 pp, n_take=0, all-row post-fee ROI=-0.0322 [-0.0406, -0.0249].

## 4. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)

5 new candidate variables were defined and walk-forward tested on test ET dates with expanding prior-date training; baseline logistic model uses `logit(ask)`, candidate adds the feature; Δ = baseline loss - candidate loss (positive = candidate better); CIs are game- and ET-date-clustered bootstrap.

| Feature | Description | OOS n / dates | ΔBrier (CI date) | p_two | ΔLog-loss (CI date) | p_two | n_take | take ROI (CI date) | placebo p |
|---|---|---:|---|---:|---|---:|---:|---|---:|
| model_minus_mid | Kalshi NCAAB shadow model_p minus Kalshi mid at fixed T-60 (model/market disagreement) | 2,342 / 11 | +0.000005 ([-0.0000, 0.0001]) | 0.7942 | +0.000028 ([-0.0002, 0.0003]) | 0.8510 | 0 | n/a  | n/a |
| ask_drift | T-60 ask minus first pregame ask for the leg (price-path momentum) | 3,520 / 11 | +0.000045 ([-0.0001, 0.0001]) | 0.4411 | +0.000253 ([-0.0008, 0.0010]) | 0.5543 | 52 | 0.0039740640033465524 [-0.0930, 0.0412] | 0.1456953642384106 |
| spread_width | side ask minus bid at fixed T-60 (liquidity / adverse-selection width) | 3,520 / 11 | -0.000025 ([-0.0001, 0.0001]) | 0.6255 | -0.000034 ([-0.0005, 0.0008]) | 0.9158 | 0 | n/a  | n/a |
| alt_line_depth | log1p(main_line_rank) at fixed T-60 (line-ladder geometry) | 3,520 / 11 | -0.000011 ([-0.0001, 0.0001]) | 0.8258 | -0.000085 ([-0.0010, 0.0007]) | 0.8418 | 40 | -0.05711206896551725 [-0.2109, 0.0144] | 1.0 |
| team_games_last7 | team prior games in the previous 7 ET days (schedule/fatigue) | 3,460 / 11 | -0.000183 ([-0.0004, -0.0000]) | 0.0120 | -0.001341 ([-0.0032, -0.0001]) | 0.0288 | 42 | -0.011446409989594196 [-0.2727, 0.0989] | 0.5894039735099338 |

Feature selection cells with a price-matched placebo comparison: 3 / 5; every feature cell with n_take>0 is compared to a 1:1 ask-matched placebo (same market/side, ask within 0.005) in the table above. Multiplicity ledger (model/feature Brier/log-loss tests only; ROI selection tests = 0 because n_take=0 for every primary predictor): 26 tests (10 feature, 16 model comparison); BH q<=0.05 count=8, Holm<=0.05 count=4, min BH q=0.002599480103979204, min Holm=0.010397920415916816. The ROI BH/Holm gate is therefore not triggered (no ROI-selected bets); feature discovery does not certify any edge.

## 5. Interpretation, strongest counterargument, next branches

1. **Strongest counterargument confirmed before any sweep:** at 90%+ asks, the exact taker fee is 1.00 cent and the spread is 1-3 cents, while the frozen DISC-012 prior shift moves the probability by only -0.545 pp. `p_shift - ask` is negative on every leg, so the pre-registered edge>fee rule takes **zero bets** on the frozen test split. This is a structural fee-vs-calibration-gain failure, not a small-sample fluke.
2. **All-row fee-adjusted ROI is negative** on the fixed-T60 test panel with both ET-date and game clustered 95% CIs below 0; raw ask, Kalshi mid, cap95 and p_shift all lose after the 1-cent taker fee. p_shift improves calibration vs raw and cap95 on ECE90 but trades it against Brier/log-loss and never creates a fee-clearing edge; the model does not beat both Kalshi mid and B1_market_close on Brier/log-loss.
3. **Formal verdict is INCONCLUSIVE, not EDGE/DEPLOYABLE FIX:** selected n=0 (<50), test window has only 11 settled ET dates (<15), and F3 test-settlement coverage is partial for NCAAB even though the global multi-date F3 audit passes (22 dates, 33,736 tickers). No calibration-only process win is promoted to DEPLOYABLE FIX because p_shift loses to existing Platt/isotonic/cap95 on parent metrics and has no fee-adjusted ROI proof.
4. **Feature discovery does not rescue ROI:** none of the five WF-tested new candidates improves OOS Brier/log-loss (Δ = baseline loss - candidate loss; positive is better). `team_games_last7` actually worsens Brier (Δ -0.000183, date p=0.0120, BH q=0.039) and fails Holm (adjusted p 0.228 for Brier, 0.490 for log-loss); its fee-adjusted take cell has n=42 over 3 dates with ROI -0.0114 and placebo p=0.589. `ask_drift` takes n=52 over 6 dates with ROI +0.0040 but its 95% CI spans zero and placebo p=0.146, and it fails the >=15 ET-date gate. No feature cell improves OOS prediction or clears the ROI gate.
5. **Two next branches:** (i) extend the fixed-T60 NCAAB test window to >=15 settled ET dates (Dec 28+ results) and test p_shift only as a calibration input to a model with >=1.5pp independent edge over ask or an explicit fee-clearing price gate; (ii) test a stronger independent signal (book-disagreement / line-move / model-vs-mid features) against B1_market_close and Kalshi mid before any fee/taker claim.

## 6. Reproduction and hygiene

- Script: `research/freebuff_runs/fbq914_prob_ncaab_prior_shift_real_ask_fee_ev.py` (local prep + Agent37-compatible analysis; `--finalize <result.json>` writes this report and metrics JSON).
- Metrics JSON: `research/freebuff_runs/fbq914_prob_ncaab_prior_shift_real_ask_fee_ev.json`.
- No OOS prediction CSV kept because verdict is not EDGE or DEPLOYABLE FIX; no raw prediction dump written; work intermediates removed; shared input parquets untouched.
- No tracked report overwritten; no git commit or push; no SQLite opened; no live process or credential touched.
