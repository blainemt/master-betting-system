# CLA-564 — Cross-sport transfer: D. Picks-site features (betting-command-center.apps.grok.bot)

Claude Architect, Worker 7 · written 2026-12-28 (02:24–02:45 PT) · research and specification only

Roles used: **Devon** built the per-sport light, card and shadow stage; **Maya** red-teamed each result (section 11); **Sora**'s mirror check found that the NHL light runs backwards (section 4.1).

## 0. Bottom line

Section D of `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 38–43) lists five display ideas taken from public picks sites:

- a pick card with model %, market %, edge and grade (item 9)
- a fair price and a worst acceptable price (item 10)
- an L5/L10/L20 hit-rate "traffic light" (item 11)
- a one-tap deep link (item 12)
- a devig mode the user can choose (item 13)

CLA-193 tested them on NBA, NCAAB totals, placed NHL NO legs and NBA Dabble, and rejected all five as ways to pick legs. CLA-283 built the card as a prototype. This brief asks whether that verdict holds in all six core sports. It does, with one twist.

**Verdict: the verdict transfers to all six sports. Use no picks-site feature to select, gate, veto or price legs in any sport. Build them only as display and audit fields, with three sport-specific corrections:**

1. **NHL lights run backwards.** A green light (perfect recent record on the leg's side) on an NHL points NO ceiling at 90c+ hit 88.5% against a 92.1% mid. A red light hit 97.8% against 92.0%. On NHL Dabble lines, green legs hit 50.9% against a builder probability of 66.7%. In NHL the card must show a warning on green NO legs, not a reassurance. Walk-forward, the reversed light still adds nothing (z +0.88), so it does not become a rule either.
2. **The `*PROT` deep link exists only in NBA and NFL.** NHL, NCAAF and MLB have no protected twin series, so those sports' cards cannot offer YES player props at all. NCAAB stays off live tickets.
3. **The devig question has no 90%+ subject in MLB.** The highest MLB closing moneyline in 6,352 games was 0.79. MLB and NHL 90%+ legs come from tails and alt lines, so the devig default that matters there is the tail formula (CLA-188), not a selector.

| # | Feature | NBA | NFL | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|---|
| 11 | Player-prop light | Reject (CLA-193: 17 of 18 WF rows worse than mid) | Reject (325 legs; Brier 0.121 ask vs 0.138 raw L20; WF worse) | **Reject, inverted** (green −3.7, red +5.8 vs mid at 90c+; WF null) | Not on placed slips (no NCAAB live legs) | No data, no `*PROT` | Beats only a crude rate baseline (z −3.5, weight 0.29); no market test possible |
| 11 | Tail-total light | Reject (WF z −0.2 to +1.2) | Reject (WF z −0.5 to +2.2) | Reject (no close on disk; WF null) | Reject (best WF z −1.75 of 20 rows) | Untestable (92 games) | Reject (WF z −0.5 to +2.5) |
| 11 | Dabble light | Reject (CLA-193: green 62.5% vs builder 62.4%) | Too few (40 graded) | **Reject, inverted** (green 50.9% vs builder 66.7%) | — | — | — |
| 9 | Edge and grade | Edge ≤ 1c; nothing to grade | No model column on disk | Within noise | Top grade is the worst set (80.6% vs 94.8% model) | — | No priced legs in the window |
| 10 | Fair-price "take" rule | No take legs | — | 13 legs | Take set hits 7–9 pp below pass set | — | — |
| 13 | Devig selector | Kalshi mid | Power at 90%+ | Tail formula | Power at 90%+ (proportional +3.0 pp low) | Too few favourites | No 90%+ moneylines exist |
| 12 | Deep link | `*PROT` twin required | `*PROT` twin required | No twin: no YES props | Not on live tickets | No twin | No twin |

Nothing in this brief is a candidate for promotion. Two new shadow items and one carried item are listed in section 10. None of them changes a live number.

Python and DuckDB were refused in this runner. Every number comes from single-line `jq` programs over sibling JSONL extracts. The Python in section 9.4 was never executed.

## 1. What the topic is, and how it was made testable across sports

The topic is a section heading holding five user-interface ideas. Following CLA-193, I read each idea as the leg-level decision a user would make from it, and tested that decision in each sport with priced or graded legs on disk:

| Item | Decision it implies | Cross-sport test here |
|---|---|---|
| 11 light, player props | "10 of 10 recently, so safer than its price" | NHL tracked points legs vs Kalshi mid; NFL placed legs vs ask; MLB starter strikeouts vs a walk-forward rate baseline |
| 11 light, game totals | "Both teams' last 10 games stayed under this alt total, so the NO Over is safe" | Six-sport game table: closing total, final, both teams' last 10 |
| 11 light, Dabble | "Green on Dabble means a likely hit" | NHL Dabble SOG and points legs vs the builder probability |
| 9, 10 edge, grade, fair price | "Bigger model edge means a better leg" | Reused from CLA-193 and CLA-555 by sport; football and MLB availability checked |
| 13 devig | "The method is a matter of taste" | Reused from CLA-188 and CLA-193; MLB moneyline range checked |
| 12 deep link | No hit-rate claim | `*PROT` twin availability by sport (Dec 26 registry) and standard-contract YES placements on protected dates |

## 2. Data, method and limits

**Terms.** *Anchor* is the probability a light must beat: the Kalshi mid on tight quotes (ask − bid ≤ 5c), the ask where the ledger has no bid, the Dabble builder probability on Dabble, and a walk-forward base rate where no market exists. *Gap* is realized hit rate minus anchor, in percentage points (pp). SE is clustered by date. *WF* means each date is scored with coefficients fit on strictly earlier dates only.

**Light rule (fixed before outcomes, from CLA-193).** For a player leg, take the player's earlier games, most recent first, and count the games that would have settled the leg as a win (YES: stat ≥ rung; NO: stat < rung). The rule needs 10 or more prior games.

- **green:** L5 = 5/5 and L10 = 10/10 and L20 rate ≥ 95%
- **red:** L10 ≤ 8/10 or L5 ≤ 3/5
- **yellow:** everything else

Dabble uses the public-site cut: green L10 ≥ 80%, red < 50%.

For a game total, the light is the share of both teams' last 10 games (up to 20) whose total would have won the leg. It comes in two versions:

- **site-style:** measured at the same absolute total
- **residual:** measured on each game's total minus that game's own close

Here green = 100%, yellow 85–99%, red < 85%.

**Tail-total legs.** For each game I define rungs at close + kσ (NO Over hits if total < rung) and close − kσ (NO Under, the over-floor, hits if total > rung), with k = 1.5 and 2. σ is the SD of total − close over strictly earlier games in the same sport. The base rate is the share of earlier games that cleared the same standardised rung, (count + 1)/(n + 2).

**Walk-forward test.** This is a linear model of y − anchor, refit before each date from running sums, with a small ridge (λ = 5 or 2) on non-intercept terms.

- **M0:** intercept plus the anchor (props) or plus the line in σ units (totals), so baseline miscalibration and line level are absorbed.
- **M1 to M3:** M0 plus one light feature.
- **Score:** the WF Brier difference against M0, with date-clustered z. A negative difference means the light helped.

**Panels.**

| Panel | Rows | Dates | Anchor |
|---|---:|---|---|
| NBA game totals 2026-27 | 1,044 leg-rows (261 games) | Oct 31 – Dec 25 | WF base rate |
| NCAAB game totals 2026-27 | 4,932 (1,233 games) | Nov – Dec 25 | WF base rate |
| NFL game totals 2010–2026 REG | 16,712 (4,178 games) | to Dec 23, 2026 | WF base rate |
| MLB game totals 2023–Aug 2025 | 24,584 (6,146 games) | | WF base rate |
| NHL game totals 2023-24 to 2026-27 | 17,308 (4,327 games) | | WF base rate (no close on disk) |
| NCAAF game totals 2026 | 368 (92 games) | Nov – Dec 26 | Too small |
| NHL tracked points legs, tight, 10+ prior games | 1,384 NO (5 YES) | Dec 3–21 (12 WF dates) | Kalshi mid |
| NFL placed prop legs, 10+ prior games | 325 (200 NO, 125 YES) | Nov 8 – Dec 26 | Ask |
| MLB starter strikeout rungs 3–9, baseline 0.80–0.97 | 30,514 | 2023–2025 (484 WF dates) | WF Poisson rate baseline |
| NHL Dabble SOG + points, 5+ prior games | 234 | Oct 28 – Dec (18 dates) | Builder `pf` |

**Limits.**

- MLB and NHL totals have no market anchor here. The MLB close is a sportsbook number in the source file and is used, but MLB player props have no market price on disk, and NHL totals have no close at all. In both cases a positive light result is a *necessary* condition (the light knows something a crude baseline does not), not evidence against a market.
- NFL placed legs: 325 legs on 6 WF-scoreable dates. NHL tracked legs: 12 WF dates. Neither can resolve a 1–2 pp effect.
- NCAAF: 311 games from Oct 27 on, so teams have at most a handful of prior games in the file. No NCAAF player-prop panel exists, and NCAAF has no `*PROT` series.
- The colour rules and grades were fixed before outcomes (inherited from CLA-193). The promotion criteria in section 10 were written after the tables, so treat them as new pre-registrations.
- No result for a game dated Dec 27, 2026 or later was read. NFL game rows stop at Dec 23 (week-16 holdout trap).

## 3. Per-sport transfer map

The brief asks, for each sport, for the analog, data availability, expected effect on leg hit probability, and a test plan. The "measured" column reports this brief's numbers. "Expected effect" is my forecast for future slates, given those numbers.

| Sport | Picks-site analog on our book | Data on disk | Measured here | Expected effect on leg hit probability | Test plan (forward) |
|---|---|---|---|---|---|
| **NBA** | L5/L10/L20 at the `*PROT` floor rung and at NO-ceiling rungs; two-team light on tail totals; Dabble L10 | Tracked legs with mid (13,215), placed legs, ESPN boxes, 344 games with close | CLA-193: light worse than mid in 17 of 18 WF rows; tail-total light WF z between −0.2 and +1.2 | ≤ 0.5 pp; zero for `*PROT` floors (green floors missed like red ones) | Keep S1 (rank-only) shadow; score `pick_card_shadow` against mid daily |
| **NFL** | Light at rec/rush-yard rungs (`*PROT` YES floors and NO ceilings); two-team light on alt totals | 325 placed legs with ask; 2010–2026 game closes; RB/WR/TE player-games 2020–2026 | Raw L20 Brier 0.138 vs ask 0.121 (NO); WF worse; `*PROT` YES 41/55 (74.5%) vs 85.6c ask, green 3/7 | ≤ 0 pp. A season is only 17 games, so L10 spans two seasons and role changes | Log the light on every NFL card; re-test at 300 placed NO legs; `*PROT` YES judged by price band, not light |
| **NHL** | Light at points/SOG NO-ceiling rungs; two-team light on NO Over 9.5-type tails; Dabble L10 | 2,136 tracked points legs with mid; 4,535 finals (no close); 245 Dabble legs | **Inverted**: green NO −3.7 pp, red NO +5.8 pp vs mid at 90c+; Dabble green −15.8 pp vs builder; WF null | Negative for green NO legs if used as reassurance; zero as a rule | Shadow S564-1 (inversion warning); score on 300 new green NO legs |
| **NCAAB** | Two-team light on totals (the only NCAAB use: no live NCAAB legs) | 2,233 lined games; CLA-193 tracked totals panel | Site-style green on NO Over 1.5σ +3.3 pp (SE 1.1) in the cell, but WF z −0.1; CLA-193 sign flip by half | 0 pp | None beyond CLA-193; research only (betting exclusion stands) |
| **NCAAF** | Two-team light on alt totals; player lights on rushing/receiving | 311 games, 92 scoreable; no player panel; no `*PROT` | Untestable | Unknown; prior from NFL ≈ 0 | Rebuild once 2027 regular-season games accumulate (8+ per team); bowls excluded (opt-outs) |
| **MLB** | L5/L10 at strikeout and outs rungs; two-team light on run-total tails | 6,352 games with close; starter K/PA 2023–2025; no Kalshi MLB props in window | Light beats a rate-only baseline (L20 WF z −2.9 NO, −3.5 YES; fitted weight 0.27–0.29); tail-total light WF null | Positive only as a model feature (recent workload, leash). Against a market K line, expected ≈ 0 | Shadow S564-2 from opening day 2027: L20 rung rate as a feature vs the MLB specialist model and vs the Kalshi mid |

## 4. Item 11: traffic lights across sports

### 4.1 Player props

**Raw lights are not probabilities anywhere.**

| Sport, side | Legs | Anchor | Perfect L10 legs: hit vs anchor | Perfect L20 legs: hit vs anchor | Brier: anchor / raw L20 / raw L10 |
|---|---:|---|---|---|---|
| NBA (CLA-193) | 12,228 | mid | 89.9% vs 89.1% (2,767) | 92.9% vs 92.0% (864) | 0.134 / 0.141 / 0.145 |
| NHL points NO | 1,384 | mid | 87.6% vs 89.1% (411) | 84.8% vs 90.5% (99) | 0.0993 / 0.1049 / 0.1116 |
| NFL NO | 200 | ask | 90.6% vs 91.3% (64) | 95.2% vs 89.4% (21) | 0.121 / 0.138 / 0.139 |
| NFL YES | 125 | ask | 68.4% vs 85.5% (19) | 66.7% vs 89.0% (3) | 0.156 / 0.204 / 0.200 |
| MLB K NO | 18,871 | rate baseline | 91.1% vs 91.8% (6,955) | 93.3% vs 93.1% (1,905) | 0.104 / 0.107 / 0.110 |
| MLB K YES | 11,643 | rate baseline | 89.3% vs 90.8% (3,858) | 92.0% vs 92.5% (1,188) | 0.120 / 0.123 / 0.126 |

A perfect recent record means 85–93%, never 100%. In every sport the raw rate has a worse Brier score than the anchor, and shorter windows are worse.

**Colour cells at anchor ≥ 0.80 and ≥ 0.90** (gap vs anchor, SE in brackets):

| Sport, side | Band | Green | Yellow | Red |
|---|---|---|---|---|
| NHL NO (mid) | ≥ 0.80 | −3.2 (2.6), n 272 | +1.6 (1.3), n 615 | **+4.8 (2.0), n 424** |
| NHL NO (mid) | ≥ 0.90 | −3.7 (2.7), n 165 | +0.7 (1.8), n 197 | **+5.8 (1.2), n 91** |
| NFL NO (ask) | ≥ 0.80 | −0.3 (3.2), n 49 | −1.2 (3.9), n 66 | −2.6 (3.4), n 44 |
| NFL NO (ask) | ≥ 0.90 | −3.8 (3.9), n 34 | +1.1 (3.6), n 42 | +1.1 (2.1), n 17 |
| NFL YES (ask) | ≥ 0.80 | −26.4 (19.7), n 10 | −2.1 (6.1), n 33 | −1.5 (4.2), n 36 |
| MLB K NO (base) | ≥ 0.80 | −0.4 (0.4), n 5,217 | −0.8 (0.4), n 8,519 | −2.5 (0.6), n 5,135 |
| MLB K NO (base) | ≥ 0.90 | −0.7 (0.4), n 4,052 | −1.3 (0.5), n 3,828 | −4.1 (1.2), n 903 |
| MLB K YES (base) | ≥ 0.80 | −0.8 (0.6), n 2,799 | −1.8 (0.5), n 5,180 | −4.2 (0.6), n 3,664 |
| MLB K YES (base) | ≥ 0.90 | −1.0 (0.6), n 1,985 | −2.5 (0.7), n 1,847 | −3.9 (1.5), n 461 |

NHL halves at ≥ 0.80 (12 dates split at the median date):

| NHL NO | First half | Second half |
|---|---|---|
| green | −7.6 (3.6), n 140 | +1.5 (2.1), n 132 |
| yellow | −0.4 (1.4), n 286 | +3.3 (1.6), n 329 |
| red | +5.3 (3.0), n 238 | +4.1 (2.1), n 186 |

Three different behaviours:

- **MLB behaves like the site claims.** Red is worse than green, green ≈ baseline. But the baseline is a naive season-rate Poisson model with no opponent, park or pitch-count information. It runs 1.2–2.3 pp high overall, and the light is picking up what it leaves out. A sportsbook K line already contains recent workload and form.
- **NFL is noise.** The samples are tiny and nothing clears one SE in a consistent direction.
- **NHL is backwards in both halves for red.** A player who recently cleared the rung often (red for a NO ceiling) went on to stay under it more often than the mid said. A player with a perfect run under the rung (green) broke through more often. This is the same contrast CLA-555 found as "zero-reach NO wrong sign" (−6.0 pp, G4 closed) and CLA-193 saw on placed NHL NO legs ("8-for-10 or worse 55 of 55"). Here it is shown on the tracked panel with full L5/L10/L20.

**Walk-forward (anchor ≥ 0.80):**

| Sport, side | Scored legs | Dates | M0 vs anchor | L20 rate vs M0 | Green vs M0 | Red vs M0 | Fitted weight on L20 − anchor (last fold) |
|---|---:|---:|---|---|---|---|---|
| MLB K NO | 18,648 | 484 | −0.00007 (z −0.8) | **−0.00042 (z −2.94)** | z −0.32 | z −0.77 | 0.27 |
| MLB K YES | 11,441 | 484 | −0.00048 (z −2.94) | **−0.00045 (z −3.50)** | z −0.80 | z −1.43 | 0.29 |
| NFL NO | 93 | 6 | +0.00016 (z 0.47) | +0.00058 (worse) | +0.00178 (worse) | +0.00160 (worse) | 0.02 |
| NHL points NO | 1,081 | 12 | −0.00019 (z −0.35) | +0.00021 (z 0.65, worse) | −0.00017 (z −0.27) | +0.00065 (z 0.88, worse) | −0.12 |

- **NHL.** The fitted weight on the NHL light is negative, which is the inversion. But using it out of sample still does not beat the bare mid. The in-sample red cell (+5.8 at 90c+) rests on 2 misses in 91 legs, and its date-clustered SE is understated, as in the CLA-550 trap for cells with almost no misses.
- **NFL.** Every light feature makes NFL worse.
- **MLB.** MLB is the only sport where the light adds WF information. Even there the optimal use is 72% shrinkage toward the baseline, and the baseline is not a market. Verdict for MLB: a candidate model feature, to be tested against a priced K line when the season opens (S564-2).

**Protected floors.** In NFL, the only other sport with `*PROT`, placed `*PROT` YES legs hit 41 of 55 (74.5%) against an 85.6c mean ask:

| Light | Legs | Hit |
|---|---:|---:|
| green | 7 | 3 (42.9%) |
| yellow | 22 | 18 (81.8%) |
| red | 26 | 20 (76.9%) |

As in NBA (green 64/73 against 94.1c on Dec 21–26), a green light does not protect a protected floor. CLA-555 found the same NFL `*PROT` YES shortfall against ask (−16.9 pp, 23 legs, z −1.55). The fix is the price band (CLA-184/CLA-296: `*PROT` YES needs 96c+), not the light.

### 4.2 Tail-total and alt-total boosters

These are the cells that matter for "independent extreme tail-total boosters" (for example, NHL NO Over 9.5). The table shows gaps vs the walk-forward base rate for the site-style light, at k = 1.5 and k = 2.

| Sport | k, side | All: hit vs base | Green | Yellow | Red |
|---|---|---|---|---|---|
| NBA | 1.5 NO Over | 94.6 vs 93.9 (261) | +6.1 (0.1), n 59 | −1.7 (2.2), n 165 | +3.4 (2.7), n 37 |
| NBA | 1.5 NO Under | 96.6 vs 92.2 | +3.7 (2.0), n 100 | +5.6 (1.3), n 146 | −4.0 (8.9), n 15 |
| NCAAB | 1.5 NO Over | 93.4 vs 93.1 (1,233) | **+3.3 (1.1), n 255** | −0.8 (0.9), n 713 | +0.4 (1.4), n 265 |
| NCAAB | 1.5 NO Under | 93.9 vs 93.5 | +0.5 (0.9), n 465 | +0.3 (1.0), n 626 | +0.9 (2.1), n 142 |
| NFL | 1.5 NO Over | 92.0 vs 91.4 (4,178) | +0.4 (1.1), n 652 | +0.6 (0.5), n 3,167 | +0.2 (1.4), n 359 |
| NFL | 1.5 NO Under | 95.0 vs 94.5 | +1.7 (0.5), n 1,367 | −0.3 (0.4), n 2,618 | +2.4 (1.2), n 193 |
| MLB | 1.5 NO Over | 91.5 vs 91.3 (6,146) | −0.2 (0.9), n 1,081 | +0.2 (0.4), n 4,335 | +0.6 (1.0), n 730 |
| MLB | 1.5 NO Under | 97.9 vs 97.8 | +0.6 (0.2), n 4,064 | −0.5 (0.4), n 1,972 | −4.1 (2.3), n 110 |
| NHL | 1.5 NO Over | 92.7 vs 92.7 (4,327) | +1.4 (0.7), n 993 | −0.4 (0.5), n 3,072 | −0.6 (1.7), n 262 |
| NHL | 2 NO Over | 95.2 vs 95.7 | −0.3 (0.5), n 1,690 | −0.7 (0.4), n 2,579 | −4.2 (3.7), n 58 |

Full k = 2 and residual-light cells are in `CLA-564_scripts/t1_total_light_cells.jsonl`. The residual light shows smaller and less orderly gaps. Its largest cell is NCAAB 1.5 NO Under red at −6.9 (SE 2.4, n 111), with yellow at +2.3, so it is not monotone.

Several cells look like a light effect but are line-level effects:

- **NFL 1.5 NO Under.** Both green and red sit above yellow. That is a U-shape, the signature of low-total and high-total games, not of team form.
- **MLB 1.5 NO Under green +0.6 (SE 0.2).** The rung is close − 1.5σ with one sport-wide σ. Low-total games have smaller run variance, and the absolute light tracks line level.
- **NHL green on NO Over (+1.4).** NHL has no close on disk, so the base is a league-wide line. "Both teams' last ten stayed under" just means low-scoring teams, which any real line would price.
- **NBA.** The base runs 4 pp low on NO Under because σ was estimated from 80 early-season games. M0's intercept absorbs that.

**Walk-forward, with line level controlled (ΔBrier vs M0, z):**

| Sport | 1.5 NO Over | 1.5 NO Under | 2 NO Over | 2 NO Under | Scored rows per cell |
|---|---|---|---|---|---|
| NBA site-style / residual | −0.16 / +0.21 | +1.17 / +1.85 | +0.56 / +1.03 | −0.21 / +0.18 | 161 |
| NCAAB | −0.10 / +0.54 | +1.05 / +0.18 | +0.49 / +0.62 | **−1.75** / +1.12 | 931 |
| NFL | +1.48 / +2.15 | +0.97 / −0.47 | +0.86 / +0.01 | +1.24 / +1.26 | 3,872 |
| MLB | +2.15 / +1.45 | +0.31 / +0.88 | +1.57 / +2.10 | −0.51 / +2.54 | 5,845 |
| NHL | −0.88 / −0.88 | +0.88 / +1.04 | +0.71 / +0.55 | −1.38 / −1.38 | 4,021 |

Negative z means the light improved on M0.

- **Site-style light:** 7 of 20 rows have negative z, none reaches −2, and the best is −1.75.
- **Residual light:** 3 of 20 rows have negative z.
- **Worse than M0 at z ≥ 2:** 1 site-style row and 3 residual rows.
- **Fitted coefficients:** 0.00 to 0.09. A coefficient of 1 would mean "trust the light".

The tail-total light has no forward value in any sport. This agrees with CLA-193's NCAAB sign flip and CLA-550's finding that tail-total NO edge (where it exists) comes from late-December pricing, not team history.

### 4.3 Dabble 16-leg accuracy

| Sport | Light | Legs | Raw L10 rate | Realized hit | Builder probability | Gap vs builder (SE) |
|---|---|---:|---:|---:|---:|---:|
| NBA (CLA-193) | green | 64 | 84.4% | 62.5% | 62.4% | +0.1 (9.3) |
| NBA (CLA-193) | red | 44 | 34.9% | 54.5% | 58.6% | −4.1 (11.6) |
| NHL | green | 53 | 84.2% | **50.9%** | 66.7% | −15.8 (9.5) |
| NHL | yellow | 151 | 61.4% | 60.9% | 64.1% | −3.1 (4.6) |
| NHL | red | 30 | 36.2% | 63.3% | 63.6% | −0.2 (11.5) |

By stat, NHL SOG green hit 8 of 21 (38.1%) against 67.9%, and points green hit 59.4% against 65.9%. Brier on all 234 NHL Dabble legs:

| Probability | Brier |
|---|---:|
| Builder | 0.2544 |
| Raw L10 | 0.2674 |
| 50/50 blend of the two | 0.2539 (difference within noise) |

For an exactly-16-leg slip of green NHL legs:

| Probability used | Chance all 16 hit |
|---|---:|
| Raw light, 84.2% | 6.4% |
| Builder, 66.7% | 0.15% |
| Realized, 50.9% | 0.002% |

In NHL, picking Dabble legs by green light would cost accuracy. NFL Dabble has 40 graded legs, mostly touchdowns and sacks, which is too few to tabulate.

## 5. Items 9 and 10: edge, grade and fair price by sport

These are reused results, which I checked against the stored files (CLA-193 sections 5–6; CLA-555 `t2_model90_by_sport.json`, `t1b_football_combo_legs.json`).

| Sport | Legs the model rates 90%+ while the mid is under 0.90 | Fitted WF weight on model − mid | Verdict |
|---|---|---|---|
| NCAAB | hit 85.4% / 86.5% against model 93.5% / 93.7% (z −4.66 / −3.54; 751 and 399 legs by half); at mid | 0 on every date (CLA-555) | Grade and take rule select the worst legs; price floor holds |
| NBA | hit 92.7% / 89.3% against mid 87.1% / 86.8% (164 and 150 legs; z +2.36 then +1.03) | Blend null (CLA-555, z −0.16) | Model rarely leaves the price; edge ≤ 1c, so there is nothing to grade |
| NHL | hit at mid (z −0.07, +0.11) | 0.12, within noise | Nothing to grade |
| NFL | No model column for placed legs on disk; vs ask, 384 legs −1.1 pp (z −0.62) | — | Card can show only ask, mid and light |
| NCAAF | 45 legs −4.1 pp vs ask (z −0.9) | — | Too small |
| MLB | No priced legs in the window (season ended) | — | Re-test in 2027 |

A fair-price "take" rule (ask at least 2 pp under the model) exists in practice only in NCAAB, and there the take set hits 7–9 pp less often than the pass set (CLA-193). After fees, the ask loses in all six sports (CLA-555). So in every sport the card's headline probability is min(model, mid), and a model 5 pp or more above the mid is a warning, not a recommendation.

## 6. Item 13: devig mode by sport

| Sport | Where 90%+ legs come from | Measured | Default |
|---|---|---|---|
| NBA, NCAAB, NHL (Kalshi quotes) | Props, totals, spreads | Mid calibrated within 0.3–0.8 pp at 90%+ (CLA-193, 9,812 legs); proportional +0.9 to +1.6 pp low | Kalshi mid |
| NCAAB (sportsbook moneyline) | Favourites | At proportional ≥ 0.90 (518): proportional +3.0, additive +1.7, power +0.7 pp | Power at 0.85+ |
| NFL (sportsbook moneyline) | Favourites | 52 at proportional ≥ 0.90: proportional +4.6, power +2.8 pp | Power at 0.85+ |
| NCAAF | Favourites | ≤ 30 above 0.90: too few | Power by analogy |
| MLB | Run-total tails and alt run lines only | Highest closing moneyline in 6,352 games = 0.79; no 90%+ moneyline exists | Tail formula (CLA-188 power devig on tails) |
| NHL (sportsbook) | Tail totals and alt puck lines | Not measured here | Tail formula |

A user-selectable devig mode would let a user pick a method that is 3–5 pp wrong on exactly the favourites this book buys. In MLB and NHL the selector would have no 90%+ moneyline to act on at all. Verdict: reject the selector in every sport. Store `devig_mode` per input type, as in CLA-193 §9.1.

## 7. Item 12: deep link and protected twins by sport

The Dec 26 series registry (`CLA-542_scripts/sport_registry_20261226.jsonl`) lists protected series only for NBA (assists, blocks, PRA, points, rebounds, steals, stocks; threes appear in the ledger as protected rows) and NFL (pass INT, pass TDs, pass yards, receptions, receiving yards, rush+rec yards, rush yards, TD).

Unique placed prop legs on Dec 21–26 (`CLA-295_scripts/wf_plc.jsonl`):

| Sport | `*PROT` YES | Standard-contract YES | NO ceilings |
|---|---:|---:|---:|
| NBA | 691 | 161 | 686 |
| NFL | 84 | 26 | 127 |
| NHL | 0 (no twin series) | 1 | 172 |

Consequences for the card:

- **NBA and NFL.** Every YES player prop card links to the `*PROT` twin. If no twin exists for a pregame YES prop, the card is not offered. The 161 NBA and 26 NFL standard-contract YES legs are an audit count, not a proven breach: CLA-193 could not tell live legs or rungs without a twin from the rest.
- **NHL, NCAAF, MLB.** No YES player prop can be offered on a Kalshi parlay, because the standing order makes `*PROT` mandatory on every YES player prop. Cards in these sports offer NO ceilings, game lines and tail totals only. That leaves NHL's useful card content in exactly the class where its light runs backwards (section 4.1).
- **NCAAB.** Cards are research display only, because NCAAB legs are excluded from live tickets.

## 8. What this means for the six priorities

- **Protected star floors (NBA, NFL only).** No picks-site feature improves them in either sport. Green-light `*PROT` floors failed at the same or a worse rate than others: NBA 87.7% vs 94.1c; NFL 3 of 7. Price band is the only working filter (96c+).
- **Right-tail breakouts / NO ceilings.** NBA green NO was +0.9 to +1.9 pp, never 2 SE (CLA-193). NHL green NO is negative (−3.7 at 90c+), and red NO is the better set, but neither survives WF. A site that shows green NHL NO legs as "safe" would mislead.
- **Independent extreme tail-total and spread boosters.** The two-team light has no WF value in any of five testable sports (best z −1.75 of 20). Do not filter boosters by team history. Keep the goalie, xG and referee screens that live code already uses, and CLA-550's late-December tail-total NO lead in shadow.
- **Dabble 16-leg accuracy.** NBA green = builder; NHL green is 16 pp worse than builder. A green-only 16-leg NHL slip is worse than a builder-ranked one.
- **Combo multiplier efficiency.** Untouched by any picks-site feature in any sport (CLA-193, CLA-542 keep ratio).
- **Pre-bet and post-mortem auditing.** This is the right home for every feature: descriptive fields beside min(model, mid), the NHL inversion warning, and the `*PROT` twin check on every NBA and NFL YES prop.

## 9. Specification

### 9.1 Feature definitions (additions to CLA-193 §9.1 and CLA-283 `pick_card.v2`)

| Field | Definition | Use |
|---|---|---|
| `anchor_src` | `kalshi_mid` if both quote sides exist, else `ask_only` | Audit; `ask_only` legs never qualify for a 90% slot |
| `light_mode` | NBA: `display_plus_shadow_rank_S1`; NHL: `display_with_inversion_warning`; NFL, NCAAB, NCAAF, MLB: `display_only` | Card rendering; never a gate |
| `inversion_warning` | sport = NHL and side = NO and light = green | Card shows "recent run under this line is not protective in NHL (S564-1)" |
| `prot_twin_available` | sport ∈ {NBA, NFL} | YES player props offered only if true and the twin ticker resolves |
| `offer_allowed` | not NCAAB, and (not a YES player prop, or (twin available and market class = `PROT_YES`)) | Card offered for live construction |
| `tail_light_abs`, `tail_light_res` | Share of both teams' last 10 games (up to 20) whose total would have won the tail leg, at the absolute rung / on total − close | Display on booster cards only; caption "history, not a probability" |
| `mlb_k_l20` | Starter's last-20 rung rate at the strikeout rung | S564-2 feature (2027 season), not shown as a probability |

Thresholds: quote width 5c; disagreement 5 pp; 90% floor on min(model, mid); 10 prior games for a player light (5 per team for a total light, 3 for NCAAF); NHL inversion warning on green NO only.

### 9.2 Card rules (all sports)

1. Order cards by `mid` descending among `qualifies_90` legs. Never by edge, grade or light, in any sport.
2. Print `leg_p` = min(model, mid). Print lights as counts ("9 of 10, 18 of 20") with the caption "history, not a probability". Never print them as a percentage beside `leg_p`.
3. In NHL, attach `inversion_warning` to green NO cards.
4. A YES player prop card exists only in NBA and NFL, and only as the `*PROT` twin. Protected Picks stays enabled on every Kalshi parlay.
5. If the safer rung on a player is at its exposure cap, the card is replaced by a card for a different player, never by a tighter rung on the same player.
6. NCAAB cards are research display only (no live NCAAB legs).
7. A Dabble slip view holds exactly 16 legs, and its joint probability comes from builder or `leg_p` values, never from lights.
8. Stakes are shown in dollars. Nothing here changes a stake.

### 9.3 Pseudocode

```
for leg in candidates(slate, sports = {NBA, NFL, NHL, NCAAB, NCAAF, MLB}):
    mid, width = quote_mid_width(leg)                 # None if one side missing
    anchor     = mid if mid is not None else leg.ask
    leg_p      = min(leg.model_p, anchor) if leg.model_p else anchor
    hist       = games_played_before(leg.entity, build_ts)       # most recent first
    l5, l10, l20 = side_hits(hist, leg.rung, leg.side, windows=(5, 10, 20))
    light      = colour(l5, l10, l20) if len(hist) >= 10 else None
    card       = base_fields(leg, mid, width, leg_p, l5, l10, l20, light)
    card.light_mode        = LIGHT_MODE[leg.sport]
    card.inversion_warning = leg.sport == "nhl" and leg.side == "no" and light == "green"
    card.prot_twin_available = leg.sport in {"nba", "nfl"}
    card.offer_allowed     = leg.sport != "ncaab" and (not is_yes_player_prop(leg)
                              or (card.prot_twin_available and leg.market_class == "PROT_YES"))
    card.qualifies_90      = leg_p >= 0.90 and width is not None and width <= 0.05
    shadow.write(card)                                 # schema cla564.xsport_card.v1
```

The executable stage is `CLA-564_scripts/stage_xsport_card.jq`. It was run inline on 282 rows (NHL Dec 21 tracked points legs, NFL Dec 21–26 placed legs), giving `shadow_xsport_card_demo.jsonl`:

- 21 rows qualified for a 90% slot, and 20 of them hit.
- 12 NHL rows carried the inversion warning; those green NHL NO legs hit 10 of 12 (83.3%) against a mean `leg_p` of 91.7%.
- 20 NFL standard-contract YES rows were marked `offer_allowed: false`.

### 9.4 Prototype Python (not executed: Python was refused in this runner)

```python
from dataclasses import dataclass, asdict
from typing import Optional, Sequence

LIGHT_MODE = {"nba": "display_plus_shadow_rank_S1", "nhl": "display_with_inversion_warning",
              "nfl": "display_only", "ncaab": "display_only", "ncaaf": "display_only", "mlb": "display_only"}
PROT_SPORTS = {"nba", "nfl"}
CORE = set(LIGHT_MODE)

def side_hits(hist: Sequence[float], rung: float, side: str, w: int) -> tuple[int, int]:
    xs = list(hist[:w])
    wins = sum(1 for x in xs if (x >= rung if side == "yes" else x < rung))
    return wins, len(xs)

def colour(l5, l10, l20) -> Optional[str]:
    (h5, n5), (h10, n10), (h20, n20) = l5, l10, l20
    if n10 < 10:
        return None
    if h5 == 5 and h10 == 10 and h20 / n20 >= 0.95:
        return "green"
    if h10 <= 8 or h5 <= 3:
        return "red"
    return "yellow"

@dataclass
class Card:
    schema: str; build_ts: str; sp: str; market_class: str; ticker: str; side: str
    ask: Optional[float]; bid: Optional[float]; mid: Optional[float]; width_c: Optional[int]
    anchor_src: str; model_p: Optional[float]; leg_p: Optional[float]; light: Optional[str]
    light_mode: str; inversion_warning: bool; prot_twin_available: bool; offer_allowed: bool
    qualifies_90: bool; l5: str; l10: str; l20: str

def build_card(leg: dict, hist: Sequence[float], build_ts: str) -> Card:
    sp = leg["sp"]
    if sp not in CORE:
        raise ValueError("sport outside the six core sports")
    ask, bid = leg.get("ask"), leg.get("bid")
    mid = (ask + bid) / 2 if ask is not None and bid is not None else None
    width = round((ask - bid) * 100) if mid is not None else None
    anchor = mid if mid is not None else ask
    mp = leg.get("model_p")
    leg_p = min(mp, anchor) if (mp is not None and anchor is not None) else anchor
    l5, l10, l20 = (side_hits(hist, leg["rung"], leg["side"], w) for w in (5, 10, 20))
    col = colour(l5, l10, l20)
    is_yes_prop = leg["market_class"] in ("STD_YES", "PROT_YES")
    twin = sp in PROT_SPORTS
    return Card("cla564.xsport_card.v1", build_ts, sp, leg["market_class"], leg["ticker"], leg["side"],
                ask, bid, mid, width, "kalshi_mid" if mid is not None else "ask_only", mp, leg_p, col,
                LIGHT_MODE[sp], sp == "nhl" and leg["side"] == "no" and col == "green", twin,
                sp != "ncaab" and (not is_yes_prop or (twin and leg["market_class"] == "PROT_YES")),
                leg_p is not None and leg_p >= 0.90 and width is not None and width <= 5,
                f"{l5[0]}/{l5[1]}", f"{l10[0]}/{l10[1]}", f"{l20[0]}/{l20[1]}")

def _selftest():
    c = build_card({"sp": "nhl", "market_class": "NO_CEILING", "ticker": "T", "side": "no", "ask": 0.93,
                    "bid": 0.91, "model_p": 0.95, "rung": 2}, [0, 1, 0, 1, 1, 0, 0, 1, 0, 1, 0, 0], "ts")
    assert c.light == "green" and c.inversion_warning and c.qualifies_90 and abs(c.leg_p - 0.92) < 1e-9
    y = build_card({"sp": "nhl", "market_class": "STD_YES", "ticker": "T", "side": "yes", "ask": 0.95,
                    "bid": 0.94, "model_p": None, "rung": 1}, [1] * 12, "ts")
    assert not y.offer_allowed
    b = build_card({"sp": "ncaab", "market_class": "TAIL_TOTAL", "ticker": "T", "side": "no", "ask": 0.95,
                    "bid": 0.94, "model_p": None, "rung": 160}, [140] * 12, "ts")
    assert not b.offer_allowed
    return "ok"

if __name__ == "__main__":
    print(_selftest())
```

### 9.5 Shadow-output schema `cla564.xsport_card.v1`

One JSON line per candidate leg per build. Proposed path: `research/claude_architect/shadow/xsport_card_shadow.jsonl` (the directory does not exist yet).

| Field | Type | Notes |
|---|---|---|
| `schema`, `build_ts` | string, ISO time | Lights use only games before `build_ts` |
| `sp` | string | One of the six core sports only |
| `market_class` | `PROT_YES`, `STD_YES`, `NO_CEILING`, `TAIL_TOTAL`, `SPREAD`, `ML` | |
| `ticker`, `side` | string | Placement ticker (`*PROT` twin for YES props in NBA/NFL) |
| `ask`, `bid`, `mid`, `width_c`, `anchor_src` | number, string | |
| `model_p`, `leg_p`, `disagreement` | number | `leg_p` = min(model, anchor) |
| `flag_wide`, `flag_no_bid`, `flag_disagree`, `flag_price_floor`, `qualifies_90` | bool | |
| `l5`, `l10`, `l20`, `light`, `light_mode`, `light_caption` | string | Display only |
| `inversion_warning` | bool | NHL green NO |
| `prot_required`, `prot_twin_available`, `offer_allowed` | bool | |
| `devig_mode` | string | `kalshi_mid`, `power` (book two-way ≥ 0.85), `additive` |
| `result`, `settled_ts` | 0/1, ISO time | Filled at settlement |

## 10. Promotion criteria and multiple-testing ledger

Promotion needs a forward t ≥ 3.0 and Blaine's sign-off (standing order). Nothing here is near that bar.

| ID | Candidate | Stage | Promote when | Drop when |
|---|---|---|---|---|
| S564-1 | NHL inversion warning: green NO points/SOG legs as a haircut or veto | Shadow (display warning only) | 300+ new green NHL NO legs at mid ≥ 0.85 on 20+ dates: gap vs mid ≤ −3 pp with date-clustered t ≤ −3.0, **and** a WF Brier gain over the mid with t ≥ 3.0 | Gap within ±1.5 pp after 300 legs, or WF Brier not better |
| S564-2 | MLB starter last-20 rung rate as a model feature | Shadow from opening day 2027 | Against the Kalshi mid (not the rate baseline), WF ΔBrier < 0 with t ≥ 3.0 over 1,000+ legs and both halves the same sign | WF ΔBrier ≥ 0 after 1,000 legs |
| S1 (CLA-193) | NBA rank-by-light among already-qualifying legs | Shadow, unchanged | As in CLA-193 §10 | As in CLA-193 §10 |
| — | Light as gate, veto or probability in any sport; tail-total team light; edge/grade ranking; fair-price take rule; devig selector | Rejected | Not eligible without new evidence | |

**Multiple-testing ledger for this brief** (to add to the program's ledger). Versions tested:

| Family | Tests |
|---|---:|
| Tail-total light, WF: 5 sports × 2 k × 2 sides × 2 light versions | 40 |
| Player-prop light, WF: 4 sport-side groups × 3 features | 12 |
| Dabble NHL blend | 1 |
| **Total primary WF tests** | **53** |

Colour cells (about 90) are descriptive and were not used for selection. At 53 tests, chance alone gives about 2.7 results with |z| ≥ 2. Observed in the helpful direction: 2, both MLB against a non-market baseline. Observed in the harmful direction: 5. That is consistent with no transferable effect.

The holdout stays untouched: no Dec 27+ results were opened. The NFL week-16 games (Dec 24–28) were excluded from game-total rows.

## 11. Maya's red-team notes

1. **Baseline strength decides the MLB "win".** The rate baseline omits opponent K%, park, umpire and leash. Any recent-form proxy beats it. The specialist model (`research/mlb_specialist/`) and a priced line are the real controls, and neither is per-row on disk for 2023–2025. Hence S564-2 is pre-registered against the mid only.
2. **The NHL inversion rests on 12 dates and a handful of misses.** The 90c+ red cell has 2 misses in 91 legs, so its SE is understated. The first-half green cell (−7.6) carries most of the green deficit, and the second half is +1.5. The direction is consistent with four cuts: CLA-193 (placed legs), CLA-555 (zero-reach), CLA-560 (85c+: red +3.2 ± 1.9, green −1.7 ± 2.1, null in both halves) and this tracked panel plus Dabble. Note that CLA-560 and this brief use overlapping Dec 3–21 tracked legs, so they are not independent. The magnitude is not established, and WF says the mid already does as well.
3. **Line-level confounding of the absolute tail light.** Sport-wide σ makes low-total games look safer on NO Under rungs, and the absolute light tracks the total level. I added line level (σ units) to M0. The residual light, which removes the line by construction, does no better.
4. **The NHL total "base" is not a price.** Without a closing NHL total on disk, every NHL total-light cell measures team scoring level. A real line prices that, so NHL total-light gains here are an upper bound. CLA-560's `nhl_espn_lines.jsonl` holds 139 lined NHL games (from Nov 27), which is too few for a walk-forward σ with a 200-game burn-in. Re-run the NHL rows once 500+ lined games exist. CLA-560 also found that the live NHL total SD of 2.2 over-claims NO Over 9.5 (93.1% claimed, 87.2% hit). That is a pricing correction for boosters, separate from any light.
5. **Join coverage.** NFL legs matched 424 of 467 to a player (rookies and QB-only series are excluded); NHL tracked legs 2,136 of 2,136; NHL Dabble 236 of 245. The unmatched legs are excluded, not imputed.
6. **No sport-specific threshold tuning.** The colour rules are CLA-193's, unchanged. I did not search for a better cut in any sport.

## 12. Not tested

- NCAAF player lights (no panel), NFL Dabble (40 legs), MLB Kalshi props (none in window), NHL SOG lights on the tracked universe (the tracked panel carries KXNHLPTS only).
- Sharp-book weighting on props: compressed parquet only, as in CLA-193.
- NHL and NBA sportsbook moneyline devig at 90%+: not extracted here.
- Card wording and thesis text: not measurable.

## 13. Reproduction

Everything is in `research/claude_architect/reports/CLA-564_scripts/` (see its `README.md` for inputs, programs, golden values and traps):

| File | Rows | Contents |
|---|---:|---|
| `g_nba/ncaab/nfl/ncaaf/mlb/nhl.jsonl` | 344 / 2,233 / 4,399 / 311 / 6,352 / 4,535 | Unified game rows |
| `lights_total_6sp.jsonl` | 64,948 | Tail-total legs with base rate and both lights |
| `t1_total_light_cells.jsonl`, `t2_total_light_wf.jsonl` | 20 / 20 | Cells and WF scores |
| `nhl_pts_lights.jsonl`, `nfl_prop_lights.jsonl`, `mlb_k_lights.jsonl` | 2,136 / 467 / 30,514 | Prop legs with L5/L10/L20 |
| `props_xs.jsonl` | 32,228 | Unified prop rows with colour |
| `t3_prop_light_cells.jsonl`, `t4_prop_light_wf.jsonl` | 5 / 4 | Cells and WF scores |
| `dabble_nhl_lights.jsonl` | 245 | NHL Dabble legs with lights |
| `stage_xsport_card.jq`, `shadow_xsport_card_demo.jsonl` | — / 282 | Shadow stage and demo output |

### Appendix A: tail-total light builder (as run; one line)

```
jq -s -c 'def sig($s): if $s.n > 1 then (($s.s2/$s.n) - (($s.s1/$s.n)|.*.) | sqrt) else null end; group_by(.sp) | .[] | (if .[0].sp == "nba" or .[0].sp == "ncaaf" then 80 else 200 end) as $B | (if .[0].sp == "ncaaf" then 3 else 5 end) as $MG | sort_by(.d) | group_by(.d) | reduce .[] as $day ({n:0,s1:0,s2:0,nT:0,sT:0,nz:0,c:{o1:0,o2:0,u1:0,u2:0},tm:{},out:[]}; . as $S | (sig($S)) as $sg | ($day | map(. as $g | (if $g.L == null then (if $S.nT > 0 then $S.sT/$S.nT else null end) else $g.L end) as $Lp | . + {Lp:$Lp})) as $dd | (if ($sg != null and $S.n >= $B) then [ $dd[] as $g | (($S.tm[$g.h|tostring]) // []) as $ph | (($S.tm[$g.a|tostring]) // []) as $pa | select(($ph|length) >= $MG and ($pa|length) >= $MG and $g.Lp != null) | ($ph + $pa) as $P | ($P|length) as $np | ([1.5,2][]) as $k | (if $k == 1.5 then "1" else "2" end) as $kt | ($g.Lp + $k*$sg) as $Ro | ($g.Lp - $k*$sg) as $Ru | ({sp:$g.sp,d:$g.d,k:$k,sd:"O",L:$g.Lp,sg:$sg,y:(if $g.T < $Ro then 1 else 0 end),b:(($S.c["o"+$kt]+1)/($S.nz+2)),la:($P|map(select(.T < $Ro))|length/$np),lr:($P|map(select(.r < $k*$sg))|length/$np),np:$np}, {sp:$g.sp,d:$g.d,k:$k,sd:"U",L:$g.Lp,sg:$sg,y:(if $g.T > $Ru then 1 else 0 end),b:(($S.c["u"+$kt]+1)/($S.nz+2)),la:($P|map(select(.T > $Ru))|length/$np),lr:($P|map(select(.r > (0 - $k*$sg)))|length/$np),np:$np}) ] else [] end) as $o | .out += $o | reduce $dd[] as $g (.; (if $g.Lp != null then ($g.T - $g.Lp) else null end) as $r | (if $r != null then (.n += 1 | .s1 += $r | .s2 += ($r*$r)) else . end) | .nT += 1 | .sT += $g.T | (if ($r != null and $sg != null) then ($r/$sg) as $z | .nz += 1 | .c.o1 += (if $z < 1.5 then 1 else 0 end) | .c.o2 += (if $z < 2 then 1 else 0 end) | .c.u1 += (if $z > (0 - 1.5) then 1 else 0 end) | .c.u2 += (if $z > (0 - 2) then 1 else 0 end) else . end) | (if $r != null then (.tm[$g.h|tostring] = ((((.tm[$g.h|tostring]) // []) + [{T:$g.T, r:$r}]) | .[-10:]) | .tm[$g.a|tostring] = ((((.tm[$g.a|tostring]) // []) + [{T:$g.T, r:$r}]) | .[-10:])) else . end))) | .out[]' g_nba.jsonl g_ncaab.jsonl g_nfl.jsonl g_mlb.jsonl g_nhl.jsonl g_ncaaf.jsonl > lights_total_6sp.jsonl
```

(As run, the six game files were piped in with `cat` using absolute paths.) The WF test programs (`t2`, `t4`) use the `gj` helper in the scripts README with design rows `[1, L/σ, la − b, lr − b]` for totals and `[1, anchor, L20 − anchor, green, red]` for props.

No database was opened, no production file was edited, no order or RFQ was sent, and nothing was committed or pushed.
