# CLA-398 — Leg-Selection Rules: Follow-through on CLA-370 (Source status)

Claude Architect, Worker 6. Written 2026-12-27, 9:10–9:20 PM PT. Research and spec only. No bet, RFQ, database, production file or daemon was touched. History used: slates through 2026-12-26. No result for any game on or after 2026-12-27 was opened. Every number comes from inline jq programs saved verbatim in `CLA-398_scripts/README.md` (Q1–Q6). Python was not run.

## 1. Verdict

CLA-370 turned the "Source status" heading into nine rules (SS-1 to SS-9). It left five things open. It had an untested independence rule for teammates of a doubtful player, exposure caps it had not fitted, a void payout seen once, an NHL coverage claim, and a possible clash between its 180-minute freshness rule and CLA-373's finding that early placement is safe. This follow-through tests each one against settled history. Four of the five change a rule.

1. **The teammate independence rule had the sign wrong for YES floors. Withdraw it for floors.** CLA-370 proposed: when a doubtful (SHOULD) player is kept, don't hold his teammates' legs on the same ticket. The data says the opposite for floors. When an NBA player was scratched after the tip − 60 price was set, his teammates' YES floors hit **7.2 points above their mid** (263 legs, 14 team-games, SE 2.9, z 2.5). The residual was positive in 11 of the 14 team-games. Teammates' NO ceilings went −1.4 (SE 3.3), and the opposing team's legs showed nothing. If the news was already out at tip − 60, the floors were priced (−0.2 at 85%+). So a scratch *helps* teammate floors. A SHOULD player plus his teammates' YES floors is a mild natural hedge, not a dependence violation. At decision time, teammates of a SHOULD player hit +2.9 on floors (SE 3.0), which is null and not negative. **New rule SS-10:** no teammate veto for YES floors. Keep the veto for teammate NO ceilings, which the standing order already bars as traps. The post-news under-pricing is logged as shadow lead **SCR-1**, not as a selector.
2. **A Kalshi void wastes multiplier; it does not lose the ticket.** On disk, 123 graded combos hold a void leg. 122 of them also had a miss. The one clean case (16 hits plus 1 void) settled `scalar` and paid 89.8% of the full payout. That is what you get if the voided leg is simply removed from the product. Under that rule a void is EV-neutral at a fair price and EV-positive when the ask is above the true probability. What it costs is the rung: a 1,000x ticket with one 0.90 leg voided pays about 900x. So SS-1's MUST veto is a **multiplier-efficiency rule**, and CLA-370 §5.4's "P(no absence)" is the chance the ticket pays its full rung, not the chance it survives. The rules are unchanged; the reason behind them is corrected. The payout rule rests on one observation and needs checking against Kalshi's rules text before it is relied on.
3. **NHL voids are not near zero.** CLA-370 SS-5b said placed NHL props had 0 voids in 77 legs. Those 77 were YES legs. Placed NHL **NO** player legs voided **22 times in 1,482 unique legs (1.48%)**: 12 of 502 goal legs, 9 of 879 points legs and 1 of 101 assist legs. That is 2.3 times the NBA PASS rate of 0.63%, and NHL has no availability label on disk. The DailyFaceoff lineup snapshots are fetched once a day at about 6:18 PM PT, after most puck drops, and stored gzipped. **SS-5b is revised:** NHL player legs count as `UNVERIFIED` until the 2:30 PM PT goalie and injury reports, and they sit under the 20% exposure cap.
4. **SS-2 and CLA-373 fit together once you split the cases.** Of 878 NBA player-games NOT_LISTED at tip − 360, 11 voided (1.25%). A re-check at tip − 60 flagged 7 of those 11 (3 Out, 4 Questionable), leaving 4 of 864 (0.46%) unflagged. Early placement is safe on *accuracy*. Legs placed early still carry 2.7 times the residual void rate, because they can't be swapped after placement. **SS-2 v2:** build and place early if you like, but the swap check needs a snapshot no more than 180 minutes old at placement. A ticket placed more than 180 minutes before tip counts its players as UNVERIFIED (20% cap).
   - **Correction to CLA-373.** On my count, 33 player-games were QUESTIONABLE at tip − 360 with a known box outcome, and 7 of them voided (21%). All 7 had been flagged Out, Doubtful or Questionable by tip − 60. CLA-373 reported "an early Questionable voided 0 of 25". That matches only the 13 that ESPN later cleared (0 voids), so the two counts likely used different subsets. An early Questionable is a should-swap unless it has been re-checked.
5. **Exposure caps stay as written. They are a variance seatbelt, not an edge.** On 14 of 17 December slates the most-held player was on more than 40% of the stake (median 67%). At the median slate, one player's misses touched 43% of the stake. But those tickets nearly always had other misses too. On only one slate (Dec 25) was a single player the only miss, or one of at most two, on more than 10% of the stake (29%). In December the cap would have changed which legs were bought, not the money. It matters on the slates where tickets come close, because same-player legs miss together 3.8 times as often as independent ones (CLA-362). The 0.40 and 0.20 values are kept, not refitted. The data can't fit them while only 6 of 286 tickets won.

**Promotion.** Nothing is promoted. SS-1/SS-2 remain the candidates. SCR-1 is a new shadow lead. Its z of 2.5 is below the 3.0 bar, it was found post hoc, and it rests on 14 team-games.

## 2. Scope and inputs

- **Sports.** Rules apply to NBA, NFL, NHL, NCAAF and MLB legs. NCAAB is excluded from live tickets by standing order. The measured tests are NBA, plus NHL voids from combo grades. NFL was covered in CLA-370 and adds nothing new here.
- **Inputs, all reused:**
  - `CLA-300_scripts/shadow_hist_t60_v4_nba.jsonl`: 15,686 NBA tracker legs at tip − 60, 18 slates from Dec 3 to Dec 26. Classes: 5,575 YES floors and 10,111 NO ceilings. 363 void legs.
  - `CLA-300_scripts/pgx.jsonl`: NBA player-games with the ESPN tier at tip − 360, 180 and 60, and the box-score played flag.
  - `CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl`: 11,130 placed ticket-legs from Dec 1 to Dec 26. It holds no void legs.
  - `CLA-300_scripts/combo_grades.jsonl`: 737 graded combos with per-leg outcome.
- **Leakage.**
  - The tier, cell and mid are those in force at tip − 60, as CLA-300 built them.
  - The "scratched" status of a team-game comes from the outcome (void). It is used only to *describe* the dependence, never as a selector. The only decision-time test is "teammate of a SHOULD player at tip − 60" (Q2).
- **Hit definition.** `result = 1` means the leg (side as listed) won. The mid is `p_ref`. Brier uses the mid as the forecast.

## 3. What CLA-370 left open, and what was done

| CLA-370 item | Status in CLA-370 | Done here | Outcome |
|---|---|---|---|
| Teammate independence for SHOULD players (§5.2) | Shadow, untested | Q1–Q3 on 15,686 legs | Floors: sign reversed (scratch helps). Withdraw for floors; keep for ceilings |
| SS-6 cap values 0.40 / 0.20 (§11) | Not fitted | Q5 on 286 tickets, 17 slates | Kept; can't be fitted with this few wins; variance rule |
| Void payout (§11) | One observation | Q6 on 737 combos | Still one clean observation; void reframed as multiplier waste |
| SS-5b NHL "costs little" | 0 / 77 YES legs | Q6 on 1,926 unique NHL legs | 22 / 1,482 NO legs voided; SS-5b tightened |
| SS-2 vs CLA-373 early placement | Not reconciled | Q4 transitions | Compatible; SS-2 restated at placement time; CLA-373 count corrected |
| NFL "Active" lead L3 | Shadow | Not retested (forward results sealed) | Unchanged |
| Booster post-news wait | Shadow | Indirect support (known-out floors priced, post-news floors not) | Unchanged, shadow |

## 4. Results

### 4.1 Teammate dependence when a player is scratched (Q1–Q3)

**Table A. Settled legs of PASS players who played, by what happened to a teammate. NBA, tip − 60 mid, Dec 3–26.**

| Team-game status | Class | Legs | Team-games | Hit | Mean mid | Hit − mid (pp) | SE (pp, team-game) |
|---|---|---:|---:|---:|---:|---:|---:|
| No listed or absent teammate | YES floor | 4,269 | 186 | 0.806 | 0.809 | −0.3 | 0.7 |
| | NO ceiling | 7,813 | 186 | 0.834 | 0.829 | +0.5 | 0.5 |
| Teammate OUT at tip − 60 (news priced) | YES floor | 297 | 14 | 0.835 | 0.827 | +0.8 | 3.7 |
| | NO ceiling | 536 | 14 | 0.841 | 0.810 | +3.1 | 2.1 |
| Teammate fresh-Q at tip − 60 and played | YES floor | 173 | 10 | 0.815 | 0.823 | −0.8 | 4.0 |
| | NO ceiling | 327 | 10 | 0.835 | 0.834 | +0.1 | 4.0 |
| Teammate fresh-Q at tip − 60, then scratched | YES floor | 146 | 8 | 0.897 | 0.825 | **+7.2** | 4.6 |
| | NO ceiling | 245 | 8 | 0.833 | 0.815 | +1.8 | 5.0 |
| Teammate unlisted at tip − 60, then scratched | YES floor | 117 | 6 | 0.889 | 0.818 | **+7.1** | 3.4 |
| | NO ceiling | 196 | 6 | 0.770 | 0.824 | −5.4 | 4.2 |

At mid ≥ 0.85, the late-news floor cells are +3.5 (n 64) and +6.1 (n 49). The priced-OUT floor cell is −0.2 (n 133), and the no-absence floor cell is +0.5 (n 1,584).

**Table B. Pooled tests (Q2).**

| Group | Class | Legs | Team-games | Hit − mid (pp) | SE | Team-games with positive residual |
|---|---|---:|---:|---:|---:|---:|
| Teammates, scratch after tip − 60 price | YES floor | 263 | 14 | **+7.2** | 2.9 | 11 / 14 |
| | NO ceiling | 441 | 14 | −1.4 | 3.3 | 5 / 14 |
| Opponents, same games | YES floor | 287 | 14 | +1.5 | 2.4 | 6 / 14 |
| | NO ceiling | 525 | 14 | −1.0 | 1.6 | 5 / 14 |
| **Decision-time:** teammates of a SHOULD player at tip − 60 | YES floor | 319 | 18 | +2.9 | 3.0 | 12 / 18 |
| | NO ceiling | 572 | 18 | +0.8 | 3.1 | 9 / 18 |

Reading:
- **Sign.** When a player sits, his teammates' minutes and usage go up, so their floors clear more often. The effect shows only when the price predates the news. When ESPN had the player OUT at tip − 60, the floors were priced (+0.8, SE 3.7). That is consistent with CLA-114's finding that Kalshi lags ESPN by 10–20 minutes.
- **Strength.** z = 7.2 / 2.9 ≈ 2.5. A sign test on 11 of 14 team-games gives one-sided p ≈ 0.029. The 14 team-games cover 7 slates. The test was not pre-registered, but its direction was predicted by CLA-330's creator-out lead. It is below the t ≥ 3.0 bar.
- **Decision-time use.** You can't know at build time who will be scratched. The decision-time row (teammates of a SHOULD player) is +2.9 on floors, which is null and not negative. So holding a SHOULD player's teammates' YES floors costs nothing. If the SHOULD player is scratched, his leg voids (multiplier waste, §4.4) while his teammates' floors gain. The two legs are negatively dependent through the scratch, which is the opposite of what CLA-370 feared.
- **NO ceilings.** The unlisted-then-scratched ceiling cell is −5.4 (SE 4.2) and the pooled cell is −1.4. Neither is significant, but the direction is what usage theory predicts: more minutes break ceilings. Player NO ceilings are already barred from live tickets as traps, so this changes nothing live. It matters for NHL NO legs, which were placed heavily in October and November (§4.5).

**Per team-game detail (Q3, teammate YES floors after an unpriced scratch).**

| Team-game | Scratched (cell at tip − 60) | Floor legs | Players | Hits | Expected | Residual |
|---|---|---:|---:|---:|---:|---:|
| Dec 10 DEN–GSW, GSW | D. Green, D. Melton (unlisted) | 23 | 5 | 20 | 18.7 | +1.3 |
| Dec 12 GSW–CLE, CLE | J. Tyson (unlisted) | 22 | 6 | 18 | 18.1 | −0.1 |
| Dec 13 DET–IND, IND | T. Haliburton (fresh Q) | 16 | 5 | 16 | 13.0 | +3.0 |
| Dec 13 LAC–SAS, SAS | D. Harper (fresh Q) | 15 | 4 | 10 | 12.7 | −2.7 |
| Dec 13 TOR–OKC, OKC | I. Hartenstein (unlisted) | 20 | 6 | 18 | 16.3 | +1.7 |
| Dec 16 GSW–IND, GSW | D. Melton (unlisted) | 19 | 5 | 17 | 15.9 | +1.1 |
| Dec 16 PHX–DET, DET | DET player, token `IJOESF` (fresh Q) | 21 | 6 | 21 | 17.2 | +3.8 |
| Dec 16 WAS–BOS, BOS | P. George, P. Pritchard (unlisted) | 15 | 5 | 15 | 12.3 | +2.7 |
| Dec 18 CLE–DET, DET | J. Duren (unlisted) | 18 | 6 | 16 | 14.4 | +1.6 |
| Dec 18 PHX–MIL, MIL | T. Herro (fresh Q) | 11 | 3 | 11 | 9.0 | +2.0 |
| Dec 21 NYK–CLE, CLE | P. Watson (fresh Q) | 22 | 5 | 21 | 18.4 | +2.6 |
| Dec 23 CHI–MIA, CHI | P. Williams (fresh Q) | 21 | 6 | 18 | 16.9 | +1.1 |
| Dec 23 CLE–WAS, WAS | A. Davis (fresh Q) | 18 | 6 | 16 | 14.9 | +1.1 |
| Dec 23 TOR–MEM, TOR | J. Battle (fresh Q) | 22 | 6 | 18 | 18.4 | −0.4 |

The players and teams are as encoded in the Kalshi tickers. The pooled effect is not driven by one game: the largest single residual is +3.8 of the +18.8 total. Legs cluster within players (each player has several rungs), so the effective sample is about 75 player-games inside 14 team-games.

### 4.2 Early labels and late voids (Q4, reconciles SS-2 with CLA-373)

Each row is an ESPN tier at tip − 360 followed by the tier at tip − 60. Player-games with a known box outcome, Dec 3–26:

| Tip − 360 | Tip − 60 | Player-games | Voided |
|---|---|---:|---:|
| NOT_LISTED | NOT_LISTED | 864 | 4 |
| NOT_LISTED | OUT | 3 | 3 |
| NOT_LISTED | QUESTIONABLE | 7 | 4 |
| QUESTIONABLE | NOT_LISTED | 13 | 0 |
| QUESTIONABLE | QUESTIONABLE | 13 | 1 |
| QUESTIONABLE | OUT / DOUBTFUL | 6 | 6 |
| QUESTIONABLE | DTD_OTHER | 1 | 0 |
| PROBABLE | NOT_LISTED / PROBABLE | 5 | 1 |
| OUT | QUESTIONABLE | 2 | 0 |
| DTD_OTHER | NOT_LISTED | 1 | 0 |

- **Clear at tip − 360:** 11 of 878 voided (1.25%). A tip − 60 re-check flagged 7 of the 11, leaving 4 of 864 (0.46%).
- **Questionable at tip − 360:** 7 of 33 voided (21%). All 7 were flagged by tip − 60. ESPN cleared 13 of the 33, and none of those 13 voided.
- So placing early costs no accuracy: CLA-373 found hit rate against the ask is flat across placement times. It does cost void exposure, about 0.8 points per player-game, because a leg can't be swapped once it is placed. On Kalshi that exposure is multiplier waste, not lost EV (§4.4).

### 4.3 Concentration and what it touched (Q5)

| Slate | Tickets | Stake | Won | Max player share of stake | Max share touched by one player's misses | Max share where that player was the only miss or one of two |
|---|---:|---:|---:|---:|---:|---:|
| Dec 1 | 7 | $13.65 | 2 | 0.15 | 0.15 | 0.07 |
| Dec 2 | 16 | $16.83 | 0 | 0.31 | 0.19 | 0.06 |
| Dec 3 | 30 | $31.46 | 0 | 0.60 | 0.43 | 0 |
| Dec 4 | 7 | $7.26 | 0 | 0.28 | 0.28 | 0 |
| Dec 8 | 16 | $21.68 | 0 | 0.52 | 0.37 | 0.05 |
| Dec 10 | 6 | $10.99 | 0 | 0.81 | 0.52 | 0.10 |
| Dec 11 | 18 | $18.78 | 0 | 0.89 | 0.55 | 0.06 |
| Dec 12 | 6 | $6.12 | 0 | 1.00 | 0.50 | 0 |
| Dec 15 | 5 | $9.82 | 3 | 1.00 | 0.17 | 0.10 |
| Dec 16 | 19 | $58.17 | 1 | 0.75 | 0.66 | 0.04 |
| Dec 17 | 19 | $62.99 | 0 | 0.77 | 0.46 | 0 |
| Dec 18 | 6 | $5.95 | 0 | 0.67 | 0.50 | 0 |
| Dec 21 | 36 | $64.70 | 0 | 0.49 | 0.40 | 0 |
| Dec 22 | 7 | $9.52 | 0 | 0.91 | 0.49 | 0 |
| Dec 23 | 21 | $31.67 | 0 | 0.66 | 0.33 | 0 |
| Dec 25 | 32 | $90.17 | 0 | 0.53 | 0.46 | 0.29 |
| Dec 26 | 35 | $188.78 | 0 | 0.79 | 0.42 | 0.03 |

- **Concentration was common.** On 14 of 17 slates the most-held player was above the 0.40 cap (median 0.67). One player's misses touched a median 43% of the stake. Slates with fewer than 5 tickets are left out of the table.
- **The cap changed little in December.** On only one slate (Dec 25, 29%) did a single player decide more than 10% of the stake. Most tickets had several misses, and 6 of 286 won.
- **The ticket counts differ from CLA-370 §4.6.** Because this file holds no void legs, its counts per slate differ from CLA-370's (for example, 21 against 30 tickets on Dec 23).

### 4.4 Void payout (Q6)

- Of 123 graded combos with a void leg, 122 also had a miss. The one ticket without a miss (17 legs: 16 hits and 1 void) settled `scalar` at 89.8% of its maximum. CLA-300 also reported that one.
- Voided legs on placed combos by series:
  - NBA: rebound 49, threes 31, points 17, assists 16, PRA 1.
  - NHL: goal 26, points 13, assists 10.
  - NFL: receiving 9, anytime TD 4.
- **Payout model consistent with the one observation.** A void removes the leg's price from the product, so the ticket pays `M × q_void`, where `M` is the full payout multiple and `q_void` is the voided leg's price.
  - In expectation, a leg priced at its true probability `q` returns factor 1 whether it settles (q × 1/q) or voids (1). So a void is EV-neutral at a fair price. It is slightly EV-positive when the ask is above the true probability: CLA-384 measured asks 1.7 to 2.2 points high at 3–5c width.
  - **What a void costs is multiplier.** The expected shortfall in log-multiplier per player is `v × ln(1/q)`, where `v` is the player's void probability.
- **Unverified.** This rests on one settlement on disk. Web access is withheld in this runner, so Kalshi's combo settlement rule was not checked. Until it is, treat voids conservatively.

### 4.5 NHL placed legs and voids (Q6)

Unique (ticker, side) NHL legs on graded combos, game dates Oct 13 to Dec 11:

| Series : side | Unique legs | Voided |
|---|---:|---:|
| Goals : NO | 502 | 12 |
| Points : NO | 879 | 9 |
| Assists : NO | 101 | 1 |
| Points : YES | 75 | 0 |
| Goals : YES | 2 | 0 |
| Moneyline, spread, total, team total | 367 | 0 |

- Player NO legs voided 22 times in 1,482 (1.48%). That is 2.3 times the NBA PASS rate and in line with the NBA "no fresh label" rate (1.3–1.8%, CLA-370 §4.2).
- 20 of the 22 were graded on Dec 8 from games in October and November. The latest void was on a Dec 11 game.
- **No usable NHL label.** The DailyFaceoff and RotoWire lineup pages in `data/raw/lineups/` are written once a day (the Dec 26 run started 02:18 UTC, which is 6:18 PM PT) and stored as `.html.gz`, which this runner can't read. Even when readable, a single evening fetch comes after most puck drops. To become a source it needs a fetch at about 2:30 PM PT.

## 5. Rules, version 2

Rules from CLA-370 that are not listed here are unchanged. Feature definitions follow CLA-370 §5.1, with these additions:

| Feature | Definition |
|---|---|
| `t_place` | Placement time (UTC) |
| `snap_age_at_place_min` | Age in minutes of the newest availability snapshot at `t_place` (not at build time) |
| `teammate_should(p)` | True if any teammate of player `p` in the same game has `cell = SHOULD` at `t_place` |
| `void_p(cell, sport)` | Prior void probability: NBA PASS 0.0063 with a fresh label; NBA UNVERIFIED 0.0125; SHOULD 0.38; MUST 0.94; NHL player legs 0.0148 before the 2:30 PM PT report |
| `void_cost_ln(leg)` | `void_p × ln(1 / q)`, where `q` is the leg's ask. This is the expected log-multiplier lost |
| `rung_shortfall(ticket)` | `1 − exp(−Σ void_cost_ln)`: the expected fractional shortfall of the realized multiple against the rung |

| ID | Change | Rule | Evidence |
|---|---|---|---|
| SS-2 v2 | Restated at placement | The swap check runs at `t_place` and needs `snap_age_at_place_min ≤ 180` (NBA). If a ticket is placed earlier, or the snapshot is older, its players are `UNVERIFIED` and fall under the 0.20 cap of SS-6. Early placement itself is allowed | §4.2: 11/878 vs 4/864 |
| SS-5b v2 | Tightened | NHL player legs are `UNVERIFIED` until the 2:30 PM PT goalie and injury reports, and are capped at 0.20. NHL NO player legs on live tickets remain barred as ceiling traps | §4.5: 22/1,482 voids |
| SS-10 (new; replaces CLA-370's shadow teammate veto) | Independence | When a SHOULD player is kept (500x/1000x only, SS-11), teammates' **YES floors are allowed** on the same ticket. Teammates' **NO ceilings** are not allowed (already barred). Opponents' legs are unaffected | §4.1: floors +7.2 (scratch), +2.9 (decision-time); ceilings −1.4 |
| SS-11 (restated from CLA-370 §5.4) | Multiplier efficiency | **Gate (count rule):** 0 MUST on any rung; 0 SHOULD at 100x/250x; at most 1 SHOULD at 500x/1000x, and only when no same-stat replacement within 0.5c of mid exists. **Warning only:** `rung_shortfall` above 5% (100x/250x) or 8% (500x/1000x) is written to the audit receipt but does not block | §4.4 payout model |
| SS-12 (new) | Post-mortem | Each void records `void_cost_ln`, the realized multiple against the rung, and whether teammates on the same ticket held YES floors (for the SCR-1 ledger) | — |
| SCR-1 (shadow lead) | Post-news teammate floor | If ESPN flips player X to OUT or DOUBTFUL within 90 minutes of tip, and a teammate's YES `*PROT` floor mid has moved less than 2c since the flip, write a shadow row. **No live use** | §4.1: +7.2 (SE 2.9), post hoc |

### 5.1 Rung arithmetic under SS-11

Under the proportional-removal model, the void cost per player is `v × ln(1/q)`. At q = 0.90, `ln(1/q)` is 0.105.

| Player cell | v | Log-multiplier lost per player | Share of ln 100 (4.61) | Share of ln 1000 (6.91) |
|---|---:|---:|---:|---:|
| PASS, fresh label (NBA) | 0.0063 | 0.00066 | 0.01% | 0.01% |
| UNVERIFIED (NBA early / NHL) | 0.0125–0.0148 | 0.0013–0.0016 | 0.03% | 0.02% |
| SHOULD | 0.38 | 0.040 | 0.9% | 0.6% |
| MUST | 0.94 | 0.099 | 2.1% | 1.4% |

For a whole ticket, `rung_shortfall` with 30 PASS players is about 2.0%. With 30 UNVERIFIED players (early NBA, or NHL before the report) it is about 3.9%. One SHOULD player adds about 4% and one MUST player about 9.4% to the expected *payout* shortfall (`v × (1 − q)`).

The gate is the count rule. A shortfall bound would either block ordinary early tickets or let a MUST through, so the bound is a warning only. The warning thresholds (5% and 8%) are set so that an all-UNVERIFIED ticket of up to about 35 players, an all-PASS ticket of up to about 75, and a 1,000x ticket with one allowed SHOULD player on about 40 PASS players all pass silently, and anything beyond that is flagged. One SHOULD player is allowed only on the two longest rungs, where replacing a missing 0.10 log of multiplier would otherwise need an extra leg at 90c.

Why still swap SHOULD players at all if a void is EV-neutral? Because the swap is free. Replacement legs come in at +0.6 points of mid and −0.3 of ask (CLA-300 §5.7). The void, meanwhile, silently turns a 1,000x ticket into a 900x one. Swapping keeps the rung honest at no cost.

### 5.2 Targets

| Target | Effect of v2 |
|---|---|
| Protected star floors (`*PROT` YES) | SS-1 and SS-2 v2 decide which stars are swapped. SS-10 lets a doubtful star's teammates keep their floors. `*PROT` stays mandatory and covers exits after the start |
| Right-tail breakouts (YES high rungs) | Same as floors. A teammate's scratch helps breakouts in the same direction. Of the 14 team-games in §4.1, the gain shows on floors; breakouts were not tested separately |
| Extreme tail-total / spread boosters | No player label. The SCR-1 evidence (priced if news known by tip − 60, under-priced if not) supports CLA-370's shadow `BOOSTER_POSTNEWS_WAIT`: don't place a booster on a game within 20 minutes of a starter's OUT flip |
| Combo multiplier efficiency | SS-11 states the void rules in multiplier terms. A void costs about `ln(1/q)` of log-multiplier, not the ticket |
| Dabble 16-leg | SS-7 unchanged: exactly 16 legs, 0 MUST and 0 SHOULD players, at most 2 legs per player. The Dabble void convention is mixed (Dabble settlement audit note), so the Kalshi payout model does not carry over. SS-10 is **not** used on Dabble, because no SHOULD player is allowed there. NHL slips wait for the 2:30 PM PT reports |
| Pre-bet audit | The audit writes `snap_age_at_place_min`, `teammate_should`, `void_cost_ln` and `rung_shortfall`. `BLOCK` stays binding (SS-4) |
| Post-mortem | SS-12 |

### 5.3 Pseudocode (changes only)

```
# at placement time, not build time
for leg in ticket.legs:
    lab = availability_label(leg.player_key, t_place)
    leg.cell = classify(lab, ok = (lab.snap_age_min <= 180 if leg.sport == "nba" else False))
    if leg.sport == "nhl" and t_place < nhl_report_time(leg.game_date):   # 2:30 PM PT
        leg.cell = "UNVERIFIED"
    leg.void_cost_ln = VOID_P[leg.sport, leg.cell] * ln(1 / leg.ask)

# SS-10: teammate rule
for leg in ticket.legs:
    if leg.cls == "ceil" and leg.side == "no" and leg.player_key is not None:
        reject(leg, "standing order: no player NO ceiling traps")
    # YES floors of teammates of a SHOULD player: allowed, no rule fires

# SS-11: rung efficiency
n_should = count(distinct players with cell == SHOULD)
n_must   = count(distinct players with cell == MUST)
if n_must > 0: swap_or_drop(MUST players)
limit = 0 if ticket.rung in (100, 250) else 1
while n_should > limit: swap(SHOULD player with highest void_cost_ln)    # same stat, side; mid >= orig - 0.005
# a SHOULD player kept at 500x/1000x must have no replacement within 0.5c (else swap)
shortfall = 1 - exp(-sum(max void_cost_ln per distinct player))
if shortfall > (0.05 if ticket.rung in (100, 250) else 0.08):
    receipt.warn("SS-11 rung_shortfall", shortfall)                     # warning, not a block

# SS-6 unchanged; UNVERIFIED players (early NBA, pre-report NHL) use cap 0.20
```

## 6. Worked examples

**Example 1. A 1,000x NBA ticket with a doubtful star (SS-10, SS-11).** The draft has 52 legs at a mean of 0.875 on 24 players. One of them is a star listed Questionable 3 hours ago (SHOULD), with two `*PROT` YES floors at 0.90 and 0.92. Two of his teammates hold YES floors on the same ticket.
- *Under CLA-370:* the teammates' floors would have been removed by the shadow independence veto.
- *Under v2:* the teammates stay (SS-10). No same-stat replacement within 0.5c exists for the star's assist floor, so that leg stays: one SHOULD is allowed at 1,000x. His points floor has a replacement at 0.915 on an unlisted guard, so it is swapped.
- `rung_shortfall` = 1 − exp(−(23 × 0.00066 + 0.38 × 0.094)) ≈ 1 − exp(−0.051) ≈ 5.0%. That is under the 8% warning line for 1,000x, so the ticket passes with one SHOULD player. The receipt records the 5.0% against 1.6% for the all-PASS version (1 − exp(−24 × 0.00066)).
- Expected cost of keeping him: 0.38 × (1 − 0.91) ≈ 3.4% of the payout if he sits, i.e. the ticket pays about 910x instead of 1,000x. His teammates' floors gain if he sits (§4.1), and that gain is not credited here.
- The same draft at 250x would have to swap the assist floor to a different player, even at more than 0.5c below mid, or drop it. It must not move to a tighter rung of the same star.

**Example 2. A ticket placed at 10 AM PT for a 7 PM PT tip (SS-2 v2).** All 30 players are NOT_LISTED in a 9:40 AM snapshot. The ticket is placed at 10 AM (tip − 540 min). Every player is UNVERIFIED (snapshot age at placement is 20 min, but the label is 540 min before tip and can't be swapped later). Each player is capped at 0.20 of the wave's stake.
- Expected void count: 30 × 0.0125 = 0.375. Expected payout shortfall: 30 × 0.0125 × 0.10 ≈ 3.8% of rung.
- If the same wave is placed at 5:30 PM after a fresh fetch: 30 × 0.0063 × 0.10 ≈ 1.9%, and the cap is 0.40.
- Either is allowed. The early ticket simply carries the stricter cap.

**Example 3. An NHL ticket at noon PT (SS-5b v2).** A 250x ticket has 4 NHL YES `*PROT` point floors on four skaters, and no NO ceilings (standing order). At noon, before the 2:30 PM report, all four are UNVERIFIED (void prior 1.48%) and capped at 0.20. After the report, if lines confirm, they become PASS for exposure purposes. If a skater is a healthy scratch, he is MUST and is swapped for a different skater on the same stat. Never move to a tighter rung of a capped skater.

**Example 4. SCR-1 shadow row (no live action).** At tip − 45, ESPN flips a starting guard from Questionable to OUT. His teammate's `*PROT` YES 15+ points floor still shows mid 0.88, unchanged since the flip. The shadow writer logs a row with `scr1_flip_utc`, `scr1_mid_at_flip = 0.88` and `scr1_mid_move_c = 0`. Nothing is bought. After settlement, the row feeds the SCR-1 forward ledger.

**Example 5. Dabble 16-leg NBA slip.** The slip may not contain the Questionable star from Example 1 (SS-7). His teammates' floors are allowed on Dabble on their own merits. SS-10 is irrelevant here, because no SHOULD player is on the slip. The slip stays at exactly 16 legs, with at most 2 per player and all players PASS.

**Example 6. A Dec 26 concentrated wave, restated.** One player was on 27 of 35 tickets, about $149 of $188.78. He was PASS with a fresh label, so his cap is 0.40, about $75. In December the miss-touched share for the most-held player had a median of 43%. That player's misses would have reached at most 40% of stake under the cap, and in December the cap changes no dollars, because the touched tickets also missed elsewhere (§4.3).

## 7. Shadow-output schema

Suggested path: `research/shadow/source_status/<slate>/cla398_leg_rules.jsonl`. Every row carries `action: "none"` and `stake_usd: 0`.

`cla398.leg_rule.v2` extends `cla370.leg_rule.v1` with:

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla398.leg_rule.v2` |
| `t_place_utc` | str | Placement time used for the label |
| `snap_age_at_place_min` | num | §5 |
| `cell_at_place` | str | MUST / SHOULD / PASS / UNVERIFIED |
| `teammate_should` | bool | §5 |
| `void_p_prior` | num | From the `void_p` table |
| `void_cost_ln` | num | `void_p_prior × ln(1/ask)` |
| `nhl_report_passed` | bool or null | NHL only |
| `rules_fired` | list | Adds `SS-2v2`, `SS-5bv2`, `SS-10`, `SS-11` |

`cla398.ticket_efficiency.v1`, one row per ticket:

| Field | Type | Meaning |
|---|---|---|
| `ticket_label`, `rung` | | |
| `n_legs`, `n_players` | int | |
| `n_should`, `n_must`, `n_unverified` | int | |
| `rung_shortfall` | num | §5 |
| `limit` | num | 0.02 or 0.03 |
| `pass` | bool | |
| `swaps` | list | `{from, to, mid_from, mid_to}` |

`cla398.scr1_shadow.v1`, one row per teammate floor per OUT flip:

| Field | Type | Meaning |
|---|---|---|
| `slate`, `game`, `team` | str | |
| `flipped_player_key`, `flip_utc`, `tier_before` | | |
| `teammate_ticker` | str | |
| `mid_at_flip`, `mid_now`, `mid_move_c`, `min_to_tip` | num | |
| `result` | int or null | Filled after settlement only |

`cla398.void_postmortem.v2` extends `cla370.postmortem.v1` with `void_cost_ln`, `realized_multiple`, `rung_multiple` and `teammate_yes_floors_on_ticket`.

## 8. Prototype (Python, not executed; Python is refused in this runner)

```python
"""cla398 leg-rule deltas over cla370. Shadow only; never places orders."""
import math

VOID_P = {("nba", "PASS"): 0.0063, ("nba", "UNVERIFIED"): 0.0125,
          ("nba", "SHOULD"): 0.38, ("nba", "MUST"): 0.94,
          ("nhl", "UNVERIFIED"): 0.0148, ("nhl", "PASS"): 0.0063}
DEFAULT_VOID = 0.0125
SHOULD_LIMIT = {100: 0, 250: 0, 500: 1, 1000: 1}
SHORTFALL_WARN = {100: 0.05, 250: 0.05, 500: 0.08, 1000: 0.08}   # warning only

def cell_at_place(sport, tier_cell, snap_age_min, min_to_tip, nhl_report_passed=None):
    if sport == "nba":
        if snap_age_min is None or snap_age_min > 180 or min_to_tip > 180:
            return "UNVERIFIED" if tier_cell == "PASS" else tier_cell
        return tier_cell
    if sport == "nhl":
        return tier_cell if nhl_report_passed else "UNVERIFIED"
    return "UNVERIFIED" if tier_cell == "PASS" else tier_cell

def void_cost_ln(sport, cell, ask):
    v = VOID_P.get((sport, cell), DEFAULT_VOID)
    return v * math.log(1.0 / ask)

def rung_shortfall(legs):
    """legs: iterable of dicts with sport, cell, ask, player_key; one cost per distinct player."""
    seen, tot = {}, 0.0
    for l in legs:
        k = l.get("player_key") or l["ticker"]
        c = void_cost_ln(l["sport"], l["cell"], l["ask"]) if l.get("player_key") else 0.0
        seen[k] = max(seen.get(k, 0.0), c)
    tot = sum(seen.values())
    return 1.0 - math.exp(-tot)

def ss10_ok(leg):
    # teammate rule: only player NO ceilings are refused (standing order); YES floors pass
    return not (leg.get("player_key") and leg["side"] == "no" and leg["cls"] == "ceil")

def ss11_ok(legs, rung):
    """Gate: count rule only. Returns (ok, warn)."""
    should = {l["player_key"] for l in legs if l.get("cell") == "SHOULD"}
    must = {l["player_key"] for l in legs if l.get("cell") == "MUST"}
    ok = (not must) and len(should) <= SHOULD_LIMIT[rung]
    warn = rung_shortfall(legs) > SHORTFALL_WARN[rung]
    return ok, warn
```

Test cases a port must pass:
1. NBA PASS, snapshot 30 min old, tip in 60 min → `PASS`.
2. NBA PASS, snapshot 30 min old, tip in 540 min → `UNVERIFIED`.
3. NHL PASS before the report → `UNVERIFIED`.
4. 30 distinct NBA PASS players at ask 0.90 → `rung_shortfall` ≈ 0.0197.
5. The same ticket plus one SHOULD player at 0.90, at rung 1000 → shortfall ≈ 0.058 → `ss11_ok` = (True, False).
6. At rung 100, one SHOULD player → ok False, whatever the shortfall. At rung 1000, two SHOULD players → ok False.
6b. 45 UNVERIFIED NBA players at 0.90, rung 100 → shortfall ≈ 0.057 → (True, True): passes with a warning.
7. A teammate YES floor → `ss10_ok` True. A player NO ceiling → False.
8. Two legs on one player count one void cost (the maximum), not two.

## 9. Promotion criteria

Nothing is promoted without Blaine's explicit yes.
- **SS-2 v2, SS-5b v2, SS-11.** These are risk and process rules: they change which legs are bought, not any probability. Promote on Blaine's yes after a forward week shows swaps cost no more than 0.5 points of mean mid per swapped leg. SS-11 additionally needs the void payout rule confirmed: either Kalshi's published combo settlement text, or at least 3 forward void-no-miss settlements matching `M × q_void` within 2%.
- **SS-10.** It removes a shadow veto that was never live, so there is nothing to promote. It is recorded so that the veto is not adopted later.
- **SCR-1 (shadow lead).** Pre-register now: from Dec 28 onward, teammate YES floors at mid 0.80 or more, where the flip is within 90 minutes of tip and the mid moved less than 2c.
  - Promotion needs at least 30 forward team-games, hit − mid of at least +3.0 points, and a team-game-clustered t ≥ 3.0.
  - One untouched holdout slate is required.
  - It needs a decision-time label poll, which the box doesn't have yet (snapshots cluster about 75 minutes before tips).
  - It must also clear SS-4: no leg after the start.
- **CLA-370 SS-1 / SS-1b criteria** are unchanged (forward void Brier paired z ≤ −3.0, and so on).

## 10. Multiple-testing ledger (this brief)

| Row | Test | Result | Status |
|---|---|---|---|
| M1 | Teammate floors, scratch after tip − 60 price (Q2) | +7.2 pp, SE 2.9, 14 team-games, 11/14 positive | Shadow lead SCR-1, post hoc, below bar |
| M2 | Teammate ceilings, same | −1.4 (SE 3.3) | Null |
| M3 | Opponent floors / ceilings, same | +1.5 (2.4) / −1.0 (1.6) | Null |
| M4 | Teammates of SHOULD at tip − 60, floors (decision-time) | +2.9 (SE 3.0) | Null (not negative: veto withdrawn) |
| M5 | Teammates of SHOULD at tip − 60, ceilings | +0.8 (SE 3.1) | Null |
| M6 | Teammates of priced OUT, floors / ceilings | +0.8 (3.7) / +3.1 (2.1) | Null / weak |
| M7 | Early-label transitions (Q4) | 7 of 11 early-clear voids flagged by tip − 60 | Descriptive |
| M8 | Concentration vs misses (Q5) | Sole-decider share above 10% on 1 of 17 slates | Descriptive |
| M9 | NHL placed-leg voids (Q6) | 22 / 1,482 NO player legs | Descriptive; corrects CLA-370 |

Nine rows, one post hoc lead, none at t ≥ 3.0. Earlier rows on this heading are in CLA-182, CLA-209, CLA-272, CLA-300, CLA-370 and CLA-373. Counting the cells in Table A, about 20 cells were looked at. A Bonferroni bar over 20 cells puts M1 well short.

## 11. Limits

- **Teammate test.**
  - "Scratched" is read off the outcome (the void), and the timing of the news inside the last 60 minutes is unknown.
  - The tip − 60 mid may already have moved for some games before tip. The +7.2 is therefore the gap between the tip − 60 price and the result, not a price you could have bought at.
  - Only 14 team-games, 7 slates and one sport.
  - The tracker holds NO ceilings and YES floors on the same players, so rows are not independent within a player. The SE clusters on team-game.
- **Void payout.** One settlement. Web access is withheld here, so Kalshi's rules were not read.
- **NHL voids** are mostly from October and November games, graded in one batch on Dec 8. Their rate may not match December, but no December NHL label exists to test it.
- **Concentration.** `shadow_placed_ticket_legs_v4.jsonl` has no void legs, so the table counts settled legs only, and its ticket counts differ from CLA-370's.
- **Forward.** The Dec 27 results are sealed. No forward check was made.

## 12. Files

- Report: `research/claude_architect/reports/cla-398_leg_selection_rules_follow_through_on_report_cla_370_leg_sel.md`
- Programs: `research/claude_architect/reports/CLA-398_scripts/README.md` (Q1–Q6, inline jq, verbatim)
- Inputs reused, unmodified:
  - `CLA-300_scripts/shadow_hist_t60_v4_nba.jsonl`
  - `CLA-300_scripts/pgx.jsonl`
  - `CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl`
  - `CLA-300_scripts/combo_grades.jsonl`
  - `data/raw/lineups/runs/2026-12-26.json` (fetch time only)
