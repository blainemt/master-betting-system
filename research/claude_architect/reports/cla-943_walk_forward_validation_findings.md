# CLA-943 — Walk-Forward Validation: the GB-145 "Findings" (pass 4): forward price test on the Dec 27–30 fills

Chief Quant / Pre-Live Auditor, 2026-12-30 (session 06:18–06:50 AM PT). Research only: no orders, no RFQs, no database opened, no production file edited, nothing committed. Topic source: section 3 "Findings" of `research/discovery/all_sport_booster_universe.md`. Earlier passes on this heading: CLA-177 (pass 1) and CLA-206 (its follow-through). CLA-682 and CLA-780 carry the same title but test other discovery files.

## Executive summary

1. **New data, prices only.** CLA-206 ended with "no new data has arrived". Since then 110 priced core-sport combo fills were placed (Dec 27–30). Their game results are sealed, but their prices are not results, so every pricing rule CLA-177 froze on Dec 27 can be scored forward. No result for a Dec 27+ game was read.
2. **CLA-177's frozen price curve survives, with a bias.** On 71 pregame forward fills with verifiable asks it cuts the log price error from 1.12 (rule "fill = product of asks") to 0.49, but it now over-predicts the markup by 0.13 on average and by 0.35 on Dec 29.
3. **The decay CLA-177 blamed on posted multiple is mostly a legs-per-game effect.** A two-term model fit only on Dec 23–26 fills (markup grows with posted multiple × ln(legs per game)) scores 0.36 forward against the curve's 0.49, winning Dec 27 and Dec 29 and losing Dec 28 by 0.006. CLA-177's own frozen stack add-on (0.058 on top of the curve) makes things worse (0.59).
4. **GB-145 finding 1 holds further than CLA-177 said.** Twelve one-leg-per-game tickets on Dec 29 (52x–1,738x posted) filled at the ask product (mean log markup −0.01), where the curve predicted about half the posted payout. Same-day tickets with 2–6 legs per game filled at 36–75% of posted. Caveat: one day, two ticket families, 66–77% NCAAB team legs.
5. **Finding 2 (same-game legs cost payout) is right in direction, wrong in form.** There is no fixed per-leg haircut; the cost scales with posted multiple and legs per game. Day-fixed-effect coefficient 0.103 (SE 0.022, 43 wave clusters, 6 days); 0.069 (SE 0.021) with leg-mix controls; forward-only with controls 0.043 (SE 0.025).
6. **Three earlier results replicate forward:** the price grid (110 of 110 fills on it; one tick is 5%+ of the price on 47), trim-to-rung (48% of pregame fills landed 5%+ over their rung; trimming gives a median 1.34x win chance, CLA-206 found 1.33x), and the 98.5¢ cap (all 116 pregame leg slots at 98.5¢+ were too small to move the fill price by one tick: miss risk for zero payout).
7. **Hit rate and calibration: no new evidence is possible until the holdout opens.** Verdict stays REJECT as a hit-rate feature. A sealed forecast for 1,533 unique placed legs and 110 tickets is saved so the day Blaine unseals Dec 27+ it can be scored in one pass.
8. **Verdict:** REJECT (hit rate) / SHADOW the stack price model S943-1 in place of the zone curve / KEEP the 98.5¢ cap and trim-to-rung recommendations from CLA-206 / RETIRE the frozen 0.058 add-on. Nothing here changes live code or tickets.

---

## 0. Verdict table

| GB-145 finding | State after CLA-177 / CLA-206 | What the Dec 27–30 fills add | Verdict now |
|---|---|---|---|
| F1 independent legs are paid at full standalone odds | "True below 20x posted, false above" | One-leg-per-game tickets filled at the ask product up to about 1,700x posted (12 tickets, one day). The zone decay is largely a stacking effect | **Shadow S943-1**; F1 restated as "true when legs are one per game" (lead, not yet certified) |
| F2 same-game legs are haircut to 92–96% | Fixed haircut rejected; legs-per-game term 0.058 in shadow | Legs-per-game term is the main driver forward, but as an interaction with posted multiple, and it replaces most of the zone curve instead of adding to it | **Retire the 0.058 add-on; shadow the stack form** |
| F3 a 99–100¢ leg can cost payout | Cap at 98.5¢ promoted for surplus legs (CLA-206) | 149 leg slots at 98.5¢+ on 35 of 110 forward fills; all 116 pregame ones are below one price tick. No sign they worsen the fill (sign flips across days) | **Keep the cap recommendation**; maker-absence claim still unresolved |
| F4 makers differ; take the best quote | Confirmed on 96 multi-quote requests | Not testable forward: fill rows log only the accepted quote and our own requester id | Unchanged |
| F5 0.1¢ grid, rounding immaterial | Grid confirmed, "immaterial" rejected | 110 of 110 on grid; 70 fills below $0.01; median tick 3.3% of price | **Confirmed forward** |
| Hit rate / calibration of 90%+ legs, floors, NO ceilings, tail boosters | No effect in any segment | Outcomes sealed; pre-holdout check on a second extract agrees with earlier passes | **REJECT as a hit-rate feature** |

---

## 1. Scope, data, sealing, method

### 1.1 What is new against the earlier passes

- CLA-177 fit its price curve on 344 tickets through Dec 26 and froze it (`cla-177_walk_forward_validation_findings.md:99`, `:509`, `:617`: slopes 1.000 / 0.851 / 0.567 / 0.160, i.e. markup `0.149·h1 + 0.284·h2 + 0.407·h3`). Its stack term is at `:168` and `:514` (`0.058 · h1 · ln(lpg)`).
- CLA-206 replayed the rules on the same tickets and said every result was "a replay on tickets placed before the rules were written".
- This pass scores those frozen numbers on fills placed after they were written. That is a true forward test for the pricing claims. It is not a forward test for hit rate.

### 1.2 Data

| Panel | Rows | Dates | Source |
|---|---|---|---|
| Combo fill rows | 201 `event == "combo_fill"` rows; 193 with a leg list | placed Dec 23–30 | `data/real_kalshi_combos.jsonl` |
| Priced core-sport tickets | 184 (every leg has an ask, a fill price exists, all legs in the six core sports) | 74 placed Dec 23–26 ("train"), 110 placed Dec 27–30 ("forward") | `CLA-943_scripts/tk943.jsonl` |
| Fill-leg slots | 9,801 | same | `CLA-943_scripts/lg943.jsonl` |
| Forward pregame tickets | 84, of which 71 have a bid on every leg | Dec 27: 28, Dec 28: 15, Dec 29: 36 (23 with bids), Dec 30: 5 | same |
| Forward tickets with in-play legs | 26 | Dec 28: 15, Dec 29: 11 | in-play count joined from `CLA-884_scripts/tk.jsonl` |
| Pre-holdout outcome check | 3,077 graded fill-leg slots | fills Dec 23–26, games before Dec 27 | `CLA-884_scripts/fx.jsonl` |

`CLA-079_scripts/obs.jsonl` (CLA-177's pricing panel, back to Oct 21) is no longer on disk, so "train" here is only the Dec 23–26 fills. CLA-177's coefficients are used exactly as published.

### 1.3 Sealing

- From the ticket ledger only `combo_fill` rows were parsed, and only placement-time fields (leg asks and bids, fill price, stake, payout, tags, clocks). Settlement, regrade and leg-grade rows were never parsed (`s1_build_panel.py`).
- From `fx.jsonl` an outcome was used only when the ticker date token is before 26DEC27. Check: 3,077 pre-holdout slots carry an outcome, 6,362 later slots carry none.
- No database, network call, RFQ or order.

### 1.4 Definitions

| Symbol | Definition |
|---|---|
| `A` | product of the leg asks at placement (side ask) |
| `P` | fill price of the combo contract (contract-weighted `yes_price_dollars` over the fills; excludes the fee) |
| `u` | `ln(1/A)`; posted multiple is `1/A` |
| `y` | `ln(P/A)`, the log markup. 0 means "paid the product of the asks"; `exp(−y)` is the share of posted payout kept before fee |
| `h1, h2, h3` | `max(u − ln 20, 0)`, `max(u − ln 300, 0)`, `max(u − ln 3000, 0)` |
| `lpg` | legs ÷ distinct games on the ticket |
| pregame | no in-play leg on the ticket |
| has-bid | every leg carries a bid, so the ask can be width-checked. 22 fills (9 on Dec 26 in the `D26_PROT` / `D26EVE_PROT` families, 13 on Dec 29 in the `RINSER` families) have no bids and are kept out of the scored set |
| wave family | ticket tag with the rung and top-up suffix removed; the clustering unit |

Errors are in log units: 0.10 is about 10% of payout.

### 1.5 Limits

1. Prices are observational. Ticket builders chose leg count, games and leg types together.
2. Six fill days in total, three informative forward days (Dec 30 has five short tickets below 20x where every model predicts zero).
3. Ladder rungs inside a wave share most legs, so 71 tickets are far fewer independent looks; standard errors are clustered by day × wave family (43 clusters) for that reason.
4. Dec 29's one-per-game tickets are mostly NCAAB team legs. One leg per game, NCAAB and "team legs only" cannot be fully separated (§2.4).
5. One inline analysis command was refused by the permission layer (a formatting rule); the same code was re-run from script files, nothing was skipped.

---

## 2. Forward test of the price rules (F1, F2)

### 2.1 Frozen rules against forward fills

Pregame forward fills with a bid on every leg. Cells are bias / RMSE of `y − prediction`.

| Placed | Tickets | No rule (fill = ask product) | CLA-177 frozen curve | Curve + frozen 0.058 stack | Stack model fit on Dec 23–26 only |
|---|---|---|---|---|---|
| Dec 27 | 28 | +0.963 / 1.599 | −0.069 / 0.449 | −0.428 / 0.626 | −0.106 / **0.430** |
| Dec 28 | 15 | +0.629 / 0.832 | +0.016 / **0.406** | −0.324 / 0.541 | +0.010 / 0.412 |
| Dec 29 | 23 | +0.322 / 0.557 | −0.345 / 0.619 | −0.477 / 0.648 | +0.083 / **0.267** |
| Dec 30 | 5 (all under 20x) | +0.046 / 0.084 | same | same | same |
| **All** | **71** | +0.620 / 1.120 | −0.133 / 0.489 | −0.388 / 0.594 | −0.010 / **0.364** |
| 20x–3,000x posted only | 59 | +0.397 / 0.610 | −0.214 / 0.501 | −0.445 / 0.633 | −0.025 / **0.353** |

Stack model: `y = 0.106 · h1 · ln(lpg) + 1.287 · h3`, fit on the 55 has-bid pregame fills of Dec 23–26 and never refit.

Other forms fit on the same train rows, forward RMSE over the 71: zone curve refit 0.637; zone + stack 0.390; `h1` + stack 0.665; single stack term 0.684 (0.367 inside 20x–3,000x). With the 13 no-bid tickets added back (84 tickets, coefficients refit with the no-bid train rows): no rule 1.224, frozen curve 0.617, stack model 0.407.

Reading:
- The frozen curve is still a large improvement on "no rule" and was nearly unbiased on Dec 27 and Dec 28.
- Its error on Dec 29 is the interesting part: it expected heavy markup at 500x–1,700x and the one-per-game tickets did not pay it.
- Adding CLA-177's stack term on top of the curve double counts: the curve was fit on tickets with a median of five legs per game, so it had already absorbed stacking.

### 2.2 The Dec 29 same-day contrast

All pregame, all placed on Dec 29. Same day, same maker population, different construction.

| Family | Tickets | Legs per game | Posted multiple | Mean `y` | Share of posted payout kept | Frozen curve expected | Leg mix |
|---|---|---|---|---|---|---|---|
| `D29_PM` | 7 | 1.00–1.37 | 52x–1,399x | −0.069 | 1.07 | 0.58 | 70% NCAAB; game totals 226, spreads 120, team totals 41, player NO 28, `*PROT` YES 9, moneylines 8 |
| `D29_RETRY` | 5 | 1.00 | 950x–1,738x | +0.067 | 0.94 | 0.35 | 76% NCAAB; game totals 240, spreads 92 |
| `D29_OPEN` | 5 | 2.33–5.80 | 42x–413x | +0.289 | 0.75 | 0.74 | NBA/NHL; `*PROT` YES 150, team totals 54, spreads 43 |
| `D29_NBANHL` | 6 | 4.44–5.94 | 98x–1,607x | +1.021 | 0.36 | 0.45 | NBA/NHL; player NO on `*PROT` series 198, team totals 90, game totals 89, spreads 64, `*PROT` YES 43 |
| `D29_RINSER_*` (no bids, not scored) | 13 | 1.00 | 32x–236x: `y` −0.54 to −0.02; 9,326x–69,802x: `y` +1.03 to +3.33 | — | — | — | 100% NCAAB spreads and moneylines (one NBA ticket) |

- The 12 has-bid one-per-game tickets average `y` = −0.012. Their fitted credit slope `d ln(1/P) / du` is 0.877 (13 tickets with one from Dec 25), with `y` moving from about −0.25 at 50–100x to about +0.2 at 1,400–1,700x. So there is still some decay with size, but far less than the curve's.
- Against the product of leg mids instead of asks the same ordering holds: `D29_PM` +0.18 to +0.98, `D29_OPEN` +0.62 to +1.23, `D29_NBANHL` +1.55 to +2.37. `D29_RETRY` is +1.40 to +1.55 on that basis because 6–8 of its legs had asks more than 3¢ above the mid; "paid the ask product" is easier when asks are wide (the CLA-884 trap), so the ask-basis 0.94 flatters that family.

### 2.3 Legs per game inside posted-multiple zones

Pregame fills, share of posted payout kept `exp(−mean y)`; tickets in brackets. Forward cells include the no-bid tickets.

| Zone | Window | lpg ≤ 1.5 | 1.5–3 | 3–6 | 6+ |
|---|---|---|---|---|---|
| 20x–300x | train | — (1) | 1.01 (3) | 0.81 (13) | 0.69 (11) |
| 20x–300x | forward | 1.23 (9, Dec 29) | 0.79 (7) | 0.79 (10) | 0.81 (5) |
| 300x–3,000x | train | — | 0.72 (1) | 0.61 (3) | 0.42 (13) |
| 300x–3,000x | forward | 0.91 (8, Dec 29) | 0.47 (1) | 0.48 (12) | 0.48 (12) |
| above 3,000x | forward | 0.15 (8, no-bid) | — | 0.05 (4) | 0.07 (3) |

With each ask capped at mid + 2¢ (removes the wide-ask flattery), forward 20x–3,000x: 0.92 (17), 0.73 (8), 0.58 (22), 0.53 (15).

Honest reading: in the train window the gradient is smooth. In the forward window it looks more like a step between "one per game" and "more than one" than a log curve; the `ln(lpg)` form is a convenience that fits both. Above 3,000x everything pays badly regardless of construction (the `h3` term).

### 2.4 Regression with day fixed effects

Has-bid pregame tickets at 20x–3,000x posted, `y` on day dummies, `h1` and `h1·ln(lpg)`; standard errors clustered by day × wave family.

| Sample | n / days / clusters | `h1` | `h1·ln(lpg)` | t |
|---|---|---|---|---|
| All | 97 / 6 / 43 | −0.010 (0.043) | **0.103 (0.022)** | 4.7 |
| All + controls (`*PROT` YES share, player-NO share, NCAAB share) | 97 / 6 / 43 | 0.089 (0.031) | **0.069 (0.021)** | 3.3 |
| Forward only | 59 / 3 / 13 | 0.012 (0.047) | 0.095 (0.025) | 3.8 |
| Forward only + controls | 59 / 3 / 13 | 0.143 (0.036) | 0.043 (0.025) | 1.7 |
| Train only | 38 / 3 / 30 | −0.182 (0.143) | 0.189 (0.064) | 3.0 |
| All, markup measured against mid product | 97 / 6 / 43 | 0.107 (0.096) | 0.145 (0.045) | 3.2 |
| All, mid basis + controls | 97 / 6 / 43 | 0.158 (0.131) | 0.143 (0.067) | 2.1 |
| All, ask basis + total ask-width control | 97 / 6 / 43 | −0.004 (0.044) | 0.106 (0.021) | 5.0 |

- Leave-one-day-out, stack coefficient: 0.075 to 0.122 without controls; 0.045 to 0.098 with controls. Dropping Dec 29 entirely leaves 0.075 (SE 0.034), so the effect does not rest on that day.
- Control coefficients in the pooled fit: NCAAB share −0.80 (SE 0.38), player-NO share −0.71 (SE 0.43), `*PROT` YES share −0.04 (SE 0.29). The NCAAB term is the unresolved confound: NCAAB-heavy tickets are also the one-per-game tickets.
- Once the stack term is in, posted multiple by itself (`h1`) is zero without controls. That is the sense in which CLA-177's zone decay was "mostly stacking".
- The forward-only fit with controls is t = 1.7. That is below the program's forward gate of 3.0, which is why this stays in shadow.

### 2.5 What this means for F1 and F2

- **F1** as written by GB-145 ("independent legs are paid at essentially full standalone odds") was tested there on one 4-leg base. CLA-177 narrowed it to "below 20x". The forward fills say the narrowing was too strong: with one leg per game the ask product was paid up to roughly 1,000x and about 80% of it at 1,400–1,700x. Evidence grade: one day, two families, sport-confounded. A lead.
- **F2** as written ("same-game legs return 92–96% of face value") stays rejected as a constant. The surviving statement is: at posted multiple `M` above 20x, a ticket with `k` legs per game keeps about `(20/M)^(0.106·ln k)` of posted payout. Examples from the frozen model:

| Posted | 1 per game | 2 per game | 3 per game | 5 per game | 8 per game |
|---|---|---|---|---|---|
| 100x | 1.00 | 0.89 | 0.83 | 0.76 | 0.70 |
| 250x | 1.00 | 0.83 | 0.75 | 0.65 | 0.57 |
| 500x | 1.00 | 0.79 | 0.69 | 0.58 | 0.49 |
| 1,000x | 1.00 | 0.75 | 0.63 | 0.51 | 0.42 |

- **Supply limit.** One leg per game at a 92¢ average needs 47 legs for 50x, 56 for 100x, 67 for 250x, 83 for 1,000x. Only NCAAB-sized slates have that many games, and NCAAB legs are excluded from live tickets by standing order. On a 10–16 game NBA/NHL/NFL slate the 50X–1000X rungs force 3–8 legs per game, so the stack cost is the price of the rung, not an avoidable mistake. The actionable part is smaller: at a fixed rung, prefer the build with more games and fewer legs per game, and expect the table above when judging a quote.

---

## 3. The other findings, forward

### 3.1 F3 — legs at 98.5¢ and above

| Placed | Fills | Fills carrying a 98.5¢+ leg | Leg slots at 98.5¢+ | Leg slots at 97¢+ |
|---|---|---|---|---|
| Dec 27 | 28 | 5 | 20 | 109 |
| Dec 28 | 30 | 15 | 61 | 208 |
| Dec 29 | 47 | 15 | 68 | 161 |
| Dec 30 | 5 | 0 | 0 | 0 |

- Pregame: 116 slots (`*PROT` YES 50, moneylines 36, spreads 15, game totals 8, player NO 7). **Every one is smaller than one price tick even at full credit**, so none could raise the payout. In-play: 33 slots, 31 below one tick.
- CLA-206 measured such legs at 97.6% (783 quoted legs, 19 misses). At that rate the 35 affected tickets, with 4.3 such slots each, gave up about 10% of their win chance for no payout. This is an expectation from pre-holdout rates, not a graded result.
- GB-145's actual claim (the leg drives the best maker away) finds no support: within-day price residual for tickets with and without such legs was −0.28 vs +0.35 (Dec 27), −0.09 vs +0.04 (Dec 28), +0.20 vs +0.09 (Dec 29).

### 3.2 F4 — makers and quotes

Not testable on forward fills. `chosen_quote` in the fill rows holds the accepted quote and `rfq_creator_id`, which is our own requester id (one value on 178 of 184 tickets); there is no quote-maker field and no losing quotes. A re-quote field exists on 18 forward rows; 4 report an improvement. Logging gap, see §6.4.

### 3.3 F5 — price grid

110 of 110 forward fills sit on the grid ($0.0001 below $0.01, $0.001 above). 70 fills are below $0.01. One tick is 3.3% of the price at the median, 5% or more on 47 fills and 10% or more on 19. CLA-177's "rounding is not immaterial" holds forward.

### 3.4 Trim to rung (CLA-206 rule R1′)

71 pregame forward fills carry a rung tag. Net multiple (payout ÷ all-in stake) ÷ rung:

| | Count | Share |
|---|---|---|
| 5% or more over the rung | 34 | 48% |
| within 5% | 11 | 15% |
| more than 5% under | 26 | 37% |

- Percentiles 10/25/50/75/90: 0.30, 0.64, 1.04, 1.20, 1.34. Median by rung: 50X 1.10 (11), 100X 1.18 (14), 250X 1.07 (13), 500X 1.07 (16), 1000X 0.94 (17).
- Replaying the trim on the 34 over-rung tickets (drop lowest-ask legs while the predicted net multiple stays at or above the rung): 134 legs dropped, median win chance up 1.34x at the ask. CLA-206 found 52% over-rung and 1.33x. The flag rate and size replicate; whether a losing ticket would have been saved cannot be known until the holdout opens.
- 25 tagged fills with in-play legs landed at a median 0.11 of their rung label (CLA-884's mixed-phase result, seen again).

### 3.5 Mixed-phase tickets

Dec 28, 15 tickets mixing in-play and pregame legs: mean `y` +1.31 against +0.40 expected by the frozen curve. Dec 29, 11 short all-live tickets (median 4.2x posted): `y` +0.07. Below 20x F1 holds even in play; no pregame price model should be applied to a mixed ticket.

---

## 4. Hit rate and calibration

### 4.1 What can and cannot be measured

Every game on the 110 forward tickets is Dec 27 or later, so realized hit rate, calibration and Brier score on new legs are sealed. The table below is a consistency check on a different extract (CLA-884's fill-leg slots, fills of Dec 23–26, unique legs, games before Dec 27). It overlaps the CLA-177/206 panels in time and is not new evidence.

| Ask band | Segment | Legs | Games | Mean ask | Mean mid | Hit | Hit − mid (game-clustered SE) | Brier ask / mid |
|---|---|---|---|---|---|---|---|---|
| 90–98.5¢ | Player NO ceilings | 304 | 37 | 93.5 | 92.4 | 93.1 | +0.7 (1.6) | 0.0640 / 0.0641 |
| 90–98.5¢ | `*PROT` YES below 96¢ | 204 | 28 | 92.2 | 91.0 | 86.3 | **−4.7 (2.6)** | 0.1215 / 0.1196 |
| 90–98.5¢ | `*PROT` YES 96¢+ | 55 | 22 | 97.2 | 95.7 | 100.0 | +4.4 (1.1) | 0.0009 / 0.0021 |
| 98.5¢+ | Player NO ceilings | 32 | 13 | 99.0 | 97.8 | 100.0 | +2.2 (0.7) | — |
| 98.5¢+ | `*PROT` YES | 22 | 11 | 99.1 | 98.3 | 100.0 | +1.7 (0.6) | — |
| 80–90¢ | Game-line NO (totals, spreads) | 74 | 14 | 85.5 | 84.8 | 87.8 | +3.1 (4.0) | 0.1042 / 0.1052 |
| 80–90¢ | Game-line YES | 39 | 9 | 86.0 | 85.2 | 89.7 | +4.6 (7.5) | 0.0907 / 0.0917 |
| 80–90¢ | Player NO ceilings | 205 | 27 | 86.2 | 85.3 | 89.8 | +4.4 (2.3) | 0.0931 / 0.0942 |
| 80–90¢ | `*PROT` YES below 96¢ | 221 | 29 | 85.8 | 84.7 | 82.8 | −1.9 (3.1) | 0.1433 / 0.1428 |

Game-line legs at 90¢+ had fewer than 20 unique graded legs in this extract. The picture matches the earlier passes: the only segment off its price is `*PROT` YES below 96¢. None of the GB-145 pricing findings moves any of these numbers.

### 4.2 Sealed forecast (pre-registered, scored when Blaine opens Dec 27+)

File: `CLA-943_scripts/sealed_forecast_dec27_30.json`, frozen at 06:35 AM PT Dec 30, built from asks and bids at fill. 1,533 unique placed legs, 110 tickets. Two frozen hypotheses per leg: **H_mid** (p = mid) and **H_hc** (`*PROT` YES at 90–96¢: mid − 4.5 points; at 80–90¢: mid − 2 points; any leg at 98.5¢+: at most 97.6%).

| Test | Legs (games) | Expected hits H_mid | Expected hits H_hc | Pre-registered reading |
|---|---|---|---|---|
| T1 `*PROT` YES, ask 90–96¢ | 263 (34) | 237.9 (90.5%) | 226.1 (86.0%) | 232 hits or fewer supports the haircut; 233 or more supports the mid. The two are about 2 SD apart |
| T2 team-level boosters 90–98.5¢, no NCAAB (totals NO 37, totals YES 46, spreads 125, team totals 140, moneyline 1) | 349 | 318.7 (91.3%) | same | Calibrated if 307–331 hits. First adequately sized booster sample: larger than all 212 pre-holdout booster legs in CLA-206 |
| T3 NCAAB team legs 90–98.5¢ (64 without a bid) | 256 (119) | 233.6 (91.3%) | same | 224 or fewer supports keeping NCAAB off tickets (CLA-177 measured −7.2 points on NCAAB totals) |
| T4 player NO, 90–98.5¢ | 155 (20) | 140.4 (90.6%) | same | Calibrated if within ±9 hits (20 games only) |
| T5 `*PROT` YES 96¢+ (90–98.5¢ band) | 53 (22) | 50.2 | same | add to the running 96¢+ count |
| T6 legs at 98.5¢+ | 34 | 33.1 | 32.8 | too few to separate; add to the running count |

Ticket level (independence across legs assumed):

| Cell | Tickets | Staked | Expected winning tickets H_mid / H_hc |
|---|---|---|---|
| Pregame, lpg ≤ 1.5, has-bid | 17 | $47.14 | 1.71 / 1.63 |
| Pregame, lpg ≤ 1.5, no-bid | 13 | $33.48 | 0.07 / 0.07 |
| Pregame, lpg 1.5–3 | 8 | $29.88 | 0.05 / 0.03 |
| Pregame, lpg 3–6 | 26 | $83.91 | 0.06 / 0.02 |
| Pregame, lpg 6+ | 20 | $81.14 | 0.02 / 0.005 |
| With in-play legs | 26 | $99.22 | 2.78 / 2.72 |

Scoring rule when unsealed: Brier and log loss of H_mid against H_hc on T1; hit − mid with game-clustered SE on T2–T4; ticket winners against the expected counts. No refitting of either hypothesis on the unsealed data.

---

## 5. Combo multiplier efficiency in dollars

Value per $1 staked = (payout ÷ all-in stake) × joint probability, with the joint taken as the product of leg mids (prices only; fee included through the all-in stake).

| Pregame forward tickets | Tickets | Staked | Max payout | Value per $1 at mid | at H_hc | at ask product |
|---|---|---|---|---|---|---|
| lpg ≤ 1.5 (has-bid) | 17 | $47.14 | $21,545.88 | 0.56 | 0.53 | 0.97 |
| lpg 1.5–3 | 8 | $29.88 | $2,697.86 | 0.45 | 0.31 | 0.69 |
| lpg 3–6 | 26 | $83.91 | $22,522.67 | 0.25 | 0.12 | 0.56 |
| lpg 6+ | 20 | $81.14 | $35,127.82 | 0.13 | 0.04 | 0.52 |
| All pregame | 84 | $275.54 | $120,817.05 | 0.36 | 0.27 | 0.67 |
| With in-play legs | 26 | $99.22 | $5,649.08 | 0.32 | 0.26 | 0.44 |

- Under "the mid is the leg probability", no cell reaches $1 of value per $1 staked. The best construction returns $0.56 and the heaviest stacking $0.13. With the `*PROT` haircut the stacked cells fall to $0.04–$0.12 because 49–58% of their leg slots are `*PROT` YES below 96¢ (798 of 1,636 slots at 3–6 legs per game, 1,070 of 1,846 at 6+).
- Two separate costs sit inside the stacked cells: the maker's stack markup (§2) and the leg class. The first is a price fact measured here. The second waits on T1.
- This does not say the tickets lose: it says the price paid is only justified if the legs hit well above their mid. Pre-holdout, only `*PROT` YES at 96¢+ and a few NO classes did.

---

## 6. Deliverables

### 6.1 Feature definitions (S943-1, shadow)

| Field | Definition |
|---|---|
| `ask_product` `A` | product of side asks of all legs at build time |
| `u` | `ln(1/A)` |
| `lpg` | `n_legs / n_distinct_games`; game key = ticker date-and-teams token |
| `markup_stack` | `0.106 · max(u − ln 20, 0) · ln(lpg) + 1.287 · max(u − ln 3000, 0)` |
| `markup_zone` (comparison) | `0.149·h1 + 0.284·h2 + 0.407·h3` (CLA-177) |
| `price_hat` | `A · exp(markup)`; `net_mult_hat = 1 / (p · (1 + 0.07 · (1 − p)))` (fee form inferred by CLA-884, not checked against Kalshi terms) |
| `value_per_usd_mid_hat` | `net_mult_hat × product of leg mids` |
| `n_legs_985`, `n_legs_985_subtick` | legs with ask ≥ 0.985; those with `−ln(ask) < ln(1 + tick/price_hat)` |
| validity flags | `LEG_WITHOUT_BID`, `IN_PLAY_LEGS_MODEL_NOT_VALID`, `LEGS_AT_985_PLUS` |

Thresholds: zone knots 20x / 3,000x posted; cap 98.5¢; tick $0.0001 below $0.01 else $0.001. Coefficients are frozen as of Dec 30 and must not be refit in place.

### 6.2 Pseudocode

```
for each candidate ticket (pregame, every leg has ask and bid):
    A   = prod(ask_i);  u = ln(1/A);  lpg = n_legs / n_games
    m_s = 0.106 * max(u - ln20, 0) * ln(lpg) + 1.287 * max(u - ln3000, 0)
    m_z = 0.149*h1 + 0.284*h2 + 0.407*h3
    log  A, lpg, m_s, m_z, price_hat_s = A*exp(m_s), price_hat_z = A*exp(m_z)
    log  n legs >= 0.985 and how many are below one tick
    after the fill:  y = ln(P/A);  log y - m_s and y - m_z
never block, reorder or reprice anything from this row
```

### 6.3 Prototype

`CLA-943_scripts/cla943_stack_price_shadow.py` (executed; `--selftest` passes). It reads one ticket as JSON on stdin and prints one shadow row. Self-test values: 83 legs at 92¢, one per game → posted 1,013x, expected net 947x; the same 83 legs at about five per game → expected net 477x; the zone curve says 373x for both.

### 6.4 Shadow output schema (`cla943_stack_price_shadow.v1`, one JSON line per ticket)

```
{"schema": "cla943_stack_price_shadow.v1", "ticket_id": "...", "status": "OK|NO_PRICE", "phase": "pre|live",
 "n_legs": 83, "n_games": 16, "lpg": 5.188, "max_legs_one_game": 5,
 "ask_product": 0.000987, "posted_mult": 1013.0, "u": 6.9207,
 "markup_stack": 0.6849, "markup_zone": 0.9304, "price_hat_stack": 0.00196, "price_hat_zone": 0.0025,
 "net_mult_hat_stack": 477.34, "net_mult_hat_zone": 373.44, "eff_hat_stack": 0.5041,
 "joint_mid": 0.00063, "value_per_usd_mid_hat": 0.2998,
 "n_legs_985": 0, "n_legs_985_subtick": 0, "rung": 500, "flags": [],
 "fill_price": 0.0021, "y": 0.755, "resid_stack": 0.070, "resid_zone": -0.175}
```

Logging additions needed for F4 (proposal only, not made): store every quote read for an RFQ with the quote's own creator id and timestamp, and store leg bids on every fill row (22 fills had none).

### 6.5 Promotion criteria for S943-1 (all required; any change to live code still needs Blaine's yes)

| Gate | Requirement | Status today |
|---|---|---|
| P1 scoring set | pregame, every leg with a bid, 20x–3,000x posted; frozen coefficients | defined |
| P2 forward accuracy | at least 8 new fill days and 80 tickets; stack RMSE ≤ 0.85 × zone-curve RMSE; wins on at least 6 of 8 days; absolute bias ≤ 0.10 | 3 informative days, ratio 0.74, wins 2 of 3, bias −0.01 |
| P3 forward coefficient | day-fixed-effect `h1·ln(lpg)` coefficient with leg-mix controls, forward data only, wave-clustered t ≥ 3.0 | t = 1.7 (3.8 without controls) |
| P4 de-confounding | at least 10 one-per-game tickets with under 25% NCAAB legs, or a same-minute paired quote read (needs Blaine's approval: research workers may not send RFQs) | 1 such ticket (Dec 25) |
| P5 outcome guard | after unsealing, team-level legs on spread-out tickets hit no worse than 2 points under their mid (T2, T3) | sealed |
| Kill | stack model loses to the zone curve over the next 8 fill days, or the P3 coefficient is zero or negative | — |

Standing recommendations from CLA-206 that this pass supports with forward flag counts (not adopted yet; Blaine's call): drop surplus legs at 98.5¢+ on pregame tickets; trim to rung when the expected net multiple is 5%+ over the rung.

---

## 7. Observations for Blaine from the forward fills (not judged here)

1. **NCAAB legs on live tickets.** Dec 29: 1,258 leg slots on 35 of 47 fills. Dec 30: 18 slots on 3 of 5 fills. The runbook's standing order says no NCAAB legs on live tickets unless Blaine directly changes it. CLA-884 raised Dec 29; Dec 30 is new. If Blaine asked for these, nothing to do.
2. **Player NO legs on `*PROT` series** (for example the NO side of a points, rebounds, threes or blocks `*PROT` market): 180 slots on Dec 27 and 256 on Dec 29. The standing orders say "no player NO ceiling traps"; whether these extreme ceilings are the allowed kind is Blaine's call.
3. **`*PROT` on YES props held.** Zero unprotected YES player-prop slots on any forward fill.
4. **`*PROT` YES below 96¢ is the bulk of the leg count:** 1,184 of 1,396 `*PROT` YES slots on Dec 27, 998 of 1,155 on Dec 28, 193 of 216 on Dec 29. This is the class that ran 4–6 points under its price before the holdout (T1 will settle it).
5. **`protected_picks` is false on 13 Dec 29 fills:** twelve pregame `RINSER` tickets (NCAAB spreads and moneylines only) and one in-play `D29_NIGHT_2` ticket (two game totals). None holds a YES player prop, so the `*PROT` rule is not broken on them; the standing order says every Kalshi parlay ticket uses Protected Picks, so whether the ticket-level setting should have been on is Blaine's call.
6. **22 fills carry no leg bids** (9 on Dec 26 in the `D26_PROT` / `D26EVE_PROT` families, 13 `RINSER` fills on Dec 29), so their quote width cannot be audited afterwards.

---

## 8. Multiple-testing ledger, unverified items, files

**Versions tried in this pass (all reported above):** price models: no rule, frozen curve, curve + 0.058 stack, five train-fit forms, two expanding refits (12). Bases: ask, mid, capped ask (3). Regression specifications: 8. Total 23 looks at one 184-ticket panel. The stack form was chosen after seeing the Dec 29 residuals, so its forward score is partly post hoc; gates P2–P4 are set on future fills for that reason. Ledger: `CLA-943_scripts/multiple_testing_ledger.jsonl`.

**Could not verify:**
- Maker identity and losing quotes on forward fills (not logged).
- Whether one-per-game pricing holds without NCAAB legs (one ticket).
- The fee formula (inferred from fills by CLA-884).
- Anything about outcomes on Dec 27+ games (sealed by rule).
- CLA-177's pre-Dec 23 pricing panel (file no longer on disk); its coefficients are taken from its report.
- MLB and NFL-only behaviour: no MLB legs exist; NFL legs appear only inside mixed NBA tickets.

**Files** (all under `research/claude_architect/reports/CLA-943_scripts/`):

| File | Content |
|---|---|
| `s1_build_panel.py` → `tk943.jsonl`, `lg943.jsonl` | ticket and leg panels from `combo_fill` rows, placement-time fields only |
| `s2_forward_tests.py` → `s2_results.json` | frozen-rule forward errors, tick grid, trim to rung, flag counts, pre-holdout check |
| `s4_stack_vs_zone.py` → `s4_results.json` | legs-per-game × zone tables, model comparison, 98.5¢ slots |
| `s5_dec29_listing.py` | per-ticket Dec 29 listing, capped-ask basis |
| `s6_filtered_tests.py` → `s6_results.json` | has-bid forward test, day-fixed-effect regressions, Dec 29 families |
| `s7_sealed_forecast.py` → `sealed_forecast_dec27_30.json` | sealed leg and ticket forecast |
| `cla943_stack_price_shadow.py` | shadow prototype with self-test |
| `s3_print.py` | table printer for stage 2 |
| `s8_checks.py` | checks behind §1.4, §5 and §7 (no-bid families, `protected_picks` false tickets, `*PROT` share of stacked tickets) |
| `multiple_testing_ledger.jsonl` | every model and specification tried in this pass |

Heavy compute: none needed; every stage runs in seconds locally on small JSON files, so nothing was offloaded.
