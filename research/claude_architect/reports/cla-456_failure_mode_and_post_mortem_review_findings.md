# CLA-456 — Failure-Mode and Post-Mortem Review: "Findings" (GB-145 RFQ Findings, §3)

Worker 6, Claude Architect. Written December 27, 2026, 10:42–11:10 PM PT. Research only: no orders, no RFQs, no database, no production code touched. All numbers come from inline `jq` over saved JSONL extracts (the runner refuses `python3`). The holdout stays sealed: nothing graded on or after December 27, 2026 was opened. Every ticket and leg below was placed and graded between September 23 and December 26, 2026.

---

## 0. Summary

**What the topic is.** "Findings" is a section heading, not a hypothesis. The auto-replenisher turns each heading of a discovery note into a brief. This one is `### Findings` in `research/discovery/all_sport_booster_universe.md` §3 (GB-145, the Dec 26 live RFQ multiplier experiments). That section lists six claims:

- **F1:** independent legs are paid at full odds.
- **F2:** same-game legs get haircut.
- **F3:** 99–100c legs can drive away the best maker.
- **F4:** makers behave very differently from one another.
- **F5:** tick rounding matters little.
- **F6:** caveats.

This report is the post-mortem version: on 561 settled real Kalshi combo tickets, which losses do these claims explain, and which fixes would have raised ticket hit rates? Every counterfactual counts both sides: misses removed and winners passed up.

**Headline results (my reading of the data):**

1. **Tickets were not lost one leg at a time.** Of 561 graded tickets, 10 won. The settlement join agrees on all 561. Of the 551 losers, 403 had four or more misses and only 40 missed by exactly one leg. No single-leg rule can rescue most of the losses.
2. **Every winner was short.** All 8 priced winners filled at $0.219 or more (5x or shorter). The 284 tickets posted above 5x staked $973.21 and won 0 times, against 4.41 wins implied by their fill prices (Poisson P(0) = 0.012). Tickets at 100x+ staked $665.77 for 0 wins. Their ask product implied 0.19 wins against 0.58 implied by price, so the fills cost about 3x fair. This is the dominant failure, and it is a ticket-construction failure (length and dollar floor), not a leg-accuracy failure. GB-145 F1 ("independent legs paid at full odds") holds only on short tickets.
3. **F2 (same-game) is not a hit-rate failure.** Same-game added legs at 90–97c hit 92.5% against a 92.3c ask: +0.2 pp, SE 0.6, n = 1,627 unique legs, 35 dates. Same-game legs at 90c+, dropped from every priced ticket, would have rescued 5 tickets against 5.23 expected at the ask: exactly as priced. A same-game veto mostly throws away winners: dropping every added leg removes 10,250 hits to remove 1,921 misses. Its apparent dollar gain comes from shortening tickets, and an ask-matched placebo drop gets most of it (§4.3).
4. **F3 (near-certain legs) is a real but already-dated failure.** Standard (non-`*PROT`) YES player floors at 97c+ hit 42 of 47: 89.4% against 97.7c, −8.3 pp, SE 2.6, all on or before Nov 30. Five tickets were lost only because of a 97c+ leg, against 0.25 expected at the ask. Conditional on every other leg hitting, 5 of 8 were killed against 1.16 expected (z ≈ 4.0). That is $340.60 of payout forgone. But it is 4 distinct legs on 3 dates. `*PROT` YES at 97c+ went 65 of 65 (Dec 16–26), and other 97c+ legs went 180 of 187 (−1.3 pp, SE 1.0). Passed-winner cost of dropping all 97c+ legs: $2.43 of $50.51 on the priced winners.
5. **Leg reuse amplified the near-misses.** Of the 40 one-miss tickets, 8 were killed by just 3 legs placed on several tickets:
   - Giannis Antetokounmpo 8+ reb `*PROT` at 90c: 4 tickets on Dec 25.
   - B. Miller 2+ reb at 97c: 2 tickets on Nov 2.
   - Pachiuwa 9–10 pts: 2 tickets on Oct 31.

   Together that is $464.73 of forgone payout.
6. **The walk-forward fix that helps is a class-shrunk leg probability, not a GB-145 rule.** The leg probability is `p_adj = ask + trailing class gap × n/(n+200)`, using only earlier dates. At 90c+ it improves Brier by 0.00053 (date-clustered SE 0.00026; 23 of 35 test dates better) on 5,914 test ticket-legs. Legs with the gate ON hit 86.9% against a 90.0c ask; legs with it OFF hit 84.9% against 86.1c. The gain comes almost entirely from the `*PROT` 85–96c cell (the CLA-394 G1 regime gate). The gate did **not** catch the 97c+ standard-floor failure in time: it fired on one date, after the damage.

**Fixes I recommend for shadow testing** (none are live; Blaine's sign-off is needed for any promotion):

- **X1:** a κ-efficiency seat test with the class-shrunk probability.
- **X2:** cap reuse of the same leg across a wave.
- **X3:** price the ticket at its dollar floor and keep the posted multiple near the rung (no "free" legs past it).
- **X4:** no same-game hit-rate veto; same-game stays a price-only re-quote check.
- **X5:** keep the `*PROT` 85–96c regime gate.

Exact definitions are in §7, pseudocode and Python in §8, the shadow schema in §9 and promotion criteria in §10.

---

## 1. Topic mapping: what "Findings" refers to

`research/claude_architect/auto_replenish.py` makes one brief per heading of a discovery note. Earlier workers documented this trap: CLA-183 and CLA-177 both noted that "Findings" is the heading of GB-145 §3. The sibling briefs CLA-455 ("Marginal effect of adding one leg (best quote)") and CLA-457 ("Practical rule from the experiments") are the neighbouring headings of the same section. The six GB-145 findings, turned into post-mortem questions:

| GB-145 finding | Post-mortem question on settled tickets | Section |
|---|---|---|
| F1 Independent legs paid at ~full standalone odds | Did long tickets of independent legs get paid fairly, and did they win as priced? | §3, §4.5 |
| F2 Same-game legs haircut 92–96%, sometimes lower the quote | Did same-game added legs miss more than their price? Would dropping them have raised hit rates net of passed winners? | §4.1–4.3 |
| F3 99–100c legs can drive away the best maker | Did near-certain legs cost tickets (misses) or payout (passed winners)? | §4.4 |
| F4 Maker behaviour varies; always take the best quote | Did real fills take the best quote? | §4.6 (cited) |
| F5 Tick rounding immaterial at ~0.75 prices | Did tick/dollar-floor effects cost real tickets? | §4.5 |
| F6 One base, one evening; directional only | Do F1–F5 replicate across slates? | throughout |

---

## 2. Data and methods

**Ticket-leg table.** `research/claude_architect/reports/CLA-206_scripts/tl2.jsonl`: 18,202 graded ticket-legs from 561 fully graded real Kalshi combo tickets, Sep 23 – Dec 26, 2026. It was built by CLA-175/CLA-206 from `data/real_kalshi_combos.jsonl` (the Dec 26 regrade is included). Each row carries:

- ticket fields: stake, contracts, fill price;
- leg fields: market, side, ask at placement (`a`), outcome (`y`), sport, series, game;
- `k`: legs from the same game on the ticket;
- `rg`: rank inside the game by ask;
- `st`: `solo` / `first` / `added` (added = a same-game leg that is not the highest-ask leg of its game);
- `c7`: class (`prot_yes`, `prop_yes`, `prop_no`, `game_total`, `team_total`, `spread`, `moneyline`).

Voided legs are not in the table, so a ticket wins if and only if all its graded legs hit.

**Validation.** I joined the 620 settlement rows in `data/real_kalshi_combos.jsonl` on the ticket key. `win == (misses == 0)` agrees with the settlement `won` flag on all 561 tickets (551 false, 10 true). Three Dec 15 winners show revenue $0 (sold before settlement). I value every winner at its contract count, its hold-to-settlement value, on both sides of every counterfactual.

**Filters.**
- One `cwbb` (women's college basketball) ticket-leg set is out of scope and dropped.
- The leg-level standard filter (same as CLA-177/206) is `a != null and 0.03 < a < 0.995`: 14,675 ticket-legs, or 8,062 unique `[market, side]` legs.
- Unique-leg statistics take the earliest ticket for each leg, so a leg placed on several tickets counts once.

**Pricing counterfactual tickets.** A rule drops a set of legs from a ticket. The new fill price is the CLA-266 dollar-floor model, keeping the ticket's own residual:

- `P' = A_keep + (P − A)` when `P ≥ A`, else `A_keep · P/A`;
- round up to the $0.0001 tick below $0.01 and the $0.001 tick above;
- new contracts `= contracts · cost(P)/cost(P')` with `cost(x) = x·(1 + 0.07·(1 − x))`.

Here `A` is the product of the asks and `P` the actual fill price. Only the 186 tickets with every leg priced, a fill price and a contract count can be priced. Counts are reported on all 561.

**Two-sided accounting.** For each rule:

- **Missed legs removed:** dropped misses.
- **Passed winners:** dropped hits, plus the payout lost on tickets that won anyway.
- **Rescued tickets:** losers whose remaining legs all hit, with the expected number under the ask, `Σ A_keep·(1 − A_drop)`.
- **Conditional kill test:** among tickets whose kept legs all hit, how many had a dropped leg miss, against `Σ (1 − A_drop)`. This removes the luck of the kept legs.
- **Placebo:** drop the same number of legs, chosen from the non-target legs closest in ask to the dropped legs' mean. This separates "this class is bad" from "shorter tickets win more".

**Walk-forward gate.** For each placement date d, a cell's trailing gap is the mean of `y − a` over unique legs placed before d. The gate is ON when trailing n ≥ 30 and the gap is ≤ −2.5 pp. `p_adj = clip(a + gap·n/(n+200), 0.01, 0.995)`. The test window is Nov 1 – Dec 26. Brier differences are clustered by date.

**Errors.** Hit-minus-ask standard errors are clustered by date: `SE = sqrt(Σ_d (Σ_i e_i − m)²)/N`.

Programs and outputs are in `research/claude_architect/reports/CLA-456_scripts/` (see its `README.md`).

---

## 3. Failure census

### 3.1 How far from winning were the losers?

| Misses on the ticket | Tickets |
|---|---|
| 0 (won) | 10 |
| 1 | 40 |
| 2 | 49 |
| 3 | 59 |
| 4+ | 403 |

There were 3,094 misses across the 551 losers. 73% of losing tickets missed four or more legs, so for most losses no leg-level rule makes a difference. The only tickets where a one-leg fix matters are the 40 one-miss tickets and, at most, the 49 two-miss tickets.

### 3.2 Wins against price, by fill price

302 tickets have a recorded fill price; the other 259 tickets lack it. "Ask-implied" uses the subset with every leg priced.

| Fill price (posted) | Tickets | Wins | Wins implied by fill price | Wins implied by ask product (priced n) | Stake | Payout | Median legs |
|---|---|---|---|---|---|---|---|
| ≥ $0.20 (≤ 5x) | 18 | **8** | 6.77 | 4.40 (14) | $60.20 | $192.86 | 15 |
| $0.04–0.20 (5–25x) | 32 | 0 | 2.79 | 1.87 (28) | $83.59 | $0 | 20 |
| $0.01–0.04 (25–100x) | 55 | 0 | 1.04 | 0.56 (41) | $223.85 | $0 | 28 |
| $0.002–0.01 (100–500x) | 102 | 0 | 0.47 | 0.16 (52) | $408.03 | $0 | 20 |
| < $0.002 (500x+) | 95 | 0 | 0.11 | 0.03 (51) | $257.74 | $0 | 33 |

- **Short tickets won as priced, or better:** 8 wins against 6.77.
- **Long tickets won nothing:** 0 wins against 4.41 implied (P(0) = 0.012).
- **The ask product implies far fewer wins than the price** on the long rows: 0.19 against 0.58 at 100x+. Those fills paid about 3x fair. That is the dollar floor of CLA-266/CLA-302 (`P ≈ A + f`, with f about $0.0016 per contract), not a same-game haircut.
- **A small per-leg gap compounds.** The pooled leg gap is −1.2 pp (85.0% against 86.2c, SE 0.5). That is a per-leg ratio of 0.986, which compounds to 0.76 over 20 legs and 0.66 over 30. On long tickets the compounding and the floor together explain the shortfall without any single rogue leg.

**Bearing on GB-145 F1.** "Independent legs are paid at essentially full standalone odds" was measured on a 4-leg, 1.3x base. On real fills it holds below about 20x (CLA-175: product of asks predicts fills under 25x, median error 3.9%). Above that the floor dominates, so adding more independent legs past roughly 20x is paid well below face. F1 does not transfer to the 100x–1000x rungs.

### 3.3 The 40 one-leg-away tickets

From `CLA-456_scripts/near_miss_tickets.jsonl`.

| Class of the single miss | Tickets |
|---|---|
| Standard YES player floor (priced) | 17 (5 of them at 97c+) |
| Player NO ceiling | 8 |
| `*PROT` YES under 96c | 5 (4 are one leg: Giannis 8+ reb, Dec 25) |
| NCAAB (now excluded live) | 3 |
| Game total | 2 |
| Team total | 1 |
| Unpriced (moneyline/spread/assists/std YES) | 4 |

**By stage:** 22 of the single misses were same-game added legs, 9 first legs and 9 solo legs. Added legs are 55% of these single misses, against 67% of all ticket-legs and 62% of all misses. Same-game added legs are **under**-represented among the decisive misses.

**By period:** 22 of the 40 tickets were placed on or before Nov 30, 9 on Dec 1–15 and 9 on Dec 16–26.

**Leg reuse:** 40 tickets, 35 distinct missed legs. Three legs killed 8 tickets:

| Leg | Tickets killed | Payout forgone |
|---|---|---|
| `KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8` (90c) | 4 | $30.81 |
| `KXNBAREB-26NOV02DETCHA-CHABMILLER24-2` (97c) | 2 | $32.65 |
| `KXNBAPTS-26OCT31SACMEM-SACPACHIUWA9-10` (70c) | 2 | $401.27 |

**Two-miss tickets (49):**
- 54 of their 98 misses were player NO ceilings. The standing order already bans "player NO ceiling traps".
- 17 were standard YES floors and 3 were NCAAB.
- By stage pair: added+added 25, added+first 10, solo+solo 8.

---

## 4. Post-mortem by GB-145 finding

### 4.1 F2, hit-rate side: same-game added legs against first/solo legs (unique legs)

From `CLA-456_scripts/p5_unique_leg_classes.json`: 8,062 unique legs. Date-clustered SE in brackets.

| Class | n | Misses | Hit | Ask | Hit − ask, pp |
|---|---|---|---|---|---|
| Same-game added, 90–97c (non-NCAAB, non-`*PROT`<96) | 1,627 | 122 | 92.5 | 92.3 | **+0.2 (0.6)** |
| First/solo, 90–97c | 700 | 39 | 94.4 | 92.9 | +1.6 (0.6) |
| Same-game added, 80–90c | 2,298 | 369 | 83.9 | 85.2 | −1.2 (0.7) |
| First/solo, 80–90c | 635 | 77 | 87.9 | 85.0 | +2.9 (1.4) |
| `*PROT` YES 85–96c | 500 | 76 | 84.8 | 90.1 | **−5.3 (0.5)**, 7 dates |
| NCAAB under 97c | 674 | 118 | 82.5 | 85.3 | −2.8 (1.6) |
| Standard YES floor 97c+ | 47 | 5 | 89.4 | 97.7 | **−8.3 (2.6)**, 8 dates, all ≤ Nov 30 |
| `*PROT` YES 97c+ | 65 | 0 | 100 | 98.0 | +2.0 (0.1), 4 dates, Dec 16–26 |
| Other 97c+ (NO, team-level) | 187 | 7 | 96.3 | 97.6 | −1.3 (1.0) |
| Under 80c | 1,329 | 395 | 70.3 | 69.6 | +0.6 (1.2) |

Same-game added legs at 90–97c are on price in every period:

| Period | n | Hit − ask, pp |
|---|---|---|
| Up to Nov 30 | 566 | +1.0 (1.1) |
| Dec 1–15 | 371 | −0.7 (1.3) |
| Dec 16–26 | 690 | −0.0 (0.8) |

First/solo legs run +1 to +2 pp above price in each period (see §11.2), so the first-minus-added gap at 90–97c is about 1.4 pp (z ≈ 1.6). My reading is that this is the builder's selection: the first leg is the highest-ask leg in its game block. It is not evidence that same-game legs are mispriced.

**Ticket-leg weighting tells a different story, and it is a reuse artefact.** Weighted by ticket-leg rows, same-game added legs at 90–97c ran −2.0 pp (SE 0.7, n 3,849) against −0.0 for first/solo. Excluding `*PROT` and NCAAB at 90c+, added runs −0.2 (0.7, n 3,008) against +1.1 (1.0, n 1,232). The gap at ticket level comes from a few bad `*PROT`/NCAAB legs copied onto many tickets, not from same-game structure.

### 4.2 F2: two-sided counterfactual "drop same-game legs"

All 561 tickets, counts (`CLA-456_scripts/p3_rules_placebo.jsonl`, `p4_conditional_kill.jsonl` and the R0–R5 pass in the README):

| Rule | Tickets affected | Legs dropped | Dropped misses | Dropped hits (passed winners) | Wins after (was 10) |
|---|---|---|---|---|---|
| R1 drop every same-game added leg | 471 | 12,171 | 1,921 | **10,250** | 177 |
| R1b same, but keep `*PROT` | 455 | 9,946 | 1,532 | 8,414 | 120 |
| R2 drop asks ≥ 98.5c | 25 | 167 | 4 | 163 | 11 |
| R2b drop asks ≥ 97c | 75 | 560 | 17 | 543 | 15 |
| R3 drop `*PROT` YES < 96c | 89 | 1,901 | 350 | 1,551 | 34 |
| R4 drop NCAAB | 130 | 1,323 | 213 | 1,110 | 15 |
| R5 = R1 ∪ R3 | 471 | 12,405 | 1,950 | 10,455 | 181 |

"Wins after" is a mechanical result: R1 cuts the median ticket to one leg per game, so almost any rule that removes two-thirds of the legs produces more winning tickets. The test of whether the rule is right is whether the dropped legs missed **more than their price implies**. That is in the next table.

### 4.3 Is the drop worth it? Expected against observed, plus placebo

Run on the 186 fully priced tickets (stake $402.95; actual payout $50.51; payout valued at the ask $272.89).

| Rule | Rescued obs | Rescued exp at ask (SD) | Conditional: killed obs / exp (z) | Payout under rule | Placebo payout | Value at ask: rule / placebo |
|---|---|---|---|---|---|---|
| R1 same-game added | 76 | 64.2 (8.0) | 158 / 152.3 (2.05) | $528.88 | $491.41* | $384.86 / $307.18* |
| R1b same-game added, non-`*PROT` | 65 | 54.4 (7.4) | 105 / 101.7 (1.33) | $485.75 | $491.41* | $363.23 / $306.54* |
| R1c same-game added at 90c+ | **5** | **5.23 (2.3)** | 19 / 14.2 (2.72) | $116.45 | $112.29 | $302.22 / $299.79 |
| R1d same-game added under 90c | — | — | 74 / 71.7 (1.10) | — | — | — |
| R2 asks ≥ 98.5c | 1 | 0.01 (0.07) | 1 / 0.01 | $166.93 | $50.47 | $272.56 / $271.44 |
| R2b asks ≥ 97c | **5** | **0.25 (0.5)** | **5 / 1.16 (3.98)** | $336.04 | $46.94 | $274.07 / $276.98 |
| R2c standard YES floor ≥ 97c | — | — | 4 / 0.49 (5.39) | — | — | — |
| R3 `*PROT` YES < 96c | 9 | 7.26 (2.7) | 24 / 20.1 (2.76) | $119.06 | $50.47 | $288.56 / $273.11 |
| R4 NCAAB | 1 | 0.62 (0.8) | 5 / 4.4 (0.77) | $51.69 | $55.01 | $273.75 / $271.01 |

\* For R1/R1b only 38 of 168 affected tickets had enough non-target legs for a full ask-matched placebo, so that placebo is a lower bound on what shortening alone buys.

**How I read this table:**

- **Same-game legs (R1, R1b, R1c).** They missed about as priced. R1c rescues exactly the expected number (5 against 5.23). R1's 76 against 64.2 is z ≈ 1.5. The conditional z of 2.0–2.7 is inflated by the same legs appearing on many tickets (leg reuse) and rests on 11–34 dates. The payout and value gains of R1 are mostly the dollar-floor effect of shorter tickets: the partial placebo recovers $491 of the $529 payout. GB-145 F2's accuracy-free conclusion stands. The price haircut it measured (92–96% credit) was not seen on real fills either: CLA-177's per-same-game-leg coefficient on 219 real fills was 0.0006 (SE 0.0024). **A same-game veto would not have raised leg hit rates.** It only makes tickets shorter, and the right lever for that is the rung and floor rule (X3).
- **Near-certain legs (R2b).** This is the one rule with a clear excess: 5 rescues against 0.25 expected, and conditionally 5 against 1.16. The dollar swing ($50.51 to $336.04) is realized luck on top of a real but tiny-sample class failure (§4.4). At the ask the rule is neutral: $274.07 against $272.89 actual.
- **`*PROT` YES under 96c (R3).** It rescues 9 against 7.26 expected and 24 against 20.1 conditionally (all on 4 dates in the Dec 16–26 regime). It agrees with CLA-210/CLA-394.
- **NCAAB (R4).** Too few priced NCAAB tickets to say more here; it is already excluded live.

### 4.4 F3: near-certain legs, missed legs against passed winners

The five tickets lost only to a 97c+ leg:

| Placed | Legs / games | Fill | Payout forgone | Decisive miss |
|---|---|---|---|---|
| Oct 28 | 42 / 3 | $0.019 | $122.54 | LAL A. Reaves 2+ ast, YES, 99c, first |
| Nov 2 | 38 / 11 | $0.069 | $18.91 | CHA B. Miller 2+ reb, YES, 97c, first |
| Nov 2 | 37 / 11 | $0.079 | $16.52 | CHA D. Schroder 2+ ast, YES, 97c, first |
| Nov 2 | 33 / 11 | $0.095 | $13.74 | CHA B. Miller 2+ reb, YES, 97c, solo |
| Nov 15 | 56 / 9 | $0.0163 | $168.89 | JAC P. Washington NO 150+ rec yds, 97c, added |

- **Missed-leg side.** The five tickets add up to $340.60 forgone. Four of the five decisive misses are standard (non-protected) YES floors at the lowest rung (2+ rebounds, 2+ assists). Those are minutes-risk legs that fail on early exits and short nights. Three of the five came from one Nov 2 game (DET@CHA). These are 4 distinct legs on 3 dates.
- **Passed-winner side.** Dropping every 97c+ leg (R2b) would have dropped 543 hitting ticket-legs. On the 5 priced winners it cuts payout from $50.51 to $48.08 (−$2.43, −4.8%). Dropping only standard YES floors at 97c+ (R2c) costs $0.16. Two of the 10 winners (Nov 21) carried 6–7 legs at 97c+ each and won.
- **Current relevance.** No standard YES floor at 97c+ was placed after Nov 30, because the *PROT mandate moved YES props to protected series. `*PROT` 97c+ went 65 of 65 on Dec 16–26. CLA-394 found protected and standard YES floors hit identically within the same games (+0.4 pp, SE 5.2), and found Nov YES floors at 96c+ went 45 of 48. So the 65 of 65 is most likely a good regime, not proof that protection fixes near-certain floors. The class is small and regime-dependent. Treat it with a shrunk class probability (X1), not a hard ban.

**Bearing on GB-145 F3.** F3 claims a 99–100c leg costs payout when the best maker declines. The placed-ticket record cannot test maker absence: 202 of 219 test fills log fewer than two quotes (CLA-206). What it does show is a different cost of near-certain legs. Each one adds only 1–3% of payout, so a 3 pp miss excess makes it cost about 2–4x what it adds. In κ terms, a 97c leg hitting 89.4% has κ = ln 0.894 / ln 0.97 = 3.7, against 1.0 for a calibrated leg. That is the efficiency measure X1 ranks by.

### 4.5 F5 and the multiplier: tick and dollar floor on real tickets

- GB-145 F5 ("no meaningful tick cliff at ~0.75 prices") is right for its 1.3x base. It is wrong for the rungs actually placed:
  - Fills below $0.01 sit on a $0.0001 grid, so one tick is 4.2% of price at the median fill (CLA-177).
  - The CLA-302 cap `1/f` binds above about 500x: three Dec 27 multi-sport 1000X tickets posted 21,000–38,000x and each filled at 526.3x.
- The post-mortem cost shows up in §3.2: $973.21 staked above 5x for zero wins. The leg-level sub-tick flag (CLA-206 R2) is not a usable fix. In `CLA-206_scripts/replay.jsonl`:

- 16 losers had every miss inside flagged legs, but those tickets had nearly every leg flagged (all legs on 15 of 16; 65 of 75 on the other).
- No one-miss ticket's decisive miss was a flagged leg (`one_miss_in_sub = 0`).
- Flagged legs hit 86.8% against an 89.1c ask (1,677 legs). Trimming to the rung (CLA-206) saved 0 losing tickets but raised expected wins by 12%.
- **Fix X3.** Choose the shortest leg set that reaches the rung after the floor, and do not post far past the rung.

### 4.6 F4 (maker behaviour) and F6 (caveats)

- **F4.** On real fills, 21 of 22 fills that logged several quotes took the best one. The GB-145 reference maker `3bfc7aa4` appears on none of the 20 real fills that record a maker (CLA-177). There is nothing more to post-mortem without multi-quote logs. The practical rule "read all quotes, take the best" already holds. The fix is logging: X6 in §7 records every quote and maker id, so F3/F4 can be tested later.
- **F6.** The caveat holds. Of the five claims, only F1 at short length and the "same-game costs nothing in accuracy" half of F2 replicate on 561 tickets. F2's price haircut, F3's maker mechanism and F5's tick claim either do not transfer to long tickets or cannot be tested from fills.

---

## 5. Walk-forward class gate (the fix that generalises)

Cells are the classes of §4.1. Training uses only unique legs placed before the test date; the test window is Nov 1 – Dec 26 (13,831 test ticket-legs on 37 dates). Output: `CLA-456_scripts/wf_gate_rows.jsonl`.

| Measure | Value |
|---|---|
| Brier, all test legs: ask → `p_adj` | 0.11962 → 0.11952 |
| Brier at 90c+ (5,914 legs): ask → `p_adj` | 0.07783 → 0.07731 |
| Brier gain at 90c+, date-clustered | **+0.00053 (SE 0.00026), 23 of 35 dates better** |
| Gate ON legs | 1,328; 174 misses; hit 86.9% against ask 90.0c; 8 dates |
| Gate OFF legs | 12,503; hit 84.9% against ask 86.1c |
| ON cells | `*PROT` 85–96c: 939 legs, 84.9 vs 90.7 (4 dates); NCAAB: 293 legs, 89.8 vs 85.0 (3 dates, wrong-signed); other 97c+: 92 legs, 97.8 vs 98.1 (1 date); standard YES 97c+: 4 legs (1 date) |
| Ticket effect of dropping ON legs | 94 tickets affected, 0 winners touched; 11 rescued against 6.21 expected; conditional killed 11 of 11 against 7.73 (ask) and 8.38 (`p_adj`) |

**Reading:**

- The gate's value is the `*PROT` 85–96c regime cell, the same signal as CLA-394 G1.
- It fired wrongly on NCAAB for 3 dates. NCAAB is excluded live anyway.
- It caught the standard 97c+ floor failure too late, because the class never reached n = 30 before the misses happened. A class this small needs a structural prior (X1 uses a Beta prior) rather than a count threshold.

---

## 6. Which fixes would have raised ticket hit rates?

Ranked by evidence. All are shadow proposals.

| Fix | Mechanism it addresses | Post-mortem evidence | Passed-winner cost | Verdict |
|---|---|---|---|---|
| X3 Rung and floor sizing (shortest leg set reaching the rung after the floor) | §3.2: 0 of 284 tickets above 5x won; fills about 3x fair at 100x+ | Largest dollar effect; CLA-206 trim raised expected wins 12% | Fewer legs, so a lower posted multiple at the same rung | **Strongest; already partly specified (CLA-302 `rung_plan`)** |
| X5 `*PROT` YES 85–96c regime gate | −5.3 pp (SE 0.5); 5 of 40 one-miss tickets | WF Brier +0.00053 (SE 0.00026); 11 rescued against 6.2 | 1,551 hits dropped (R3) | Keep in shadow; matches CLA-394 G1 |
| X2 Leg reuse cap (same `[market, side]` on ≤ 2 tickets per wave, ≤ 3 per slate) | 3 legs killed 8 of 40 one-miss tickets | Correlated ticket losses; matches CLA-410/424 | Spreads risk, does not change mean | Adopt in shadow |
| X1 κ seat test with class-shrunk p (§7) | Near-certain floors (κ ≈ 3.7 on 97c+ standard YES) | R2b: 5 against 0.25 rescues; conditional z ≈ 4.0 (3 dates) | R2b −$2.43 on winners; R2c −$0.16 | Shadow; small n |
| X4 No same-game hit-rate veto | F2 | Added 90–97c +0.2 pp (SE 0.6); R1c 5 against 5.23 | R1 would drop 10,250 hits | **Do not veto**; keep the price-only re-quote check |
| NCAAB exclusion (already live) | −2.8 pp (SE 1.6) | 3 of 40 one-miss tickets | — | Already in force |

---

## 7. Exact feature definitions and thresholds

All features are computed at placement time from information available then.

- `stage`: `solo` if `k == 1`; else `first` if the leg has the highest ask among the ticket's legs from that game (ties broken by ticker); else `added`.
- `cls`, the leg class used for trailing rates (first match wins):
  1. `std_yes_prop_97plus`: YES, non-PROT player prop, `ask ≥ 0.97`
  2. `prot_yes_97plus`: `*PROT` YES, `ask ≥ 0.97`
  3. `other_97plus`: anything else at `ask ≥ 0.97`
  4. `prot_yes_85_96`: `*PROT` YES, `0.85 ≤ ask < 0.96`
  5. `ncaab_lt97`: NCAAB (research only; excluded live)
  6. `added_90_97` / `first_solo_90_97`: `ask ≥ 0.90` by stage
  7. `added_80_90` / `first_solo_80_90`: `ask ≥ 0.80` by stage
  8. `lt80`
- `trail_n(cls, d)`, `trail_gap(cls, d)`: count and mean of `y − ask` over **unique** legs of that class whose earliest placement date is before `d`.
- `p_adj = clip(ask + trail_gap · trail_n/(trail_n + 200), 0.01, 0.995)`.
- `gate_on = trail_n ≥ 30 and trail_gap ≤ −0.025`.
- **X1 class prior for the near-certain classes** (classes 1–3): `p_nc = (hits + α)/(n + α + β)` with the prior `Beta(α = 19, β = 1)` (mean 0.95, about 20 pseudo-legs). Use `p_seat = min(mid, p_adj, p_nc)`.
- **κ seat efficiency:** `κ = ln(p_seat)/ln(ask)`. A leg is a candidate only if `κ ≤ 1.25`. Rank candidates by κ, lowest first (consistent with the CLA-356–391 κ rank).
  - Check: a 97c standard floor at `p_nc = (42 + 19)/(47 + 20) = 0.910` (Beta-updated with 42/47) gives κ = ln 0.910 / ln 0.97 = 3.1 and is rejected.
  - Check: a 98c `*PROT` floor after 65 of 65 has `p_nc = 84/85 = 0.988`, but `p_seat = min(mid, …)` is capped by its mid of about 0.975, so κ = ln 0.975 / ln 0.98 = 1.253. That fails by a hair.

  At 97c+, κ is dominated by the half-spread: a 1c-wide quote alone moves κ by about 0.25. So the 1.25 threshold is an open shadow parameter for the near-certain classes. Log κ both with and without the mid cap and decide from forward data.
  - Check: a 92c leg at p = 0.92 gives κ = 1.0 and passes.
- **X2 reuse:** `reuse_wave = number of tickets in the current wave holding the same [market, side]`; the cap is 2. `reuse_slate` cap is 3. On a cap hit, switch to a different player; never take a tighter rung on the same player (standing order).
- **X3 rung plan:** `P_pred = A + f_wf`, with `f_wf` the walk-forward median of `P − A` on earlier fills at 20x+ posted (CLA-266; about $0.0015–0.0016). Choose the minimum-κ leg set whose `1/(P_pred·(1 + 0.07(1 − P_pred)))` reaches the rung target, and stop adding legs there. Reject a rung target above `0.95/f_wf` (the CLA-302 cap).
- **X4 same-game:** no hit-rate penalty. Keep GB-145's price check: after adding a same-game leg, re-quote, and drop the leg if the best quote falls (`best_after < best_before`).
- **X6 logging:** record every quote in each RFQ (maker id, price, timestamp) on the ticket receipt.

---

## 8. Pseudocode and prototype Python (unexecuted)

`python3` is refused in this runner, so the code below was **not executed**. The jq programs in the README are the reference implementation of every number in this report.

```python
# cla456_shadow.py  (prototype, research only, never places or quotes)
import math
from collections import defaultdict

PRIOR_A, PRIOR_B = 19.0, 1.0          # near-certain class prior, mean 0.95
KAPPA_MAX = 1.25
GATE_N, GATE_GAP, SHRINK = 30, -0.025, 200
REUSE_WAVE_CAP, REUSE_SLATE_CAP = 2, 3

def stage(leg, ticket_legs):
    same = [l for l in ticket_legs if l["game"] == leg["game"]]
    if len(same) == 1:
        return "solo"
    top = sorted(same, key=lambda l: (-(l["ask"] or 0), l["ticker"]))[0]
    return "first" if top["ticker"] == leg["ticker"] else "added"

def cls(leg, st):
    a, ser, side, sp = leg["ask"], leg["series"], leg["side"], leg["sport"]
    prot = "PROT" in ser
    prop_yes = side == "yes" and not any(t in ser for t in ("TOTAL", "SPREAD", "GAME", "1H", "RACE", "WINMARGIN"))
    if a >= 0.97 and prop_yes and not prot: return "std_yes_prop_97plus"
    if a >= 0.97 and prot and side == "yes": return "prot_yes_97plus"
    if a >= 0.97: return "other_97plus"
    if prot and side == "yes" and 0.85 <= a < 0.96: return "prot_yes_85_96"
    if sp == "cbb": return "ncaab_lt97"
    if a >= 0.90: return "added_90_97" if st == "added" else "first_solo_90_97"
    if a >= 0.80: return "added_80_90" if st == "added" else "first_solo_80_90"
    return "lt80"

class Trailing:
    """Unique-leg trailing class stats; feed only legs settled before the slate date."""
    def __init__(self):
        self.n = defaultdict(int); self.gap = defaultdict(float); self.hits = defaultdict(int)
    def add(self, c, ask, y):
        self.n[c] += 1; self.gap[c] += (y - ask); self.hits[c] += y
    def p_adj(self, c, ask):
        n = self.n[c]
        g = self.gap[c] / n if n else 0.0
        return min(max(ask + g * n / (n + SHRINK), 0.01), 0.995), (n >= GATE_N and g <= GATE_GAP)
    def p_nc(self, c):
        return (self.hits[c] + PRIOR_A) / (self.n[c] + PRIOR_A + PRIOR_B)

def seat(leg, st, trail, mid):
    c = cls(leg, st)
    p_adj, gate_on = trail.p_adj(c, leg["ask"])
    p = min(mid if mid is not None else leg["ask"], p_adj)
    if c.endswith("97plus"):
        p = min(p, trail.p_nc(c))
    kappa = math.log(p) / math.log(leg["ask"]) if leg["ask"] < 1 else float("inf")
    return {"cls": c, "p_adj": p_adj, "p_seat": p, "kappa": kappa, "gate_on": gate_on,
            "seat_ok": (kappa <= KAPPA_MAX) and not gate_on}

def ticket_price(asks, f_wf):
    A = math.prod(asks)
    p = A + f_wf
    p = math.ceil(p / 1e-4) * 1e-4 if p < 0.01 else math.ceil(p / 1e-3) * 1e-3
    return min(p, 0.99)

def build_to_rung(cands, target, f_wf, reuse_wave, reuse_slate):
    """cands: legs with seat() fields; picks lowest-kappa legs until the floor-priced multiple reaches target."""
    if target > 0.95 / f_wf:
        return None, "TARGET_ABOVE_FLOOR_CAP"
    chosen, games_used = [], set()
    for leg in sorted(cands, key=lambda l: l["kappa"]):
        if not leg["seat_ok"]:
            continue
        key = (leg["ticker"], leg["side"])
        if reuse_wave[key] >= REUSE_WAVE_CAP or reuse_slate[key] >= REUSE_SLATE_CAP:
            continue  # switch player: the next candidate is another leg, never a tighter rung on this player
        chosen.append(leg)
        P = ticket_price([l["ask"] for l in chosen], f_wf)
        if 1.0 / (P * (1 + 0.07 * (1 - P))) >= target:
            return chosen, "OK"
    return chosen, "RUNG_NOT_REACHED"
```

**Post-mortem pass** (run nightly on newly graded tickets, released dates only):

```
for ticket in graded_tickets(date):
    misses = [l for l in ticket.legs if l.y == 0]
    record nm = len(misses); if nm <= 2: write near-miss row with cls, stage, reuse count, payout forgone
    for rule in RULES:                      # R1..R5, X1 seat, gate
        D = legs dropped by rule; K = rest
        rescued_exp += prod(K.ask) * (1 - prod(D.ask)); rescued_obs += all(K.y) and not all(D.y)
        if all(K.y): cond_exp += 1 - prod(D.ask); cond_obs += not all(D.y)
        passed_winner_cost += payout(ticket) - payout_after_drop(ticket, D) if ticket.won
```

---

## 9. Shadow-output schema

Write `research/claude_architect/reports/CLA-456_scripts/shadow/<slate_date>_legs.jsonl` and `<slate_date>_tickets.jsonl`. These are research files only; the live placer reads neither.

**Leg row:**

```json
{"slate_date":"2026-12-28","ts_pt":"...","ticket_label":"D28_250X","leg_ticker":"...","side":"yes",
 "series":"KXNBAPTSPROT","sport":"NBA","game":"26DEC28XXXYYY","ask":0.95,"bid":0.93,"mid":0.94,
 "stage":"added","k_same_game":2,"rg":2,"cls":"prot_yes_85_96",
 "trail_n":512,"trail_gap":-0.053,"p_adj":0.9087,"p_nc":null,"p_seat":0.9087,"kappa":1.87,
 "gate_on":true,"seat_ok":false,"reuse_wave":1,"reuse_slate":2,
 "shadow_action":"drop|keep|switch_player","reason_codes":["GATE_PROT_85_96","KAPPA_GT_1_25"],
 "y":null}
```

**Ticket row:**

```json
{"slate_date":"2026-12-28","ticket_label":"D28_250X","n_legs":14,"n_games":9,"posted":312.4,
 "A":0.0032,"f_wf":0.0016,"P_pred":0.0048,"P_fill":null,"target":250,"target_cap_ok":true,
 "joint_ask":0.0032,"joint_p_seat":0.0021,"shadow_n_legs":11,"shadow_joint_p_seat":0.0049,
 "shadow_P_pred":0.0050,"shadow_mult":196.1,"rescue_exp":null,"won":null,"payout":null}
```

`y`, `won` and `payout` are filled only by the nightly grader, and only for dates Blaine has released from the holdout.

---

## 10. Promotion criteria

Nothing here goes live without Blaine's explicit yes.

1. **Paper first.** Score X1/X2/X3/X5 on single contracts and paper tickets only. The Dec 27+ holdout stays untouched until Blaine releases it. Then one untouched holdout slate block is kept back for a final check.
2. **Forward evidence.** On at least 10 new graded slates:
   - Leg level: shadow-dropped legs must hit below their ask with a date-clustered t ≥ 3.0 on the forward block.
   - Leg level: `p_seat` must beat the ask in Brier at 90c+ with t ≥ 3.0.
   - Ticket level: the conditional kill test must show `killed_obs − killed_exp ≥ 3·SD`.
   - Ticket level: passed-winner payout cost must be under 10% of the payout on rescued tickets, both valued at hold-to-settlement.
3. **A test that can fail.** Each criterion compares against the ask, or against `prod(ask)` for tickets, not against a bar set above the ask. A calibrated class must therefore fail it, which avoids the CLA-206 trap.
4. **X3 specifically.** Rung attainment (`fill multiple / target ≥ 0.95`) must reach ≥ 80% of targeted tickets forward, and expected wins at the ask must rise by ≥ 10% against the actual build on the same slates.
5. **Multiple testing.** Count every version below in the ledger; promotion t-stats are Bonferroni-adjusted for at least 12 versions (t ≥ 3.0 nominal already exceeds the about 2.9 needed at α = 0.05/12 two-sided).

**Multiple-testing ledger entries for this brief (12 versions):**

- R1, R1b, R1c, R1d, R2, R2b, R2c, R3, R4, R5;
- the ask-matched placebo;
- the walk-forward gate (one configuration: n ≥ 30, gap ≤ −2.5 pp, shrink 200).

No version was tuned. All thresholds come from GB-145, CLA-394 or CLA-266 and were set before this run.

---

## 11. Limitations

- **Pricing coverage.** Only 186 of 561 tickets are fully priced, so the dollar columns rest on a third of the tickets. Counts use all 561.
- **Independence.** Expected rescues assume independent legs. Same-player and ladder legs correlate at about 0.18 (CLA-175), and leg reuse across tickets clusters outcomes. Conditional z-values are therefore optimistic, most of all for R1, whose conditional test runs on 165 tickets with heavy reuse.
- **R2b's excess** is 4 legs on 3 dates. It is consistent with CLA-394's Nov 45/48, but it is small.
- **The `*PROT` gap** is a Dec 16–26 regime (5–7 dates). Walk-forward, the gate only ever trains and tests inside that regime.
- **Maker behaviour and quote counts** (F3/F4) cannot be post-mortemed from fills that log one quote.
- **Dabble.** There are no Dabble slips in this ticket table. For Dabble 16-leg slips the relevant pair correlations are:
  - same player: +0.369;
  - same event, other player: +0.027;
  - other event, same date: +0.046 (all on the 893-leg CLA-088 table, via CLA-206).

  So the Dabble rule is: no same-player pairs; same-event legs on different players are fine. Rank by mid; mid ≥ 0.965 hits about 95% (CLA-393). Slips stay exactly 16 legs.
- **Scope.** Sport scope is NBA, NFL, NHL, NCAAB, NCAAF and MLB only; the one `cwbb` ticket-leg set was dropped. No soccer, tennis or UFC rows appear in the ticket table. GB-145's EPL RFQ legs are not used.

### 11.1 Checks against earlier briefs

| Quantity | This run | Earlier |
|---|---|---|
| Graded tickets / ticket-legs | 561 / 18,202 | CLA-175/206: 561 / 18,202 |
| Unique legs, standard filter | 8,062 | CLA-206: 8,062 |
| Stage gap at 90c+ outside `*PROT` (ticket-leg) | added −0.2 vs first/solo +1.1 (non-NCAAB) | CLA-206: −0.1 (SE 0.7), all sports |
| `*PROT` 85–96c | −5.3 pp (unique) | CLA-394: −4.9 pp (Dec 21–26) |

### 11.2 First/solo legs at 90–97c by period

| Period | n | Hit − ask, pp |
|---|---|---|
| Up to Nov 30 | 263 | +2.2 (1.0) |
| Dec 1–15 | 159 | +0.9 (0.8) |
| Dec 16–26 | 278 | +1.4 (1.3) |

---

## 12. Reproducibility

Everything is in `research/claude_architect/reports/CLA-456_scripts/`; `README.md` holds every program body verbatim.

| File | Content |
|---|---|
| `tk.jsonl` | 561 ticket rows (misses, stage counts, A, fill, stake, contracts) |
| `settle.jsonl` | 620 settlement rows (ticket key, won, revenue) |
| `near_miss_tickets.jsonl` | 89 one- and two-miss tickets with miss class and stage |
| `p3_rules_placebo.jsonl` | rule counterfactuals on 186 priced tickets with expected rescues and placebo |
| `p4_conditional_kill.jsonl` | conditional kill tests |
| `p5_unique_leg_classes.json` | unique-leg class calibration, by class and by period |
| `wf_gate_rows.jsonl` | 14,490 ticket-legs with the walk-forward class gate and `p_adj` |
