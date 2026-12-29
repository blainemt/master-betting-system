# CLA-549: Cross-sport transfer of the "Practical rule from the experiments"

**Worker:** Claude Architect, worker 8 · **Written:** 2026-12-28, 01:52–02:40 AM PT · **Mode:** research, spec and prototype only
**Rule under test:** `research/discovery/all_sport_booster_universe.md`, section 3, "Practical rule from the experiments" (GB-145, four bullets, written after 40 quote requests on Dec 26)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No other sport is in any table.
**Safety:** No database was opened. No RFQ, quote request or order was sent. No production file was edited and nothing was committed. No results for games on Dec 27, 2026 or later were opened; the Dec 28 pool was read for quotes only. Python was refused in this runner, so every number comes from inline `jq` over extracts saved by earlier briefs. The prototype linter was written but never run.

---

## 0. Verdict

**The rule transfers across sports once one word is changed: the unit of dependence is the player or the game-line cluster, not the game. It never raises a leg's hit probability in any sport. 0 promotions. Four shadow items, listed in section 8.**

The four GB-145 bullets, sport by sport:

| GB-145 bullet | What transfers | Where it fails or is untested |
|---|---|---|
| 1. Stack independent 85–99c legs from other games or sports; they add close to their full multiplier | **Cross-game independence holds in all five sports with data.** Pair correlation of walk-forward residuals for legs in different games of the same sport: NBA −0.002 (SE 0.001), NFL +0.006 (0.007), NHL −0.004 (0.008), NCAAB −0.010 (0.001), NCAAF −0.013 (0.015). Across sports: +0.003 (0.002). **Quote credit for a new-game leg** (GB-145 quotes, same-read control): NHL 0.993 (n 11), NCAAF 1.000 (n 2), NBA 0.968 (n 5). | **Independence buys no accuracy.** The within-date-and-class effect of being the only leg from its game is NBA +0.8 pp (SE 4.6), NFL +7.9 (5.4), NHL +5.8 (3.8), NCAAB −4.1 (3.0). Pooled: +0.6 (2.1). The signs disagree across sports and no cell reaches z 3. MLB has no priced legs (offseason). |
| 2. Do not add legs from a game already on the ticket just to raise payout (they return 92–96% of face) | **The accuracy reason is narrower than "same game".** Different players in one game are independent: NBA 0.000 (0.006), NFL 0.009 (0.011), NHL 0.029 (0.016). Dependence sits in two places only. The **same player**: NBA 0.115 (0.033), NFL 0.129 (0.030). The **game-line cluster** (total, spread, team totals and moneyline of one game): NBA 0.156 (0.041), NHL 0.112 (0.077), NCAAB 0.208 (0.032). **Price:** the only same-game quotes are 12 NBA adds, and they kept 0.905 of face (range 0.72–0.99) against 0.968 for NBA new-game adds. | No per-sport same-game quote credit exists outside NBA. On real fills pooled across sports, sibling brief CLA-548 measured a +2.0% markup per extra same-game leg (SE 0.2) by within-date regression. That puts the realistic credit at about 0.98 per leg, between GB-145's 0.905 and CLA-178's 0.994. NCAAF line clusters show −0.134 (0.047) on only 29 pairs. |
| 3. Re-quote after each addition; check the best maker, especially for 99–100c legs | **Padding with 98c+ legs loses value wherever it can be measured.** NBA tracker legs asked 98–99c hit 94.8% (268 legs; 93.2% and 95.8% by date half) at a 98.3c ask and 97.0c mid. NCAAB legs hit 97.6% (1,395 legs) at a 98.5c ask. NCAAB total NO at 98c+ hit 93.2% (177 legs) at a 98.6c ask. | The maker-presence check still needs a quote collector in every sport. NHL has 1 tracked leg at 98c+. NFL, NCAAF and MLB have none. |
| 4. Keep `*PROT` on every YES player prop; Protected Picks always on | Standing rule, unchanged. `*PROT` series exist only in NBA and NFL (CLA-542), so in NHL, NCAAF, NCAAB and MLB the rule leaves only NO ceilings and game lines. | Protected YES floors at 85–99c: NBA −3.5 pp vs ask (SE 0.5, 544 legs), NFL −10.1 (7.3, 51 legs). The 96c floor for counting a `*PROT` YES leg as a 90%+ leg (CLA-276/296) holds in both sports. |

**Practical rule, cross-sport form (shadow only):**

1. Build tickets from **dependence clusters**, not games. A cluster is one player, or the set of game-level legs of one game. Different players from the same game count as separate clusters.
2. Put **at most one leg per cluster**. A second leg on the same player, or a second game-line leg in one game (for example NHL NO Over 9.5 together with NO puck line in the same game), is a `STACK`. Its true joint probability is above the product of its mids (by about 1.7% for two 90c legs at ρ 0.156), but makers charge for that. They take back about 2% per same-game leg on pooled fills (CLA-548), and about 9.5% in the 12 NBA GB-145 quotes.
3. **Different-player legs from one game** are accuracy-neutral in every sport measured. Whether they cost price is unmeasured outside NBA, so log the credit at quote time (S549-2).
4. **Do not pad with 98c+ legs** in NBA or NCAAB. NHL, NFL, NCAAF and MLB have no data, so the default is the same until measured.
5. Standing rules apply unchanged: Protected Picks on every parlay, `*PROT` on every YES player prop, no NCAAB on live tickets, Dabble exactly 16 legs, and switching player rather than moving to a tighter rung.

**Dollar view of bullet 2, $5 ticket, fees ignored.** Eight independent 92c legs post 1.95x, a $9.74 payout. A ninth leg from a new game at 92c raises that to $10.59 at full credit; P(all hit) falls from 51.3% to 47.2%. The same ninth leg from a game already on the ticket, at the NBA same-game credit of 0.905, pays $9.58 for the same 47.2% if it is a different player. That costs $1.01 of payout for no accuracy gain. At the pooled fill markup of about 2% per same-game leg (CLA-548), it pays $10.38, a cost of $0.21. If it is a second game-line leg of a game already on the ticket, P(all hit) rises only to about 48.0% (ρ 0.156).

**Dollar view of bullet 3.** Adding an NBA 98c leg multiplies the payout by 1.020 and the survival by 0.948, so ticket value falls 3.3%: about −$0.33 on a $5 ticket at 2x.

---

## 1. What was tested and how

GB-145's four bullets were written from 40 quote requests on Dec 26. CLA-178 validated them pooled across sports, CLA-268 and CLA-299 prototyped a sequencer, and CLA-363 and CLA-457 wrote leg-selection rules and post-mortems. This brief asks a different question: **does each bullet hold sport by sport**, and what is the analog where a sport lacks the market (for example, no `*PROT` series in NHL)?

Each bullet becomes three testable claims per sport:

| Id | Claim | Measure | Table |
|---|---|---|---|
| X1 | An independent leg (the only leg from its game on its ticket) hits more often than its ask, or more often than a same-game leg | Hit minus ask; within-date and within-date×class effect; walk-forward Brier | T1 |
| X2 | Legs in different games fail independently; same-game legs do not | Pair correlation of residuals by pair type: same player, other player same game, game-line cluster, player×line same game, cross-game, cross-sport | T2 |
| X3 | Same-game blocks survive less often than the product of their asks | Wins ÷ Σ product of asks, by block size, `*PROT` content and player stacking | T3 |
| X4 | Tickets with one leg per game survive at the product of their asks | Replay of placed tickets cut to in-band legs, one per game | T4 |
| X5 | A new-game add keeps its full multiplier and a same-game add keeps 92–96% | GB-145 marginal credit, same-read control | T5 |
| X6 | 98–99c legs are not worth adding | Tracker hit rate by ask band | T6 |
| X7 | Dabble 16-leg slips: same-game dependence | Residual pair correlation inside graded slips | T7 |

**Data, all read-only JSONL extracts made by earlier briefs** (paths in `CLA-549_scripts/README.md`):

| Source | Rows | Dates | Used for |
|---|---|---|---|
| `CLA-178_scripts/wf_legs.jsonl`, unique priced placed legs with independence flag and walk-forward offsets | 8,300; 5,265 in test (85–99c, Nov 1+) | Oct 21 – Dec 26 | T1, T2 |
| `CLA-178_scripts/blocksB.jsonl`, unique same-game leg sets at 85–99c | 2,267; 1,486 with 2+ legs in test | Nov 1 – Dec 26 | T3 |
| `CLA-178_scripts/tix.jsonl`, real tickets with replay variants | 561 | Sep 23 – Dec 26 | T4 |
| `CLA-266_scripts/stage_a_rfq_marginal.jsonl`, GB-145 marginal quotes | 30 in scope (4 soccer rows dropped) | Dec 26 | T5 |
| `CLA-080_scripts/fills.jsonl` joined to `CLA-175_scripts/tl.jsonl` | 235 fills | Oct 21 – Dec 26 | T5 note |
| `CLA-103_scripts/panel_trk.jsonl`, tracked legs with ask and mid | 25,712 | Dec 3 – Dec 25 | T6 |
| `CLA-111_scripts/wf_slips.jsonl`, graded Dabble 16-leg slips | 66 slips, 992 legs | Oct 21 – Dec 11 | T7 |
| `CLA-542_scripts/shadow_pool_legs_20261228.jsonl`, Dec 28 pool | 86 legs, quotes only | Dec 28 | T8 |

**Leakage controls.** Walk-forward offsets use only earlier game dates. Every leg sits in one test row (its first ticket appearance). Standard errors are clustered by game date. Nothing dated Dec 27 or later was graded.

**Residual used for correlation.** `r = y − p2`, where `p2` is the ask plus a class-by-rule-status offset learned from earlier dates (CLA-178). Correlation is the pair covariance divided by that sport's mean squared residual. A leg is "game-line" if its ticker has no player block (`u = "T"`).

---

## 2. Sport-by-sport analog, data and expected effect

| Sport | Analog of "independent leg" and "same-game add" | Legs that can enter a ticket under the standing rules | Data on disk | Expected effect on leg hit probability | Measured here |
|---|---|---|---|---|---|
| NBA | Direct. Clusters: each player; each game's lines (total, spread, team totals, 1H lines) | `*PROT` YES floors, NO ceilings, tail totals and spreads | Strong: 3,463 test legs, 30 dates; 11,914 tracker legs; 17 GB-145 quotes | None from independence. Same-player and line-cluster pairs are positively dependent | Independence +0.8 (4.6). Same player 0.115, lines 0.156, other player 0.000. Same-game credit 0.905 |
| NFL | Direct. Clusters: each player; each game's lines | `*PROT` YES floors, NO ceilings, lines | Moderate: 418 test legs, 12 dates; no GB-145 quotes; no tracker rows | None. Same-player dependence like NBA | Independence +7.9 (5.4). Same player 0.129, other player 0.009. Same-game blocks of 4+ legs 0.654 of product (SE 0.196) |
| NHL | Direct for lines and NO ceilings. No `*PROT` series, so no YES player props | NO ceilings (points), tail totals NO Over 9.5/10.5, puck lines, team totals | Moderate: 826 test legs, 21 dates; 11 GB-145 new-game quotes; 1,879 tracker legs | None expected. Line cluster positive | Independence +5.8 (3.8); NO ceilings alone +7.5 (2.8), shadow lead S549-1. Lines 0.112, other player 0.029. New-game credit 0.993 |
| NCAAB | Lines only (spreads, totals, team totals, moneyline). Excluded from live tickets | None live; research only | 511 test legs, 14 dates; 11,919 tracker legs | Line cluster strongest (spread and total share one script) | Independence −4.1 (3.0), opposite sign to NHL. Lines 0.208 (0.032). 98c+ total NO 93.2% at 98.6c |
| NCAAF | Lines (spread NO, team totals). No `*PROT` series | Spread NO, team totals, tail totals | Thin: 47 test legs, 4 dates; 2 GB-145 quotes | Unknown | Lines −0.134 on 29 pairs (not interpretable). New-game credit 1.000 (n 2) |
| MLB | Clusters: starter (K, outs), each game's lines (total, run line, team totals, F5) | No MLB series listed in Dec (offseason; CLA-542) | No priced placed legs: the September MLB tickets carry no asks. Historical tail legs exist (CLA-543 extract) | Strong positive line-cluster dependence expected: a dominant start drives the starter's K over, the opponent's team-total under and the game-total under together | Not on placed legs. Sibling CLA-548 found MLB tail-total NO and margin NO from one game miss together 2.2x as often as independence implies (53 vs 23.8 test-half double misses). That supports the line-cluster rule in MLB. Ticket tests wait for the 2027 season |

---

## 3. T1: does independence raise leg hit rate? (claim X1)

Unique priced placed legs, asks 85–99c, game dates Nov 1 – Dec 26. `I` = only leg from its game on that ticket; `S` = shares the game with another leg on the ticket.

| Sport | Legs / dates | Ask | Hit | Hit − ask (SE) | `I` legs: hit − ask (SE) | `S` legs: hit − ask (SE) | Within date×class effect of `I` (SE) |
|---|---|---|---|---|---|---|---|
| NBA | 3,463 / 30 | 90.8 | 90.7 | −0.1 (0.4) | 103: +1.6 (3.8) | 3,360: −0.2 (0.4) | +0.8 (4.6) |
| NFL | 418 / 12 | 91.0 | 89.7 | −1.3 (1.9) | 26: +3.7 (3.3) | 392: −1.6 (1.9) | +7.9 (5.4) |
| NHL | 826 / 21 | 89.8 | 91.6 | +1.8 (1.0) | 81: +6.8 (2.9) | 745: +1.3 (1.0) | +5.8 (3.8); NO ceilings only +7.5 (2.8) |
| NCAAB | 511 / 14 | 90.5 | 89.2 | −1.3 (1.0) | 302: −3.2 (1.5) | 209: +1.4 (1.6) | −4.1 (3.0) |
| NCAAF | 47 / 4 | 90.8 | 87.2 | −3.6 (4.9) | 1 | 46: −3.8 (5.1) | not estimable |
| MLB | 0 | — | — | — | — | — | — |
| Pooled, 5 sports | 5,265 | | | | 513 | | +0.6 (2.1); excluding NCAAB +4.1 (2.6) |

Walk-forward Brier on the same test legs. Each column adds an offset learned only from earlier dates:

| Sport | Ask alone | + class × rule-status offset (CLA-178) | + sport × independence × class offset |
|---|---|---|---|
| NBA | 0.08339 | 0.08329 | 0.08335 |
| NFL | 0.08994 | 0.09001 | 0.09013 |
| NHL | 0.07667 | 0.07675 | 0.07666 |
| NCAAB | 0.09554 | 0.09595 | 0.09554 |
| NCAAF | 0.11390 | 0.11366 | 0.11392 |

**Reading.** No sport gains more than 0.00010 Brier from knowing that a leg is independent. The point effects disagree in sign: positive in NHL and NFL, negative in NCAAB. That fits sport-specific composition rather than a mechanism. In NHL the independent legs are mostly NO ceilings placed as single fillers; in NCAAB they are mostly spreads and totals from many small games. The NHL NO-ceiling cell (+7.5, SE 2.8, z 2.7) is the only one worth a forward look. It does not clear the z 3.0 promotion bar, let alone the about 3.5 needed after this brief's 96 looks. It becomes shadow lead S549-1.

**Rule consequence.** Independence is a ticket-construction property (T2–T5), not a leg-quality signal. Picking legs by "it is alone in its game" adds nothing to leg hit rate in any sport.

---

## 4. T2: where the dependence sits (claim X2)

Residual pair correlation, unique legs, 85–99c, test dates. Cells read as estimate (date-clustered SE) [pairs].

| Sport | Same player, different market | Different players, same game | Game-line cluster (lines of one game) | Player × line, same game | Different games, same sport |
|---|---|---|---|---|---|
| NBA | **0.115** (0.033) [2,953] | 0.000 (0.006) [37,361] | **0.156** (0.041) [780] | −0.009 (0.011) [6,482] | −0.002 (0.001) [410,854] |
| NFL | **0.129** (0.030) [202] | 0.009 (0.011) [3,935] | 0.193 (0.380) [25] | 0.040 (0.027) [608] | 0.006 (0.007) [7,985] |
| NHL | 0.067 (0.170) [57] | 0.029 (0.016) [5,033] | 0.112 (0.077) [54] | −0.033 (0.020) [724] | −0.004 (0.008) [24,895] |
| NCAAB | — | — | **0.208** (0.032) [488] | — | −0.010 (0.001) [17,838] |
| NCAAF | — | — | −0.134 (0.047) [29] | — | −0.013 (0.015) [504] |
| MLB | no data | no data | no data | no data | no data |
| Across sports | | | | | +0.003 (0.002) [260,208] |

**Reading.**

- **Cross-game independence transfers to every sport with data.** NCAAB's −0.010 is precisely estimated but tiny. Over the 45 pairs of a 10-leg NCAAB ticket at 90c it moves P(all hit) by about −0.4% of its value.
- **The game is the wrong unit.** Different players in one game are as independent as legs in different games in NBA and NFL. NHL's 0.029 (z 1.8) is the only hint of a game-level shock among players, and it fits shared scoring environment: a 7-goal game lifts several players' points together.
- **Two units carry real dependence.** These are the same player (NBA and NFL about 0.12, consistent with CLA-104 and CLA-282) and the game-line cluster (NBA 0.156, NCAAB 0.208, NHL 0.112). A total NO and a spread NO from one game both win in a close, low-scoring game and fail together in a blowout shootout. That is the same script.
- **Player × line in the same game is not dependent** (NBA −0.009, NHL −0.033). A player NO ceiling plus that game's total NO is not a stack.

---

## 5. T3–T4: what dependence does to survival (claims X3, X4)

**T3. Same-game blocks (2+ legs from one game on one ticket) against the product of their asks.** Cells read as blocks: wins / expected wins (ratio, SE).

| Sport | All blocks | 2–3 legs | 4+ legs | Every leg a different player | Contains a stacked player |
|---|---|---|---|---|---|
| NBA | 966: 568 / 586.6 (0.968, 0.043) | 334: 261 / 254.7 (1.025, 0.038) | 632: 307 / 331.9 (0.925, 0.054) | no `*PROT`: 492, 1.021 (0.056); with `*PROT`: 190, 0.929 (0.081) | no `*PROT`: 145, 0.946 (0.073); with `*PROT`: 139, 0.803 (0.134) |
| NFL | 116: 68 / 80.0 (0.850, 0.116) | 64: 0.963 (0.101) | 52: 19 / 29.1 (0.654, 0.196) | 95: 0.906 (0.099) | 21: 3 / 8.2 (0.364, 0.528) |
| NHL | 282: 179 / 172.5 (1.037, 0.036) | 128: 1.108 (0.052) | 154: 0.943 (0.065) | 238: 1.026 (0.040) | 44: 1.113 (0.172) |
| NCAAB | 99: 84 / 81.1 (1.036, 0.035) | 99 | 0 | — (line blocks only) | — |
| NCAAF | 23: 17 / 18.9 (0.898, 0.105) | 23 | 0 | — | — |

Positive correlation should lift block survival above the product of the asks. Where it does not, the block's legs were mispriced. In NBA, blocks with a stacked player and a `*PROT` YES leg survive 0.803 of the product. That is the `*PROT` YES shortfall at 85–95c (T1: −3.5 pp per leg) compounding inside the block. Without `*PROT` legs, different-player NBA blocks survive 1.021 of product. NFL's 4+ leg blocks (0.654) carry the same pattern on a thinner sample: NFL `*PROT` YES −10.1 pp, stacked players 3 of 8.2. NHL and NCAAB blocks have no `*PROT` legs and survive at or above the product, as positive line dependence predicts.

**T4. Placed tickets cut to in-band legs, one per game** (CLA-178 variant V3; unique leg sets; slates from Nov 1). Cells read as tickets: wins / expected wins at asks (ratio, SE).

| Composition | Tickets / slates | Legs per ticket | Wins / expected | Ratio (SE) |
|---|---|---|---|---|
| Several sports | 183 / 30 | 9.7 | 91 / 91.0 | 1.000 (0.083) |
| NBA only | 73 / 17 | 7.9 | 45 / 42.7 | 1.055 (0.068) |
| NFL only | 12 / 4 | 7.8 | 3 / 5.5 | 0.543 (0.534) |
| NHL only | 4 / 1 | 10.5 | 3 / 1.3 | — |
| NCAAB only | 4 / 3 | 11.3 | 0 / 1.5 | — |

One-per-game tickets survive at the product of their asks in every sport with enough slates. That is what cross-game independence plus calibrated legs predicts. The NFL shortfall rests on 12 tickets over 4 slates and is noise at SE 0.53.

---

## 6. T5–T7: price, padding and Dabble (claims X5–X7)

**T5. GB-145 marginal credit** (`credit_drift`: quote after the add divided by its own posted multiple at the same read; 1.0 = full multiplier):

| Sport | Add type | Variants | Mean credit | Range | Labels |
|---|---|---|---|---|---|
| NBA | new game | 5 | 0.968 | 0.914–0.996 | 3 ADD_OK, 2 MAKER_CHECK |
| NBA | same game | 12 | 0.905 | 0.719–0.992 | 4 ADD_OK, 4 WIDE_QUOTE, 3 PROT_TWIN_MISSING, 1 MAKER_CHECK |
| NHL | new game | 11 | 0.993 | 0.929–1.012 | 11 ADD_OK, 3 MAKER_CHECK, 1 WIDE_QUOTE |
| NCAAF | new game | 2 | 1.000 | 0.997–1.003 | 2 ADD_OK |
| NFL, NCAAB, MLB | — | 0 | not measured | | |

The 92–96% claim rests on 12 NBA quotes from one evening. Four of those had wide quotes and three had a missing `*PROT` twin, so part of the shortfall is quote quality rather than correlation pricing. Real fills cannot settle the question. Of the 235 priced fills, 96–100% in every composition already held same-game legs, and payout share falls with ticket size for every composition (multi-sport: 0.96 under 25x posted, 0.68 at 25–1,000x, 0.31 above 1,000x; NBA only: 1.05, 0.81, 0.68). A raw comparison by composition therefore cannot isolate the same-game markup. Sibling brief CLA-548 identified it pooled across sports from within-date variation in the count of extra same-game legs: +0.0202 in ln(quote / product of asks) per extra same-game leg (SE 0.0021), with no effect from the number of games (−0.011, SE 0.007). The fills are too few to split that by sport (NBA-only 42 fills, NFL 2, NCAAB 6, none NHL-only). The per-sport and per-pair-type split needs a quote collector (S549-2).

**T6. Padding: tracked legs by ask band** (pre-game tracker, Dec 3–25). Cells read as legs, then ask / mid / hit in percent.

| Sport | 85–94c | 95–97c | 98c | 99c |
|---|---|---|---|---|
| NBA | 4,834: 89.5 / 88.6 / 89.0 | 951: 95.9 / 95.0 / 94.8 | 189: 98.0 / 96.8 / **93.7** | 79: 99.0 / 97.5 / 97.5 |
| NCAAB | 4,391: 90.1 / 88.9 / 88.8 | 1,460: 96.0 / 94.8 / 94.6 | 692: 98.0 / 96.8 / 97.5 | 703: 99.0 / 97.7 / 97.6 |
| NHL | 879: 89.5 / 88.7 / 89.4 | 72: 95.6 / 94.4 / 93.1 | 0 | 1 |

In both NBA and NCAAB the mid is the calibrated probability (CLA-103) up to 97c. At 98c+ NBA legs, mostly player NO ceilings, fall 2.2 pp below their mid: 94.8% against 97.0%, z about −2.1. The NBA rebounds NO cell is the weakest: 90.6% on 64 legs. NCAAB 98c+ legs sit on their mid, except total NO: 93.2% on 177 legs at a 98.6c ask and 97.1c mid. That cell matters for the tail-total booster family because an extreme total NO is exactly that leg. NCAAB is not on live tickets, but the NBA and NHL analogs should be checked before 98c+ tail totals are used as boosters (S549-4).

**T7. Dabble 16-leg slips** (66 graded slips, 992 legs: NBA 532, NHL 422, NFL 38; residual = outcome minus Dabble-implied probability):

| Pair type | Pairs | Correlation (SE) |
|---|---|---|
| Same team, same game | 299 | 0.106 (0.078) |
| Opposite teams, same game | 650 | −0.022 (0.034) |
| Different games | 6,266 | 0.032 (0.022) |

Dabble prices each leg separately, so positive dependence raises P(16 of 16) at no price cost. It also fattens the many-miss tail. Neither effect is measurable at these SEs. For Dabble the transferable rule is only "spread players across games and teams", which matches current practice. No change is proposed, and slips stay exactly 16 legs.

---

## 7. Implementable output

### 7.1 Feature definitions

| Feature | Definition | Threshold or use |
|---|---|---|
| `unit_key` | `("P", team+player block)` when the ticker's third block matches `^[A-Z]{2,4}[A-Z]+[0-9]+` and the series is not a line series. Otherwise `("L", game)` | Cluster identity |
| `cluster` | `(sport, unit_key)` | At most 1 leg per cluster (shadow) |
| `stack_type` | `SAME_PLAYER` if 2+ legs share a `P` cluster; `LINE_CLUSTER` if 2+ legs share an `L` cluster | Flag, WARN |
| `rho_cluster` | Pair correlation from T2: NBA 0.115 (player) / 0.156 (lines); NFL 0.129 / 0.193; NHL 0.067 / 0.112; NCAAB lines 0.208; NCAAF and MLB 0 until measured | Joint-probability estimate only |
| `p_joint_est` | Π over clusters of `min(min p_i, Π p_i + Σ_{i<j} ρ √(p_i q_i p_j q_j))`, with `p` = mid | Audit; never used to raise stake |
| `pad_flag` | ask ≥ 0.975 | WARN `PAD_98C_PLUS` |
| `prot_floor_flag` | YES player prop with ask < 0.96 | WARN `PROT_YES_UNDER_96C` (standing finding) |
| `credit_new`, `credit_same` | Quote after the add ÷ (quote before × 1/ask_added) at the same read, split by whether the added leg's game is already on the ticket | Collector field (S549-2) |
| `keep_ratio` | `Σ ln(ask) / Σ ln(mid)` (CLA-542) | Ranks multiplier efficiency |

### 7.2 Pseudocode (shadow ticket builder hook)

```
legs = pre-game pool legs, core 6 sports, NCAAB excluded for live, Protected Picks on
for leg in legs: leg.cluster = (leg.sport, unit_key(leg))
sort legs by mid descending (mid = leg probability), then by keep_ratio descending
ticket = []; used = {}
for leg in legs:
    if leg.ask >= 0.975: continue                         # S549-3 padding veto (shadow)
    if is_yes_player_prop(leg) and not is_prot(leg): continue    # standing rule
    if is_yes_player_prop(leg) and leg.ask < 0.96: continue      # standing finding
    if leg.cluster in used:
        if safer rung of this player is capped: switch to another player   # standing rule
        continue                                          # one leg per cluster
    ticket.append(leg); used.add(leg.cluster)
    requote(ticket); log credit_new or credit_same (S549-2)
    if best maker missing or credit < 0.95: drop leg, mark MAKER_CHECK
    stop when posted target reached or exp_misses_at_mid >= 1.0
emit cla549.cluster_rule.v1 row
```

The prototype is `CLA-549_scripts/cla549_cluster_rule.py`, a pure-function linter with a `--selftest`. It was not executed.

### 7.3 Shadow output schema `cla549.cluster_rule.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla549.cluster_rule.v1` |
| `ticket_id`, `label`, `slate_date`, `built_at_utc` | str | Identity; built strictly before the first start time |
| `n_legs`, `n_games`, `n_clusters`, `n_stacked_clusters` | int | Structure |
| `p_joint_est` | float | Section 7.1 estimate at mids |
| `ask_product`, `posted_mult_at_ask` | float | Price |
| `keep_ratio` | float | CLA-542 efficiency |
| `exp_misses_at_mid` | float | Σ (1 − mid); CLA-299 found tickets at 2+ expected misses returned $0 on $673.00 |
| `credit_log` | list of {leg, same_game, credit, best_maker_present} | One entry per add (S549-2) |
| `flags` | list | `SAME_PLAYER_STACK`, `LINE_CLUSTER_STACK`, `PAD_98C_PLUS`, `PROT_YES_UNDER_96C`, `YES_PROP_NOT_PROT`, `PROTECTED_PICKS_OFF`, `NCAAB_LIVE_EXCLUDED`, `OUT_OF_SCOPE_SPORT` |
| `verdict` | str | `BLOCK` (a standing rule broken), `WARN` (a shadow flag), `OK` |
| `live_effect` | str | Always `none (shadow)` until Blaine approves |
| Post-mortem fields, filled after settlement | `y_ticket`, `missed_legs`, `missed_clusters`, `miss_from_stack` (bool) | Post-mortem audit |

### 7.4 Promotion criteria

Nothing goes live without Blaine's yes. A shadow item is proposed for review only when all of these hold:

1. **Forward data only.** Legs or quotes from a period that starts after Blaine releases a forward window. The Dec 27+ holdout stays sealed for research until he does.
2. **Per sport, not pooled.** Each sport passes alone, or the item is limited to the sports that pass.
3. **Forward t ≥ 3.0** on the item's own metric, with SEs clustered by game date. Metrics: S549-1 hit minus mid; S549-2 the `credit_same − credit_new` difference; S549-3 and S549-4 hit minus mid of vetoed legs.
4. **Calibration.** Walk-forward Brier of the mid plus the item must beat the mid alone on the forward window.
5. **Ledger.** The tested version is counted in the multiple-testing ledger (this brief: 96 looks, `CLA-549_scripts/multiple_testing_ledger.jsonl`), and one untouched holdout slate block stays unopened.
6. **Single contracts first.** Paper-test on single contracts before any ticket use, per standing orders.

---

## 8. Shadow items registered

| Id | Item | Evidence now | Forward test |
|---|---|---|---|
| S549-1 | NHL player NO ceilings placed as the only leg from their game hit above the mid | +7.5 pp (SE 2.8) within date, 58 legs, 9 dates; z 2.7; walk-forward Brier gain 0.00086 on 81 independent NHL legs | **Same lead as CLA-547's S547-1** (NHL solo player NO +8.1, z 3.32 on its extract, failing its Bonferroni bar of 3.6). It rests on the same placed legs, so it is one test, not two. 200+ forward NHL NO-ceiling legs on 15+ dates, split independent/same-game. Promote only at t ≥ 3 |
| S549-2 | Same-game marginal credit by sport | NBA only: 0.905 (n 12) against 0.968 new game | Quote collector logs `credit_same`/`credit_new` per add in every sport. 30+ adds per sport per type |
| S549-3 | 98c+ padding veto, NBA | 268 legs: 94.8% hit against a 97.0c mid (z about −2.1); rebounds NO 90.6% | Forward tracker legs at 98c+ in NBA, NHL and NFL. Veto if hit − mid ≤ −1.5 pp at t ≥ 3 |
| S549-4 | Extreme tail-total NO at 98c+ (booster family) | NCAAB total NO 93.2% at a 97.1c mid (177 legs) | Measure the NBA/NHL/NFL analogs (NHL NO Over 9.5 at 98c+) before any 98c+ total is used as a booster |

---

## 9. Mirror, second-order and audit notes (EE² axes)

- **Mirror.** Positive line-cluster dependence means stacking a game's lines raises the true joint probability. In a market that prices legs independently this would be an edge for the stacker. Kalshi makers do not price that way: the one measured same-game credit (0.905) takes back more than the dependence gives (about +1.7% for two 90c legs). On Dabble, which prices legs separately, the dependence is free but unmeasurable at n 66 slips.
- **Second-order.** If makers charge a flat same-game discount, they overcharge different-player same-game adds (ρ ≈ 0) and undercharge line-cluster stacks (ρ 0.11–0.21). S549-2's per-type credit log tests exactly that. If it holds, the efficient same-game add is a line stack, which is the opposite of what the GB-145 bullet suggests. That case would need Blaine's review before any use.
- **Pre-bet audit.** Add `n_clusters`, `n_stacked_clusters`, `exp_misses_at_mid` and `pad_flag` to the immutable pre-bet snapshot. All four come from quotes alone.
- **Post-mortem.** For each lost ticket record whether the misses fell inside one cluster (`miss_from_stack`). Under independence, two misses in one cluster should be rare. A rising share is the first sign of a model or pricing break.

---

## 10. Limits

- **MLB:** no priced legs exist (offseason), so the MLB column is a design, not a test.
- **NCAAF:** 47 legs and 29 line pairs over 4 dates. Every NCAAF number is "not shown", not "passed".
- **Fills:** same-game price can be identified from fills only pooled across sports (CLA-548: +2.0% per leg), not by sport (section 6).
- **Sibling overlap:** CLA-546 reports a fill markup when an NHL leg is on the ticket (+0.37 log, t 2.4, shadow S546-1). That is the only per-sport fill signal so far, and S549-2's collector would also test it. CLA-547 (marginal leg) and CLA-548 (GB-145 Findings) ran the same night on overlapping extracts. Their results agree with this brief's: cross-game independence holds, the same player is the dependence unit, and the NHL solo NO-ceiling lead is shared. CLA-548's MLB/NHL tail × margin double-miss warning (W548_TM) is the line-cluster finding seen from the miss side.
- **Tracker coverage:** the tracker covers only NBA, NCAAB and NHL, and it holds no `*PROT` series (CLA-268 trap).
- **Mixed-period ratios:** the T3/T4 ratios use asks at placement. The mid would be the better probability (CLA-274), but the placed-leg extract does not carry it for all rows.
- **Multiple testing:** 96 looks in this brief. The smallest p-value that matters, NHL S549-1 at z 2.7, does not survive correction.

---

## Appendix: main programs (inline `jq`, single line; full forms in the session log)

Pair correlation by type (T2), run on `CLA-178_scripts/wf_legs.jsonl`:

```
def ps: {s: (map(.r)|add), q: (map(.r*.r)|add), n: length} | {pp: ((.s*.s - .q)/2), np: (.n*(.n - 1)/2)}; def sm(f): {pp: (map(f.pp)|add // 0), np: (map(f.np)|add // 0)}; def agg($t; $m): (map(select(.[$t].np > 0) | {pp: .[$t].pp, np: .[$t].np})) as $c | ($c|length) as $Dn | (($c|map(.pp)|add) // 0) as $P | (($c|map(.np)|add) // 0) as $N | if $N > 0 then {pairs: $N, dates: $Dn, rho: ($P/$N/$m*1000|round/1000), se: (if $Dn > 1 then ((($c|map((.pp - ($P/$N)*.np)*(.pp - ($P/$N)*.np))|add)*$Dn/($Dn - 1))|sqrt/$N/$m*1000|round/1000) else null end)} else {pairs: 0} end; [.[] | select(.d >= "2026-11-01" and .a >= 0.85 and .a <= 0.99)] | group_by([.m,.s]) | map(.[0] | . + {r: (.y - .p2)}) | (group_by(.sp)|map({key: .[0].sp, value: (map(.r*.r)|add/length)})|from_entries) as $msr | group_by(.d) | map(group_by(.sp) | map(. as $S | ($S|map(select(.u != "T"))|group_by([.g,.u])|map(ps)|sm(.)) as $PU | ($S|map(select(.u == "T"))|group_by(.g)|map(ps)|sm(.)) as $LN | ($S|map(select(.u != "T"))|group_by(.g)|map(ps)|sm(.)) as $PG | ($S|group_by(.g)|map(ps)|sm(.)) as $G | ($S|ps) as $W | {d: $S[0].d, sp: $S[0].sp, player_same: $PU, lines_same_game: $LN, player_other_same_game: {pp: ($PG.pp - $PU.pp), np: ($PG.np - $PU.np)}, player_x_line_same_game: {pp: ($G.pp - $PG.pp - $LN.pp), np: ($G.np - $PG.np - $LN.np)}, xgame: {pp: ($W.pp - $G.pp), np: ($W.np - $G.np)}})) | flatten | group_by(.sp) | map(.[0].sp as $s | {sp: $s, player_same: agg("player_same"; $msr[$s]), player_other_same_game: agg("player_other_same_game"; $msr[$s]), lines_same_game: agg("lines_same_game"; $msr[$s]), player_x_line_same_game: agg("player_x_line_same_game"; $msr[$s]), xgame: agg("xgame"; $msr[$s])}) | .[]
```

Within date×class effect (T1): demean `x` (1 if independent) and `e = y − a` within `date|class` cells, slope `Σ xd·ed / Σ xd²`, with the SE clustered by date over cells where `xd ≠ 0`.

Same-game blocks (T3): on `blocksB.jsonl`, rows with `k ≥ 2` and `d ≥ 2026-11-01`. `ratio = Σ y / Σ pa`. SE = √(D/(D−1) · Σ_d (Σ(y − pa))²) / Σ pa.

The fill join (T5 note) uses `mve | split("-") | .[1]` as the ticket key into `tl.jsonl.tk`. All 235 fills joined except 7.
