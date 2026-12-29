# CLA-212 — Follow-through on CLA-175: walk-forward validation of "3. Live RFQ multiplier experiments" (GB-145)

**Worker:** Claude Architect, Worker 8 · **Written:** 2026-12-27, 2:51–3:17 AM PT · **Mode:** research only
**Reference input:** `research/claude_architect/reports/cla-175_walk_forward_validation_3_live_rfq_multiplier_experiments.md`
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB. Tickets holding a women's college basketball leg are left out of the ticket tables; no soccer, tennis or UFC leg appears anywhere.

---

## 0. Verdict

**Nothing is promoted. CLA-175's rejection of GB-145 §3 as a leg-accuracy input stands, and its one surviving lead (`solo_game_leg`) is retired.** In its place one narrower item goes into shadow: a count of legs per game on the ticket, with an NHL-only advisory.

No new slate, fill or quote round exists since CLA-175 was written (the combo ledger was last regraded at 11:12 PM PT on Dec 26). So this brief does not add days. It runs the tests CLA-175 left open, on the same graded tickets plus three samples CLA-175 did not use: the model probabilities stored with each placed leg, the tracker panel of all quoted NHL points legs (placed or not), and graded Dabble 16-leg slips.

| CLA-175 item | What the follow-through found | Decision |
|---|---|---|
| Lead: outside NCAAB, a leg that is the only one from its game out-hits its ask by 4.0 points | Reproduced exactly (230 legs, +4.0, SE 1.9). It is not an independence effect and not a five-sport effect. It sits in NHL (93 legs, +7.5, SE 2.5; NO 2+/3+ points 53 of 54) and is the top step of a depth gradient: NHL legs from games with 1 / 2–3 / 4–6 / 7+ legs on the ticket ran +7.5 / +4.0 / −1.1 / −0.8 against ask. NBA shows no gradient (+1.1 / +0.2 / +0.1 / −0.5) | **Retire `solo_game_leg`**; replace with `legs_in_game` |
| Is that gradient usable as a probability feature? | Walk-forward from Dec 1: on all legs the Brier score is 0.08990 at the ask and 0.08992 with a sport × depth offset. On NHL legs alone it improves by 0.00038 (SE 0.00028), better on 9 of 11 dates. On the Dec 26 holdout NHL shallow legs went 37 of 38 at an 89.9c ask, but NBA shallow legs went 40 of 47 at the same ask | **Reject as a feature.** NHL-only **shadow** advisory |
| Does the builder's first pick per game carry information beyond the price? | Mixed. On the ledger, NHL legs ranked first in their game by stored model edge ran +7.7 (SE 2.7, n = 93) and deeper legs +0.1. Against the unselected tracker pool (Dec 3–21) the shallow NO 2+ points picks hit 87.7% at 87.6c while legs nobody placed hit 90.6% at 90.1c. The gap in that window comes from deep picks doing badly (81.6% at 89.4c, 4 dates), not from first picks doing well | Shadow; forward test defined in §10.4 |
| Same question on Dabble 16-leg slips | Solo-game legs hit 80.0% against 70.0% for stacked legs (gap +10.0, SE 3.9, 483 unique legs). The whole gap is December (+16.7) and it is NBA, not NHL; before Dec 1 the gap was −1.6. Opposite sport, unstable period | **No rule for Dabble** |
| Protected floors (`*PROT` YES) | Depth does not help them: shallow −6.6 (SE 3.2), deep −4.2 (SE 0.7) at 90c and above. CLA-175's "prefer the 95–99c band" held in both later folds: 65 of 66 on Dec 15–25 and 49 of 51 on Dec 26, against 83.8% and 87.7% at 90–95c | Keep the band preference in shadow |
| NO ceilings | At ask when deep (93.0% at 93.1c, n = 1,399), +2.7 when shallow (SE 1.7, n = 256). The shallow excess is the NHL result again | No change |
| Tail-total and spread boosters | Five sports at 90c and above: shallow 94.4% at 92.6c (n = 125), deep 91.4% at 92.2c (n = 81); difference inside its error. NCAAB tail legs 88.8% at 90.5c (n = 419) | No gain |
| "Do not pad with 97c+ legs" | On placed legs the shortfall was an October–November result (93.5% at 97.3c, n = 123). From Dec 15 placed legs at 97c+ went 164 of 167 at a 98.0c ask. Sibling briefs still find the wider quoted pool short of its ask at 98c+, so the advice stays, but as a payout argument (little added for the risk), not as a measured shortfall on our placed legs | Keep as advisory |
| Schema field `killed_by` (never computed in CLA-175) | Computed for all 560 tickets. Where a ticket had both a stacked block and solo add-on legs (224 tickets), the solo legs were the only cause of the loss on 5, the stacked block on 104, both on 112. Solo blocks survived 107 times against 111.7 expected from their asks | Add to the post-mortem as specified in §10 |
| Price warning `floor_gap > $0.0012` at 100x and above | Would have fired on 37 of 80 fills after Dec 11 (46%). It is not a warning. Zone thresholds frozen on earlier fills fire on 2 of 21 (100–300x) and 14 of 59 (300x and above) | **Replace** with rolling zone quantiles |
| Price warning `ln ratio > +0.15` under 25x | Equal to the 80th percentile of earlier fills (0.163). Fired on 3 of 22 later fills | Keep in shadow |
| "A 99–100c leg lowers the quote" | Not visible on fills: 17 tickets held a leg at 98.5c or more and their price-to-product ratio was lower than their zone's median in 3 of 4 zones | Still not testable properly; no rule |

**What the reader should do with it.** Nothing changes in live building. Log `legs_in_game` and the within-game pick rank on every ticket leg from Dec 27, and score the NHL shallow-against-deep gap on new slates with the bar in §10.4. Do not carry the +4.0 solo figure, or the NHL depth figure, into any probability.

---

## 1. What was tested and with what

### 1.1 Open items taken from CLA-175

1. Its §4.4 lead and its own explanation ("a builder that takes one leg per game takes its best-ranked leg") — never tested.
2. Its §10.2 schema field `killed_by` — defined, never computed.
3. Its §9 warning thresholds — proposed without a replay.
4. Its §7.4 rule on 97c+ legs and §8 preference for 95–99c protected floors — stated on pooled data, not by fold.
5. Its §10.4 promotion bar for `solo_game_leg` (600 new independent legs) — never costed in calendar time.

### 1.2 Data

| Source | Use | Size |
|---|---|---|
| `CLA-175_scripts/tl.jsonl` | Ticket-leg table: ask at placement, outcome, legs from the same game on the ticket | 561 graded tickets, 18,202 rows, Sep 23 – Dec 26 |
| `CLA-177_scripts/tl.jsonl` | Same tickets through Dec 25 with the stored model probability per leg | 11,903 five-sport rows, 8,038 with a probability |
| `CLA-197_scripts/nhl_legs.jsonl` | Every quoted Kalshi NHL points leg, placed or not, last quote before puck drop, graded | 2,136 legs, Dec 3–21; 1,093 NO legs at 85–99c |
| `CLA-111_scripts/wf_legs.jsonl` + `CLA-112_scripts/slip_legs.jsonl` | Graded Dabble legs joined to slip membership | 53 sixteen-leg slips, 27 dates, 483 unique graded legs |
| `CLA-212_scripts/legs_depth.jsonl` (new) | One row per placed leg at 85–99c with its shallowest depth | 5,356 legs |

### 1.3 Method

- Every forecast for a date uses only rows dated earlier. Offsets are shrunk as in CLA-175: `sum(hit − ask) / (n + 200)`. Test window Dec 1 – Dec 26; Dec 26 is also shown alone.
- A leg is counted once per market and side. Where a leg sat on several tickets at different depths it is assigned its shallowest depth (the depth-gradient table in §3.3 is the one exception and says so).
- Standard errors are clustered by game date. Gaps between two groups are also given within date (weighted mean of same-date differences) with the count of dates on which the first group did better.
- Folds: F1 to Nov 30, F2 Dec 1–14, F3 Dec 15–25, H Dec 26.

### 1.4 Constraints

`python3` and DuckDB are refused in this runner. All arithmetic is single-line `jq`; programs and check values are in `CLA-212_scripts/README.md`. The Python in §10 **was not executed**. No quote request was sent and no database was opened.

---

## 2. Definitions

| Term | Exact definition |
|---|---|
| Ask | Price of the chosen side when the ticket was placed, in dollars per $1 of payout |
| `legs_in_game` (k) | Number of legs on the same ticket that share the leg's game key (second segment of the market ticker) |
| Solo leg | k = 1 |
| Shallow / deep leg | Shallowest k over all tickets holding the leg is 3 or less / 4 or more |
| First leg | In a game with k ≥ 2, the leg with the highest ask (CLA-177's `rg` = 1) |
| Pick rank | Rank of the leg inside its ticket-game by stored model probability, or by stored edge (probability − ask); 1 is best |
| Class | `PROT_YES` protected series, side YES · `NO_CEIL` player series, side NO · `TAIL` series with TOTAL, SPREAD or WINMARGIN · `YES_PROP` unprotected player YES · `ML` other game-level series |
| Diff | Hit rate minus mean ask, in points |
| Block | A set of legs on one ticket; a block is clean when every leg in it hit; its expected clean rate is the product of its asks |
| `ln ratio` | Natural log of (fill price ÷ product of leg asks) |
| Floor gap | Fill price − product of leg asks, in dollars per contract |

---

## 3. Test 1 — the solo-leg lead: independence, selection, or neither

### 3.1 Reproduction

CLA-175's figures were rebuilt from its table before anything else. All matched: 230 solo legs outside NCAAB at 90.3c hit 94.3% (+4.0, SE 1.9); 283 NCAAB solo tail legs −3.0 (SE 1.8); walk-forward Brier on 3,834 test legs 0.08915 at the ask and 0.08910 with a class offset; protected floors 0.11180 against 0.11115.

### 3.2 It is not about being alone in a game

A leg's outcome cannot depend on which ticket carries it. So the only way a solo leg can out-hit its ask is through which legs get chosen. Three cuts show what was chosen.

**By position in the game** (one row per market, side and position; asks 85–99c):

| Group | Solo | First of several | Added |
|---|---|---|---|
| Five sports: n, ask, hit, diff (SE) | 230, 90.3, 94.3, **+4.0 (1.9)** | 1,306, 91.8, 92.8, +1.0 (0.6) | 3,865, 90.3, 89.9, −0.4 (0.5) |
| NCAAB | 302, 90.6, 87.4, **−3.2 (1.5)** | 127, 91.7, 91.3, −0.3 (1.1) | 96, 88.9, 92.7, +3.8 (2.6) |

**By sport and class** (solo legs only):

| Slice | n | Ask | Hit | Diff (SE) |
|---|---|---|---|---|
| NHL, all solo | 93 | 89.3 | 96.8 | **+7.5 (2.5)** |
| — NHL NO ceilings (54 of 58 are NO 2+ or 3+ points; 53 of those 54 hit) | 58 | 89.3 | 98.3 | +9.0 (2.0) |
| — NHL totals and spreads | 35 | 89.2 | 94.3 | +5.1 (5.0) |
| NBA, all solo | 110 | 90.7 | 91.8 | +1.1 (3.6) |
| — NBA totals and spreads | 28 | 91.8 | 100.0 | +8.2 |
| — NBA NO ceilings | 41 | 89.9 | 85.4 | −4.6 (7.6) |
| — NBA protected floors | 12 | 92.8 | 100.0 | +7.2 |
| — NBA unprotected YES props | 28 | 90.0 | 89.3 | −0.7 (6.6) |
| NFL, all solo | 26 | 92.4 | 96.2 | +3.7 (3.3) |
| NCAAB tail | 283 | 90.6 | 87.6 | −3.0 (1.8) |

NHL solo legs ran +7.7 before Dec 1 (n = 36) and +7.4 after (n = 57). NBA solo legs ran +1.6 and +0.7.

**By ask band** (ticket-leg rows, five sports): solo rows at 85–99c ran +4.9 (SE 1.7, 279 rows). Solo rows below 85c ran −0.4 (SE 2.1, 609 rows), and −5.4 (SE 1.2) in December. The excess is confined to the band where NHL NO points legs sit.

So the "five sports without NCAAB" lead is an NHL result with a small NBA tail-total sample attached, and the NCAAB reversal is the known weakness of NCAAB tail totals (CLA-177: 85.2% at 92.4c), which happen to be placed one per game.

### 3.3 It is the top of a depth gradient

Hit minus ask by the number of legs the ticket took from the leg's game (one row per market, side and depth bucket; n, diff, SE):

| Slice | k = 1 | k = 2–3 | k = 4–6 | k = 7+ |
|---|---|---|---|---|
| NHL | 93, **+7.5 (2.5)** | 275, **+4.0 (0.9)** | 294, −1.1 (1.5) | 428, −0.8 (1.0) |
| — NHL NO points | 54, +8.7 (2.1) | 218, +4.0 (1.0) | 144, +0.3 (3.2) | 193, −0.1 (1.7) |
| NBA | 110, +1.1 (3.6) | 546, +0.2 (1.2) | 1,389, +0.1 (0.6) | 2,151, −0.5 (0.6) |
| NFL | 26, +3.7 (3.3) | 104, −0.5 (4.7) | 142, −5.5 (2.6) | 216, −4.3 (2.6) |
| NCAAB | 302, −3.2 (1.5) | 210, +1.4 (1.6) | — | — |
| Five sports, NO ceilings | 112, +3.7 (3.3) | 491, +2.5 (1.1) | 1,047, +0.6 (0.7) | 1,577, −0.4 (0.6) |
| Five sports, tail | 69, +6.4 (2.0) | 170, +1.6 (1.2) | 95, −3.3 (4.2) | 161, −0.9 (3.0) |
| Five sports, protected floors | 14, +7.4 | 104, −7.2 (3.2) | 249, −3.8 (0.9) | 464, −4.9 (1.3) |
| Five sports, unprotected YES props | 34, −1.4 (4.9) | 201, +1.0 (1.4) | 432, −0.5 (1.6) | 592, +1.1 (1.1) |

An independence effect would show a step at k = 1 and nothing between k = 2 and k = 7. NHL shows a slope instead: legs from games where the ticket took two or three legs also beat their asks, by 4.0 points with a standard error of 0.9.

Shallow against deep, each leg counted once at its shallowest depth:

| Slice | n shallow | n deep | Dates | Shallow diff | Deep diff | Gap (SE) | Within-date gap | Dates shallow better |
|---|---|---|---|---|---|---|---|---|
| NHL | 352 | 495 | 22 | +4.6 | −0.9 | **+5.5 (1.0)** | +5.9 | 10 of 14 |
| — to Nov 30 | 182 | 136 | 11 | +5.6 | +0.6 | +5.0 (2.2) | +10.2 | 5 of 5 |
| — Dec 1–26 | 170 | 359 | 11 | +3.6 | −1.4 | +5.1 (1.3) | +3.8 | 5 of 9 |
| — NHL NO ceilings | 274 | 467 | 16 | +4.8 | −0.6 | +5.4 (1.0) | +6.1 | 10 of 12 |
| — NHL tail | 74 | 25 | 14 | +4.1 | −2.3 | +6.4 (5.7) | +4.4 | 4 of 7 |
| NBA | 631 | 2,952 | 35 | +0.5 | −0.1 | +0.6 (1.1) | +0.1 | 14 of 21 |
| — Dec 1–26 | 468 | 2,149 | 15 | −0.4 | −0.4 | −0.1 (1.4) | +0.4 | 7 of 11 |
| NFL | 125 | 297 | 13 | −0.0 | −2.6 | +2.5 (4.3) | −1.6 | 5 of 7 |
| — to Nov 30 | 108 | 144 | 9 | +3.1 | −3.2 | +6.4 (2.0) | +4.7 | 4 of 5 |
| — Dec 1–26 | 17 | 153 | 4 | −20.1 | −1.9 | −18.2 (17.3) | −20.3 | 1 of 2 |
| Five sports, to Nov 30 | 498 | 1,083 | 24 | +3.3 | −0.0 | +3.4 (0.9) | +3.3 | 11 of 14 |
| Five sports, Dec 1–26 | 657 | 2,661 | 16 | +0.1 | −0.6 | +0.7 (1.6) | +0.9 | 10 of 14 |
| Five sports, 90c and above | 591 | 2,327 | 39 | +0.5 | −0.7 | +1.3 (1.4) | +1.0 | 18 of 24 |

Readings:

1. **Across five sports the gap was 3.4 points through November and 0.7 in December.** It did not survive forward as a general effect.
2. **In NHL the gap was about 5 points in both periods.** The December within-date figure is weaker (+3.8, shallow better on 5 of 9 dates).
3. **NBA, which is 67% of the legs, shows nothing.** NFL flipped sign on 17 December legs.

### 3.4 Is the first pick better because the model ranks well?

CLA-175 guessed that a one-leg-per-game builder takes its best-ranked leg. The stored model probability lets that be checked on tickets through Dec 25. The stored value is a mix of fields (`p_cal`, `cal_use`, `model_p`), and only groups where every leg has one are used (5,109 of 11,903 rows).

| Rank inside the ticket's game | Five sports: n, ask, hit, diff (SE) | NHL: n, diff (SE) |
|---|---|---|
| Solo | 129, 90.4, 96.1, +5.7 (2.2) | 37, +8.5 (3.2) |
| Highest model probability | 777, 91.3, 91.5, +0.2 (1.1) | 169, **+4.4 (0.9)** |
| 2nd–3rd by probability | 1,192, 90.7, 91.3, +0.6 (1.0) | 191, −0.0 (2.0) |
| 4th and lower | 1,654, 90.4, 90.4, 0.0 (0.7) | 105, +2.8 (2.3) |
| Highest model edge | 579, 89.7, 90.8, +1.2 (1.5) | 93, **+7.7 (2.7)** |
| 2nd–3rd by edge | 1,162, 90.1, 90.6, +0.5 (0.8) | 216, +2.2 (1.6) |
| 4th and lower by edge | 1,811, 91.3, 91.1, −0.2 (0.5) | 146, +0.1 (2.1) |

By size of stored edge (one row per leg):

| Edge (model − ask) | NHL: n, diff (SE) | Other four sports: n, diff (SE) |
|---|---|---|
| Negative | 157, +2.4 (2.2) | 2,118, −0.3 (0.7) |
| 0 to 3 points | 181, +1.8 (1.7) | 771, +0.6 (0.5) |
| 3 to 6 points | 80, +5.4 (2.3) | 124, +0.8 (3.3) |
| 6 points and more | 12, +13.3 | 31, −6.9 (8.7) |

In NHL, depth and edge both matter: shallow legs with edge of 3 or more ran +8.3 (SE 2.2, n = 58); shallow with less edge +3.5 (SE 0.9, n = 187); deep with edge +3.3 (SE 5.2, n = 34); deep with less edge +0.4 (SE 2.5, n = 151).

Readings:

1. **Outside NHL the first pick is not better.** The top-ranked leg in a multi-leg game ran +0.2 by probability and +1.2 by edge. CLA-175's explanation does not hold as a general statement.
2. **In NHL the first pick by edge ran +7.7, the same size as the solo figure.** That is what selection by a model with some skill looks like, and it is why "solo" looked special: a solo leg is always a first pick.
3. **This cannot be tested forward yet.** Only 9 NHL legs dated Dec 1 or later carry an edge of 3 points or more, and they ran −10.9 (SE 7.4). The edge result is an October–November result.

### 3.5 Against legs nobody placed

The tracker panel holds every quoted NHL points leg for Dec 3–21, with the last quote before puck drop. NO legs at 85–99c:

| Group | n | Dates | Ask | Mid | Hit | Diff from ask (SE) |
|---|---|---|---|---|---|---|
| Placed, shallow | 90 | 6 | 87.7 | 86.9 | 90.0 | **+2.3 (0.9)** |
| Placed, deep | 89 | 4 | 89.6 | 88.8 | 84.3 | **−5.3 (3.3)** |
| Not placed | 914 | 14 | 90.6 | 88.9 | 88.9 | −1.6 (1.0) |
| Not placed, quote 5c wide or tighter | 890 | 14 | 90.4 | 89.5 | 89.8 | −0.6 (1.2) |

Split by rung:

| Group | NO 2+ points: n, ask, hit, diff (SE) | NO 3+ points: n, ask, hit, diff (SE) |
|---|---|---|
| Placed, shallow | 73, 87.6, 87.7, +0.1 (1.4) | 17, 87.9, 100.0, +12.1 |
| Placed, deep | 76, 89.4, 81.6, −7.8 (4.0) | 13, 90.9, 100.0, +9.1 |
| Not placed | 702, 90.1, 90.6, +0.5 (1.3) | 193, 91.5, 86.5, −5.0 (1.6) |

Readings:

1. **In this window the first picks did not beat the pool.** At the NO 2+ rung, shallow placed legs hit 87.7% at 87.6c; legs nobody placed hit 90.6% at 90.1c. Both are at their ask.
2. **The gap came from the deep picks.** They hit 81.6% at 89.4c. That is four dates (Dec 11 and Dec 21 carry most of the legs), so the standard error is 4.0 and the reading is weak.
3. **All 30 placed NO 3+ points legs hit**, while unplaced ones ran 5 points under ask. That is the one place where selection visibly added something, on 30 legs.
4. **The shallow picks are not the low-shot-quality skaters of the CLA-197 flag.** Of 77 shallow placed legs with a prior-season value, 67 were above its cut. The two leads are separate.

The ask here is the last quote before the game, not the ask at placement, so these rows are not the same measurement as §3.3. They agree on direction for deep legs and disagree on whether shallow legs are special.

### 3.6 Walk-forward calibration

Test rows dated Dec 1 or later. Lower Brier is better.

**Solo flag** (one row per market, side and solo flag, as in CLA-175):

| Segment | n | Hit | Ask | + class | + sport × class | + solo flag by NCAAB split (CLA-175's shadow flag) | + sport × class × solo |
|---|---|---|---|---|---|---|---|
| All legs | 3,834 | 90.0 | 0.08915 | 0.08910 | 0.08917 | 0.08917 | 0.08916 |
| 90c and above | 2,282 | 91.8 | 0.07524 | 0.07518 | 0.07522 | 0.07532 | 0.07519 |
| Solo, five sports | 123 | 93.5 | 0.06454 | 0.06450 | **0.06381** | 0.06378 | 0.06412 |
| Solo, NHL | 57 | 96.5 | 0.04009 | 0.03902 | 0.03790 | 0.03803 | 0.03884 |
| Solo, NBA | 64 | 90.6 | 0.08810 | 0.08899 | 0.08865 | 0.08854 | 0.08840 |
| Solo, NCAAB | 270 | 86.7 | 0.11591 | 0.11628 | 0.11609 | 0.11563 | 0.11581 |
| Same-game, NHL | 484 | 89.9 | 0.08983 | 0.09000 | 0.09038 | 0.08999 | 0.09029 |
| Protected floors | 598 | 87.1 | 0.11180 | 0.11115 | 0.11124 | 0.11210 | 0.11119 |
| NO ceilings | 1,968 | 91.4 | 0.07828 | 0.07826 | 0.07839 | 0.07822 | 0.07837 |
| Tail | 683 | 89.5 | 0.09383 | 0.09394 | 0.09382 | 0.09380 | 0.09387 |

A sport × class offset with no solo flag gives the solo legs the same gain as CLA-175's flag (0.06381 against 0.06378). The flag adds nothing once the sport is known. On all legs every variant is within 0.00005 of the ask.

**Depth** (one row per leg at its shallowest depth):

| Segment | n | Hit | Ask | + sport × class | + sport × depth | + sport × class × depth | + depth only |
|---|---|---|---|---|---|---|---|
| All legs | 3,738 | 89.9 | 0.08990 | 0.08992 | 0.08992 | 0.08989 | 0.09003 |
| 90c and above | 2,220 | 91.7 | 0.07604 | 0.07601 | 0.07613 | 0.07600 | 0.07620 |
| NHL | 529 | 90.4 | 0.08619 | 0.08650 | **0.08581** | 0.08593 | 0.08602 |
| — NHL shallow | 170 | 92.4 | 0.07115 | 0.07057 | 0.06997 | 0.07008 | 0.07053 |
| — NHL deep | 359 | 89.4 | 0.09332 | 0.09405 | 0.09332 | 0.09344 | 0.09335 |
| NBA | 2,617 | 90.3 | 0.08725 | 0.08724 | 0.08733 | 0.08728 | 0.08727 |
| NFL | 170 | 86.5 | 0.11606 | 0.11578 | 0.11655 | 0.11618 | 0.11661 |
| NCAAB | 420 | 88.6 | 0.10081 | 0.10084 | 0.10082 | 0.10084 | 0.10187 |
| Protected floors | 588 | 86.9 | 0.11358 | 0.11298 | 0.11397 | 0.11315 | 0.11383 |
| NO ceilings | 1,940 | 91.3 | 0.07884 | 0.07897 | 0.07875 | 0.07884 | 0.07882 |
| Tail | 628 | 89.3 | 0.09475 | 0.09473 | 0.09468 | 0.09477 | 0.09544 |

The NHL gain from the depth offset is 0.00038 with a date-clustered standard error of 0.00028 (better on 9 of 11 dates). On NHL shallow legs it is 0.00119 (SE 0.00071, 7 of 10 dates); the offset applied there averaged +2.7 points against a realized +3.7. On every other sport the depth offset is worse than the ask.

### 3.7 Dec 26 alone

| Slice | n | Ask | Hit | Diff |
|---|---|---|---|---|
| NHL shallow | 38 | 89.9 | 97.4 (37 of 38) | +7.4 |
| NHL deep | 1 | 87.0 | 100.0 | — |
| NBA shallow | 47 | 89.9 | 85.1 | −4.8 |
| NBA deep | 167 | 91.9 | 89.8 | −2.1 |
| NFL deep | 31 | 90.1 | 77.4 | −12.6 |
| NO ceilings, shallow / deep | 46 / 20 | 89.9 / 89.8 | 89.1 / 90.0 | −0.8 / +0.2 |
| Tail, shallow / deep | 19 / 12 | 89.1 / 91.3 | 94.7 / 83.3 | +5.6 / −8.0 |
| Protected floors, shallow / deep | 13 / 161 | 92.2 / 91.9 | 92.3 / 88.2 | +0.2 / −3.7 |

NHL shallow legs by December date: Dec 3, 48 of 53 (46.1 expected at the asks); Dec 8, 31 of 34 (30.8); Dec 16, 18 of 19 (16.9); Dec 21, 11 of 13 (11.5); Dec 26, 37 of 38 (34.2). Dec 26 has no deep NHL comparison group, so it confirms that shallow NHL legs kept beating their asks and says nothing about the gap.

### 3.8 The same question on Dabble 16-leg slips

Dabble has no ask, so the comparison is hit rate, and hit rate minus the walk-forward engine probability from CLA-111.

| Slice | n solo | n stacked | Solo hit | Stacked hit | Gap (SE) | Gap in hit − engine (SE) | Within-date, dates solo better |
|---|---|---|---|---|---|---|---|
| All unique legs | 120 | 363 | 80.0 | 70.0 | +10.0 (3.9) | +7.3 (3.7) | +5.0, 11 of 20 |
| NBA | 59 | 185 | 83.1 | 67.6 | +15.5 (5.0) | +9.5 (4.6) | +8.9, 11 of 15 |
| NHL | 61 | 178 | 77.0 | 72.5 | +4.6 (6.1) | +5.1 (5.9) | −0.3, 4 of 12 |
| To Nov 30 | 70 | 151 | — | — | — | −1.6 (4.8) | −6.6, 5 of 13 |
| Dec 1 and later | 50 | 212 | — | — | — | +16.7 (4.6) | +22.2, 6 of 7 |

Slip-leg rows (696 on 53 slips): solo 78.8% (engine 67.9%), two or three per game 68.3% (67.0%), four or more 67.4% (60.5%).

This is not a replication. The Kalshi result is NHL and present in both periods. The Dabble result is NBA and present only in December. Two samples that disagree on sport and on period point to noise or to builder changes, not to a property of solo legs. No Dabble rule follows. Slips stay at exactly 16 legs.

### 3.9 Reading of Test 1

- **Independence adds no hit probability.** CLA-175 was right, and the new cuts close its one exception.
- **The exception is an NHL selection result.** NHL legs from games where the ticket took three or fewer legs beat their asks by 4.6 points (352 legs, 22 dates) and deeper NHL legs did not (−0.9, 495 legs). The gap held in December on the ledger.
- **It does not clear a promotion bar.** The walk-forward gain is 1.4 standard errors on NHL and zero overall; the tracker pool for Dec 3–21 shows first picks at their ask; the edge ranking that would explain it has 9 forward legs; and the Dabble sample disagrees on sport.
- **What is safe to say:** going past three legs in one NHL game has not been paid for. Deep NHL legs ran −0.9 on the ledger and −5.3 on the tracker window. That supports a shadow advisory to take the next NHL leg from a different game, which is the same move the standing rule already prescribes at an exposure cap.

---

## 4. Test 2 — bucket tables for the classes the brief names

Five sports (NCAAB shown separately), one row per leg at its shallowest depth; n, ask, hit, diff (SE).

| Class, band | Shallow | Deep |
|---|---|---|
| Protected floors, 85–90c | 27, 87.1, 81.5, −5.7 (4.2) | 183, 87.0, 84.2, −2.8 (0.9) |
| Protected floors, 90–95c | 59, 92.1, 81.4, **−10.7 (2.4)** | 205, 92.0, 85.9, **−6.1 (1.1)** |
| Protected floors, 95–99c | 25, 96.8, 100.0, +3.2 | 94, 96.9, 96.8, −0.1 (1.2) |
| NO ceilings, 85–90c | 322, 87.1, 89.4, +2.3 (1.9) | 752, 87.2, 87.8, +0.6 (1.0) |
| NO ceilings, 90–95c | 205, 91.7, 94.6, +2.9 (1.8) | 1,075, 92.1, 92.2, +0.1 (0.7) |
| NO ceilings, 95–99c | 51, 96.1, 98.0, +2.0 (2.0) | 324, 96.5, 95.7, −0.9 (0.8) |
| Tail, 85–90c | 106, 87.5, 91.5, +4.0 (1.9) | 122, 87.1, 86.9, −0.2 (3.0) |
| Tail, 90–95c | 110, 92.1, 93.6, +1.6 (1.6) | 74, 91.9, 90.5, −1.4 (4.1) |
| Tail, 95–99c | 15, 96.1, 100.0, +3.9 | 7, 95.1, 100.0, +4.9 |

At 90c and above:

| Class | Shallow: n, ask, hit, diff (SE) | Deep |
|---|---|---|
| Protected floors | 84, 93.5, 86.9, −6.6 (3.2) | 299, 93.5, 89.3, −4.2 (0.7) |
| NO ceilings | 256, 92.6, 95.3, +2.7 (1.7) | 1,399, 93.1, 93.0, −0.1 (0.6) |
| Tail | 125, 92.6, 94.4, +1.8 (1.4) | 81, 92.2, 91.4, −0.9 (3.8) |
| Unprotected YES props | 120, 92.5, 91.7, −0.9 (2.0) | 548, 92.9, 92.5, −0.4 (1.0) |
| NCAAB tail (all are shallow by construction) | 419, 90.5, 88.8, −1.7 (1.1) | — |

**Protected floors by band and fold** (the test CLA-175 did not run on its own band preference):

| Band | F3 Dec 15–25: n, ask, hit, diff (SE) | H Dec 26 |
|---|---|---|
| 85–90c | 150, 86.9, 84.0, −2.9 (2.0) | 58, 87.2, 82.8, −4.5 |
| 90–95c | 198, 92.0, 83.8, **−8.2 (0.6)** | 65, 91.9, 87.7, −4.2 |
| 95–99c | 66, 96.7, 98.5, +1.8 (1.5) | 51, 97.1, 96.1, −1.0 |

A rule frozen on Dec 25 ("a protected floor asked at 95c or more is a 95%+ leg; one asked at 90–95c is not a 90% leg") held on Dec 26: 49 of 51 against 57 of 65. That is one forward day. Sibling brief CLA-207 gives a sharper version of the same finding (the shortfall sits where the standard twin is quoted below 90c); the two agree.

**Legs asked at 97c and above, by fold** (placed legs, all classes):

| Fold | n | Dates | Ask | Hit | Diff (SE) |
|---|---|---|---|---|---|
| F1 to Nov 30 | 123 | 15 | 97.3 | 93.5 | −3.8 (1.8) |
| F2 Dec 1–14 | 10 | 1 | 97.0 | 90.0 | −7.0 |
| F3 Dec 15–25 | 136 | 5 | 98.0 | 97.8 | −0.2 (0.9) |
| H Dec 26 | 31 | 1 | 98.2 | 100.0 | +1.8 |
| All | 300 | 22 | 97.7 | 96.0 | −1.7 (1.3) |

CLA-175's pooled −1.7 is mostly an October–November figure. From Dec 15 the placed 97c+ legs went 164 of 167 at a 98.0c mean ask, which is calibrated. The wider quoted pool is a different matter: CLA-207 reports tracked NBA and NHL legs at 98c+ hitting 95.6% at a 98.3c ask (n = 321) and CLA-206 reports 97.6% at a 99.0c ask (n = 783). The advice "do not add a 97c+ leg for payout" stays, on the ground that it adds about 2% of payout for about 2% of survival and nothing more.

---

## 5. Test 3 — which block killed the ticket

CLA-175 defined `killed_by` for its post-mortem schema and did not compute it. Two versions, on the 560 graded tickets with no women's college leg.

### 5.1 By class: YES floors against NO ceilings and tail legs

| Ticket shape | Fold | Tickets | Won | Only a YES leg missed | Only a NO or tail leg missed | Both |
|---|---|---|---|---|---|---|
| Both kinds of leg | F1 | 90 | 2 | 8 | 40 | 40 |
| | F2 | 64 | 0 | 2 | 19 | 43 |
| | F3 | 102 | 0 | 19 | 9 | 74 |
| | H | 28 | 0 | 4 | 9 | 15 |
| | All | 284 | 2 | 33 | 77 | 172 |
| NO and tail legs only | All | 177 | 6 | — | 171 | — |
| YES legs only | All | 99 | 2 | 97 | — | — |

On the 244 mixed tickets with a complete set of asks:

| Block | Expected clean (sum of ask products) | Realized clean |
|---|---|---|
| YES-floor block | 76.7 | 73 |
| NO and tail block | 19.7 | 27 |
| Whole ticket | 5.8 | 2 |

By fold the YES block ran 36 against 28.5 expected, then 19 against 25.8, 9 against 14.6, and 9 against 7.8. The NO and tail block ran 8 against 6.7, 1 against 2.4, 16 against 8.7, and 2 against 2.0. The NO and tail block kills more tickets because it is longer (7,242 legs against 3,515 on the 284 mixed tickets), not because its legs are worse: its legs missed 13.3% of the time against 18.0% for YES legs.

In dollars: those 244 tickets staked $452.28 and paid $11.40. Had each carried only its YES-floor block, priced at full credit, the 73 clean blocks would have paid about $236. That is an approximation (it assumes the product-of-asks price for the shorter ticket) and it is still a loss; it is given to size the survival cost of the longer block, not as a recommendation to drop NO ceilings.

### 5.2 By position: the stacked block against solo add-on legs

This is the version that matches GB-145's practical rule ("stack independent legs on a base"). Tickets holding both stacked legs (k ≥ 2) and solo legs, with complete asks:

| Fold | Tickets | Stacked legs | Solo legs | Stacked block clean (expected) | Solo block clean (expected) | Won (expected) | Lost to solo legs only | Lost to stacked block only | Both |
|---|---|---|---|---|---|---|---|---|---|
| F1 | 70 | 1,960 | 282 | 5 (5.0) | 44 (38.9) | 3 (3.1) | 2 | 41 | 24 |
| F2 | 92 | 2,507 | 756 | 2 (4.8) | 26 (33.8) | 0 (1.3) | 2 | 26 | 64 |
| F3 | 49 | 1,736 | 202 | 1 (2.7) | 25 (28.4) | 0 (1.8) | 1 | 25 | 23 |
| H | 13 | 374 | 25 | 0 (0.7) | 12 (10.7) | 0 (0.5) | 0 | 12 | 1 |
| All | 224 | 6,577 | 1,265 | 8 (13.1) | 107 (111.7) | 3 (6.7) | 5 | 104 | 112 |

Readings:

1. **Solo add-on blocks were calibrated at the ticket level.** 107 clean against 111.7 expected. On the 133 tickets whose solo legs held no NCAAB leg: 82 against 81.7. The +4.0 solo-leg figure does not show up here because blocks include solo legs below 85c, which ran at or under ask (§3.2).
2. **Solo legs alone turned 5 winning stacks into losers**, out of 8 stacks that were clean. In GB-145's own session the figure was 10 of 30 variants (CLA-175 §6). Both say the same thing: an add-on block priced at about 50% survives about half the time.
3. **The stacked block is the larger problem.** It was clean on 8 of 224 tickets against 13.1 expected. No independence or booster rule addresses that.
4. A worked case in dollars: a $5 ticket whose stacked block is priced at 20x pays $100. Adding a solo block with an ask product of 0.50 (the average here) lifts the payout to about $200 at full credit and halves the chance of any payout. Nothing in the record says the solo block survives more often than 0.50.

---

## 6. Test 4 — the price warnings, replayed on real fills

341 tickets are fully priced and fully graded. Ticket price is derived from stake ÷ contracts by inverting the fee formula, as in CLA-175.

| Posted multiple | Fills | Dates | Median `ln ratio` | Median floor gap | CLA-175 rule `ln ratio > 0.15` fires | CLA-175 rule `gap > $0.0012` fires |
|---|---|---|---|---|---|---|
| Under 25x | 59 | 28 | −0.005 | −$0.00074 | 12 | (not applied) |
| 25–100x | 65 | 25 | +0.233 | $0.00401 | (not applied) | (not applied) |
| 100–300x | 65 | 30 | +0.335 | $0.00221 | — | 41 |
| 300x and above | 152 | 35 | +0.741 | $0.00086 | — | 60 |

Walk-forward: thresholds frozen on fills dated before Dec 11, then counted on fills from Dec 11 to Dec 26.

| Zone | Train fills | Frozen 80th / 90th percentile | Test fills | Fires at 80th / 90th | CLA-175 threshold fires |
|---|---|---|---|---|---|
| Under 25x, `ln ratio` | 37 | 0.163 / 0.238 | 22 | 3 / 2 | 3 of 22 (at 0.15) |
| 25–100x, floor gap | 41 | $0.02108 / $0.03242 | 24 | 3 / 3 | — |
| 100–300x, floor gap | 44 | $0.00456 / $0.00808 | 21 | 2 / 0 | **12 of 21** (at $0.0012) |
| 300x and above, floor gap | 93 | $0.00155 / $0.00227 | 59 | 18 / 14 | **25 of 59** (at $0.0012) |

Readings:

1. **CLA-175's short-ticket rule is sound.** Its +0.15 is the 80th percentile of earlier fills and fired on 14% of later ones. The three later fires were `K20` (+0.23), `D16_MIX85_500` (+0.25) and `D26LATE_PROT_250X` (+0.51, placed in play).
2. **Its floor-gap rule is not a warning.** $0.0012 is below the median gap at 100–300x. It fired on 46% of later fills.
3. **A fixed dollar threshold goes stale at 300x and above.** The median gap there rose from $0.00069 before Dec 11 to $0.00102 after, so even the frozen 90th percentile fired on 24%. Use a rolling quantile of the last 60 fills in the zone.
4. **A leg at 99c did not make fills worse.** Tickets holding a leg at 98.5c or more (4, 1, 4 and 8 by zone) had a median `ln ratio` of −0.061, +0.488, +0.119 and +0.586 against −0.001, +0.228, +0.335 and +0.743 for the rest. Lower in three zones of four; the fourth is one ticket. The maker-absence claim of GB-145 remains untested, because the ledger does not store which makers quoted.

---

## 7. Corrections and additions to CLA-175

| CLA-175 statement | Status after this brief |
|---|---|
| §0, §4.4: independent legs outside NCAAB out-hit asks by 4.0; "shadow as `solo_game_leg`" | Figure correct. It is an NHL depth result. Retire the flag; log `legs_in_game` |
| §4.4 point 4: likeliest cause is that a one-per-game builder takes its best-ranked leg | True in NHL (first pick by edge +7.7), not elsewhere (+0.2 to +1.2). Not confirmed against unplaced legs |
| §7.4: 97–99c legs hit 96.0% against 97.7c | Correct as pooled. By fold it is −3.8 before Dec 1 and −0.2 / +1.8 after Dec 15 |
| §8: prefer the 95–99c band for protected floors | Held in both later folds, 65 of 66 and 49 of 51 |
| §9: `floor_gap` warn above $0.0012 at 100x | Fires on 46% of later fills. Replace with rolling zone quantiles |
| §9: `ln ratio` warn above +0.15 under 25x | Confirmed as about the 80th percentile |
| §10.2: `killed_by` core / booster | Computed, in two versions (§5). Booster-only kills by position are rare (5 of 224) because the stack almost never survives |
| §10.4: `solo_game_leg` needs 600 new independent legs outside NCAAB | At December's rate (123 such legs in 26 days) that takes about 127 days. Replaced in §10.4 below |

---

## 8. What this means for each priority area

| Area | Finding | Action |
|---|---|---|
| Protected star floors | Depth and position do not help them (−6.6 shallow, −4.2 deep at 90c+). The band result held forward: 95c+ floors 114 of 117 since Dec 15; 90–95c floors 83.8% and 87.7% | Keep `*PROT` mandatory. Keep the −3 point class offset and the 95c+ preference in shadow. See CLA-207 for the twin-quote rule |
| Right-tail breakouts and NO ceilings | Deep NO ceilings are at ask (93.0% at 93.1c). Shallow ones ran +2.7, all of it NHL | No change. In NHL, shadow advisory against a fourth leg from one game |
| Independent tail-total and spread boosters | No measurable accuracy gain from independence. Solo add-on blocks survived 107 times against 111.7 expected | Do not add boosters for payout when the aim is survival. Print the block's ask product on the receipt |
| Dabble 16-leg slips | Solo-game legs hit more often in December and less often before; NBA only | No rule. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | Short-ticket price check confirmed. Floor-gap threshold was wrong | Rolling zone quantiles, §9 |
| Pre-bet and post-mortem audits | `killed_by` is computable from the ledger today. The stacked block is the usual killer | Add both `killed_by` versions and block ask products to the audit row |

---

## 9. Feature definitions and thresholds

| Feature | Definition | Threshold | Status |
|---|---|---|---|
| `legs_in_game` | Legs on the ticket sharing the leg's game key | — | log (replaces `solo_game_leg`) |
| `depth_bucket` | `k1`, `k2_3`, `k4_6`, `k7p` from `legs_in_game` | — | log |
| `pick_rank_edge` | Rank inside the ticket's game by the builder's edge at placement, 1 = best | — | log; needed for the forward test |
| `nhl_deep_leg` | Sport is NHL and `legs_in_game` ≥ 4 | advisory text: "take the next NHL leg from another game" | **shadow**, print only |
| `block_p_stack`, `block_p_solo` | Product of asks over legs with `legs_in_game` ≥ 2, and over solo legs | print both on the pre-bet receipt | proposal |
| `block_p_yes`, `block_p_no_tail` | Product of asks over YES player legs, and over NO and game-level legs | print | proposal |
| `killed_by_position` | `none`, `solo`, `stack`, `both`, from misses in each block | — | post-mortem |
| `killed_by_class` | `none`, `yes_floor`, `no_tail`, `both` | — | post-mortem |
| `ln_quote_ratio` warning, under 25x | `ln(price ÷ product)` above the 80th percentile of the last 60 fills under 25x; 0.16 until 60 exist | 0.16 | shadow (confirmed) |
| `floor_gap` warning, 100–300x | Gap above the 80th percentile of the last 60 fills in the zone; $0.0046 until 60 exist | $0.0046 | shadow (replaces $0.0012) |
| `floor_gap` warning, 300x and above | Gap above the 90th percentile of the last 60 fills in the zone; $0.0023 until 60 exist | $0.0023 | shadow (replaces $0.0012) |
| `prot_band` | For `*PROT` YES: `lt90`, `90_95`, `95p` by ask | survival estimate uses ask − 6 points at `90_95`, ask at `95p` | shadow |

---

## 10. Implementable output

### 10.1 Prototype (not executed; Python is refused in this runner)

```python
import math
from collections import Counter, defaultdict

def game_key(ticker: str) -> str:
    return ticker.split("-")[1]

def sport_of(series: str) -> str:
    for tag, sp in (("NHL", "nhl"), ("NBA", "nba"), ("NFL", "nfl"),
                    ("NCAAF", "cfb"), ("NCAAMB", "cbb"), ("MLB", "mlb")):
        if tag in series:
            return sp
    return "other"

def depth_bucket(k: int) -> str:
    return "k1" if k == 1 else "k2_3" if k <= 3 else "k4_6" if k <= 6 else "k7p"

def is_yes_floor(series: str, side: str) -> bool:
    game_level = any(s in series for s in
                     ("TOTAL", "SPREAD", "WINMARGIN", "GAME", "1H", "1Q", "1P"))
    return side == "yes" and not game_level

def rolling_quantile(values, q, default, need=60):
    """values: earlier fills in the same posted zone, oldest first."""
    v = sorted(values[-need:])
    return default if len(v) < need else v[int((len(v) - 1) * q)]

def audit_ticket(legs, quote_price, earlier_lr_under25, earlier_gap_by_zone):
    """legs: dicts with ticker, series, side, ask, edge (builder edge at placement).
    earlier_*: values from fills placed BEFORE this ticket only."""
    games = Counter(game_key(l["ticker"]) for l in legs)
    by_game = defaultdict(list)
    for l in legs:
        by_game[game_key(l["ticker"])].append(l)
    rank = {}
    for g, ls in by_game.items():
        for i, l in enumerate(sorted(ls, key=lambda x: -x.get("edge", 0.0))):
            rank[(l["ticker"], l["side"])] = i + 1

    p_stack = p_solo = p_yes = p_no_tail = product = 1.0
    rows, notes = [], []
    for l in legs:
        k = games[game_key(l["ticker"])]
        sp = sport_of(l["series"])
        product *= l["ask"]
        if k == 1:
            p_solo *= l["ask"]
        else:
            p_stack *= l["ask"]
        if is_yes_floor(l["series"], l["side"]):
            p_yes *= l["ask"]
        else:
            p_no_tail *= l["ask"]
        deep_nhl = sp == "nhl" and k >= 4
        rows.append({
            "ticker": l["ticker"], "side": l["side"], "sport": sp,
            "ask": l["ask"], "legs_in_game": k, "depth_bucket": depth_bucket(k),
            "pick_rank_edge": rank[(l["ticker"], l["side"])],
            "nhl_deep_leg": deep_nhl,
        })
        if deep_nhl:
            notes.append("nhl_deep_leg:" + l["ticker"])

    posted = 1.0 / product
    lr = math.log(quote_price / product)
    gap = quote_price - product
    if posted < 25:
        if lr > rolling_quantile(earlier_lr_under25, 0.80, 0.16):
            notes.append("short_ticket_quote_above_product")
    elif 100 <= posted < 300:
        if gap > rolling_quantile(earlier_gap_by_zone["100_300"], 0.80, 0.0046):
            notes.append("floor_gap_high")
    elif posted >= 300:
        if gap > rolling_quantile(earlier_gap_by_zone["300p"], 0.90, 0.0023):
            notes.append("floor_gap_high")
    return {
        "n_legs": len(legs), "n_games": len(games),
        "product_ask": product, "posted_mult": posted,
        "quote_price": quote_price, "ln_quote_ratio": lr, "floor_gap": gap,
        "block_p_stack": p_stack, "block_p_solo": p_solo,
        "block_p_yes": p_yes, "block_p_no_tail": p_no_tail,
        "notes": notes, "legs": rows,
    }

def killed_by(rows_with_outcome):
    """rows: audit rows plus y (1 hit, 0 miss) and yes_floor (bool)."""
    solo_miss = any(r["y"] == 0 and r["legs_in_game"] == 1 for r in rows_with_outcome)
    stack_miss = any(r["y"] == 0 and r["legs_in_game"] >= 2 for r in rows_with_outcome)
    yes_miss = any(r["y"] == 0 and r["yes_floor"] for r in rows_with_outcome)
    nt_miss = any(r["y"] == 0 and not r["yes_floor"] for r in rows_with_outcome)
    pos = "both" if solo_miss and stack_miss else "solo" if solo_miss else "stack" if stack_miss else "none"
    cls = "both" if yes_miss and nt_miss else "yes_floor" if yes_miss else "no_tail" if nt_miss else "none"
    return {"killed_by_position": pos, "killed_by_class": cls}
```

The tags in `sport_of` and `is_yes_floor` were checked against the 53 series present in the placed-leg table (`KXNCAAMB…` is NCAAB; team totals contain `TOTAL`). No MLB series is in that table, so the MLB tag is assumed.

### 10.2 Shadow-output schema, `rfq_mult_audit.v2` (JSON lines, one row per quoted or filled ticket)

Version 2 keeps every field of CLA-175's `rfq_mult_audit.v1` except `solo_game_leg` and `kappa_hat`, and adds:

| Field | Type | Meaning |
|---|---|---|
| `legs[].legs_in_game`, `legs[].depth_bucket` | integer, string | Depth of the leg's game on this ticket |
| `legs[].pick_rank_edge` | integer | Builder's rank of the leg inside its game at placement |
| `legs[].nhl_deep_leg` | boolean | NHL leg from a game with four or more legs on the ticket |
| `block_p_stack`, `block_p_solo` | number | Ask product of stacked legs and of solo legs |
| `block_p_yes`, `block_p_no_tail` | number | Ask product of YES player legs and of all other legs |
| `zone` | string | `under_25`, `25_100`, `100_300`, `300p` by posted multiple |
| `warn_threshold`, `warn_basis_n` | number, integer | The rolling quantile used and how many earlier fills it came from |
| `killed_by_position`, `killed_by_class` | string | Added after settlement |
| `protected_picks`, `all_yes_props_prot` | boolean | Standing-rule checks; both must be true |

A second file, `nhl_depth_pool.v1`, one row per quoted NHL leg per slate whether placed or not: `slate_date, ticker, side, ask, bid, mid, rung, pool_rank_edge` (the builder's rank of the leg among all candidates from that game), `placed` (boolean), `legs_in_game_if_placed`, and after settlement `y`. This is the file the forward test in §10.4 reads. Both writers are read-only sidecars; neither sends a quote request.

### 10.3 Pseudocode

```
before placing a ticket:
    row = audit_ticket(legs, quote, lr_history_before_now, gap_history_before_now)
    write row to rfq_mult_audit.v2
    print block_p_stack, block_p_solo, block_p_yes, block_p_no_tail
    print each note                      # shadow: print only, never block

once per slate, before the first NHL game:
    for each NHL game: rank every quoted candidate leg by builder edge
    write one row per candidate to nhl_depth_pool.v1

after settlement:
    add y to both files; add killed_by_position and killed_by_class
    append the ticket's ln_quote_ratio and floor_gap to its zone history
```

### 10.4 Promotion criteria

| Item | Promote when | Kill when |
|---|---|---|
| `nhl_deep_leg` becomes a pre-bet advisory | From `nhl_depth_pool.v1`, slates dated Dec 27 or later: at least 400 legs ranked 1–3 in their game and 400 ranked 4 or lower, on 15 or more slates; top-three legs hit at least 3 points more against ask than lower-ranked legs, with the date-clustered gap minus two standard errors above 0; and a frozen sport × depth offset beats the ask on NHL legs by 0.0005 Brier or more, better on at least 70% of slates | Gap under 1.5 points after 400 + 400, or opposite signs in two consecutive 10-slate blocks |
| Any probability offset from depth | Not before the row above passes, and then only for NHL | Current state: all-leg Brier 0.08992 against 0.08990 at the ask |
| `solo_game_leg` (CLA-175) | Retired. Its bar needed about 127 days of placed legs and the effect it chased is the row above | — |
| Protected-floor band rule (ask − 6 points at 90–95c for survival estimates) | 300 new `*PROT` YES legs at 90–95c on 10 or more slates still hitting 3 or more points under ask, and 150 new legs at 95c+ within 1.5 points of ask | 90–95c legs within 1.5 points of ask on 300 new legs |
| Short-ticket price warning | As CLA-175 §10.4 (60 fills under 25x on 10 dates, product error at or below 0.08) | As CLA-175 |
| Rolling floor-gap warning | Fire rate between 10% and 30% on 60 new fills in each of the two zones | Fire rate above 40% in either zone |
| `killed_by` fields | No bar; they are bookkeeping | — |

How large the NHL test has to be. With 400 legs a side at about 90%, the standard error of the gap is about 2.1 points if legs were independent and about 2.6 with the date clustering seen here. The measured gap of 5.5 would clear two standard errors; a true gap of 3 would not, and the row would stay in shadow. The criterion can fail: under calibrated legs it passes about 1 time in 40. At the December placing rate (170 shallow NHL legs in 26 days) placed legs alone would need about 61 days for 400. The pool file gets there in about 15 NHL slates, because the tracker quoted about 78 NHL NO points legs at 85–99c per slate in Dec 3–21.

---

## 11. Standing-rule check

- Six core sports only. Tickets with a women's college basketball leg are excluded from §5 and §6; no soccer, tennis or UFC leg is used. MLB has no placed legs in the test window, so nothing here is evidence for MLB. NCAAF has 47 legs.
- Protected Picks stays on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Nothing here argues otherwise, and the schema checks both. CLA-207 notes that "Protected Picks" has two meanings in the files; no recommendation here depends on which is meant.
- Dabble slips stay at exactly 16 legs. §3.8 gives no reason to change how a slip is spread across games.
- At an exposure cap, switch to a different player. The NHL advisory is the same move applied to games: take the next leg from another game, do not go deeper or tighter in the same one.
- Hit probability and calibration are placed ahead of quote value. The price work in §6 is confined to warnings.
- Stakes are in dollars.
- Research only: no database opened, no production file edited, no quote request, no order, no commit, no push. Files written: this report and `CLA-212_scripts/`.

---

## 12. Limits and what was not verified

1. **No new slate.** Everything here re-cuts history that CLA-175 already saw, plus three side samples. The depth split was chosen after looking at the solo result, so the NHL figures are post hoc. Only the December rows and Dec 26 are forward in time relative to the October–November pattern.
2. **Placed legs are a selected sample.** §3.5 is the only comparison against unplaced legs, it covers Dec 3–21 and NHL points only, and its ask is the last pre-game quote, not the ask at placement.
3. **Deep NHL legs in the tracker window come from four dates.** The −5.3 has a standard error of 3.3.
4. **The stored model probability is a mix of three fields** and is missing on 32% of five-sport rows. The edge ranking in §3.4 is therefore approximate, and it has almost no December NHL rows.
5. **The shallow cut at three legs was not tuned**, but it was read off the bucket table in §3.3, which is the same data.
6. **Block tables in §5 use every ask**, including legs below 85c; the leg tables in §3 and §4 use 85–99c only. The two are not directly comparable, and §5.2 says where they differ.
7. **The counterfactual payout in §5.1 assumes product-of-asks pricing** for the shorter ticket. CLA-175 showed that holds under 25x and fails above.
8. **Ticket price is derived from stake ÷ contracts**, as in CLA-175, with rounding error under 1%.
9. **Dabble legs have no price**; the engine probability stands in for one. 53 slips on 27 dates share many legs, which is why unique legs are used for the errors.
10. **Maker identity and in-play status were not tested.** The ledger stores neither.
11. Sibling follow-through briefs CLA-205 to CLA-208 ran in parallel. I read the CLA-206 note and the CLA-207 summary to check for contradictions and found none; I did not re-derive their numbers.

---

## 13. Files

| Path | Content |
|---|---|
| `research/claude_architect/reports/cla-212_walk_forward_validation_follow_through_on_report_cla_175_wal.md` | This report |
| `research/claude_architect/reports/CLA-212_scripts/legs_depth.jsonl` | 5,356 placed legs at 85–99c, one row per market and side, with shallowest and deepest `legs_in_game`, ticket count, class, ask, outcome |
| `research/claude_architect/reports/CLA-212_scripts/README.md` | The `jq` programs behind every table, with check values |
