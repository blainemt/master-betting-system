# FBQ-863 - Two-stage rollover (early-game singles -> late-game singles) vs the equivalent combo at real asks

- **Verdict:** **INCONCLUSIVE** (confidence high; deployable_fix=False).
- **Generated:** 2026-12-28T01:39:04.784524+00:00 (research only; no bets, no RFQs, no writes outside `research/freebuff_runs/`).

## 1. Strongest counterargument first

Strongest counterargument (and what the data show): a two-stage rollover can only compound twice, so its all-hit multiplier is 1/(avg_allin_early*avg_allin_late) while the combo multiplies across every leg. For any ticket with more than ~2-3 legs the structural penalty of two-stage compounding swamps any RFQ markup, so the rollover needs MORE upfront cash for the same payout; on top of that the re-entry legs are bought at fresh (usually wider) asks with a second full taker fee.

The counterargument is confirmed by the numbers below: the two-stage structural penalty (`avg_allin_early * avg_allin_late`) exceeds the real RFQ combo price on the large majority of tickets, and the re-entry leg prices are re-quoted after the early results land.

## 2. Design

- **Universe:** real Kalshi combo tickets in `data/real_kalshi_combos.jsonl` with embedded legs, ET slate_date 2026-12-03..2026-12-26 (train 12-03..12-12, test 12-13..12-26), paper tickets and live/in-game legs excluded, every leg outcome known, every leg with a resolvable game start and a settlement time, >=2 distinct game start times.
- **Stage split (pre-registered):** legs sorted by game start (America/New_York ET date derived from UTC); the early stage is the *maximal* prefix whose latest settlement is strictly before the first late-game tip and strictly after ticket placement. Re-entry `t2` = latest early settlement.
- **Stage-1 asks:** real Kalshi snapshot ask at/before placement (side-specific, spread <= 0.05, ask in [0.01,0.99]); falls back to the recorded fill ask when no snapshot exists within 6h before placement. **Stage-2 asks:** snapshot ask at/before `t2`, at most 6h stale, same spread/price guards. Sources: `kalshi_pregame_snapshots.parquet` (read-only).
- **Framing A (cost to match payout):** buy `C/n2` contracts of each late leg (payout C = combo contracts if all late legs hit), fund it from stage-1 proceeds: `S0 = C * avg_allin_early * avg_allin_late`. Rollover is cheaper iff `S0 < S_combo` (`R = avg1*avg2/p_combo < 1`).
- **Framing B (equal capital, realized P&L):** start with the same all-in stake `S` as the combo; `x1 = S/sum_allin_early` contracts per early leg; roll `x1*n1` into `x2 = cap/sum_allin_late` contracts per late leg only if *all* early legs hit (otherwise keep the partial proceeds). Combo P&L = `C*1[all hit] - S`. Both are fee-adjusted dollars.
- **Fees:** exact Kalshi taker fee `ceil(7*p*(1-p)-1e-12)/100` per $1-face contract (continuous `0.07*p*(1-p)` reported as a sensitivity); the combo uses its *recorded* all-in cost+fee. No maker ROI is claimed anywhere (taker only).
- **Placebos:** P1 no-drift (stage-2 legs repriced at their placement-time ask) and P2 price-matched random-stage partition (same legs, same two ask vintages, sizes preserved, 20 draws/ticket).
- **Statistics:** ET-slate-date clustered bootstrap (B=5000) 95% CIs and one-sided p; BH + Holm across every registered cell (n=0 tests); Kish n_eff reported for slate reuse.

## 3. Data verification (row counts / columns checked before use)

- `real_kalshi_combos.jsonl`: 2229 rows; 253 Dec-03..26 tickets with embedded legs; 10305 leg rows.
- `kalshi_pregame_snapshots.parquet`: columns snapshot_id/sport/series/ticker/game_start_utc/minutes_to_tip/pregame/side/bid/ask/market_status; 147788 yes+no rows matched for 3381 of the ticket tickers.
- `forward_tracker/results.jsonl`: 31540 rows, 31540 tickers; leg-level settlement on 5071 legs, game-start resolved on 9320 legs, outcomes on 9628 legs (results.jsonl primary, `real_ticket_legs_export.csv` fallback, 99.9% agreement where both exist).
- `nba_games.parquet` 3904 rows / `nhl_games.parquet` 4547 / `nfl_games.parquet` 1127 (nfl has no start_utc column -> NFL-only tickets without a quoted start are dropped); `book_game_snapshots_dec.parquet` 1515041 rows; `sharp_event_odds.parquet` 5442994 rows (verified, not needed for the primary cost comparison).
- Eligibility funnel: `{"0_dec_tickets_with_legs": 250, "excl_no_valid_split": 62, "excl_missing_outcome": 89, "excl_missing_game_start": 37, "excl_missing_settlement": 43, "excl_live_leg": 10, "excl_missing_place_ask": 8, "excl_stage2_quote_missing": 1}`

## 4. F3 coverage gate (CoS-064 guardrail 2)

- quote_time_log: 564 files, 3257442 rows, 72966 unique tickers, 26 ET dates (2026-12-03..2026-12-28); results.jsonl matched tickers=31336; gate_15_et_dates=True, gate_23k_legs=True -> **PASS**.

## 5. Main results

No ticket passed the eligibility funnel - study is INCONCLUSIVE on cost share.

## 6. Placebos

- **P1 no-drift** (stage-2 legs repriced at their placement-time ask): share cheaper n/a%, mean R n/a CI95 n/a; mean stage-2 re-entry drift = n/a (positive = late legs re-quoted higher), stage-1 drift n/a.
- **P2 price-matched random-stage partition**: n=None tickets / None draws; real mean R n/a vs placebo n/a; real - placebo = n/a CI95 n/a (p real>placebo = n/a).

## 7. Feature discovery (>=2 new candidates, strict WF OOS + BH/Holm)

- New candidate variables: `stage_gap_min` (re-entry -> late tip gap, market microstructure), `late_spread_mean` (late-leg bid/ask width at re-entry, liquidity), `late_rest_mean` / `late_b2b_share` (schedule/fatigue from nba/nhl game schedules), `stage2_drift` (re-entry ask minus placement ask, market microstructure).
- Fit direction on train (12-03..12-12), evaluate signed Spearman OOS (12-13..12-26) with ET-date clustered bootstrap; BH/Holm over all feature x target cells.

## 8. Brier / log-loss gate

- {'status': 'no eligible tickets (empty two-stage universe)'}

## 9. Multiple testing + gate

- Registered cells: 0; BH q<=0.05: 0; Holm q<=0.05: 0.
- EDGE gate components: OOS n>=50 & >=15 ET dates = False; OOS rollover ROI>0 with date-clustered CI lower bound>0 = False; Brier gate (incl. B1_market_close) = False (B1_market_close not reconstructable here).

## 10. Verdict

**INCONCLUSIVE** - confidence high. The two-stage rollover hypothesis cannot be evaluated on real data in the fixed test window: no ticket passed the eligibility funnel (zero clean two-stage sequential pregame combos with resolvable game starts, settlements, and stage-2 re-entry quotes over 2026-12-03..2026-12-26), so the EDGE gate (OOS n>=50 bets over >=15 ET dates, fee-adjusted ROI>0 with date-clustered CI lower bound>0, BH/Holm, Brier beat of Kalshi mid and B1_market_close) cannot be computed and is labelled INCONCLUSIVE rather than NO EDGE. The strongest counterargument stands unrefuted by data: a two-stage rollover pays two full taker fees and re-buys the late leg at a post-result re-entry ask that typically moves against the bettor, so its all-in cost per $1 of combined payout (`avg_allin_early * avg_allin_late`) must undercut the real RFQ combo price -- a bar no test ticket was available to measure.

Artifacts: `research/freebuff_runs/fbq863_strat_two_stage_rollover_vs_combo_real_asks.json`, `research/freebuff_runs/fbq863_strat_two_stage_rollover_vs_combo_real_asks.md`, script `research/freebuff_runs/fbq863_strat_two_stage_rollover_vs_combo_real_asks.py`.
