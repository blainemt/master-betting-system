# CLA-193 — Walk-forward validation: D. Picks-site features (betting-command-center.apps.grok.bot)

Claude Architect, Worker 5 · written 2026-12-27 · research and specification only

## 0. Bottom line

Section D of `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 38–43) lists five display features copied from public picks sites. None of them is a model. I turned each into the leg-level claim it implies and tested that claim on settled legs.

**Verdict: reject all five as ways to pick or qualify legs. Build them only as display and audit plumbing, with the corrections in section 9.** Three small items go to shadow tracking.

| # | Feature (source site) | Claim it implies | Result | Verdict |
|---|---|---|---|---|
| 11 | L5 / L10 / L20 hit-rate "traffic light" (Outlier) | A leg that hit in 10 of its last 10 games is safer than its price says | Legs that were 20-for-20 hit 92.9% (864 NBA legs); the Kalshi mid said 92.0%. In a walk-forward test the light made the mid worse in 17 of 18 rows. Protected floors with a green light at 90c+ hit 64 of 73 (87.7%) against a 94.1c ask | **Reject** as probability, gate or veto. One ranking lead goes to shadow |
| 9 | Pick card with model %, market %, edge and grade (Monster.Bet) | A bigger model-minus-market edge marks a better leg | NCAAB legs the model rated 90%+ with the top grade (edge 5 points or more) hit 80.6% against a 94.8% model claim (947 legs). Fitted weight on the edge is −0.02 in NCAAB | **Reject** edge and grade. Show the disagreement as a risk flag |
| 10 | Fair price and worst acceptable price (Monster.Bet) | Take a leg when its ask is below model fair value by a margin | In NCAAB the "take" set hit 87.1% forward and the "pass" set 93.9% | **Reject.** The useful rule is the opposite one: a price floor |
| 13 | User-selectable devig mode and sharp-book weights (SmartStake, OddsJam) | The choice of devig method is a matter of taste | At 90%+ it is not. Proportional devig understates Kalshi legs by 1.2 points and DraftKings NCAAB favourites by 3.0 points | **Reject** the selector. Fix the default per input type |
| 12 | One-tap deep link to the exact market (Pikkit) | None about hit rate | Not a predictor. On the four dates with protected placements, 79 of 589 unique YES NBA prop legs were the standard contract, not `*PROT` | Build as plumbing; link must target the `*PROT` ticker |

What this means for the six priorities in the brief:

- **Protected star floors:** no feature here improves them. A green light did not protect a `*PROT` floor on Dec 21–25 or on the Dec 26 holdout.
- **Right-tail breakouts (NO ceilings):** a green light ran +0.9 to +1.9 points over price in each NO cut of 180 legs or more, but never clears two standard errors. Shadow only.
- **Tail-total and spread boosters:** a last-10 light on NCAAB totals flips sign between Dec 3–16 and Dec 17–25. No value.
- **Dabble 16-leg accuracy:** a green L10 light on Dabble lines claimed 84% and hit 62.5%. Sixteen such legs have a 0.05% chance of all hitting, not the 6.6% the lights imply.
- **Combo multiplier efficiency:** untouched by any of the five.
- **Pre-bet and post-mortem auditing:** this is where the features belong, as descriptive fields with the price-anchored probability beside them.

Python and DuckDB were refused in this runner, so every number comes from single-line `jq` programs over JSON and JSONL extracts. The prototype Python file beside this report was never executed.

## 1. What the topic is, and how it was made testable

The brief title is a section heading of the Dec 23 gap audit. The section holds five bullets, each a user-interface idea with a link to the site it came from. It states no hypothesis about hit rate. I read each bullet for the decision a user would make from it and tested that decision.

| Item | Bullet (gap audit line) | Testable reading | Where tested |
|---|---|---|---|
| 9 | Pick card: model prob vs market prob, edge, grade, thesis, risk flags (39) | Higher edge or grade → higher hit rate than price | Section 5 |
| 10 | Fair price and worst acceptable price (40) | Legs priced under model fair value by a margin beat their price | Section 6 |
| 11 | Hit-rate traffic light at the posted line, L5/L10/L20 (41) | Recent hit rate at the rung predicts the next game beyond the price | Section 4 |
| 12 | One-tap copy-bet and deep link (42) | No claim. Checked contract exactness on placed legs | Section 8 |
| 13 | Selectable devig mode and sharp-book weights (43) | Devig method does not matter much | Section 7 |

The audit itself warns on item 11 that "raw historical hit rates are not calibrated probabilities". Section 4 measures how far off they are and whether anything is left after the price.

The current site payload carries tickets, not legs. `scripts/push_command_center.py:27-50` sends ticket id, stake, payout, status, hit percentage and leg counts. No leg-level probability, light or link is published today, so nothing here changes a live number.

## 2. Data, method and limits

**Terms.** A *leg* is one contract and side. *Ask*, *bid* and *mid* are the last Kalshi quote before the game started. A *tight quote* has ask minus bid of 5c or less; wide quotes are excluded because their asks overstate hit rates (CLA-125). *Gap* is realized hit rate minus the stated probability, in percentage points (pp). Standard errors (SE) are clustered by slate date. *Brier* is the mean squared error of a probability; lower is better.

**Lights.** For a leg on player P, stat S, rung T and side, take P's earlier games this season in which he played, most recent first. A game counts as a hit if it would have settled the leg as a win (YES: stat ≥ T; NO: stat < T). L5, L10 and L20 are hits in the last 5, 10 and 20 such games. A leg needs at least 10 prior games; L20 uses as many as exist when there are fewer than 20. I fixed one three-colour rule before looking at outcomes:

- **green:** L5 = 5 of 5, L10 = 10 of 10 and L20 rate ≥ 95%
- **red:** L10 ≤ 8 of 10 or L5 ≤ 3 of 5
- **yellow:** everything else

For Dabble main lines, where prices sit near 60%, I used the public-site style cut: green ≥ 80%, yellow 50–79%, red under 50%.

**Panels.**

| Panel | Legs | Dates | Source |
|---|---:|---|---|
| Tracked NBA props with lights | 13,215 graded; 12,228 with a tight quote and 10+ prior games; 3,065 at mid ≥ 0.90 | Dec 3–25 (17 slates) | `CLA-053_scripts/nba_panel_box.jsonl` joined to ESPN boxes |
| Placed NBA prop legs with lights | 2,119 unique (1,099 NO, 674 standard YES, 346 `*PROT` YES) | Dec 1–25 | `research/loss_autopsy/legs_all.jsonl` |
| Placed NBA prop legs, holdout | 279 unique, 242 matched to a player | Dec 26 | `CLA-171_scripts/dec26_legs.jsonl` |
| Placed NHL legs with ledger L10 | 655 unique | Dec 3–25 | `legs_all.jsonl` (`l10_side_rate`, `research/loss_autopsy/build_legs.py:251`) |
| Tracked NCAAB total legs with lights | 6,160 | Dec 3–25 (19 slates) | `CLA-123_scripts/wl_panel.jsonl` + `CLA-044_scripts/analysis_2027.jsonl` |
| Dabble NBA legs with lights | 419 graded | Oct 21–Dec 25 | `CLA-088_scripts/legs_u.jsonl` |
| Tracked three-sport panel (model, ask, mid) | 26,977 | Dec 3–26 | `CLA-186_scripts/base.jsonl` |
| Kalshi quotes with devig variants | 22,573 | Dec 3–26 | `CLA-188_scripts/dv_rows.jsonl` |
| DraftKings closing moneylines | 2,065 NCAAB, 5,508 NFL, 307 NCAAF games | NCAAB 2026-27; NFL 2006–2026 | `CLA-188_scripts/ml_*.jsonl` |

The NBA box history is the union of two ESPN sources: 466 games and 10,267 player-games from Oct 20 to Dec 26. The source CLA-053 used had a hole from Nov 19 to Dec 1; I filled it from `data/raw/nba_box` (122 games). My L10 count equals the loss-autopsy ledger's own `l10_side_rate` on 1,493 of 1,572 placed legs.

**Walk-forward design.** Lights use only games before the leg's game. For the probability test, each slate from the sixth onward is scored with coefficients fit on all earlier slates (12 test slates, Dec 11–25). For frozen rules such as the colour classes, I report Dec 3–16 and Dec 17–25 separately and Dec 26 as a holdout where a panel reaches it.

**Limits.**

- Six core sports only. Priced, settled 90%+ legs exist on disk for NBA, NCAAB and NHL. NFL appears in the devig test (moneylines) only. NCAAF and MLB have no priced leg panel, so nothing here is evidence for them.
- The tracked panels cover 17–19 slates in one month. A one-point effect cannot be separated from zero at that length.
- Protected floors were placed on four dates (Dec 21, 22, 25, 26). Their results are a short sample.
- Sharp-book prop prices are stored only in compressed parquet, which this runner cannot read. Item 13's sharp-weight half is untested.
- The colour rule, the grade cut points and the promotion criteria were all written by me in this session. The colour rule and grade cuts were fixed before outcomes were tabulated; the promotion criteria in section 10 were written after. Treat them as new pre-registrations for future slates, not as tests already passed.

## 3. Coverage of the brief's leg classes

| Class | Tested with | Section |
|---|---|---|
| 90%+ legs by price | NBA tracked (3,065), three-sport tracked panel | 4.2, 4.3, 5 |
| Protected floors (`*PROT` YES) | 346 placed Dec 21–25, 145 placed Dec 26 | 4.5 |
| NO ceilings | NBA tracked NO at mid ≥ 0.90 (2,302), placed NO (516 at 90c+) | 4.2, 4.5 |
| Tail-total boosters | NCAAB totals at mid ≥ 0.90 (2,043) | 4.6 |
| Dabble 16-leg | 303 NBA legs with a light and a builder probability | 4.7 |
| Moneyline favourites at 90%+ | 518 NCAAB, 52 NFL | 7 |

## 4. Item 11: hit-rate traffic lights

### 4.1 Raw lights are not probabilities

All tracked NBA legs with a tight quote and 10+ prior games (12,228):

| Light reading | Legs | Realized hit | Kalshi mid |
|---|---:|---:|---:|
| L5 = 5 of 5 | 5,533 | 87.2% | 86.2% |
| L10 = 10 of 10 | 2,767 | 89.9% | 89.1% |
| L20 = 20 of 20 | 864 | 92.9% | 92.0% |

A perfect light means roughly 87–93%, not 100%. The mid is within a point of the realized rate in each row.

By L10 count, no width filter (YES and NO shown apart; cells under 100 legs omitted):

| L10 hits | NO legs | NO hit | NO mid | YES legs | YES hit | YES mid |
|---|---:|---:|---:|---:|---:|---:|
| 5 | 198 | 68.2% | 70.9% | 145 | 69.0% | 72.8% |
| 6 | 613 | 73.6% | 73.6% | 396 | 71.7% | 74.8% |
| 7 | 1,237 | 76.5% | 77.0% | 653 | 75.8% | 75.9% |
| 8 | 1,834 | 81.7% | 81.0% | 984 | 80.4% | 79.8% |
| 9 | 2,419 | 86.4% | 85.7% | 1,362 | 85.4% | 83.2% |
| 10 | 1,878 | 91.0% | 90.1% | 985 | 87.6% | 87.1% |

The raw rate runs from 50% to 100% across these rows; the realized rate runs from 68% to 91%. The slope is about 0.4, the usual pull toward the average when a rate is read off ten games.

Brier scores on the same 12,228 legs:

| Probability used | Brier, all legs | Brier, mid ≥ 0.90 (3,065) |
|---|---:|---:|
| Kalshi mid | 0.1340 | 0.0608 |
| Production model | 0.1340 | — |
| Raw L20 rate | 0.1413 | 0.0639 |
| L20 rate with (h+1)/(n+2) smoothing | — | 0.0653 |
| Raw L10 rate | 0.1447 | 0.0663 |
| Raw L5 rate | 0.1568 | — |

Every light is worse than the price, and the shorter the window the worse it is.

### 4.2 Does the light add anything at 90%+?

Tracked NBA legs, tight quote, mid ≥ 0.90. Gap is against the mid.

| Side | Light | Legs | Hit | Mid | Gap (SE) | Gap vs ask |
|---|---|---:|---:|---:|---:|---:|
| NO ceiling | green | 925 | 95.0% | 94.1% | +0.9 (0.8) | 0.0 |
| NO ceiling | yellow | 1,028 | 93.4% | 93.1% | +0.3 (0.8) | −0.7 |
| NO ceiling | red | 349 | 91.7% | 92.5% | −0.8 (1.2) | −1.8 |
| YES floor | green | 289 | 93.1% | 93.0% | +0.1 (1.3) | −0.7 |
| YES floor | yellow | 351 | 92.3% | 92.4% | −0.1 (1.3) | −0.9 |
| YES floor | red | 123 | 91.9% | 91.7% | +0.2 (1.6) | −0.7 |
| Both | green | 1,214 | 94.6% | 93.8% | +0.7 (0.6) | −0.2 |
| Both | yellow | 1,379 | 93.1% | 92.9% | +0.2 (0.6) | −0.7 |
| Both | red | 472 | 91.7% | 92.3% | −0.6 (0.9) | −1.5 |

Green legs do hit more often than red legs (94.6% against 91.7%), but the market already prices 1.5 of those 2.8 points. What is left, green minus red against the mid, is 1.3 points with an SE near 1.1. For YES floors nothing is left at all.

The same classes split by period (gap vs mid, SE in brackets):

| Side | Light | Dec 3–16 | Dec 17–25 |
|---|---|---:|---:|
| NO | green | +1.1 (1.3), n 493 | +0.7 (0.8), n 432 |
| NO | yellow | −0.4 (0.8), n 581 | +1.1 (1.5), n 447 |
| NO | red | −1.3 (1.4), n 214 | −0.1 (2.2), n 135 |
| YES | green | −1.5 (2.1), n 131 | +1.4 (1.5), n 158 |
| YES | yellow | +0.9 (2.0), n 193 | −1.2 (1.2), n 158 |
| YES | red | −1.2 (2.4), n 61 | +1.6 (2.2), n 62 |

NO green stays positive. NO red stays negative but shrinks to −0.1. YES floors flip sign in all three colours.

At mid ≥ 0.95 the pattern is not monotone: green 97.7% against 96.2% (+1.5, SE 1.1, n 437), yellow 94.2% against 96.1% (−1.9, SE 1.2, n 295), red 96.8% against 96.0% (+0.8, SE 2.3, n 62).

By market (24 cells), one clears two standard errors: threes NO green, 96.6% against 94.1% (+2.5, SE 1.1, n 236). One such cell is what chance gives in 24.

### 4.3 Walk-forward probability test

Model: logit(p) = logit(mid) + a + b·x, fit by Newton steps on all earlier slates, scored on the next slate. Twelve test slates, 10,152 legs (4,667 at mid ≥ 0.85; 2,565 at mid ≥ 0.90). The table shows Brier of the fitted model minus Brier of the mid; positive means the light made it worse.

| Feature x | All legs | Mid ≥ 0.85 | Mid ≥ 0.90 | Fitted b, mean over folds |
|---|---:|---:|---:|---:|
| L5 rate − mid | +0.00020 (0.00015) | +0.00005 (0.00018) | +0.00001 (0.00004) | 0.8 / 1.1 / 0.7 |
| L10 rate − mid | +0.00006 (0.00027) | +0.00011 (0.00021) | +0.00016 (0.00009) | 1.2 / 1.9 / 1.9 |
| L20 rate − mid | +0.00030 (0.00019) | +0.00004 (0.00015) | +0.00017 (0.00007) | 1.0 / 1.5 / 2.0 |
| Season rate − mid | +0.00031 (0.00016) | +0.00005 (0.00016) | +0.00014 (0.00006) | 1.0 / 1.6 / 2.2 |
| Green (0/1) | +0.00009 (0.00009) | −0.00002 (0.00012) | +0.00016 (0.00011) | 0.18 / 0.17 / 0.31 |
| Red (0/1) | +0.00007 (0.00015) | +0.00014 (0.00018) | +0.00014 (0.00005) | −0.24 / −0.29 / −0.29 |
| Intercept only (no light) | +0.00003 (0.00004) | −0.00006 (0.00008) | +0.00004 (0.00004) | — |

Seventeen of the 18 light rows are worse than the bare mid; the one better row is −0.00002 with an SE six times larger. The fitted slope has the expected sign in every fold except one (L5 at mid ≥ 0.90), so the light is not noise, but its out-of-sample contribution is smaller than the error of estimating it. A slope of 1.9 on a leg that is 10-for-10 at a 93c mid moves the probability by under one point.

### 4.4 Ranking the top 16 by light

For each of the 17 NBA slates I built up to 16 legs from tight-quote legs: one per player, at most three per game. Small slates run out of games, so the total is 203 legs.

| Ranking key | Legs | Hits | Hit rate | Perfect slates | Mean mid of picks |
|---|---:|---:|---:|---:|---:|
| Mid (control) | 203 | 197 | 97.0% | 12 | 0.970 |
| Production model | 203 | 196 | 96.6% | 11 | 0.970 |
| L20 rate, then L10, then L5, then mid | 203 | 200 | 98.5% | 15 | 0.964 |
| Green only, then mid | 203 | 200 | 98.5% | 15 | 0.966 |
| Not red, then mid | 203 | 198 | 97.5% | 13 | 0.970 |
| L20 = 20 of 20 only, then mid | 196 | 194 | 99.0% | 16 | 0.960 |

Ranking by light gave three fewer misses than ranking by mid, at a lower average price. The slate-level paired difference is 0.18 misses per slate with t = 1.4. Split by period, the first 11 slates carry all of it (4 misses against 1); the last 6 slates are level (2 against 2). This is the one positive lead in the brief, and it is not established. It goes to shadow as S1 (section 10).

### 4.5 Placed tickets and protected floors

Unique placed NBA prop legs with ask ≥ 0.90 and 10+ prior games, Dec 1–25. Gap is against the ask because the ledger has no mid.

| Class | Light | Legs | Hit | Ask | Gap (SE) |
|---|---|---:|---:|---:|---:|
| NO ceiling | green | 180 | 95.0% | 93.1c | +1.9 (1.2) |
| NO ceiling | yellow | 261 | 90.0% | 92.2c | −2.1 (2.5) |
| NO ceiling | red | 75 | 93.3% | 92.2c | +1.2 (2.3) |
| Standard YES | green | 99 | 92.9% | 92.2c | +0.7 (2.4) |
| Standard YES | yellow | 136 | 91.2% | 91.8c | −0.6 (2.0) |
| Standard YES | red | 36 | 80.6% | 91.6c | −11.0 (5.3) |
| `*PROT` YES | green | 44 | 88.6% | 93.2c | −4.6 |
| `*PROT` YES | yellow | 66 | 86.4% | 92.7c | −6.3 |
| `*PROT` YES | red | 29 | 86.2% | 92.4c | −6.2 |

Protected floors at 90c+ ran 5 to 6 points under their ask in every colour. A green light did not help.

Dec 26 holdout, `*PROT` YES at ask ≥ 0.90 (86 legs with a light):

| Light | Legs | Hits | Hit | Ask |
|---|---:|---:|---:|---:|
| green | 29 | 25 | 86.2% | 95.4c |
| yellow | 34 | 32 | 94.1% | 94.2c |
| red | 23 | 20 | 87.0% | 94.0c |

Pooled over Dec 21–26 at 90c+: green 64 of 73 (87.7%, ask 94.1c), yellow 89 of 100 (89.0%, ask 93.2c), red 45 of 52 (86.5%, ask 93.1c). Green protected floors missed as often as red ones. The band that did hold on Dec 21–25 was price, not light: 13 of 13 at 96c or more, 85.7% at 90–95c (126 legs), 79.7% under 90c (197 legs). Inside 90–95c, green legs hit 86.5% (37) and the rest 85.4% (89). That agrees with CLA-184's band table.

The standard-YES red cell (36 legs, −11.0) does not replicate on the tracked universe, where red YES floors at mid ≥ 0.90 ran +0.2 (123 legs). I do not propose a veto from it.

### 4.6 NHL placed legs and NCAAB tail totals

**NHL, placed NO legs at ask ≥ 0.90, ledger L10:** 10 of 10 → 90.5% against 92.9c (95 legs, −2.4, SE 2.3). 9 of 10 → 91.0% against 92.3c (78 legs). 8 of 10 or fewer → 55 of 55. The worst lights had the perfect record. At all prices, NHL legs that were 10-for-10 hit 86.2% against an 89.4c ask (167 legs) and legs at 7-for-10 or worse hit 85.4% against 78.8c (158 legs, +6.6, SE 2.9).

**NCAAB total legs.** Light = share of the two teams' last ten games each (up to 20 games) whose total would have won the leg. Green ≥ 95%, yellow 80–94%, red under 80%. Tight quote, mid ≥ 0.90:

| Side | Light | Legs | Hit | Mid | Gap (SE) |
|---|---|---:|---:|---:|---:|
| NO (under) | green | 228 | 95.2% | 94.0% | +1.2 (2.5) |
| NO (under) | yellow | 609 | 92.6% | 93.0% | −0.4 (1.5) |
| NO (under) | red | 142 | 90.1% | 92.2% | −2.1 (3.1) |
| YES (over) | green | 403 | 92.3% | 93.1% | −0.8 (1.4) |
| YES (over) | yellow | 606 | 92.1% | 92.7% | −0.6 (1.4) |
| YES (over) | red | 55 | 94.5% | 92.2% | +2.4 (2.2) |

Both sides by period: green −1.2 (SE 1.8, n 426) on Dec 3–16, then +2.3 (SE 1.0, n 205) on Dec 17–25; red +0.4 (n 162), then −6.3 (SE 4.2, n 35). The sign flips. At all prices, legs where every game in the window was on the leg's side hit 93.9% on unders (180 legs, mid 91.5%) and 87.6% on overs (315 legs, mid 91.0%).

### 4.7 Dabble legs

Graded Dabble NBA legs with at least five prior games and a builder probability (303 legs; Dabble lines sit near the median, so these are 55–65% legs):

| L10 light | Legs | Raw L10 rate | Realized hit | Builder probability | Gap vs builder (SE) |
|---|---:|---:|---:|---:|---:|
| green (≥ 80%) | 64 | 84.4% | 62.5% | 62.4% | +0.1 (9.3) |
| yellow (50–79%) | 195 | 61.3% | 61.0% | 61.2% | −0.2 (4.2) |
| red (< 50%) | 44 | 34.9% | 54.5% | 58.6% | −4.1 (11.6) |

Raw rates spread 50 points from red to green; realized hit rates spread 8. The builder's number was right in all three rows.

For a slate of exactly 16 legs: sixteen green legs read at their raw 84.4% imply a 6.6% chance of a perfect slip; at the realized 62.5% the chance is 0.05%. On Kalshi, sixteen legs that are each 20-for-20 have about a 31% chance of all hitting (0.929^16), not a near-certain one.

### 4.8 Verdict on item 11

**Reject** the light as a probability, as a gate on which legs qualify, and as a veto. Reasons: raw rates are 7–13 points too high at the top; the price already contains what the light knows; no colour class beats the mid forward; protected floors with a green light failed at the same rate as the rest.

**Shadow** one thing: ranking by light among legs that already qualify on price (S1).

## 5. Item 9: pick card with edge and grade

Edge = production model probability minus the ask. Grades fixed in advance: A edge ≥ +5 points; B +2 to +5; C 0 to +2; D −2 to 0; F below −2. Tracked legs with a tight quote, Dec 3–26.

**Legs the model rates 90%+** (the set a pick card would rank):

| Sport | Grade | Legs | Hit | Model | Ask | Hit − model | Hit − ask (SE) |
|---|---|---:|---:|---:|---:|---:|---:|
| NCAAB | A | 947 | 80.6% | 94.8% | 84.0c | −14.2 | −3.4 (1.4) |
| NCAAB | B | 688 | 93.3% | 95.5% | 92.1c | −2.1 | +1.2 (0.9) |
| NCAAB | C | 759 | 92.8% | 95.2% | 94.4c | −2.5 | −1.6 (1.2) |
| NCAAB | D | 1,328 | 95.6% | 95.7% | 96.8c | −0.2 | −1.3 (0.8) |
| NCAAB | F | 916 | 94.9% | 91.6% | 96.6c | +3.3 | −1.7 (0.7) |
| NBA | C | 472 | 92.6% | 91.8% | 91.6c | +0.8 | +1.0 (1.4) |
| NBA | D | 2,932 | 93.2% | 93.8% | 94.3c | −0.6 | −1.1 (0.4) |
| NHL | C | 400 | 91.3% | 92.1% | 91.4c | −0.8 | −0.1 (1.3) |
| NHL | D | 222 | 94.6% | 93.7% | 94.2c | +0.9 | +0.4 (1.7) |

In NCAAB the best grade is the worst set: A-grade legs hit 80.6% and D and F legs about 95%. In NBA and NHL the model sits within two points of the ask on almost every leg, so almost no leg earns an A or a B (13 NHL legs, none in NBA) and the grade says nothing.

**Walk-forward weight on the edge.** Model: logit(p) = logit(mid) + a + b·(logit(model) − logit(mid)), fit on earlier slates of the same sport.

| Sport | Test slates | b, mean (range) | Legs at mid ≥ 0.90 | Brier mid | Brier model | Fitted − mid (SE) |
|---|---:|---|---:|---:|---:|---:|
| NCAAB | 14 | −0.02 (−0.05 to +0.02) | 3,451 | 0.0509 | 0.0553 | +0.00004 (0.00002) |
| NBA | 13 | 1.79 (0.68 to 2.93) | 2,699 | 0.0636 | 0.0636 | +0.00005 (0.00017) |
| NHL | 10 | 0.12 (−0.68 to +0.57) | 311 | 0.0523 | 0.0520 | −0.00041 (0.00036) |

NCAAB gives the edge zero weight in every fold. NBA's weight is positive but the edge there is a cent or less, so the Brier score does not move. NHL is within noise on 311 legs. This matches CLA-103 and CLA-183.

**Verdict: reject** edge and grade as a ranking or a qualifier. A card may show both numbers, but the headline probability must be min(model, mid), and a model 5 points or more above the mid is a warning, not a recommendation.

## 6. Item 10: fair price and worst acceptable price

The source site shows a model fair price and the worst price still worth taking. As a rule: take when the ask is at least 2 points below the model. Among NCAAB legs the model rates 90%+:

| Period | Set | Legs | Hit | Ask | Model | Hit − ask (SE) |
|---|---|---:|---:|---:|---:|---:|
| Dec 3–16 | take (edge ≥ 2) | 1,117 | 85.4% | 87.5c | 95.0% | −2.1 (1.1) |
| Dec 3–16 | pass | 2,216 | 94.9% | 96.1c | 94.3% | −1.2 (0.9) |
| Dec 17–25 | take (edge ≥ 2) | 518 | 87.1% | 87.1c | 95.2% | 0.0 (1.1) |
| Dec 17–25 | pass | 787 | 93.9% | 96.2c | 94.6% | −2.3 (1.4) |

The take set hits 7 to 9 points less often than the pass set in both periods and earns nothing against its price. For a parlay book that ranks on true hit probability, this rule selects the wrong legs. NBA has no take legs at this margin and NHL has 13.

The rule that does hold is the reverse: a **price floor**. A leg the model rates 90%+ counts as a 90%+ leg only if the mid agrees.

| Sport | Period | Mid ≥ 0.90: legs, hit | Mid < 0.90: legs, hit |
|---|---|---|---|
| NCAAB | Dec 3–16 | 2,540, 94.8% | 793, 81.8% |
| NCAAB | Dec 17–25 | 970, 94.1% | 335, 82.7% |
| NBA | Dec 3–16 | 1,768, 92.9% | 118, 92.4% |
| NBA | Dec 17–25 | 1,176, 93.7% | 83, 90.4% |
| NBA | Dec 26 | 250, 93.6% | 18, 94.4% |
| NHL | Dec 3–16 | 356, 91.3% | 130, 88.5% |
| NHL | Dec 17–25 | 42, 100% | 14, 85.7% |
| NHL | Dec 26 | 77, 98.7% | 17, 100% |

The NCAAB gap is 13.0 points in the first period and 11.4 in the second. NBA and NHL gaps are small and unstable because their models rarely leave the price. CLA-184 found the same thing on its own cut of these dates, so this is a confirmation on overlapping data, not an independent one.

**Verdict: reject** the fair-price and worst-price display as published. If the card shows a price bound, it should be the lowest mid at which the leg still qualifies (90c for a 90%+ slot), plus the quote-width check.

## 7. Item 13: devig mode and sharp-book weights

**Kalshi two-sided quotes.** For a binary contract the YES ask and the NO ask (1 − YES bid) sum above 1. Additive devig and Shin's method both return the mid exactly for two outcomes. Tight quotes, mid ≥ 0.90, Dec 3–26:

| Sport | Legs | Hit | Mid (additive, Shin) gap | Proportional gap | Power gap | Raw ask gap |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 3,675 | 93.3% | +0.1 | +0.9 | −0.4 | −0.8 |
| NCAAB | 5,590 | 94.6% | +0.3 | +1.4 | −0.4 | −0.9 |
| NHL | 547 | 93.1% | +0.8 | +1.6 | +0.3 | −0.2 |
| All | 9,812 | 94.0% | +0.3 | +1.2 | −0.4 | −0.8 |

Brier against the mid, all sports: proportional +0.00018 (SE 0.00004), power 0.00000 (SE 0.00003), raw ask +0.00006 (SE 0.00005). Proportional devig is measurably worse at this end of the scale because it removes most of the spread from the favourite side.

**DraftKings closing moneylines, favourite side.** Hold is 2.8–4.2%.

| Sport, band | Games | Favourite won | Proportional gap | Additive / Shin gap | Power gap | Raw price gap |
|---|---:|---:|---:|---:|---:|---:|
| NCAAB, proportional ≥ 0.90 | 518 | 97.9% | +3.0 | +1.7 | +0.7 | +0.2 |
| NCAAB, 0.80–0.90 | 301 | 86.4% | +0.9 | −0.6 | −1.4 | −2.6 |
| NCAAB, all games | 2,065 | 73.4% | −1.1 | −2.0 | −2.5 | −3.9 |
| NFL, proportional ≥ 0.90 | 52 | 96.2% | +4.6 | +3.5 | +2.8 | +2.1 |
| NFL, 0.80–0.90 | 574 | 84.8% | +0.7 | −0.3 | −0.8 | −1.7 |
| NFL, all games | 5,508 | 66.3% | −0.4 | −0.9 | −1.2 | −2.3 |

NCAAB at 90%+: power beats proportional on Brier by 0.00087 (SE 0.00026) and additive beats it by 0.00063 (SE 0.00015). The ordering holds in both halves of the season (selection on power ≥ 0.90):

| NCAAB half | Games | Favourite won | Proportional gap | Additive gap | Power gap | Raw gap |
|---|---:|---:|---:|---:|---:|---:|
| Nov 2–26 | 357 | 97.5% | +3.2 | +1.8 | +0.8 | +0.3 |
| Nov 27–Dec 23 | 247 | 96.4% | +2.6 | +1.4 | +0.5 | −0.1 |

No method is best everywhere. Proportional is closest over all games, additive in the 80s, power and the raw price at 90%+. A user-facing selector would let the user pick a method that is 3 points wrong on exactly the legs this book buys. NCAAF has 62 favourites in the 0.80–0.90 band and 30 or fewer above it, too few to tabulate.

**Sharp-book weights.** Not testable here: multi-book prop prices are in compressed parquet. The one related fact on disk is from CLA-123: the Kalshi mid beat the DraftKings no-vig close on 381 NCAAB moneyline legs (Brier 0.1418 against 0.1468).

**The live path uses the weakest method at this end.** `research/live_snipe/prewarm_pool.py:622-624` (`_devig_two_way`, read 02:12 PT Dec 27, file 1,290 lines) is the proportional devig. So the question is not which mode a user should be allowed to pick; it is that sportsbook-derived probabilities at 90%+ are currently understated by about 3 points for NCAAB favourites. Understating is the safe direction for qualifying a floor, but it mis-ranks book-anchored legs against Kalshi-mid legs. CLA-188 reported this first on its own cut; the numbers here agree with it.

**Verdict: reject** the selector. Fix the defaults: Kalshi quote → mid; sportsbook two-way price at 0.85 or above → power; never proportional for a 90%+ leg. The change to the live function is CLA-188's recommendation to carry, not a new one from this brief.

## 8. Item 12: deep link and copy-bet

A link has no effect on whether a leg hits. Its value is that the contract placed is the contract shown. That matters here because every YES player prop must be the `*PROT` contract, and the protected twin has a different ticker and a different price (CLA-123 measured the protected ask 1.2c above the standard one).

Unique placed YES NBA prop legs on the dates with protected placements:

| Date | `*PROT` legs | Standard YES legs | Standard YES ticket-legs |
|---|---:|---:|---:|
| Dec 21 | 272 | 11 | 22 |
| Dec 22 | 18 | 3 | 8 |
| Dec 25 | 56 | 35 | 94 |
| Dec 26 | 164 | 30 | 30 |

That is 79 standard contracts among 589 YES prop legs (13%). I cannot tell from the ledger which were live legs or rungs with no protected twin, where the standard contract is the only choice. It is a count to audit, not a finding of a rule breach.

`scripts/pm/collect.py:82` already stores `https://kalshi.com/markets/<ticker>` for collected markets, so the URL pattern exists in the repo. I did not verify the pattern in a browser (web access is withheld in this runner).

## 9. Specification

### 9.1 Feature definitions

| Field | Definition | Use |
|---|---|---|
| `mid` | (ask + bid) / 2 at card build time | Ranking |
| `width_c` | (ask − bid) × 100 | `flag_wide` if above 5 |
| `leg_p` | min(model_p, mid); mid if no model | The probability printed on the card and used in parlay math |
| `disagreement` | model_p − mid | `flag_disagree` if ≥ 0.05 |
| `flag_price_floor` | model_p ≥ 0.90 and mid < 0.90 | Leg does not count as 90%+ |
| `qualifies_90` | leg_p ≥ 0.90 and width_c ≤ 5 | Entry to a 90%+ slot |
| `l5_h, l5_n, l10_h, l10_n, l20_h, l20_n` | Hits and games in the last 5, 10, 20 games played before the build time, at this rung and side | Display and S1 only |
| `light` | green / yellow / red by the rule in section 2; null under 10 prior games | Display and S1 only |
| `light_rank_key` | (L20 rate, L10 rate, L5 rate, mid) | S1 |
| `placement_ticker` | `*PROT` twin for every YES player prop, else the ticker | Deep link target |
| `devig_mode` | `kalshi_mid` for Kalshi quotes; `power` for a sportsbook two-way price at 0.85+; `additive` below | Stored, not selectable |

Thresholds: width 5c, disagreement 5 points, floor 0.90, minimum 10 prior games for a light.

### 9.2 Card rules

1. Order cards by `mid` descending among `qualifies_90` legs. Never by edge, grade or light.
2. Print `leg_p` as the probability. Print the light as "9 of 10, 18 of 20" with the words "history, not a probability" and never as a percentage beside `leg_p`.
3. Show `disagreement` only as a warning when `flag_disagree` is true.
4. A YES player prop card links to `placement_ticker`. If no protected twin exists for a pregame YES prop, the card is not offered. Protected Picks stays enabled on every Kalshi parlay.
5. A NO-ceiling card whose rung is at its exposure cap is replaced by the next card for a different player. The site never offers a tighter rung on the same player as the substitute.
6. A Dabble slip view shows exactly 16 legs and the slip's joint probability from `leg_p` values, not from lights.
7. Stakes are shown in dollars. Nothing in this brief changes a stake.

### 9.3 Pseudocode

```
for leg in candidates(slate, six core sports only):
    mid   = (leg.ask + leg.bid) / 2
    width = leg.ask - leg.bid
    hist  = games_played_before(leg.entity, build_ts)        # most recent first
    hits  = [wins_leg(g, leg.rung, leg.side) for g in hist]
    card.l5, card.l10, card.l20 = counts(hits, 5), counts(hits, 10), counts(hits, 20)
    card.light  = colour(card)                                # section 2 rule
    card.leg_p  = min(leg.model_p, mid) if leg.model_p else mid
    card.flag_disagree    = leg.model_p - mid >= 0.05
    card.flag_price_floor = leg.model_p >= 0.90 and mid < 0.90
    card.qualifies_90     = card.leg_p >= 0.90 and width <= 0.05
    card.placement_ticker = prot_twin(leg.ticker) if is_yes_player_prop(leg) else leg.ticker
shadow.write(all cards)
control = top16(cards, key = mid)            # what the site would show
s1      = top16(cards, key = light_rank_key) # shadow only, never shown
```

Prototype: `CLA-193_scripts/cla193_pick_card_shadow.py` (functions `side_hits`, `light_counts`, `light_class`, `devig_two_way`, `build_card`, `top16`, and a `--selftest`). **It has never been executed.** Run the self-test first.

### 9.4 Shadow-output schema

One JSON line per candidate leg per build, appended to `research/claude_architect/shadow/pick_card_shadow.jsonl` (path is a proposal; the directory does not exist yet).

| Field | Type | Notes |
|---|---|---|
| `build_ts` | ISO time | Prediction timestamp; lights use games before it |
| `slate_date`, `sport`, `game_id`, `player` | string | Six core sports only |
| `ticker`, `side`, `placement_ticker`, `prot_required` | string, bool | |
| `market_class` | `PROT_YES`, `STD_YES`, `NO_CEILING`, `TAIL_TOTAL`, `SPREAD`, `ML` | |
| `ask`, `bid`, `mid`, `width_c` | number | |
| `model_p`, `leg_p`, `disagreement` | number | |
| `flag_disagree`, `flag_price_floor`, `flag_wide`, `qualifies_90` | bool | |
| `l5_h`, `l5_n`, `l10_h`, `l10_n`, `l20_h`, `l20_n`, `light` | int, string | |
| `rank_mid`, `rank_light`, `in_top16_mid`, `in_top16_light` | int, bool | S1 comparison |
| `devig_mode` | string | |
| `result`, `settled_ts` | 0/1, ISO time | Filled at settlement |

## 10. Promotion criteria

Written after the tables above; they apply to slates from Dec 27 on.

| ID | Candidate | Stage now | Promote when | Drop when |
|---|---|---|---|---|
| S1 | Rank qualifying NBA legs by `light_rank_key` instead of mid | Shadow | 20 new slates and 250+ selected legs; fewer misses than the mid-ranked control with slate-paired t ≥ 2.0; realized hit rate at least 1.0 point above the picks' mean mid | After 20 slates the miss difference is zero or negative |
| S2 | `flag_price_floor` excludes a leg from 90%+ slots | Shadow | 10 new dates and 300+ flagged legs; flagged set hits at least 5 points under the unflagged set, date-clustered z ≥ 2 | Flagged set within 2 points of unflagged after 300 legs |
| S3 | Power devig for sportsbook-derived 90%+ probabilities | Shadow | Next 300 favourites at 0.90+: power gap inside ±1.5 points and smaller than the proportional gap | Proportional gap smaller than power gap |
| — | Light as gate, veto or probability; edge or grade ranking; model fair-price take rule; devig selector | Rejected | Not eligible without new evidence | |

Sample-size context for S1: 3 fewer misses in 203 legs is t = 1.4. At the same effect size, 250 more legs would bring the pooled t to about 2.

## 11. What was not tested

- NFL, NCAAF and MLB lights: no priced leg panel on disk for those sports.
- NHL lights on the tracked universe: only the placed-leg ledger carries an NHL light.
- Sharp-book weighting on props: parquet only.
- Card thesis text and risk-flag wording: not measurable.
- Fill-price drift between a card and a tap: CLA-182 and CLA-185 covered quote age and time to tip and found no effect against the mid; not repeated.
- Dec 26 on the tracked NBA lights panel: the Dec 26 tracker extract has no joined box features; only placed legs were scored for that date.

## 12. Relation to sibling briefs on the same document

- **CLA-189** (the numbered gap list) scored a last-10 light on the same NBA tracker panel: green +1.05 (SE 0.58) against the mid and red −2.06 (SE 1.39), with the red effect fading from −3.6 to −0.4 between halves. That build used the box set with the Nov 19–Dec 1 hole and no threes. With the hole filled and threes included, the same cut here gives L10 = 10 of 10 at +0.55 (SE 0.77) for NO and +0.65 (SE 1.18) for YES, and L10 ≤ 8 at −0.84 (SE 1.15) for NO and +0.17 (SE 1.60) for YES. Same direction, smaller size, same conclusion.
- CLA-189 noted that protected floors could not be scored on a light because the ledger carries no last-10 field on `*PROT` rows. Section 4.5 scores them by rebuilding the light from box scores.
- **CLA-188** (the "already do" table) measured the devig modes on Kalshi legs asked 0.90+ and on DraftKings favourites. Section 7 repeats the measurement on a mid ≥ 0.90 cut and by season half; the two agree to within 0.1 point on Kalshi and about 0.25 point on NCAAB favourites (its favourite set is 646 games, this one 518).
- **CLA-103, CLA-183, CLA-184** established that the model's excess over the mid carries no weight in NCAAB and that min(model, mid) is the safe probability. Sections 5 and 6 restate that result in pick-card terms and add Dec 26.

## 13. Reproduction

Everything is in `research/claude_architect/reports/CLA-193_scripts/`:

| File | Rows | Contents |
|---|---:|---|
| `box_nb.jsonl` | 5,545 | Player box rows from `data/raw/nba_box` (Nov 19–Dec 26) |
| `nba_lights.jsonl` | 13,215 | Tracked NBA legs with L5/L10/L20 counts, ask, bid, model, result |
| `placed_lights.jsonl` | 2,119 | Unique placed NBA prop legs Dec 1–25 with lights and class |
| `placed_lights_dec26.jsonl` | 279 | Same for Dec 26 |
| `ncaab_tot_lights.jsonl` | 6,160 | Tracked NCAAB total legs with the two-team last-10 light |
| `dabble_lights.jsonl` | 419 | Graded Dabble NBA legs with lights |
| `README.md` | | The jq programs and check values |
| `cla193_pick_card_shadow.py` | | Prototype, never executed |

No database was opened, no production file was edited, no order or RFQ was sent, and nothing was committed.
