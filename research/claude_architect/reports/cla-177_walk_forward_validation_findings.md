# CLA-177 — Walk-Forward Validation: the GB-145 "Findings" (combo multiplier credit, same-game haircut, maker and tick effects)

Worker 5, 2026-12-27. Research only: no orders, no RFQs, no database opened, no production file edited.

**What the topic is.** The brief's topic word "Findings" is the heading of §3 "Findings" in `research/discovery/all_sport_booster_universe.md` (queue key `disc:all_sport_booster_universe.md:findings`). That section lists six findings from one evening of RFQ experiments (GB-145, Dec 26, 40 RFQs, one 4-leg base ticket). This report tests each one against every real fill, quote and settled leg on disk.

---

## 0. Bottom line

**Overall verdict: REJECT as a hit-rate feature. PROMOTE three pricing and audit rules to shadow. One finding (the fixed same-game haircut) does not replicate and should be withdrawn.**

The six findings are statements about what makers pay, so they cannot raise a leg's hit rate by themselves. I tested both sides: (a) do the pricing claims hold on real tickets, and (b) does following the "stack independent legs, avoid same-game legs" rule produce legs that hit more often or are better calibrated. Answer to (b) is no in every segment of the main panel (43 slates, Oct 21 – Dec 25).

| # | GB-145 finding | Result on real data | Verdict |
|---|---|---|---|
| F1 | Independent legs are paid at 99–101% of their standalone odds | True **below about 20x posted**: 31 real pregame short tickets priced at the product of leg asks (mean log markup +0.010, SE 0.015). **False on the tickets we actually place**: an added leg keeps 85% of its log-lift at 20–300x posted, 57% at 300–3,000x and 16% above 3,000x. | Promote for short tickets only; reject as a general rule |
| F2 | Same-game legs are haircut to 92–96% | **Not replicated.** 24 real short tickets carrying a median of 10 same-game additions priced at the ask product (mean −0.002, SE 0.021). A per-leg 5.7% charge predicts worse than no rule at all (walk-forward error 1.10 against 0.63). On long tickets a different, smaller effect exists: payout falls with legs per game (coefficient 0.058, SE 0.015), but it beat the plain curve on only 9 of 16 test days. | Reject the fixed haircut; shadow the legs-per-game term |
| F3 | A 99–100¢ leg can cost payout by driving off the best maker | Maker absence cannot be seen in fills (9 tickets with 98¢+ legs on 2 days; they priced no worse). The hit-rate side is clear: 268 placed legs at 97¢+ hit 95.5% against a 97.7¢ ask (12 misses); 52 legs at 98.5¢+ missed 3 times. | Promote the cap (no add-on leg at 98.5¢+); maker claim unresolved |
| F4 | Makers differ; read every quote and take the best | Confirmed and stable: on 96 multi-quote requests over 5 days the second-best quote paid 16% less (median) and the median quote 44% less. We already took the best quote on 21 of 22 fills. The named "best maker" never won a real long fill (0 of 20). | Promote "best of all quotes"; reject maker-identity rules |
| F5 | Prices sit on a 0.1¢ grid; rounding is immaterial | Grid confirmed at $0.01 and above (173 of 177 fills) and is $0.0001 below (323 of 328). Rounding is **not** immaterial on real tickets: one tick is 4.2% of the price at the median fill, 5% or more on 222 of 505 fills. | Confirm the grid; reject "immaterial"; promote the tick rule |
| F6 | Caveat: one base, one evening | Correct. F2 and the maker ranking did not travel; F1 travels only to short tickets. | Stands |

Hit rate and calibration by the segments the brief names (unique settled legs from real tickets, Oct 21 – Dec 25):

| Segment (ask 90¢+) | Legs | Mean ask | Hit | Hit − ask (SE) | Did "independent only" help? |
|---|---|---|---|---|---|
| NO ceilings (player prop NO), NBA / NHL / NFL | 1,057 / 357 / 191 | 93.1 / 92.5 / 93.9 | 93.2 / 93.6 / 93.7 | +0.1 (0.7) / +1.0 (1.3) / −0.1 (2.6) | First-or-solo +1.0 (0.7) against added −0.2 (0.7): 1.2 points, inside noise |
| Protected floors (`*PROT` YES), NBA | 248 | 93.2 | 88.3 | −4.9 (5 dates) | No. Shortfall is `*PROT`-wide on the three large dates, not a same-game effect |
| Unprotected YES floors, NBA | 644 | 92.8 | 92.4 | −0.4 (0.9) | No (added legs did slightly better) |
| Tail totals, spreads, team totals, moneylines: NBA, NHL, NFL, NCAAF | 194 | 92.5 | 92.8 | +0.3 (binomial SE 1.9) | No measurable difference; sample too small to certify |
| NCAAB game totals | 135 | 92.4 | 85.2 | −7.2 (2.7) | — (20 misses; supports keeping NCAAB totals out) |

Walk-forward Brier scores: a class-by-sport offset fit on earlier dates moved the score by less than 0.0002 either way against the raw ask (0.11813 against 0.11807 on 7,282 test legs; 0.07020 against 0.07032 at 90¢+, the small gain there coming from `*PROT` legs). Treating the same-game surcharge as if it were a fair correlation price made forecasts worse (blocks 0.19923 against 0.19830; added legs 0.11279 against 0.10989).

One holdout day (Dec 26, graded after the main panel was built, §4.10) is the only place the highest-ask leg of each game beat the rest: 72 for 72 at 90¢+ against 133 of 147 for added legs, with 12 of the 14 misses on `*PROT` floors. The three earlier periods show no such gap, so it is logged as telemetry and not turned into a rule.

**What to do with it.** Three rules go to shadow (§6): a break-even check for every add-on leg by posted-multiple zone, a tick-aware "does this leg move the price at all" check with a 98.5¢ cap, and a bracketed re-quote that detects a same-game surcharge on the day instead of assuming one. None of them needs a model change, and none raises hit rate; they stop us adding miss risk that the quote does not pay for.

---

## 1. Scope, data, method, limits

### 1.1 Scope

- Six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). The EPL legs in the GB-145 tables are ignored. MLB has no priced settled combo leg on disk (9 unpriced moneyline legs), so MLB results are "no data".
- NCAAB appears in the historical tickets and is reported. The source document says NCAAB stays out of Kalshi parlay recommendations under Blaine's rule, while this brief lists NCAAB in scope. I report NCAAB numbers and keep NCAAB out of the Kalshi add-on pool in §6; that clash needs one line from Blaine.
- Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Nothing here proposes otherwise.

### 1.2 Data used

| Panel | Rows | Dates | Source |
|---|---|---|---|
| GB-145 discovery sample | 40 RFQs, 206 quotes, 15 makers | Dec 26, 5:06–5:19 PM PT | `research/discovery/gb145_rfq_experiments/` via `CLA-076_scripts/rfq_flat.jsonl` |
| Pricing panel | 344 core-sport tickets with every leg ask known (245 fills, 99 unfilled best quotes) | 21 days, Oct 21 – Dec 26 | `CLA-079_scripts/obs.jsonl` (built from `data/real_kalshi_combos.jsonl`) |
| Nov 29 probe ladder | 12 controlled NFL requests, 10 to 160 legs over 10 games | Nov 29 | same file, tags `probe*` |
| Fill grid | 505 fills | every logged fill to Dec 26 | same file, `src == "fill"` |
| Ticket-leg panel | 13,138 priced, graded ticket-leg rows on 386 tickets; 7,669 unique leg-sides | 43 slates, Oct 21 – Dec 25 | `CLA-177_scripts/tl.jsonl`, built from `CLA-101_scripts/tickets.jsonl` |
| Same-game blocks | 2,037 unique blocks (two or more legs from one game on one ticket) | 42 dates | derived from the ticket-leg panel |
| Dec 26 holdout day | 1,537 priced graded ticket-leg rows on 34 tickets; 393 unique legs | Dec 26 only; used in no fit and no table outside §4.10 | `CLA-175_scripts/tl.jsonl` |
| Dabble | 293 unique graded legs with a Dabble decimal | 12 dates, Nov 28 – Dec 11 | `CLA-055_scripts/legs_graded.jsonl` |

Unique legs by class: NO player props 3,553; unprotected YES props 1,900; `*PROT` YES 584; game totals 687; spreads 593; team totals 238; moneylines 114. By sport: NBA 4,776; NHL 1,321; NFL 839; NCAAB 680; NCAAF 53.

### 1.3 Method

- **Chronological walk-forward.** Anything fitted (the payout curve, the legs-per-game term, calibration offsets, the block ratio) is fit on dates strictly before each test date, with an expanding window; the first five dates are training only. Rules with fixed numbers taken from GB-145 (the 5.7% surcharge, full credit) need no fit, so every date is a test date for them.
- **Information timing.** Every feature is known before placement: leg asks at placement, game keys, ticket composition, the quotes received. Outcomes are used only for scoring.
- **Errors.** Standard errors are clustered by date. Pricing coefficients use leave-one-day-out jackknife errors.
- **Tools.** The runner refuses Python and DuckDB, so every number was computed with single-line `jq` programs (saved in `CLA-177_scripts/README.md`). The Python in §6 was not executed.

### 1.4 Limits to keep in mind

1. **The test data pre-date the discovery.** GB-145 ran on Dec 26; the tickets used here are Oct 21 – Dec 26. This is an out-of-sample check on other days, not a forward test. A true forward test starts with the shadow log in §6.
2. **Observational prices.** Real tickets were built toward payout rungs, so posted multiple, leg count and legs per game move together. The Nov 29 ladder is the only controlled set besides GB-145.
3. **The leg asks are logged at placement** and were not checked against a quote tape. On short tickets the fill matches their product within about 7%, which is the noise floor of every pricing number below.
4. **No per-maker quotes on real tickets.** The maker is recorded on 20 real fills only, all at 44x posted or higher. Maker-absence (F3) and maker ranking (F4) cannot be replayed.
5. **No quote from the one-miss collection** (`KXMVECROSSCATEGORY-1MISS-R`) exists in any readable file. Everything here is the standard collection with `*PROT` legs inside it.
6. Briefs CLA-175 and CLA-176 cover the neighbouring headings of the same document and finished while this report was being written. They were built separately and agree with it on the three main points: full credit only below about 20x posted, no fixed same-game haircut on real fills, and no hit-rate signal from independence. Two differences are worth knowing. CLA-176 fits the 20–300x zone as a slope of 0.95 with a level step at 20x, where this report uses the CLA-079 hinge slope of 0.851; the break-even column for that zone in §4.8 is therefore slightly strict (93.2% against about 92.4% for a 92¢ leg). And CLA-175 rebuilt the ticket-leg table after the ledger was regraded late on Dec 26; this report's main panel stops at Dec 25 and uses Dec 26 only as a holdout day (§4.10).
7. The auto-generated brief titles come from document headings. "Findings" has testable content; several queued siblings ("5. Status at 5:23 PM PT", "Source status", "Not done") do not, and will cost a worker each unless removed.

---

## 2. Definitions

| Symbol | Definition |
|---|---|
| `A` | Product of the side asks of all legs on the ticket, read at placement |
| posted multiple | `1 / A` |
| `u` | `ln(1 / A)` |
| `P` | Buyer price per contract: the fill price, or the best quote if unfilled (`1 − no_bid`) |
| log markup `y` | `ln(P / A)`. Zero means the ticket priced at the product of asks; +0.057 means 5.7% dearer |
| credit of an added leg | Share of the leg's standalone log-lift `ln(1/ask)` that shows up in the quote |
| same-game additions `x` | `n_legs − n_games` |
| legs per game `lpg` | `n_legs / n_games` |
| stage of a leg | `solo` = only leg from its game on the ticket; `first` = highest-ask leg of a game holding two or more; `added` = any other leg of that game |
| block | All legs from one game on one ticket, two or more legs, de-duplicated across tickets by leg set |
| conditional hit | Outcome of an `added` leg given that every higher-ask leg in its block hit |
| zone slope `s` | Marginal credit by posted multiple: 1.000 below 20x, 0.851 from 20x to 300x, 0.567 from 300x to 3,000x, 0.160 above |
| break-even hit rate | `ask^s`: the true hit probability at which adding the leg leaves expected payout unchanged |
| leg classes | `prot_yes` (series ends `PROT`), `prop_yes`, `prop_no`, `game_total`, `team_total`, `spread`, `moneyline` |

---

## 3. Pricing tests

### 3.1 The discovery sample, re-checked

Recomputing GB-145 with each RFQ's own same-second ask product (the control from CLA-076) reproduces the earlier values exactly:

| Reference maker `3bfc7aa4`, `ln(price / ask product)` | n | Median | Mean | Range |
|---|---|---|---|---|
| Independent additions | 20 | +0.0020 | +0.0030 | −0.019 to +0.064 |
| Same-game additions (all DET@CHI) | 8 | +0.0593 | +0.0516 | +0.012 to +0.077 |
| Same-game, round 1 / round 2 | 3 / 5 | +0.064 / +0.055 | | |

The maker was absent on 6 of 40 RFQs; four of those six had an added leg at 99¢ or 100¢. The same six are also four same-game additions plus two tickets holding a 100¢ leg, so "high ask" and "same game" cannot be separated even here. So inside its own evening the discovery is internally consistent: full credit for independent legs, about 5.7% for a same-game leg, one game, one maker, a 1.3x ticket.

### 3.2 F1 and F2 on real short tickets (posted under 25x)

| Real short tickets | n | Days | Mean `y` | SE | Median same-game additions |
|---|---|---|---|---|---|
| One leg per game | 6 | 4 | −0.021 | 0.013 | 0 |
| Stacked, up to 4 legs per game | 24 | 10 | −0.002 | 0.021 | 10 |
| Stacked, more than 4 legs per game | 4 | 2 | +0.085 | 0.111 | 22 |
| All pregame | 31 | 10 | +0.010 | 0.015 | |
| Flagged in-game | 3 | 3 | −0.047 | 0.157 | |
| Fills only, stacked up to 4 per game | 21 | 8 | −0.004 | 0.024 | |

- **F1 holds here.** Short tickets price at the product of the leg asks.
- **F2 does not.** A flat 5.7% same-game charge predicts +0.059 for the 24 stacked tickets; the data say −0.002 (SE 0.021), a gap of 2.9 standard errors. A 5.7% charge per same-game leg predicts +0.57 (77% dearer) at the median of 10 additions; nothing close to that occurs.
- Examples: three Dec 1 tickets with six legs over three games filled at 0.993, 1.000 and 0.982 of the ask product; six Dec 26 tickets with 10 to 27 legs over 5 to 9 games filled at 0.94 to 0.995.

### 3.3 The Nov 29 probe ladder (controlled, NFL NO legs over 10 games)

| Request | Legs | Max per game | Same-game additions | Posted | Best price ÷ ask product | Curve prediction (§3.4) | Quotes |
|---|---|---|---|---|---|---|---|
| probe10 | 10 | 1 | 0 | 5.4x | 0.970 | 1.000 | 5 |
| probe15 | 15 | 2 | 5 | 14.2x | 1.065 | 1.000 | 5 |
| probe20 | 20 | 2 | 10 | 35.6x | 1.069 | 1.090 | 5 |
| probe80 | 80 | 8 | 70 | 34.3x | 0.994 | 1.083 | 2 |
| probe60 | 60 | 6 | 50 | 74.4x | 0.744 | 1.217 | 4 |
| probe100 | 100 | 10 | 90 | 150x | 1.066 | 1.350 | 2 |
| probe30 | 30 | 3 | 20 | 250x | 1.327 | 1.458 | 5 |
| probe40 | 40 | 4 | 30 | 1,718x | 2.061 | 3.187 | 5 |
| probe130 | 130 | 14 | 120 | 3,837x | 3.454 | 4.988 | 2 |

Going from one leg per game to two (probe10 to probe15) cost about 9% in total for five same-game legs, under 2% per leg; going to 70 same-game legs at a similar posted multiple (probe80) cost nothing. This is one request per row, so each ratio carries the 7% noise of §1.4, but no row is compatible with a per-leg 5.7% charge.

### 3.4 Walk-forward model comparison on all 344 real tickets

Target: `y = ln(P / A)`. Test set: 219 tickets on 16 days (Dec 2 – Dec 26), each predicted from earlier days only. Error is the mean absolute error in log units.

| Model | All (219) | Under 25x (21) | 25–300x (93) | 300x and up (105) |
|---|---|---|---|---|
| M0: product of asks (F1 everywhere) | 0.631 | 0.068 | 0.339 | 1.003 |
| M1: +0.2% and +5.7% per same-game leg (F2, per leg) | 1.103 | 0.711 | 0.930 | 1.334 |
| M2: +0.2% and a flat +5.7% if any same-game leg (F2, flat) | 0.591 | 0.081 | 0.298 | 0.951 |
| M4: posted-multiple curve, slopes refit each day | **0.306** | 0.068 | 0.251 | 0.404 |
| M5: M4 plus a per-same-game-leg term | 0.310 | 0.072 | 0.251 | 0.410 |
| M6: M4 plus `ln(lpg)` | 0.300 | 0.157 | 0.269 | 0.357 |
| M7: M4 plus `(u − ln 20)⁺ × ln(lpg)` | **0.290** | 0.068 | 0.266 | 0.355 |

Full-sample coefficients (leave-one-day-out SE):

- M4: `y = 0.149·(u − ln 20)⁺ + 0.284·(u − ln 300)⁺ + 0.407·(u − ln 3000)⁺`. These are the CLA-079 values to three decimals, so that curve replicates. The knots were chosen on the full sample in CLA-079; only the slopes are walk-forward here.
- M5: the per-same-game-leg coefficient is **+0.0006 (SE 0.0024)** against GB-145's 0.057.
- M7: the stack term is **+0.058 (SE 0.015)**, range 0.047 to 0.067 across the 21 leave-one-day-out fits. With controls for leg count, `*PROT` share and YES share all scaled the same way, it is 0.088 (SE 0.026); leg count enters at −0.064 (SE 0.030), `*PROT` share at −0.051 (SE 0.129) and YES share at +0.009 (SE 0.196).
- M7 against M4 by test day: better on 9, worse on 6, equal on 1. It lost on the two largest days (Dec 3: 0.429 against 0.300, n = 30; Dec 26: 0.273 against 0.244, n = 31).

Reading:

1. **What sets the quote is the posted multiple.** Halving the error from 0.63 to 0.31 comes entirely from the curve. F1 is the special case below 20x.
2. **No fixed same-game haircut exists in real prices.** The per-leg reading is the worst model in the table.
3. **Concentration does cost on long tickets, in a different form.** At 1,000x posted, moving from two legs per game to four adds `0.058 × ln(50) × ln(2) = 0.157` to the log markup, about 14.5% less payout. The term is significant in sample and stable in sign, but the out-of-sample gain is 5% and it loses on 6 of 16 days. That is shadow-grade evidence, consistent with CLA-079's "three or fewer legs per game" guidance.

Median `y` by posted class and stack depth, for reference:

| Posted | One leg per game | Up to 2 per game | 2 to 4 per game | More than 4 per game |
|---|---|---|---|---|
| Under 25x | −0.011 (n = 6) | 0.000 (9) | −0.013 (15) | +0.060 (4) |
| 25–300x | +0.105 (4) | +0.320 (34) | +0.331 (36) | +0.180 (33) |
| 300–3,000x | +0.491 (3) | +0.495 (20) | +0.727 (37) | +1.104 (107) |
| 3,000x and up | +0.943 (1) | — | +1.625 (11) | +2.284 (24) |

### 3.5 F3: legs at 98¢ and above

- Fills: 9 test tickets (2 days) held at least one leg above 98¢, 96 such legs in total. Their walk-forward curve residual averaged −0.214 (SE 0.104), against −0.019 (SE 0.059) for the other 210. They priced no worse; the sample is too small to say they priced better.
- Quotes received, where logged: 2.5 on tickets with a 98¢+ leg (n = 8) against 1.9 without (n = 104). No sign of makers leaving.
- So the maker-absence claim rests on GB-145 alone (4 of 7 tickets with a 99¢+ addition lost the reference maker). It cannot be confirmed or refuted from fills.
- The hit-rate case against these legs is in §4.6 and the tick case in §3.7.

### 3.6 F4: maker dispersion

96 real requests logged two or more quotes (Nov 29: 76; Dec 1: 3; Dec 9: 1; Dec 10: 1; Dec 26: 15). Median quotes per request: 5.

| Gap to the best quote, log units | Median | Mean |
|---|---|---|
| Second-best | 0.175 | 0.288 |
| Median quote | 0.573 | 0.701 |
| Worst | 2.556 | |

By day, the second-best gap was 0.187, 0.067, 0.057, 0.073 and 0.118; the median-quote gap 0.553, 0.545, 0.108, 0.364 and 0.719. Of 22 fills with two or more logged quotes, 21 filled at the best one.

Maker on the 20 real fills that record one: `91e827a3` 10 (median posted 500x to 3,316x), `c1789477` 5, `1768041e` 3, `<redacted>` 1, `6105863f` 1 (44x). The GB-145 reference maker `3bfc7aa4` appears on none. No real fill under 44x posted records its maker, so who wins our short tickets is unknown.

Reading: "always read all quotes and take the best" is right, persistent and already practised. "Confirm the best maker is still present" should be implemented as a price test (best quote against the curve's expected price), not as a maker id.

### 3.7 F5: the price grid

| Fill price | Fills | On the grid |
|---|---|---|
| Below $0.01 | 328 | 323 on $0.0001 |
| $0.01 and above | 177 | 173 on $0.001 (the other four look like blended averages) |

Fill prices: 61 at $0.0010 or less; 93 at $0.0011–$0.0020; 72 at $0.0021–$0.0040; 102 at $0.0041–$0.0099; 114 at $0.010–$0.049; 63 at $0.05 or more.

One tick as a share of price: median 4.2%; 5% or more on 222 fills (44%); 10% or more on 63 (12%). GB-145 measured 0.13% on a 1.3x ticket and said long parlays were untested. They are now: on our ticket mix a tick is material on nearly half of all fills.

Number of independent 92¢ legs needed to move the price one tick, using the zone slope:

| Price (rung) | Tick as % of price | Zone slope | 92¢ legs per tick |
|---|---|---|---|
| $0.0093 (100x) | 1.1% | 0.851 | 0.15 |
| $0.0037 (250x) | 2.7% | 0.567 | 0.58 |
| $0.0018 (500x) | 5.6% | 0.567 | 1.21 |
| $0.0009 (1000x) | 11.1% | 0.160 | 8.8 |

At the 500x rung one 92¢ leg may not move the price at all; at the 1000x rung it takes about nine. A leg that does not move the price adds only miss risk.

---

## 4. Hit rate and calibration tests

### 4.1 Do independent legs hit better than same-game legs?

Unique leg by stage, all asks:

| Stage | Legs | Dates | Mean ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|---|
| Solo (independent) | 1,141 | 40 | 80.4 | 79.8 | −0.7 (1.7) |
| First leg of a stacked game | 1,766 | 42 | 88.2 | 88.9 | +0.7 (0.6) |
| Added same-game leg | 5,515 | 42 | 85.7 | 85.1 | −0.7 (0.6) |

By ask band (hit − ask in points, SE, n):

| Band | Solo | First | Added |
|---|---|---|---|
| Under 80¢ | +0.3 (3.7), 444 | −2.2 (3.2), 210 | +0.1 (1.6), 884 |
| 80–85¢ | −3.9 (2.1), 187 | +2.2 (2.1), 201 | −3.2 (1.5), 940 |
| 85–90¢ | +2.3 (2.4), 211 | +3.5 (1.4), 376 | +0.3 (0.8), 1,613 |
| 90–95¢ | −2.1 (2.2), 250 | −0.4 (1.1), 699 | −0.7 (0.7), 1,683 |
| 95¢ and up | −2.3 (3.9), 49 | +0.6 (1.1), 280 | 0.0 (0.7), 395 |

Independent legs are not better calibrated than same-game legs in any band. The 80–85¢ band runs under its ask at every stage (as CLA-079 found).

Chronological stability at 90¢+ (hit − ask, SE, n):

| Period | First or solo | Added | Added minus first-or-solo |
|---|---|---|---|
| To Nov 30 | +0.7 (1.0), 405 | +0.5 (1.1), 653 | −0.2 |
| Dec 1–12 | −0.9 (1.0), 411 | +0.1 (1.1), 437 | +1.0 |
| Dec 16–25 | −1.3 (1.0), 463 | −1.6 (0.5), 1,027 | −0.3 |

No period shows the independence rule selecting better legs.

### 4.2 Is a same-game surcharge ever earned back by correlation?

If a maker charges 5.7% for a same-game leg, the leg pays for itself only if its hit rate, given the rest of the block hits, exceeds its ask by 5.7% (relative). Conditional hit rates of added legs, given every higher-ask leg in the block hit:

| Cut | Rows | Mean ask | Conditional hit | Hit − ask (SE) | Break-even at +5.7% |
|---|---|---|---|---|---|
| All added legs | 5,259 (3,861 unique legs, 40 dates) | 87.0 | 86.6 | −0.4 (0.7) | 91.9 |
| Second leg of each block only | 1,816 | 86.1 | 85.3 | −0.8 (1.3) | 90.8 |
| Ask under 85¢ | 1,379 | 77.4 | 77.2 | −0.2 (1.6) | 81.8 |
| 85–90¢ | 1,599 | 87.2 | 87.4 | +0.2 (1.0) | 92.1 |
| 90–95¢ | 1,815 | 91.9 | 91.0 | −1.0 (1.0) | 97.2 |
| 95¢ and up | 466 | 96.2 | 95.1 | −1.2 (1.1) | 100 (impossible) |
| To Nov 30 | 1,893 | 85.2 | 86.4 | +1.2 (1.1) | 89.9 |
| Dec 1–12 | 1,130 | 86.7 | 85.5 | −1.2 (1.5) | 91.6 |
| Dec 16–25 | 2,236 | 88.8 | 87.3 | −1.5 (0.8) | 93.6 |

By class, conditional hit − ask: NO props +0.2 (0.9), n = 2,723; unprotected YES props +1.1 (1.4), n = 1,346; game totals +2.5 (2.5), n = 253; team totals +3.7 (7.2), n = 111; spreads −3.2 (4.5), n = 195; `*PROT` YES −7.6 (1.9), n = 602 on 7 dates.

For comparison: the same legs unconditionally ran −1.3 (0.6), and when a higher-ask leg in the block had already missed they ran −3.0 (0.8), n = 2,691. So there is positive same-game dependence, worth about one point of conditional hit rate. It is nowhere near the five points a 5.7% surcharge needs, in any band, class or period.

Block joint outcomes against the product of asks:

| Block size | Blocks | Dates | Mean product | Joint hit | Difference (SE) |
|---|---|---|---|---|---|
| 2 legs | 731 | 37 | 68.3 | 71.3 | +2.9 (1.9) |
| 3–4 | 510 | 34 | 60.1 | 58.6 | −1.4 (3.0) |
| 5–9 | 583 | 31 | 44.5 | 42.5 | −2.0 (2.3) |
| 10 or more | 213 | 21 | 23.3 | 20.7 | −2.7 (3.4) |

Walk-forward Brier scores (1,945 test blocks on 37 dates; 5,015 conditional added-leg rows):

| Forecast | Blocks | Added legs, conditional | Added legs at 90¢+ (n = 2,232) |
|---|---|---|---|
| Product of asks / the ask | 0.19830 | 0.10989 | 0.07477 |
| Surcharge treated as fair (×1.057) | 0.19923 | 0.11279 | 0.07822 |
| Per-leg surcharge treated as fair | 0.22002 | | |
| Walk-forward ratio or offset | 0.19892 | 0.11004 | |
| Walk-forward class offset | | 0.10984 | 0.07460 |

**Conclusion for F2.** Where a same-game surcharge is actually quoted, it is a margin, not a correlation price, and the leg should be swapped for one from another game. Where none is quoted (most real short tickets), a two-leg same-game pair is no worse than two independent legs (+2.9 points, not significant). Neither case supports a fixed haircut table.

### 4.3 Segment tables: 90%+ legs, protected floors, NO ceilings, tail-total boosters

Unique legs at ask 90¢ or higher:

| Class | Sport | Legs | Dates | Mean ask | Hit | Misses | Hit − ask (SE) |
|---|---|---|---|---|---|---|---|
| NO ceiling | NBA | 1,057 | 21 | 93.1 | 93.2 | 72 | +0.1 (0.7) |
| NO ceiling | NHL | 357 | 14 | 92.5 | 93.6 | 23 | +1.0 (1.3) |
| NO ceiling | NFL | 191 | 6 | 93.9 | 93.7 | 12 | −0.1 (2.6) |
| YES floor, unprotected | NBA | 644 | 31 | 92.8 | 92.4 | 49 | −0.4 (0.9) |
| YES floor, unprotected | NFL | 16 | 4 | 93.8 | 93.8 | 1 | 0.0 (5.3) |
| `*PROT` YES floor | NBA | 248 | 5 | 93.2 | 88.3 | 29 | −4.9 |
| `*PROT` YES floor | NFL | 14 | 2 | 93.1 | 78.6 | 3 | −14.5 (15.4) |
| Game total | NBA | 39 | 10 | 92.4 | 94.9 | 2 | +2.5 (2.3) |
| Game total | NHL | 26 | 9 | 92.7 | 92.3 | 2 | −0.4 (4.8) |
| Game total | NFL | 3 | 2 | 91.7 | 100 | 0 | |
| Game total | NCAAF | 12 | 3 | 92.4 | 91.7 | 1 | −0.8 (8.6) |
| Game total | NCAAB | 135 | 9 | 92.4 | 85.2 | 20 | −7.2 (2.7) |
| Spread | NBA | 21 | 8 | 92.4 | 95.2 | 1 | +2.9 (5.4) |
| Spread | NHL | 13 | 6 | 92.8 | 92.3 | 1 | −0.5 (6.9) |
| Spread | NCAAF | 8 | 2 | 90.5 | 62.5 | 3 | −28 (16) |
| Spread | NCAAB | 119 | 10 | 92.7 | 96.6 | 4 | +3.9 (1.5) |
| Team total | NBA | 50 | 9 | 92.5 | 94.0 | 3 | +1.5 (4.9) |
| Team total | NCAAF | 10 | 3 | 91.7 | 90.0 | 1 | −1.7 (12.8) |
| Team total | NFL | 5 | 3 | 95.8 | 100 | 0 | |

(The date-clustered SE for NBA `*PROT` is not meaningful with five dates and is omitted. Moneylines at 90¢+ are not listed: NBA 1 and NHL 4 with no miss, NCAAB 23 with one miss.)

- **Independent team-level boosters (totals, spreads, team totals, moneylines; NBA, NHL, NFL, NCAAF):** 194 legs, 14 misses, hit 92.8% against a mean ask of 92.5% (binomial SE 1.9). Calibrated as far as 194 legs can show. Tail totals alone: 80 legs, 5 misses (93.8%). This is the class GB-145 says gets full credit; it shows no edge over its ask and no deficit.
- **NCAAB game totals fail:** 85.2% against 92.4%, 20 misses in 135. NCAAB spreads did the opposite (+3.9). Whatever the rule on NCAAB turns out to be, the totals do not belong in a booster pool.
- **NO ceilings are the best-supported class:** 1,605 legs across three sports, within one point of the ask everywhere.
- **Protected floors ran 4.9 points under their ask** on the five dates with data. §4.4 looks at whether same-game stacking explains it.

Same table at the GB-145 booster definition (ask 80–98¢), main rows: NO ceilings NBA 1,793 legs, +0.3 (0.7); NHL 891, +1.4 (1.1); NFL 395, −1.6 (1.7). Unprotected YES floors NBA 1,279, +0.1 (0.7). `*PROT` YES NBA 492, −4.4; NFL 39, −15.4 (7.3). Game totals NBA 165, +1.8 (3.5); NHL 95, +0.8 (3.5); NCAAB 253, −5.2 (2.3). Spreads NBA 151, −1.7 (3.2); NHL 39, −9.5 (11.5); NCAAB 225, −0.2 (2.1). Team totals NBA 139, +1.8 (3.2).

Does the independence rule help inside each class? Legs at 90¢+, NCAAB excluded:

| Class | First or solo: n, hit − ask (SE) | Added: n, hit − ask (SE) |
|---|---|---|
| NO ceilings | 533, +1.0 (0.7) | 1,251, −0.2 (0.7) |
| Unprotected YES floors | 220, −2.2 (1.5) | 489, +0.5 (1.1) |
| `*PROT` YES floors | 130, −2.6 (2.0) | 234, −6.4 (4 dates) |
| Team-level boosters | 111, +1.6 (1.7) | 100, −1.0 (3.3) |

Three of four classes lean toward the first-or-solo leg, one leans the other way, and no difference reaches two standard errors.

### 4.4 Protected floors by same-game rank

| `*PROT` YES legs | First or solo: n, ask, hit | Added: n, ask, hit |
|---|---|---|
| All | 178, 91.0, 89.9 | 512, 87.2, 79.3 |
| Dec 21 | 105, 90.9, 87.6 | 261, 86.1, 77.4 |
| Dec 23 | 45, 93.9, 93.3 | 151, 90.6, 84.1 |
| Dec 25 | 22, 89.4, 95.5 | 68, 88.0, 82.4 |
| Ask 90–95¢ only | 77, 92.6, 85.7 | 182, 91.9, 83.5 |

Added `*PROT` legs ran further under their ask than first legs on all three large dates. Inside the 90–95¢ band the gap shrinks to 1.5 points (−6.9 against −8.4), and by rank it is not monotone (rank 1: −1.1; rank 2: −10.5; rank 3: −0.2; rank 4 and beyond: −9.5). So this is mostly cheaper `*PROT` legs missing more, on three dates when unprotected YES props were also weak (CLA-103). It is a shadow flag, not a rule. It does say that the protected-floor problem will not be fixed by any stacking rule.

### 4.5 Walk-forward calibration by class and sport

Offset per class-and-sport cell, `Σ(hit − ask) / (n + 200)` on earlier dates, applied to each test date (7,282 test legs, 41 test dates):

| Class | Test legs | Mean ask | Adjusted p | Hit | Brier, ask | Brier, adjusted |
|---|---|---|---|---|---|---|
| NO ceilings | 3,511 | 87.4 | 87.5 | 87.8 | 0.10141 | 0.10156 |
| Unprotected YES | 1,611 | 83.5 | 84.5 | 83.7 | 0.12587 | 0.12610 |
| `*PROT` YES | 584 | 87.5 | 85.1 | 81.0 | 0.14653 | **0.14479** |
| Game totals | 655 | 84.6 | 83.4 | 81.5 | 0.14103 | 0.14111 |
| Spreads | 579 | 83.3 | 84.3 | 83.1 | 0.13781 | 0.13842 |
| Team totals | 238 | 82.8 | 83.1 | 84.5 | 0.12176 | 0.12217 |
| Moneylines | 104 | 79.2 | 79.3 | 84.6 | 0.13722 | 0.13757 |
| **All** | 7,282 | | | | 0.11807 | 0.11813 |
| **All at 90¢+** | 2,899 | | | | 0.07032 | 0.07020 |

The ask is the best available probability for every class except `*PROT` YES, where a learned negative offset helps a little. Nothing in the GB-145 findings changes that.

### 4.6 Legs at 97¢ and above

| Ask | Legs | Dates | Mean ask | Hit | Misses | Hit − ask (SE) |
|---|---|---|---|---|---|---|
| 97¢+ | 268 | 21 | 97.7 | 95.5 | 12 | −2.1 (1.5) |
| 98.5¢+ | 52 | 6 | 99.0 | 94.2 | 3 | −4.8 (6.2) |

All 12 misses are player props: seven NO ceilings (three NBA threes, one NBA assists, two NFL receiving yards, one NHL assists) and five unprotected YES floors, three of them at 99¢ (two "2+ assists", one "2+ rebounds", Oct 28 – Nov 29). No team-level leg at 97¢+ missed, but there are few of them.

A 98.5¢ leg adds at most 1.5% of payout below 20x and 0.2–0.9% on a long ticket, usually less than one tick. It would need to hit 99.2–99.8% to pay for itself (§4.8). The record is 94.2%. To certify a 99% hit rate at 95% confidence takes 299 graded legs without a miss.

### 4.7 Ticket-level check

| Legs per game on the ticket | Tickets | Legs | Expected misses at asks | Actual misses | Ratio | Expected wins | Wins |
|---|---|---|---|---|---|---|---|
| Up to 1.5 (nearly independent) | 60 | 1,167 | 255.3 | 280 | 1.10 | 4.0 | 0 |
| 1.5 to 3 | 133 | 3,562 | 569.4 | 565 | 0.99 | 6.8 | 7 |
| 3 to 5 | 84 | 3,211 | 426.8 | 478 | 1.12 | 2.2 | 1 |
| More than 5 | 109 | 5,198 | 607.2 | 662 | 1.09 | 1.2 | 0 |

The most independent tickets did not out-hit their asks or win more often. Seven of the eight wins came from moderately stacked tickets. This is 386 tickets and eight wins, so it is descriptive only; it does not show that independence hurts.

### 4.8 Combo multiplier efficiency: what an add-on leg must hit

Break-even hit rate `ask^s` and the payout lift the leg actually buys, by posted-multiple zone:

| Ask | Under 20x: need / lift | 20–300x | 300–3,000x | Above 3,000x |
|---|---|---|---|---|
| 85¢ | 85.0% / +17.6% | 87.1% / +14.8% | 91.2% / +9.7% | 97.4% / +2.6% |
| 88¢ | 88.0% / +13.6% | 89.7% / +11.5% | 93.0% / +7.5% | 98.0% / +2.1% |
| 90¢ | 90.0% / +11.1% | 91.4% / +9.4% | 94.2% / +6.2% | 98.3% / +1.7% |
| 92¢ | 92.0% / +8.7% | 93.2% / +7.4% | 95.4% / +4.8% | 98.7% / +1.3% |
| 94¢ | 94.0% / +6.4% | 94.9% / +5.4% | 96.6% / +3.6% | 99.0% / +1.0% |
| 96¢ | 96.0% / +4.2% | 96.6% / +3.5% | 97.7% / +2.3% | 99.4% / +0.7% |
| 98¢ | 98.0% / +2.0% | 98.3% / +1.7% | 98.9% / +1.2% | 99.7% / +0.3% |
| 99¢ | 99.0% / +1.0% | 99.2% / +0.9% | 99.4% / +0.6% | 99.8% / +0.2% |

GB-145's "+8.7% for a 92¢ leg" is the first column only.

What real legs did against that bar (319 tickets with every leg priced and graded):

| Ticket zone | Tickets | Legs | Mean ask | Hit | Break-even for a marginal leg | Log-payout bought per leg | Log-risk taken per leg |
|---|---|---|---|---|---|---|---|
| Under 20x | 47 | 735 | 89.8 | 89.1 | 89.8 | 0.110 | 0.115 |
| 20–300x | 126 | 3,547 | 85.8 | 85.7 | 87.7 | 0.137 | 0.154 |
| 300–3,000x | 123 | 4,771 | 84.5 | 83.1 | 90.7 | 0.100 | 0.185 |
| Above 3,000x | 23 | 1,227 | 84.6 | 83.6 | 97.3 | 0.027 | 0.179 |

At 90–95¢ on tickets in the 300–3,000x zone: 1,232 legs hit 91.2% against a break-even of 95.4%. Above 3,000x: 308 legs hit 90.3% against 98.7%. By class at 90¢+ on tickets above 300x: NO ceilings 93.6% against a 96.6% bar; unprotected YES 92.7% against 96.3%; `*PROT` YES 86.1% against 96.7%; team-level 92.3% against 96.3%. No class clears the bar.

In dollars, at a $5 stake:

- Short ticket near 1.3x: $5 returns about $6.55. One independent 92¢ leg takes it to about $7.12 (+$0.57) and multiplies the win chance by about 0.92. Fair trade if the leg truly hits 92%.
- 250x rung (price $0.0037, about $1,263 to win): one more independent 92¢ leg in the 300–3,000x zone adds about 4.8%, roughly +$61, and that only if the price moves a full tick. The win chance is multiplied by about 0.91. Expected payout falls about 4%.
- 1000x rung (price $0.0009, about $5,190 to win): one more 92¢ leg adds about 1.3% on the curve, which is one eighth of a tick, so most often $0. The win chance still falls 8–9%.

So the efficient use of a booster on a rung ticket is the one CLA-072 recommended: **swap it in for a weaker leg at the same quote**, never add it on top once the rung is reached.

### 4.9 Dabble 16-leg slips

Dabble pays fixed leg decimals with no RFQ, so there is no maker haircut to test. The only transferable question is dependence. On 293 unique graded legs (hit 62.8%, Dabble implied 63.0%; NHL 198, NBA 95):

| Pair type | Pairs | Residual correlation |
|---|---|---|
| Same event, different players | 481 | +0.025 |
| Same player | 13 | +0.248 |
| Different events, same date | 4,194 | +0.002 |

The same-event value ranges from −0.40 to +0.83 across the 12 dates, so +0.025 is indistinguishable from zero. Nothing in the GB-145 findings bears on Dabble leg accuracy. The slip stays at exactly 16 legs; the existing one-leg-per-player guard (CLA-055) covers the only dependence that shows.

### 4.10 Dec 26 holdout day

Dec 26 is the day of the discovery itself. Its tickets were graded after the main panel was built, so nothing above was fit or tabulated on it. It is one day (34 tickets, 393 unique legs), so these are counts, not estimates.

| Dec 26, unique legs | Legs | Mean ask | Hit | Misses |
|---|---|---|---|---|
| First or solo, all asks | 111 | 89.8 | 89.2 | 12 |
| Added, all asks | 332 | 87.3 | 84.3 | 52 |
| First or solo at 90¢+, not `*PROT` | 49 | 91.7 | 100 | 0 |
| Added at 90¢+, not `*PROT` | 37 | 91.7 | 94.6 | 2 |
| First or solo at 90¢+, `*PROT` | 23 | 96.6 | 100 | 0 |
| Added at 90¢+, `*PROT` | 110 | 93.8 | 89.1 | 12 |
| Team-level legs at 90¢+ (totals, spreads, team totals, one moneyline) | 18 | 92.0 | 100 | 0 |
| Legs at 97¢+ | 41 | 98.2 | 100 | 0 |
| Added legs given every higher-ask leg in the block hit (rows, not unique legs) | 432 | 89.0 | 79.9 | 87 |

- At 90¢+ the first-or-solo legs went 72 for 72 where their asks implied about five misses, while added legs missed 14 of 147. Twelve of those 14 misses are `*PROT` floors. This is the one day in the record where the highest-ask leg of each game clearly beat the rest; the three earlier periods show no such gap (§4.1). It goes into the shadow log as telemetry (rule R8 in §6.6), not into a rule.
- No conditional lift appeared: added legs hit 79.9% when the rest of their block hit, against an 89.0¢ ask and a 93.8% break-even under a 5.7% surcharge. The F2 verdict is unchanged.
- The 18 team-level boosters and the 41 legs at 97¢+ all hit. Adding them to §4.3 and §4.6 gives 212 team-level legs with 14 misses (93.4%) and 309 legs at 97¢+ with 12 misses (96.1%); the 98.5¢ cap and the "calibrated, not certified" reading both stand.
- `*PROT` YES floors ran under their ask again (210 legs at all asks, 86.2% against 89.8¢).

---

## 5. Verdicts

| Item | Verdict | Basis |
|---|---|---|
| F1 as a short-ticket pricing rule (under 20x posted) | **PROMOTE** (pricing model only) | 31 pregame short tickets, mean +0.010 (SE 0.015); GB-145 n = 20, +0.002; Nov 29 probe10 0.970 |
| F1 as a general rule ("a 92¢ leg adds 8.7%") | **REJECT** | Marginal credit 85% / 57% / 16% by zone; curve halves the walk-forward error |
| F2 fixed 92–96% same-game haircut | **REJECT** | −0.002 (SE 0.021) on 24 short stacked tickets; per-leg coefficient 0.0006 (SE 0.0024); worst walk-forward model |
| Legs-per-game term on long tickets | **SHADOW** | 0.058 (SE 0.015); 5% error gain; 9 of 16 days |
| "Never pay a same-game surcharge" | **PROMOTE** (as a re-quote test) | Conditional hit −0.4 (0.7) against a +4.9-point requirement; Brier worse when the surcharge is treated as fair |
| F3 maker leaves on 99–100¢ legs | **INCONCLUSIVE** | 9 real tickets, no adverse sign; no per-maker quotes on disk |
| Cap on add-on legs at 98.5¢+ | **PROMOTE** to pre-bet audit warning | 52 legs, 3 misses; needs 99.2–99.8% to pay; sub-tick on long tickets |
| F4 take the best of all quotes | **PROMOTE** (already practice) | 96 requests, second-best −16%, median −44%; 21 of 22 fills at best |
| F4 maker identity as a rule | **REJECT** | Reference maker on 0 of 20 real fills with a recorded maker |
| F5 grid | **CONFIRM with amendment** | $0.001 at $0.01 and above; $0.0001 below |
| F5 "rounding is immaterial" | **REJECT** for rung tickets | Median tick 4.2% of payout; 5%+ on 44% of fills |
| Independence rule as a hit-rate or calibration gain for 90%+ legs, protected floors, NO ceilings, tail-total boosters | **REJECT** | §4.1–4.5: no segment, band or period shows a gain; walk-forward Brier unchanged |
| NCAAB game totals as boosters | **REJECT** | 85.2% against 92.4%, n = 135 |

---

## 6. Implementable output

Nothing below changes production code. It is a specification for a shadow logger and three checks, to be wired by the Bet Placer role if promoted.

### 6.1 Feature definitions

Per ticket, at quote time:

| Feature | Definition |
|---|---|
| `A` | Product of side asks of all legs, read in the same second as the quotes |
| `u` | `ln(1/A)` |
| `zone`, `slope` | `u < ln 20` → 1.000; `< ln 300` → 0.851; `< ln 3000` → 0.567; else 0.160 |
| `curve_markup` | `0.149·max(u − ln 20, 0) + 0.284·max(u − ln 300, 0) + 0.407·max(u − ln 3000, 0)` |
| `P_expected` | `A · exp(curve_markup)`, rounded up to the grid |
| `tick` | `$0.0001` if price < `$0.01`, else `$0.001` |
| `lpg` | `n_legs / n_games` |
| `stack_term` (shadow) | `0.058 · max(u − ln 20, 0) · ln(lpg)` |
| `resid` | `ln(P_best) − ln(P_expected)` |
| `gap2` | `ln(P_second / P_best)` |

Per leg:

| Feature | Definition |
|---|---|
| `stage` | `solo`, `first`, `added` (§2) |
| `need_hit` | `ask^slope`, using the ticket's zone before the leg is added |
| `p_hit` | Best available calibrated probability: the mid if two-sided, else the ask minus the class offset; never above the ask for `*PROT` YES legs |
| `lift_ln` | `slope · ln(1/ask)` |
| `ticks_moved` | `floor((P_before − P_before·exp(−lift_ln)) / tick)` |
| `role` | `core` (needed to reach the rung) or `addon` (ticket already at its rung without it) |

### 6.2 Thresholds

| Rule | Threshold | Action in shadow |
|---|---|---|
| R1 zone break-even | `addon` leg with `p_hit < need_hit` | flag `ADDON_BELOW_BREAKEVEN`; shadow decision = drop |
| R2 sub-tick add-on | `addon` leg with `ticks_moved == 0` | flag `ADDON_SUBTICK`; shadow decision = drop |
| R3 high-ask cap | any `addon` leg with ask ≥ 0.985 | flag `ADDON_ASK_985`; shadow decision = drop |
| R4 surcharge detector | bracketed re-quote (§6.4): `ln(P_with / P_without) + ln(ask)` > 0.03 for a leg whose game is already on the ticket | flag `SAME_GAME_SURCHARGE`; swap for a leg from a different game or player |
| R5 quote sanity | `resid > +0.30`, or fewer than 2 quotes, or `gap2 > 0.50` | flag `QUOTE_THIN`; re-quote once before accepting |
| R6 stack telemetry | `lpg > 3` at `u > ln 300` | log `stack_term`; no decision |
| R7 pool exclusions | NCAAB game totals; any YES player prop that is not `*PROT` | excluded from the add-on pool |

Standing rules inside these checks: Protected Picks stays on; every YES player prop is `*PROT`; if a NO-ceiling rung or a game is at its exposure cap, the replacement is a **different player or game**, never a tighter rung on the same player.

### 6.3 Prototype (Python; **not executed**, the runner refuses Python)

```python
# cla177_addon_checks.py -- prototype only, never run. Standard library only.
import math

KNOTS = (math.log(20), math.log(300), math.log(3000))
SLOPES_MARKUP = (0.149, 0.284, 0.407)          # walk-forward refit, 344 tickets, Oct 21 - Dec 26
STACK_COEF = 0.058                             # shadow only (SE 0.015)

def zone_slope(u: float) -> float:
    s = 1.0
    for k, b in zip(KNOTS, SLOPES_MARKUP):
        if u >= k:
            s -= b
    return round(s, 3)                         # 1.000 / 0.851 / 0.567 / 0.160

def curve_markup(u: float) -> float:
    return sum(b * max(u - k, 0.0) for k, b in zip(KNOTS, SLOPES_MARKUP))

def tick(price: float) -> float:
    return 0.0001 if price < 0.00995 else 0.001

def expected_price(asks: list[float]) -> float:
    u = -sum(math.log(a) for a in asks)
    p = math.exp(-u + curve_markup(u))
    t = tick(p)
    return math.ceil(p / t - 1e-9) * t

def stage_of(legs: list[dict]) -> None:
    """legs: dicts with 'ask', 'game'. Adds 'stage' and 'rank' in place."""
    by_game: dict[str, list[dict]] = {}
    for leg in legs:
        by_game.setdefault(leg["game"], []).append(leg)
    for group in by_game.values():
        group.sort(key=lambda l: (-l["ask"], l.get("ticker", "")))
        for i, leg in enumerate(group, start=1):
            leg["rank"] = i
            leg["stage"] = "solo" if len(group) == 1 else ("first" if i == 1 else "added")

def check_addon(core_asks: list[float], leg: dict, price_before: float) -> dict:
    """leg: {'ask', 'p_hit', 'game', 'is_yes_prop', 'is_prot', 'cls', 'sport'}."""
    u = -sum(math.log(a) for a in core_asks)
    s = zone_slope(u)
    need = leg["ask"] ** s
    lift_ln = s * -math.log(leg["ask"])
    moved = math.floor((price_before - price_before * math.exp(-lift_ln)) / tick(price_before) + 1e-9)
    flags = []
    if leg["is_yes_prop"] and not leg["is_prot"]:
        flags.append("PROT_MISSING")
    if leg["sport"] == "NCAAB" and leg["cls"] == "game_total":
        flags.append("POOL_EXCLUDED")
    if leg["p_hit"] < need:
        flags.append("ADDON_BELOW_BREAKEVEN")
    if moved == 0:
        flags.append("ADDON_SUBTICK")
    if leg["ask"] >= 0.985:
        flags.append("ADDON_ASK_985")
    return {"zone_slope": s, "need_hit": round(need, 4), "lift_ln": round(lift_ln, 4),
            "ticks_moved": moved, "flags": flags, "shadow_decision": "drop" if flags else "keep"}

def surcharge(p_with: float, p_without: float, ask: float) -> float:
    """Log surcharge of one added leg from a bracketed re-quote; 0 = full credit."""
    return math.log(p_with / p_without) - math.log(ask)

def quote_sanity(quotes: list[float], asks: list[float]) -> dict:
    q = sorted(quotes)
    best = q[0]
    resid = math.log(best) - math.log(expected_price(asks))
    gap2 = math.log(q[1] / best) if len(q) > 1 else None
    thin = len(q) < 2 or resid > 0.30 or (gap2 is not None and gap2 > 0.50)
    return {"best": best, "resid": round(resid, 4), "gap2": gap2, "n_quotes": len(q), "QUOTE_THIN": thin}
```

Golden values for a port: `zone_slope(ln 1000) = 0.567`; `curve_markup(ln 1000) = 0.149·ln 50 + 0.284·ln(10/3) = 0.925`; `0.92 ** 0.567 = 0.9538`; `expected_price` of ten 0.85 asks = `0.1969 → $0.197`; a 92¢ add-on at `$0.0018` with slope 0.567 gives `lift_ln = 0.0473`, `ticks_moved = 0`.

### 6.4 Bracketed re-quote (design only; RFQs are reserved to the order-authorised role)

For a candidate add-on leg `L` on base ticket `B`, in one session and within 30 seconds: quote `B`, quote `B + L`, quote `B` again. Use the best price each time, and the same-second ask of `L`. Surcharge = `ln(P(B+L) / mean(P(B) before, P(B) after)) − ln(ask_L)`. Discard the bracket if the two base quotes differ by more than 1%. A positive surcharge above 0.03 on a same-game leg triggers R4. All three RFQs are deleted unfilled unless the placer decides to take `B` or `B + L`.

### 6.5 Shadow-output schema (`cla177_combo_shadow.v1`, one JSON line per quote round)

```json
{
  "schema": "cla177_combo_shadow.v1",
  "ts_pt": "2026-12-28T16:41:07-08:00",
  "ticket_tag": "D28_PROT_250X",
  "collection": "KXMVECROSSCATEGORY-R",
  "protected_picks": true,
  "stake_usd": 5.00,
  "rung": 250,
  "n_legs": 31, "n_games": 12, "lpg": 2.58, "max_legs_per_game": 4,
  "A": 0.00213, "u": 6.152, "zone": "300-3000x", "slope": 0.567,
  "P_expected": 0.0039, "stack_term": 0.174,
  "quotes": [{"maker": "91e827a3", "price": 0.0037, "contracts": 1263.0}],
  "n_quotes": 4, "P_best": 0.0037, "P_second": 0.0041, "gap2": 0.103, "resid": -0.053,
  "tick": 0.0001, "tick_share": 0.027,
  "payout_usd": 1263.00,
  "bracket": {"leg": null, "P_without_before": null, "P_with": null, "P_without_after": null, "surcharge_ln": null},
  "legs": [{
    "ticker": "KXNHLTOTAL-26DEC28PITCAR-9", "side": "no", "sport": "NHL", "cls": "game_total",
    "game": "26DEC28PITCAR", "is_prot": false, "ask": 0.94, "bid": 0.92, "mid": 0.93,
    "p_hit": 0.93, "p_source": "mid", "stage": "solo", "rank": 1, "role": "addon",
    "need_hit": 0.9655, "lift_ln": 0.0351, "ticks_moved": 1,
    "flags": ["ADDON_BELOW_BREAKEVEN"], "shadow_decision": "drop",
    "outcome": null
  }],
  "ticket_flags": [],
  "placed": false,
  "result": null, "revenue_usd": null,
  "graded_at_pt": null
}
```

`outcome`, `result`, `revenue_usd` and `graded_at_pt` are filled by the post-mortem job; nothing else is ever rewritten.

### 6.6 Promotion criteria

| Rule | Promote when | Kill when |
|---|---|---|
| R1 zone break-even | 20 or more shadow days and 300 or more graded flagged add-on legs; flagged legs hit below their `need_hit` by 2 points or more with a date-clustered z of −2 or lower; a replay shows the rung was still reached on at least 95% of tickets after dropping them | Flagged legs hit at or above `need_hit` over 300 legs |
| R2 sub-tick | 100 or more bracketed pairs where the predicted `ticks_moved == 0`; the observed price moved on fewer than 20% of them | Price moved on 50% or more |
| R3 98.5¢ cap | Promote now as a pre-bet audit warning. Hard gate after 150 more graded legs at 97¢+ if their hit rate stays under 98% | 299 consecutive graded legs at 98.5¢+ without a miss |
| R4 surcharge detector | 30 or more valid brackets on pregame same-game legs across at least 5 games and 3 sports, on bases both under 20x and over 100x. If the median surcharge is 0.03 or more with a rank-sum z of 3 or more against independent brackets, install a per-game charge in the expected-price model | Median absolute surcharge under 0.01: close F2 as an artefact of one in-play game |
| R5 quote sanity | Curve walk-forward error stays at or under 0.30 log units over 10 more days and 100 more tickets; median `resid` within ±0.10 | Error above 0.40 on 100 new tickets: refit knots |
| R6 legs-per-game term | Beats the plain curve on 70% or more of 20 new test days with a pooled error gain of 5% or more and the same sign in every leave-one-day-out fit | Fewer than 50% of days after 20 days |
| R8 stage telemetry (first-or-solo against added, at 90¢+) | 20 or more further days; the gap in hit − ask is 2 points or more with a date-clustered z of 2 or more, inside `*PROT` and outside it separately, and inside the 90–95¢ band | Gap under 1 point after 20 days (Dec 26 was then a one-day event) |
| Team-level boosters as "certified" | 1,075 graded legs at 90¢+ (five sports, no NCAAB) with hit − ask at or above −1.0 point; today there are 194 | Hit − ask at or below −2.0 with z of −2 or lower |

None of these can be met from history alone; each needs the shadow log.

---

## 7. Pre-bet and post-mortem audit hooks

**Pre-bet (one line per ticket in the audit record):** `A`, posted multiple, zone, `P_expected`, best and second quote, `resid`, tick share, legs per game, count of `addon` legs, count of add-ons below break-even, count at 98.5¢+, `*PROT` check on every YES prop, Protected Picks flag.

**Post-mortem (per settled ticket):**

1. For each missed leg: its `role`, `stage`, `need_hit`, `p_hit`, flags at placement. A ticket lost on a flagged add-on is the costed error this report targets.
2. Counterfactual without flagged add-ons: would the ticket have survived, and what would it have paid at the logged bracket or curve price. Report both sides (tickets saved and payout forgone), in dollars.
3. Curve residual by day and by maker, to catch a regime change in maker behaviour early.
4. Same-game blocks: joint outcome against the ask product, added to the running table of §4.2.

---

## 8. Not verified

- Whether the GB-145 same-game surcharge was caused by DET@CHI being at or near tip. The real pregame tickets show no such charge, which fits that reading, but there is no pregame bracket on a second game. CLA-175 reports that most GB-145 legs were already in play when quoted and that the 5.7% figure roughly fits only four in-play tickets from late Dec 26.
- Who quotes best on real short tickets (no maker recorded below 44x).
- Any pricing in the one-miss collection.
- The leg asks in the ticket ledger against a quote tape, especially for `*PROT` legs.
- The dollar payouts in §4.8 use the all-in multiples from CLA-072's table; the exact contract count depends on the fee rounding rule in CLA-080.
- The Python in §6.3.
- MLB: no data.

---

## 9. Standing-rule check

| Rule | Status |
|---|---|
| Six core sports only | Yes; EPL rows of the source ignored |
| Protected Picks on; `*PROT` on every YES player prop | Kept; R7 flags any YES prop without it |
| Dabble slips exactly 16 legs | Unchanged; §4.9 |
| At an exposure cap, switch player rather than tighten the rung | Written into R4 and §6.2 |
| Hit probability and calibration ahead of quote EV | Every verdict in §5 is stated on hit rate and Brier first; the pricing rules only remove unpaid miss risk |
| Stakes in dollars | §4.8 |
| No database, no orders, no RFQs, no production edits, no commits | None |

---

## 10. Files

| File | Content |
|---|---|
| `CLA-177_scripts/tl.jsonl` | 16,603 graded ticket-leg rows from 528 graded tickets with per-ticket legs-per-game count (`kg`) and within-game ask rank (`rg`) |
| `CLA-177_scripts/README.md` | The `jq` programs behind every table, with check values |
| `CLA-177_scripts/cla177_addon_checks.py` | The §6.3 prototype, not executed |
| Inputs reused | `CLA-079_scripts/obs.jsonl`, `CLA-076_scripts/rfq_flat.jsonl`, `CLA-101_scripts/tickets.jsonl`, `CLA-055_scripts/legs_graded.jsonl`, `CLA-175_scripts/tl.jsonl` (Dec 26 holdout only) |
