# Round 545 report — Scout #396 exposed real-Kalshi test: NBA moneyline vs the 1.5-point spread rung and the one-point margin band

**Date:** 2026-12-26 PT (~6:25 PM PT)
**Work item:** Queue order step 5 — OPEN Scout hypothesis that can be scored on already-settled real-Kalshi legs. With CURRENT 9 and CURRENT 10 OPEN / WAITING (no unioned historical-tier ledger; no new eligible live-clock capture), P1–P6 BLOCKED/DONE (P1 locked, not picked), Nov 29 holdout at 0 qualifying held-out OOS, round 450 CBB sealed, and **no post-Dec-25 settled real-Kalshi data on disk** (`forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `chalk_capture/data/settled.jsonl` max date code `26DEC25`), this round tested **Scout #396** (2026-12-23, exploratory live snapshot + historical closes): Kalshi's NBA one-point-margin band implied by `mid(team ML) − mid(team wins by over 1.5)` is flat at about 2.2c per side and is underpriced in the 45–55c moneyline band, while buying the exact one-point outcome costs ~3.8c at quotes.

**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — all 3 pre-registered looks are null or negative; the one-point band is not shown to be underpriced, and buying it loses after exact Kalshi fees; **0 promotions, 0 production changes**.

## Strongest counterargument to this round's result (lead)

This is an **exposed diagnostic on a small, non-random slice**, not held-out OOS and not a tradable-edge proof. The 109 games are only the `quote_time_log` NBA games (Dec 3–25, 2026 PT) where both teams had a moneyline quote **and** a 1.5-point spread rung in the **same** near-tip snapshot, and where the game is already settled on disk. Only **6 of 109 games (5.50%)** ended with a one-point margin, so the registered 45–55c look observed **0 realized one-point wins in 49 team-sides (25 games)** and the 35–65c look observed **1 in 115 (58 games)**. A game-cluster percentile bootstrap cannot represent event-rate uncertainty when events are 0 or 1: look 2's registered bootstrap CI `[−0.02870, −0.02510]` and p `7.72e-202` are **degenerate artifacts of zero realized events** and must not be read as significance. The exact Clopper–Pearson 95% CI for 0/49 is `[0, 0.0725]`, which contains the implied mean 0.0270, so these data are consistent with Kalshi pricing the band fairly and give **no evidence that Kalshi underprices it** (the point estimate runs the other way). Every outcome settled before PREREG was written and the author had file access to finals; only metadata counts were printed before PREREG. The 3 registered looks also share the same 115 (or 49) team-side rows, so they are not independent evidence. No served model probability is involved: this round tests Kalshi's own ladder arithmetic, not our model versus the ask.

## Queue and data checks

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–544).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; the daily reliability refresh already exists.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective post-Dec-23 shadow validation is NOT newly scoreable:** no Dec 26 PT settlement exists on disk (`results.jsonl` ends `26DEC25`; `chalk_capture` settled max date code `26DEC25`; 8 games with all 4 needed NBA tickers in `quote_time_log` are Dec 26–27 and unsettled). Dec 25 was scored by rounds 532/534/539; Dec 24 by round 540.
- **OPEN Scout #225** (CBB underdog cushion × prequote main-spread size) remains not scoreable: no authenticated prequote bookmaker main-spread source (same blocker as rounds 488/544).
- **Scout #396 is OPEN (exploratory only)** in `research/scout/FINDINGS.md`; it had **0 prior rows** in `LOOK_LEDGER.jsonl` under any one-point-band sample. This round is its first settled real-Kalshi test. Scout #397/#398/#399/#400 remain untested leads (not picked; one focus only).
- `research/model_continuous/round_545/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md), all numbers verified by [verify_round545.py](verify_round545.py): **71/71 checks PASS** ([verification.json](verification.json)). Inputs are read-only: `research/model_continuous/quote_time_log/log/snap_*.parquet` (538 snapshots scanned), completed finals in `data/raw/nba_v2/updates/2026-12-26/*.json` (186 completed games), and `engine/shadow_fixes.py` (`kalshi_taker_fee_ceil`, unchanged).

**Cohort.** For every NBA game in `quote_time_log` with a settled final, keep only `(game_id, snapshot_ts_utc)` game-snapshots that contain `side == 'yes'` rows for both teams' `KXNBAGAME` moneyline tickers and both teams' `KXNBASPREAD` **line == 1.5** rungs (4 tickers), with `pregame == True`, `ask_valid == True`, finite bid/ask/mid, and `5 <= minutes_to_tip <= 240`. Pick the snapshot closest to 30 minutes to tip (ties later snapshot). Result: **218 team-sides / 109 games / 17 PT dates** (Dec 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 16, 17, 18, 21, 22, 23, 25, 2026), quoting **436 distinct Kalshi tickers** (218 ML + 218 spread rungs). The 8 unsettled Dec 26–27 games were excluded; 865 settled game-snapshots were eligible before choosing one per game. All 109 game/team pairs matched the updates finals with 0 mismatches.

**Definitions.** For team-side `T`: `q_win1 = mid(ML T) − mid(SP T >1.5)` = Kalshi-implied `P(T wins by exactly 1)`; `y_win1 = 1` if `T score − opp score == +1` (final score including OT; `y_lose1 = 1` if margin = −1). Execution: buy `T` ML YES at `ask_ML` and buy NO on the `>1.5` rung at `no_ask_SP = 1 − yes_bid_SP` (equals the `side == 'no'` ask row to `1.1e-16`); exact ceil taker fee `ceil(0.07 * a * (1 − a) * 100)/100` per leg; fee-inclusive cost above the $1 base payoff `cost_fee = ask_ML + no_ask_SP + fee(ask_ML) + fee(no_ask_SP) − 1`; realized profit per $1-face position `= y_win1 − cost_fee`. Quoted fee-free cost `= ask_ML − yes_bid_SP`.

## Registered looks (3; exposed; 218 team-sides / 109 games)

| Look | n team-sides | games | Effect | 95% game-cluster CI | raw p | Holm p |
|---|---:|---:|---:|---|---:|---:|
| `onepoint_35_65_realized_minus_implied` (ML mid 0.35–0.65) | 115 | 58 | **−0.015000** | [−0.024569, +0.003308] | 0.0812 | 0.0812 |
| `onepoint_45_55_realized_minus_implied` (ML mid 0.45–0.55) | 49 | 25 | **−0.027041** | [−0.028700, −0.025104] *(degenerate; see below)* | 7.72e-202 *(artifact)* | 2.32e-201 *(artifact)* |
| `onepoint_35_65_execution_profit_fee` (profit/position, fees) | 115 | 58 | **−0.066348** | [−0.076121, −0.047786] | 1.49e-14 | 2.98e-14 |

- **Look 1 (35–65c):** realized one-point wins `1/115 = 0.87%` vs mean Kalshi-implied `2.370%`; exact Clopper–Pearson 95% CI for 1/115 is `[0.0002, 0.0475]`, which contains 2.370%. Difference −1.50 pp, CI crosses 0, Holm p 0.081 — null; point estimate is opposite the scout's "Kalshi underprices" direction.
- **Look 2 (45–55c):** realized `0/49` vs mean implied `2.704%`; exact Clopper–Pearson 95% CI `[0, 0.0725]` contains 2.704%. The registered bootstrap CI/p is an artifact of zero events (resampling games only moves quote dispersion, not the 0% event rate). Substantively **null**: this sample does not show Kalshi underprices the 45–55 band; the point estimate is lower than implied.
- **Look 3 (execution, 35–65c):** mean fee-inclusive cost above the $1 base `0.075043` (7.50c/position; quoted fee-free mean 3.50c) vs realized `1/115` and implied mean `2.370%`, so mean realized profit is **−6.63c per $1-face position**. Even the exact binomial upper 95% bound for 1/115 (`4.75%`) is below the mean fee-inclusive cost (`7.50%`), so the negative execution result is not an artifact of sparse events. Buying the exact one-point outcome at these Kalshi quotes is not profitable after fees.

## Descriptive breakdown (not registered looks)

| ML band | team-sides | games | mean implied q_win1 | realized win-by-1 | edge (realized − implied) | mean quoted cost | mean cost_fee | mean exec edge |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 218 | 109 | 2.147% | 6/218 = 2.752% | +0.606 pp | 3.29c | 7.19c | −4.44c |
| 35–45c | 33 | 33 | 2.197% | 0/33 = 0.00% | −2.197 pp | 3.30c | 7.30c | −7.30c |
| 45–55c | 49 | 25 | 2.704% | 0/49 = 0.00% | −2.704 pp | 3.88c | 7.88c | −7.88c |
| 55–65c | 34 | 34 | 2.088% | 1/34 = 2.94% | +0.853 pp | 3.21c | 7.21c | −4.26c |
| outside 35–65c | 103 | 52 | 1.898% | 5/103 = 4.85% | +2.956 pp | 3.06c | 6.84c | −1.98c |

- **Full-sample calibration:** realized one-point-win rate `6/218 = 2.752%` (exact 95% CI `[1.02%, 5.89%]`) vs mean implied `2.147%`; at game level, `6/109 = 5.50%` games had |margin| = 1 (exact 95% CI `[2.05%, 11.60%]`). Kalshi's ladder-difference q averaged 2.15c per side, matching the scout's ~2.2c claim, and is inside the realized-rate CI.
- **Lose-by-1 mirror (descriptive):** realized `6/218 = 2.752%`; mean implied via opponent ladder difference `2.147%`; via the scout's complementary formula `[1 − mid(opp >1.5)] − mid(ML T)` `2.096%`; mean absolute formula difference `0.234 pp`. Same conclusion as win-by-1.
- **Bound guard-rail:** `q_win1 < 0` in **1 of 218** team-sides (game `401937112`, MIL: `mid_ML 0.265`, `mid_SP 0.275`, `q_win1 = −0.010`, outside both bands); 0/218 cases of `ask < bid` in either market. No net-lock / bound-break signal.
- **By date:** 17 dates; realized one-point wins on Dec 6 (1), Dec 7 (1), Dec 10 (2), Dec 16 (1), Dec 21 (1) only; 12 dates had 0. No date-stable pattern.
- **Search-cost comparison:** quoted fee-free cost averaged 3.29c all (3.88c in 45–55c), close to the scout's 3.79c execution-cost observation; fee-inclusive cost is ~7.2–7.9c, roughly double the implied one-point probability.

## Verification and counts

- [verify_round545.py](verify_round545.py): **71/71 checks PASS** ([verification.json](verification.json)), covering cohort counts, ticker counts, all per-row identities (`q_win1`, `y_win1`, fees, `cost_fee`, no-ask identity), all 218 margins re-derived from updates, look recomputation/CI/p/Holm, 3 ledger rows with matching effects/CIs/n/round, descriptive counts, exact-CI containment, and no-promotion fields.
- **Exposed real-Kalshi comparisons:** 218 canonical team-side one-point comparisons on **109 games** (**436 quoted Kalshi market tickers**, 17 PT dates, Dec 3–25, 2026). Registered look n: 115 / 49 / 115.
- **Prospective legs:** 0. **Held-out OOS:** 0. **Clock snapshots:** 0. **Promotions:** 0. Production, engine, live gates and sizing untouched.

## What to do next

- Keep **Scout #396 as a guard-rail/shadow lead only**: do not treat Kalshi NBA ML vs 1.5-rung gaps as a Hidden Lock, and do not buy the one-point band at ask+bids after fees. Re-open only on a prospectively frozen post-Dec-26 setup with many more settled one-point games (e.g., a full-season 2026-27 `quote_time_log` cohort with ≥100 one-point games and pre-frozen quote-selection), or when a larger settled archive is available.
- Still untested leads from `research/scout/FINDINGS.md`: **#397** NBA teams after an overtime game (needs a larger real-Kalshi game-line sample or a full-season bookmaker-close walk-forward), **#398** NFL/NHL discrete-boundary exact masses (needs settled ladder outcomes; smaller n), **#399** NBA halftime 3PT luck (needs live halftime prices, not on disk), **#400** NCAAB KenPom experience (holdout starts Dec 27).
- Score the new NFL `alt_dist-v1` alt-rung model prospectively on the first settled Dec 26+ slice once `results.jsonl` / `chalk_capture` update; the biggest pending value lead remains scoring the frozen copula tables against actual Kalshi same-game/multi-leg combo or SGP asks on a prospectively frozen cohort.
- CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1–P6 remain BLOCKED/DONE.

## Confidence

- **High** in the arithmetic, cohort counts, fee modeling, exact-binomial CIs, ledger registration and verification (71/71 checks).
- **Moderate** in the general claim "Kalshi NBA one-point-band ladder differences are well calibrated and not underpriced" for Dec 3–25, 2026 `quote_time_log` games: this is an exposed, non-random 109-game slice with only 6 one-point games and 0/1 events in the registered bands, so it can rule out a large underpricing/execution edge but cannot finely bound a small one.
- **Low** in any general or tradable-edge claim: no served-model-vs-ask comparison, no held-out OOS, and no executable edge was shown; the only firmly negative result is buying the exact one-point band at these quotes after exact ceil fees.

VERDICT_SUMMARY: PARTIAL with Scout #396's first settled real-Kalshi test on 218 canonical team-sides / 109 games / 436 quoted tickers (Dec 3–25, 2026 PT; 17 dates) and 0 promotions — all 3 pre-registered looks are null or negative: 35–65c realized-minus-implied −0.015000 [−0.024569, +0.003308] (1/115 vs implied 2.370%, Holm p 0.081; exact binomial CI [0.0002, 0.0475] contains implied), 45–55c −0.027041 (0/49 vs implied 2.704%, exact binomial CI [0, 0.0725] contains implied; registered bootstrap p 7.72e-202 is a zero-event degeneracy artifact, not significance), execution profit −0.066348/position [−0.076121, −0.047786] at mean fee-inclusive cost 7.50c vs exact upper 95% realized bound 4.75% (negative after fees), overall realized one-point rate 6/218 = 2.752% [1.02%, 5.89%] vs implied 2.147%, 1/218 bound violation (MIL −0.010), 0/218 ask<bid, 71/71 verification checks PASS, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: exposed non-random 109-game slice with only 6 one-point games and 0–1 realized events in the registered bands, so bootstrap CIs there are degenerate and the data cannot rule out a small effect); confidence: high in arithmetic/counts/verification, moderate in the calibration claim for this slice, low in any general or tradable-edge claim.
