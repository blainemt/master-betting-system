# CLA-077 — Game-Script Aligned Stacking: Positive-Synergy Leg Pairings

Claude Architect, Worker 7. Written 2026-12-26 (PT). Research and specification only. No production code was edited, no database was opened, no RFQ was created or accepted, and nothing was committed.

## 0. Bottom line

1. **At booster-grade prices, independent legs are strictly better than every same-game pairing measured here.** "Credit" is the share of a leg's standalone odds that the combo quote actually pays; the RFQ sample put it at 92–96% for same-game additions and about 100% for other games. A same-game addition has to raise the joint hit probability by 4.2% to 8.7% (relative) to pay for a 96% to 92% credit. The best pairing with both legs near 88–90% (NHL team-total NO plus a same-team points NO) raises it by 3.9%. The NBA pairings raise it by 0.6% to 2.6%.
2. **There is a hard ceiling that no amount of correlation can beat.** Two legs that each hit with probability p can gain at most 1/p − 1 from perfect dependence. If both legs are at or above the credit (92–96%), the pairing cannot break even. In the RFQ sample, 7 of the 8 same-game additions priced at 96¢ or more *lowered* the best quote.
3. **Two of the three scripts in the brief are weaker than they sound, and one is partly backwards.** The "miss ratio" below is how often the player leg misses when the script leg hits, divided by its usual miss rate. Below 1 the legs win together; above 1 they fight.
   - *Blowout favorite + stars' NO ceilings.* When the favorite wins or covers, the favorite's own scorers bust their NO ceilings **more** often, not less (miss ratio 1.17–1.26 on real Kalshi legs; −8.0 ± 2.8 points). The synergy only exists for the **underdog's** scorer, and for true blowouts, which are 15–25% events and cannot be booster legs.
   - *Slow-grind total NO + scoring NOs.* The dependence is real and strong at the closing total (miss ratio 0.36–0.60). It fades quickly toward the tail rungs that are priced 90¢ and up (0.91–0.95 at closing total + 20).
   - *NHL low-event + points NO.* This is the strongest of the three. The player's **own team total** is a better script leg than the game total (miss ratio 0.72 against 0.81–0.83 at an 89% leg). The opponent's goals carry no information.
4. **Where a positive pairing does justify the haircut:** the added leg must be priced at about 88¢ or lower, the script leg must be a 60–80% event rather than a 90%+ event (or the added leg must be at 80¢ or lower), and the live credit must be 95–96% or better. Three cells qualify on today's numbers (§6, rule P3). None of them is a high-hit-probability pairing, so none belongs in the hit-probability-first builder. They stay in shadow until the NHL same-game credit has been measured; the RFQ sample has no NHL same-game observation.
5. **The more useful output is the veto list.** Four common same-game combinations are negatively aligned: they pay the haircut *and* hit less often than independent legs would (§6, V1–V4). Three more sound aligned and are not (V5–V7).

Rule compliance: Protected Picks stays on for every Kalshi parlay; every YES player prop is a `*PROT` contract; NCAAB and WCBB are excluded; Dabble slips stay at exactly 16 legs; when a safer ceiling rung is capped the rule is to switch players, not tighten the rung; stakes are in dollars.

## 1. Scope, data and method

### 1.1 Question

For a ticket that already holds leg A, is it better to add a same-game leg B that tends to win on the same script, or a leg from another game? The brief ranks **true ticket hit probability above quote EV**, so the test is stated both ways: EV parity, and hit probability at equal payout. They turn out to be the same inequality (§3).

### 1.2 Sources

All files were read on 2026-12-26 between 17:23 and 17:40 PT. Python, DuckDB and awk are refused in this runner, so every number comes from inline `jq`. No parquet file was read.

| Source | Sample | Used for |
|---|---|---|
| `research/discovery/gb145_rfq_experiments/rfq_analysis.json` | 34 RFQ variants on one base ticket, 2026-12-26 17:06–17:19 PT | Same-game credit (§2) |
| `data/raw/nba_v2/summary/*.json` (ESPN) | 344 NBA games, 2026-10-20 to 2026-12-25, DraftKings closing spread and total, final and quarter scores | Game table `CLA-077_scripts/nba_games.jsonl` |
| `CLA-058_scripts/pg2.jsonl` | 6,667 NBA player-games with the mean of the previous 20 played games (`mp`) | Box sample: 3,965 player-games in 228 lined games from 2026-11-04; 477 "star" rows (`mp` ≥ 20) in 224 games |
| `CLA-053_scripts/nba_panel.jsonl` | 14,341 graded real Kalshi NBA prop legs with last pre-tip ask, Dec 3–25 | Real-leg sample: 11,638 legs joined to 88 games on 15 dates |
| `CLA-060_scripts/games.jsonl`, `CLA-068_scripts/joined.jsonl` | 482 NHL games to Dec 22; 12,861 skater-games with the production points pmf | NHL model-based sample |
| `CLA-060_scripts/ft_legs.jsonl`, `ft_results.jsonl` | 2,461 real Kalshi `KXNHLPTS` legs | Real-leg sample: 2,162 legs joined to 99 games on 14 dates (Dec 3–21) |

I checked that `mp` uses earlier games only: for one player the value on Dec 25 (8.6) equals the mean of his previous 20 played games recomputed from the full box table, and differs from the mean that includes the game (8.7).

### 1.3 Leg definitions

Game-level legs are defined against the DraftKings close, because no history of Kalshi alternate-line prices is readable here.

| Label | Event | Kalshi leg it stands for |
|---|---|---|
| `und`, `und10`, `und15`, `und20` | game points below closing total, +10, +15, +20 | NO Over at that rung |
| `own_u6` … `own_u14` | team points below implied team total (total/2 − spread/2) + 6 … + 14 | NO team-total Over |
| `own_fl14` | team points above implied team total − 14 | YES team-total floor |
| `win`, `cov4`, `cov` | favorite wins; wins by more than line − 4; covers the closing line | favorite alt-spread YES, or NO on the underdog |
| `blow` | favorite wins by line + 8 or more | the blowout itself |
| `noblow15` | favorite wins by less than line + 15 (or loses) | NO "favorite wins by 24.5+" tail |
| `T≤k`, `own≤k` | NHL game goals, or the player's team goals, at most k | NO Over (k + 0.5), NO team Over (k + 0.5) |

Player legs in the real-leg samples are actual Kalshi contracts at their last logged pre-tip ask. In the box sample a star's NO rung is the smallest multiple of 5 at or above `mp + 8` (hit rate 88.3%).

### 1.4 Statistics

- **Miss ratio** κ = P(B misses | A hits) ÷ P(B misses). Below 1 means A and B win together. Above 1 means they fight.
- **Joint gain** G = P(A and B) ÷ (P(A)·P(B)) = 1 + (1 − κ)(1 − p_B)/p_B.
- **Residual difference**: mean of (hit − ask) on B when A hit, minus the same when A missed. Using the ask removes rung-mix effects. The ± is one standard error clustered by game.
- **Credit** c: the share of a leg's standalone odds multiplier (1/ask) that the best combo quote actually paid, as defined in the GB-145 note.

## 2. The haircut, restated from the RFQ file

Recomputed from `rfq_analysis.json` (one base ticket of four `*PROT` YES legs, $5 target cost, two rounds).

| Addition | n | Mean credit | Median | Range | Additions that lowered the best quote |
|---|---|---|---|---|---|
| Same game (DET–CHI) | 12 | 92.8% | 94.05% | 74.7% – 100.7% | 7 of 12 |
| Same game, best maker `3bfc7aa4` only | 8 | 94.2% | — | 93.3% – 96.6% | — |
| Other game or other sport, single leg | 19 | 99.5% | 99.7% | 94.5% – 105.7% | 4 of 19 |
| Other game, best maker only | 18 | 99.6% | — | — | — |

Three points matter for what follows.

1. **The haircut is about 5 to 7 points of credit against a noise level of 2.3 points** (5.4 points on the best maker's quotes, 6.7 on the best quote from any maker; 2.3 is the standard deviation of credit across the 19 independent additions). The "92–96%" in the brief is the right working range; 94% is the central value.
2. **The haircut does not track the sign of the correlation.** The base ticket held a points floor (Powell 10+ YES). Adding NO Over 254.5 from the same game is *negatively* aligned with a points floor (§4.3), so a maker pricing correlation should have paid more than the product. It paid 93.4–95.8%. The haircut behaves like a flat same-game charge.
3. **Whether the addition raises the payout at all depends on its ask.** The marginal multiplier is c/ask.

| Same-game leg ask | Observations | Marginal multiplier | Raised the payout? |
|---|---|---|---|
| 85¢, 88¢, 91¢, 93¢ | 4 | 1.101, 1.047, 1.048, 1.012 | 4 of 4 |
| 96¢ (four), 98¢ (two), 99¢ (two) | 8 | 0.778 – 1.017 | 1 of 8 |

The four independent additions that lowered the quote were a 100¢ leg where the best maker did not quote, and three 98–99¢ legs in round 2. Near-certain legs are inside the noise in either case.

## 3. The decision rule

Let leg A be on the ticket. Leg B has ask a and true standalone probability p.

- Adding B from the **same game** multiplies the payout by c/a and the hit probability by P(B | A) = 1 − κ(1 − p).
- Adding an **independent** leg with the same ask and the same p multiplies the payout by about 1/a and the hit probability by p.

**EV test.** The same-game leg is better when c·G ≥ 1, that is G ≥ 1/c.

**Hit-probability test at equal payout.** A same-game leg at ask a pays what an independent leg at ask a/c pays. At c = 94%, a same-game 85¢ leg pays like an independent 90.4¢ leg; 88¢ like 93.6¢; 90¢ like 95.7¢; 92¢ like 97.9¢. The same-game leg wins on hit probability only if its conditional miss rate, κ(1 − a), is below the independent leg's miss rate, 1 − a/c. With fairly priced legs this is the same inequality as the EV test:

**κ ≤ κ\*(a, c) = (1 − a/c) / (1 − a).**

Break-even miss ratio κ\*. A measured κ has to be **below** the entry.

| Ask of added leg | c = 92% | c = 94% | c = 96% | c = 98% |
|---|---|---|---|---|
| 70¢ | 0.80 | 0.85 | 0.90 | 0.95 |
| 80¢ | 0.65 | 0.75 | 0.83 | 0.92 |
| 85¢ | 0.51 | 0.64 | 0.76 | 0.88 |
| 88¢ | 0.36 | 0.53 | 0.69 | 0.85 |
| 90¢ | 0.22 | 0.43 | 0.63 | 0.82 |
| 92¢ | 0.00 | 0.27 | 0.52 | 0.77 |
| 94¢ | never | 0.00 | 0.35 | 0.68 |
| 95¢ | never | never | 0.21 | 0.61 |
| 96¢ | never | never | 0.00 | 0.51 |

Two consequences need no data.

- **Ask at or above the credit: strictly dominated.** The addition lowers the payout and cannot raise the hit probability. Not adding the leg is better on both counts.
- **Ceiling on synergy.** P(A and B) cannot exceed the smaller of the two probabilities, so G ≤ 1/max(p_A, p_B). Two 92% legs gain at most 8.7% under perfect dependence, and that only matches a 92% credit. Measured dependence delivers a small fraction of the ceiling.

κ also depends on how likely A is. Conditioning on an event that almost always happens tells you almost nothing, so κ rises toward 1 as P(A) rises toward 1. A Gaussian copula makes the size of this effect concrete (miss ratio for a 90% leg B):

| Latent correlation | P(A) = 50% | 70% | 80% | 90% | 95% | 98% |
|---|---|---|---|---|---|---|
| 0.15 | 0.79 | 0.86 | 0.90 | 0.94 | 0.97 | 0.98 |
| 0.25 | 0.65 | 0.76 | 0.83 | 0.90 | 0.94 | 0.97 |
| 0.35 | 0.52 | 0.66 | 0.74 | 0.84 | 0.91 | 0.95 |
| 0.45 | 0.39 | 0.55 | 0.65 | 0.78 | 0.87 | 0.94 |
| 0.60 | 0.21 | 0.38 | 0.50 | 0.68 | 0.80 | 0.90 |

Even a latent correlation of 0.60 leaves κ at 0.80 when the script leg is a 95% leg. This is why a script that looks compelling at the closing line is nearly worthless at the 92–98¢ rungs.

## 4. Measured dependence

### 4.1 NBA: game total NO with scoring NO (the slow-grind script)

**Real Kalshi points-NO legs, ask 85–98¢** (1,035 legs, 88 games, 15 dates; mean ask 90.7¢, hit rate 89.4%).

| Script leg A | P(A) | Miss rate of B if A hits | if A misses | Miss ratio κ | Residual difference |
|---|---|---|---|---|---|
| Under closing total | 45.1% | 6.4% | 14.1% | 0.60 | +7.8 ± 1.5 |
| Under close + 10 | 65.8% | 8.2% | 15.3% | 0.77 | +7.2 ± 1.6 |
| Under close + 15 | 78.8% | 9.6% | 14.6% | 0.90 | +5.4 ± 2.1 |
| Under close + 20 | 89.2% | 10.1% | 15.2% | 0.95 | +5.7 ± 3.2 |

**Scorer rungs only (threshold 25+ points)** (380 legs; mean ask 90.0¢, hit rate 88.4%).

| Script leg A | P(A) | Miss if A hits | if A misses | κ | Residual difference |
|---|---|---|---|---|---|
| Under closing total | 44.7% | 4.1% | 17.6% | 0.36 | +13.5 ± 2.9 |
| Under close + 10 | 66.3% | 6.3% | 21.9% | 0.55 | +15.8 ± 3.4 |
| Under close + 15 | 79.7% | 9.2% | 20.8% | 0.80 | +12.0 ± 4.8 |
| Under close + 20 | 89.7% | 10.6% | 20.5% | 0.91 | +10.3 ± 8.6 |

**Box sample, stars (`mp` ≥ 20), NO rung at mean + 8** (477 player-games, 224 games, from Nov 4). κ = 0.49 at the closing total, 0.58 at +10, 0.80 at +15, 0.92 at +20. The correlation between a star's points residual and the game-total residual is **+0.243 ± 0.055**.

The two samples agree. The dependence is clearly real, and it decays with the rung exactly where the booster legs sit.

### 4.2 NBA: favorite scripts with scoring NO (the blowout script)

**Box sample, by the team's margin against the spread** (stars, `mp` ≥ 20). "Points" is actual minus prior mean; "busts" are games at or above the mean + 8 rung.

| Star's team | Margin vs spread | n | Points vs mean | Minutes vs prior 10 | Busts |
|---|---|---|---|---|---|
| Favorite (line −5 or more) | −15 or worse | 20 | −1.4 | +1.1 | 2 |
| | −15 to −5 | 38 | +1.2 | +1.8 | 4 |
| | −5 to +5 | 59 | +2.5 | +0.2 | 12 |
| | +5 to +15 | 16 | +1.9 | +0.5 | 2 |
| | +15 or better (blowout win) | 19 | −1.9 | −5.7 | 2 |
| Underdog (line +5 or more) | −15 or worse (blown out) | 18 | −8.3 | −6.7 | 0 |
| | −15 to −5 | 11 | −3.0 | −0.6 | 1 |
| | −5 to +5 | 49 | −0.1 | +0.6 | 7 |
| | +5 to +15 | 23 | +1.8 | +1.5 | 4 |
| | +15 or better | 13 | +0.9 | +0.3 | 2 |

Correlation of the star's points residual with his own team's margin against the spread:

| Group | n (games) | Correlation |
|---|---|---|
| All stars | 477 (224) | +0.123 ± 0.041 |
| Stars on favorites, line −5 or more | 152 (108) | −0.023 ± 0.081 |
| Stars on favorites, line −7.5 or more | 115 (82) | −0.090 ± 0.097 |
| Stars on underdogs, line +5 or more | 114 (94) | +0.376 ± 0.103 |
| Stars on underdogs, line +7.5 or more | 82 (70) | +0.328 ± 0.109 |

For a favorite's star, minutes fall as the margin grows (correlation of minutes with margin −0.41 ± 0.11), but scoring per minute rises in the games the favorite controls, and the two cancel. For an underdog's star they add: he scores less when his team is being beaten and sits when it is beaten badly.

**Real Kalshi points-NO legs, ask 85–98¢, split by the player's team.**

| Player's team | Script leg A | P(A) | Miss if A hits | if A misses | κ | Residual difference |
|---|---|---|---|---|---|---|
| Favorite (257 legs, 43 games) | Favorite wins | 75.1% | 12.4% | 4.7% | 1.18 | −8.0 ± 2.8 |
| | Favorite wins by line − 4 | 56.0% | 13.2% | 7.1% | 1.26 | −6.1 ± 2.8 |
| | Favorite covers | 44.4% | 12.3% | 9.1% | 1.17 | −3.3 ± 3.1 |
| | Blowout (line + 8) | 24.9% | 12.5% | 9.8% | 1.19 | −2.2 ± 3.3 |
| Underdog (245 legs, 43 games) | Favorite wins | 73.9% | 12.7% | 10.9% | 1.04 | −1.8 ± 3.5 |
| | Favorite covers | 42.4% | 10.6% | 13.5% | 0.86 | +2.7 ± 3.8 |
| | Blowout (line + 8) | 21.2% | 5.8% | 14.0% | 0.47 | +7.5 ± 3.6 |

So the brief's first script holds only in this form: **a favorite cover or blowout leg pairs with the underdog's scorer NO.** Pairing the favorite's alt-spread with the favorite's own scorers is negatively aligned. The real-leg sample is mostly role players, who gain minutes and shots in a blowout; the box sample of stars shows the same sign for wins and covers (κ 1.09–1.25) and a benefit only in the blowout cell (κ 0.40 on 17 rows).

The high-probability spread leg, NO "favorite wins by 24.5+", is the *opposite* script: it hits when the game stays competitive and stars play full minutes. Against star ceilings it shows κ = 1.05–1.09 in the box sample and 1.00 on real legs (−0.2 ± 2.3). It is not a script partner.

### 4.3 NBA: team totals, other stats, and YES floors

Real Kalshi legs, ask 85–98¢.

| Player leg B | Script leg A | P(A) | κ | Residual difference | Reading |
|---|---|---|---|---|---|
| Points NO | Own team under implied + 10 | 77.8% | 0.77 | +11.0 ± 2.2 | Aligned |
| Points NO | Own team under implied + 14 | 89.9% | 0.90 | +10.8 ± 3.0 | Aligned, weak at this rung |
| Points NO | Opponent under implied + 10 | 78.9% | 1.05 | −2.2 ± 2.5 | No relation |
| Points NO | Own team over implied − 14 (floor) | 89.7% | 1.11 | −11.2 ± 1.3 | **Opposed** |
| 3PM NO | Under close + 10 | 67.1% | 0.93 | +2.3 ± 2.0 | Too weak |
| Assists NO | Under close + 10 | 67.8% | 0.92 | +3.0 ± 2.2 | Too weak |
| Rebounds NO | Under close + 10 | 67.1% | 1.10 | −3.1 ± 1.9 | None, slightly opposed |
| Points YES floor | Under closing total | 52.4% | 1.24 | −6.6 ± 3.3 | **Opposed** |
| Points YES floor | Under close + 15 | 81.1% | 1.08 | −4.7 ± 3.5 | Opposed |
| Points YES floor | Own team under implied + 14 | 90.4% | 1.08 | −9.2 ± 3.4 | **Opposed** |
| Any YES floor, underdog's player | Favorite wins | 74.0% | 1.18 | −8.4 ± 4.2 | **Opposed** |
| Any YES floor, underdog's player | Favorite covers | 44.8% | 1.38 | −9.0 ± 4.0 | **Opposed** |
| Any YES floor, underdog's player | Blowout (line + 8) | 25.1% | 1.61 | −10.5 ± 4.7 | **Opposed** |
| Any YES floor, underdog's player | No blowout (under line + 15) | 85.5% | 0.87 | +11.5 ± 5.1 | Aligned |
| Any YES floor, all players | No blowout (under line + 15) | 86.1% | 0.94 | +4.2 ± 1.8 | Aligned, weak |
| Any YES floor, favorite's player | Favorite covers | 44.2% | 0.79 | +3.4 ± 3.0 | Aligned, not significant |

The practical reading for the Protected builder: `*PROT` YES floors and scoring NO legs want opposite game scripts. A YES floor wants a normal-scoring, competitive game. A scoring NO wants a slow or lopsided one.

### 4.4 NHL: low-event scripts with points NO

**Real Kalshi `KXNHLPTS` NO 2+ legs, ask 80–98¢** (1,196 legs, 99 games, 14 dates; mean ask 87.7¢, hit rate 88.0%).

| Script leg A | P(A) | Miss if A hits | if A misses | κ | Residual difference |
|---|---|---|---|---|---|
| Game goals ≤ 5 (NO Over 5.5) | 37.4% | 3.8% | 16.8% | 0.32 | +12.7 ± 1.8 |
| Game goals ≤ 6 | 50.6% | 5.8% | 18.3% | 0.48 | +12.3 ± 2.0 |
| Game goals ≤ 7 | 72.1% | 7.9% | 22.5% | 0.66 | +14.3 ± 2.6 |
| Game goals ≤ 8 | 80.7% | 8.7% | 25.5% | 0.73 | +16.8 ± 2.9 |
| Game goals ≤ 9 (NO Over 9.5) | 88.4% | 9.7% | 28.8% | 0.81 | +19.3 ± 3.2 |
| Own team goals ≤ 2 | 37.1% | 3.2% | 17.2% | 0.26 | +14.2 ± 1.8 |
| Own team goals ≤ 3 (NO team Over 3.5) | 58.9% | 4.8% | 22.2% | 0.40 | +17.4 ± 2.2 |
| Own team goals ≤ 4 (NO team Over 4.5) | 77.4% | 6.6% | 30.4% | 0.55 | +24.1 ± 3.1 |
| Own team goals ≤ 5 (NO team Over 5.5) | 88.9% | 8.8% | — | 0.72 | — |
| Opponent goals ≤ 3 | 59.3% | 11.4% | 12.7% | 0.96 | +1.1 ± 2.6 |

The own ≤ 5 row is from the wider set of 1,436 NO 2+ and NO 3+ legs. On the higher-priced subset (ask 88–98¢, 614 legs) the ratios are 0.76 for game goals ≤ 9, 0.44 for own ≤ 4 and 0.39 for own ≤ 3.

**Model-based sample** (production points pmf joined to outcomes, 338–361 games from October to Dec 22) gives the same pattern over a longer window:

| Player group and leg | n | κ at game goals ≤ 5 | ≤ 7 | ≤ 9 |
|---|---|---|---|---|
| Top scorers (model mean ≥ 0.8), NO 2+ | 1,326 | 0.58 | 0.83 | 0.94 |
| Top scorers, NO 3+ | 1,326 | 0.33 | 0.75 | 0.87 |
| Middle (0.5–0.8), NO 2+ | 2,809 | 0.41 | 0.71 | 0.87 |
| Depth (below 0.5), NO 2+ | 8,726 | 0.40 | 0.63 | 0.87 |
| Depth (below 0.35), NO 1+ | 6,090 | 0.65 | 0.82 | 0.94 |

Every residual difference in that sample is positive at 3 standard errors or more, and most are above 5.

Base rates for the script legs over 482 games: game goals ≤ 5 in 40.0%, ≤ 7 in 73.4%, ≤ 9 in 91.9%. The 92–98¢ asks on NO Over 9.5 seen on Dec 26 sit at or above that base rate.

### 4.5 Dependence between two player legs in the same game

Residual (phi-type) correlation between pairs of real NO-points legs on different players.

| Pair | Pairs | Correlation |
|---|---|---|
| NHL, same team | 4,835 | +0.146 ± 0.037 |
| NHL, opposing teams | 5,134 | −0.024 ± 0.024 |
| NBA points NO, same team | 2,742 | −0.016 ± 0.021 |
| NBA points NO, opposing teams | 3,049 | −0.024 ± 0.020 |

NHL teammates' points share goals, so their NO legs win together. NBA scoring ceilings on two players in the same game are independent to within the error. Stacking several NBA scorer NOs in one game buys no joint probability.

### 4.6 Three-leg stacks

Joint hit rate of a script leg plus the two highest-priced player NO legs on different players.

| Stack | Units | Leg hit rates | Joint hit | Product | G |
|---|---|---|---|---|---|
| NHL: own team ≤ 5 + two same-team points NO (asks 93.7¢, 91.8¢) | 194 team-games | 89.7%, 91.8%, 88.7% | 79.4% | 73.0% | 1.088 |
| NHL: own team ≤ 4 + same two | 194 | 76.8%, 91.8%, 88.7% | 70.6% | 62.5% | 1.130 |
| NHL: game goals ≤ 9 + same two | 194 | 89.2%, 91.8%, 88.7% | 76.3% | 72.5% | 1.052 |
| NBA: under close + 20 + two points NO at 20+ rungs or higher (asks 95.5¢, 93.8¢) | 88 games | 89.8%, 88.6%, 97.7% | 77.3% | 77.8% | 0.994 |
| NBA: under close + 15 + same two | 88 | 79.5%, 88.6%, 97.7% | 69.3% | 68.9% | 1.006 |
| NBA box: under close + 20 + top two scorers at mean + 10 | 199 games | 86.4%, 89.9%, 92.0% | 72.9% | 71.5% | 1.019 |
| NBA box: under close + 10 + same two | 199 | 67.8%, 89.9%, 92.0% | 59.8% | 56.1% | 1.066 |

A three-leg same-game stack carries two haircut additions if each is charged like the single additions in §2 (not measured). It then needs G ≥ 1/c²: 1.085 at 96%, 1.132 at 94%, 1.181 at 92%. The best NHL stack at booster-grade legs (1.088) reaches break-even only at the top of the credit range. The NBA stacks are nowhere near.

### 4.7 Implied latent correlations

Solving the Gaussian copula for each measured cell:

| Pairing | Rung by rung (script leg probability rising from about 40% to about 89%) |
|---|---|
| NBA points NO with game total NO, all legs | 0.27, 0.23, 0.15, 0.13 |
| NBA scorer NO with game total NO | 0.46, 0.44, 0.29, 0.23 |
| NBA box stars with game total NO | 0.37, —, 0.28, 0.18 |
| NBA points NO with own team total NO | —, —, 0.30, 0.25 |
| NBA underdog points NO with favorite blowout | 0.27 |
| NBA favorite's points NO with favorite wins | −0.28 |
| NHL points NO 2+ with game total NO | 0.45, 0.39, 0.40 |
| NHL points NO 2+ with own team total NO | 0.55, 0.57, 0.55 |

The NHL values are flat across rungs, so the copula can be used to extend them to rungs I could not observe directly: at a 95% team-total leg and a 90% player leg, a correlation of 0.55 gives κ of about 0.82. The NBA values **fall** toward the tail. Games that run far over the total add fewer star outbursts than the middle of the distribution implies, so a constant-correlation model would overstate NBA synergy at booster rungs. Use the measured ratios.

### 4.8 Stability

Splitting each real-leg sample at its median date:

| Cell | First half κ | Second half κ |
|---|---|---|
| NBA points NO, under close + 15 | 0.90 | 0.90 |
| NBA points NO, under close + 20 | 0.90 | 0.98 |
| NBA points NO, under closing total | 0.45 | 0.69 |
| NBA favorite's points NO, favorite wins | 1.20 | 1.17 |
| NHL NO 2+/3+, game goals ≤ 9 | 0.81 | 0.87 |
| NHL NO 2+/3+, own team ≤ 5 | 0.62 | 0.85 |
| NHL NO 2+/3+, own team ≤ 4 | 0.51 | 0.55 |

Signs hold in both halves. The size at an 89% script leg moves by 0.1 to 0.2 between halves, which is why rule P2 below adds a margin.

## 5. Synergy against the haircut: verdict by pairing

G is computed from the measured κ and the player leg's hit rate. "Net" is c × G, the EV of the same-game pair relative to two independent legs at the same prices. Above 1.00 the pairing pays for the haircut.

| Pairing (script leg probability) | p of player leg | κ | G | Net at 92% | Net at 94% | Net at 96% | Verdict |
|---|---|---|---|---|---|---|---|
| NBA under close + 20 (89%) + any points NO | 89.4% | 0.95 | 1.006 | 0.93 | 0.95 | 0.97 | Independent better |
| NBA under close + 20 (90%) + scorer NO | 88.4% | 0.91 | 1.012 | 0.93 | 0.95 | 0.97 | Independent better |
| NBA under close + 15 (80%) + scorer NO | 88.4% | 0.80 | 1.026 | 0.94 | 0.96 | 0.99 | Independent better |
| NBA own team under + 14 (90%) + points NO | 89.4% | 0.90 | 1.012 | 0.93 | 0.95 | 0.97 | Independent better |
| NBA under close + 10 (66%) + scorer NO | 88.4% | 0.55 | 1.059 | 0.97 | 1.00 | 1.02 | Break-even at best |
| NBA under closing total (45%) + scorer NO | 88.4% | 0.36 | 1.084 | 1.00 | 1.02 | 1.04 | Pays, but A is a coin flip |
| NBA favorite blowout (21%) + underdog points NO | 87.8% | 0.47 | 1.074 | 0.99 | 1.01 | 1.03 | Pays only with a 21% leg |
| NHL game goals ≤ 9 (88%) + NO 2+ | 88.0% | 0.81 | 1.026 | 0.94 | 0.96 | 0.98 | Independent better |
| NHL own team ≤ 5 (89%) + NO 2+ | 87.8% | 0.72 | 1.039 | 0.96 | 0.98 | 1.00 | Break-even at 96% only |
| NHL own team ≤ 4 (77%) + NO 2+ | 88.0% | 0.55 | 1.061 | 0.98 | 1.00 | 1.02 | Marginal |
| NHL own team ≤ 3 (59%) + NO 2+ | 88.0% | 0.40 | 1.082 | 1.00 | 1.02 | 1.04 | Pays, but A is a 59% leg |
| NHL own team ≤ 4 (77%) + NO 2+ at 80¢ | 80% | 0.55 | 1.113 | 1.02 | 1.05 | 1.07 | **Pays** |
| NBA favorite wins (75%) + favorite's points NO | 89.5% | 1.18 | 0.979 | 0.90 | 0.92 | 0.94 | **Veto** |
| NBA points YES floor + under close + 15 (81%) | 88.0% | 1.08 | 0.989 | 0.91 | 0.93 | 0.95 | **Veto** |
| NBA underdog YES floor + favorite covers (45%) | 87.2% | 1.38 | 0.944 | 0.87 | 0.89 | 0.91 | **Veto** |

Reading the table against the brief's two questions:

**When does a positively correlated pairing improve hit probability enough to justify the haircut?** When all three of these hold:
1. the added leg's ask is about 88¢ or lower (the haircut is a fixed tax of roughly 4–8% of the multiplier, so it is only affordable on a leg that carries 14% or more of payout);
2. the script leg is a 60–80% event, because κ reaches 0.55 or lower only there (with an 89% script leg, the added leg has to be at 80¢ or lower);
3. the live credit, measured by re-quote on that ticket, is 95% or better.

**When are independent legs strictly better?**
1. The added leg's ask is at or above the credit. This covers every 94¢+ same-game leg at the central credit.
2. Both legs are 88% or better. The measured κ is 0.72 to 0.95 there, against a break-even of 0.69 or lower.
3. The pairing is one of the opposed combinations in §4.2–4.3.
4. The best maker stops quoting when the leg is added.

Since the brief puts leg hit probability first, case 2 is the one that decides practice: a ticket built from 88%+ legs should not hold two legs from one game.

## 6. Pairing rules and vetoes

Status "Enforce" means the evidence is enough to act on in ticket construction now. "Shadow" means log and grade without changing tickets. This is a specification; no builder code was changed.

### 6.1 Kalshi pairing rules

| ID | Rule | Evidence | Status |
|---|---|---|---|
| P0 | **One leg per game per ticket is the default.** A second leg from a game already on the ticket is admitted only through P1 and P2. | §2: independent additions 99.5% credit, same-game 92.8% | Enforce |
| P1 | **Ask test.** Never add a same-game leg whose ask is within 2¢ of the credit or above it. With the central credit of 94% that bans every same-game leg at 92¢ or higher. | §2: 7 of 8 additions at 96¢+ lowered the best quote; κ\* ≤ 0.27 at 92¢ | Enforce |
| P2 | **Break-even test.** For a same-game leg below the P1 line: quote the ticket with and without the leg, compute c = (quote ratio) × ask, and admit the leg only if the pairing's κ from §4 plus 0.10 is at or below κ\*(ask, c). If the cell has no measured κ, treat κ as 1. | §3; the 0.10 margin covers the half-sample spread in §4.8 | Enforce |
| P3 | **Cells that can pass P2 today.** (a) NHL NO team Over 4.5 + same-team points NO 2+ at 88¢ or lower: κ 0.55, passes at c ≥ 96%. (b) NHL NO team Over 5.5 + same-team NO 2+ at 80¢ or lower: κ 0.72, passes at c ≥ 96%. (c) NBA NO Over at close + 10 or lower + scorer NO (25+ rung) at 85¢ or lower: κ 0.55, passes at c ≥ 95%. None has both legs at 88% or better, so none goes into a hit-probability-first ticket. | §4.1, §4.4, §5 | Shadow |
| P4 | **NHL script leg = the player's own team total**, not the game total. Never use the opponent's team total as a script leg. | §4.4: κ 0.72 vs 0.81 at an 89% leg; opponent 0.96 | Enforce as a labelling rule |
| P5 | **Blowout script = favorite cover leg + the underdog's scorer NO.** Never the favorite's own scorers. | §4.2 | Enforce as a labelling rule |
| P6 | **Split, don't stack.** When two legs share a script and both are wanted, put them on different tickets. Each ticket keeps full credit. The two tickets then win and lose together, so size them as one position. | §2, §3 | Enforce |
| P7 | **Re-quote check.** After any addition, read every quote. Remove the leg if the best quote is below the base quote, if fewer than 4 makers quote, or if the maker that set the base quote is missing. | §2: best maker absent on both 99¢ Claxton additions and the 100¢ spread leg | Enforce |
| P8 | **Capped rung.** If the safe ceiling rung for a chosen scorer is capped or has no size (for example NO 35+), choose a different player in a different game. Do not move down to the tighter rung to keep the script. | Owner rule; a tighter rung also raises the miss rate that κ multiplies | Enforce |
| P9 | **Protection.** Protected Picks stays on for every Kalshi parlay. Every YES player prop is a `*PROT` contract. NO legs stay on the standard series, as in the CLA-038 routing. NHL has no `*PROT` series, so NHL script work uses NO legs and totals only. | Owner rules; booster-universe note §1 | Enforce |
| P10 | **No NCAAB or WCBB legs** in any Kalshi parlay, paired or not. | Owner rule | Enforce |

### 6.2 Vetoes

These combinations must not be labelled "aligned" by any builder or reviewer. With a same-game haircut they lose twice.

| ID | Do not pair | Measured | Net at 94% credit |
|---|---|---|---|
| V1 | Favorite wins or covers (alt-spread YES, or NO on the underdog) with a points NO on the **favorite's** players | κ 1.17–1.26; −8.0 ± 2.8 points | 0.92 |
| V2 | A `*PROT` points YES floor with the same game's total NO or the player's own team-total NO | κ 1.08–1.24; −6.6 ± 3.3 and −9.2 ± 3.4 | 0.93 |
| V3 | A points NO with the player's own team-total YES floor | κ 1.11; −11.2 ± 1.3 | 0.93 |
| V4 | An underdog player's `*PROT` YES floor with a favorite win, cover or blowout leg | κ 1.18, 1.38, 1.61 | 0.89 |
| V5 | NO "favorite wins by 24.5+" treated as a partner for star ceilings | κ 1.00–1.09 | 0.94 |
| V6 | Rebounds NO, 3PM NO or assists NO treated as slow-grind partners of a total NO | κ 1.10, 0.93, 0.92 | 0.93–0.95 |
| V7 | A player's points NO with the **opponent's** team total | NBA κ 1.05; NHL 0.96 | 0.94 |
| V8 | Any same-game leg at 99–100¢ | Best quote fell to 0.89x and 0.95x of base | — |
| V9 | Three or more legs from one game | Needs G ≥ 1.13 at 94%; measured 1.05–1.09 (NHL), 0.99–1.02 (NBA) | 0.96 (NHL), 0.89 (NBA) |
| V10 | Two NBA scorer NOs from one game counted as mutually reinforcing | Pair correlation −0.02 ± 0.02 | 0.94 |

V2 and V4 matter most for the Protected builder, because `*PROT` YES floors are its core legs. A floor leg and a scoring-NO or total-NO leg from the same game should never share a ticket.

### 6.3 Dabble (always exactly 16 legs)

Dabble pays from a table by count of hits, and its same-game adjustment has not been measured (CLA-055 lists it as an open probe). I have no Dabble quotes, so the rules below are limited to what the dependence estimates support.

- Slips stay at exactly 16 legs. Nothing here changes the count.
- NHL same-team, same-direction points legs are positively dependent on real legs (+0.146 ± 0.037 residual correlation). That supports the positive band CLA-055 uses for this cell. NBA scoring legs on two players in one game are independent (−0.02 ± 0.02), in line with its near-zero NBA band.
- The opposed combinations V1–V4 apply to Dabble in More/Less form: a More on a scorer with a Less on a teammate's points in a game expected to be slow, or a More on an underdog's player alongside a favorite-script leg, are opposed pairs and fall under CLA-055's constraint against them.
- Do not add same-game aligned pairs to a Dabble slip for payout until the same-game adjustment has been probed.

## 7. Worked examples in dollars

All examples use the $5 ticket size from the RFQ experiments and the measured base quote of 1.31x, which pays $6.55.

**Example 1: one more leg at 92¢.**

| Choice | Multiplier | Ticket pays | Leg's conditional hit rate | Change in ticket EV |
|---|---|---|---|---|
| Independent 92¢ leg (99.3% credit, as measured) | 1.31 × 1.079 = 1.414x | $7.07 | 92.0% | −0.7% |
| Same-game aligned 92¢ leg, NHL own-team cell (94% credit, κ 0.72) | 1.31 × 1.022 = 1.339x | $6.69 | 94.2% | −3.7% |
| Same-game aligned 92¢ leg, NBA total cell (94% credit, κ 0.91) | 1.339x | $6.69 | 92.7% | −5.3% |
| Independent 97.9¢ leg (pays the same as the same-game leg) | 1.339x | $6.69 | 97.9% | 0.0% |

The legs are assumed fairly priced. The aligned leg buys 0.7 to 2.2 points of hit probability and gives up $0.38 of payout per $5 ticket. For the same $6.69 payout, an independent 97.9¢ leg hits 3.7 to 5.2 points more often than the aligned 92¢ leg.

**Example 2: a 96¢ same-game leg.** At 94% credit the multiplier becomes 1.31 × 0.979 = 1.283x. The ticket pays $6.41, down $0.14, and now needs one more leg to hit. This is the case P1 bans.

**Example 3: the pairing that does pay.** NHL NO team Over 4.5 at 77¢ on the ticket; add the same team's top scorer NO 2+ at 80¢. At 96% credit the leg multiplies the payout by 1.20 and the hit probability by 1 − 0.55 × 0.20 = 0.89. An independent 80¢ leg multiplies the payout by 1.25 and the hit probability by 0.80. EV relative to the independent leg: (1.20 × 0.89) / (1.25 × 0.80) = 1.07. This works because the leg is cheap and the script leg is a 77% event. Both properties conflict with a ticket built for hit probability, which is why P3 is in shadow.

## 8. What would change the verdict

| ID | Experiment | Design | Pass line |
|---|---|---|---|
| E1 | NHL same-game credit | Owner-approved read-only RFQs: base ticket holding one NHL team-total NO; add the same team's NO 2+ at 80–88¢, an opposing player's NO 2+, and an other-game NO 2+ as control. Three bases, two rounds each. | Same-team credit ≥ 96% on the best quote in at least 5 of 6 observations opens P3 (a) and (b) for live use |
| E2 | Does any maker price the sign of the correlation? | Same game, similar asks: one aligned pair (team-total NO + points NO) and one opposed pair (team-total NO + points YES floor). | A credit gap above 3 points between the two would mean the haircut is correlation pricing and κ must be compared with the maker's implied κ instead of a flat c |
| E3 | Haircut on the second and third same-game leg | Add two and three legs from one game to a base that has none. | Fixes the 1/c² assumption in §4.6 |
| E4 | Shadow log of aligned pairs | For each slate, log every P3 pair with asks and, where available, quotes; grade joint hits. | 1,000 graded legs per cell over 30 dates brings the standard error of κ near 0.08 |
| E5 | Pre-game NHL lines | Re-run §4.4 against closing totals from the Odds API parquet once it can be read. | κ within 0.10 of the fixed-rung values |

A credit of 98% on same-game legs would open the 88–90¢ NHL own-team cell (κ\* 0.82–0.85 against a measured 0.72). Nothing short of that changes the conclusion for booster-grade pairs, and no credit level rescues the NBA pairs at 90¢ or higher.

## 9. Limits

- **The haircut comes from one evening, one base ticket and one NBA game.** Twelve same-game observations, none for NHL. The credit range is an input to every verdict here.
- **One season, short windows.** Real-leg samples cover 15 NBA dates and 14 NHL dates in December 2026; the box sample starts Nov 4. Standard errors are clustered by game but not by date.
- **Script legs are defined on closing lines and fixed rungs, not on Kalshi prices.** P(A) is an empirical frequency. For NHL there is no readable pre-game total, so `T≤k` mixes games with different pre-game expectations; some of the measured dependence is between-game variation that a pre-game price would already contain. That makes the NHL κ values optimistic if anything.
- **Asks are last logged pre-tip asks, not fills.** NBA points-NO legs in the sample hit 89.4% against a mean ask of 90.7¢, and the highest-priced points NO at a 20+ rung or higher in each game hit 88.6% against 95.5¢ (88 games). The "fairly priced" assumption in §7 is generous to NO legs of both kinds.
- **Several legs per player-game.** A player can appear at two or three rungs in the real-leg samples. Game clustering absorbs this in the standard errors, but effective sample sizes are smaller than the leg counts.
- **Many cells were examined.** The headline cells are significant at 3 standard errors or more (total NO with points NO; NHL totals; favorite wins with the favorite's points NO at 2.9). Cells at about 2 standard errors (underdog floors, no-blowout) are directional.
- **Tooling.** Python, DuckDB and awk were refused; all analysis is inline `jq`. Odds API parquet files were not read.

## Appendix A. Files written

All under `research/claude_architect/reports/CLA-077_scripts/`.

| File | Rows | Content |
|---|---|---|
| `nba_games.jsonl` | 344 | Game id, date, teams, final and quarter scores, DraftKings closing and opening home spread and total, moneylines |
| `nba_pl.jsonl` | 3,965 | Player-game rows with prior-20 scoring mean, team line, margin, closing total, game points |
| `nba_2x2.jsonl` | 350 | Counts for every subset × script event × player rung in the box sample |
| `nba_legs.jsonl` | 11,638 | Real Kalshi NBA legs joined to line, margin, total |
| `nhl_legs.jsonl` | 2,461 | Real Kalshi NHL points legs joined to game goals, own and opponent goals (299 rows unmatched and flagged `miss`) |
| `README.md` | — | Field notes and the method of each pass |

## Appendix B. Formulas

- κ = [n(A hit, B miss) / n(A hit)] ÷ [n(B miss) / n].
- G = 1 + (1 − κ)(1 − p_B)/p_B; net = c·G.
- κ\*(a, c) = (1 − a/c)/(1 − a).
- Residual difference: mean(hit − ask | A) − mean(hit − ask | not A); variance of each mean = Σ_g (Σ_{i in g} e_i − m·n_g)² / n².
- Pair correlation: Σ e_i·e_j ÷ Σ sqrt(a_i(1 − a_i)·a_j(1 − a_j)) over pairs on different players, with the numerator's standard error from game sums.
- Latent correlation: bivariate normal with Φ from the Abramowitz–Stegun polynomial, Simpson integration on 200–400 intervals, bisection on the correlation.
