# CLA-959 — Walk-forward validation, pass 4: D. Picks-site features (betting-command-center.apps.grok.bot)

Claude Architect, Worker 7 · written 2026-12-30, 7:11–7:45 AM PT · research, spec and prototype only

I opened no SQLite database, edited no production code, sent no order or RFQ, committed nothing, and read no result for any game on or after December 27. Every outcome below comes from extracts that end on December 26. Python was refused in this runner, so every number comes from single-line inline `jq` programs; the Python file beside this report has never been executed.

Roles: **Devon** built the two repaired versions of the traffic light (sections 4 and 5). **Maya** tried to break each result (section 7). **Sora**'s exploration note is section 11.

---

## 0. Bottom line

Section D of `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 38–43) lists five display ideas from public picks sites: a pick card with edge and grade, a fair and worst-acceptable price, an L5/L10/L20 hit-rate "traffic light", a one-tap deep link, and a selectable devig mode. Six earlier briefs (CLA-193, 283, 381, 472, 564, 657) and one follow-through (CLA-685) rejected all five as ways to pick, gate, veto or price legs, and kept them as display and audit fields.

Those briefs left two fair objections open. This pass tests both, adds the one unseen day (December 26), and adds a second NBA season.

1. *"The light failed only because it was raw. Calibrate it and it will work."* Tested in section 4 with a light-to-probability map trained on the whole 2025-26 NBA season.
2. *"The light should be measured against the price. Show whether a player has been beating his price, not whether he has been hitting."* Tested in section 5 as a new feature, the price-relative light.

**Verdict: reject, for the fourth time, and reject both repaired versions. No picks-site feature should select, rank, gate, veto or price a leg. Nothing is promoted. One small NCAAB lead goes to shadow with a sealed test.**

| # | New test in this pass | Sample | Result | Verdict |
|---|---|---|---|---|
| A | Colour rule on the unseen day, Dec 26 (tracked NBA legs at mid 90c+) | 223 legs | Green hit 79 of 88 (89.8%) against a 93.8c mid. Red hit 37 of 38 (97.4%) against 92.5c. The order reversed | Colour ordering **not confirmed** |
| A | S1 ranking lead from CLA-193 (rank the 16 picks by light instead of mid) | 18 slates, 219 picks | Light ranking: 214 hits. Mid ranking: 209 to 212 hits depending only on how ties are broken. Dec 26: 14 of 16 both ways | Lead is **about the size of the control's own tie-break noise**, and absent on the unseen day |
| B | Light calibrated on the 2025-26 season, applied to quoted 2026-27 legs | 287,276 training legs; 6,475 quoted test legs | The map is calibrated on unquoted rungs (98.7% predicted, 98.9% realized). On quoted legs it claims 98.3% where 91.5% hit. Brier 0.1237 against 0.1197 for the mid | **Reject** |
| C | Price-relative light: does a player's record against his price carry forward? | 5,567 NBA and 2,020 NHL player-stat games | First-half to second-half correlation of a player's price residual: +0.002 (451 NBA units), +0.093 (38 NHL units) | **No persistence** |
| C | Price-relative light as a walk-forward offset on the mid | 7 classes, 2 to 7 test dates each | Out-of-sample change in Brier at 90c+: worse than the mid in 5 of 7 classes; none better by two standard errors | **Reject** |
| C | Price-relative light on placed protected floors | 346 legs Dec 21–25; 171 legs Dec 26 | Dec 21–25: "beating the price" floors hit 79.6%, "trailing the price" floors 91.0%. Dec 26: 85.7% against 79.3%. The order flipped | **Reject** |
| D | Does a ticket full of green legs get a worse (or better) combo price? | 32 tickets | Raw correlation +0.46 is one date against four others. Inside the one large date it is +0.18 on 21 tickets | **No evidence** |

What this means for the brief's six priorities:

- **Protected star floors.** Neither repaired light sorts them. The only cut that holds is still price: 13 of 13 at 96c or more on Dec 21–25. `*PROT` stays mandatory on every YES player prop and Protected Picks stays on.
- **Right-tail breakouts (NO ceilings).** The fitted sign of the price-relative light is reversal, not continuation (players who have been beating their price are slightly safer NO ceilings), but it does not improve the mid out of sample (+0.45 ×10⁻⁴ Brier, SE 0.86).
- **Tail-total and spread boosters.** The team version is null on NCAAB totals. On NCAAB moneyline and spread legs it is the one lead (section 5.4), on three test dates.
- **Dabble 16-leg accuracy.** Ranking 16 picks by any light variant moved hits by between −1 and +5 legs out of 145 to 219. Reshuffling ties in the mid-ranked control moves it by 3 on its own, and on the one unseen slate every key scored 14 of 16.
- **Combo multiplier efficiency.** No sign that makers price the light.
- **Pre-bet and post-mortem auditing.** This is where the fields belong. Section 8 gives the caption table that makes the light honest: "20 of 20" should read "about 92%", not 100%.

---

## 1. What was already settled, and what is new

| Brief | Scope | Result carried forward |
|---|---|---|
| CLA-193 | Walk-forward, NBA, NCAAB totals, placed NHL, Dabble | All five features rejected. Light worse than mid in 17 of 18 walk-forward rows. One ranking lead (S1) to shadow |
| CLA-283 | Prototype card | Card built as display; `*PROT` haircut on the protected quote only |
| CLA-564 | Six sports | Verdict transfers. NHL light runs backwards. `*PROT` twins exist in NBA and NFL only |
| CLA-657, CLA-685 | Live and sharp integration | Fresh mid is the leg probability. Process gates (re-quote, stale label, in-play block) carry the value |
| CLA-950 | Current gaps, pass 4 | Plain tight mid beats min(model, mid) in NCAAB. The card's `leg_p` should be the tight mid |

New in this pass:

- **Dec 26 on the tracked universe.** CLA-193 scored Dec 26 on placed legs only (its section 11).
- **A second season.** 2025-26 NBA box lines (`CLA-927_scripts/pg927.jsonl`) train a calibrated light before any 2026-27 leg is scored.
- **A new feature**, the price-relative light, built from the tracker universe alone, so it covers NBA props, NHL props, NCAAB moneylines, spreads and totals without a box-score join.
- **A second placed day for protected floors** (Dec 26, 171 unique `*PROT` legs).
- **A tie-break control** for the 16-pick ranking test.
- **Ticket price efficiency** against light composition.

---

## 2. Data, definitions, method and limits

**Terms.** A *leg* is one contract and side. *Mid* is (ask + bid) / 2 at the last tracked quote before the game. A *tight quote* has ask minus bid of 5c or less; all tracked-universe tests use tight quotes only. *Gap* is realized hit rate minus the mid, in percentage points (pp). *Brier* is the mean squared error of a probability; lower is better. Standard errors (SE) are clustered by slate date unless stated.

**Colour rule** (frozen in CLA-193, unchanged): green = L5 5 of 5, L10 10 of 10 and L20 rate 95% or more; red = L10 8 of 10 or fewer, or L5 3 of 5 or fewer; yellow otherwise.

**Price-relative light (new).** For a unit (a player and stat series, or a team) and a game:

- `E` = mean over the unit's unique tight-quote tickers in that game of sign × (result − mid), where sign is +1 for a YES leg and −1 for a NO leg. `E` is positive when the player did more than his prices implied.
- `P` = (sum of `E` over the unit's earlier games) / (number of earlier games + 5). The 5 is a shrinkage constant fixed before any outcome was tabulated. A unit needs at least 3 earlier games.
- `x` = leg sign × `P`. Positive `x` means history says this side of this player has been beating its price.
- Buckets, cuts fixed in advance: **PG** (price-green) `x` ≥ +0.03; **PR** (price-red) `x` ≤ −0.03; **PN** between; **NH** fewer than 3 earlier games.

For NCAAB totals the unit is each of the two teams and `x` uses the mean of the two teams' `P` (or the one available).

**Panels.**

| Panel | Rows | Dates | Source |
|---|---:|---|---|
| Tracker universe, tight and graded, with a unit | 23,319 legs (NBA NO 9,385; NBA YES 5,168; NHL NO 2,298; NHL YES 48; NCAAB spread NO 4,994; spread YES 998; moneyline 428) | Dec 3–26, 22 dates | `CLA-781_scripts/g781.jsonl` → `CLA-959_scripts/prl959.jsonl` |
| Unit-game residuals | 5,567 NBA (1,058 player-stat units); 2,020 NHL (417); 1,278 NCAAB team-games (359 teams) | same | `ge959.jsonl` |
| NCAAB total legs with both teams identified | 6,707 legs, 691 games | Dec 3–23, 19 dates | `tot959.jsonl` |
| Tracked NBA legs with L5/L10/L20 | 14,186 | Dec 3–26, 18 slates | `CLA-657_scripts/j657a.jsonl` |
| Placed `*PROT` YES legs | 346 unique (Dec 21, 22, 25); 171 unique (Dec 26) | | `CLA-657_scripts/j657b.jsonl`; `CLA-790_scripts/f26c.jsonl` |
| December tickets | 263; 32 usable | Dec 3–16 | `CLA-685_scripts/tickets.jsonl`, `pl685.jsonl` |
| NBA player-games, two seasons | 34,281 (26,673 and 7,608) | 2025-26 (Oct 21–Apr 12) and 2026-27 (Oct 20–Dec 25) | `CLA-927_scripts/pg927.jsonl` |

**Walk-forward design.** All history features use games strictly before the leg's game. The offset test fits lgt(p) = lgt(mid) + a + b·x on every earlier date (legs at mid 0.80 to 0.995), then scores the next date. A fold is used only when its training set holds more than 300 legs with a non-zero `x`. Each fold is also scored with the intercept alone, so the light's own contribution is "fitted minus intercept-only". The calibrated light is trained on 2025-26 and scored on 2026-27.

**Limits.**

- Core six sports only. Priced, settled legs on disk cover NBA, NHL and NCAAB. NFL, NCAAF and MLB have no tracked leg panel in this window; CLA-564 covers what can be said for them.
- The tracked window is 22 dates. Price-relative history needs three earlier games, so its test dates start Dec 16–22, giving 2 to 7 folds per class.
- NCAAB teams play too few tracked games for a persistence estimate (3 to 4 teams qualify).
- No Dabble leg file is left on disk (the CLA-055 and CLA-088 extracts are gone), so the Dabble reading here is the 16-pick replay on Kalshi quotes plus the earlier briefs' Dabble tables.
- The tracker has no quote path for `*PROT` tickers. Protected floors are scored at their fill ask, with the player's history taken from the standard twin series.

---

## 3. Test A: the unseen day and the ranking lead

### 3.1 Colour rule on December 26

Tracked NBA legs, tight quote, mid 90c or more.

| Side | Light | Dec 3–25: legs / hit / mid | Dec 26: legs / hit / mid |
|---|---|---|---|
| NO ceiling | green | 932 / 95.1% / 94.1 | 66 / 90.9% / 94.1 |
| NO ceiling | yellow | 1,035 / 93.4% / 93.1 | 70 / 95.7% / 93.1 |
| NO ceiling | red | 353 / 91.8% / 92.5 | 26 / 100% / 92.7 |
| YES floor | green | 289 / 93.1% / 93.0 | 22 / 86.4% / 93.0 |
| YES floor | yellow | 352 / 92.3% / 92.4 | 27 / 96.3% / 92.0 |
| YES floor | red | 123 / 91.9% / 91.7 | 12 / 91.7% / 92.1 |

The Dec 3–25 column reproduces CLA-193's table to within 0.1 point (its panel had 925 green NO legs; this copy has 932).

Dec 26, both sides: green 79 of 88 (89.8%, mid 93.8c, gap −4.1); yellow 93 of 97 (95.9%, mid 92.8c, gap +3.1); red 37 of 38 (97.4%, mid 92.5c, gap +4.9). Green was the worst colour and red the best. One slate cannot establish a reversal (an unclustered SE on 88 legs is 2.6 points), but it is the first unseen day and it gives the green-over-red ordering no support.

### 3.2 The S1 ranking lead and its control

CLA-193's one positive lead was S1: among legs that qualify on price, rank the slate's 16 picks by (L20 rate, L10 rate, L5 rate, mid) instead of by mid. It reported 3 fewer misses in 203 picks (t = 1.4). Replay here: up to 16 picks per slate, one per player, at most three per game, tight quotes.

| Ranking key | Picks | Hits | Perfect slates |
|---|---:|---:|---:|
| Mid, ties by higher ask | 219 | 209 | 10 |
| Mid, ties by lower ask | 219 | 209 | 10 |
| Mid, ties by ticker | 219 | 209 | 10 |
| Mid, ties by ticker reversed | 219 | 210 | 11 |
| Mid, ties by quote time | 219 | 210 | 10 |
| Mid, ties by model probability | 219 | 211 | 11 |
| Mid, ties by player name reversed | 219 | 211 | 11 |
| Mid, ties by player name | 219 | 212 | 12 |
| **S1 light key** (legs with under 10 prior games ranked last, as CLA-193 specified) | 219 | 214 | 15 |
| Green first, then mid | 219 | 213 | 14 |

| Period | Slates | Picks | Mid (ask tie-break) | S1 | Green first |
|---|---:|---:|---:|---:|---:|
| Dec 3–16 | 11 | 122 | 117 | 121 | 120 |
| Dec 17–25 | 6 | 81 | 78 | 79 | 79 |
| Dec 26 (unseen) | 1 | 16 | 14 | 14 | 14 |

The first 17 slates reproduce CLA-193's S1 count exactly (200 of 203). Its control does not reproduce: CLA-193 reported 197 hits for the mid ranking, and this replay gives 195 to 198 depending on tie order. Many legs share the same mid at 97c, so the mid-ranked control is not one number. Eight arbitrary tie-breaks move it between 209 and 212 hits over 18 slates. S1's 214 is 2 to 5 legs above that band, all of it from Dec 3–16 (121 against 117) and none from the unseen day. The lead stays where CLA-193 put it, in shadow, with a stricter test (section 9): it must beat a randomized tie-break control, not one sort order.

(A first run of the S1 key that let legs with fewer than 10 prior games compete on their short-window rate gave 213 hits. The table shows the corrected run.)

---

## 4. Test B: a calibrated light from a second season

**Build.** For every NBA player-game in `pg927.jsonl` with 20 or more earlier games played that season, and every rung on a fixed ladder (points 5 to 40 by 5, rebounds 2 to 14 by 2, assists 2 to 12 by 2), count L10 and L20 hits for each side. Keep sides whose L20 is 15 of 20 or better. This gives 287,276 leg-cells for 2025-26 and 5,706 for 2026-27 to Dec 25 (the table's last game date; I checked that it holds no game on or after the Dec 27 seal). The 2026-27 count is small because few players reach 20 games played before December. All-Star game ids are excluded.

### 4.1 On the full ladder the light is nearly calibrated and it transfers across seasons

| L20 count | 2025-26 NO: cells / hit | 2025-26 YES: cells / hit | 2026-27 NO: cells / hit | 2026-27 YES: cells / hit |
|---|---|---|---|---|
| 15 of 20 | 9,064 / 73.8% | 6,124 / 72.7% | 168 / 75.0% | 144 / 75.7% |
| 16 | 10,674 / 78.7% | 6,352 / 77.1% | 224 / 77.7% | 158 / 81.0% |
| 17 | 13,167 / 83.6% | 6,282 / 81.6% | 265 / 84.9% | 125 / 81.6% |
| 18 | 17,492 / 88.4% | 7,280 / 86.8% | 344 / 89.2% | 203 / 89.7% |
| 19 | 30,634 / 93.9% | 8,589 / 91.9% | 643 / 93.8% | 226 / 92.5% |
| 20 | 160,361 / 98.9% | 11,257 / 96.2% | 2,911 / 99.0% | 295 / 96.9% |

A map from (side, stat, L10 count, L20 count) to hit rate, fit on 2025-26 and applied to the 5,706 cells of 2026-27, is calibrated in every band: 77.6% predicted against 77.0% realized (427 cells); 82.7 against 84.5 (374); 87.5 against 90.0 (562); 93.4 against 93.2 (946); 98.7 against 98.9 (3,154). Its Brier is 0.05557 against 0.05564 for the raw L20 rate and 0.05698 for the raw L10 rate. So on unselected rungs a 20-game light is a fair probability, and calibrating it gains almost nothing.

### 4.2 On quoted legs the same map fails

The map applied to tracked 2026-27 Kalshi legs (points, rebounds, assists; tight quote; full L20; side L20 of 15 or more):

| Set | Legs | Hit | Mid | Season map | Raw L20 | Brier mid | Brier map | Brier raw |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 6,475 | 85.4% | 84.6% | 85.8% | 87.8% | 0.1197 | 0.1237 | 0.1242 |
| Mid 90c+ | 1,997 | 93.9% | 93.3% | 91.4% | 93.3% | 0.0572 | 0.0609 | 0.0601 |
| L20 = 20 of 20 | 725 | 91.9% | 92.0% | 97.9% | 100% | 0.0711 | 0.0788 | 0.0814 |
| 20 of 20, YES floors | 217 | 91.2% | 90.5% | 95.7% | 100% | 0.0780 | 0.0825 | 0.0876 |
| 20 of 20, NO ceilings | 508 | 92.1% | 92.6% | 98.9% | 100% | 0.0682 | 0.0772 | 0.0787 |

By the map's own prediction band:

| Map says | Legs | Hit | Mid |
|---|---:|---:|---:|
| 95% or more (mean 98.3%) | 645 | 91.5% | 91.8% |
| 90–95% (mean 93.2%) | 1,451 | 89.2% | 89.5% |
| 85–90% (mean 87.4%) | 1,553 | 87.7% | 85.8% |
| 80–85% (mean 82.6%) | 1,131 | 83.8% | 82.3% |
| 75–80% (mean 77.4%) | 1,121 | 80.9% | 78.8% |

Where the map says 98.3%, quoted legs hit 91.5%, and the mid said 91.8%. The map is wrong in the other direction too: on legs the market prices at 90c or more it says 91.4% and they hit 93.9%.

**Why.** A two-sided tight quote exists only on rungs where the outcome is in doubt. A 20-for-20 leg that Kalshi still quotes at 92c is a leg where something has changed (role, minutes, opponent, a rung just inside the player's range). The light is calibrated on the average rung and the book quotes the exceptions. No recalibration on box-score history can fix that, because the selection is made by the price.

### 4.3 A caption table built on quoted legs

The honest caption for a light is what that count has meant on quoted legs. All stats including threes, tight quote, full L20:

| L20 count | NO legs / hit / mid | YES legs / hit / mid |
|---|---|---|
| 15 of 20 | 663 / 78.6% / 76.1 | 396 / 73.0% / 77.0 |
| 16 | 908 / 81.3% / 80.0 | 458 / 79.0% / 79.3 |
| 17 | 1,156 / 84.6% / 83.7 | 569 / 84.4% / 82.0 |
| 18 | 1,155 / 87.3% / 86.7 | 732 / 88.5% / 85.5 |
| 19 | 1,230 / 89.9% / 90.3 | 527 / 87.1% / 87.8 |
| 20 | 681 / 93.4% / 92.5 | 261 / 91.6% / 90.4 |

Walk-forward check: the table fit on Dec 3–16 and applied to Dec 17–26 (4,615 legs) gives Brier 0.1264 against 0.1214 for the mid and 0.1279 for the raw rate. The 20-of-20 row ran +3.1 points over the mid in the first half (425 legs, 94.8% against 91.7c) and −0.7 in the second (517 legs, 91.3% against 92.0c). The caption is a description, not a probability.

**Verdict on B: reject** a calibrated light as a probability, gate or rank key. Use the quoted-leg caption table for display (section 8).

---

## 5. Test C: the price-relative light

### 5.1 Does beating the price persist?

If a player's record against his price does not carry from one stretch of games to the next, no light built from his own history can add to the mid, whatever its window or colour rule. For each unit I took its mean game residual `E` in two disjoint sets of dates and correlated the two means across units (units need 3 or more games in each set).

| Group | Unit-games | SD of `E` | Split | Units | Correlation |
|---|---:|---:|---|---:|---:|
| NBA props (player × stat) | 5,567 | 0.282 | First 11 dates vs last 11 | 451 | +0.002 |
| NBA props | | | Odd vs even dates | 176 | +0.108 |
| NHL props | 2,020 | 0.350 | First vs last | 38 | +0.093 |
| NHL props | | | Odd vs even dates | 64 | +0.019 |
| NCAAB teams | 1,278 | 0.243 | either | 3–4 | not estimable |

Under no persistence the correlation has an SE of about 0.05 for 451 units and 0.08 for 176, so all four are inside two SEs of zero. The odd/even split has fewer units because NBA teams often play every second day, which puts most of a team's games on one parity.

Read as a variance share: at +0.002 the lasting player-level part of the residual is about half a point of hit rate; at the upper 95% bound (about +0.10) it is about 4 points averaged over all rungs. The point estimate says there is nothing to find. The bound is loose enough that the direct tests below are still needed.

### 5.2 Bucket table at 90c+ by leg class

Tracker universe, tight quote, mid 90c or more.

| Class | Bucket | Legs | Hit | Mid | Gap (SE) | Dates |
|---|---|---:|---:|---:|---:|---:|
| NBA NO ceiling | PG | 410 | 93.7% | 93.3 | +0.4 (1.4) | 10 |
| NBA NO ceiling | PN | 519 | 94.4% | 93.3 | +1.1 (1.0) | 10 |
| NBA NO ceiling | PR | 399 | 96.0% | 93.6 | +2.4 (0.8) | 10 |
| NBA NO ceiling | NH | 1,383 | 93.1% | 93.4 | −0.4 (0.5) | 18 |
| NBA YES floor | PG | 166 | 92.8% | 92.3 | +0.4 (1.2) | 10 |
| NBA YES floor | PN | 214 | 93.5% | 92.5 | +0.9 (1.1) | 10 |
| NBA YES floor | PR | 151 | 89.4% | 92.4 | −3.0 (2.2) | 10 |
| NBA YES floor | NH | 383 | 92.4% | 92.5 | −0.1 (1.2) | 18 |
| NHL NO ceiling | PG | 104 | 95.2% | 92.1 | +3.1 (1.8) | 9 |
| NHL NO ceiling | PN | 48 | 97.9% | 92.6 | +5.3 (1.9) | 8 |
| NHL NO ceiling | PR | 69 | 97.1% | 92.5 | +4.6 (1.3) | 9 |
| NHL NO ceiling | NH | 315 | 91.1% | 92.2 | −1.1 (1.7) | 14 |
| NCAAB spread NO | PG | 210 | 97.1% | 95.6 | +1.5 (1.8) | 10 |
| NCAAB spread NO | PN | 270 | 95.9% | 95.5 | +0.5 (1.0) | 10 |
| NCAAB spread NO | PR | 205 | 94.1% | 95.5 | −1.4 (1.4) | 11 |
| NCAAB spread NO | NH | 2,034 | 95.3% | 95.1 | +0.2 (0.5) | 19 |
| NCAAB spread YES | PG | 43 | 100% | 95.7 | +4.3 | 5 |
| NCAAB spread YES | PN | 46 | 91.3% | 95.1 | −3.8 (5.3) | 7 |
| NCAAB spread YES | PR | 27 | 88.9% | 94.7 | −5.8 (3.9) | 5 |
| NCAAB spread YES | NH | 247 | 98.8% | 95.0 | +3.8 (0.9) | 19 |
| NCAAB total NO (tail under) | PG | 95 | 96.8% | 93.0 | +3.8 (3.6) | 8 |
| NCAAB total NO | PN | 121 | 90.9% | 92.7 | −1.8 (3.0) | 11 |
| NCAAB total NO | PR | 103 | 92.2% | 92.6 | −0.4 (3.7) | 10 |
| NCAAB total NO | NH | 773 | 93.3% | 93.3 | −0.1 (1.0) | 16 |
| NCAAB total YES (tail over) | PG | 118 | 93.2% | 93.0 | +0.2 (2.7) | 10 |
| NCAAB total YES | PN | 158 | 92.4% | 92.8 | −0.4 (2.6) | 10 |
| NCAAB total YES | PR | 106 | 93.4% | 92.9 | +0.5 (2.7) | 10 |
| NCAAB total YES | NH | 818 | 92.3% | 92.8 | −0.5 (1.4) | 17 |

NCAAB moneyline cells hold 8 to 21 legs with history and are omitted. NHL YES floors have no legs at 90c+.

What a working light needs is PG above PR. The contrasts (PG gap minus PR gap; SE is the root sum of squares, which ignores shared dates):

| Class | PG − PR | Approx. SE |
|---|---:|---:|
| NBA NO ceiling | −2.0 | 1.6 |
| NBA YES floor | +3.4 | 2.5 |
| NHL NO ceiling | −1.5 | 2.2 |
| NCAAB spread NO | +2.9 | 2.3 |
| NCAAB spread YES | +10.1 | 3.9 (43 and 27 legs) |
| NCAAB total NO | +4.2 | 5.2 |
| NCAAB total YES | −0.3 | 3.8 |

Four positive, three negative, and the only one past two SEs rests on 70 legs. Two cells stand out on their own (NBA NO price-red +2.4, SE 0.8; all three NHL history buckets +3 to +5). The NHL cells are a class-level offset on late-December dates, shared by all three buckets, so they are not a light effect. The NBA cell is tested next.

### 5.3 Walk-forward offset test

Change in Brier against the mid, ×10⁻⁴; negative is better. "Light only" is fitted minus intercept-only on the same folds.

| Class | Folds (first test date) | Fitted b: mean (range) | Band | Test legs | Fitted (SE) | Intercept only (SE) | **Light only (SE)** |
|---|---|---|---|---:|---:|---:|---:|
| NBA NO ceiling | 7 (Dec 17) | −1.77 (−2.89 to −0.48) | 85c+ | 2,143 | +1.07 (0.82) | +0.52 (0.36) | **+0.55 (1.05)** |
| | | | 90c+ | 1,270 | +0.95 (0.90) | +0.50 (0.30) | **+0.45 (0.86)** |
| NBA YES floor | 7 (Dec 17) | −1.81 (−3.30 to −0.37) | 85c+ | 977 | −0.97 (0.92) | +0.35 (0.84) | **−1.32 (1.32)** |
| | | | 90c+ | 478 | +1.84 (2.10) | +0.20 (0.72) | **+1.65 (1.51)** |
| NHL NO ceiling | 5 (Dec 16) | +1.12 (0.77 to 1.65) | 85c+ | 319 | +0.16 (9.37) | −3.74 (6.52) | **+3.90 (3.34)** |
| | | | 90c+ | 162 | −9.84 (2.22) | −11.42 (1.39) | **+1.58 (0.88)** |
| NCAAB moneyline + spread (team) | 3 (Dec 21) | +4.27 (3.14 to 5.50) | 85c+ | 841 | +1.32 (2.73) | −0.18 (0.17) | **+1.50 (2.85)** |
| | | | 90c+ | 719 | −2.46 (1.23) | −0.12 (0.18) | **−2.34 (1.41)** |
| NCAAB totals, both sides | 5 (Dec 18) | +5.27 (3.28 to 9.81) | 85c+ | 999 | +6.44 (8.79) | +1.11 (0.99) | **+5.32 (8.67)** |
| | | | 90c+ | 614 | +3.00 (2.54) | +0.60 (0.67) | **+2.41 (2.43)** |
| NCAAB total NO | 2 (Dec 22) | +6.57 | 90c+ | 158 | −2.92 (2.23) | −0.87 (0.59) | **−2.06 (2.81)** |
| NCAAB total YES | 3 (Dec 21) | +0.16 (−1.91 to 2.30) | 90c+ | 232 | +3.10 (2.90) | +1.33 (1.32) | **+1.76 (1.71)** |

At 90c+ the light makes the mid worse in five of seven classes and is never better by two SEs. Three things to note:

- **NBA.** The fitted slope is negative in all seven folds for both sides: a player who has been beating his price does slightly worse against it next time. That is reversal, the opposite of what a traffic light assumes. It is consistent in sign and still does not pay out of sample.
- **NHL.** The whole apparent gain at 90c+ (−9.84) is the intercept (−11.42). NHL NO ceilings at 90c+ beat their mid on these five dates; 77 of the 162 legs are from Dec 26 alone. That is a class-level offset that belongs to the NHL level work (CLA-878, CLA-939), not to this feature, and I make no claim from five dates.
- **NCAAB teams.** The one negative light-only cell: −2.34 (SE 1.41) on 719 legs, slope positive in all three folds. Three folds give a t of −1.7 on 2 degrees of freedom. It goes to shadow as S959-1 with frozen parameters and a sealed test (section 9).

**Post hoc arm.** The NBA bucket table suggested that an extreme history in either direction lowers the YES side (NO price-red +2.4; YES price-red −3.0). I tested x₂ = leg sign × |P| after seeing that table, so it is labelled post hoc.

| Group | Folds | b: mean (range) | 85c+: legs, light only (SE) | 90c+: legs, light only (SE) |
|---|---|---|---|---|
| NBA props pooled | 7 | −0.35 (−0.84 to +0.10) | 3,120, +0.13 (0.31) | 1,748, −0.19 (0.26) |
| NHL props pooled | 5 | −2.93 (−4.46 to −1.93) | 319, +1.16 (3.36) | 162, −1.14 (1.59) |

Null. The NBA NO price-red cell does not survive as a rule.

### 5.4 Placed protected floors

Placed `*PROT` YES legs, bucketed by the player's price-relative history on the standard twin series. Gap is against the fill ask.

| Dates | Bucket | Legs | Hits | Hit | Ask |
|---|---|---:|---:|---:|---:|
| Dec 21, 22, 25 | PG (has beaten his price) | 103 | 82 | 79.6% | 86.9c |
| | PN | 101 | 86 | 85.1% | 88.1c |
| | PR (has trailed his price) | 78 | 71 | 91.0% | 86.9c |
| | NH (under 3 tracked games) | 64 | 48 | 75.0% | 85.9c |
| Dec 26 | PG | 49 | 42 | 85.7% | 88.9c |
| | PN | 55 | 50 | 90.9% | 89.6c |
| | PR | 29 | 23 | 79.3% | 83.6c |
| | NH | 38 | 37 | 97.4% | 84.2c |
| Both | PG | 152 | 124 | 81.6% | 87.5c |
| | PN | 156 | 136 | 87.2% | 88.6c |
| | PR | 107 | 94 | 87.9% | 86.0c |
| | NH | 102 | 85 | 83.3% | 85.3c |

On Dec 21–25 the order ran against the light: floors on players who had been beating their price hit 11 points less often than floors on players who had been trailing it. Pregame legs only (252 of the 346) show the same thing: PG 61 of 81, PR 55 of 59. Almost all of it is one slate (Dec 21: PG 62 of 82, PR 55 of 59). On Dec 26 the order flipped (PG 85.7%, PR 79.3%), and the no-history bucket went from worst (75.0%) to best (97.4%).

At ask 90c or more: Dec 21–25 PG 35 of 40, PN 45 of 50, PR 26 of 29, NH 18 of 23; Dec 26 PG 28 of 30, PN 33 of 37, PR 18 of 21, NH 16 of 16. No bucket is reliably different. At 96c or more on Dec 21–25, all 13 legs hit, spread across every bucket.

All 517 protected legs together hit 84.9% against an ask near 87c, which repeats the known result that `*PROT` YES under 96c runs below its price. The price-relative light does not separate the ones that fail.

### 5.5 Sixteen-pick replay with the price-relative light

NBA, 10 slates from Dec 12 (the dates on which history exists), 145 picks, same construction as section 3.2.

| Ranking | Hits | Perfect slates | Mean mid of picks |
|---|---:|---:|---:|
| Mid | 138 | 4 | 0.971 |
| Drop price-red legs, then mid | 137 | 3 | 0.969 |
| Price-green first, then mid | 139 | 6 | 0.953 |
| Price-red first, then mid | 138 | 5 | 0.952 |

Putting price-green legs first and putting price-red legs first give the same result within one leg. For a slip of exactly 16 legs the rank key stays the fresh mid.

**Verdict on C: reject** the price-relative light as a probability, offset, gate, veto, rank key or protected-floor filter, in every class tested. Shadow S959-1 only.

---

## 6. Test D: combo multiplier efficiency

Second-order question: if lights are public knowledge, do RFQ makers already charge for them? Efficiency here is (payout ÷ stake) × product of the leg asks; 1.0 means the ticket paid the full product of its asks. A ticket is usable if every leg has a price in `pl685.jsonl` and at least five of its NBA prop legs carry a light.

| Cut | Tickets | Green share of lit legs | Efficiency (geometric mean) |
|---|---:|---:|---:|
| Lowest third by green share | 10 | 0.00 | 0.43 |
| Middle third | 10 | 0.11 | 0.42 |
| Highest third | 12 | 0.26 | 0.76 |

Raw correlation of green share with log efficiency: +0.46 (32 tickets); red share −0.41; leg count −0.02. That would say greener tickets are priced *better*, which is the wrong direction for a maker charging for the light. It is a date effect:

| Date | Tickets | Green share | Efficiency |
|---|---:|---:|---:|
| Dec 3 | 21 | 0.07 | 0.42 |
| Dec 8 | 1 | 0.48 | 0.89 |
| Dec 10 | 3 | 0.20 | 0.86 |
| Dec 12 | 2 | 0.32 | 0.97 |
| Dec 16 | 5 | 0.21 | 0.73 |

Inside Dec 3 the correlation is +0.18 on 21 tickets (green share ranges only from 0 to 0.17). **No evidence** that light composition moves the combo price in either direction. This agrees with CLA-941 (the maker's price residual carries no leg hit-rate information). None of the 32 usable tickets is from the protected-ticket dates, so this says nothing about `*PROT` tickets.

---

## 7. Maya's red-team

1. **"The price-relative light is just the old light minus the mid, which CLA-193 already tested."** Partly. CLA-193's `L20 rate − mid` compares a 20-game raw rate with today's price. This feature compares each past result with *that day's* price, so it removes the rung-selection problem that sinks the raw rate (section 4.2). It is the stronger version, and it still fails.
2. **Leakage.** History uses strictly earlier dates; a player has one game per date. The residual for a game averages every rung of the ladder, which are highly correlated, so a unit-game is one observation, not several. The persistence test and the fold counts treat it that way.
3. **Three earlier games is thin.** True, and it is why test dates start Dec 16–22. The shrinkage constant (5) keeps a three-game history from moving the estimate far. More history would tighten the test; it cannot be manufactured from 22 dates.
4. **The NBA NO price-red cell is +2.4 with SE 0.8. Why not shadow it?** It is one of about 100 cells and arms in this brief (section 10), the linear arm on the same legs is worse than the mid, the post hoc arm built to capture it is null, and the same bucket on placed protected floors flipped between Dec 21 and Dec 26. A z of 3 among 100 looks is not rare enough.
5. **The NCAAB lead rests on three folds and NCAAB only became eligible for live Kalshi tickets on Dec 29.** Agreed. It is shadow only, frozen, with a test that needs ten dates.
6. **Tie-break control.** The 16-pick control uses the default jq sort order for ties; that is itself arbitrary, which is the point. The eight orders shown are not exhaustive. A randomized tie-break with many draws would give a proper null band and should replace them when Python is available.
7. **Desk-check.** A second agent re-read every program for precedence, null handling and bucket-edge defects while this report was written, and measured each suspect on the saved extracts. It found one defect that moved a number: the first S1 run let legs with under 10 prior games compete on a short-window rate (401 legs affected, 10 picked). Section 3.2 shows the corrected run (214, not 213). Checked clean: every panel leg is unique and no ticker appears on both sides, so the ticker dedupe changes nothing; no unit has two games on one date; the totals team split is unambiguous in all 691 games (4 games, 5 legs, dropped for lack of a team token); the two-season table ends Dec 25. Full list in `CLA-959_scripts/README.md`.

---

## 8. Specification (display and audit only)

Nothing in this section changes a probability, a rank, a stake or a ticket. It changes what the card prints.

### 8.1 Field definitions and thresholds

| Field | Definition | Use |
|---|---|---|
| `mid` | (ask + bid) / 2 from a quote taken at build time | Rank key and `leg_p` |
| `width_c` | (ask − bid) × 100 | Leg is not offered for a 90%+ slot above 5 |
| `leg_p` | The fresh tight mid. Not min(model, mid) (CLA-950) | The only probability printed |
| `qualifies_90` | `mid` ≥ 0.90 and `width_c` ≤ 5; for a `*PROT` YES prop the protected quote must be 96c or more (CLA-276, CLA-808) | Entry to a 90%+ slot |
| `l10_h`, `l20_h`, `l20_n` | Hits on the leg's side in the last 10 and 20 games played before build time | Display |
| `light_caption_rate` | Row of the quoted-leg table in section 4.3 for this side and L20 count; null if `l20_n` < 20 or L20 < 15 | Printed beside the counts |
| `prl_n`, `prl_x`, `prl_bucket` | Section 2 definition; k = 5, minimum 3 earlier games, cuts ±0.03 | Logged for S959-1 scoring only; never shown |
| `placement_ticker` | The `*PROT` twin for every YES player prop, else the ticker. Derive the series from the first ticker token; never substring-match "PROT" on the whole ticker (a player named Protas matches) | Deep-link target |
| `display_only` | Always true for every field above except `mid`, `width_c`, `leg_p`, `qualifies_90` | Guard for downstream code |

### 8.2 Card rules (changes from CLA-193 section 9.2 in bold)

1. Order cards by `mid` descending among `qualifies_90` legs. Never by light, caption, edge, grade or price-relative bucket.
2. **Print the light as counts plus the caption: "20 of 20 — quoted legs like this have hit 92%". Never print 100%, and never the all-rung figure (98–99%).**
3. **Do not colour-sort or colour-filter.** The green-over-red ordering failed on the first unseen day. Colours may stay as decoration only if the caption is beside them.
4. A YES player prop card links to `placement_ticker`. If no protected twin exists for a pregame YES prop, the card is not offered. Protected Picks stays enabled on every Kalshi parlay.
5. A NO-ceiling card whose rung is at its exposure cap is replaced by the next card for a different player, never by a tighter rung on the same player.
6. A Dabble slip view shows exactly 16 legs and the joint probability from `leg_p` values.
7. **The ticket view shows the expected multiple from the product of mids and the posted-rung fill model (CLA-941). It applies no light-based adjustment.**
8. Stakes are shown in dollars. Nothing in this brief changes a stake.

### 8.3 Pseudocode

```
for leg in candidates(slate, six core sports only):
    q      = requote(leg.placement_ticker)                  # fresh quote
    mid    = (q.ask + q.bid) / 2
    width  = q.ask - q.bid
    hist   = games_played_before(leg.entity, build_ts)      # most recent first
    hits   = [wins_leg(g, leg.rung, leg.side) for g in hist]
    card.l10_h, card.l20_h, card.l20_n = count(hits, 10), count(hits, 20), min(len(hits), 20)
    card.light_caption_rate = CAPTION[leg.side][card.l20_h] if card.l20_n == 20 and card.l20_h >= 15 else None
    card.leg_p        = mid
    floor             = 0.96 if is_prot_yes(leg) else 0.90
    card.qualifies_90 = mid >= floor and width <= 0.05
    # audit-only fields
    E_prior           = [mean(sign(t) * (y(t) - mid(t)) for t in tight_tickers(unit, g)) for g in earlier_games(unit)]
    card.prl_n        = len(E_prior)
    card.prl_x        = sign(leg) * sum(E_prior) / (len(E_prior) + 5) if len(E_prior) >= 3 else None
    card.prl_bucket   = "NH" if card.prl_x is None else "PG" if card.prl_x >= 0.03 else "PR" if card.prl_x <= -0.03 else "PN"
shadow.write(all cards)
site = top16(cards where qualifies_90, key = mid)           # what is shown
```

Prototype: `CLA-959_scripts/cla959_prl_shadow.py` (standard library only; functions `game_residuals`, `asof_history`, `prl_x`, `bucket`, `light_caption`, `build_shadow_row`, and a `--selftest`). **Never executed.** Run the self-test before any use.

### 8.4 Shadow-output schema

One JSON line per candidate leg per build.

| Field | Type | Notes |
|---|---|---|
| `build_ts`, `slate_date`, `sport` | string | Six core sports only |
| `ticker`, `side`, `placement_ticker`, `market_class` | string | Class is one of `PROT_YES`, `NO_CEILING`, `TAIL_TOTAL`, `SPREAD`, `ML` |
| `ask`, `bid`, `mid`, `width_c` | number | Fresh quote |
| `leg_p`, `qualifies_90` | number, bool | |
| `l10_h`, `l20_h`, `l20_n`, `light`, `light_caption_rate` | int, string, number | Display |
| `prl_n`, `prl_x`, `prl_bucket` | int, number, string | Audit only |
| `rank_mid`, `rank_s1`, `in_top16_mid`, `in_top16_s1` | int, bool | For the S1 test; tie-break seed recorded |
| `display_only` | bool | Always true |
| `result`, `settled_ts` | 0/1, string | Null until settled |

---

## 9. Promotion criteria and sealed forward tests

Nothing is promoted. Results for Dec 27 onward stay sealed; these tests are registered now, with frozen parameters, to be scored only when Blaine opens that window. Every bar uses the standing forward t-stat of 3.0.

| ID | Item | Stage | Frozen definition | Promote when | Drop when |
|---|---|---|---|---|---|
| S1 (amended from CLA-193) | Rank the 16 NBA picks by (L20, L10, L5, mid) | Shadow | As CLA-193 (legs with under 10 prior games ranked last), scored against a control made of at least 200 random tie-break draws of the mid ranking | 20 new slates and 250+ picks; S1 hits above the 95th percentile of the control draws; slate-paired t ≥ 3.0 against the control median; hit rate 1.0 point above the picks' mean mid | After 20 slates S1 hits are at or below the control median |
| S959-1 | NCAAB team price-relative offset on moneyline and spread legs | Shadow, post hoc | p = sigmoid(lgt(mid) + 4.27·x), x from section 2 with k = 5, minimum 3 earlier team games, tight quotes, mid ≥ 0.90 | 10 new dates and 1,500+ legs; Brier below the mid with date-clustered t ≤ −3.0; PG minus PR gap positive | Brier at or above the mid after 10 dates |
| R1 | Colour ordering (green above red) | Retirement check | Section 2 colour rule, tracked NBA legs, mid ≥ 0.90 | — | Green minus red gap against the mid under +1.0 point after 10 new slates: remove colours, keep counts and caption |
| R2 | Caption table | Display audit | Section 4.3 rows | — | Any row with 300+ new legs more than 3 points from its caption: refit the table from the trailing 60 days |
| — | Calibrated light as probability; price-relative light on NBA, NHL and NCAAB totals; price-relative filter on `*PROT` floors; light-based ticket price adjustment | Rejected | | Not eligible without new evidence | |

Sample-size context for S959-1: the lead is −2.34 ×10⁻⁴ with SE 1.41 on three dates. At the same effect and per-date spread, ten new dates on their own give a t near −3.0; at half the effect, about −1.5. So the test can pass only if the lead is as large as it looked, which is the intent.

---

## 10. Multiple-testing count

This brief looked at about 110 cells and arms: 7 Dec 26 colour cells; 6 persistence correlations; 32 bucket cells; 18 walk-forward rows on the signed arm and totals (14 of them shown in section 5.3); 4 on the post hoc arm; 11 ranking replays (plus 8 tie-break controls, which are not hypotheses); 24 protected-floor cells over the two placed windows; 3 ticket correlations; about 11 map and caption comparisons. With 110 looks, about five cells past two SEs and a fraction of one past three are expected by chance. Observed: two cells past three SEs that are not class-level offsets or 100%-hit cells (NBA NO price-red, z 3.0; the NHL 90c+ walk-forward, which is the intercept and not the light). Neither survives its own follow-up test. The ledger is `CLA-959_scripts/multiple_testing_ledger.jsonl`. One holdout (Dec 27 onward) remains untouched.

---

## 11. Sora's note and the five-axis check

- **Horizontal.** The price-relative light needs only a tracker log and results, so it runs on any sport with tracked quotes. NFL, NCAAF and MLB could not be scored because no tracked panel covers them in this window. The rule transfers; the evidence does not exist yet.
- **Vertical.** The finding in section 4.2 is a data-layer fact with consequences up the stack: any feature calibrated on all rungs (a simulator's rung probability, a vendor hit rate) will overstate quoted 90c+ legs for the same reason the light does. Calibration checks belong on the quoted set.
- **Mirror.** Tested directly: price-red first ranks the same as price-green first (138 against 139 of 145). In NBA the fitted sign is reversal on both sides.
- **Book reaction.** Makers do not appear to price lights (section 6). The listing desk does, in effect: tight two-sided quotes appear on the rungs where history is least reliable. That is the mechanism behind every rejection of the light since CLA-193.
- **Automation.** The shadow row in section 8.4 scores S1, S959-1, R1 and R2 without any further research pass.

Three contrarian hypotheses for `research/dreamer/CONTRARIAN_BACKLOG.md` (not written there by this worker; listed for the next Dreaming pass):

1. *Quote existence as the signal.* Model the probability that a rung is tightly quoted at all, given the player's distribution. A rung the simulator rates 99% that the book still quotes two-sided at 92c is information about the simulator, not the leg.
2. *Reversal vs price by days of rest.* The NBA reversal sign (b about −1.8, seven of seven folds) may be a short-rest effect on usage. Split by rest days before spending anything else on it.
3. *Tie-break as free diversification.* When many legs share a 97c mid, pick among them to minimise same-game and same-team overlap. That uses the tie for correlation control, which has a measured value (same-unit pairs correlate 0.10–0.23), rather than for a light.

---

## 12. Not tested, and known defects

- NFL, NCAAF and MLB price-relative lights: no tracked leg panel in the window.
- Dabble legs: no graded Dabble leg file on disk this morning.
- Protected-quote history: the tracker carries no `*PROT` quote path, so protected floors use the standard twin's history and the fill ask.
- A randomized tie-break null for the ranking test: needs Python.
- The price-relative light with longer memory: 22 dates allow at most about ten earlier games per NBA player.
- Class-level offsets seen in passing (NHL NO ceilings at 90c+ on late-December dates; NCAAB spread YES at 90c+ with no team history, 98.8% on 247 legs against a 95.0c mid) are outside this topic and were not tested here.
- NCAAB spread tickers carry the team code with the spread number attached; the team key strips digits. A team code that itself contains a numeral would be mis-keyed. None of the 226 team codes on moneyline tickers contains one; teams that appear only on spread tickers could not be checked the same way.
- The bucket cuts were coded as 0.0299, not 0.03, to avoid a float edge. At most 13 of 23,319 legs sit between the two values.
- The ticket-efficiency sample is early December only. The filter that needs every leg priced keeps 32 tickets, all dated Dec 3–16, so section 6 says nothing about the `*PROT`-heavy tickets of late December.
- The S1 correction and the other desk-check findings are in section 7, item 7.

---

## 13. Reproduction

Everything is in `research/claude_architect/reports/CLA-959_scripts/`:

| File | Rows | Contents |
|---|---:|---|
| `prl959.jsonl` | 23,319 | Tight graded tracker legs with unit, side sign, and as-of prior residual sum and count |
| `ge959.jsonl` | 8,865 | One row per unit-game: mean signed residual over unique tickers |
| `tot959.jsonl` | 6,707 | NCAAB total legs with both teams and each team's as-of totals residual history |
| `lightmap959.jsonl` | 247 | Two-season counts by season, side, stat, L10 and L20 on the fixed ladder (one row per cell) |
| `README.md` | | The jq programs as run up to the packaging point, with check values and the desk-check findings |
| `README_addendum.md` | | Programs run after packaging: seal check, Dec 26 protected floors, caption table, corrected S1 run, team-code check |
| `multiple_testing_ledger.jsonl` | 13 | Test families and counts |
| `cla959_prl_shadow.py` | | Prototype, never executed |

Inputs reused from sibling briefs: `CLA-781_scripts/g781.jsonl`, `CLA-657_scripts/j657a.jsonl` and `j657b.jsonl`, `CLA-685_scripts/pl685.jsonl` and `tickets.jsonl`, `CLA-790_scripts/f26c.jsonl`, `CLA-927_scripts/pg927.jsonl`. Sibling extracts are sometimes removed between sessions (the CLA-193 light panels were already gone); the four files above are self-contained copies of what this brief needs except for the L5/L10/L20 panel in `j657a.jsonl`.

No database was opened, no production file was edited, no order or RFQ was sent, no daemon was restarted, and nothing was committed.
