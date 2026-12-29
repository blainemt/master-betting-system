# Round 545 — Pre-registration (written before any outcome metric)

**Date:** 2026-12-26 PT (~6:00 PM PT)
**Work item:** Queue order step 5 — OPEN Scout hypothesis that can be scored on already-settled real-Kalshi legs this round. With CURRENT 9 and CURRENT 10 OPEN / WAITING (no unioned historical-tier ledger; no new eligible live-clock capture), P1–P6 BLOCKED/DONE (P1 locked, not picked), Nov 29 holdout at 0 qualifying held-out OOS, round 450 CBB sealed, and **no post-Dec-25 settled real-Kalshi data on disk** (`forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `chalk_capture/data/settled.jsonl` max date code `26DEC25`), this round scores **Scout #396** (2026-12-23, "Kalshi NBA ML vs the 1.5 spread rungs, 35–65c band: one-point margin band priced ~2.2c per side; execution costs 3.79c/3.75c") on already-settled real Kalshi NBA game-line quotes from `quote_time_log` (Dec 3–25, 2026 PT).

New sample id: **`nba_ml_vs_1p5_onepoint_band_qtl_dec3_25_exposed_2026`** (3 planned outcome looks; ledger checked before outcomes: existing 0, planned 3, remaining 3 for this sample and 0 prior rows for any Scout #396 / one-point-band sample in `LOOK_LEDGER.jsonl`).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–544).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; the daily reliability refresh already exists.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- Prospective post-Dec-23 shadow validation is NOT newly scoreable this round: no Dec 26 PT settlement exists on disk; Dec 25 was scored by rounds 532/534/539, Dec 24 by round 540.
- OPEN Scout #225 (CBB underdog cushion × prequote main-spread size) remains not scoreable (no authenticated prequote bookmaker main spread; same blocker as rounds 488/544).
- **Scout #396 is OPEN (lead, exploratory only)** in `research/scout/FINDINGS.md`: the scout checked a live snapshot (Dec 23), hourly candles and historical closes, **not** settled real-Kalshi outcomes. This round tests it on already-settled real-Kalshi legs for the first time. Scout #397/#398/#399/#400 remain untested leads (not picked this round; one focus only).
- `research/model_continuous/round_545/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Disclosure: no outcomes looked at before this preregistration

Metadata exploration printed only: ticker strings, `game_id`, `game_date_pt`, `series`, `line`, `side`, bid/ask/mid, `minutes_to_tip`, `pregame`, `ask_valid`, and settlement membership (game IDs with a completed final in `data/raw/nba_v2/updates/2026-12-26/*.json`). **No settlement score margin, one-point hit, exact-margin rate, ROI, or outcome-dependent statistic was computed or printed before this file was written.** Final scores are present in the settlement files used for the membership check; the registered looks and metrics below are fixed independently, but the round author had file access to outcomes. Treat this score as an **exposed real-Kalshi diagnostic, not held-out OOS**.

## Cohort definition (read-only; no live DB/API, no writes outside this round folder)

1. **Source quotes:** `research/model_continuous/quote_time_log/log/snap_*.parquet` (all snapshots on disk at preregistration: 538 files, first `20261203T0610Z`, last `20261227T0130Z`), rows with `sport == 'NBA'`, `series in {'KXNBAGAME','KXNBASPREAD'}`: `KXNBAGAME` moneyline tickers and only the `line == 1.5` rung of `KXNBASPREAD` ("wins by over 1.5 points").
2. **Qualifying quote rows:** `pregame == True`, `ask_valid == True`, finite numeric `bid`, `ask`, `mid`, `5 <= minutes_to_tip <= 240`.
3. **Game-snapshot selection:** a `(game_id, snapshot_ts_utc)` game-snapshot is eligible when it contains `side == 'yes'` rows for **both** teams' `KXNBAGAME` tickers and **both** teams' `line == 1.5` `KXNBASPREAD` tickers (4 distinct tickers). For each settled `game_id`, pick the eligible snapshot with the smallest `|minutes_to_tip − 30|`, ties broken by the **later** `snapshot_ts_utc`. No substitution of another market or line.
4. **Settlement:** completed finals from `data/raw/nba_v2/updates/2026-12-26/*.json` keyed by ESPN `game_id` (`status.type.completed == True`); team abbreviations mapped Kalshi→ESPN (`GSW→GS`, `NYK→NY`, `NOP→NO`, `SAS→SA`, `WAS→WSH`, `UTA→UTAH`). Outcome margin is the full final score including any overtime, matching Kalshi spread settlement.
5. **Cohort result from metadata check (no outcomes):** **109 settled games / 218 team-sides** across 17 PT dates (Dec 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 16, 17, 18, 21, 22, 23, 25, 2026). 8 further games with all 4 tickers (game IDs ending 401910187–401910194) are Dec 26–27 and unsettled, so they are excluded. No missing team-pair matches (0 bad pairs).
6. **One-point band (Scout #396 formula):** for team-side `T` in a game with moneyline mid `m_ML(T)` and "wins by over 1.5" rung mid `m_SP(T)` at the same chosen snapshot:
   `q_win1(T) = m_ML(T) − m_SP(T)` (= Kalshi-implied `P(T wins by exactly 1)`).
   The team-side's own moneyline mid defines its ML band. Metadata bands: **35–65c** = 115 team-sides / 58 games; **45–55c** = 49 team-sides / 25 games. One of 218 team-sides has `q_win1 < 0` (outside both bands; reported as a bound check, not dropped).
7. **Outcome:** `y_win1(T) = 1` if `team_score − opp_score == +1`, else `0`.
8. **Execution cost (fee-inclusive, predeclared):** buying the exact one-point outcome for team `T` = buy `T` ML YES at `ask_ML(T)` **and** buy the NO side of the "T wins by over 1.5" rung at `no_ask_SP(T) = 1 − yes_bid_SP(T)` (verified equal to the `side == 'no'` ask row to 1e-15). With the exact Kalshi taker fee `ceil(0.07 * a * (1 − a) * 100) / 100` per leg from `engine/shadow_fixes.py` (`kalshi_taker_fee_ceil`, unchanged, read-only):
   `total_cost = ask_ML + no_ask_SP + fee(ask_ML) + fee(no_ask_SP)`,
   payoff = `$2` if `y_win1 == 1` else `$1`, realized profit per $1-face position = `y_win1 − (total_cost − 1)`. Let `cost_fee = total_cost − 1`.
   Quoted (fee-free) execution cost `ask_ML − yes_bid_SP` is reported descriptively only.

## Registered looks (3; Holm; exposed; n = team-sides)

Registered under `nba_ml_vs_1p5_onepoint_band_qtl_dec3_25_exposed_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (round 545):

1. `onepoint_35_65_realized_minus_implied` — team-sides with ML mid in **[0.35, 0.65]**: mean of `(y_win1 − q_win1)`. Positive = Kalshi underprices the one-point-win band (scout direction); negative = overprices.
2. `onepoint_45_55_realized_minus_implied` — team-sides with ML mid in **[0.45, 0.55]**: mean of `(y_win1 − q_win1)` (the scout's claimed coin-flip band).
3. `onepoint_35_65_execution_profit_fee` — team-sides with ML mid in **[0.35, 0.65]**: mean realized profit `y_win1 − cost_fee` per $1-face two-leg position with exact ceil taker fees on both legs. Negative = buying the exact one-point outcome loses money at executable quotes + fees.

Inference: 2,000-draw **game-cluster** (`game_id`) percentile bootstrap 95% CI, seed 2026545; normal-approximation two-sided raw p from bootstrap SD; Holm step-down across the 3 looks. Team-sides within a game are clustered (at most one `y_win1 = 1` per game).

**Not registered (descriptive only):** count and list of `q_win1 < 0` bound violations; mean `q_win1` vs realized `y_win1` and exact-one counts by ML band (35–45, 45–55, 55–65) and full sample (218 team-sides); quoted fee-free cost vs fee-inclusive cost; `q2` ("loses by exactly 1") via the scout's complementary formula vs the opponent's ladder difference; implied vs realized loss-by-1 rates; per-date breakdown; moneyline bid/ask widths; game-level aggregate (games with |margin| = 1).

## Decision rule and counts

- **No promotion, no production change, no model edit regardless of sign.** No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status line, the look ledger, and the backlog append.
- Append one idea lead to `research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md` (append only) and mark Scout #396 tested in `research/model_continuous/IDEA_QUEUE.md`.
- **Expected counts:** `exposed_n = 218` canonical team-side one-point comparisons on **109 games** (436 quoted Kalshi market tickers, 17 PT dates); registered look n = 115 / 49 / 115 team-sides; `prospective_n = 0`; `held-out OOS = 0`; `clock snapshots = 0`; **0 promotions**.
- Files: `PREREG.md`, `score_round545.py`, `result.json`, `legs_onepoint.csv`, `verify_round545.py`, `verification.json`, `REPORT.md`.
