# Risk & Bankroll report

**Updated:** 2026-12-16T18:25:00-08:00 PT (addendum; cash <redacted> + open mark $44.3274 = true bankroll <redacted>; 11 open tickets, $45.9266 all-in). Earlier 6:10 PM PT: PT live re-pull (GET only; pull at 5:58:23 PM PT). Cash **<redacted>** + open mark **$41.9773** (portfolio_value) = true bankroll **<redacted>**. 10 open tickets, open exposure **$43.4278** all-in. Lifetime realized ≈ **−$2,876.99** on <redacted> net deposits. Unbet floor suspended (order 17: no unbet floor).
**Scope:** Analysis only. No bets placed, no orders cancelled, no money moved, no external messages sent.

This report uses the live Kalshi `/portfolio/*` endpoints **and** `/historical/*` as the source of truth. `data/real_kalshi_combos.jsonl` is a cross-check only.

---
## 0-dec16late. Addendum — Wednesday, December 16, 2026, 6:25 PM PT (live GET at 6:22:24 PM PT)

**New ticket after the 6:10 PM check.** Bet Placer filled **D16_MIX85_500** at 6:20 PM PT (ticker QK4NOQG7Q, 34 legs, $2.4988 all-in, 24.48 contracts, **9.8x** against a 500x target, 72.9% of the posted quote). Verified on /portfolio/fills (fill 02:20:13Z) and positions.

| Item | 6:10 PM check | Now (6:22 PM PT pull) |
|---|---|---|
| Cash | <redacted> | **<redacted>** |
| Open mark (portfolio_value) | $41.9773 | **$44.3274** |
| **True bankroll** | <redacted> | **<redacted>** |
| Open tickets / open exposure (all-in) | 10 / $43.4278 | **11 / $45.9266** |
| Live fills / settlements | 428 / 378 | 429 / 378 (no new settlements) |

Cash check: <redacted> − <redacted> = <redacted>, matches. Dec 16 staked so far **$55.5909** all-in across 13 tickets; $9.6643 already lost. Lifetime realized is unchanged at ≈ −$2,876.99 (the new stake moved from cash into open exposure); window realized stays <redacted>.

**Checklist for D16_MIX85_500:**
- **Model EV at fill: 0.141** (p_cal joint 0.01442 × 24.48 / $2.4988; logged raw_ev 0.141, ev_gate_pass false, ladder_override true). Big ticket (500x target) → **gate violation, forced attempt**.
- **Unmodeled legs:** 2 NCAAB legs carry `UNCALIBRATED_NCAAB_OVERRIDE` (Oregon −43.5 NO p_cal 0.8898; Southern U. NO 0.9813); approval lists UNCALIBRATED_NCAAB_OVERRIDE and UNMODELED_BY_BLAINE_REQUEST → **gate violation**.
- Expected misses 3.97 (not a safe ticket). Injury status recorded on every leg. All legs are Dec 16 games placed before tip (LAL-MIN 6:30 PM). Stake $2.50 ≥ $1. Unbet floor not in force (order 17).
- Advisories: **23 legs in LAL-MIN** (unpriceable joint) and 9 in SJVGK; the gate text says "all legs ask>=0.90" but 5 legs have asks of 0.86–0.89; 29 of 34 legs are model_below_ask. Its receipt cites t2322u/t2323u ("Do your best for a 500x and 1000x" / "Put $5 on both"), the same instructions used for D16_NBANCAAB_1000; approval id t2326u.

**cluster_overlap Dec 16 (re-run 6:23 PM PT):** 18 rows = 13 tickets, printed stake $52.31; leg-level effective_n_bets 9; game-level effective bets **1**. D16_MIX85_500 joins the NBA90_LATE + NBANCAAB_1000 cluster (3 rows, $11.75, policy EV $0.88). Kill exposure: MIL-HOU 17/18 rows ($49.96, 96%), LAL-MIN 16/18 ($47.62, 91%). Policy EV $14.94 on $52.31 (29%), excluding D16_NOSTLBLK and U16_VIVKZAHDM (uncalibrated).

**Scale-up tracker:** the live re-run hung, so it was run offline on the 6:11 PM pull: tier 0, 39/60 graded, 3/5 hits, flags none. The new ticket is open and ungraded, so no tier change.

---
## 0-dec16eve. Update — Wednesday, December 16, 2026, 6:10 PM PT (live GET at 5:58:23 PM PT)

**Summary.** Cash **<redacted>** + open mark **$41.9773** (portfolio_value) = true bankroll **<redacted>**. Ten tickets are open, **$43.4278 all-in** (cost $40.6705 + fees $2.7573); resting orders 0. Since the 12:08 PM PT check, 17 fills landed on 12 combo tickets (3:02–5:38 PM PT), $53.0921 all-in. Two of them settled NO at 5:45 PM PT: **D16_NO3PT500 (−$4.8552)** and **D16_NO3PT1000 (−$4.8091)**, together **−$9.6643**. One fill, **VIVKZAHDM at 5:38:34 PM PT** (45 legs, $3.9891 all-in, 540.54 contracts, 135.5x), had no jsonl row and no receipt at the 5:58 PM PT pull, and who placed it is not recorded. Results & Grading added it at 6:10 PM PT as `U16_VIVKZAHDM`, without legs. **Real findings this run:** (1) model EV at fill under 1.0 on 7 of the 9 big Dec 16 tickets, plus R2 (a safe-type ticket) with expected misses 1.78; (2) unmodeled legs on D16_NOSTLBLK (70/70) and on the untracked VIVKZAHDM (no model_p at all), and 15 uncalibrated NCAAB legs on D16_NBANCAAB_1000; (3) a new loss: both settled tickets died on the same leg, **Kelly Oubre Jr. NO 4+ threes** (final 7), a leg our calibrated model priced at 0.8095 against a 0.91 ask; (4) at the 5:58 PM PT pull the jsonl was missing the VIVKZAHDM fill ($3.99) and the two settlement rows; Results & Grading added all three at 6:10 PM PT, and the jsonl now matches the API. No tier change: tier 0, no flags.

### Bankroll (live GET 2026-12-16 5:58:23 PM PT)
| Item | Value |
|---|---|
| Cash, /portfolio/balance | **<redacted>** (exchange index 0 <redacted> + index 1 <redacted>) |
| Open mark, portfolio_value | **$41.9773** |
| **True bankroll (cash + open mark)** | **<redacted>** |
| Open positions / resting orders | 10 / 0 |
| **Open exposure (all-in cost of open tickets)** | **$43.4278** |
| Live fills / settlements | 428 / 378 (noon: 411 / 376) |
| Deposits / withdrawals | 259 / 15, unchanged; no deposit or withdrawal since Dec 15 8:12 PM PT |

Cash check: <redacted> (noon) − <redacted> placed today = <redacted>. Matches the API to the cent.

### Dec 16 tickets (verified on /portfolio/fills, /portfolio/positions, /portfolio/settlements)
Top-ups on the same combo ticker are folded into their ticket. All-in = cost + fees from the API.
| Ticket (ticker suffix) | Fills (PT) | Legs | All-in | Contracts = payout | All-in mult | Status |
|---|---|---|---|---|---|---|
| D16_250 (RAUNHQKRO) + top-up 3:35 PM | 3:02, 3:35 PM | 67 | $4.9221 | 1,165.86 | 236.9x | open; 2 legs voided (scalar) |
| D16_500 (CHZWFC6TW) + top-up 3:34 PM | 3:04, 3:34 PM | 61 | $4.8889 | 2,152.00 | 440.2x | open; 1 leg voided |
| R1 (TVGCHYMOC) | 3:12 PM | 20 | $2.4977 | 32.13 | 12.9x | open; 1 leg voided |
| D16_NOALT500 (CPK7Q7Z35) + top-up | 3:39, 3:46 PM | 42 | $4.9797 | 1,726.18 | 346.6x | open |
| D16_NO3PT500 (UDAX5DCR4) + top-up | 3:40, 3:46 PM | 56 | $4.8552 | 1,538.82 | 316.9x | **settled NO 5:45 PM, −$4.8552** |
| D16_NO3PT1000 (MJJN6UHG5) + top-up | 3:42, 3:47 PM | 66 | $4.8091 | 2,525.24 | 525.1x | **settled NO 5:45 PM, −$4.8091** |
| D16_NOSTLBLK (ATBQY3EJG) | 3:48 PM | 70 | $4.8399 | 2,380.95 | 491.9x | open |
| D16_NOALT1000 (W27D4UVZL) | 3:55 PM | 68 | $4.8145 | 2,500.00 | 519.3x | open; 1 leg voided |
| R2 (VLX4FP3PG) | 3:56 PM | 19 | $2.4973 | 21.18 | 8.5x | open |
| D16_NBA90_LATE (7HQ5CEAXG) | 5:17 PM | 33 | $4.9992 | 31.25 | 6.25x | open |
| D16_NBANCAAB_1000 (474DV2QTE) | 5:27 PM | 60 | $4.9994 | 359.71 | 72.0x | open |
| **VIVKZAHDM (untracked at placement)** | 5:38 PM | 45 | $3.9891 | 540.54 | 135.5x | open |
| **Total** | 17 fills | | **$53.0921** | | | 2 settled (−$9.6643), 10 open ($43.4278) |

The voided legs are scalar settlements "Sleeper OUT in Q2 or later": Payton Pritchard 25+ points NO (R1, D16_250, D16_NOALT1000), Paul George 2+ rebounds YES (D16_250), De'Anthony Melton 20+ points NO (D16_500). They are voids, not misses. The execution audit's 14 fills leave out the two 3:34/3:35 PM top-ups ($4.9334) and the 5:38 PM VIVKZAHDM fill ($3.9891).

### Window and lifetime P&L
- **Window (live tier):** 378 closed tickets, $911.61 all-in, realized **−$659.2551** (noon −$649.5998; change −$9.6643 from the two Dec 16 losses, plus +$0.0090 from the correction below).
- **Correction to earlier window figures (+$0.0090):** the Oct 29 A2 ticket QOQU5M375 settled scalar with API revenue_dollars **$4.4190**, so its P&L is +$3.0306. The jsonl recorded revenue 4.41 and P&L +$3.0216, and earlier reports followed the jsonl. The API wins.
- **Historical tier:** 493 events, unchanged. Realized −$2,030.10, fees $187.60, all-in **−$2,217.71**. Cutoff unchanged (Oct 17 00:00Z). No overlap with live-tier events.
- **Lifetime realized (live + historical):** union **−$2,876.96**. Cash identity: <redacted> + <redacted> open all-in − <redacted> net deposits = **<redacted>**, within 3¢. Report **≈ −$2,876.99** on **<redacted>** net deposits (<redacted> deposits − <redacted> deposit fees − <redacted> applied withdrawals). Mark-to-market (cash + mark − net deposits) is −$2,878.44.
- Lifetime, about 97.7% of net deposits has been lost. Ruin and sizing use this lifetime figure.
- **jsonl vs API:** at 5:58 PM PT the jsonl had 16 Dec 16 rows summing to $49.1030 all-in, against $53.0921 on the API. The $3.9891 gap was VIVKZAHDM. At 6:10 PM PT Results & Grading added `U16_VIVKZAHDM` ($3.9891) and settlement rows for D16_NO3PT500 (−$4.8552) and D16_NO3PT1000 (−$4.8091). The jsonl now matches the API for Dec 16 stakes and P&L. For older tickets, the jsonl realized sum equals the API once the 77 `missed_legs_final_regrade` rows are not double counted, except QOQU5M375 (+$0.0090, above).

### P&L by ticket type (live tier, settled tickets; leg counts recovered for every ticket)
| Type | Tickets | Profitable | All-in | Realized | Change since noon |
|---|---|---|---|---|---|
| Small safe stacks (≤20 legs and ≤12x, or safe build) | 28 | 4 | $54.31 | **−$15.12** | none |
| 40+ leg alt parlays | 83 | 0 | $177.08 | **−$177.08** | +2 tickets, −$9.66 (D16_NO3PT500, D16_NO3PT1000) |
| Singles (NFL rec-yds NO) | 6 | 1 | $1.01 | **−$0.01** | none |
| Other parlays (under 40 legs, not safe) | 261 | 10 | $679.21 | **−$467.05** | none |
| Under 8x | 33 | 7 | $45.83 | **+$7.08** | none |
| 8x+ | 345 | 8 | $865.78 | **−$666.33** | +2, −$9.66 |
| 8x–60x / 60x+ | 75 / 270 | 3 / 5 | $188.95 / $676.83 | −$109.91 / −$556.42 | 60x+ −$9.66 |

The noon table split "other parlays" into 164 with known leg counts and 119 older tickets with unknown leg counts. Leg counts can now be recovered for all of them, so here they are merged, and older 40+ leg tickets move into the 40+ row (59 → 81 before today). By stake, the picture is the same: every type except the under-8x band has lost money. The 10 open tickets ($43.43) are not in this table: seven are 40+ leg parlays (including VIVKZAHDM), R1/R2 are 19–20 legs, and D16_NBA90_LATE is 33 legs at 6.25x.

### Hit rates vs predicted, and calibration (leg-p product over all graded tickets with a complete model_p)
`recompute_legp_calibration.py` still cannot run as intended: its scratch caches are gone, and this run it hung on public market fetches and was stopped. As at 12:25 AM PT, I extended `calibration_all_graded_dec16.json` with the same construction (product of leg model_p, win = ticket result, exact Poisson-binomial tails). Output: `research/risk/calibration_all_graded_dec16_6pm.json`. The two settled Dec 16 tickets have model_p on every leg and no void legs.

| Set | n | Wins | Model p-product expected | Fill-implied expected | P |
|---|---|---|---|---|---|
| **All graded tickets with leg-p product** | **156** | **4** | **8.72** | 8.57 | **P(≤4) = 0.021** (fill-implied P = 0.032) |
| Added today (D16_NO3PT500, D16_NO3PT1000) | 2 | 0 | 0.0023 | 0.0048 | P(0) = 0.998 |
| Small safe stacks | 15 | 2 | 6.35 | 5.96 | **P(≤2) = 0.0075** |
| 40+ leg alt parlays | 39 | 0 | 0.27 | 0.17 | P(0) = 0.76 |
| Other parlays | 89 | 2 | 2.07 | 2.40 | P(≤2) = 0.66 |
| Leg count unknown | 13 | 0 | 0.03 | 0.04 | P(0) = 0.97 |
| Model product ≤ 0.01 | 77 | 2 | 0.22 | 1.04 | P(≥2) = 0.020 |
| > 0.3 | 9 | 1 | 5.60 | 4.61 | **P(≤1) = 0.0018** |

Hit rate: 4 of 156 = 2.6% vs 5.6% predicted by the model product. Today's two losses were expected (0.0023 predicted wins), so they do not change the calibration verdict. It is still driven by the safe stacks and the >0.3 bucket. Still excluded for incomplete model_p: the same 33 tickets as at noon (Dec 11 fallback legs, Dec 14–15 untracked fills, and others). D16_NOSTLBLK and VIVKZAHDM will also be excluded unless model_p is recorded. **Historical-tier labels** are unchanged: manual 6, bot 0, unlabeled 478 (+9 not in the file). No historical-tier event is used for calibration.

Caveat: tickets on the same slate share legs and games, so these independence P-values overstate significance.

Leg level since Dec 9 (tracker): 685 graded legs / 54 games, hit 0.8876 vs mean ask 0.8901, ratio 0.997 (90% LCB 0.980).

### Same-game risk
`same_game_D_build5.py` still cannot recompute because its legs cache is missing. The stored result stands: build5-limits D = 1.3042, CI 1.11–1.52. The CI upper bound is not below 1.5165, so **D = 1.52 stays** for ruin math.

Open book: 10 tickets, $43.4278 all-in, all on the Dec 16 slate, which is **one game-level bet**. Cash at risk per game (open tickets): MIL-HOU **$43.43 (all 10 open tickets, 100%)**, LAL-MIN $38.43 (8), UTA-CHI / WAS-BOS / DAL-BKN / CLE-ORL $29.44 each (7), GSW-IND / PHX-DET / MIA-MEM / LAC-CHA $26.94 each (6).

Day P&L simulation for the whole Dec 16 slate (12 tickets, $53.09 staked, including the −$9.66 already lost). Gaussian copula within each game, legs already graded held at their result, voids counted as not missed. Leg p = p_cal where logged, otherwise the side ask (D16_NOSTLBLK asks; VIVKZAHDM placement asks where logged, otherwise current asks). 200,000 sims, output `research/risk/day_sim_dec16_6pm.json`.
| Same-game correlation | Expected day P&L | **5th-percentile day P&L** | Median | P(all 12 lose) | P(day profit) |
|---|---|---|---|---|---|
| ρ 0.095 (≈ D 1.52) | −$16.01 | **−$53.09** | −$53.09 | 69% | 4.9% |
| independent legs | −$28.24 | **−$53.09** | −$53.09 | 72% | 3.4% |
The 5th percentile is the full −$53.09 either way, because on most paths every ticket loses. Most of the upside sits in R1 (about 13% to win, pays $32.13) and R2 (about 16%, pays $21.18).

### Daily exposure readout (cluster_overlap.py <date> 0.5)
**Loader fix (needed this run).** At 6:10 PM PT Results & Grading added the untracked 5:38 PM fill to the jsonl as an `accept_fill_reconstructed` row, tag `U16_VIVKZAHDM`, **with no legs** and no receipt. Supplement 2 dropped it, so Dec 16 printed 16 rows. cluster_overlap.py now falls back to the public combo market's leg list (unauthenticated GET /markets/{ticker}) when a reconstructed row has neither a receipt nor inline legs. It also reads the row's `allin` when `stake_allin` is missing; before, that row would have counted as $0. After the fix Dec 16 = **17 rows = 12 tickets**, matching the jsonl and the API. Earlier dates (Dec 2, 8, 10, 11, 14, 15) give the same tickets, stakes and clusters; only the order of equal-stake ties in the per-game list differs. overlap.py was not touched. No other slate had activity since noon.

| Slate | Tickets (jsonl rows) | Stake printed | Leg-level effective_n_bets | Game-level effective bets | Per-game kill exposure (top) | Policy EV | Shared cores |
|---|---|---|---|---|---|---|---|
| Dec 16 | 17 rows = 12 tickets | $49.96 (cost excl. fees for the 16 logged rows, $45.97, + $3.99 all-in for U16_VIVKZAHDM; API all-in for the day is $53.09) | 9 | **1** | MIL-HOU 17/17 rows ($49.96, 100%); LAL-MIN 15/17 ($45.27, 91%); UTA-CHI, WAS-BOS, CLE-ORL, DAL-BKN 14/17 ($36.58, 73%); MIA-MEM, PHX-DET, LAC-CHA, GSW-IND 13/17 ($34.23, 69%) | calibrated $14.59 on the printed $49.96 = 29%, policy P&L −$35.38; excludes D16_NOSTLBLK and U16_VIVKZAHDM (uncalibrated, EV unknown, $8.51) | 56-leg core on the 4 NO3PT rows ($9.03); 10-leg core on 6 NO-alt/NO3PT rows ($13.69); 12-leg core on D16_NBA90_LATE + D16_NBANCAAB_1000 + U16_VIVKZAHDM ($13.38); 15-leg core on D16_250 rows + D16_NOALT1000 ($9.10) |

The per-game counts are jsonl rows, and top-ups are separate rows, so 17 rows are 12 tickets. By ticket, MIL-HOU is on all 12.

### Checklist review (section 9 gates; unbet floor suspended by order 17, not flagged)
Model EV at fill = product of leg p_cal (family_table_shrink) × contracts / all-in, at the ticket's combined API all-in. Raw model_p EV is shown next to it. "Big" = the ladder and high-multiple tickets.
| Ticket | Legs | All-in | Model EV at fill (p_cal) | Raw model_p EV | Exp. misses (p_cal) | Gate result |
|---|---|---|---|---|---|---|
| D16_250 (+top-up) | 67 | $4.9221 | **0.719** | 1.08 | 5.55 | **EV < 1.0 → forced attempt** (logged ladder_override at 0.834 on the first fill) |
| D16_500 (+top-up) | 61 | $4.8889 | **0.140** | 0.219 | 7.53 | **EV < 1.0 → forced attempt** (logged 0.156) |
| R1 | 20 | $2.4977 | 1.470 | 1.888 | 2.05 | passes EV; not a safe ticket (12.9x) |
| D16_NOALT500 (+top-up) | 42 | $4.9797 | **0.414** | 1.279 | 6.20 | **EV < 1.0 → forced attempt** |
| D16_NO3PT500 (+top-up) | 56 | $4.8552 | **0.016** | 0.535 | 9.07 | **EV < 1.0 → forced attempt**; lost |
| D16_NO3PT1000 (+top-up) | 66 | $4.8091 | **0.005** | 0.317 | 10.59 | **EV < 1.0 → forced attempt**; lost |
| D16_NOSTLBLK | 70 | $4.8399 | unknown | unknown | unknown | **70/70 legs unmodeled** (override UNMODELED_BY_BLAINE_REQUEST); EV cannot be checked |
| D16_NOALT1000 | 68 | $4.8145 | **0.154** | 0.355 | 7.64 | **EV < 1.0 → forced attempt** |
| R2 | 19 | $2.4973 | 1.305 | 1.682 | **1.78** | EV passes; **safe-type ticket (19 legs, 8.5x) with expected misses ≥ 1** |
| D16_NBA90_LATE | 33 | $4.9992 | **0.076** | 0.195 | 4.12 | EV < 1.0 (6.25x, Blaine-approved build [t2313u]); forced attempt |
| D16_NBANCAAB_1000 | 60 | $4.9994 | **0.031** | 0.105 | 7.16 | **EV < 1.0 → forced attempt**; 15 NCAAB legs uncalibrated (UNCALIBRATED_NCAAB_OVERRIDE); 3 legs p_cal < 0.80 |
| VIVKZAHDM | 45 | $3.9891 | unknown | unknown | unknown | **no receipt, no model_p (reconstructed row has no legs) → unverifiable; treat as unmodeled until recorded** |

Other gates:
- **Injury check:** recorded for every logged ticket. Legs carry official/ESPN/forecast status, and Pre-Flight ran with 0 DROP on each staged ticket. The top-up rows say "ESPN injuries API at RFQ and at accept; no hits". Nothing is recorded for VIVKZAHDM. Three legs were later voided as "Sleeper OUT in Q2 or later" (Pritchard, Paul George, Melton). The ledger notes Melton was Day-To-Day on ESPN at 3:45 PM PT, after D16_500 was placed at 3:04 PM PT. Those voids did not cost money.
- **Same-day:** every leg is a Dec 16 game, and every ticket was placed before its legs' tips.
- **$1 minimum:** every ticket is $2.50–$5.00 all-in, so all pass. Order 17 also says "$1 tickets until the model is dialed in". The $2.50 and $5 stakes cite Blaine's Dec 16 messages (t2289u, 3:42 PM PT, "~$5 total" on slips over 300x; t2323u "Put $5 on both"). Memory Keeper flagged the $2.50 stakes. This is noted, not counted as a gate failure.
- **Unbet floor:** not in force (order 17).

**Advisories (exposure, not failures):**
- More than 8 legs in one game (unpriceable joint): D16_NOSTLBLK 16 in MIA-MEM; D16_NOALT1000 10 in DAL-BKN; D16_NBA90_LATE 18 in LAL-MIN and 15 in MIL-HOU; D16_NBANCAAB_1000 13 in LAL-MIN and 12 in MIL-HOU; VIVKZAHDM 23 in MIL-HOU and 13 in LAL-MIN.
- More than 6 legs in one game: D16_NO3PT500 7 in NYK-NOP; D16_NO3PT1000 7 each in UTA-CHI and NYK-NOP; D16_NOSTLBLK 8 in UTA-CHI, 7 in NYK-NOP, 7 in DAL-BKN; D16_NOALT1000 8 in CLE-ORL, 7 in MIA-MEM, 7 in MIL-HOU; D16_NBANCAAB_1000 8 in NYI-COL.
- Waived-quote fills under 40% of posted: none. The lowest was the D16_NO3PT1000 top-up at 51.6%. The posted quotes for the 3:34/3:35 PM top-ups and VIVKZAHDM were not recorded.
- Legs under Blaine's 80% calibrated floor: D16_NBANCAAB_1000 has 3 (Over 168.5 NO 0.675, Over 158.5 NO 0.681, Texas St. −25.5 NO 0.731, all uncalibrated NCAAB).
- Model below ask: on the NO3PT tickets, p_cal is below the side ask on 55 of 56 and 65 of 66 legs.

### Loss analysis (missed legs, why, and the fix)
- **D16_NO3PT500 (56 legs, 317x, −$4.8552) and D16_NO3PT1000 (66 legs, 525x, −$4.8091).** Both settled NO at 5:45 PM PT. Each missed exactly one leg so far: **Kelly Oubre Jr. (IND, GSW-IND) NO 4+ threes, line 3.5, final 7**. No other leg of either ticket had finalized as a miss, and neither ticket had a void. So this one leg ended both tickets, $9.66 together.
  - Why it missed: the leg was priced NO at ask 0.91, but our own numbers were lower. model_p was 0.8621 and calibrated p_cal was **0.8095**, and the leg was flagged `model_below_ask: true`. It was among the six weakest legs on both tickets. Oubre made 7 threes, well past 4. Both tickets were NBA threes-NO builds whose model EV at fill was 0.016 and 0.005, and each was topped up by another $2.43–$2.50 at 3:46–3:47 PM.
  - What would have avoided it: (1) drop any leg with `model_below_ask` true, or require p_cal ≥ side ask. That removes this leg, since 0.8095 < 0.91. (2) Enforce the EV-at-fill ≥ 1.0 gate. Neither ticket was close to passing, and the top-ups doubled the loss on the same legs. (3) For threes-NO legs, move one rung higher (NO 5+ instead of 4+) when the player's recent threes rate sits near the line. At 7 made, a 5+ NO leg would also have missed, so the rung swap alone would not have saved these tickets. The model-below-ask screen and the EV gate would have.

### Staking
No measured edge, so full Kelly is $0 and fractional Kelly is $0. The $1 minimum binds. SIZING_AND_SCALEUP.md recommends about 10% of bankroll per round in whole $1 tickets, at least 1. At a $67.02 true bankroll that is about $6.70, so **up to 6 whole $1 tickets per round**. With only $25.04 cash and the whole slate acting as one game-level bet, fewer. Today $53.09 went on, about 68% of the $78.13 starting bankroll and about 5–10× that round budget, mostly in tickets with model EV far below 1. Keep $1 per ticket until Tier 1, apart from stakes Blaine sets himself.

### Scale-up tracker (live GET 2026-12-16 6:03 PM PT, since Dec 9)
49 placed, 39 graded, 10 open. Graded all-in $58.76, revenue $68.32, P&L **+$9.56**. Hits 3 vs 1.48 expected at break-even; rho 2.03, 90% LCB 0.81, 95% LCB 0.61.
- **Tier 1 not met:** 39/60 tickets, 3/5 hits, rho LCB 0.81 < 1.00, legs 685/600 (met), **games 54/50 (newly met)**, leg ratio LCB 0.980 < 1.010.
- **Tier 2 not met:** only P&L > $0 passes.
- **De-scale / stop:** flags none. Drawdown $9.66 from the +$19.22 peak, 12.6% of the peak-bankroll proxy, below the 35% line. Current tier 0.
- Compared with the noon tracker file: **no tier newly met, and no de-scale or stop newly tripped.** The only change is the games count reaching 50. No messages sent.

---

## 0-dec16noon. Update — Wednesday, December 16, 2026, 12:08 PM PT (live GET at 12:04:45 PM PT)

**No change since the 6:06 AM PT check, and no new real finding.** Cash **<redacted>** + open mark **$0.00** = true bankroll **<redacted>**. Open positions 0, resting orders 0, open exposure **$0**. Live fills 411 and settlements 376 are unchanged. Deposits (259) and withdrawals (15) are unchanged. `data/real_kalshi_combos.jsonl` was last written Dec 15 11:49 PM PT and has no Dec 16 ticket (its rows that mention Dec 16 are Dec 15 settlement, close and leg-grade rows). Latest live fill is still the Dec 15 cash-out of EF3OT736F at 10:41 PM PT; latest settlement is still W2OOXWOEE at 11:17 PM PT Dec 15. No ticket has been placed on Dec 16, so no Dec 16 floor-test grid ticket is on the API yet.

### Bankroll and P&L (unchanged)
| Item | Value |
|---|---|
| Cash, /portfolio/balance | **<redacted>** (exchange index 0 <redacted> + index 1 <redacted>) |
| Open mark, portfolio_value | **$0.00** |
| **True bankroll** | **<redacted>** |
| Open exposure | **$0.00** |
| Window (live tier) realized | **−$649.60** on 376 tickets |
| Lifetime realized (cash − net deposits) | **≈ −$2,867.33** on **<redacted>** net deposits (<redacted> deposits − <redacted> deposit fees − <redacted> applied withdrawals; 1 failed <redacted> withdrawal excluded) |

Compared with the committed raw files, the historical tier now lists 554 fills (was 550). The 4 extra fills are the Oct 16 fills already noted at 6:06 AM PT; all 4 are still in the live fills, and historical event positions stay at 493. No double count and no P&L change. Ticket-type verdicts are unchanged: every type except the under-8x band has lost money so far; 40+ leg alt parlays are 0 wins on 59 live-tier tickets (−$100.12); small safe stacks −$15.13 on 28; under-8x +$7.07 on 33; 8x+ −$656.67 on 343. The jsonl-vs-API cross-check stands as in the 12:25 AM PT section (match to the cent once the 77 `missed_legs_final_regrade` rows are not double counted).

### Calibration, same-game, exposure
No newly graded ticket, so the leg-p calibration stands: 4 wins vs 8.71 predicted on 154 graded tickets with a complete model_p, P(≤4) = 0.021; safe stacks 2 vs 6.35 on 15, P = 0.0075. The model's p-product is still running ahead of outcomes, driven by the safe stacks. Same-game D stays **1.52**: the build5 CI upper bound is 1.52, not below 1.5165, and the build5 legs cache is still missing, so the stored result stands. Nothing is open, so 5th-percentile day P&L is $0 and per-game cash is <redacted>.

`cluster_overlap.py 2026-12-16 0.5`: 0 tickets. `cluster_overlap.py 2026-12-15 0.5`: 5 tickets, $9.82, leg-level effective_n_bets 4, game-level effective bets 1; DEN-POR on 5/5 tickets ($9.82). All settled. The loader still picks up the Dec 15 reconstructed rows.

### Checklist, staking, scale-up
No new tickets, so no new gate check. The Dec 12 gate violations (D12_1000 EV at fill 0.469; D12_750 all-in $0.9831 under the $1 minimum) and the Dec 14–15 unverifiable fills with no receipt or model_p remain as recorded in the 12:25 AM PT section. Unbet floor is not in force (order 17).

Staking: no measured edge, so fractional Kelly is $0 and the $1 minimum binds. About 10% of $78.13 is $7.81, so up to 7 whole $1 tickets per round, fewer when a slate's tickets are one game-level bet. Keep $1 per ticket until Tier 1.

Scale-up tracker (live GET 12:05 PM PT, since Dec 9): 37 placed, 37 graded, 0 open, P&L +$19.22, hits 3 vs 1.47 expected, rho 90% LCB 0.81. Tier 1 not met (37/60 tickets, 3/5 hits, rho LCB 0.81, legs 673/600 met, games 48/50, leg ratio LCB 0.980 < 1.011). Tier 2 not met. Flags: none. Current tier 0. **No tier newly met, no de-scale or stop newly tripped.**

---
## 0-dec16am. Update — Wednesday, December 16, 2026, 6:06 AM PT (live GET at 6:04:24 AM PT)

**No change since the 12:25 AM PT check, and no new real finding.** Cash **<redacted>** + open mark **$0.00** = true bankroll **<redacted>**. Open positions 0, resting orders 0, open exposure **$0**. Live fills 411 and settlements 376 are identical to the 12:04 AM PT pull. Deposits (259) and withdrawals (15) are identical. `data/real_kalshi_combos.jsonl` was last written Dec 15 11:49 PM PT and has no Dec 16 ticket. Latest live fill is the Dec 15 cash-out of EF3OT736F at 10:41 PM PT; latest settlement is W2OOXWOEE at 11:17 PM PT Dec 15. No ticket has been placed on Dec 16.

### Bankroll and P&L (unchanged)
| Item | Value |
|---|---|
| Cash, /portfolio/balance | **<redacted>** |
| Open mark, portfolio_value | **$0.00** |
| **True bankroll** | **<redacted>** |
| Open exposure | **$0.00** |
| Window (live tier) realized | **−$649.60** on 376 tickets |
| Lifetime realized (cash − net deposits) | **≈ −$2,867.33** on **<redacted>** net deposits (<redacted> deposits − <redacted> deposit fees − <redacted> applied withdrawals) |

The historical cutoff moved forward one day (market/trades Oct 16 → Oct 17 00:00Z; orders Dec 1 → Dec 2 00:00Z). Four Oct 16 fills and three Dec 1 orders now also appear in the historical tier; those four fills are still in the live fills, and historical event positions are unchanged at 493. No double count and no P&L change. Window and lifetime figures stand as in the 12:25 AM PT section below. Ticket-type verdicts are unchanged: every type except the under-8x band has lost money; 40+ leg alt parlays are 0 wins on 59 live-tier tickets (−$100.12); under-8x is +$7.07 on 33 tickets.

### Calibration, same-game, exposure
No newly graded ticket, so the leg-p calibration stands: 4 wins vs 8.71 predicted on 154 graded tickets with a complete model_p, P(≤4) = 0.021; safe stacks 2 vs 6.35, P = 0.0075. Same-game D stays **1.52** (build5 CI upper bound 1.52 is not below 1.5165; the build5 legs cache is still missing, so the stored result stands). Nothing is open, so 5th-percentile day P&L is $0 and per-game cash is <redacted>.

`cluster_overlap.py 2026-12-16 0.5`: 0 tickets. `cluster_overlap.py 2026-12-15 0.5`: 5 tickets, $9.82, leg-level effective_n_bets 4, game-level effective bets 1; DEN-POR on 5/5 tickets ($9.82). All settled. The loader still picks up the Dec 15 reconstructed rows.

### Checklist, staking, scale-up
No new tickets, so no new gate check. The Dec 12 gate violations (D12_1000 EV at fill 0.469; D12_750 all-in $0.9831 under the $1 minimum) and the Dec 14–15 unverifiable fills with no receipt or model_p remain as recorded below. Unbet floor is not in force (order 17).

Staking: no measured edge, so fractional Kelly is $0 and the $1 minimum binds. About 10% of $78.13 is $7.81, so up to 7 whole $1 tickets per round, fewer when a slate's tickets are one game-level bet. Keep $1 per ticket until Tier 1.

Scale-up tracker (live GET 6:04 AM PT, since Dec 9): 37 placed, 37 graded, 0 open, P&L +$19.22, hits 3 vs 1.47 expected, rho 90% LCB 0.81. Tier 1 not met (37/60 tickets, 3/5 hits, rho LCB 0.81, legs 673/600 met, games 48/50, leg ratio LCB 0.980 < 1.011). Tier 2 not met. Flags: none. Current tier 0. **No tier newly met, no de-scale or stop newly tripped.**

---
## 0-dec16. Update — Wednesday, December 16, 2026, 12:25 AM PT (live GET at 12:04:25 AM PT)

**Summary.** Cash **<redacted>** + open mark **$0.00** = true bankroll **<redacted>**; nothing open, no resting orders, open exposure **$0**. Since the Dec 11 12:08 PM PT report, 30 tickets settled or were cashed out, net **+$31.26**: the 18 Dec 11 tickets lost (−$18.78), the 6 Dec 12 D12 tickets lost (−$6.12), Dec 14 U14 lost (−$2.34), and Dec 15 made **+$58.50** on 5 tickets (three cashed out early and later settled YES). Two <redacted> deposits landed Dec 15 (5:22 PM and 8:12 PM PT, $0.20 fee each). Lifetime realized ≈ **−$2,867.33** on **<redacted>** net deposits. The earlier ~$61 net-deposit gap is deposit fees and is resolved. **Real findings this run:** (1) gate violations on the Dec 12 wave and on the untracked Dec 14–15 fills (details below); (2) a new calibration shortfall once Dec 1–12 tickets are added: 4 wins vs 8.71 predicted on 154 tickets, P(≤4) = 0.021, driven by safe stacks (2 vs 6.35, P = 0.0075); (3) a loss pattern on NHL assists/goals NO legs and low-threshold YES points legs. No tier change: tier 0, and no de-scale or stop flag is set (same as the Dec 11 noon tracker file). The Dec 15 raw-file mtimes (8:30 PM PT) are a restore timestamp; those files still held the Dec 11 12:06 PM PT pull (397 fills, 348 settlements, cash <redacted>), so everything after that pull is new to this report.

### Bankroll (live GET 2026-12-16 12:04:25 AM PT)
| Item | Value |
|---|---|
| Cash, /portfolio/balance | **<redacted>** (exchange index 0 <redacted> + index 1 <redacted>) |
| Open mark, portfolio_value | **$0.00** |
| **True bankroll** | **<redacted>** |
| Open positions / resting orders / open exposure | 0 / 0 / **$0.00** |
| Live fills / settlements | 411 / 376 |

### What happened since Dec 11 12:06 PM PT
| Slate | Tickets | All-in | Result | Placer |
|---|---|---|---|---|
| Dec 11 (open at last report) | 18 | $18.7781 | 0 won, −$18.7781 | GB/K placer (bot) |
| Dec 12 | 6 (D12_50/100/250/500/750/1000) | $6.1226 | 0 won, −$6.1226 | research/live_snipe/dec12_gb/place_dec12.py (bot) |
| Dec 13 | 0 | — | — | — |
| Dec 14 | 1 (U14_Y2SDSEZNW, 35 legs, 126x) | $2.3446 | lost, −$2.3446 | unknown (no receipt) |
| Dec 15 | 5 | $9.8170 | 3 cashed out and settled YES, +$58.5011 | EF3OT736F = **Blaine** (he said so at 9:24 PM PT Dec 15); 352PKOKQD, XBAD4OJFS, VMKJSAQWU, W2OOXWOEE placer unknown |
| Dec 16 | 0 | — | — | — |

Dec 15 cash-outs (realized = sale proceeds − sell fee − buy cost − buy fee): 352PKOKQD sold 10:11 PM PT, **+$11.1582**; W2OOXWOEE sold 10:41 PM PT, **+$31.7963** (2 orders, $4.6842); EF3OT736F sold 10:41 PM PT, **+$18.1821**. All three later settled YES. XBAD4OJFS (−$0.9989) and VMKJSAQWU (−$1.6366) settled NO. The three winners have no recorded model_p, so they cannot enter the model calibration; by fill-implied p (all-in/contracts) they were priced 4.5–7.1%.

### Window and lifetime P&L
- **Window (live tier):** 376 tickets, $901.94 all-in, realized **−$649.5998**.
- **Historical tier:** 493 events (492 at the last report; one Oct 9 event, KXMVECROSSCATEGORY0-S20262600C5B794C with two markets, rolled over: all-in −$8.4441). Realized −$2,030.10, fees $187.60, all-in **−$2,217.71**.
- **Lifetime realized (live + historical):** union **−$2,867.31**. Cash identity: <redacted> − <redacted> net deposits = **<redacted>**, within 2¢. Report **≈ −$2,867.33** on **<redacted>** net deposits.
- **Net deposits:** 259 applied deposits <redacted> − deposit fees <redacted> − 14 applied withdrawals <redacted> (1 failed <redacted> withdrawal excluded) = **$2,945.46**.
- **The ~$61 gap is resolved.** Raw deposits minus withdrawals ($3,403.54 − $396.28 = $3,007.26) leaves out the <redacted> of deposit fees; $3,007.26 − $61.80 = $2,945.46 exactly. It was a method difference, not missing money. Separately, the Dec 11 noon "usual" net-deposit figure $2,926.26 was $0.40 above the fee-adjusted $2,925.86 at that time (two $0.20 fees).
- **jsonl vs API:** for all 30 tickets since Dec 11 the jsonl stakes and P&L match the API to the cent, including the three cash-outs (+18.1821, +11.1582, +31.7963; their settlement rows carry pnl 0, so no double count). Over all 376 live-tier tickets the jsonl realized sum equals the API (−$649.5998) **once the 77 `missed_legs_final_regrade` rows are not added on top of their settlement rows**; summing every pnl row naively gives −$733.04, $83.44 too low. No P&L discrepancy.

### P&L by ticket type (live tier, current typing; prior type labels kept)
| Type | Tickets | Profitable | All-in | Realized | Verdict |
|---|---|---|---|---|---|
| Small safe stacks (≤20 legs and ≤12x, or safe build) | 28 | 4 | $54.31 | **−$15.13** | **Has lost money** (plus one historical-tier safe stack, −$11.00) |
| 40+ leg alt parlays | 59 | 0 | $100.12 | **−$100.12** | **Has lost money; every ticket lost** (includes all 6 Dec 12 tickets and 9 of the 18 Dec 11 tickets) |
| Singles (NFL rec-yds NO) | 6 | 1 | $1.01 | **−$0.01** | Flat, essentially a rounding loss |
| Other parlays (8–39 legs) | 164 | 5 | $262.66 | **−$181.62** | **Has lost money** |
| Other parlays, leg count unknown (older) | 119 | 5 | $483.84 | **−$352.71** | **Has lost money** |
| Under 8x | 33 | 7 | $45.83 | **+$7.07** | Only profitable band (unchanged since Dec 10) |
| 8x+ | 343 | 8 | $856.11 | **−$656.67** | **Has lost money** (the 3 Dec 15 cash-out winners are 14–21x and are in here) |
| 8x–60x / 60x+ | 75 / 268 | 3 / 5 | $188.95 / $667.16 | −$109.91 / −$546.76 | Both lose money |

Plainly: every ticket type except the under-8x band has lost money. The 40+ leg parlays have not won yet on the live tier.

### Hit rates vs predicted, and calibration (leg-p product over all graded tickets with a complete model_p)
`recompute_legp_calibration.py` could not run as intended: its Blindspots scratch caches under /workspace/scratch/blindspots_2026-12-01/ are gone and typed_tickets.json ends around Nov 30, so it wrote an empty result (universe1 n=0). I restored the prior calibration_legp.json and rebuilt the same construction (product of leg model_p, win = ticket result, Poisson-binomial tails) from the prior 71-ticket set plus jsonl leg-grade rows for later tickets. Output: `research/risk/calibration_all_graded_dec16.json`.

| Set | n | Wins | Model p-product expected | Fill-implied expected | P |
|---|---|---|---|---|---|
| Prior set (Dec 11 file) | 71 | 3 | 4.06 | 4.41 | P(≤3) = 0.37 |
| Added Dec 1–12 with complete model_p | 83 | 1 (Dec 1 T3a, product 0.487) | 4.65 | 4.15 | **P(≤1) = 0.014** |
| **All graded tickets with leg-p product** | **154** | **4** | **8.71** | 8.56 | **P(≤4) = 0.021** (fill-implied P = 0.032) |
| Small safe stacks | 15 | 2 | 6.35 | 5.96 | **P(≤2) = 0.0075** |
| 40+ leg alt parlays | 37 | 0 | 0.27 | 0.16 | P(0) = 0.76 |
| Other parlays | 89 | 2 | 2.07 | 2.40 | P(≤2) = 0.66 |
| Model product ≤ 0.01 | 75 | 2 | 0.21 | 1.04 | P(≥2) = 0.019 |
| 0.01–0.1 | 63 | 0 | 1.70 | 1.36 | P(≤0) = 0.18 |
| 0.1–0.3 | 7 | 1 | 1.20 | 1.55 | P(≤1) = 0.66 |
| > 0.3 | 9 | 1 | 5.60 | 4.61 | **P(≤1) = 0.0018** |
| Added since Dec 11 (the 6 Dec 12 tickets) | 6 | 0 | 0.022 | 0.020 | P(0) = 0.98 |

Hit rate: 4 of 154 = 2.6% vs 5.7% predicted by the model product. **Excluded for incomplete model_p (33 tickets):** Q5COT2EIU (Nov 30), Dec 2 Cb 3GY223V46 (10 of 14 legs), Dec 7 J7A2Q2TVG, FW1–FW3, FX1–FX3 (Dec 8), all 18 Dec 11 tickets (93% market_fallback legs; their cal_p is an ask fallback), and all 6 Dec 14–15 untracked tickets (no model_p; three of them won). **Historical-tier labels** (historical_events_labeled.json): manual 6, bot 0, unlabeled 478; the 9 historical events not in that file (8 older plus the one that rolled over since Dec 11) are combo series with no receipt, and the jsonl backfill owner "Blaine" also labels bot-era tickets, so they stay unlabeled. No historical-tier event is used for calibration.

Caveats: tickets on the same slate share legs and games, so the independence P-values overstate significance. The shortfall is concentrated in the high-probability safe stacks and the >0.3 bucket; the ≤0.01 bucket actually won more than the model product said (2 vs 0.21). Reading: the model p-product has been too high on safe stacks, which is the opposite of the Dec 11 "consistent with prediction" verdict, and it is not evidence about the long-shot buckets.

Leg level since Dec 9 (tracker, live): 673 graded legs / 48 games, hit 0.8871 vs mean ask 0.8897, ratio 0.997 (90% LCB 0.980, 95% LCB 0.975). By slate, unique legs with asks: Dec 10 1.040, Dec 11 0.981 (117/133), Dec 12 0.984 (184/215). Legs have run at about their asks; the ticket-level shortfall comes from products of many legs and from the safe stacks.

### Same-game risk
`same_game_D_build5.py` cannot recompute: its legs cache /workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json is missing (the whole /workspace/scratch tree is gone). Stored result stands: build5-limits D = 1.3042, CI 1.11–1.52; the CI upper bound is not below 1.5165, so **D = 1.52 stays** for ruin math. Nothing is open, so current 5th-percentile day P&L is **$0** and per-game cash is **<redacted>**. Settled slates, as one correlated bet each: Dec 11 −$18.78, Dec 12 −$6.12, Dec 14 −$2.34, Dec 15 +$58.50.

### Daily exposure readout (cluster_overlap.py <date> 0.5)
**Loader fix:** the Dec 14 and Dec 15 tickets are `accept_fill_reconstructed` rows that carry their legs inline and have no receipt file, so supplement 2 skipped them and both dates printed 0 tickets. cluster_overlap.py now falls back to the row's inline legs when no receipt exists. After the fix Dec 14 = 1 ticket and Dec 15 = 5, matching the jsonl rows and the API. The same gap hid the Dec 2 reconstructed Cb ticket (0 → 1). Dec 3, 4, 8, 9, 10, 11, 12 outputs are unchanged. Dec 8 still shows 16 tickets with FX2 ($2.45, 47 legs) + FX3 ($2.35, 34 legs) sharing 32 legs as one cluster of $4.80, and FW1–FW3 as one cluster of $3.14. overlap.py was not touched.

| Slate | Tickets | All-in | Leg-level effective_n_bets | Game-level effective bets | Per-game kill exposure (top) | Policy EV | Shared cores |
|---|---|---|---|---|---|---|---|
| Dec 11 | 18 | $18.78 | 1 | 1 | CGY-PHI, NYR-DET, NYI-CAR, SAS-BOS, TENN-PUR, LA-SJ each 18/18 ($18.78, 100%) | unknown (0 calibrated) | 2-leg core on 10 tickets ($10.42); 55-leg core on GB250c/GB1000b/GB750/GB1650 ($4.13) |
| Dec 12 | 6 | $6.12 | 5 (D12_50 + D12_100 share 49 legs, $2.09) | 1 | NYK-MIA, CHA-WAS, MIN-PHX, ATL-POR, MIL-MEM, ORL-PHI, DEN-UTA, GSW-CLE each 6/6 ($6.12, 100%) | calibrated unknown; raw-model EV $6.15 | 5-leg core on D12_50/D12_100/D12_750 ($3.07) |
| Dec 13 | 0 | $0 | 0 | 0 | — | — | — |
| Dec 14 | 1 | $2.34 | 1 | 1 | 8 games each 1/1 ($2.34) | unknown (no model p) | none |
| Dec 15 | 5 | $9.82 | 4 (352PKOKQD + XBAD4OJFS share 22 legs, $2.00) | 1 | DEN-POR 5/5 ($9.82, 100%); WSH-DAL and NYI-UTA 3/5 ($4.13, 42%); SAS-CLE 2/5 ($2.00) | unknown (no model p) | 6-leg core on 352PKOKQD/XBAD4OJFS/W2OOXWOEE ($6.68); 12-leg core on EF3OT736F/W2OOXWOEE ($6.18); 3-leg core on VMKJSAQWU/W2OOXWOEE ($6.32) |
| Dec 16 | 0 | $0 | 0 | 0 | — | — | — |

### Checklist review (section 9 gates; unbet floor suspended by order 17, not flagged)
**Dec 11 (18 tickets, already flagged at 12:08 PM as open; all 18 settled NO).** The flags stand: unmodeled legs on all 18 (904/976 market_fallback), EV at fill under 1.0 on 17 of 18, injury check not recorded on fallback legs, K10a/K10b expected misses 2.2.

**Dec 12 (6 bot tickets, place_dec12.py).** All legs carry model_p. Injury exclusion ran in the pool build (fw_pool.json injuries fetched 1:00:41 PM PT; 101 legs dropped as Q/O/D/DTD). All legs are Dec 12 games, placed 1:12–1:54 PM PT before tips. Pre-flight ran only on D12_50's 1:07 PM build; the other five re-staged builds were not re-run before placing.

| Ticket | Legs | All-in | Raw model EV at fill | Calibrated EV at fill | Exp. misses (model) | Gate result |
|---|---|---|---|---|---|---|
| D12_50 | 51 | $1.0401 | 1.095 | 0.962 | 4.33 | passes raw EV; calibrated below 1.0 |
| D12_100 | 57 | $1.0457 | 1.054 | 0.908 | 4.85 | passes raw EV; calibrated below 1.0 |
| D12_250 | 47 | $1.0213 | 1.333 | 1.027 | 5.48 | passes |
| D12_500 | 40 | $1.0213 | 1.017 | 0.856 | 6.25 | passes raw EV; calibrated below 1.0 |
| D12_750 | 48 | **$0.9831** | 1.054 | 0.964 | 6.58 | **$1 minimum missed** (all-in $0.9831; cost $0.91875 + fee); calibrated EV below 1.0 |
| D12_1000 | 51 | $1.0111 | **0.469** | 0.478 | 7.04 | **EV at fill under 1.0 → forced attempt** (not labelled in jsonl); filled at 51% of the posted quote |

Gate failures on Dec 12: D12_1000 model EV at fill 0.469; D12_750 stake $0.9831 all-in, under the $1 minimum. Process gaps: the placer's gate is "logged only", so tickets with calibrated EV under 1.0 (D12_50 0.962, D12_100 0.908, D12_500 0.856, D12_750 0.964) went in; model_floor is not logged on any leg; Blindspots (QA-2026-12-12-1351) found leg provenance was not rerun before the fills. None of the six is a safe ticket, so the expected-misses-under-1 gate does not apply.

**Dec 14–15 untracked fills.** No receipt, no placement asks, no model_p, no injury screen recorded for any of the six.
- **Blaine's manual ticket, EF3OT736F** ($1.498, 28 legs, 21.3x): bot checklist not applied; noted only that no model p or injury check was recorded. Cashed out +$18.18, settled YES.
- **Placer unknown** (U14_Y2SDSEZNW $2.3446; 352PKOKQD $0.9993; XBAD4OJFS $0.9989; VMKJSAQWU $1.6366; W2OOXWOEE $4.6842 over 2 orders): **no recorded model probability on any leg**, so the no-unmodeled-legs gate and the EV-at-fill gate cannot be shown as met, and no injury check is recorded. These are recorded as unverifiable gate compliance, a process gap (fills with no receipt), not proof that a bot broke a gate. 352PKOKQD ($0.9993) and XBAD4OJFS ($0.9989) are $1 stakes within a tenth of a cent after rounding; not flagged.

**Advisories (not failures):** more than 8 legs in one game (unpriceable joint): EF3OT736F 12 and 9, 352PKOKQD 11 and 11, XBAD4OJFS 11 and 11, VMKJSAQWU 9 and 10, W2OOXWOEE 38 in DEN-POR. More than 6 in one game: U14_Y2SDSEZNW 7 in PIT-JAC; D12_100 7 each in ATL-POR, NYK-MIA, GSW-CLE. Waived-quote fills under 40% of posted: none since Dec 11 (lowest D12_1000 at 51%). Legs under Blaine's 80% calibrated floor (order 8): D12_1000 8 legs, D12_500 5, D12_50 1 (Marquette 0.761), D12_750 1.

### Loss analysis (missed legs, why, and the fix)
- **Dec 11 (18 tickets, −$18.78).** Misses concentrated on low-threshold NHL NO legs that landed exactly on the line: Justin Faulk NO 1+ goal (final 1, on 7 tickets), Seider NO 2+ assists (2, 6 tickets), Raymond NO 2+ assists (2, 6), Gavrikov NO 1+ goal (1, 6), Fox NO 1+ goal (1, 5), Gostisbehere NO 2+ assists (2, 5), Lafreniere NO 2+ assists (2, 5), Palat NO 1+ goal (1, 5), Compher NO 1+ goal (1, 3); NHL assists NO legs hit 20/25 = 80% vs 91.2% ask, NHL goals NO 62/68 = 91.2% vs 89.8%. CBB totals NO: Over 171.5 WYO-CSU NO (final 172, 9 tickets) and Over 166.5 WYO-CSU NO (final 172, 6); CBB totals NO hit 18/23 vs 90.3% ask. Tatum legs: 15+ points YES (final 14, 5 tickets), 1+ three YES (final 0, 3), 12+ rebounds NO (final 15, 2). NBA rebounds NO hit 3/6. Two tickets missed only one leg: K30 missed only Over 166.5 WYO-CSU NO, and K10b missed only Raymond NO 2+ assists. Fix: drop NHL NO legs on 1+/2+ lines where the player's recent rate of landing exactly on the line is high, or require a model_p (the Dec 11 legs were mostly ask-only fallbacks); drop CBB under-total NO legs on games with high pace; require model_p on every leg.
- **Dec 12 (6 tickets, −$6.12).** Misses per ticket 5–9; no ticket was one leg away. Assists legs were weakest: 38/50 = 76.0% vs 87.1% ask. D12_50 missed Lendeborg NO 8+ assists (9), Dosunmu NO 8+ assists (8), Hart YES 2+ assists (1), Towns YES 2+ assists (1), Miller NO 8+ rebounds (9). D12_100 missed those plus Flemings NO 8+ assists (10). D12_250 missed Avdija NO 10+ assists (11), C. Johnson NO 4+ assists (6), DeRozan NO 4+ assists (4), Kuminga NO 25+ points (25), Naz Reid NO 12+ rebounds (14), F. Wagner YES 4+ rebounds (2). D12_500 missed Gobert NO 4+ assists (6), Coward NO 25+ points (25), Spencer NO 25+ points (25), M. Bridges NO 20+ points (26), Conwell NO 15+ points (17), Suggs NO 15+ points (19), Adebayo NO 12+ rebounds (14). D12_750 missed Coward NO 6+ assists (7), Dosunmu NO 8+ assists (8), Camara NO 20+ points (20), Hart YES 5+ points (2), Cissoko NO 6+ rebounds (7), Maxey YES 2+ rebounds (1). D12_1000 missed K. George YES 1+ three (0), G. Allen YES 2+ assists (1), Dybantsa YES 2+ assists (1), DeRozan NO 4+ assists (4), Okongwu NO 20+ points (22), Ejiofor NO 10+ points (13), A. Davis YES 15+ points (12), Kuminga NO 25+ points (25), Giannis NO 16+ rebounds (16). Why: 7 of the 22 NO misses landed exactly on the X+ line (Dosunmu 8, DeRozan 4, Kuminga/Coward/Spencer 25, Camara 20, Giannis 16); low-threshold YES legs (2+ assists, 1+ three, 2+ rebounds, 5+ points) failed when role players had quiet games; several legs were under 80% calibrated (D12_1000 8 legs). Fix: Market Scout's preregistered H25 (assists legs) is the test; until scored, require assists legs to clear calibrated p ≥ ask + 0.03; move NO lines one step further from the player's usual output; enforce the 80% calibrated floor and the EV gate; hold to 40+ legs only with legs that clear it.
- **Dec 14 U14_Y2SDSEZNW (35 legs, 126x, −$2.34, placer unknown).** Missed Podziemski YES 10+ points (final 4), Herro YES 15+ points (8), Brenton Strange YES 10+ receiving yards (0). Why: low-floor YES points legs on players who had off nights, and an NFL receiving-yards leg at 0 yards. No placement asks or model p were recorded, so the leg prices cannot be checked. Fix: record model_p and asks on every fill; drop YES points floors on players whose recent minutes or usage are unstable.
- **Dec 15 XBAD4OJFS (34 legs, −$1.00, placer unknown).** Missed only **Matthew Schaefer NO 2+ assists** (final 2). Fix: NHL assists NO at 2+ landed on the line again, as on Dec 11; avoid NHL 2+ assists NO, or use 3+ NO.
- **Dec 15 VMKJSAQWU (24 legs, 183x, −$1.64, placer unknown).** Missed only **Victor Eklund NO 1+ assists** (final 1). Its NHL 1+ assists NO legs were priced 64.5–79.5%, the lowest of the Dec 15 tickets. Fix: drop NHL 1+ assists NO legs, which sit close to the player's typical output.

Pattern across Dec 11 and Dec 15: NHL assists/goals NO legs on 1+ or 2+ lines, and on Dec 12 low-threshold YES assists/points legs, are where the misses landed.

### Staking
No measured edge: full Kelly is $0, so fractional Kelly is $0 and the $1 minimum is the binding constraint. SIZING_AND_SCALEUP.md recommends about 10% of bankroll per round in whole $1 tickets, at least 1. At $78.13 that is about $7.81, so **up to 7 whole $1 tickets per round**, and fewer while tickets on one slate are one game-level bet (every slate since Dec 11 was 1 game-level bet). Keep $1 per ticket until Tier 1. W2OOXWOEE's $4.68 (2 orders) was about 6% of today's bankroll.

### Scale-up tracker (live GET 2026-12-16 12:12 AM PT, since Dec 9)
37 placed, 37 graded, 0 open; all-in $49.10, revenue $68.32, P&L **+$19.22**. Hits 3 vs 1.47 expected at break-even; rho 2.04, 90% LCB 0.81, 95% LCB 0.61. Legs 673 / 48 games. **Tier 1 not met:** 37/60 tickets, 3/5 hits, rho LCB 0.81 < 1.00, legs 673/600 (met), games 48/50, leg ratio LCB 0.980 < 1.011. **Tier 2 not met:** only P&L > $0 passes, and that comes from the cash-outs. **Flags: none.** Current tier 0. The 3 hits were all sold before settlement but settled YES; all are untracked fills, and one (EF3OT736F) is Blaine's.
Change vs prior: the Dec 11 noon tracker file (12:08 PM PT) already had flags [] and tier 0 (drawdown 31.6% of the peak-bankroll proxy). The DE-SCALE flag that tripped at 12:06 AM Dec 11 had cleared by noon, and it is still clear now (drawdown 0%). **No tier newly met, no de-scale or stop newly tripped.**

---

## 0-now1. Update — Friday, December 11, 2026, 12:08 PM PT (live GET at 12:06 PM PT)

**18 Dec 11 tickets placed ($18.78 all-in), and all 18 break the "no unmodeled legs" gate.** /portfolio/balance **<redacted>**, portfolio_value **<redacted>**, true bankroll ≈ **$26.09** (cash <redacted> + open mark $17.59). Blaine deposited 2 × $10 today (10:51 AM and 11:42 AM PT, $0.20 fee each). Live fills 379 → 397, settlements 348 (none new), 0 resting. Historical tier unchanged (541 fills / 492 event positions / 746 orders; cutoffs Oct 12 00:00Z, orders Nov 27 00:00Z).
- **P&L.** Window (live tier): nothing settled since the Dec 10 slate; Dec 11 is all open. Lifetime realized ≈ **−$2,898.98** on <redacted> net deposits (cash <redacted> + $18.78 open cost − net deposits; the $0.40 change from −$2,898.58 is today's deposit fees). jsonl stakes for the 18 tickets sum to $18.78, matching cash movement (7.68 + 20.00 − 0.40 − 18.78 = 8.50).
- **Gate violations (checklist §9):**
  1. *Unmodeled legs — all 18 tickets.* 904 of 976 legs (93%) are 'market_fallback' (ask only, no model_p, no injury/minutes screen recorded). Per ticket: GB1650 104/111, GB750 90/97, GB1000b 84/90, GB250c 62/69, GB500b 49/54, GB500 48/53, GB250b 46/50, K-series 16–42 of 18–46. This repeats the Dec 8 FW/FX failure that the Dec 9 coach lesson banned ("every Kalshi leg needs a recorded model_p that beats its side_ask"). Fix: builder must drop any leg without model_p; the :8787 model was down (pred_source says standalone rerun), so the pool was mostly asks.
  2. *EV at fill under 1.0 (forced attempts).* Using model_p where present and the ask for fallback legs, EV@fill: K10b 1.07 (only one ≥ 1.0), K12 0.95, K10a 0.92, K15 0.84, K20 0.73, K50 0.63, K75b 0.63, K25 0.61, K40 0.60, GB250b 0.54, K100b 0.53, GB500 0.47, K30 0.44, GB250c 0.35, GB500b 0.35, GB1000b 0.19, GB750 0.15, GB1650 0.02. No calibrated p_cal on any leg, so calibrated EV is unknown.
  3. *Injury check not recorded* on fallback legs (no 'screen' field).
  4. *Safe tickets:* even K10a/K10b carry 2.2 expected misses (gate is under 1).
  - Stakes: all 18 at one order each, $1.02–$1.05 all-in — the $1 minimum passes; no repeat orders. Unbet floor suspended (order 17).
- **Advisories (exposure, not failures, per rule 7):** more than 8 legs in one game (**unpriceable joints**) on GB250c (11 in SASBOS), GB500b (9), GB1000b (16 in LASJ), GB750 (18), GB1650 (21); more than 6 in a game on GB250b, GB500, K75b. Waived-quote fills under 40% of posted: GB1650 2%, GB750 16%, GB1000b 19%, GB250c 34%, GB500b 37%.
- **cluster_overlap.py 2026-12-11 0.5:** 18 tickets, $18.78, **effective_n_bets = 1** at both leg and game level. Six games sit on all 18 tickets (NYR-DET, LA-SJ, SAS-BOS, NYI-CAR, CGY-PHI NHL/NBA; TENN-PUR CBB) = 100% of stake per game. Shared cores: one 2-leg core on 10 tickets ($10.42); a 55-leg core on GB250c/GB1000b/GB750/GB1650. Policy EV unknown (0 calibrated tickets). 5th-percentile day P&L is the full −$18.78 (one correlated bet).
- **Sizing:** $18.78 in one round is 72% of the $26.09 bankroll vs the ~10% guide (≈ $2–3 → two $1 tickets per round). Same-game D stays 1.52 for ruin math.
- **Scale-up tracker (since Dec 9):** 25 placed, 7 graded, 18 open; 0 hits vs 0.60 expected; P&L −$12.03; drawdown now 32% of the peak-bankroll proxy (the deposits raised the proxy, so it reads under the 35% DE-SCALE line; no new loss, flag change is from deposits, not performance). Legs 291 / 20 games, hit/ask 1.0203 (90% LCB 1.0003 vs r_req 1.0131). Tier 0; Tier 1/2 not met; no stop condition.

## 0-now0. Update — Friday, December 11, 2026, 6:04 AM PT (live GET at 6:03 AM PT)

**Quiet run: nothing new to grade.** /portfolio/balance <redacted>, portfolio_value <redacted>, true bankroll <redacted> (cash only). Live fills 379, settlements 348, 0 resting; historical tier 541 fills / 492 event positions / 746 orders (cutoffs moved to Oct 12 00:00Z and orders Nov 27 00:00Z, so about 4 settlements rolled from live to historical; the 352 → 348 live count is that roll, not lost data). No Dec 11 tickets in jsonl or on the API; cluster_overlap 2026-12-11 shows 0 tickets, policy EV $0. Window P&L for the period: $0. Lifetime realized unchanged at about −$2,898.58 on <redacted> net deposits. Scale-up tracker (since Dec 9): 7 graded, 0 hits vs 0.60 expected, P&L −$12.03; leg hit/ask 1.0203 (90% LCB 1.0003 vs r_req 1.0019) on 291 legs / 20 games. Tier 0; DE-SCALE flag already reported at 12:06 AM PT, no new tier change or stop. Sizing advice stands: about 10% of bankroll per round in whole $1 tickets → $1 per round at $7.68.

## 0-now. Update — Friday, December 11, 2026, 12:06 AM PT (live GET at 12:01 AM PT)

**All six Dec 10 tickets lost; the scale-up DE-SCALE flag has newly tripped.** /portfolio/balance **<redacted>**, portfolio_value **<redacted>**, true bankroll **<redacted>** (cash only, nothing open). Settlements 347 → 352, 0 resting orders. Historical tier 541 fills / 488 event positions / 745 orders (cutoffs unchanged: Oct 11 00:00Z, orders Nov 26 00:00Z).
- **P&L.** Window (live tier, Dec 10 slate): −$10.99 all-in on 6 tickets (DEC10B $1.05, GB50 $1.04, GB100 $1.05, GB250 $3.58, GB500 $2.29, GB1000 $1.97), $0 revenue. Lifetime realized now ≈ **−$2,898.58** on <redacted> net deposits (same method as earlier notes: cash minus net deposits, nothing open). Note: a raw sum of applied deposits ($3,363.54) minus withdrawals ($396.28) gives $2,967.26; the $61 gap is a method difference (fees/adjustments) still to reconcile, not a money movement.
- **Scale-up tracker (since Dec 9):** 7 placed, 7 graded, 0 hits vs 0.60 expected at break-even; P&L −$12.03; drawdown 61% of the peak-bankroll proxy → **DE-SCALE flag (≥35%) newly tripped**. Legs: 291 graded in 20 games, hit 0.9175 vs ask 0.8992 (ratio 1.020, 90% LCB 1.0003 vs r_req 1.0019, 95% LCB 0.994). Tier 1 not met (7/60 tickets, 0/5 hits, 291/600 legs, 20/50 games); Tier 2 not met; current tier 0. No stop condition.
- **The legs were not the problem; leg count was.** Unique graded Dec 10 legs: 284, 23 misses vs 29.1 expected from raw model_p (z −1.20, two-sided P 0.23) — the model's legs did slightly better than predicted and beat the Kalshi ask. With 47–71 legs at ~0.90 each, even good legs leave 3–8 expected misses per ticket. No leg sat on more than one ticket, so no single leg killed more than one ticket.
- **Misses by ticket (leg/side, raw model p):**
  - DEC10B (15 legs, 1 miss): A. Simons 5+ threes YES (0.85).
  - GB50 (47, 2): Cissoko 4+ threes NO (0.95), G. Santos 3+ threes NO (0.92).
  - GB100 (39, 2 + 1 unresolved): Durant 4+ threes NO (0.90), G. Santos 2+ reb YES (0.89).
  - GB250 (53, 7 + 1 unresolved): Risacher 2+ reb YES, G. Santos 15+ pts NO, Gillespie 5+ pts YES, D. Peterson 10+ pts YES, M. Bridges (PHX) 4+ reb YES, Ivey 6+ ast NO, Tre Jones 2+ ast YES.
  - GB500 (71, 5): D. Brooks 5+ threes NO, Eason 3+ threes NO, Strawther 15+ pts NO, Durant 30+ pts NO, Towns 30+ pts NO.
  - GB1000 (61, 6): Thybulle 6+ reb NO, M. Bridges (NYK) 20+ pts NO, Rollins 2+ reb YES, Trae Young 25+ pts NO, Da Silva 2+ reb YES, McDaniels 6+ ast NO.
- **Why they missed and what would have avoided them (new loss patterns):**
  1. *"On game" NO legs on scorers/shooters* (PTS NO hit 0.897 vs ask 0.904, n 58): Durant 30+ and 4+ threes, Towns 30+, Young 25+, Strawther 15+, Santos 15+ and 3+ threes. The same player had big nights across several legs (Santos 3 misses; Houston shooters Durant ×2 + Eason). Signal: player-level on/off-game research (Blaine's Dec 10 ask) and never stacking several NO legs on one player's scoring/shooting in one ticket; drop NO legs on a team's main scorer when the matchup projects pace/usage up.
  2. *Low-threshold YES legs on role/bench players* (REB YES hit 0.861 vs ask 0.899, n 36): Rollins 2+ reb, Da Silva 2+ reb, Risacher 2+ reb, Tre Jones 2+ ast, Gillespie 5+ pts. These die on minutes, not skill. Rule: require a projected-minutes floor (confirmed rotation spot) before using "2+" YES legs; swap for a starter's leg at the same price.
- **Gates (checklist §9), from the 5:35 PM PT audit, now graded:** GB250 (EV@fill 0.95 raw), GB500 (0.20), GB1000 (0.26) were below EV 1.0 → **forced attempts**; all three were also over the $1 stake from repeat orders. All legs were modeled (raw model_p; no calibrated p_cal on Dec 10 legs, so calibrated EV is unknown). No game over 6 legs on any ticket (advisory clear). Unbet floor suspended (order 17).
- **cluster_overlap.py 2026-12-10 0.5:** 6 tickets, $10.99, 6 leg-level bets but **1 game-level bet**; 10 NBA games carried 100% of stake. 5th-percentile day P&L was the full −$10.99, and that is what happened.
- **Sizing:** at $7.68, 10% per round is $0.77 → floor of one $1 ticket per round (SIZING_AND_SCALEUP.md). With the DE-SCALE flag on, keep every ticket at exactly $1 and no repeat orders on the same ticker. Same-game D stays 1.52 for ruin math (build5 CI upper 1.52 not below 1.5165).
- Calibration (leg-p recompute over all graded tickets, §6) re-run; Dec 9/10 tickets have no p_cal so they don't enter it yet.

## 0-prev2. Previous update — Thursday, December 10, 2026, 6:06 PM PT (live GET at 6:05 PM PT)

**Quiet run: nothing moved since the 5:35 PM PT audit.** /portfolio/balance **<redacted>**, portfolio_value **<redacted>**, true bankroll ≈ **$18.39**. Settlements 347 (unchanged), 0 resting orders; Dec 10 fills by ticker still 12 orders on 6 tickets (GB250 4, GB500 3, GB1000 2, GB50 1, GB100 1, DEC10B 1), matching §0. Historical tier unchanged (540 fills, 745 orders, 487 event positions; cutoffs Oct 11 00:00Z / orders Nov 26 00:00Z). Window and lifetime realized unchanged (no settlements): lifetime ≈ −$2,887.60 on <redacted> net deposits.
- cluster_overlap.py 2026-12-10 0.5: 6 tickets, $10.99 all-in, 6 leg-level bets but **1 game-level bet**; 10 NBA games (HOU-LAC, NOP-BKN, DET-PHI, POR-DAL, CLE-MIA, MIN-SAC, DEN-GSW, UTA-LAL, TOR-MIL, CHI-ORL) carry 100% of stake, OKC-PHX, NYK-CHA, IND-WAS 90%. Policy EV is unknown (no calibrated joint on any ticket); raw-model EV $10.65 on $10.99. With one game-level bet, the 5th-percentile day P&L is the full **−$10.99**.
- Scale-up tracker (since Dec 9): 7 placed, 1 graded, 6 open; P&L −$1.05. Early legs from tonight: 27 graded legs in 14 games, hit 0.963 vs ask 0.896 (90% LCB of ratio 1.008 vs r_req 1.002 — that one Tier 1 box is ticked, on a 27-leg sample). Tier 1 still not met (1 of 60 graded tickets, 0 of 5 hits); Tier 2 not met; current tier 0, no de-scale or stop. No tier change, no message sent.
- Gates: no new tickets since §0; the §0 flags stand (GB250/500/1000 below EV 1 on raw p and over the $1.10 ceiling from repeat orders; no per-ticker all-in guard in code).

## 0. Update — Thursday, December 10, 2026, 5:35 PM PT: GB ladder fills vs receipts (live GET at 5:26 PM PT; Blindspots pass 130)
**Verified on the live API (fills, orders, RFQs, positions, balance).** Blindspots' numbers are right.
| ticket | orders | contracts | cost | fees | **all-in** | receipt says | missing from receipt |
|---|---|---|---|---|---|---|---|
| GB50 | 1 | 61.04 | $0.9766 | $0.0674 | **$1.0440** | $1.0440 | $0 |
| GB100 | 1 | 100.00 | $0.9800 | $0.0680 | **$1.0480** | $1.0480 | $0 |
| GB250 | 4 | 1,011.02 | $3.3466 | $0.2337 | **$3.5803** | $1.0270 (1 order) | $2.5533 (3 orders) |
| GB500 | 3 | 1,037.46 | $2.1425 | $0.1498 | **$2.2923** | $1.0213 (1 order) | $1.2710 (2 orders) |
| GB1000 | 2 | 2,050.00 | $1.8450 | $0.1291 | **$1.9741** | $1.0111 (1 order) | $0.9630 (1 order) |
- Total **$9.9387** on five tickets. Overage: **$4.94** against $1.00 each; **$4.44** against the $1.10 cap; $4.79 against the receipts' own first-order total ($5.1514). Blindspots' $4.77 is within 2 cents of that last figure. Add DEC10B ($1.0484) and the day is **$10.9871** on six tickets (cost $10.2748 + fees $0.7123, matching /portfolio/positions).
- Receipts undercount the stake by **$4.7873 (48%)** and the order count by 6 of 12 orders on the three repeat tickets. GB50 and GB100 receipts are exact. The jsonl rows added at 5:11 PM PT (event `accept_fill_reconstructed`, commit e10722675) are exact to 4 decimals, but carry no legs and say placer "unknown", so cluster_overlap.py skipped all five. Before 5:11 PM PT the jsonl had no GB rows at all.
- EV on raw model p (p_cal is null on every GB leg): GB50 2.63, GB100 1.98, GB250 **0.95**, GB500 **0.21**, GB1000 **0.26** at true all-in (first-order-only: 0.98, 0.21, 0.26). The extra orders themselves sit at EV 0.94 (GB250), 0.20 (GB500), 0.26 (GB1000): all $4.79 of repeat money went into raw EV below 1, expected loss about **$1.89** on the extras alone. Whole-ticket expected result at raw p: GB250 −$0.18, GB500 −$1.82, GB1000 −$1.46.
- Open exposure $10.9871 all-in; mark $10.7130; cash <redacted> (shard 0 <redacted> + shard 1 <redacted>); bankroll about $18.39. No settlements today. Three RFQs are still open and sized to the full positions (GB1000 2,050 contracts at 12cf0c72, GB100 100 at 73c00889, GB500 1,037.46 at 2dce21ea, created 4:03, 4:03 and 5:12 PM PT). They look like exit-price probes; no quote has been accepted and balance and fills did not move between 5:22 and 5:35 PM PT. I did not cancel them (not my role).

**Is $1 per ticket enforced in code? No.**
- The GB placer is **/workspace/gb_fun/place.py** (outside the git repo, never committed; jsonl said "placer unknown"). Gaps: line 8 `TC=10500` sets only the RFQ target ($1.05); it does not bound the quote. Line 58 `live=[c for c in Q if 0.50<=c['allin']<=3.00]` accepts any quote from $0.50 to $3.00 all-in (repo pp4.py line 232 uses $1.00 to $1.10). Lines 18-22: the only duplicate guard is `placed_<TAG>.json`, a local file written at line 84 after a fill, so it knows nothing about other processes, other RFQs or Kalshi fills. Line 23 only prints other orders and does not block. No code sums all-in per ticker from /portfolio/fills before an order.
- **place.py itself did not make the repeat orders.** Its logs show GB250 one fill (3:54 PM PT), then for GB100/500/1000 two "no quote" runs and one fill each at 3:59 PM PT (the "c" runs). The repeat orders came from other RFQs on the same market tickers (57 RFQs on the four tickers in the 3:52-4:03 PM PT window: GB250 20, GB500 19, GB1000 11, GB100 7; place.py's logs account for about 10) with targets $10, $1.20, $1.00, $0.60, $0.50, $0.10 or none, created by a second, unsaved process. Each RFQ was a separate quote accept and every order filled in full, so the cause is **new RFQs on a ticker that was already filled, not partial fills or a quote chase**. Contract arithmetic fits a top-up loop that stops at 1,000 contracts: GB250 300 → 585.71 → 848.86 → 1,011.02; GB500 477.27 → 998.99 → 1,037.46. GB1000's 1,050 was already past 1,000 and it bought 1,000 more, so the loop apparently did not count the fill place.py made (moderate confidence; the loop's code is not on disk).
- Repo pp4.py (dec10_hp) caps each quote at $1.00-$1.10 and runs one RFQ, but also has no cumulative per-ticker check. guards.dup_check reads only placed_*.json files.

**Proposed guard (for the placer owner; I do not edit placers).** Before every RFQ create and every quote accept, run `GET /portfolio/fills?ticker=<mve>` (and open orders), compute `spent = sum(count*yes_price + fee_cost)` over all fills for that ticker, and refuse if `spent + chosen_quote_allin > 1.10`; refuse any second RFQ or accept on a ticker with spent above $0. Make the quote band $1.00-$1.10, not $0.50-$3.00. Cap RFQ target cost at $1.10. Hold one lock file per ticker so two processes cannot accept at once. Write one jsonl row per ticker with every order_id and the summed all-in. Test: a second order on the same ticker must fail.

**Gates (checklist §9).**
- Model EV at fill ≥ 1.0 for big tickets: GB50 and GB100 pass on raw p; **GB250 0.95, GB500 0.21, GB1000 0.26 fail** and must be labelled forced attempts. The jsonl rows do not carry that label. All five use raw `pre`; p_cal is null, so none passes the calibrated p ≥ 80% rule yet.
- Unmodeled legs: 0 of 271 (every leg has `pre`, source model_rerun_nba_2026-12-10.json). GB1000 has 7 legs with pre < 0.85 (min 0.826). Expected misses at raw p: 2.99, 3.68, 5.38, 7.29, 7.74, so none qualifies as a "safe" ticket.
- Minimum stake $1: all five pass, but three exceed the $1.10 ceiling ($3.58, $2.29, $1.97).
- Overlap: `python3 research/risk/cluster_overlap.py 2026-12-10 0.5` now counts **6 tickets, $10.99 all-in**: 6 leg-level bets (no shared legs) but **1 game-level bet**; 10 of 13 games are on all six tickets (100% of stake) and three more on five of six. The tickets look separate by leg and are one bet by game. Loader fixed in cluster_overlap.py (not overlap.py): it joins `accept_fill_reconstructed` rows to receipt legs and uses the true all-in from the jsonl row.
- Legs to fix so the next ladder does not lose the same way: (1) raw-p legs with pre not above ask: GB250 has 27 of 53, GB500 69 of 71, GB1000 61 of 61, so a rung should not go out until legs carry p_cal above ask; (2) cap legs per game at 6 and put no game on more than 2 tickets (all 13 games are on all five rungs); (3) one order per ticker with the all-in guard above.

## 0-prev1. Previous update — Thursday, December 10, 2026, 12:03 PM PT (live GET at 11:57 AM PT)

**<redacted> deposit; no betting activity.** /portfolio/balance **<redacted>** (+$10.00), portfolio_value **<redacted>**, true bankroll ≈ **$18.66**. Deposits **255** (+1: $10.00, fee $0.20, applied Dec 10 10:59 AM PT); withdrawals 15. Fills 371, settlements 347, 0 resting, 0 open positions — unchanged. Historical tier unchanged (fills 540, orders 745, event positions 487; cutoffs Oct 11 00:00Z / orders Nov 26 00:00Z).
- Net deposits **<redacted>** (applied deposits <redacted> − fees $61.00 − withdrawals <redacted>). Lifetime realized **−$2,887.60** (cash identity $18.6633 + $0 − $2,906.26), unchanged; window realized ≈ **−$715.05**, unchanged. The deposit is money in, not P&L.
- No tickets for 2026-12-10 (cluster_overlap.py 2026-12-10 0.5: 0 tickets, effective_n_bets 0 by leg and game, no game exposure, no shared cores). Open exposure $0; 5th-percentile day P&L $0. Nothing new to grade against the checklist.
- Scale-up tracker (since Dec 9): 1 placed, 1 graded, 0 hits vs 0.50 expected, P&L −$1.05; legs 6/7 (0.857 vs ask 0.91, 90% LCB 0.78 vs r_req 0.995). Tier 1 2%, Tier 2 0%, current tier 0; no de-scale or stop. No tier change, no message sent.
- **Sizing at the new bankroll:** ~10% of $18.66 ≈ $1.87 per round → still **one $1 ticket per round** (whole $1 tickets, min 1); about 18 tickets of runway. Two $1 tickets per round becomes the 10% rule once bankroll reaches $20.
- Calibration, ticket-type P&L (every type except under-8x has lost money so far) and same-game D (1.52 kept for ruin math; no new legs cache) unchanged from the 12:03 AM section.

## 0-prev00. Previous update — Thursday, December 10, 2026, 6:01 AM PT (live GET at 6:00 AM PT)

**Quiet run: nothing moved.** /portfolio/balance **<redacted>**, portfolio_value **<redacted>**, true bankroll ≈ **$8.86**. Fills 371, settlements 347, 0 resting, 0 open positions; deposits 254 / withdrawals 15 — all unchanged since 12:03 AM PT. Historical cutoffs rolled forward one day (trades/settlements/positions Oct 11 00:00Z, orders Nov 26 00:00Z); historical orders 745 (+5), fills 540 and event positions 487 unchanged. Tier move of old data, not new activity.
- Window realized ≈ **−$715.05**; lifetime realized **−$2,887.57** on **<redacted>** net deposits (cash identity −$2,887.60, within 3¢). Ruin and sizing use lifetime.
- No new tickets for 2026-12-10 (cluster_overlap.py 2026-12-10 0.5: 0 tickets, $0 stake, effective_n_bets 0; no game exposure, no shared cores). Open exposure $0; 5th-percentile day P&L $0. No new checklist items to grade.
- Scale-up tracker (since Dec 9): 1 placed, 1 graded, 0 hits vs 0.50 expected, P&L −$1.05; legs 6/7 (0.857 vs ask 0.91, 90% LCB 0.78 vs r_req 0.995). Tier 1 2%, Tier 2 0%, current tier 0, no de-scale or stop. No tier change, no message sent.
- Calibration, ticket-type P&L (every type except under-8x has lost money so far), same-game D (1.52 kept) and sizing (one $1 ticket per round, ~8 tickets of runway): unchanged from the 12:03 AM section below.

## 0-prev0. Previous update — Thursday, December 10, 2026, 12:03 AM PT (live GET at 12:03 AM PT)

**DEC09A settled as a loss; nothing open.** /portfolio/balance **<redacted>** (unchanged), portfolio_value **<redacted>**, true bankroll ≈ **$8.86**. Fills 371, settlements **347** (+1, DEC09A, settled Dec 9 6:24 PM PT, result NO, revenue $0), 0 resting. Deposits 254 / withdrawals 15, unchanged. Historical cutoffs still read Oct 10 00:00Z (trades/settlements) and Nov 25 00:00Z (orders), but the historical tier grew to 540 fills (+4, all Oct 10 2026 buys of old 1000x+ combos, fees $0.16 each) and 740 orders (+3); 487 event positions unchanged. This is a tier move of old data, not new activity; the cash identity below is unaffected.
- Window realized ≈ **−$715.05** (−$714.00 − $1.05). Lifetime realized **−$2,887.57** (−$2,886.52 − $1.0476); cash identity $8.8633 + $0 − $2,896.46 = **−$2,887.60**, within 3¢, on **<redacted>** net deposits. Ruin and sizing use lifetime. jsonl settlement row (pnl −$1.0476) matches the API.
- **Why DEC09A missed:** 6 of 7 legs hit. The only miss was **Marquette −49.5 NO** (UNH–MARQ), bought at 0.89 with model p 0.929 (pre-anchor 0.957); Marquette won by **51**, 1.5 points past the rung. The other six NO-spread legs cleared by 3 to 32 points (closest: UTAH 32 rung, margin 3 off the other side; XAV 49 rung, margin 40). What would have avoided it: the model is pricing ~50-point alt spreads on extreme mismatches (high-major vs low-major, margin variance largest) too confidently; a cap on alt-spread rungs above ~40 points, or a wider margin sigma for blowout games, would have dropped or swapped this leg (e.g. MARQ 55+ rung). Cause beyond the final margin is not verified.
- **Calibration (leg-p recompute, all graded tickets, DEC09A added at model joint 0.607):** 72 graded tickets, 3 wins vs **4.67** predicted, P(≤3) = **0.24**. **Small safe stacks: 1 win in 10 vs 3.57 predicted, P(≤1) = 0.049** — now under 0.05: the model's joint on safe stacks is overconfident (was P = 0.105 on 9 tickets). 40+ leg alt and other parlays unchanged (0 vs 0.085, P = 0.92; 2 vs 1.01, P = 0.25). recompute_legp_calibration.py does not yet pick up DEC09A (receipt-only leg grades); the 72-ticket figures add it by hand.
- **Ticket types:** under-8x now 27 tickets, 6 wins, ≈ **+$7.09** (was +$8.14). Small safe stacks lost another $1.05 (net loser lifetime). 8x+ unchanged (310 settled, 0 hits, −$825.67). **Every type except under-8x has lost money so far.**
- Gate check: no new tickets since DEC09A (already checked, no violations). cluster_overlap.py 2026-12-09 0.5: 1 ticket $1.05, effective_n_bets 1 (leg and game), 7 games each 100% kill exposure, no shared cores; 2026-12-10: 0 tickets. Open exposure $0, so 5th-percentile day P&L is $0.
- Scale-up tracker (since Dec 9): 1 placed, 1 graded, 0 hits vs 0.50 expected, P&L −$1.05; legs 6/7 = 0.857 vs ask 0.91 (ratio 0.94, 90% LCB 0.78 vs r_req 0.995). Tier 1 2% (1 of 60), Tier 2 0%; current tier 0; no de-scale or stop condition. No tier change, so no message sent.
- Sizing: ~10% of $8.86 ≈ $0.89, so one $1 ticket per round (minimum 1); about 8 tickets of runway. Same-game D: 1.52 kept for ruin math (no new legs cache; build5 CI upper 1.52 not below 1.5165).

## 0-prev. Previous update — Wednesday, December 9, 2026, 6:05 PM PT (live GET at 6:05 PM PT)

**One new ticket, still open.** /portfolio/balance **<redacted>** (was $9.9109; −$1.0476 = DEC09A all-in, matches to the cent), portfolio_value **<redacted>**, true bankroll ≈ **$9.87**. Fills 371 (+1), settlements 346 (unchanged), 0 resting. Deposits 254 / withdrawals 15, unchanged since the 12:00 PM <redacted> deposit. Historical cutoff moved to Oct 10 2026 00:00Z (trades/settlements) and Nov 25 00:00Z (orders); historical tier counts unchanged (536 fills, 487 event positions, 737 orders).
- Window realized stays **−$714.00**; lifetime realized stays **−$2,886.52** (mark-inclusive identity $8.8633 + $1.01 − $2,896.46 = −$2,886.59) on **<redacted>** net deposits. Ruin and sizing use lifetime.
- **DEC09A** (placed 2:22 PM PT, pp4.py, RFQ fill 104% of posted quote): 7 CBB spread NO legs, one per game (CSN–FRES, UNH–MARQ, USU–BYU, IW–GONZ, CBU–UTAH, PFW–XAV, ARPB–MURR), asks 0.85–0.94. Leg-p recompute: model joint **0.607** vs ask joint 0.515; **model EV at fill 1.22**; expected misses **0.48**. Tips 4:30–6:00 PM PT, so it is in play now.
- Checklist on DEC09A: EV ≥ 1.0 pass; expected misses < 1 pass; all 7 legs modeled (cbb_reliability_regular, market-anchored) pass; injury recheck 2:22:34 PM PT and pregame check on all 7 games pass; same-day pass; $1 minimum pass ($1.05). Unbet floor not in force. Advisories: none (1 leg per game, no waived quote). Logging notes: the row has forced_attempt true although model EV is 1.22, and stores no model_ev / model_joint; it is a 2x ticket against a 10x target (under_target), below the 10–50x default. Not violations.
- cluster_overlap.py 2026-12-09 0.5: 1 ticket, $1.05, effective_n_bets 1 (leg and game level); each of the 7 games is 100% kill exposure for $1.05; no shared cores. Policy-EV line prints $0.00 because the row has no stored cal_joint (recompute above gives 1.22). 5th-percentile day P&L −$1.05 (single ticket). Dec 10: 0 tickets so far.
- Scale-up tracker (since Dec 9): 1 placed, 0 graded, 1 open; Tier 1 and Tier 2 not met (0 of 60 / 0 of 200 graded tickets); current tier 0; no de-scale or stop condition. No tier change, so no message sent.
- Sizing: ~10% of $9.87 ≈ $0.99, so one $1 ticket per round; DEC09A is that ticket. Same-game D: 1.52 kept for ruin math (build5 CI upper 1.52 has not fallen below 1.5165).
- Calibration, ticket-type P&L and earlier gate findings: unchanged from the 12:05 AM section below (nothing new graded).

## 0a-prev. Previous update — Wednesday, December 9, 2026, 12:06 PM PT (live GET at 12:06 PM PT)

**Deposit, no bets.** /portfolio/deposits shows a new applied <redacted> deposit at Dec 9 12:00 PM PT with a $0.20 fee (+$9.80 net). /portfolio/balance **<redacted>** ($0.1109 + $9.80, matches to the cent), portfolio_value <redacted>, true bankroll ≈ **$9.91**. Fills 370 and settlements 346 unchanged; 0 resting; historical cutoffs unchanged (536 fills, 487 event positions, 737 orders).
- Window realized stays **−$714.00**. Lifetime realized stays **−$2,886.52** (cash identity $9.9109 + $0 − $2,896.46 = **−$2,886.55**) on **<redacted>** net deposits (<redacted> deposits − $60.80 fees − <redacted> withdrawals). Ruin and sizing use lifetime.
- Dec 9 slate: cluster_overlap.py 2026-12-09 0.5 finds 0 tickets (the 39 jsonl rows mentioning 2026-12-09 are Dec 8 fills, settlements and regrades), $0 stake, no game exposure; 5th-percentile day P&L $0.
- Scale-up tracker (since Dec 9): 0 placed, 0 graded, Tier 1 and Tier 2 at 0%, current tier 0. **STOP flag (bankroll under $1) cleared** with the deposit; no de-scale or stop condition is set.
- Sizing: ~10% of $9.91 ≈ $0.99, so the rule gives **one $1 ticket per round** (minimum 1). At $1 per ticket the bankroll covers about 9 tickets plus fees. Keep the 10–50x Kalshi default (Blaine, Dec 8 7:19 PM) and require a recorded model_p above side_ask on every leg (coach lesson Dec 9); every type except under-8x has lost money so far.
- Calibration, ticket-type P&L, same-game D (1.52 for ruin math) and gate findings: unchanged from the 12:05 AM section below.

## 0a. Previous update — Wednesday, December 9, 2026, 6:05 AM PT (live GET at 6:05 AM PT)

**Nothing moved since 12:05 AM PT.** /portfolio/balance <redacted>, portfolio_value <redacted>, true bankroll ≈ **$0.11**. Fills 370 and settlements 346, both unchanged; 0 resting orders; historical cutoffs unchanged (historical tier 536 fills, 487 event positions, 737 orders). Window realized stays **−$714.00**; lifetime realized stays **−$2,886.52** (cash identity −$2,886.55) on **<redacted>** net deposits.
- Dec 9 slate: cluster_overlap.py 2026-12-09 0.5 finds 0 tickets, $0 stake, no game exposure. Open exposure $0, so 5th-percentile day P&L is $0.
- Scale-up tracker (since Dec 9): 0 placed, 0 graded; Tier 1 and Tier 2 at 0%. **STOP flag (bankroll under $1) still set**; it tripped at 12:05 AM, not new.
- Calibration, ticket-type P&L, same-game D (1.52 for ruin math) and gate findings: unchanged from the 12:05 AM section below (no new graded tickets, no new legs cache).
- Staking: $0.11 is below the $1 minimum stake; no ticket can go in until Blaine deposits.

## 0a-old. Previous update — Wednesday, December 9, 2026, 12:05 AM PT (live GET at 12:05 AM PT)

**Bankroll (live API):** cash **<redacted>** (/portfolio/balance), open mark **$0.00** (portfolio_value), true bankroll ≈ **$0.11**. 0 open positions, 0 resting orders. Fills 370, settlements 346 (+10 since 6:06 PM). Historical cutoffs unchanged: trades/settlements Oct 9 2026, orders Nov 24 2026 (historical tier 536 fills, 487 event positions, 737 orders).

**Window vs lifetime:** window realized **−$714.00** (−$698.53 at 6:06 PM − $15.47 from 10 new settlements, all losses). Lifetime realized **−$2,886.52** (−$2,871.05 − $15.47) on **<redacted>** net deposits (<redacted> deposits − $60.60 fees − <redacted> withdrawals; no new deposits). Cash identity: <redacted> + <redacted> open − $2,886.66 = **−$2,886.55**, within 3¢. Ruin and sizing use lifetime.

**What settled since 8:23 PM:** FW1 ($1.05, 25x), FW2 ($1.05, 39x), FW3 ($1.04, 58x): all lost, −$3.14. The whole Dec 8 slate (16 tickets, $21.68 all-in, API cost+fee matches jsonl stake to the cent) lost. Since Dec 4 12:00 AM PT on the API: **25 settled, 0 wins, −$30.91**, all at 8x+.

**Ticket types (lifetime window, increment on section 0v):** 8x+ now 310 settled, 0 hits vs ≈3.60 expected at break-even, −$825.67. 8x–60x band 58 settled, 0 hits vs ≈2.43 expected, −$164.44. Under 8x unchanged (26 tickets, 6 wins, +$8.14). Small safe stacks and singles: no new tickets; still net losers lifetime (section 5). **Every type except under-8x has lost money so far.**

**Why the FW/FX tickets missed (settlement and final-regrade rows):**
- FW2 missed only **Devin Vassell 3+** (SAS@MEM). FW1 missed Vassell 3+ and Jacob Melanson 1+ goal (SEA@SJ); FW3 missed Vassell 3+ and Vince Dunn 1+ goal (SEA@SJ). Vassell 3+ was on all three; it alone sank FW2 only.
- FX1 (final regrade, 6 misses): Wembanyama assists 2+ (SAS@MEM), Arkansas spread 26 (OAK@ARK), Graf 2+ assists, Celebrini 3+ assists, Melanson goal (all SEA@SJ), CHI@PIT over 7.5.
- FX2 (5 misses): DePaul by 21+ (ME@DEP), Graf, Celebrini, Melanson, Dunn (SEA@SJ). FX3 (4 misses): DePaul by 21+, Graf, Celebrini, Dunn.
- **Pattern:** SEA@SJ legs missed together on 5 of 6 FW/FX tickets (2–4 SEA@SJ misses each on FX1–FX3). SEA@SJ sat on 13 of 16 Dec 8 tickets ($18.54, 86% of stake). Almost every one of these legs was `market_fallback` with no model p, so the model never priced them, and the same-game stacking (up to 23 legs in one game) made the joint unpriceable. **What would have avoided it:** require a model p on every leg (the gate), keep SEA@SJ to ≤6 legs per ticket and to ≤2 tickets, and keep the Vassell 3+ and SJ assists props on one ticket rather than all of them.

**cluster_overlap.py 2026-12-08 0.5 (loader fixed this run):** the shared loader in overlap.py requires `placed` + `fills`, but the dec08_hp/pp3.py rows log only `order_id` + `order_status: executed`. cluster_overlap.py now adds every non-paper jsonl row for the date that has legs and a placement marker, de-duplicated by order_id/tag (overlap.py untouched). Result: **16 tickets, $21.68**, leg-level effective bets **13**, game-level effective bets **2** (the 10 B/C/D/H/Q tickets, $11.45; the 6 FW/FX tickets, $10.24). Clusters: FW1+FW2+FW3 one bet ($3.14, 20 legs shared by all); **FX2+FX3 one bet ($4.80, 32 shared legs)**; FX1 alone ($2.30). Policy EV $2.82 on $21.68 (13%); FW/FX carry no calibrated joint, so they add $0 of policy EV. Top per-game kill exposure: **NHL SEA@SJ 13/16 tickets $18.54 (86%)**; CBB MERASU and SUUWASH 6/16 $10.24 (47%); five CBB games 8/16 ≈$8.3 (38%); NBA SAS@MEM 5/16 $7.53 (35%). Shared cores: 20-leg core FW1–FW3 ($3.14), 11-leg core FX1–FX3 ($7.09), 10-leg core FW1+FX1+FX2 ($5.80). Dec 9: 0 tickets so far.

**Same-game D:** no new legs cache, so D stays **1.52** for ruin math (build5-limits estimate 1.30, CI 1.11–1.52; CI upper not yet below 1.5165). Open exposure $0, so 5th-percentile day P&L for open tickets is $0; the Dec 8 day closed at −$21.68, which was the all-lose 5th-percentile outcome.

**Calibration (leg-p recompute, all graded tickets):** unchanged, 71 graded tickets: 3 wins vs 4.06 predicted (P(≤3) = 0.37). Safe stacks 1 win vs 2.96 (P ≤ 0.105); 40+ leg alt 0 vs 0.085 (P(0) = 0.92); other 2 vs 1.01 (P(≥2) = 0.25). The Dec 4–8 tickets add nothing: FW/FX legs have no model p, and the earlier Dec tickets were already counted at 6:06 PM.

**Gate check (section 9), tickets not flagged before:**
- **GATE VIOLATION, unmodeled legs:** FW2 (33 of 36 legs `market_fallback`), FW3 (31 of 34), FX1 (69 of 77), FX2 (47 of 47), FX3 (34 of 34). Gate logged as "market_rank_model_veto_v1 + market_fallback>=0.85" (Grok Bot 5:10/5:11 PM approval; FX adds live_ingame>=0.85 under Blaine's 6:14/6:15 PM redirect). All five are logged `forced_attempt: true`, so the EV label is right. Injury recheck is logged on all five. $1 minimum met. Floor suspended (order 17).
- Same-day: FX1–FX3 took live in-game legs, which Blaine's 6:14/6:15 PM redirect allowed. Noted, not flagged.
- **Advisories (exposure, not failures):** unpriceable joint (>8 legs in one game) on all six: FW1 21 SEA@SJ, FW2 18 SAS@MEM, FW3 17 SAS@MEM, FX1 23 SEA@SJ, FX2 19 SEA@SJ, FX3 9 SEA@SJ. Waived-quote fills under 40% of posted: FW1 28%, FW2 36% (FW3 57%, FX1 43%, FX2 41%, FX3 80%).

**Staking:** $0.11 cash is below the <redacted> minimum stake, so no ticket can be placed until Blaine deposits or something settles (nothing is open). Policy EV stayed below 1.0 on every ticket since Dec 4, so fractional Kelly is $0; once funded, the 10%-of-bankroll rule in SIZING_AND_SCALEUP.md still means 1 × $1 ticket per round at $3–$19.

**Scale-up tracker (since Dec 9):** 0 tickets placed or graded, every Tier 1 and Tier 2 item at 0%. **FLAG: STOP: bankroll under $1 (ruin)**, newly tripped this run (bankroll <redacted> at 8:23 PM, $0.11 now). Per the plan the stop means information-minimum only.

## 0v. Previous update — Tuesday, December 8, 2026, 8:30 PM PT: sizing check and scale-up trigger (live GET at 8:23 PM PT)

Full write-up: `research/risk/SIZING_AND_SCALEUP.md`. Scripts: `sizing_sim.py`, `scaleup_power.py`, `scaleup_tracker.py`.

**Bankroll (live API, 8:23 PM PT):** cash **<redacted>**, open mark **$2.9405**, true bankroll ≈ **$3.05**, down from $15.18 at 6:06 PM. After 6:03 PM five tickets were bought ($9.19 all-in: FW2, FW3, FX1, FX2, FX3). FX1, FX2 and FX3 ($7.09) have lost; FW1–FW3 ($3.14) are open. Lifetime realized **−$2,883.41** on **<redacted>** net deposits (cash + open all-in $3.14 − $2,886.66). With $0.11 cash no ticket can be placed until a deposit or a settlement frees cash.

**Losses, plainly:** every ticket type is still a net loser over its life except tickets under 8x (26 tickets, 6 wins, +$8.14 since Oct 9). Tickets at 8x or more: 307 settled, 0 hits against 3.52 expected at break-even, −$822.53 (95% upper bound on true/implied rate 0.84). The 8x–60x band alone: 55 tickets, 0 hits vs 2.35 expected, −$161.30 (cannot yet rule break-even in or out, but no win). 60x and up: 252 tickets, 0 hits, −$661.23. Dec 4–8: 21 graded tickets, 0 hits, −$26.80.

**Sizing (10x–50x tickets, 12–20 legs, asks ≥ 0.85):**
- Price: expected return per $1 is about **$0.69 at 12–20 legs** ($0.89 at ≤9 legs), counting Kalshi's fee (median 6.9% of cost) and the maker discount (about 26%). Legs hit at their asks overall (1,075 legs, hit/ask 0.994, 95% CI 0.957–1.029) but Dec 4–8 legs are at 0.951 (347 legs, 90% lower bound 0.914).
- Required edge: any true hit rate above the implied 1/M gives positive Kelly. Per leg, a 16-leg ticket at fair ratio 0.69 needs legs to hit **2.35% above the ask** to break even (3.0% for +10%, 3.8% for +25%, 5.0% for +50%); 12 legs 3.1%; 20 legs 1.9%. A $1 ticket is under full Kelly only if the edge is at least (M−1)/bankroll: at 20x, +95% at $20, +127% at $15.
- Measured edge ≤ 0, so full Kelly = $0; any stake is buying information (cost ≈ 31% of stake at today's prices).
- Blaine's 50% under $20 and 25% from $20: not growth rules. At 20x, 25% per round is 3.8x full Kelly at +25% edge (log growth −3.8% per round) and 50% is 7.7x (−22.8%). Ruin by round 200 (start $15 / $20, +25% edge): half in $1 tickets 69% / 61%, his combined rule 95% / 94%, quarter-Kelly 22% / 13%. At break-even every rule is ruined 75–100% of the time by round 200.
- **Recommended while edge is unproven: about 10% of bankroll per round as whole $1 tickets, at least 1 ticket** (1 at $3–$19, 2 at $20–$29), buying only quotes whose fair ratio is 0.85 or higher and logging the rest as paper. Expected bankroll cost per round: half rule 15.5%, 25% rule 7.8%, 10% rule 3.1%.

**Scale-up trigger (count tickets from Dec 9; details and power table in SIZING_AND_SCALEUP.md section 2):**
- **Tier 1** (stake $1 → $2, round cap 15%): ≥60 graded tickets, ≥5 hits, exact Poisson-binomial 90% lower bound on (hit rate / implied rate) ≥ 1.00, ≥600 graded legs in ≥50 games, and leg hit/ask 90% lower bound at or above the ratio the paid prices require.
- **Tier 2** (raise multiples 10–30x → 30–100x, stake to quarter-Kelly of the lower bound): ≥200 tickets, ≥12 hits, 95% lower bound ≥ 1.00, ≥1,500 legs in ≥100 games, leg 95% bound ≥ required ratio, graded P&L > $0.
- **De-scale** one tier: last 60 tickets significantly below break-even (P ≤ 0.10), or a 35% drawdown from peak. **Stop** (information minimum only): ≥100 tickets with P(hits this low | break-even) ≤ 0.05, or bankroll under $1.
- Likely tickets needed (20x tickets): at a true +25% edge Tier 1 median 175 tickets (69% by 600); at +50% median 125 (94% by 600); Tier 2 at +50% median 225 (88% by 600). At the measured price gap (0.69 of break-even) a false Tier 1 pass is 3%.
- **Tracker:** `python3 research/risk/scaleup_tracker.py [--since 2026-12-09]`. Today: 0 tickets since Dec 9, all tiers at 0%. Test on `--since 2026-12-04`: 24 placed, 21 graded, 0 hits (0.41 expected), −$26.80; legs 347 graded, ratio 0.951 vs 1.012 required; tier 0.

## 0y. Previous update — Tuesday, December 8, 2026, 6:06 PM PT (live re-pull, GET only)

**Bankroll (live API):** cash **<redacted>** (/portfolio/balance), open mark **$5.88** (portfolio_value), true bankroll ≈ **$15.18**. Open all-in cost $6.29 (5 tickets). 0 resting orders. Fills 365 (+17 since Dec 4 6 AM), settlements 336 (+15). Historical cutoffs: trades/settlements Oct 9 2026, orders Nov 24 2026 (historical tier 534 fills, 487 event positions, 735 orders).

**Window vs lifetime (side by side):** window realized **−$698.53** (−$683.09 − $15.44 from 15 new settlements, all losses). Lifetime realized **−$2,871.05** (−$2,855.61 − $15.44) on **<redacted>** net deposits (<redacted> deposits − <redacted> deposit fees − <redacted> withdrawals; 253 deposits, incl. $10 on Dec 4 10:19 AM, Dec 8 1:57 PM and 2:50 PM PT). Cash identity: <redacted> + <redacted> open all-in − $2,886.66 = **−$2,871.08**, within 3¢. Ruin and sizing math uses lifetime.

**Since Dec 4: 0 wins in 15 settled tickets (−$15.44).** Dec 4: 7 high-payout tickets (ACa…APa), all lost. Dec 7: 1 ticket (…J7A2Q2TVG, $0.94), lost. Dec 8: 11 tickets, 6 lost (BAa, BBa, BCb, BFa, BGa, CCa), 5 open (CBa, DAa, HAa, QBa, FW1). Every ticket type is still a net loser lifetime; the 40+ leg / high-payout type added −$13.5 since Dec 4 with no hit.

**Jsonl vs API:** all 11 Dec 8 fills and 7 Dec 4 fills match jsonl rows (count and price). No P&L discrepancy.

**Calibration (13 graded Dec 4–8 jsonl tickets):** model joint p predicted 0.20 wins, calibrated joint 0.016, actual 0. P(0 wins | model) ≈ 0.82, so no new evidence either way; the lifetime leg-p recompute in section 6 is unchanged in direction (model raw p overconfident, calibrated p fine). Corrected (policy) EV at fill was below 1.0 on every one of these tickets (0.07–0.55): they were all correctly labeled “forced attempt/high-payout”.

**cluster_overlap.py 2026-12-08 0.5** (10 tagged tickets, FW1 not included by the script): $11.45 all-in, leg-level effective bets 10, **game-level effective bets 1** (all 10 tickets share one game cluster). Policy EV $2.82 on $11.45 (25%). Top per-game kill exposure: CBB 401919052 / 401925110 / 401909802 / 401906786 / 401909509 on 8 of 10 tickets (~$8.3, 73%); NHL SEA@SJ on 7 of 10 ($8.31, 73%). Shared cores: an 8-leg core held by BCb, BGa, CBa ($3.09); a 2-leg core held by BBa, BGa, CBa; a 25-leg core BCb+BGa; an 18-leg core BBa+BGa. **Legs to swap so the next tickets do not all die together:** (1) the 8-leg core in BCb/BGa/CBa is five college-basketball overs (Binghamton@Delaware State o113.5, Illinois@Minnesota o137.5, IU Indianapolis@Kansas State o141.5, Mississippi Valley State@UConn o120.5, Northwestern State@Grand Canyon o122.5) plus three spreads on the favorite (Hofstra over 11.5, DePaul over 46.5, Penn State over 8.5), all at asks 0.91–0.94. Per the Dec 8 5:11 PM order, replace each over with the same game's under at the higher rung (or drop it) and let each of those games sit on one of the three tickets, not all three. (2) The 2-leg core in BBa/BGa/CBa (Belmont@UAB over 21.5 and Mercer@Arizona State over 36.5, NO side) belongs on one ticket only. (3) Five CBB games and SEA@SJ are on 7–8 of 10 tickets ($8.3, 73% of stake): cap any one game at 2 open tickets and fill the gap with legs from games no other ticket holds.

**Open exposure (5 tickets, $6.29 all-in):** CBa $1.06 (58x), DAa $1.05 (78x), HAa $2.09 (52x), QBa $1.03 (283x), FW1 $1.05 (25x). Sum of calibrated joint p ≈ 1% chance that any one hits; **5th-percentile day P&L = −$6.29** (all lose). Swap the legs above so these five do not lean on the same games: no game on more than 2 open tickets, and FW1's 21 SEA@SJ and 13 SAS@MEM legs cut to 6 or fewer per game.

**Gate check (section 9):**
- **FW1 (6:02 PM PT, $1.05): GATE VIOLATION — unmodeled legs.** 39 of 42 legs are `market_fallback` with no model p (gate “market_rank_model_veto_v1 + market_fallback>=0.85”, approved by Grok Bot 5:10/5:11 PM). No model EV or calibrated joint was logged, so it is a forced attempt by definition. It also has **21 legs on SEA@SJ and 13 on SAS@MEM → unpriceable joint** (>8 legs per game), and filled at 28% of posted (advisory: under 40% of posted returns about $0.05 per $1 on policy).
- CBa, DAa, HAa, QBa: labeled forced attempt (corrected EV 0.14–0.55 < 1.0), injury check logged, all legs have model p, $1 minimum met. HAa carries 7 legs in each of UTA@POR and CLE@CHI (advisory: over 6 per game, priceable).
- Floor: Blaine dropped the $1 unbet floor on Dec 8 2:54 PM PT (standing order 17), so funding from full cash is within rules now. Gate updated below.

**Staking:** policy EV is below 1.0 on every ticket placed since Dec 4, so fractional Kelly says $0 on all of them; the $1 minimum is the only reason they are $1. Stay at $1 per ticket. Lifetime −$2,871 on $2,887 deposited: bankroll is ~0.5% of money put in.

## 0w. Previous update — Friday, December 4, 2026, 6:00 AM PT (live re-pull, GET only)

Nothing new. Live: fills 348, settlements 321, resting 0 (all unchanged since 12:05 AM PT). Cash <redacted> from /portfolio/balance, open mark <redacted> from portfolio_value, true bankroll ≈ $1.55. Cash is still below the <redacted> unbet floor, so no ticket can be funded until Blaine deposits. `cluster_overlap.py 2026-12-04 0.5`: 0 tickets, $0.00 stake, 0 leg-level and 0 game-level effective bets, no per-game kill exposure, no shared cores. No new jsonl rows for Dec 4 (only Dec 3 fill/settlement/regrade rows). Historical cutoffs moved to trades/settlements Oct 5 2026 and orders Nov 20 2026 (historical tier: 534 fills, 487 event positions, 705 orders). Lifetime and window P&L, calibration, and same-game record unchanged from §0z.

## 0z. Previous update — Friday, December 4, 2026, 12:05 AM PT (live re-pull, GET only)

**Dec 3 result: 0 of 30 tickets won.** All 30 Dec 3 floor-test tickets settled between 5:38 PM and 7:48 PM PT Dec 3 with $0 revenue (27 new settlements since 6:05 PM; live settlements 321, fills 348 unchanged, 0 resting). Day loss **−$31.46** all-in (live fills: $31.4636 on 30 tickets). Expected wins on the calibrated joint were 0.835 (0.75 of that from QDa alone, the 2-leg 1.35x ticket); P(0 wins) ≈ 0.24 under independence, higher with game clustering (29 of 30 tickets were one game-level bet). So the 0-for-30 is not surprising, and not evidence of a broken model by itself.

**By floor (jsonl model_floor; misses from the final regrade rows):**
| Floor | Tickets | All-in | Expected wins | Wins | Legs missed per ticket |
|---|---|---|---|---|---|
| 70% | 5 | $5.21 | 0.013 | 0 | QPa 4, QVa 6, QXa 2, GFa 5, GJa 9 (GJa unpriceable joint) |
| 75% | 15 | $15.69 | 0.037 | 0 | QNa 5, QRa 2, GAa 6, HAa 9, PBa 6, QAa 6, RBa 7, RDa 6, RFa 7, RHa 6, TDa 7, TFa 7, VAa 9, VCa 9, WAa 9 |
| 80% | 4 | $4.22 | 0.748 | 0 | QDa 1, GCa 4 (unpriceable joint), HCa 5, IBa 3 |
| 85% | 6 | $6.34 | 0.038 | 0 | Bd 3 (NHL pts-NO ≥0.90 breach, counted separately), JAa 2, MAa 2, MFa 2, MGa 2, SAa 2 (one 19-leg core = one bet) |

**Leg-level calibration on Dec 3 (390 distinct legs, deduped by ticker+side):** 61 missed vs 64.1 expected from ask and 70.4 from cal_p. By ask bucket: <0.75 hit 74.0% (n=50, exp 68.8%); 0.75–0.80 78.6% (n=56, exp 77.0%); 0.80–0.85 80.8% (n=73, exp 82.6%); 0.85–0.90 86.8% (n=129, exp 87.3%); ≥0.90 93.9% (n=82, exp 92.0%). Legs were priced about right; one day, legs not independent across tickets, so no P-value is claimed beyond "consistent with the asks". The tickets lost because 15–53-leg joints have tiny joint p, not because legs underperformed.

**Bankroll (live):** cash **<redacted>** (/portfolio/balance), open mark **$0.90** (portfolio_value; only Blaine's Q5COT2EIU, $0.9726 all-in). True bankroll ≈ **$1.55**. Cash is **below the <redacted> unbet floor**, so under checklist item 9 the allowed new tickets today = **0** (min(6, floor((0.6496 − 1)/1.06)) < 0). The Dec 4 20-ticket grid cannot be funded without a deposit.

**Window vs lifetime (side by side):** window realized **−$683.09** (−$651.63 − $31.46). Lifetime realized **−$2,855.61** (−$2,824.15 − $31.46) on **<redacted>** net deposits (<redacted> deposits − <redacted> deposit fees − <redacted> withdrawals; 250 deposits, 14 applied withdrawals). This includes the third Dec 3 <redacted> deposit at 4:02 PM PT (+$9.80), which the 6:05 PM run only inferred. Identity: $0.6496 + $0.9726 − $2,857.26 = **−$2,855.64**, within 3¢. No jsonl-vs-API discrepancy: 30 jsonl tickets match 30 live fills and 30 $0 settlements.

**Ticket types:** every type is a lifetime net loser. The Dec 3 forced 40+-leg/high-multiple set added −$31.46; small safe stacks unchanged since Dec 2.
**Exposure / clusters:** `cluster_overlap.py 2026-12-04 0.5` → 0 Dec 4 tickets, $0 at risk. Dec 3 rerun unchanged: 30 tickets = 15 leg-level / **2 game-level** bets; WSH@EDM on 27/30 ($28.31, 90%); policy EV $9.36 on $31.46 (30%), realized $0.
**Same-game (true key):** 2 of 72 (exp 3.30), D = 1.5165 (legs cache does not yet include Dec 3). **Build5-limits check (Dec 4, 5:40 AM PT):** one rung per market group and at most 2 same-side legs per player gives D = 1.30, 95% game-bootstrap CI 1.11–1.52 (old definition 1.5165, CI 1.30–1.74). The CI still touches 1.52, so **1.52 is kept as the conservative value**; best estimate for build5-style tickets is about 1.3 (about 1.1 on only the NBA/NHL props and college basketball build5 can place). See section 11 note.
**Staking:** no proven edge; Kelly at a ~$1.55 bankroll is <redacted>. Keep $1 stakes; do not scale.
**Flags:** (1) cash under the $1 floor, carried from Dec 3 evening — no new ticket is allowed until a deposit; (2) no new gate violations (no tickets since 6:05 PM PT Dec 3).

## 0y. Previous update — Thursday, December 3, 2026, 6:05 PM PT (live re-pull, GET only)

**Bankroll:** cash **<redacted>** (/portfolio/balance) is BELOW the <redacted> unbet-cash floor. Open mark **$29.40** (portfolio_value). True bankroll (cash + open mark) = **<redacted>**. Fills 348 (+ since noon), settlements 294 (+1), no resting orders.
**Exposure (cluster_overlap.py, 0.5):** 30 Dec 3 tickets, $31.46 all-in = **15 effective bets**. Day policy EV **$9.36 on $31.46 (30%)**, policy P&L -$22.11. Biggest cluster: 11 tickets / $11.50 (PBa,QAa,RBa,RDa,RFa,RHa,TDa,TFa,VAa,VCa,WAa), policy EV $3.01. Second: 6 tickets / $6.34 (Bd,JAa,MAa,MFa,MGa,SAa), policy EV $1.13. GCa/GJa carry >8 legs in one game: unpriceable joint.
**Window vs lifetime:** not fully recomputed this run (lifetime figure inferred from identity, about -$2,825 on roughly <redacted> net deposits, includes about two further <redacted> deposits implied by cash flow; verify at next full pull). Every ticket type remains a lifetime net loser.
**Same-game (true key):** 2 of 72 (exp 3.30), D=1.5165.
**Flags:** cash under $1 floor after funding 30 tickets (gate violation: tickets must be funded only from cash above floor). Per-ticket EV at fill/leg checks for new tickets not re-audited this run.

## 0x. Previous update — Thursday, December 3, 2026, 12:05 PM PT (live re-pull, GET only)

**What changed since 6:05 AM PT:** one <redacted> deposit at 10:15 AM PT ($0.20 fee, +$9.80 net). Seven new $1 tickets were filled from 10:21 to 10:42 AM PT, costing $7.3025 all-in. These are the Dec 3 leg-floor tests (85/80/75/70%). No new settlements, no resting orders, no withdrawals. Cash identity: <redacted> + <redacted> − $7.3025 = **$15.0107**, which matches `/portfolio/balance` to the cent.

**Bankroll now:** cash **<redacted>** (`/portfolio/balance`) + open mark **$7.7851** (`portfolio_value`, 8 open tickets: the 7 new ones plus Q5COT2EIU) = **true bankroll ≈ $22.80**, above the $1 floor. Open exposure is $8.28 all-in ($7.3025 new + $0.9726 Q5COT2EIU).

**Window vs lifetime (side by side):** window realized is **−$651.63** (unchanged; 293 live settlements). Lifetime realized is **−$2,824.15** (unchanged) on **<redacted>** net deposits (<redacted> deposits − <redacted> deposit fees − <redacted> withdrawals). Identity: $15.0107 + $8.2751 open all-in − $2,847.46 = **−$2,824.17**, within 2¢. No jsonl-vs-API discrepancy: all 7 jsonl rows match the live fills (count, price, fee). Every ticket type is still a net loser lifetime. Calibration (section 6) is unchanged because nothing new was graded. Same-game record (true key) is **2 of 72** (exp 3.3044), D = 1.5165.

**The 7 new tickets (all labeled "forced attempt", corrected EV < 1):**

| Tag | Floor | Legs | Mult (all-in) | Corrected EV | Exp. misses | Max legs/game | Asks < 0.825 | NHL pts NO at ask ≥ 0.90 | Injury check flag |
|---|---|---|---|---|---|---|---|---|---|
| Bd | 85% | 53 | 155.8x | 0.044 | 6.57 | 5 | 0 | **15** | true |
| QDa | 80% | 2 | 1.35x | 0.982 | 0.27 | 1 | 1 (0.82) | 0 | false |
| QNa | 75% | 22 | 467.3x | 0.351 | 4.61 | 3 | 22 | 0 | false |
| QPa | 70% | 15 | 194.8x | 0.316 | 4.03 | 3 | 15 | 0 | false |
| QRa | 75% | 24 | 116.9x | 0.369 | 4.43 | 3 | 23 | 0 | false |
| QVa | 70% | 26 | 549.8x | 0.426 | 6.11 | 3 | 16 | 0 | false |
| QXa | 70% | 24 | 77.9x | 0.533 | 4.50 | 3 | 5 | 0 | false |

**Checklist flags (section 9):**
1. **Bd fails the NHL points NO block.** It has 15 NHL points NO legs at ask 0.90–0.91 (Toffoli, Zuccarello, Marchment, Aho, Tage Thompson, Jack Hughes and others), and it is logged as `outside_risk_gate: false`. Its corrected EV is 0.044 per $1.
2. **Per-game ladder cap broken.** Six ladder tickets share NHL games. WSH–EDM is on all six (about $6.25 of ladder cash), and UTA–VGK, NJ–OTT, CBJ–CAR, FLA–TOR, SJ–NYR and one CBB game are on five each (about $5.20). The cap is $2 per game. One bad NHL game can kill most of the set at once.
3. **Daily ladder cap exceeded:** 7 tickets and $7.30 of cash, against a cap of 6 tickets and $6.50. Cash stayed well above the $1 floor ($13.61 + $1.40 after the set).
4. **Outside the ask gate (expected, since these are floor tests):** QNa, QPa, QRa, QVa and QXa use legs as low as ask 0.57–0.70. QDa has one leg at ask 0.82. Bet Placer flagged these itself (`outside_risk_gate: true`).
5. **Injury check:** `binding_injury_check` is false on 6 of 7. The legs do carry an ESPN injury snapshot from 10:30 AM PT. NHL goalies and lineups are not independently confirmed, and NCAAB has no injury feed.
6. **Passed:** $1 stakes, no unmodeled legs, no NBA PRA legs, no ticket over 6 legs in one game.

**Same-game risk on today's set** (beta-binomial, D = 1.5165, leg p = min(cal p, ask), 20k sims): the 5th-percentile day P&L is **−$7.30** (every ticket lost), the median is −$5.88, and the mean is −$3.29. P(all 7 lose) ≈ 30%. QDa (1.35x) is the most likely winner.

**Ladder for the rest of today:** today's ladder is already used (one ladder per day). Cash would allow min(6, floor((15.0107 − 1)/1.06)) = 6 tickets tomorrow. Staking: no proven edge, so fractional Kelly on a ~$23 bankroll is still below the $1 minimum. Keep $1 stakes and do not scale.

---

## 0a. Previous update — Thursday, December 3, 2026, 6:05 AM PT (live re-pull, GET only)

**What changed since 12:05 AM PT:** one <redacted> deposit at 3:57 AM PT ($0.20 fee, +$9.80 net). No new fills, settlements, resting orders, or withdrawals. The live fill count going 320 → 318 is the live window aging out old fills, not a change in money.

**Bankroll now:** cash **<redacted>** (`/portfolio/balance`) + open mark **$0.90** (`portfolio_value`; Q5COT2EIU, Blaine's) = **true bankroll ≈ $13.41**, above the $1 unbet floor.

**Window vs lifetime (side by side):** window realized **−$651.63** (unchanged). Lifetime realized **−$2,824.15** (unchanged) on **<redacted>** net deposits (<redacted> deposits − <redacted> deposit fees − <redacted> withdrawals). Cash identity: <redacted> + <redacted> open all-in − $2,837.66 = **−$2,824.17**, within 2¢ of the ticket union.

**Ladder (item 9):** min(6, floor((12.5132 − 1)/1.06)) = **6 tickets** allowed today (the full 50x–1000x ladder), max $2 ladder cash per game, each ticket labeled with model EV. Every ticket type is still a net loser lifetime. Stakes stay at $1: with no proven edge, Kelly on a ~$13 bankroll is below the $1 minimum, so $1 is already over-Kelly for any ticket with EV ≤ 1.

**Checklist:** no new tickets since the Dec 2 set, so nothing new to check.

---

## 0b. Older update — Thursday, December 3, 2026, 12:05 AM PT (live re-pull, GET only)

**What changed since the last full update (12:01 PM PT Dec 2):** two <redacted> deposits (1:48 PM and 4:01 PM PT, $0.20 fee each, +$19.60 net). 18 new $1 "forced attempt/high-payout" fills (2:51–5:18 PM PT). All 18 settled NO (6:26–8:38 PM PT). No fills since 5:18 PM PT, no resting orders, no withdrawals. The live `/portfolio/settlements` count went from 276 to 293 (17), not 18. Per-ticket settlements for all 18 are present and the cash identity closes, so this is a live-tier window count quirk, not missing money.

**Bankroll now:** cash **<redacted>** (`/portfolio/balance`) + open mark **$0.909** (`portfolio_value`; 1 open ticket, Q5COT2EIU, Blaine's, unchanged) = **true bankroll ≈ $3.62**. That is above the new **$1 unbet floor** (Blaine, Dec 2 10:41 PM PT). Under checklist item 9, today's ladder can fund **1 ticket**: min(6, floor((2.7132 − 1)/1.06)) = 1, the 50x rung.

**Window vs lifetime (side by side):** live-window realized is **−$651.63** (was −$632.68; Dec 2 day −$18.95). Historical tier is −$2,172.53 (unchanged). **Lifetime realized is −$2,824.15** on **<redacted>** net deposits (<redacted> deposits − <redacted> deposit fees − <redacted> withdrawals). Cash identity: <redacted> + <redacted> open all-in − $2,827.86 = **−$2,824.17**, matching the ticket union within 2¢. No jsonl-vs-API P&L discrepancy: the jsonl `results_grading_20261202` rows match live settlements on all 18.

### Dec 2 tickets: 0 of 18, −$18.95 all-in

| Ticket | Placed PT | Legs | All-in mult | All-in cost | Exp misses | Cal EV at fill (corrected) | Ask EV | Result | Note |
|---|---|---:|---:|---:|---:|---:|---:|---|---|
| Ab `…N36KKBWTX` | 14:51 | 9 | 72x | $1.0598 | 3.46 | 0.82 | 0.90 | lost |  |
| Bb `…VSDUURBIS` | 15:16 | 12 | 97x | $1.0565 | 4.19 | 0.64 | 0.82 | lost |  |
| Eb `…V5TQVFB32` | 15:51 | 18 | 668x | $1.0585 | 5.94 | 0.48 | 0.50 | lost |  |
| Cb `…3GY223V46` | 15:55 | 14 | 199x | $1.0450 | 4.22 | 0.65 | 0.65 | lost | same 14-leg combo filled 3x (launcher bug) |
| Cb `…JBUKXNIWC` | 15:56 | 14 | 223x | $1.0583 | 4.19 | 0.73 | 0.72 | lost | same 14-leg combo filled 3x (launcher bug) |
| Cb `…AO3FAQLI7` | 15:56 | 14 | 217x | $1.0600 | 4.22 | 0.71 | 0.71 | lost | same 14-leg combo filled 3x (launcher bug) |
| Fa `…LDYY4NU7P` | 15:57 | 15 | 668x | $1.0585 | 5.34 | 0.50 | 0.52 | lost |  |
| Ma `…JEWRYLDZK` | 16:09 | 40 | 183x | $1.0514 | 3.14 | 0.31 | 0.67 | lost | stored cal_EV 6.87 was a build2.py bug; corrected |
| Sa `…BUO5IEGLK` | 16:14 | 29 | 584x | $1.0081 | 5.03 | 0.29 | 0.48 | lost | stored cal_EV 2.25 was a build2.py bug; corrected |
| Ta `…OHTYIPEPY` | 16:15 | 18 | 668x | $1.0585 | 4.71 | 0.36 | 0.52 | lost | stored cal_EV 2.76 was a build2.py bug; corrected |
| Va `…L5UY2O34D` | 16:17 | 24 | 719x | $1.0531 | 5.44 | 0.11 | 0.18 | lost | stored cal_EV 1.47 was a build2.py bug; corrected |
| Xa `…RHIBIDLEM` | 16:21 | 13 | 72x | $1.0598 | 2.96 | 0.67 | 0.86 | lost | stored cal_EV 2.35 was a build2.py bug; corrected |
| Ya `…RGAIFFJ6L` | 16:21 | 10 | 101x | $1.0542 | 3.05 | 0.76 | 0.86 | lost | stored cal_EV 2.64 was a build2.py bug; corrected |
| Za `…LF6EX55QB` | 16:22 | 9 | 72x | $1.0598 | 2.96 | 0.69 | 0.88 | lost | stored cal_EV 1.97 was a build2.py bug; corrected |
| AAa `…4PUFC3G6W` | 16:39 | 50 | 36x | $1.0587 | 4.17 | 0.46 | 0.85 | lost |  |
| BBa `…GE4ECEKFG` | 16:40 | 60 | 445x | $1.0355 | 7.17 | 0.20 | 0.58 | lost |  |
| CCa `…C3NKZCER7` | 17:12 | 16 | 5x | $1.0590 | 1.96 | 0.62 | 0.92 | lost |  |
| LLa `…MXN4FWPPZ` | 17:18 | 51 | 334x | $1.0584 | 7.84 | 0.06 | 0.13 | lost |  |

- **Expected wins** (corrected calibrated joints): **0.19**; fill-implied: 0.32. P(0 of 18) = 0.82 (cal) / 0.71 (fill). Losing all 18 was the likely outcome and does not by itself show a model failure. Cb's three copies are one bet, so the honest count is 16 distinct tickets.
- **Ticket types:** 4 were 40+ leg alt parlays (Ma 40, AAa 50, LLa 51, BBa 60): 0 of 4, **−$4.20**. That bucket has still **never won** on the live API. The other 14 were 9–29 leg high-payout tickets (other-parlay bucket): 0 of 14. No safe stacks or singles were placed Dec 2. Safe stacks stand at 23 tickets, 4 wins, −$19.87 (unchanged since Dec 2 12:05 AM).
- **Calibration, incremental:** this adds the Dec 1 and Dec 2 tickets to the §6 71-ticket leg-p set, using their logged calibrated joints (Dec 2 values corrected). Result: 95 tickets, 4 wins vs 6.14 expected, Poisson P(≤4) = 0.27. Dec 1 and Dec 2 alone: 24 tickets, 1 win vs 2.08 expected, P(≤1) = 0.27. Neither is a significant miss. The p-values assume independence; same-game overlap (D≈1.5) makes them less decisive. A full leg-level rebuild of §6 is still pending.

### Checklist violations on the Dec 2 set (flagged)

1. **EV below 1.0 on all 18 big tickets** (corrected cal EV 0.06–0.82; ask EV 0.13–0.92). They were labeled "forced attempt/high-payout", which Blaine's 4:35 PM PT order allows, but none clears item 1.
2. **Seven tickets were logged with cal EV above 1 (1.47–6.87) because build2.py wrote raw model p as calibrated p.** Results grading corrected them to 0.11–0.76 (correction 428fbac93). Any placer relying on stored cal_EV would have been misled. Served paths must use models/serve_cap.py.
3. **Duplicate fills:** the same 14-leg Cb combo filled three times (launcher bug), putting $3.17 on one bet. This breaks "distinct tickets, never near-duplicates" (Dec 2 4:35 PM PT order).
4. **Per-game concentration:** about $14.72 of the $18.95 rode on ORL–DAL, and about $13.67 each on CHA–BOS, IND–ATL and LAL–NOP. That is about 7× the $2/game ladder cap (item 9, added at 10:35 PM PT, after these fills) and broke item 8 as it was written at the time.
5. **Floor:** the set took cash from about <redacted> to <redacted>, under the <redacted> floor in force until 10:41 PM PT. I found no override from Blaine for this set. It would be fine under the new $1 floor.
6. **CCa (16 legs, about 5x)** had 1.96 expected misses. It was labeled high-payout, not safe, so item 2 does not strictly apply, but it was not a "safe" build.
7. 18 tickets in a day is 3× the 6-ticket ladder cap in item 9. Item 9 was written after this set, so this is a note for today, not a retroactive violation.

**5th-percentile day P&L for today's allowed set (1 ticket, $1.06):** −$1.06. With one ticket there is no same-game clustering to model. If more cash arrives and six tickets go out, the 5th percentile is −$6.36 (all six lose) under any D, because P(all six lose) is about 0.8–0.9 for 50x–1000x rungs.

**Staking:** unchanged. Fractional Kelly on every Dec 2 ticket is $0 (EV < 1). At a $3.62 bankroll, a $1 minimum stake is about 28% of bankroll per ticket. Each ladder ticket priced below its cost (EV < 1), so it is a forced attempt, not a sized edge bet. To make the next ticket win more often: cut legs until the joint is priceable, keep only legs at calibrated p of 0.80 or higher, and put each game on no more than one or two tickets, so one bad game cannot sink the whole set.

## 0c. Older update — Wednesday, December 2, 2026, 12:05 AM PT (live re-pull, GET only)

**What changed since 6:05 PM PT Dec 1:** all six Dec 1 tickets settled (live `/portfolio/settlements` 270 → 276). No new fills (302), no resting orders, no new deposits (245) or withdrawals, cutoffs unchanged.

| Ticket | Result | Model (cal) joint | Exp misses | Actual misses | Losing leg(s) (live market results) |
|---|---|---:|---:|---:|---|
| T3a `…7GL3BFDWF` (6-leg safe) | **WON**, paid $1.89 | 0.529 | 0.67 | 0 | — |
| T1a `…VO3BHZ4WH` (6-leg safe) | lost | 0.660 | 0.31 | 1 | MIN Dosunmu 10+ pts (MINPOR) |
| T2a `…DZC6HKOSV` (6-leg safe) | lost | 0.676 | 0.40 | 1 | MIA Adebayo 10+ pts (ATLMIA) |
| H50 `…ETZWH56EH` (8 legs) | lost | 0.0112 | 3.40 | 2 | LAC Struss 2+ 3PM (LACPHX), UTA J. Green 5+ pts (UTAGSW) |
| H100 `…JEEKWAUPH` (12 legs) | lost | 0.0053 | 4.51 | 5 | LAC D. Jones 1+ 3PM, UTA J. Green 1+ 3PM, DAL Robertson 1+ pt, ANA Gauthier 1+ pt, MIN Eriksson Ek 1+ pt |
| H250b `…XDUSLH3HR` (11 legs) | lost | 0.0015 | 5.51 | 3 | LAC D. Jones 4+ reb, DAL Hintz 1+ pt, LAK Fiala 1+ pt |

- **Day result:** $1.89 back on $6.1659 all-in = **−$4.28**. Model-expected day P&L was −$0.84 to −$1.36; 5th-percentile −$6.17. Bad but inside the modeled range (not a tail event).
- **Safe stacks:** 1 of 3 hit vs 1.87 expected (P(≤1 hit) ≈ 0.32 under the model, independent games — not significant). Misses 2 vs 1.38 expected. Both losers died on a single **player-points floor (10+)** leg.
- **High-payout tickets:** 10 misses vs 13.42 expected — fewer misses than the model predicted, but still 0 of 3, as expected at joints of 0.2–1.1%.
- **Same-game clustering:** LACPHX and UTAGSW legs missed on all three high-payout tickets (they were on 5 of 6 tickets). The safe stacks that lost died on other games (MINPOR, ATLMIA); T3a, which also had LACPHX/UTAGSW legs, won. Same-game record recomputed from cache: still **2 of 72** true-key same-game-group tickets (exp 3.30), D = 1.5165 (cache does not yet include Dec 1 tickets).

### Bankroll now (12:05 AM PT Dec 2)

| Measure | Amount |
|---|---:|
| Available cash (API `balance_dollars`) | **<redacted>** — **below the ~<redacted> floor** |
| Open mark (API `portfolio_value` 90¢; Q5COT2EIU, Blaine's 12-leg NFL, Dec 6–7) | $0.90 |
| Open all-in cost | $0.9726 |
| **True bankroll (cash + mark)** | **<redacted>** |
| True bankroll (cash + all-in cost) | <redacted> |

**Window vs lifetime (side by side):** live-window all-in realized **−$632.68** (was −$628.40); historical tier **−$2,172.53** (unchanged); **lifetime realized −$2,805.20** on **<redacted>** net deposits. Cash identity: <redacted> + <redacted> − $2,808.26 = **−$2,805.22**, matching the ticket union within 3¢. No jsonl-vs-API discrepancy beyond that.

**Ticket types (live window, updated):** small safe stacks **23 tickets, 4 wins (17.4%), staked $59.05, −$19.87 — still losing money**. 40+ leg alt parlays unchanged: 28 tickets, 0 wins, −$60.58. Singles unchanged: −$0.01. "Other" parlays (8–39 legs) now 91 settled, 2 wins, staked $178.04, **−$165.32**. Calibration sample unchanged except +6 graded tickets (1 win vs 1.88 expected on the six) — no change to the §6 conclusions.

**Data note:** live-tier and historical-tier fills now overlap on two Oct 1 PT tickets (`…90D630B9E03`, `…D02F86A98D2`; historical fills 528 → 530). Any union must dedupe by fill/ticket; the cash identity above confirms no double count in these figures.

**Staking:** with $2.07 cash and a $1 minimum, any one ticket is ~48% of free cash and ~34% of true bankroll — far above even full Kelly for every ticket type with a proven record (none has positive realized P&L). Quarter-Kelly at the model's best stated edge (safe-stack cal EV 0.98, i.e. negative) says **stake $0**. Placing anything now would also break the ~$3 floor unless Blaine overrides again.

---

## 1. Live bankroll (6:05 PM PT Dec 1 — superseded by §0)

| Measure | Amount | What it is |
|---|---:|---|
| Available cash | **<redacted>** | API `balance_dollars` (all in shard 1). **Below the ~$3 floor.** |
| Open position mark | **$6.79** | API `portfolio_value` 679 cents, 7 open tickets. |
| Open all-in cost | **$7.1385** | Six Dec 1 tickets $6.1659 + Q5COT2EIU $0.9726 (premium + fees). |
| **True bankroll (cash + mark)** | **<redacted>** | What the account is worth right now. |
| True bankroll (cash + all-in cost) | <redacted> | |

Cash identity still closes: <redacted> + <redacted> − <redacted> net deposits = **<redacted>** lifetime, matching the ticket-union −$2,800.92 within 3¢. Nothing has settled since noon, so lifetime realized P&L and all §3 figures are unchanged.

**Window vs lifetime (side by side):** live-window all-in realized **−$628.40**; historical tier **−$2,172.53**; lifetime realized **−$2,800.92** on <redacted> net deposits (fees ≈ $246.36 lifetime). Sizing and ruin use lifetime.

## 2. Open exposure (7 tickets, $7.14 all-in)

| Ticket | Legs / games | All-in | Pays | Model (cal) joint | cal EV | Exp misses | Label |
|---|---|---:|---:|---:|---:|---:|---|
| T2a `…DZC6HKOSV` | 6 / ATLMIA, MEMPHI, NYKCHI | $1.0149 | $1.47 | 0.676 | 0.979 | 0.40 | forced attempt (Blaine 3:37 PM) |
| T1a `…VO3BHZ4WH` | 6 / LACPHX, MINPOR, UTAGSW | $1.0145 | $1.51 | 0.660 | 0.982 | 0.31 | forced attempt |
| T3a `…7GL3BFDWF` | 6 / INDCLE, LACPHX, UTAGSW | $1.0178 | $1.89 | 0.529 | 0.982 | 0.67 | forced attempt |
| H50 `…ETZWH56EH` | 8 / LACPHX, UTAGSW, MINPOR, VGKLA | $1.0357 | $64.59 | 0.0112 | 0.699 | 3.40 | forced / high-payout (Blaine 5:36 PM) |
| H100 `…JEEKWAUPH` | 12 / 6 games | $1.0491 | $112.76 | 0.0053 | 0.574 | 4.51 | forced / high-payout |
| H250b `…XDUSLH3HR` | 11 / same 6 games | $1.0339 | $311.76 | 0.0015 | 0.461 | 5.51 | forced / high-payout |
| Q5COT2EIU | 12 NFL spreads Dec 6–7 | $0.9726 | $454.54 | — | — | — | Blaine's own |

Fills, contracts and costs verified on live `/portfolio/fills` and `/positions`; legs, cal p and EV from jsonl rows 572–577 and LEDGER.md.

**Cash at risk per game (Dec 1 tickets):** LACPHX $5.15, UTAGSW $5.15, MINPOR $4.13, VGKLA $3.12, DALSEA $2.08, MINANA $2.08, INDCLE / MEMPHI / NYKCHI / ATLMIA ≈ $1.01 each. **LACPHX and UTAGSW each sit on 5 of 6 tickets, about 74% of the account.** A bad night in either game can kill most of today's book at once.

**Correlated day outcome (Gaussian copula per game, ρ 0–0.12 ≈ D 1.5, cal p, 200k sims):** expected day P&L −$0.84 to −$1.36; **5th-percentile day P&L −$6.17 (every ticket loses)**; P(all six lose) ≈ 5%; P(at least one safe stack hits) ≈ 95%. These use the model's cal p. Blindspots' finding that NBA 85–97¢ YES favorites hit below their ask means the real numbers are probably worse.

### Checklist review of the six Dec 1 tickets
- **Floor:** cash after was <redacted> after T1a–T3a (floor kept), then **$0.1763** after H50/H100/H250b. LEDGER says this set had a one-time floor exception from Blaine, relayed by Grok Bot. Logged as an exception, not a breach. But the account now has no free cash, and any new ticket needs a deposit or a settlement first.
- **EV bar:** all six are below model EV 1.0 at the fill. Big tickets have cal EV 0.46–0.70 (shrunk 0.47–0.56); safe stacks are at 0.98. All are labeled "forced attempt" and gave their EV, as the Nov 30 order requires. These tickets had negative expected value at the fill (cal EV 0.46–0.70) and the 0–6 wins so far fit that. They are not edge bets. To lift the next set: drop the lowest-ask legs first, cut the leg count (each leg removed raises the fair ratio), and put each game's legs on no more than two tickets.
- **Safe stacks, expected misses < 1:** pass (0.31 / 0.40 / 0.67).
- **Injury check:** done at entry (official NBA PDF + ESPN; ESPN only for NHL). **No unmodeled legs:** every leg has a model p. **$1 minimum:** pass. **Pregame only:** LEDGER says yes.
- **Per-game cap:** **fails in spirit.** No dollar cap is written down, but $5.15 of $6.97 rides on each of two games.

## 2b. Staking (fractional Kelly)
With true bankroll about $7 and a $1 minimum, each ticket is about 14% of the account. Kelly sizing for any ticket with EV < 1 is **$0**, and all six of today's tickets are below 1. At a $7 bankroll, fractional Kelly cannot place even one $1 ticket unless EV at the fill is well above 1. A 300x ticket at ¼-Kelly needs EV around 1.4 or better before $1 is justified. Every ticket placed at EV < 1 is a deliberate spend from the bankroll, not compounding.

## 3. Window P&L and lifetime realized P&L (side by side)

Kalshi has moved older account data to a **historical tier**. A live `GET /trade-api/v2/historical/cutoff` at 3:31 AM PT Dec 1 returned:

- `trades_created_ts` and `market_settled_ts`: **2026-10-02T00:00:00Z** (Oct 1, 5:00 PM PT)
- `orders_updated_ts`: **2026-11-17T00:00:00Z**
- `market_positions_last_updated_ts`: **2026-10-02T00:00:00Z**

Fills and settlements from before that trade/settlement cutoff must be read from `/historical/fills` and `/historical/positions`, not from `/portfolio/*`. The cutoff moves. The Sep 24, 2026 combo `…-68983F1FB46` (all-in −$0.9945) was still in `/portfolio/settlements` at 9:44 PM PT Nov 30 and is gone from that endpoint now; it is in the historical positions. That is the cutoff at work, not a missing ticket.

**Method (unchanged):** ticket-level cash flows. Settlement `revenue` is in cents (payout dollars = revenue / 100). Mid-flight closes of long YES parlays are booked at the fill’s yes price, not at the no-price notional. Historical positions use Kalshi’s `realized_pnl_dollars` **minus** `fees_paid_dollars` for an all-in figure: the API realized field does not include fees (example: the Sep 24 ticket has realized −$0.93 and fees $0.0645, which matches the all-in −$0.9945 from the earlier settlement record).

| | Live window (still in `/portfolio`) | Historical tier (`/historical`) | Lifetime (union, no double count) |
|---|---:|---:|---:|
| What | Tickets still in live fills/settlements as of 3:31 AM PT Dec 1 | Settled event positions handed off to the archive | Historical all-in + current live window |
| Count | 270 settled or closed tickets (12 wins among the original 271-ticket set, minus the Sep 24 ticket that moved) | **484** event positions (485 markets, 528 fills, 6 winning events) | 754 closed events/tickets + 1 still open |
| Staked / traded | $835.61 all-in | $4,659.75 traded | — |
| Realized P&L (API field, before fees, historical only) | — | **−$1,991.26** | — |
| Fees | $65.02 (from the typed live-window fills, excluding Sep 24) | **$181.27** | ~$246.36 |
| **All-in realized P&L** | **−$628.40** | **−$2,172.53** | **−$2,800.92** |
| Wins | 12 in the Nov 30 271-ticket set (the moved Sep 24 ticket was a loss) | 6 events, +$350.90 of the API realized field | — |

The **Nov 30 9:44 PM PT window figure of −$629.39 on $836.60** (271 tickets, 12 wins) is still the right description of that snapshot. It included the Sep 24 ticket (−$0.9945) that has since moved into the historical tier. Current live-window all-in is −$629.39 − (−$0.9945) = **−$628.40**. Do not add −$629.39 and −$2,172.53: that would double-count the $0.99 ticket and overstate the lifetime loss by that amount.

**Lifetime vs deposits (the cash identity):**

- Lifetime deposits: <redacted> gross − $59.00 fees = $3,204.54 net (245 applied).
- Applied withdrawals: <redacted> (14). **Net capital in: $2,808.26.**
- Ticket-union all-in realized: **−$2,800.92**.
- Cash + open all-in − net deposits: <redacted> + $0.9726 − $2,808.26 = **−$2,800.95** (within 2 cents of the ticket union).
- Cash + mark − net deposits: <redacted> − $2,808.26 = **−$2,801.02**. This folds in a $0.07 unrealized mark-to-market dip on the open Q5COT2EIU ticket (mark $0.90 vs $0.9726 all-in).

So the book has realized about **−$2,801** and has **<redacted>** of net deposits. Almost the entire deposited capital is gone; the $7.24 true bankroll is what is left, plus one open $0.97 ticket. This is the number to use for ruin and sizing, not the live-window −$628 / −$629.

By month in the *live window only* (as originally computed, including Sep 24): Sep −$21.98 (2 tickets); Oct −$380.09 on $440.32 staked (3 wins); Nov −$221.51 on $368.49 staked (9 wins, including mid-flight closes). Nov 30 realized remains A14 + BIG44, **−$3.7420**.

### Historical-tier labels (manual vs bot)

Each of the 484 historical event positions is labeled in `research/risk/historical_events_labeled.json`. **None of them are used for model calibration in this report.** The 478 unlabeled events stay out of any hit-rate or p-product table until they have a receipt or a clear owner.

| Label | Events | Wins | Realized (before fees) | Fees | All-in P&L | Rule |
|---|---:|---:|---:|---:|---:|---|
| **manual** (Blaine’s own) | 6 | 2 | −$371.19 | $41.09 | **−$412.28** | High-confidence named markets, placed as Kalshi *market* orders with no `client_order_id`. |
| **bot** | 0 | 0 | $0 | $0 | $0 | Would require a local receipt, pipeline jsonl source, or script log. Local receipts start Oct 21, after this cutoff. |
| **unlabeled** | 478 | 4 | −$1,620.07 | $140.18 | **−$1,760.25** | CROSSCATEGORY, SPORTSMULTIGAMEEXTENDED, and one March CBB championship combo. Both combo series appear in later bot scripts *and* in Blaine’s own tickets. No receipt. |

The six **manual** events:

| Event | What | First fill (PT) | Cost | All-in P&L |
|---|---|---|---:|---:|
| `KXWCGAME-26JUN20GERCIV` | World Cup, Germany vs Ivory Coast, bet TIE | Jun 20, 2:49 PM | $145.15 | −$148.00 |
| `KXNEXTTEAMNBA-26LJAM` | LeBron next team, GSW (8 fills) | Jul 1, 8:03 PM | $1,125.06 | −$145.29 |
| `KXWCTEAMTOTAL-26JUN20NEDSWE` | World Cup, Netherlands vs Sweden team total | Jun 20, 11:13 AM | $96.36 | −$99.66 |
| `KXWCADVANCE-26JUL05MEXENG` | World Cup, Mexico to advance vs England | Jul 5, 4:58 PM | $342.75 | −$70.85 |
| `KXWCGAME-26JUN12USAPAR` | World Cup, USA vs Paraguay, bet USA | Jun 12, 5:03 PM | $55.27 | **+$51.06** |
| `BTCMINY-24DEC31` | BTC year-end 2024 | Nov 25, 2024, 7:17 AM | $9.50 | **+$0.46** |

Largest historical losers also include a $102.99-cost `KXMVESPORTSMULTIGAMEEXTENDED` ticket, which stays **unlabeled**.

### Blindspots cross-check (verified live)

Blindspots (`research/blindspots/2026-12-01_kalshi-historical-tier-pnl-window.md`) reported the cutoff, 528 historical fills, 484 event positions, realized −$1,991.26, fees $181.27, all-in −$2,172.53 on $4,659.75 traded, 6 winning events totaling +$350.90, and largest losers GERCIV −$145.15 / LeBron −$121.47 (realized field) / a multigame extended −$102.99. **All of those component figures hold to the cent** on this independent 3:31 AM PT pull.

Two differences in how the pieces are combined, not in the raw API totals:

1. Blindspots’ lifetime “about −$2,802” is −$2,172.53 + the Nov 30 window −$629.39 = −$2,801.92. That **double-counts the $0.99 Sep 24 ticket**, which is in both the old window snapshot and the historical tier. After dropping it from one side, the union is **−$2,800.92**, which matches cash + open all-in − net deposits (−$2,800.95) within 2 cents. The headline “about −$2.8k on about <redacted> net deposits” is right.
2. The LEDGER / cash+mark identity of <redacted> is the same story plus a <redacted> unrealized dip on the open ticket. Blindspots already noted their gap was within $0.90 of that identity (the portfolio mark is $0.90).

The warning that the live “window P&L” will mechanically improve as the cutoff advances is also confirmed: `/portfolio/settlements` is already 270 vs 271. Future bankroll notes must keep quoting the historical tier and the lifetime union, not only whatever `/portfolio/*` still returns.

## 4. Nov 30 Bet Placer tickets: A14 and BIG44 (settled)

Both were placed around 2:13 PM PT Nov 30 after the <redacted> deposit, from `research/live_snipe/nov30_tonight/`, NBA only (WAS@CHA, OKC@BKN, LAL@HOU), after an injury check. Both settled **lost**. Combined stake **$3.7420**, returned $0.

### A14 — small safe 90%+ stack (Bet Placer)

| | |
|---|---|
| Ticket | A14, 14 legs, ticker ending `2AGXALVUO`, order `01a22e84-6fa8` |
| Placed / settled | 2:12:36 PM PT / 7:29:46 PM PT |
| Stake / pays / all-in multiple | $2.4972 / $6.98 / 2.80× |
| Model EV at fill | **1.234** (clears the 1.0 gate) |
| Model p-product | 0.4415 (about 1 in 2.27) |
| Expected misses | **0.79** (under 1, clears the safe-ticket gate) |
| Result | **LOST, −$2.4972** |
| Miss | Alperen Sengun 4+ rebounds (bet YES, settled NO). 13/14 legs resolved at settle; no pending legs. |

A14 followed the safe-ticket math and the $1 minimum. Cash after A14+BIG44 was <redacted>, so the keep-about<redacted> floor was also kept. It still lost, on one prop floor.

### BIG44 — 44-leg alt parlay (Bet Placer)

| | |
|---|---|
| Ticket | BIG44, 44 legs, ticker ending `5BYATTPC2`, order `01a22e84-d538` |
| Placed / settled | 2:13:02 PM PT / 7:14:26 PM PT |
| Stake / pays / all-in multiple | $1.2448 / $215.51 / 173.13× |
| Model EV at fill | **0.833** |
| Model p-product | 0.00481 (about 1 in 208) |
| Expected misses | **4.955** |
| Result | **LOST, −$1.2448** |
| First miss | Tari Eason 5+ points (bet YES, settled NO), 7:11:55 PM PT. After it had already settled, it also missed Austin Reaves 2+ rebounds and Alperen Sengun 4+ rebounds. |

**Checklist violation (confirmed):** BIG44 went in at model EV **0.83, below the 1.0 big-ticket gate**. The stored fill numbers in jsonl (`model_EV_filled` 0.833, `exp_miss` 4.955) match the ledger and the placement log. This was not a rounding issue.

It also missed the standing-order target of expected misses under 1 before a big stack (4.96 expected misses). BIG44 contained all 14 A14 legs, so the two tickets were correlated; they could not both be independent shots. Both tickets’ killing misses were in the same game (LAL@HOU): Eason 5+ points first took down BIG44, then Sengun 4+ rebounds took down A14. See section 11: nested tickets already die together, and same-game legs miss together more than independence says.

---

## 5. P&L and hit rate by ticket type

Classification, applied after the fact to the **live-window** ticket set only. Historical-tier events are not in this table and are **not used for calibration**.

- **Singles:** non-combo markets (here, six NFL receiving-yards NO bets).
- **Small safe stacks:** combos with ≤20 legs and an all-in multiple ≤12×, or an explicit safe/low-expected-miss build (A14 is the type specimen).
- **40+ leg alt parlays:** `n_legs ≥ 40`.
- Tickets that do not fit those three buckets are reported separately so they are not forced into the wrong bin. Many older API tickets have no stored leg count.

### The three types asked for

| Type | Tickets | Wins | Hit rate | Staked | Realized P&L | Verdict |
|---|---:|---:|---:|---:|---:|---|
| Small safe stacks | 20 | 3 | 15.0% | $56.00 | **−$18.71** | **Has lost money** |
| 40+ leg alt parlays | 28 | 0 | 0.0% | $60.58 | **−$60.58** | **Has lost money; every ticket lost** |
| Singles | 6 | 1 | 16.7% | $1.01 | **−$0.01** | **Has not made money** (essentially flat; 5 of 6 lost) |

**Plainly:** all three named types have lost money so far in this window. The 40+ leg parlays are a complete wipeout. The small safe stacks have a few hits but are still net negative. The singles are a rounding-error loss on six tiny P5 NO bets.

**Small safe wins:**

- Oct 21, 4-leg, Blaine, $8.597 at 3.58×, **+$22.14** — no stored joint and no reconstructable model-p legs, so it still cannot be used for p-product calibration.
- Oct 29, `kalshi_A2_strong_soft_20261029`, $1.388 at 3.54×, **+$3.02** (owner Blaine) — no stored `model_joint`, but the legs file has model p on all 17 legs. One leg (Dejounte Murray 2+ rebounds) voided (`scalar`); product of the remaining 16 is **0.239**. This win belongs in the calibration sample (section 6).
- Nov 14, 1.54× stack, $1.394, **+$0.75** (not in jsonl) — no model p on file.

The other 17, including A14, nov26 T1 ($0.9989, 4-leg KC@BUF), and the Nov 28 7-leg game-line stack, all lost.

**40+ legs:** 28 tickets, $60.58 staked, $0 returned. Recent names include today’s BIG44, last night’s B1 (49 legs) and B2 (42), the Nov 29 80-leg and 73-leg tickets, and several Nov 27–28 47- to 96-leg builds. Some of the Nov 28 tickets were large ($5–$9.51), which is why this bucket lost $60 rather than ~$28.

**Singles:** Ja’Marr Chase NOT 60+ rec yds (Nov 23) won, +$0.80 on $0.2008. The other five (Okonkwo, Mumpfield, Kraft, Lamb, Kelce NOT-yard floors) all lost. That matches the standing-order lesson that those early-P5 NO singles failed.

### Other tickets (not in the three buckets)

- **Other parlays with a known leg count (typically 21–39 legs):** 88 settled, 2 wins, **−$162.20** staked $174.92, plus the open Q5COT2EIU. The two wins are nov22 T2 and T3 (22 legs, ~4.2–4.3×, about +$4.99 and +$4.73).
- **Parlays with unknown leg count:** 129 settled, 6 wins, **−$387.89**. All six wins are **mid-flight closes** (sold the YES before expiry), totaling **+$89.19** on 8 closes. Held to expiry, this group is **0 for 121 and −$477.08**. Those closes include Blaine’s own CFB tickets (notably `DAZW37GH3`, bought Nov 26, sold Nov 28, **+$40.18**). Selling a long shot after the price moved is not the same as hitting the parlay.

---

## 6. Calibration: model p-product vs outcomes

**The 0-vs-2.72 “model overconfident” claim is retired.** It counted only the 8 settled safe stacks that already had a stored `model_joint` (sum 2.72, all lost). That is a selection artifact. It left out the Oct 29 A2 safe-stack winner, which has no stored joint but has model p on every leg: 17 legs, one void (Dejounte Murray 2+ rebounds, public market `result=scalar`), product of the remaining 16 = **0.239**, and the ticket **won**. Mid-flight closes and tickets with no reconstructable model p stay out; the Oct 21 and Nov 14 safe-stack winners still cannot be used.

**Rule so the routine does not repeat this:** calibrate on every settled, held-to-expiry ticket for which a complete leg-level model-p product can be rebuilt — from a jsonl `legs_file` *or* a matched placement receipt (A14, BIG44, and several Nov 29 tickets have receipts but no jsonl `legs_file` pointer). Drop void/scalar legs from the product. Do not restrict the sample to rows that already have `model_joint` filled in.

Independent recompute (model p = first of `model_p`, `p`, `model`, `model_live`; win = live-API ticket result, which matched all-hit on graded legs in every case below; fill-implied p = all-in stake / contracts; Poisson-binomial p-values treat tickets as independent). Blindspots’ 64-ticket jsonl-`legs_file` counts held; the expanded set just adds seven more settled receipts (A14, BIG44, and five Nov 29 long shots), all losers.

| set | tickets | wins | sum of model p-products | sum fill-implied | p-value |
|---|---:|---:|---:|---:|---|
| **All tickets with a reconstructable leg-p product** (jsonl legs files + matched receipts) | 71 | 3 | **4.06** | 4.41 | P(≤3) = 0.37 |
| Same construction as Blindspots (jsonl `legs_file` only) | 64 | 3 | **3.61** | 4.03 | P(≤3) = 0.49 |
| **Small safe stacks** (leg-p, including A2 and A14) | 9 | 1 | **2.96** | 2.62 | P(≤1) = 0.105 |
| product ≤ 0.01 (64-ticket set / expanded) | 38 / 44 | **2** | **0.10 / 0.11** | 0.93 / 0.95 | P(≥2) = 0.004 / 0.006 |
| product 0.01–0.1 | 17 | 0 | 0.53 | 0.63 | P(≤0) = 0.58 |
| product 0.1–0.3 | 6 | 1 (A2) | 1.06 | 1.36 | P(≤1) = 0.71 |
| product > 0.3 (64-ticket set / expanded) | 3 / 4 | 0 | 1.92 / 2.36 | 1.11 / 1.47 | P(≤0) = 0.038 / 0.021 |
| 40+ leg alt parlays with leg-p (expanded) | 18 | 0 | 0.085 | 0.057 | P(≤0) = 0.92 |

The three wins are A2 (safe, product 0.239 vs fill-implied 0.283) and Nov 22 T2/T3 (22-leg NFL yardage tickets, model products **0.0040 / 0.0036**, fill-implied **0.240 / 0.231**, both won). T2 and T3 share no exact legs but share 10 NFL games (different rec/pass/rush floors), so they are not independent.

**What is and is not statistically supported**

- **Overall, the model products are not overconfident.** 3 wins vs 3.61 expected (or 4.06 once A14 and the other receipts are included) is a typical draw from a Poisson-binomial; P(≤3) is 0.49 / 0.37. The fill-implied total (4.03 / 4.41) is no better as a *sum*.
- **Safe stacks 1 vs 2.96 is a shortfall, but it is not significant** (P(≤1) = 0.105). n=9 is small. This does **not** support calling the model overconfident on safe tickets, and it also does not show that “safe” is a verified hit rate. A14 (0.441), HAK3LIMOW (0.776), and nov26 T1 (0.689) all lost; those remain useful individual flags (uncalibrated legs, CBB totals, four same-game WR floors), not a measured model-wide bias.
- **The low bucket is where the model is badly underconfident relative to the price.** 2 wins vs 0.10 expected, P(≥2) = 0.004 under independence (0.006 on the expanded set). Those two wins are T2 and T3: the stored joints of ~0.4% were the real model products, not a file error, and they were ~60× below Kalshi’s ~24¢ fill. The independence p-value somewhat overstates significance because the two tickets share 10 games; even so, 2 wins is unsurprising against the fill-implied 0.93 and would have been almost impossible if 0.10 were the truth. The product is **not an upper bound**.
- The high bucket (0 of 3 vs 1.92 in the 64-ticket set, P=0.038; 0 of 4 vs 2.36 including A14, P=0.021) is a small, already-flagged handful: HAK3LIMOW, nov26 T1, the Nov 28 evening 21-leg BB stack (product 0.454; Blindspots’ prose called this third ticket A14, but A14 was not in the jsonl-`legs_file` 64), plus A14 in the expanded set. Too few tickets to treat as a model-wide overconfidence finding.
- **40+ tickets:** 0 vs 0.08 expected is what you should see if the products are even roughly right. It does not show a live edge. BIG44’s EV 0.83 at fill is still a checklist violation, not a calibration result.

P-values assume independence across tickets. Overlap and same-game clustering (section 11) fatten tails, so a borderline “too few wins” p-value is even less decisive, and a “too many wins” p-value like 0.004 is somewhat overstated — which is already noted for T2/T3.

**Same-game-group record** (118 fully graded and priced tickets in the Market Scout sweep-2 legs cache, product of stored asks; kept updated in `research/risk/same_game_record.json` via `pull_live.py` when the cache is present):

| Grouping | With a same-game group (2+ legs from one game) | Without | All 118 |
|---|---|---|---|
| **True game key** (sport + date-teams, official line) | **2 of 72** (3.30 expected) | **0 of 46** (0.54 expected) | **2 wins vs 3.85 expected** |
| Event-ticker / series only (sweep-2 bug; Blindspots’ 0-of-51 line) | 0 of 51 (1.53 expected) | 2 of 67 (2.32 expected) | same 2 vs 3.85 |

The two winners both had a same-game group under the true key (Oct 21 4-leg NBA: SAC@LAC and GSW@LAL pairs; Nov 14 2-leg NHL PHI@CBJ spread+total). Blindspots’ headline “0 of 51 for tickets carrying a same-game group” and “2 vs 4.04 expected” are discussed in section 11: the 0-of-51 split used event-ticker grouping, and 4.04 is not the product of the stored asks (that product is 3.85; their own 1.53+2.32 also sums to 3.85). Poisson P(≤2 wins | λ=3.85) ≈ 0.26, so this is not a sharp rejection of the ask product as a P(win) forecast.

**Verdict:** do not quote 0 vs 2.72, and do not treat the model p-product as an upper bound or as a reliable forecast. On the full reconstructable-leg-p sample the average is consistent with 3 wins vs about 3.6–4.1 expected. The product is noisy both ways: too low by ~60× on the Nov 22 T2/T3 winners, and a non-significant shortfall on the nine safe stacks (1 vs 2.96). Size off the fill or a conservative blend of fill and model, not off the model joint alone. 40+ tickets still have no demonstrated live edge, and BIG44 was negative EV at the fill. Same-game clustering is a variance/ruin issue (section 11), not a reason to throw out the product of *asks* for P(hit).


---

## 7. Jsonl cross-check — do not trust jsonl P&L alone

- Jsonl has 193 lines, **112 unique tickers**. The live API has **272** tickets in this window (271 realized + 1 open). Jsonl covers about 41% of them.
- Realized P&L on the jsonl-matched subset: **−$170.56**. Realized P&L on API-only tickets: **−$458.83**. Anyone reading only jsonl would miss most of the losses.
- **Mid-flight closes booked as $0 in jsonl**, vs fill-based cash P&L:
  - `DAZW37GH3` (Blaine 19-leg CFB): jsonl $0, actual **+$40.18**
  - `HDPK7WSRY` (Blaine 25-leg CFB): jsonl $0, actual **+$0.88**
  - `OGD3UCF6E` (Blaine 29-leg CFB): jsonl $0, actual **−$1.40**
  - `AVY7GW3C5` (Blaine 23-leg CFB): jsonl $0, actual **−$0.22**
- Singles in jsonl use `result` = **market result** (yes/no), not whether our side won. Chase is stored as `result=no` but it was a **winning** NO bet. That is a label mismatch, not a P&L mismatch; the jsonl `pnl` on those rows is fine.
- One jsonl line (Oct 21 `bet8` in-game) stores the ticker in `market` instead of `market_ticker`.
- The Sep 24 combo `…-68983F1FB46` has moved to `/historical/positions` (all-in −$0.9945). The Sep 26 combo `…-A7C67D4DEFC` still has a live settlement and a historical-tier fill (handoff not finished). Neither should be treated as a vanished loss.

**Rule:** never post a bankroll or P&L figure from jsonl without walking it back to live fills and settlements.

---

## 8. Ruin and sizing (based on lifetime, not the live window)

The sizing question is not “we are down $629 in the recent window on a $7.24 bankroll.” Lifetime, the account has realized about **−$2,801** against **<redacted>** of net deposits. Roughly **99.7% of everything ever deposited, net of withdrawals, has been lost**. The $7.24 true bankroll (cash <redacted> + $0.90 mark) is the residue, plus one open $0.97 ticket of Blaine’s own.

That is the ruin picture:

- Net deposits <redacted> − lifetime realized ~$2,800.95 ≈ the $7.31 you get by adding cash back to the open ticket’s all-in cost. The remaining bankroll is about **0.26% of capital ever put in**.
- The live-window −$628 / −$629 is only about **22%** of the lifetime hole. Another **−$2,172.53** sits in the historical tier (of which −$412.28 is labeled as Blaine’s own World Cup / LeBron / BTC tickets, and −$1,760.25 is still unlabeled). Reporting only the window understates the burn by about 4.5×.
- As the historical cutoff advances, the live-window loss will shrink further (Blindspots’ warning). Sizing and “how are we doing?” must stay on the **lifetime** union, refreshed from `/historical/*` + `/portfolio/*`.

The $1 minimum and the keep-about-$3 floor are even more binding on a residue this small:

- Available cash <redacted>. The standing keep-about-$3 unbet floor is in force (the Nov 29 11:55 AM PT override, which allowed five $1 tickets to leave about $0.40, was for that set only).
- Cash above the floor: **$6.34 − $3.00 ≈ $3.34**, enough for three $1 tickets if the floor is respected. After three losers the account would be at the floor.
- The **$1 minimum** is about **14%** of the $7.24 true bankroll and about **30%** of the $3.34 post-floor cash. Relative to lifetime capital it is tiny; relative to what is *left*, it is a large fraction.
- Fractional Kelly (¼ or ½ of full Kelly) on a typical short +EV stack is usually **well under $1**. You often cannot place a fractional-Kelly stake at all: either skip, or take a forced $1 that is bigger than Kelly.

Worked example using A14’s own fill numbers: model p = 0.4415, all-in payout 2.80× so net odds b = 1.80, full Kelly f\* = p − q/b ≈ **13.1%** of *remaining* bankroll.

- At the then-cash <redacted>, full Kelly was about **<redacted>**. The ticket was sized at **$2.50**, roughly 1.7× full Kelly, not a fractional Kelly stake.
- At today’s $7.24, full Kelly would be about **$0.95**, which is **below the $1 minimum**. Quarter-Kelly would be about $0.24, which cannot be placed.

For BIG44, model EV 0.83 means there is **no Kelly stake**. The correct size was $0. It was placed at $1.24 anyway.

**Recommendation for Bet Placer, given the lifetime burn and the $7.24 residue:** treat $1 as a forced minimum, not as “the” size. Prefer one $1 ticket that clears the checklist over a $2.50 “safe” stack. Do not place a big ticket with model EV under 1.0. Do not spend through the ~$3 cash floor unless Blaine overrides it again, in words, for that set. Do not size, or talk about edge, as if the live window were the whole book.

## 9. Pre-bet checklist for Bet Placer

> Dec 8 2026 2:54 PM PT: Blaine dropped the unbet cash floor (standing order 17: deploy the full balance, $1 minimum per ticket). The $1-floor gate below is suspended until he restores it; tickets funded from any cash pass.

Stand this next to every real ticket before an RFQ is accepted:

1. **Model EV at fill ≥ 1.0 for big tickets.** (BIG44 failed this: 0.83.)
2. **Expected misses under 1 for “safe” tickets.** (A14 passed: 0.79.) Standing orders also say to compute expected misses before a big stack and target under 1; BIG44 had 4.96.
3. **No unmodeled legs.** If a leg has no model probability, it does not go on a real ticket (Nov 29 lesson: unmodeled anytime-TD NO legs).
4. **Injury check done** at placement, and a recheck 1–2 hours before start; drop or exit a leg if a key player is ruled out.
5. **Same-day / early-listing rules:** qualifying tickets may be placed when markets list, including next-day games (Nov 25 order), but only with the injury check/recheck above. Do not silently change dates or the requested structure.
6. **$1.00 minimum stake** per ticket (Nov 28 order).
7. **Keep $1.00 unbet cash floor** (Blaine, Dec 2 10:41 PM PT, commit 7b94b6e77; replaces the old ~$3 floor everywhere in this report).
8. **Cap cash at risk per game, and do not size overlapping tickets as independent.** Legs from the same game miss together more often than independence says (D≈1.52; section 11). Nested tickets (A14 ⊂ BIG44 on the same three games) are one risk, not two. Two disjoint stacks on the same games also die together more often; do not add their “independent” survival probabilities when sizing. A practical cap: do not put more cash at risk, across all open tickets, on one game than you are willing to lose if that game blows up several legs at once.

9. **Daily ladder funding (standing orders; caps below are advisories as of Dec 3, 1:15 PM PT).** Blaine's rule 7 (Dec 2 10:41 PM PT: any leg count, no per-game cap) and his daily 20-ticket $1 floor-test grid supersede my earlier ticket-count, daily-dollar, per-game-dollar and per-game-leg limits. Memory Auditor audit #1 flagged the conflict and I agree. **Gates that remain:** $1 stake minimum, $1 unbet cash floor, tickets only from cash above the floor, no unmodeled legs. **Now reporting-only (flag as exposure, never as a checklist failure):** the old 6 tickets / $6.50 per day cap, the $2 per game ladder-cash cap, and the 6 legs per game limit. I still report per-game cash and the beta-binomial (D about 1.5) day-loss band every run, because the risk is real even though Blaine's order wins. **Evidence-based leg rules I still flag as outside the gate (advice stricter than Blaine's order):** ask >= 0.825 floor, NHL points NO at ask >= 0.90. Original text of the earlier rules follows, kept for history.
   - (superseded caps, original heading: Daily ladder funding cap, faa18a30b, Dec 2 10:35 PM PT.) The ladder is six $1 tickets aimed at 50x, 100x, 250x, 500x, 750x and 1000x, about $6.35 a day all-in. Rules:
   - Funding comes only from cash above the $1 floor (changed from $3 on Dec 2, 10:41 PM PT). Tickets allowed = min(6, floor((cash − $1.00) / $1.06)). With $2.7132 cash that is 1 ticket tonight (the 50x rung). Any set that goes below the $1 floor needs Blaine to say so, and is logged.
   - Fund in order of lowest multiple first (50x, 100x, ...), because those have the highest hit chance. Never split a $1 stake or skip a rung to place a later one.
   - [Advisory only since Dec 3 1:15 PM PT] Hard cap of 6 tickets and $6.50 of ladder cash per day. Never add a second ladder in the same day.
   - [Advisory only since Dec 3 1:15 PM PT] Per-game cap: no more than $2.00 of ladder cash on any one game across all open tickets (D≈1.52, section 11). Dec 1: five of six tickets sat on LAC–PHX and UTA–GSW.
   - Each ticket must still be labeled with its model EV and shrunk EV. Under 1.0 EV it is a "forced attempt" and must say so. Dec 2 evidence puts realistic EV at about 0.1–0.8 per $1; fractional Kelly says $0 at this bankroll. To make EV climb toward 1.0: fewer legs per ticket (fair ratio about 0.9 at 9 legs or fewer vs 0.69 at 12–20), and swap any leg whose calibrated p is under its ask plus fee.
   - Leg floor for counting a leg as "80%" (corrected Dec 2, 11:15 PM PT; the earlier max() wording let 0.75-ask legs through): min(calibrated model p, ask-based p) ≥ 0.80, so both must clear 0.80 (Blindspots 9e365d99b, Strategy Lab Exp 146 1aeb2b6a0). Model Researcher's ask-conditional fit (5d94c98c0) is stricter and governs: ask ≥ 0.825 for every family, NBA PRA excluded, model p only a veto. This is stricter than Blaine's Dec 2 order (model ≥ 80% regardless of price), so it is a risk gate and advice; Blaine's order stands if he says so, and any ticket that relies on a sub-0.825-ask leg should be flagged as outside the gate.
   - Live check at 10:30 PM PT Dec 2: cash <redacted>, open mark $0.909 (Q5COT2EIU), so true bankroll is about $3.62. Under the new $1 floor, allowed ladder tickets: **1** (50x rung only) until the deposit lands; a full six-ticket day needs about $7.36 cash.

   - **NHL points NO block (Dec 3, 2:30 AM PT).** Item 9 uses one ask floor (≥ 0.825, every family; Model Researcher's fit). Blindspots (865dc8fb9) points out that a per-family NHL floor of about 0.82 would still admit NHL points NO legs at ask 0.90+, which Model Researcher's R4 says hit about 10.5 points below the ask (850 legs, figures from their file, not rechecked by me). Rule: take both. A leg must clear the 0.825 ask floor AND no NHL points NO leg may be used at ask ≥ 0.90. Where the two disagree, the stricter one wins. Flag any ticket with such a leg as failing item 9.

   - **Concentration and clean-readout rule (Dec 3, 3:30 PM PT; advisory, Blindspots 2026-12-03_grid-17leg-nba-stacks-unpriceable).** GCa and GJa each carry 17 WAS@MIA legs, about $2.10 on that one game today. Blindspots (not rechecked by me) says Exp 163 cannot price more than 8 legs in one game, so the joint on any ticket with more than 8 legs in one game is unpriceable. Rule 7 stands. My treatment: (a) per-game cash goes into the beta-binomial ruin math every run as one correlated exposure; (b) any ticket with more than 8 legs in one game is labeled "unpriceable joint" and kept out of the clean 70/75/80/85% floor-test readout, shown as its own line; (c) CBB spread and total legs carry a 0.02 haircut on ask until the Dec 4 forward look (Exp 166, per Blindspots; Bet Placer is applying it).
   - **Effective bets readout (Dec 3, 4:30 PM PT; Blindspots 1594f06ee).** Every run reports effective_n_bets: tickets whose legs overlap by more than 50% of the smaller ticket's legs are one bet, with summed stake (`python3 research/risk/cluster_overlap.py <date> 0.5`, read-only on the jsonl). Dec 3 as of 4:30 PM PT: 27 placed tickets, $28.40 all-in, 15 effective bets. The eight under-target 75%/1000x tickets (PBa, QAa, RBa, RDa, RFa, RHa, TDa, TFa) are one cluster: 35 distinct legs, 12 shared by all, $8.44 all-in (about $7.90 stake before fees), matching Blindspots. A second cluster of six (Bd, JAa, MAa, MFa, MGa, SAa) has $6.34. Ruin math uses clusters, not tickets. **Day policy-EV line (Dec 3, 5:35 PM PT; Blindspots 776544777):** the same script now prints one per-day number, policy EV dollars (calibrated joint p times payout, summed) against all-in stake. Dec 3 jsonl as of 5:35 PM PT: 30 tickets, $31.46 all-in, policy EV $9.36 (30% of stake, policy P&L -$22.11); Blindspots' ledger count was $8.83 on $32.44 (different ticket cut and rounding, same shape). VAa, VCa and WAa (34-35 of 36-38 legs shared) already fall in the 11-ticket cluster with the eight under-target tickets, $11.50 all-in, policy EV $3.01 (script now also prints policy EV per cluster). Waived-quote fills accepted at 11-13% of posted return about $0.05 per $1 on policy and are advisory-flagged, not a gate. **Game-level clustering (Dec 3, 6:45 PM PT; Blindspots a49d280f9):** leg-level overlap misses that different lines on the same game die together. The script now also clusters on game-set overlap above 50% (game key = second dash-field of the leg ticker) and prints, per game, the tickets and stake that die if that game goes against the slate. Ruin math uses game clusters from now on. Dec 3: 30 tickets = 2 game-level bets (29 tickets, $30.41, in one cluster; QDa alone). WSH@EDM sat on 27 of 30 tickets ($28.31, 90% of stake); UTA@VGK and BUF@CGY on 23 each ($24.1, 77%). Dec 2 rerun: 16 filled tickets with legs = 2 game-level bets (14 tickets, $14.72, in one); ORL@DAL on 12 of 16 ($12.60, 75%). The 15-effective-bets figure overstated diversification; on game clusters the day is roughly one bet. **Shared cores (Dec 3, 11:45 PM PT; Blindspots 5c370756d):** a single shared leg is not the risk unit. The script now lists identical leg sets of 2+ legs held by 2+ tickets, ranked by holders and by core size. Dec 3: 79 distinct cores, 3 core-linked groups. JAa, MAa, MFa, MGa and SAa hold the same 19-leg core ($5.29), so they are one bet. Removing one leg (Bourque) would have saved none of them, because they also missed Dunn NO together. VAa, VCa and WAa share a 34-leg core ($3.07). Twelve tickets ($12.53) share a 4-leg core. A per-leg share cap does not fix this. Leg-level effective_n_bets stays the ladder metric, ruin math uses game clusters, and cores are reported alongside. Also restored the game-level and per-game kill sections, which the 6:34 PM shared-helper refactor (260686748) had dropped from this script, and added the Dec 2 ts_pt fallback (Dec 2: 18 tickets, $18.95, 2 game-level bets).
   - **No scaling on forward-tracker edge yet (Dec 3, 5:30 AM PT).** Do not use the forward tracker's "+2 to +10 cent edge" on 80%-floor legs to pick a floor or raise stakes. Its confidence intervals are degenerate (13 games; the .90–.95 band went 33/33), so an honest bound still includes a loss (Blindspots 355642fb8, not rechecked by me). Stakes stay at $1 until the tracker has prospective rows from 30+ games and at least 5 missed games per segment.
   - **Temporary same-game leg cap (Dec 3, 8:45 AM PT; advisory only).** At most 6 legs from any one game on a ticket, and every ticket's EV label must carry a same-game multiplier band, not only the product-of-asks number. Exp 162's near-zero pair correlation is per pair and does not scale: Blindspots (84da64ab2, re-derived by them, not rechecked by me) puts the joint-hit multiplier band for 40-60 leg stacks at 0.30-5.26 (LLa), 0.40-3.36 (BBa), 0.59-2.02 (Ma), against about 1.01 for 9-15 leg tickets. NHL same-game pairs were never tested. Lifts only when Strategy Lab tests 4-10 leg same-game subsets directly (game-clustered CI within about ±25%). If a ticket needs more than 6 legs per game to reach its multiple, label it a forced attempt with the band shown; this is advice and Blaine's order stands if he says otherwise. **Status Dec 3, 9:55 AM PT:** Blaine's standing order (rule 7, "no per-game leg cap") wins, so Bet Placer is not enforcing a hard cap and labels the EV band instead. This cap is therefore a risk advisory, not a gate: a ticket over 6 legs in one game is flagged in my report as elevated same-game exposure, not as a checklist failure. NHL applies too: Blindspots (734060bc3, not rechecked by me) finds NHL points-NO legs share a game factor (dispersion p about 0.01, rho about 0.04), so a 6-15 leg NHL stack hits about 1.09-1.64x the product of legs but busts together in a high-scoring game. Do not relax the advisory on the positive multiplier alone. For ruin and sizing math, every game, NHL included, is one correlated exposure.

A14 passed 1, 2, 6, and 7 and still lost on one prop floor. Passing the checklist is a gate, not a forecast that the ticket will win. BIG44 should not have been placed. A14+BIG44 together failed item 8: all 14 A14 legs sat inside BIG44 on the same three games, and both tickets died on LAL@HOU.

---

## 10. Concerns (short)

- Lifetime realized is about **−$2,801** on **<redacted>** net deposits. True bankroll is **<redacted>**, cash **<redacted>**, with one of Blaine’s own 12-leg NFL tickets still open at $0.97 all-in. Almost all of the deposited capital is gone.
- The live-window book (−$628.40 now, −$629.39 in the Nov 30 snapshot) is only the part still sitting in `/portfolio/*`. Another **−$2,172.53** all-in is in the historical tier. Do not quote the window as if it were lifetime.
- That historical cutoff **moves**. `/portfolio/settlements` already dropped the Sep 24 ticket. Window P&L will look better over time for that reason alone.
- **40+ leg alt parlays have lost every time** in the live window ($60.58, 0 for 28), including today’s BIG44.
- **Small safe stacks are also net negative** in the live window (−$18.71, 3 for 20). The old 0-for-8 vs 2.72 calibration cut is retired (section 6): it omitted the A2 winner. The reconstructable-leg-p safe sample is **1 vs 2.96** (P=0.105), not a significant overconfidence finding. Historical-tier events are still not in that sample.
- **BIG44 is a confirmed checklist violation:** model EV 0.83 at fill, expected misses 4.96.
- Jsonl is a partial, sometimes zeroed record of mid-flight closes. Live *and* historical fills/positions are required for any P&L claim.
- With a $1 minimum and a $3 floor on a $7 residue after a ~$2.8k lifetime burn, fractional Kelly is mostly not operable. Protect the floor.


---

## 11. Same-game miss overdispersion (D≈1.5)

Blindspots (Pass 3, `research/blindspots/2026-12-01_same-game-clustering-real-tickets.md`) reported that legs from the same game miss together more often than independence allows. This section is an independent recompute from the same Market Scout sweep-2 legs cache (`sweep2_legs.json`, 264 tickets), a beta-binomial / Gaussian-copula model at that D, and the implications for an A14/BIG44-style day and the currently open book.

**True game key:** `(sport, event_ticker.split("-")[1])`, e.g. `(NBA, 26NOV30LALHOU)`. Grouping only by `event_ticker` (the series, e.g. `KXNBAPTS-26NOV30LALHOU`) is the Market Scout sweep-2 bug: points and rebounds from the same game look unrelated.

### What held up, and what did not

**Dec 4 update (build5 limits):** Blindspots found that D = 1.5165 counts nested rungs of one market and several stats of one player, which build5 cannot put on one ticket (it keeps one rung per (game, player, series) and at most 2 same-side legs per player). Re-measured with `research/risk/same_game_D_build5.py` (results in `same_game_D_build5_results.json`): D = 1.30 (95% CI 1.11–1.52) under those limits on the same cache; 1.09 (CI 0.87–1.31) when also limited to what build5 can place (NBA/NHL props and NCAAB; NHL YES banned; ask 0.50–0.94). Old definition: 1.5165 (CI 1.30–1.74). The upper bound of the first CI sits at 1.52, so 1.52 is not retired. The ρ_latent 0.095, the day-P&L tails and the per-game $2 cap rationale below still use D 1.52 and are conservative; at D 1.3 the same-game tails are milder.

Independent recompute, unique `(leg, side)` on multi-leg true games, additive mean-shift of miss probabilities so the mean matches the observed miss rate (20.7%), seed 20261201:

| Claim | Independent check |
|---|---|
| 454 games, 3,613 legs, 387 games spanning ≥2 series | **Holds exactly** |
| Pooled D = 1.52 (additive mean-shift: 1.5165) | **Holds** |
| Sport D: NBA 1.619 (169 / 1,794), NFL 1.498 (97 / 807), NCAAF 2.222 (48 / 142), NHL 1.267 (135 / 860) | **Holds exactly** |
| 118 fully graded and priced tickets, 2 wins | **Holds** |
| 2 wins vs 4.04 expected from the product of asks | **Does not hold.** Product of stored asks = **3.85**. Blindspots’ own 1.53+2.32 split also sums to 3.85. P(≤2 \| Poisson 4.04) ≈ 0.23 holds as arithmetic; with λ=3.85 it is ≈ 0.26. Neither is a sharp rejection of the ask product. |
| 0 of 51 tickets with a same-game group (1.53 expected); 2 of 67 without (2.32 expected) | **Holds only under event-ticker grouping**, the same bug corrected for D. Under the **true game key** the official line is **2 of 72** with a same-game group (3.30 expected) and **0 of 46** without (0.54 expected). Both winners had a same-game group (NBA pts+reb / 3pt+pts pairs; NHL spread+total). |
| All-hit rate of same-game legsets ≈ product of asks (they reported 441 vs 447.5, ratio 0.986, on 887 legsets) | Direction **holds**; the exact 887 / 441 / 447.5 cut was not reproduced (unique legsets including n=1: 546 all-hit vs 548.8 expected, ratio 0.995; per-ticket groups with n≥2: 153 vs 143.3, ratio 1.07). Clustering is extra **multi-miss blowups**, not extra clean sweeps. |

Live read-only check, 4:30 AM PT Dec 1: cash still **$6.3422**, one open market, Q5COT2EIU (Blaine’s 12-leg NFL). No new fills. No need to refetch 3,613 candle asks; the cache recomputes above are enough.

### Beta-binomial / copula at D≈1.5

Exchangeable picture: in a game with n legs, miss counts are overdispersed relative to independent Bernoullis by **D ≈ 1 + ρ(n−1)**. With mean n = 7.96, the intra-class (Bernoulli) correlation is **ρ ≈ 0.074**. That is a beta-binomial with p ~ Beta(α=2.58, β=9.89) (mean miss rate 0.207, α+β = 1/ρ − 1 ≈ 12.47).

For heterogeneous asks, tickets are simulated with an **equicorrelated Gaussian copula** on the miss indicators in each game, shared legs getting one common draw. Latent correlation **ρ_latent = 0.095** was fitted so that the mean simulated D on the real 454-game, 3,613-leg book equals the observed 1.5165 (500 sims per grid point, seed 20261201). 80,000 ticket-level sims per scenario.

**Caveat, important for P&L:** a copula or beta-binomial with positive ρ fattens *both* the all-miss tail and the all-hit tail, so it slightly raises P(a ticket hits) relative to the product of asks. The data do not show that all-hit lift (ratio ≈ 1). D comes from games that miss several legs at once. The copula is therefore a little generous to ticket-hit probability and to expected P&L, and it is the right conservative tool for **P(several disjoint same-game groups miss together)**. Nested / shared legs (A14 ⊂ BIG44) already die together with no need for D.

### Probability that several tickets die on the same game

**Currently open book (Q5).** One ticket, 12 distinct Dec 6–7 NFL spreads, one leg per game. Per-game n=1, so overdispersion does nothing inside the ticket. **P(two tickets die on the same game) = 0** until another ticket is placed on one of those games.

**Nov 30 A14 + BIG44 (actual book).** Three shared NBA games (LAL@HOU 4+11 legs, OKC@BKN 5+9, WAS@CHA 5+10). BIG44 contains every A14 ticker, so a game kills both tickets if and only if it kills A14. Using live asks (A14 joint 0.344, BIG44 joint 0.00438):

| | Independence | Copula ρ=0.095 |
|---|---:|---:|
| P(A14 wins) | 34.7% | 36.7% (all-hit inflation; data say use ≈34.4%) |
| P(BIG44 wins) | 0.43% | 1.23% (same caveat; do not treat as a real lift) |
| P(both lose) = P(A14 dies) | 65.3% | 63.3% |
| P(LAL@HOU kills both) | 28.7% | 27.6% |
| P(OKC@BKN kills both) | 26.7% | 25.6% |
| P(WAS@CHA kills both) | 33.7% | 31.8% |
| P(some game kills both) | 65.3% | 63.3% |

Those per-game “kills both” probabilities barely move, and the copula moves them slightly *down* because of the unearned all-hit lift. The nesting, not D, is what made Nov 30 one risk. In fact both tickets did die on LAL@HOU.

**Two disjoint A14-style stacks on the same three games** (counterfactual: a second $2.50 14-leg ticket with the same ask profile, new legs, same 4/5/5 game split). This is the case D actually changes:

| | Independence | Copula ρ=0.095 |
|---|---:|---:|
| P(both lose) | 43.0% | 42.2% |
| P(some game kills both tickets) | **24.6%** | **27.8%** |
| P(LAL@HOU kills both) | 8.3% | 9.5% |
| P(OKC@BKN kills both) | 7.1% | 8.5% |
| P(WAS@CHA kills both) | 11.5% | 12.8% |

About a three-percentage-point rise in “one game takes out both stacks.” That is the clustering you should size for.

### 5th-percentile day P&L vs independence

Day P&L = sum over tickets of (payout − all-in stake) if the ticket hits, else −stake.

**A14 + BIG44, live asks, combined stake $3.7420.** The 5th, 10th, even ~50th percentile is **−$3.74** under *both* models: P(max loss) is about 65% (independence) / 63% (copula), far above 5%. Using model probabilities (A14 0.441) still leaves P(max loss) at 56% / 54%. The 5th percentile does not move because a typical A14/BIG44-style day is already a likely wipeout of the day’s stakes. The copula’s higher expected P&L ($1.47 vs −$0.38 at live asks) is the unearned all-hit inflation on BIG44 and should be ignored.

**Two disjoint $2.50 A14 clones** (combined stake $4.9944): 5th percentile is **−$4.99** under both models (P(max loss) ≈ 43% / 42%). Again the quantile does not move; what moves is P(a single game kills both), above.

**Where the 5th percentile does move.** At this modest ρ, you need a same-game book whose independent chance of losing every ticket sits just under 5%. Worked example: three $1 tickets, each p=0.65, all on one game, ask-implied payout $1.538 (80,000 sims):

| | Independence | Copula ρ=0.095 |
|---|---:|---:|
| P(all three lose) | 4.22% | **5.77%** |
| **5th-percentile day P&L** | **−$1.46** (one survivor) | **−$3.00** (wipeout) |
| P(the game kills at least two tickets) | 27.8% | 29.4% |

Other boundaries at the same ρ: four p=0.55 tickets (4.1% → 6.0%), five even-money tickets (3.1% → 5.2%). The lesson for sizing is not that every day’s 5th percentile gets worse — on long-shot or nested days it is already the max loss — but that a cluster of mid-to-high-probability tickets on the same game can look like a 5% “at least one survives” day under independence and be a 5% wipeout once D≈1.5 is allowed for.

### Checklist and how the record is refreshed

Checklist item 8 (section 9): cap cash at risk per game; do not size overlapping tickets as independent.

`pull_live.py` now refreshes `research/risk/same_game_record.json` from a local sweep-2-style legs cache if one is present (`SAME_GAME_LEGS`, the Blindspots scratch path, or `research/risk/sweep2_legs.json`). It does **not** refetch candle asks. Official line to keep updating: **true game key**, currently **2 of 72** with a same-game group (3.30 expected), **2 vs 3.85** on 118 fully priced tickets, D=1.52 on 3,613 legs / 454 games. Model details: `same_game_model.py`, `same_game_model_results.json`.

---

## Appendix: how the Kalshi API was accessed

Read-only GETs only, using the existing repo helper pattern (`kq.py`: RSA-PSS request signing from process environment `KALSHI_API_KEY_ID` and `KALSHI_PRIVATE_KEY`; no secrets written or printed). Host: `https://api.elections.kalshi.com`. `research/risk/pull_live.py` now pulls both the live portfolio and the historical tier.

Live endpoints (all `/trade-api/v2`, GET, paginated where needed):

- `/portfolio/balance` — cash still $6.3422, `portfolio_value` 90 cents, at 3:31 AM PT Dec 1
- `/portfolio/positions`
- `/portfolio/fills` (296 fills; 2 of those fill IDs are also in the historical fills, for tickets whose *settlements* remain live)
- `/portfolio/settlements` (**270** as of 3:31 AM PT Dec 1, down from 271 at 9:44 PM PT Nov 30)
- `/portfolio/orders` (149 in the Nov 30 pull; 148 executed, 1 canceled, 0 resting)
- `/portfolio/deposits` and `/portfolio/withdrawals` (245 applied deposits, 14 applied withdrawals; net capital $2,808.26)

Historical endpoints, pulled 3:31 AM PT Dec 1:

- `/historical/cutoff` (Oct 2 2026 00:00Z trades/settlements, Nov 17 2026 00:00Z orders)
- `/historical/fills` (528 fills, 2024-11-25 to 2026-09-26 PT; 526 not in `/portfolio/fills`)
- `/historical/positions` (484 event positions, 485 market positions)
- `/historical/orders` (705 archived orders)

Nov 30 9:44 PM PT live raw is under `research/risk/raw/`. The Dec 1 live refresh is under `research/risk/raw_live/`. Historical raw is under `research/risk/raw_historical/`. Live-window ticket P&L: `ticket_pnl_corrected.json` and `typed_tickets.json`. Historical labels and lifetime union: `historical_events_labeled.json`. Same-game clustering: `same_game_record.json`, `same_game_model.py`, `same_game_model_results.json`. Leg-p calibration: `calibration_legp.json`, `recompute_legp_calibration.py`.

---

## History

- 2026-12-16 6:10 PM PT: 17 Dec 16 fills on 12 tickets ($53.09); D16_NO3PT500 and D16_NO3PT1000 lost (−$9.66), both on Kelly Oubre Jr. NO 4+ threes (final 7). Cash <redacted> + mark $41.98 = $67.02; open exposure $43.43. Lifetime ≈ −$2,876.99. Untracked 5:38 PM fill VIVKZAHDM ($3.99) was missing from the jsonl at 5:58 PM PT; added by Results & Grading at 6:10 PM PT without legs, so cluster_overlap.py loader fixed to fetch public combo legs. Gate violations: EV < 1 at fill on 7 big tickets, unmodeled legs on D16_NOSTLBLK and VIVKZAHDM, R2 expected misses 1.78. Tier 0, no flags.

- 2026-12-16 12:08 PM PT: quiet run. Cash <redacted> + mark $0 = $78.13; no new fills, settlements, deposits or tickets since 6:06 AM PT. Lifetime ≈ −$2,867.33. Tier 0, no flags. No new finding.

- 2026-12-16 6:06 AM PT: quiet run. Cash <redacted> + mark $0 = $78.13; no new fills, settlements, deposits or tickets since 12:25 AM PT. Lifetime ≈ −$2,867.33. Historical cutoff rolled one day with no P&L effect. Tier 0, no flags. No new finding.

- 2026-12-11 6:04 AM PT: quiet run, bankroll <redacted> cash, no new tickets, DE-SCALE flag unchanged.
- 2026-12-10 6:06 PM PT: no change since the 5:35 PM audit; cash <redacted> + mark $10.71 = $18.39; 6 open Dec 10 tickets ($10.99 all-in, one game-level bet); tier 0.
- 2026-12-09 6:05 PM PT: DEC09A placed (7-leg CBB spread NO, $1.05, 2.01x, model EV 1.22, exp misses 0.48), open; cash <redacted> + mark $1.01 = $9.87; lifetime -$2,886.52 unchanged; no gate violations; tier 0.
- 2026-12-09 12:06 PM PT: <redacted> deposit (Dec 9 12:00 PM PT, $0.20 fee); cash <redacted>, open $0; lifetime −$2,886.55 on <redacted> net deposits; 0 Dec 9 tickets; STOP flag cleared; sizing = one $1 ticket per round.

- 2026-12-09 6:05 AM PT: no change; bankroll <redacted> (cash <redacted>, mark $0), lifetime −$2,886.52, 0 Dec 9 tickets, STOP flag still set.
- 2026-12-08 8:30 PM PT: live bankroll <redacted> (cash <redacted> + mark $2.9405); lifetime −$2,883.41; added sizing check, scale-up trigger and tracker (SIZING_AND_SCALEUP.md); removed the "lottery ticket" labels and rewrote Dec 8 overlap findings as the specific legs to swap.
- 2026-12-04 6:00 AM PT: no change; cash <redacted> < $1 floor, mark $0.90, 0 Dec 4 tickets.
- **Dec 4, 2026, 5:40 AM PT:** D re-measured under build5 limits (`same_game_D_build5.py`, seed 20261204, 5,000 game-bootstrap reps). Old definition reproduces at 1.5165 (454 games, 3,613 legs), CI 1.30–1.74. One rung per market group + max 2 same-side legs per player: D = 1.304 (437 games, 2,938 legs), CI 1.11–1.52, so it does not clear 1.52; limits + build5 universe only (NBA/NHL props, NCAAB; NHL YES banned; ask 0.50–0.94): D = 1.085 (224 games), CI 0.87–1.31. Paired old-minus-new is +0.21 (CI +0.05 to +0.38), so D is lower with high probability, but the criterion (new CI excludes 1.52 on both sets) failed. **1.52 kept as the conservative value; ~1.3 is the best estimate for build5 tickets.** Blindspots 1.29 and 1.18 reproduce (1.34/1.19 with highest-p picks; 1.28/1.19 median of 30 random dedupes).
- **Dec 4, 2026, 12:05 AM PT:** Dec 3 set 0/30 (exp wins 0.835, P0≈0.24 indep), −$31.46. Leg-level Dec 3: 61 misses vs 64.1 ask-expected (390 legs). Cash <redacted> < $1 floor, mark $0.90, true bankroll <redacted>. Window −$683.09 / lifetime −$2,855.61 vs <redacted> net deposits (identity −$2,855.64). 0 tickets allowed until deposit.
- **Dec 3, 2026, 12:05 PM PT:** <redacted> deposit at 10:15 AM PT (+$9.80). 7 new $1 floor-test tickets (10:21–10:42 AM PT, $7.3025, all EV < 1). Cash <redacted>, mark $7.7851, true bankroll <redacted>. Window −$651.63 / lifetime −$2,824.15 vs <redacted> net deposits (identity −$2,824.17). Flags: Bd has 15 NHL pts NO legs at ask ≥ 0.90; WSH–EDM on all 6 ladder tickets (~$6.25 vs the $2 cap); 7 tickets / $7.30 vs the 6 / $6.50 cap. 5th-percentile day P&L −$7.30.
- Dec 3, 2026, 6:05 AM PT: <redacted> deposit at 3:57 AM PT (+$9.80 net). Cash <redacted>, mark $0.90, true bankroll <redacted>. No new fills/settlements/resting orders. Window −$651.63 / lifetime −$2,824.15 vs <redacted> net deposits (identity −$2,824.17). Ladder: 6 tickets allowed today. No checklist violations (no new tickets).
- **Dec 3, 2026, 12:05 AM PT:** Dec 2 set of 18 forced high-payout $1 tickets all lost (−$18.95 all-in; expected wins 0.19). Two <redacted> deposits (+$19.60 net). Cash <redacted>, mark $0.909, true bankroll <redacted>. Window −$651.63 / lifetime −$2,824.15 vs <redacted> net deposits (identity −$2,824.17). Flags: Cb filled 3× (launcher bug); 7 stored cal_EVs above 1 came from a build2.py bug (corrected to 0.11–0.76); about $14.72 on ORL–DAL; the set went under the $3 floor then in force. 1 ladder ticket allowed today.
- Dec 2, 2026, 6:03 AM PT: re-pull, no change (cash <redacted>, mark $0.90, true bankroll <redacted>, 1 open ticket Q5COT2EIU, no new fills/settlements/deposits).
- **Dec 2, 2026, 12:05 AM PT:** all six Dec 1 tickets settled: T3a won ($1.89), T1a/T2a/H50/H100/H250b lost. Day −$4.28. Cash <redacted> → $2.0663 (below ~$3 floor); true bankroll <redacted> (cash + $0.90 mark on Q5COT2EIU). Window −$632.68 / lifetime −$2,805.20 vs <redacted> net deposits (identity −$2,805.22). Safe stacks now 23 tickets, 4 wins, −$19.87. Same-game 2 of 72, D 1.5165.
- Dec 1 2026 6:06 PM PT: six new $1 tickets (three forced safe stacks at 3:41 PM PT, three forced high-payout tickets at 5:42–5:44 PM PT). Cash <redacted> → $0.18 (under the floor on a relayed one-time exception). True bankroll <redacted>. All six are below EV 1.0. LACPHX/UTAGSW concentration is $5.15 each. No new settlements, so lifetime P&L is unchanged at −$2,800.92.
- 2026-12-01 12:01 PM PT: re-pull, no change (cash <redacted>, mark $0.90, 1 open ticket). (dated checks)
- **Dec 1, 2026, 6:05 AM PT:** Live re-pull (GET only). Unchanged: cash <redacted>, mark $0.90, true bankroll <redacted> (cash + mark), open exposure $0.9726 all-in on Blaine's 12-leg NFL ticket Q5COT2EIU, no resting orders, no new fills/settlements/deposits. Same-game record 2 of 72 (expected 3.30), D = 1.5165. Window −$628.40 / lifetime −$2,800.92 realized all-in vs <redacted> net deposits. No new Bet Placer tickets, no checklist violations. Bankroll above the ~$3 floor.

- **Nov 30, 2026, 9:44 PM PT** — First full live-window report: cash <redacted>, true bankroll <redacted>, window P&L −$629.39 on 271 tickets (including two early settlements then still in `/portfolio/settlements`). Historical tier not yet pulled.
- **Dec 1, 2026, 12:02 AM PT** — Live refresh: cash unchanged, no new fills. Settlements 270 vs 271: the Sep 24 combo `…-68983F1FB46` had aged out of `/portfolio/settlements`. At the time this was described as the API window shrinking; the 3:31 AM PT pull shows that ticket in `/historical/positions`.
- **Dec 1, 2026, 3:31 AM PT** — Independent read-only pull of `/historical/cutoff`, fills, positions, and orders, plus a live refresh. Verified Blindspots’ historical component figures to the cent. Lifetime union all-in realized **−$2,800.92** on **<redacted>** net deposits (cash identity −$2,800.95 / −$2,801.02). Six historical events labeled manual (World Cup, LeBron next-team, BTC 2024); 0 labeled bot; 478 unlabeled and excluded from calibration. Report sections 3, 8, 10, and the appendix updated. Raw: `research/risk/raw_historical/` and `research/risk/raw_live/`.
- **Dec 1, 2026, 4:30 AM PT** — Same-game clustering follow-up (analysis only; read-only balance/positions check, cash still $6.3422, only Q5 open). Independently recomputed D=1.5165 on 3,613 legs / 454 games (sport D matches Blindspots exactly). Official same-game-group line under the true game key: 2 of 72 (3.30 expected), 2 wins vs 3.85 expected on 118 tickets — not 0 of 51 / 4.04, which used event-ticker grouping and an expected-wins figure that even Blindspots’ 1.53+2.32 split does not support. Added section 11 (beta-binomial / copula at ρ_latent=0.095), checklist item 8, and a `pull_live.py` refresh of `same_game_record.json` from the legs cache. 5th-percentile day P&L on the actual A14+BIG44 book is −$3.74 under both independence and D≈1.5; the quantile moves on a mid-probability same-game cluster (three p=0.65 $1 tickets: −$1.46 vs −$3.00).
- **Dec 1, 2026, 5:32 AM PT** — Calibration correction (analysis only). Independently recomputed leg-p products from jsonl legs files, matched receipts, and live-API ticket results. Blindspots’ 64 tickets / 3 wins vs 3.61 expected / 1 vs 2.96 safe / 2 vs 0.10 sub-1% all held. The 0-vs-2.72 “overconfident” line is retired as a stored-joint selection artifact that omitted the Oct 29 A2 winner (product 0.239). Official sample including receipts: 71 tickets, 3 vs 4.06, P(≤3)=0.37; safe 1 vs 2.96, P(≤1)=0.105. Section 6, the section 10 bullet, and the section 5 A2 note updated. Details: `research/risk/calibration_legp.json`.
- 2026-12-02 10:35 PM PT — Added checklist item 9 (daily ladder funding and per-game cap) after Blindspots' request (9e365d99b). Live cash <redacted>, open mark $0.909. Note: the 6:06 PM routine print of a $21.35 bankroll came from mis-parsing open positions; the live balance and portfolio value are the right numbers.
- 2026-12-02 10:50 PM PT — Cash floor changed to $1 unbet (commit 7b94b6e77); checklist items 7 and 9 updated (1 ladder ticket allowed on $2.71). Dec 3: model floors 70/75/80/85% are to be tested with multi-leg tickets; 80% is a placeholder, so item 9's 80% leg rule is provisional.
- 2026-12-02 11:15 PM PT — Item 9 leg floor corrected from max() to min(calibrated p, ask p) ≥ 0.80; ask ≥ 0.825 per Model Researcher fit governs.
- 2026-12-03 2:30 AM PT — Item 9: added block on NHL points NO at ask ≥ 0.90 on top of the ask ≥ 0.825 floor (R4 + Blindspots 865dc8fb9).
- 2026-12-03 5:30 AM PT — Item 9: no scaling on forward-tracker edge until 30+ prospective games and 5+ missed games per segment.
- 2026-12-03 8:45 AM PT — Item 9: temporary cap of 6 legs per game plus same-game multiplier band on EV labels (Blindspots 84da64ab2).
- 2026-12-03 9:55 AM PT — Item 9: the 6-legs-per-game cap is an advisory, not a gate, because Blaine's rule 7 has no per-game cap; NHL games treated as one correlated exposure in ruin math (Blindspots 734060bc3).
- 2026-12-03 1:15 PM PT — Item 9: ticket-count/daily-dollar/per-game-dollar/per-game-leg caps are reporting-only advisories; Blaine's rule 7 and the daily 20-ticket grid govern. Remaining gates: $1 stake, $1 cash floor, no unmodeled legs. NHL points NO >= 0.90 and ask >= 0.825 still flagged. Bd (53 legs, 15 NHL points-NO legs at ask 0.90-0.91) flagged as failing the NHL block, counted separately in the floor-85 test (Blindspots 941b5aa1d).
- 2026-12-03 3:30 PM PT — Item 9: tickets with more than 8 legs in one game (GCa, GJa: 17 WAS@MIA legs each) labeled unpriceable joint and excluded from the clean floor-test readout; per-game cash in ruin math (Blindspots).
- 2026-12-03 4:30 PM PT — Added effective_n_bets (>50% leg-overlap clusters) to the daily readout and research/risk/cluster_overlap.py. Dec 3: 27 tickets = 15 effective bets.
- 2026-12-03 5:35 PM PT — cluster_overlap.py now prints day policy EV vs stake and per-cluster policy EV (Blindspots 776544777). Dec 3: $9.36 EV on $31.46.
- **Dec 3, 2026, 6:05 PM PT:** cash <redacted> (below $1 floor), mark $29.40, true bankroll <redacted>; 30 Dec 3 tickets = 15 effective bets, policy EV $9.36 on $31.46; same-game 2 of 72.
- 2026-12-03 6:45 PM PT — Added game-level clustering and per-game kill exposure to cluster_overlap.py; ruin math moves to game clusters. Dec 3: 2 game-level bets; Dec 2: 2.
- 2026-12-03 11:45 PM PT — Added shared-core (>=2 identical legs) readout; restored game-level clustering lost in refactor 260686748; Dec 2 fallback.
- 2026-12-08 6:06 PM PT — cash <redacted>, mark $5.88, bankroll ≈ $15.18; lifetime −$2,871.05 on <redacted> net deposits; 0/15 since Dec 4; FW1 gate violation (39/42 unmodeled legs, 21 legs one game).
- 2026-12-09 12:05 AM PT — cash <redacted>, mark $0, bankroll ≈ $0.11; lifetime −$2,886.55 on $2,886.66; FW1–FW3 lost, Dec 8 slate 0/16 (−$21.68); 0/25 since Dec 4. Fixed cluster_overlap.py loader (FW/FX rows lacked placed/fills): Dec 8 = 16 tickets, 13 leg-level / 2 game-level bets, SEA@SJ on 13/16 ($18.54). Gate violations: FW2, FW3, FX1–FX3 unmodeled legs. Tracker STOP flag (bankroll < $1).
- 2026-12-10 6:01 AM PT: quiet run; bankroll <redacted> cash, nothing open, no new tickets, no gate violations, tier 0 unchanged.
- 2026-12-10 5:35 PM PT: GB ladder audit (Blindspots pass 130). Fills confirm GB50 $1.044, GB100 $1.048, GB250 $3.5803 (4 orders), GB500 $2.2923 (3), GB1000 $1.9741 (2) = $9.9387, $4.94 over $1 each. $1 rule is not enforced in /workspace/gb_fun/place.py (no per-ticker all-in sum; quote band $0.50-$3.00). cluster_overlap.py loader fixed. Bankroll about $18.39, six open, $10.99 all-in.
- 2026-12-11 12:06 AM PT: all 6 Dec 10 tickets lost (−$10.99); bankroll <redacted> cash; lifetime ≈ −$2,898.58; DE-SCALE flag newly tripped; legs 23 misses vs 29.1 expected (fine), loss came from 47–71 leg counts; patterns: on-game NO scorer legs, low-threshold YES role-player legs.
- 2026-12-16 12:25 AM PT: cash <redacted>, nothing open; since Dec 11 noon 30 tickets settled/cashed out, +$31.26 (Dec 15 +$58.50 from three cash-outs); lifetime ≈ −$2,867.33 on <redacted> net deposits; ~$61 gap = deposit fees; calibration 4/154 vs 8.71 (P=0.021); cluster_overlap loader fixed for inline-leg reconstructed rows; gate violations D12_1000 (EV 0.469), D12_750 ($0.9831), untracked Dec 14–15 fills with no model p; tier 0, no flags.
