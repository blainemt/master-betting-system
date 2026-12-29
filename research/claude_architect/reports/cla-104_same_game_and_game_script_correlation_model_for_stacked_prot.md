# CLA-104 — Same-Game and Game-Script Correlation Model for Stacked Protected Legs

Claude Architect, Worker 3. Written 2026-12-26 (PT). Research, specification and prototype only. No production code was edited, no SQLite database was opened, no RFQ was created or accepted, nothing was placed, committed or pushed.

## 0. Bottom line

1. **Legs on different players in the same game are close to independent.** Across 100,983 same-game pairs of real placed Kalshi legs (623 games, Oct 21 – Dec 25), the joint hit rate was 2.2 points below the product of the two asks. All of that gap is legs missing their own asks (−2.4 points). Dependence between the legs added +0.2 points.
2. **Real dependence sits in four places.**
   - Same player: scoring YES with scoring YES +0.72 ± 0.13, scoring NO with scoring NO +0.48 ± 0.14, mixed directions −0.12 ± 0.04.
   - Two rungs of one market (ladders): strongly positive, and the family with the clearest out-of-sample gain.
   - NHL teammates' points NO legs: +0.15 ± 0.05. This is the third estimate of the same number, each from a different leg sample.
   - NFL passing game: quarterback passing-yards NO with his own receiver's yards NO +0.38 ± 0.12 (17 games, so provisional).
3. **The game-script pairings in the brief are weak at the rungs we buy.**
   - Star floor with the game total: nothing (+0.01 ± 0.06).
   - Star floor with the player's own team total: positive in sign, not significant (+0.30 ± 0.26 on real team-total legs; +12.5 ± 6.6 points on a box-score version).
   - Star floor with "own team not blown out": the one consistent positive (+15.3 ± 5.7 points; +0.24 ± 0.12 on real spread NO legs), but it gave no out-of-sample gain and is too small to cover the maker's same-game charge.
   - Blowouts are real: starters lose 4.2–4.4 minutes in games decided by 20 or more, and a points-floor proxy falls from 89% to 70% for the losing side. The closing spread predicts little of this, and the ask already prices what it does predict.
4. **Hidden negative pairings** (§8, vetoes): scoring YES with another stat's NO on the same player; a skater's points NO with the opponent's spread NO in the NHL; a receiver floor with a teammate rusher floor in the NFL; spread NO with total YES in the same NCAAB game; an assist floor with a teammate's scoring NO in the NBA.
5. **Makers charge a flat 5–6% for an added same-game leg.** At 85–90¢ legs that equals a pair correlation of 0.32–0.51, and above about 94.6¢ it charges more than perfect dependence would justify. Measured different-player correlation never exceeds 0.15. Different-player same-game stacking is overcharged in every cell measured.
6. **A correlation overlay does not improve joint forecasts out of sample.** Pair-level joint Brier: 0.1855 for the product of asks, 0.1857 with the overlay. Block-level: 0.1985 against 0.2007. The overlay helps only for ladders and same-player pairs. The recommended model is therefore the product of leg probabilities plus a short fixed table (§9), and the larger gain is in fixing leg-level overpricing, not in modelling correlation.
7. **Stacking rules** are in §8. In short: one leg per player; different-player legs from one game are treated as independent for probability but still counted against a per-game cap for exposure; nothing is added to a ticket for "synergy"; five veto pairs are enforced or shadowed.

Rule compliance: scope is NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Protected Picks stays on for every Kalshi parlay, and every YES player prop is a `*PROT` contract. Dabble slips stay at exactly 16 legs. When a safer ceiling rung is at its exposure cap, the rule is to switch to a different player, not to tighten the rung. Leg hit probability and calibration are ranked above quote EV throughout. Stakes are in dollars.

## 1. Scope, data and method

### 1.1 What was measured

For two legs from the same game: how often do they win together, compared with what their prices imply if they were independent? And does knowing that number in advance improve a forecast?

### 1.2 Sources

Python and DuckDB are refused in this runner, so every number comes from inline `jq` on JSONL extracts. No parquet file and no database was read. The Python prototype in §9 was written but not executed.

| Source | Sample | Used for |
|---|---|---|
| `CLA-104_scripts/legs_u.jsonl` | 7,669 unique settled Kalshi leg-sides that sat on real placed combo tickets, Oct 21 – Dec 25, 46 slate dates. NBA 4,776 legs (252 games), NHL 1,321 (173), NFL 839 (75), NCAAB 680 (225), NCAAF 53 (22). 6,037 player legs, 945 team legs (spread, team total, moneyline), 687 game legs (total, first-half total). 584 `*PROT` legs. | Pair and block dependence (§2, §4, §5, §7) |
| `CLA-104_scripts/blocks.jsonl` | 2,045 same-game blocks: the set of legs one ticket held from one game | Multi-leg joint hit rates (§5.2) |
| `CLA-077_scripts/nba_legs.jsonl` | 11,638 real Kalshi NBA prop legs from the forward tracker with last pre-tip ask, joined to closing line, margin and total; 88 games, 15 dates, Dec 3–25 | Star floors against team totals and blowouts (§3.1, §3.3) |
| `CLA-077_scripts/nba_pl.jsonl` | 3,965 NBA player-games with prior-20 scoring mean and prior-10 minutes; 890 are established starters (prior minutes ≥ 28, prior points ≥ 15) in 227 games | Blowout effect on minutes (§3.2) |
| `CLA-076_scripts/haircut_seed_obs.jsonl` | RFQ additions to one base ticket on Dec 26, with every leg's ask read in the same second. The 28 additions on the six core sports are used; the file's three additions from a sport outside scope are excluded | Maker pricing (§6) |
| CLA-077, CLA-080, `research/correlation/README.md` | Earlier reports | Cross-checks, cited where used |

Two points about the first two files. They were left on disk by an earlier run of this brief that stopped before writing a report, and its programs were not saved. I therefore checked them before use: all 7,669 leg outcomes agree with the independently built ticket panel in `CLA-101_scripts/tickets.jsonl` (7,669 of 7,669), and all 2,045 block outcomes equal the minimum of their legs' outcomes. The asks were not re-derived; some carry four decimals, so they appear to be averaged across the tickets a leg sat on.

MLB is out of season, so no MLB leg exists in any sample. NCAAF has 42 same-game pairs. Neither sport has a measured cell below; they inherit the default rules.

### 1.3 Definitions

**Relations** between two legs from one game:

| Label | Meaning |
|---|---|
| same | Same player, different stat |
| ladder | Same player or team and same market (two rungs, or a YES and a NO rung) |
| tm / opp | Different players, same team / opposing teams |
| own / oth | Player leg with a team-level leg on his own team / on the other team |
| pg | Player leg with a game-level leg (total) |
| tg, sameT, oppT | Team leg with a game leg; two team legs on one team; on opposing teams |

Leg notation: `PTS.yes` is a YES on a points rung (a floor); `PTS.no` is a NO (a ceiling). A trailing `*` marks a `*PROT` contract. `SCO` pools points, threes and points-rebounds-assists; in the NHL it is skater points. `SPREAD.no` on team X means X does not win by the rung or more. So `oth SPREAD.no` reads "the player's own team is not beaten by that margin".

**Pair correlation φ.** For each leg take the residual: outcome minus ask, minus the cell's average of that difference (so a cell whose legs all run below their asks does not look correlated). φ is the sum of residual products over the sum of √(a₁(1−a₁)a₂(1−a₂)). Zero means independent; positive means the legs win and lose together. The ± is one standard error clustered by game. φ can exceed 1 for ladders because it is scaled by the asks, not by realised variance.

**Joint probability from φ:** P(both) = p₁p₂ + φ·√(p₁q₁p₂q₂), kept inside the feasible range [max(0, p₁+p₂−1), min(p₁, p₂)].

**Joint gain** G = P(both) ÷ (p₁p₂). **Miss ratio** κ = P(B misses | A hits) ÷ P(B misses); below 1 the legs win together (the CLA-077 convention).

**Residual difference** (used in §3): mean of (hit − ask) on the player leg when the script event happened, minus the same when it did not, with a game-clustered standard error.

## 2. Correlation table

All rows are real placed Kalshi legs. "Out-of-sample gain" is the walk-forward test of §7.3: the change in Brier score for one leg when the other leg's result and the as-of φ are used. Negative means the correlation estimate helped. A dash means the cell was not scored separately.

Status: **Firm** = either |z| ≥ 3 in sample with an out-of-sample gain at z ≤ −2, or |z| ≥ 2.5 in sample with the same result in an earlier study built from a different leg sample (tracked legs instead of placed legs; the game windows overlap, so these are not fully independent). **Tentative** = |z| between about 2 and 3, or no out-of-sample support. **None** = indistinguishable from zero with a useful sample. **Not measurable** = the script leg missed in fewer than 5 games, so the cell cannot show dependence either way.

### 2.1 Same player (NBA)

| Pairing | Pairs | Games | Joint hit | Product of asks | φ ± SE | Out-of-sample gain | Status |
|---|---|---|---|---|---|---|---|
| Scoring YES + scoring YES | 232 | 67 | 68.5% | 71.8% | +0.72 ± 0.13 | −0.050 ± 0.021 | Firm, aligned |
| Scoring NO + scoring NO | 290 | 76 | 80.7% | 78.8% | +0.48 ± 0.14 | −0.014 ± 0.009 | Firm, aligned (replicates +0.38 in `research/correlation`) |
| Assists YES + scoring YES | 333 | 84 | 69.4% | 72.9% | +0.23 ± 0.10 | −0.004 ± 0.005 | Tentative, aligned |
| Rebounds YES + scoring YES | 487 | 98 | 67.8% | 72.6% | +0.21 ± 0.11 | −0.002 ± 0.004 | Tentative, aligned |
| Scoring NO + scoring YES | 225 | 70 | 71.1% | 76.7% | −0.12 ± 0.04 | −0.001 ± 0.001 | Tentative, opposed |
| Assists NO + scoring YES | 152 | 46 | 78.9% | 78.0% | −0.12 ± 0.05 | — | Tentative, opposed |
| Assists NO + rebounds YES | 129 | 53 | 79.8% | 81.2% | −0.12 ± 0.06 | — | Tentative, opposed |
| Rebounds NO + scoring NO | 407 | 94 | 79.6% | 78.5% | +0.09 ± 0.06 | — | None |
| Assists YES + rebounds YES | 258 | 85 | 74.4% | 74.0% | +0.01 ± 0.07 | — | None |

Selected single cells behind those families: points YES + threes YES +0.71 ± 0.19 (100 pairs, 48 games) and +0.60 ± 0.14 for the `*PROT` version (61 pairs, 20 games); points NO + threes NO +0.56 ± 0.17 (257, 73); `*PROT` assists YES + points YES +0.68 ± 0.23 (52, 19); `*PROT` points YES + rebounds YES +0.46 ± 0.19 (79, 21); `*PROT` points YES + rebounds NO −0.30 ± 0.11 (40, 17). The scoring pool includes a few points-rebounds-assists legs, which overlap points by construction.

### 2.2 Different players (NBA)

| Pairing | Pairs | Games | Joint hit | Product of asks | φ ± SE | Out-of-sample gain | Status |
|---|---|---|---|---|---|---|---|
| Teammates: assists YES + scoring YES | 1,343 | 111 | 66.7% | 70.0% | +0.13 ± 0.05 | −0.0020 ± 0.0011 | Tentative, aligned |
| Teammates: assists NO + rebounds YES | 753 | 85 | 79.3% | 80.8% | +0.11 ± 0.05 | — | Tentative |
| Teammates: assists YES + scoring NO | 1,094 | 75 | 72.7% | 75.4% | −0.08 ± 0.03 | −0.0002 ± 0.0004 | Tentative, opposed (replicates −0.07) |
| Teammates: rebounds NO + scoring YES | 999 | 87 | 73.0% | 76.5% | −0.07 ± 0.02 | −0.0004 ± 0.0002 | Tentative, opposed |
| Teammates: scoring YES + scoring YES | 1,592 | 119 | 59.6% | 69.6% | +0.02 ± 0.03 | — | None |
| Teammates: scoring NO + scoring NO | 2,786 | 119 | 78.5% | 79.0% | −0.04 ± 0.03 | — | None |
| Teammates: rebounds YES + rebounds YES | 1,073 | 136 | 76.4% | 77.0% | +0.04 ± 0.04 | — | None |
| Opponents: scoring YES + scoring YES | 1,928 | 112 | 63.4% | 70.6% | +0.03 ± 0.03 | — | None |
| Opponents: scoring NO + scoring NO | 2,822 | 111 | 78.0% | 78.6% | +0.03 ± 0.02 | — | None |
| Opponents: assists NO + scoring YES | 1,066 | 72 | 68.1% | 77.1% | −0.09 ± 0.05 | — | None (z −1.9) |

Of the 51 NBA teammate and opponent families with at least 60 pairs, every φ is inside ±0.14 and 45 are inside ±0.07. Note the two scoring-YES rows: the joint hit rate is 7 to 10 points below the product of asks with φ near zero. That is the legs missing their own asks, not the legs fighting each other.

### 2.3 Player legs with team and game legs (NBA)

"Miss games" is the number of games in which the script leg (the second leg) missed.

| Player leg | Script leg | Pairs | Games | Miss games | φ ± SE | Status |
|---|---|---|---|---|---|---|
| Scoring YES | Own team total YES | 88 | 20 | 4 | +0.30 ± 0.26 | Not measurable |
| Scoring YES | Opponent team total YES | 107 | 20 | 4 | +0.08 ± 0.09 | Not measurable |
| Scoring YES | Game total YES | 576 | 41 | 8 | +0.01 ± 0.06 | None |
| Scoring YES | Game total NO | 681 | 33 | 6 | −0.02 ± 0.03 | None |
| Scoring YES | Opponent spread NO (own team not blown out) | 507 | 39 | 11 | +0.24 ± 0.12 | Tentative, aligned |
| Scoring YES | Own spread NO (own team does not win big) | 459 | 37 | 10 | −0.06 ± 0.08 | None |
| Rebounds YES | Opponent spread NO | 352 | 50 | 13 | +0.26 ± 0.14 | Tentative, aligned |
| Rebounds YES | Own spread NO | 335 | 47 | 12 | −0.02 ± 0.11 | None |
| Rebounds YES | Game total YES | 444 | 40 | 8 | −0.08 ± 0.08 | None (see §3.1) |
| Rebounds YES | Game total NO | 461 | 37 | 7 | +0.10 ± 0.06 | None |
| Rebounds YES | Opponent team total YES | 90 | 17 | 5 | −0.15 ± 0.07 | Tentative, opposed |
| Assists YES | Own spread NO | 172 | 39 | 11 | −0.15 ± 0.08 | None (z −1.9) |
| Scoring NO | Own spread NO | 574 | 53 | 13 | +0.08 ± 0.06 | None |
| Scoring NO | Opponent spread NO | 556 | 49 | 11 | −0.10 ± 0.05 | Tentative, opposed |
| Scoring NO | Game total NO | 712 | 36 | 6 | −0.04 ± 0.02 | None |
| Scoring NO | Game total YES | 689 | 32 | 5 | −0.09 ± 0.10 | None |
| Any player leg | Own or opponent team total NO | 70–194 | 12–17 | 0–3 | — | Not measurable |

The `*PROT` points YES cell inside "opponent spread NO" is +0.40 ± 0.18 (158 pairs, 21 games). The out-of-sample gain for the two "not blown out" rows is nil: −0.0003 ± 0.0029 (scoring) and 0.0000 ± 0.0015 (rebounds).

Team-level pairs in the NBA: team total YES + game total YES +0.32 ± 0.14 (186 pairs, 28 games), which is partly structural; spread NO + same team's total YES −0.32 ± 0.16 (98, 28).

### 2.4 NHL

| Pairing | Pairs | Games | Joint hit | Product of asks | φ ± SE | Out-of-sample gain | Status |
|---|---|---|---|---|---|---|---|
| Teammates: points NO + points NO | 1,833 | 90 | 77.1% | 72.3% | +0.15 ± 0.05 | −0.0016 ± 0.0012 | Firm, aligned (replicates +0.146 ± 0.037 in CLA-077 and +0.14 in `research/correlation`) |
| Opponents: points NO + points NO | 1,925 | 86 | 74.0% | 72.3% | −0.01 ± 0.03 | — | None |
| Teammates: goal NO + goal NO | 575 | 20 | 84.7% | 81.5% | 0.00 ± 0.02 | — | None |
| Teammates: assists NO + points NO | 218 | 8 | 73.4% | 79.8% | +0.35 ± 0.13 | — | Tentative (8 games) |
| Points NO + own team spread NO | 138 | 25 | 60.1% | 70.4% | +0.31 ± 0.17 | −0.0033 ± 0.0042 | Tentative, aligned |
| Points NO + opponent spread NO | 150 | 26 | 62.0% | 73.5% | −0.22 ± 0.09 | −0.0045 ± 0.0026 | Tentative, opposed |
| Goal NO + own team spread NO | 100 | 20 | 65.0% | 75.3% | +0.13 ± 0.12 | — | None, same sign |
| Goal NO + opponent spread NO | 109 | 19 | 62.4% | 77.5% | −0.09 ± 0.08 | — | None, same sign |
| Points NO + game total NO | 267 | 22 | 82.8% | 74.0% | −0.01 ± 0.04 | 0.0000 ± 0.0000 | Not measurable (total leg missed in 3 games) |
| Goal NO + game total NO | 209 | 18 | 84.2% | 78.7% | +0.10 ± 0.08 | — | Not measurable (4 games) |

### 2.5 NFL, NCAAB, NCAAF, MLB

| Sport | Pairing | Pairs | Games | φ ± SE | Out-of-sample gain | Status |
|---|---|---|---|---|---|---|
| NFL | Same team: passing yards NO + receiving yards NO | 113 | 17 | +0.38 ± 0.12 | −0.010 ± 0.004 | Firm on the numbers, provisional (5 dates) |
| NFL | Same team: passing yards YES + receiving yards YES | 61 | 10 | +0.49 ± 0.21 | — | Tentative, aligned |
| NFL | Same team: receiving yards NO + touchdown NO | 512 | 17 | +0.11 ± 0.04 | −0.0006 ± 0.0002 | Tentative, aligned |
| NFL | Same team: receiving yards YES + rushing yards YES | 64 | 11 | −0.16 ± 0.06 | — | Tentative, opposed |
| NFL | Same team: rushing yards NO + touchdown NO | 210 | 14 | −0.10 ± 0.05 | — | Tentative, opposed |
| NFL | Same team: receiving yards NO + receiving yards NO | 426 | 29 | +0.03 ± 0.04 | — | None |
| NFL | Opponents: receiving yards NO + touchdown NO | 577 | 18 | −0.08 ± 0.04 | — | None (z −1.9) |
| NCAAB | Spread NO + total YES, same game | 306 | 90 | −0.16 ± 0.08 | −0.0010 ± 0.0008 | Tentative, opposed (joint 68.6% against 72.6% at asks) |
| NCAAB | Spread NO + total NO | 113 | 46 | +0.02 ± 0.14 | — | None |
| NCAAB | Two rungs of one total (YES + YES) | 191 | 71 | +1.32 ± 0.30 | — | Structural |
| NCAAF | All same-game pairs | 42 | 21 | — | — | Not measurable |
| MLB | — | 0 | 0 | — | — | Out of season |

One NFL cell has no obvious mechanism and is not used: opposing receivers, one NO and one YES, +0.36 ± 0.12 on 12 games.

### 2.6 Reading the table

About 170 family cells were examined, so 8 or 9 would reach |z| ≥ 2 by chance. The cells marked Firm are the ones that survive either the out-of-sample test or an independent replication. Everything marked Tentative should be read as a direction to log, not a number to price with.

## 3. Game scripts in the NBA: star floors, team totals, blowouts and minutes

### 3.1 YES floors against box-score script events

Sample: real Kalshi YES legs from the forward tracker with a last pre-tip ask of 80–98¢ (2,515 legs, 88 games, 15 dates, Dec 3–25). The script events are defined on the final score against the DraftKings close. They are diagnostics: an event such as "not beaten by 15" is not a contract we can buy at its base rate. §2.3 holds the versions built from real spread and total legs.

| Player leg | Script event | P(event) | Miss rate if event | Miss rate if not | κ | Residual difference | Games without the event |
|---|---|---|---|---|---|---|---|
| Points YES (579) | Own team scores above implied total − 14 | 90.2% | 13.0% | 24.6% | 0.92 | +12.5 ± 6.6 | 16 |
| | Game total above close − 20 | 92.7% | 14.0% | 16.7% | 0.99 | +3.2 ± 4.7 | 6 |
| | Own team not beaten by 15 or more | 87.6% | 12.2% | 27.8% | 0.86 | +15.3 ± 5.7 | 22 |
| | No 15-point margin either way | 75.5% | 12.8% | 18.3% | 0.91 | +5.1 ± 3.3 | 22 |
| Rebounds YES (898) | Own team above implied total − 14 | 89.1% | 12.8% | 13.3% | 1.00 | +0.7 ± 3.8 | 16 |
| | Game total above close − 20 | 92.8% | 13.4% | 4.6% | 1.05 | −9.2 ± 2.5 | 6 |
| | Own team not beaten by 15 or more | 86.7% | 11.2% | 23.5% | 0.87 | +12.3 ± 4.0 | 22 |
| | No 15-point margin either way | 73.6% | 10.3% | 19.8% | 0.80 | +9.6 ± 2.3 | 22 |
| Assists YES (499) | Own team above implied total − 14 | 89.6% | 12.1% | 21.2% | 0.93 | +8.1 ± 4.9 | 16 |
| | Own team not beaten by 15 or more | 88.2% | 12.3% | 18.6% | 0.94 | +7.1 ± 5.0 | 22 |
| Threes YES (539) | Own team above implied total − 14 | 90.5% | 11.7% | 21.6% | 0.93 | +9.4 ± 6.3 | 16 |
| | Own team not beaten by 15 or more | 88.1% | 11.6% | 20.3% | 0.92 | +8.8 ± 5.1 | 22 |
| All YES (2,515) | Own team above implied total − 14 | — | — | — | — | +6.6 ± 3.6 | 16 |
| | Game total above close − 20 | — | — | — | — | −1.2 ± 3.0 | 6 |
| | Own team not beaten by 15 or more | — | — | — | — | +11.3 ± 2.8 | 22 |
| | No 15-point margin either way | — | — | — | — | +5.0 ± 1.5 | 22 |

Split at the median date (Dec 11), first half then second half:

| Cell | First half | Second half |
|---|---|---|
| Points YES, own team above implied − 14 | +12.3 ± 11.0 | +12.8 ± 8.4 |
| Points YES, not beaten by 15 | +17.9 ± 9.5 | +13.8 ± 7.0 |
| Rebounds YES, no 15-point margin | +9.0 ± 3.6 | +10.0 ± 3.1 |
| Rebounds YES, not beaten by 15 | +6.7 ± 4.9 | +16.6 ± 5.5 |
| All YES, not beaten by 15 | +10.3 ± 4.1 | +12.1 ± 3.8 |

Readings:

- **Floor with own team total.** The sign is positive for points, assists and threes, at about two standard errors for points and less for the others. Rebounds show nothing. With a 90% script leg, κ is 0.92: a points floor that normally misses 14% of the time misses 13% when the team-total floor hits. That is one point of hit probability.
- **Floor with the game total.** No relation for points. For rebounds the sign is negative (floors missed less often in the six very low-scoring games), which fits the mechanism that missed shots create rebounds. Six games is too few to enforce anything; it is logged as a shadow veto (§8, V6).
- **Floor with not being blown out.** This is the strongest and most stable script effect, and it holds for every stat. It is a statement about minutes, covered next.

### 3.2 Blowouts and starters' minutes

Sample: 890 player-games by established starters (prior-10 minutes ≥ 28, prior-20 points ≥ 15) in 227 lined games, Nov 4 – Dec 25. "Minutes" is actual minus the prior-10 average. "Short" is the share finishing 5 or more minutes below it. "Floor proxy" is the share scoring at least 60% of the prior-20 mean (87% overall).

By final margin, from the player's side:

| Final margin | Player-games | Minutes | Short by 5+ | Points vs prior mean | Floor proxy |
|---|---|---|---|---|---|
| Lost by 20 or more | 73 | −4.4 | 37% | −4.8 | 70% |
| Lost by 10–19 | 153 | +0.6 | 7% | −0.8 | 85% |
| Within 9 | 427 | +1.4 | 6% | +0.6 | 89% |
| Won by 10–19 | 159 | −0.5 | 12% | +1.4 | 91% |
| Won by 20 or more | 78 | −4.2 | 45% | −1.2 | 81% |

By margin after three quarters (a live feature):

| Margin after Q3 | Player-games | Minutes | Short by 5+ | Floor proxy | Final margin of 20+ |
|---|---|---|---|---|---|
| Down 20 or more | 70 | −4.9 | 40% | 69% | 67% |
| Down 10–19 | 128 | +0.3 | 9% | 84% | 16% |
| Within 9 | 472 | +1.6 | 5% | 90% | 3% |
| Up 10–19 | 145 | −1.0 | 13% | 91% | 17% |
| Up 20 or more | 75 | −4.9 | 49% | 77% | 64% |

By closing spread (the only pre-game version):

| Closing line | Player-games | Games | Minutes | Short by 5+ | Points vs prior mean | Floor proxy | Final margin of 20+ |
|---|---|---|---|---|---|---|---|
| Favorite by 10 or more | 85 | 37 | −1.0 | 22% | +0.5 | 86% | 20% |
| Favorite by 5–9.5 | 186 | 83 | −0.1 | 14% | +0.6 | 87% | 11% |
| Inside 5 | 414 | 103 | +0.3 | 11% | −0.2 | 88% | 18% |
| Underdog by 5–9.5 | 143 | 79 | −0.1 | 10% | +0.2 | 86% | 17% |
| Underdog by 10 or more | 62 | 32 | −1.0 | 23% | −3.0 | 79% | 23% |

The blowout penalty is large once the blowout has happened and is symmetric in minutes. Winning stars keep most of their scoring floor (81%); losing stars do not (70%). Before the game the spread separates outcomes only weakly: a 20-point margin happens 11–23% of the time in every spread bucket.

### 3.3 Does the ask already price the spread?

Same real YES legs as §3.1, grouped by the player's team closing line. The value is hit rate minus ask.

| Closing line | Points YES legs | Hit − ask | All YES legs | Hit − ask |
|---|---|---|---|---|
| Favorite by 8 or more | 88 | +5.4 ± 3.3 | 400 | +1.5 ± 1.6 |
| Favorite by 3–7.5 | 117 | 0.0 ± 2.8 | 511 | −0.5 ± 1.6 |
| Inside 3 | 183 | −0.3 ± 2.3 | 789 | −0.4 ± 1.2 |
| Underdog by 3–7.5 | 117 | −3.4 ± 3.2 | 470 | −1.4 ± 1.9 |
| Underdog by 8 or more | 74 | −1.4 ± 4.6 | 345 | −2.2 ± 2.8 |

The ordering runs the expected way and no bucket is significant. The gap between the two ends for all YES legs is +3.7 ± 3.2 points. The market prices most of the underdog penalty, which matches CLA-117's result that the closing spread adds nothing to a minutes model. A pre-game spread filter is therefore a shadow flag here, not a veto.

## 4. NHL skater legs with totals and spreads

The real-pair evidence is in §2.4. Three points.

1. **Teammates' points NO legs win together** (+0.15 ± 0.05; joint 77.1% against 72.3% at asks). Opponents' do not (−0.01 ± 0.03). This agrees with CLA-077 (+0.146 ± 0.037 on tracker legs) and with the December correlation study (+0.14), which used different leg samples.
2. **The script leg for a skater's NO is his own team's result, with the sign that matters.** A points NO is aligned with his own team failing to win by the spread rung (+0.31 ± 0.17) and opposed to the opponent failing to win by it (−0.22 ± 0.09). Goal NO legs show the same two signs at half the size. A team that keeps the game close or wins is a team whose skaters are scoring. This matches CLA-077's finding that the own-team total, not the opponent's, carries the information.
3. **Game total NO legs at the rungs actually bought cannot be tested.** The placed total NO legs sat mostly at rungs 9 and 10 and hit 94% of the time in the paired sample; the leg missed in 3 of 22 games. φ is −0.01 ± 0.04, but that standard error is not trustworthy with three miss games. CLA-077 measured κ of 0.81 for "game goals ≤ 9" on tracker legs, with its own caveat that a fixed rung mixes games with different pre-game expectations. The two results do not contradict each other; neither supports treating a 92–98¢ total NO as a partner that lifts a skater NO by more than about one point.

For reference, the placed NHL game legs by rung: total NO at rung 9 was priced 82.1¢ and hit 78.1% (32 games); at rung 10, 91.0¢ and 93.3% (15); total YES at rung 4, 88.8¢ and 96.4% (28); spread NO at rung 3, 81.8¢ and 75.0% (44 legs in 41 games).

## 5. Joint hit probability of common stacks

### 5.1 Two-leg stacks from the table

Prices are typical asks for each leg type. "Joint" applies the measured φ. "Net at 5.7%" is the expected value of the same-game pair relative to two independent legs at the same prices if the maker adds 5.7% to the price (§6); below 1.00 the pair costs more than its dependence returns. The last column is the φ that a 5.7% charge would require to break even.

| Stack | p₁ | p₂ | φ | Product | Joint | G | κ | Net at 5.7% | φ needed |
|---|---|---|---|---|---|---|---|---|---|
| NBA same player: points YES + threes YES | 86% | 87% | +0.72 | 74.8% | 83.2% | 1.112 | 0.25 | 1.05 | 0.37 |
| NBA same player: points NO + threes NO | 89% | 89% | +0.48 | 79.2% | 83.9% | 1.059 | 0.52 | 1.00 | 0.46 |
| NBA same player: points YES + rebounds YES | 86% | 88% | +0.21 | 75.7% | 78.0% | 1.031 | 0.77 | 0.98 | 0.38 |
| NBA same player: scoring YES + other stat NO | 86% | 89% | −0.12 | 76.5% | 75.2% | 0.983 | 1.14 | 0.93 | 0.40 |
| NBA floor YES + opponent spread NO | 86% | 86% | +0.24 | 74.0% | 76.8% | 1.038 | 0.77 | 0.98 | 0.35 |
| NBA floor YES + own team total YES | 86% | 84% | +0.30 | 72.2% | 76.1% | 1.053 | 0.72 | 1.00 | 0.32 |
| NBA floor YES + game total YES | 86% | 84% | +0.01 | 72.2% | 72.4% | 1.002 | 0.99 | 0.95 | 0.32 |
| NBA teammates: assists YES + scorer YES | 83% | 82% | +0.13 | 68.1% | 70.0% | 1.028 | 0.87 | 0.97 | 0.27 |
| NBA teammates: two scoring YES | 82% | 82% | +0.02 | 67.2% | 67.6% | 1.005 | 0.98 | 0.95 | 0.26 |
| NHL teammates: points NO + points NO | 85% | 85% | +0.15 | 72.2% | 74.1% | 1.026 | 0.85 | 0.97 | 0.32 |
| NHL points NO + own team spread NO | 87% | 81% | +0.31 | 70.5% | 74.6% | 1.058 | 0.75 | 1.00 | 0.30 |
| NHL points NO + opponent spread NO | 87% | 85% | −0.22 | 73.9% | 72.0% | 0.974 | 1.15 | 0.92 | 0.35 |
| NFL passing yards NO + own receiver yards NO | 88% | 86% | +0.38 | 75.7% | 79.9% | 1.056 | 0.65 | 1.00 | 0.38 |
| NFL teammates: receiving YES + rushing YES | 78% | 77% | −0.16 | 60.1% | 57.3% | 0.954 | 1.16 | 0.90 | 0.20 |
| NCAAB spread NO + total YES | 88% | 83% | −0.16 | 73.0% | 71.1% | 0.974 | 1.13 | 0.92 | 0.34 |

These joints take the asks as the true leg probabilities. §7.1 shows asks on placed legs ran about 1 to 1.5 points high per leg in stacked games, so the realised joints are lower than the "Joint" column by 2 to 3 points. The G and κ columns are unaffected.

Only the same-player scoring pair clears a flat 5.7% charge, and it does not get one: CLA-080 found same-player pairs fully repriced by 8 to 15 makers in 16 of 16 probes. Three different-player cells sit at break-even (1.00) on point estimates that carry standard errors of 0.12 to 0.26. Nothing else pays.

### 5.2 Multi-leg blocks on real tickets

A block is every leg one ticket held from one game. Residual = joint hit rate minus the mean product of asks, with a game-clustered standard error.

| Block | Blocks | Games | Mean legs | Joint hit | Product of asks | Residual |
|---|---|---|---|---|---|---|
| All sports, 2 legs | 731 | 377 | 2.0 | 71.3% | 68.4% | +2.9 ± 2.0 |
| All sports, 3 legs | 280 | 174 | 3.0 | 62.9% | 62.0% | +0.8 ± 3.0 |
| All sports, 4–5 legs | 409 | 182 | 4.4 | 50.6% | 54.8% | −4.2 ± 3.1 |
| All sports, 6–9 legs | 411 | 179 | 7.0 | 41.4% | 41.7% | −0.3 ± 2.8 |
| All sports, 10+ legs | 214 | 93 | 14.2 | 20.6% | 23.3% | −2.8 ± 3.2 |
| NBA, 2 legs | 246 | 119 | 2.0 | 71.5% | 65.9% | +5.6 ± 3.1 |
| NBA, 3 legs | 148 | 85 | 3.0 | 64.9% | 64.5% | +0.4 ± 4.1 |
| NBA, 4–5 legs | 266 | 108 | 4.5 | 55.3% | 56.1% | −0.9 ± 3.9 |
| NBA, 6–9 legs | 320 | 135 | 7.0 | 42.5% | 42.2% | +0.3 ± 3.1 |
| NBA, 10+ legs | 168 | 75 | 13.9 | 23.2% | 24.0% | −0.8 ± 3.9 |
| NHL, 2 legs | 208 | 104 | 2.0 | 71.6% | 65.1% | +6.5 ± 3.9 |
| NHL, 3 legs | 77 | 52 | 3.0 | 68.8% | 62.4% | +6.4 ± 5.8 |
| NHL, 4–5 legs | 68 | 34 | 4.3 | 52.9% | 57.6% | −4.7 ± 9.3 |
| NHL, 10+ legs | 34 | 14 | 14.6 | 14.7% | 23.8% | −9.1 ± 6.2 |
| NFL, 2 legs | 105 | 42 | 2.0 | 61.9% | 65.8% | −3.9 ± 5.3 |
| NFL, 4–5 legs | 75 | 40 | 4.3 | 32.0% | 47.7% | −15.7 ± 5.7 |
| NCAAB, 2 legs | 150 | 91 | 2.0 | 76.7% | 76.6% | +0.1 ± 4.2 |
| Blocks with no `*PROT` leg | 1,697 | 524 | 4.5 | 56.7% | 55.4% | +1.3 ± 1.5 |
| Blocks with any `*PROT` leg | 348 | 41 | 6.8 | 44.5% | 51.2% | −6.6 ± 4.9 |
| All-`*PROT` blocks, 4–5 legs | 35 | 14 | 4.5 | 42.9% | 57.8% | −15.0 ± 10.1 |
| All YES, 2–5 legs | 449 | 186 | 2.8 | 58.8% | 59.0% | −0.2 ± 2.9 |
| All NO, 2–5 legs | 609 | 240 | 2.8 | 67.5% | 64.6% | +2.9 ± 2.5 |
| Mixed YES and NO, 2–5 legs | 362 | 181 | 3.1 | 63.3% | 66.1% | −2.9 ± 3.0 |

Readings:

- **For NBA blocks of any size the product of asks is the right joint probability.** A 14-leg NBA block hit 23.2% against 24.0% at asks. Stacking different players in one game neither helped nor hurt the joint.
- **NFL blocks ran well under their asks.** That is leg-level overpricing (rushing yards NO hit 77.8% at 85.8¢, touchdown NO 77.4% at 83.1¢ in the unique-leg table), not negative dependence: NFL φ values are mixed in sign.
- **`*PROT` blocks ran under their asks**, by the same mechanism. `*PROT` points YES legs hit 72.7% at an 86.4¢ ask (110 legs, 28 games) while same-player `*PROT` pairs are positively dependent.
- All-NO blocks did slightly better than all-YES and mixed blocks, in line with the opposed mixed-direction cells in §2.

## 6. How makers price same-game legs

**One added leg on a short ticket (GB-145, Dec 26).** Using the same-second control from CLA-076: the best maker's price divided by the product of the displayed leg asks.

| Added leg | Additions | Maker quoted | Mean price over product | Range |
|---|---|---|---|---|
| Same game as a base leg | 12 | 8 | +5.3% (median +6.1%) | +1.2% to +8.0% |
| Other game, same sport | 5 | 4 | +0.4% | +0.1% to +1.2% |
| Other core sport (NHL total, NCAAF spread) | 11 | 11 | +0.3% | −1.9% to +6.6% |

The eight same-game additions were priced 85–98¢ and included a `*PROT` threes YES, a `*PROT` rebounds YES, a spread NO and a total NO, all in one NBA game, within a minute of tip or in play. CLA-076 puts the central value at 5.7% and found it flat across leg price; CLA-077 found it did not follow the sign of the correlation. The maker declined to quote on 4 of the 12 same-game additions.

**Long tickets (CLA-080).** Price over product rises about 11% per doubling of legs per game pooled, 20% within date (148 fills, 18 dates). Same-player pairs are repriced in full.

**What the charge implies.** A surcharge s on a pair is the same as a pair correlation of s·√(p₁p₂/(q₁q₂)):

| Both legs priced | φ implied by 5.7% | Largest measured different-player φ |
|---|---|---|
| 82¢ | 0.26 | 0.13 (NBA teammates, assists YES + scoring YES) |
| 85¢ | 0.32 | 0.15 (NHL teammates, points NO) |
| 90¢ | 0.51 | 0.15 |
| 95¢ | 1.08 (not possible) | 0.15 |

A leg priced above 1/1.057 = 94.6¢ is charged more than it would cost if it were certain to hit whenever the base ticket hits. Put the other way, the fair same-game charge from §5.1 is +0.5% for two NBA teammates' scoring floors, +2.6% for NHL teammates' points NO, +2.8% for an assist floor with a teammate's scoring floor, +3.8% for a floor with "not blown out", and +5 to +6% for the three break-even cells. Makers are not pricing measured dependence; they are applying a flat same-game charge that exceeds it.

Limits of this section: one evening, one base ticket, one NBA game, the standard collection at a 1.3x ticket. No NHL, NFL or NCAAB same-game quote exists, and none on a Protected collection at 100x or more.

## 7. Walk-forward backtest

Design: dates are processed in order. For each slate date, every estimate uses only legs and pairs from earlier dates; the date's pairs are scored, then added to the history. Scores are reported for Nov 15 – Dec 25 (29 slate dates) so the first weeks serve as burn-in. Standard errors on score differences are clustered by date.

### 7.1 Leg level: is the ask calibrated?

Unique placed legs, n = 7,669. "As-of offset" adds the earlier mean of (hit − ask) for the leg's type (sport, stat, side, `*PROT` flag), shrunk with 50 pseudo-legs.

| Forecast | Brier, all dates | Brier, December (4,775 legs) | Mean forecast | Hit rate |
|---|---|---|---|---|
| Ask at placement | 0.1192 | 0.1166 | 85.4% | 85.0% |
| Ask + as-of type offset | 0.1196 | 0.1169 | 85.4% | 85.0% |

Calibration of the ask, for the 5,015 legs with at least 50 earlier legs of their type, grouped by the as-of estimate:

| Bucket | Legs | Mean ask | Hit rate |
|---|---|---|---|
| 65–70% | 130 | 69.1% | 69.2% |
| 70–75% | 203 | 73.4% | 72.9% |
| 75–80% | 395 | 78.5% | 75.7% |
| 80–85% | 782 | 83.2% | 84.1% |
| 85–90% | 1,364 | 87.4% | 88.4% |
| 90–95% | 1,491 | 91.7% | 91.1% |
| 95%+ | 511 | 95.6% | 95.7% |

Counted once each, placed legs are well calibrated at the ask and a type-level recalibration does not improve them. Inside same-game pairs the picture is worse, because legs in heavily stacked games are counted many times: there the two legs hit 86.1% and 84.8% against asks of 87.2% and 86.4%.

### 7.2 Pair level: joint probability

Non-ladder pairs in the test window: 94,947 pairs, 483 games, 29 dates. Joint hit rate 73.4%.

| Joint forecast | Mean forecast | Brier | Difference from product of asks |
|---|---|---|---|
| Product of asks | 75.8% | 0.1855 | — |
| Product of as-of recalibrated legs | — | 0.1855 | 0.0000 ± 0.0006 |
| Product of asks + as-of cell φ (shrunk by games/(games + 10)) | — | 0.1856 | +0.0001 ± 0.0000 |
| Product of asks + cell φ backed off to its relation | 76.0% | 0.1857 | +0.0002 ± 0.0001 |

Calibration of the joint forecast:

| Forecast bucket | Pairs | Product of asks | With overlay | Joint hit rate |
|---|---|---|---|---|
| Below 50% | 2,454 | 42.3% | 42.1% | 44.5% |
| 50–60% | 4,807 | 55.7% | 55.8% | 57.7% |
| 60–70% | 13,912 | 65.8% | 65.9% | 60.1% |
| 70–75% | 13,912 | 72.5% | 72.7% | 69.2% |
| 75–80% | 22,188 | 77.5% | 77.6% | 75.1% |
| 80–85% | 22,627 | 82.2% | 82.4% | 81.0% |
| 85%+ | 15,047 | 88.0% | 88.2% | 85.5% |

Decomposition of the shortfall, joint hit minus product of asks, in points:

| Sample | Pairs | Gap | From legs missing their asks | From dependence |
|---|---|---|---|---|
| All non-ladder pairs | 100,983 | −2.17 | −2.38 | +0.22 |
| Test window | 94,947 | −2.39 | −2.59 | +0.20 |
| NBA | 77,978 | −1.89 | −2.05 | +0.17 |
| NFL | 12,633 | −5.34 | −5.75 | +0.42 |
| NHL | 9,596 | −0.51 | −0.88 | +0.37 |
| NCAAB | 734 | +0.88 | +1.13 | −0.25 |
| Same player | 4,434 | −1.96 | −3.23 | +1.28 |
| Teammates | 36,036 | −2.20 | −2.46 | +0.25 |
| Opponents | 40,292 | −2.53 | −2.62 | +0.09 |

The joint forecast is 2.4 points too high and correlation has nothing to do with it. The overlay nudges the forecast up by 0.2 points (dependence is positive on average), which is the wrong direction for a forecast that is already too high, so Brier gets slightly worse.

### 7.3 Pair level: does the correlation estimate carry information?

To separate dependence from leg-level bias, score a different question: given leg A's result, does the as-of φ improve the forecast of leg B? The conditional forecast is a_B + φ·v·(y_A − a_A)/(a_A(1 − a_A)). Its Brier is compared with the ask's (0.1176 on these pairs), both directions averaged. Negative is better.

| Relation | Pairs | Games | Dates | Change with cell φ | Change with family φ |
|---|---|---|---|---|---|
| All non-ladder | 94,947 | 483 | 29 | +0.0002 ± 0.0001 | 0.0000 ± 0.0001 |
| Ladder | 1,547 | 274 | 18 | −0.0209 ± 0.0066 | −0.0209 ± 0.0066 |
| Same player | 4,144 | 177 | 21 | −0.0015 ± 0.0011 | −0.0037 ± 0.0016 |
| Teammates | 34,257 | 294 | 29 | +0.0001 ± 0.0001 | 0.0000 ± 0.0001 |
| Opponents | 38,353 | 282 | 27 | +0.0003 ± 0.0001 | +0.0001 ± 0.0001 |
| Player with own-team leg | 4,590 | 111 | 13 | +0.0003 ± 0.0002 | +0.0006 ± 0.0003 |
| Player with other-team leg | 4,515 | 108 | 14 | +0.0007 ± 0.0005 | +0.0009 ± 0.0008 |
| Player with game total | 6,732 | 94 | 13 | +0.0003 ± 0.0001 | +0.0002 ± 0.0000 |
| Team leg with game total | 1,624 | 251 | 16 | +0.0028 ± 0.0017 | +0.0028 ± 0.0017 |
| Two team legs, opposing teams | 405 | 76 | 12 | −0.0041 ± 0.0018 | −0.0041 ± 0.0018 |

By sport (non-ladder, family φ): NBA +0.0001 ± 0.0001; NFL −0.0001 ± 0.0003; NHL −0.0003 ± 0.0003; NCAAB −0.0007 ± 0.0004.

The estimate helps for ladders and same-player pairs. For the three relations that put a player leg with a team total, game total or spread, using the estimated correlation never helped, and for two of them (own-team legs and game totals) it made forecasts measurably **worse**. Those estimates are noise at current sample sizes. The family-level results for the cells of interest are in the "Out-of-sample gain" column of §2.

### 7.4 Block level

Blocks in the test window: 1,703 blocks, 412 games, 29 dates. Joint hit rate 54.4%.

| Joint forecast | Mean forecast | Brier |
|---|---|---|
| Product of asks | 55.3% | 0.1985 |
| Product of as-of recalibrated legs | 55.2% | 0.1992 |
| Product of asks × as-of lift for the sport and block size, capped at the lowest ask | 56.4% | 0.2007 |

| Product-of-asks bucket | Blocks | Product of asks | Lift model | Joint hit rate |
|---|---|---|---|---|
| Below 20% | 124 | 11.3% | 11.8% | 16.9% |
| 20–40% | 261 | 30.8% | 31.3% | 23.4% |
| 40–60% | 513 | 50.7% | 50.5% | 48.5% |
| 60–75% | 489 | 67.3% | 70.0% | 67.3% |
| 75%+ | 316 | 81.6% | 83.2% | 84.2% |

The plain product of asks is the best of the three. Blocks overlap (tickets on one slate share legs), so these 1,703 blocks hold far fewer independent observations than the count suggests; the game and date counts are the honest sample sizes.

### 7.5 Verdict

| Question | Answer |
|---|---|
| Does a general same-game correlation model improve joint hit forecasts? | No. Pair Brier 0.1857 against 0.1855; block Brier 0.2007 against 0.1985. |
| Where does a correlation estimate hold out of sample? | Ladders (z = −3.2) and same-player pairs (z = −2.4); provisionally the NFL passing pair and NHL teammates. |
| What is wrong with the joint forecast? | Leg-level overpricing in stacked games (−2.4 points per pair), concentrated in NFL legs and `*PROT` points floors. |

## 8. Stacking rules

"Enforce" means the evidence is enough to act on in ticket construction. "Shadow" means compute, log and grade without changing tickets. This is a specification; no builder code was changed. Rule IDs continue the CLA-077 numbering style but stand alone.

### 8.1 Rules

| ID | Rule | Evidence | Status |
|---|---|---|---|
| S1 | **One leg per player per ticket.** Never two rungs of one market, and never a YES and a NO on the same player or team market. | Ladder out-of-sample gain −0.021 ± 0.007; same-player φ up to +0.72; makers reprice same-player pairs in full | Enforce |
| S2 | **Ticket probability = product of leg probabilities**, except for pairs in the fixed table of §9.2. No other pairing gets a correlation adjustment, up or down. | §7.2–7.4 | Enforce as the model |
| S3 | **Nothing is added to a ticket for synergy.** A same-game leg must qualify as a standalone leg first. Alignment is a tie-breaker between two otherwise equal legs, never a reason to accept a lower-probability leg. | §5.1: only break-even cells, none above the maker's charge | Enforce |
| S4 | **Per-game cap for exposure, not for probability.** Different-player legs from one game do not lower the joint (NBA 14-leg blocks hit 23.2% against 24.0% at asks), but they fail on the same night and cost 5–6% per added leg on short tickets. Default: one leg per game per ticket when the slate has enough games; when a `*PROT` ladder has to stack because the slate is short, stack different players only and apply S5–S7. | §5.2, §6 | Enforce |
| S5 | **Star floors (`*PROT` YES) and the blowout.** Do not put more than two `*PROT` YES floors from one **team** on a ticket when that team is an underdog of 10 or more at the close. | §3.2: floor proxy 79% for stars on 10-point underdogs (62 player-games), 70% once beaten by 20. Pre-game effect on real legs is not significant (§3.3) | Shadow |
| S6 | **Live legs.** Do not add a starter's uncleared YES floor when the margin after three quarters is 20 or more either way. | §3.2: 40–49% of starters finish 5+ minutes short, against 5% in close games. Agrees with the CLA-100 live result | Enforce for live adds |
| S7 | **NHL.** One skater NO leg per team per ticket until the NHL same-game charge has been measured. If two are held, count them as one position for exposure. The script partner for a skater NO is his own team's spread NO or team total NO, never the opponent's. | §2.4, §4 | Enforce the cap; shadow the pairing |
| S8 | **NFL.** A quarterback's passing-yards leg and his own receiver's yards leg in the same direction count as one position. | φ +0.38 ± 0.12, out-of-sample −0.010 ± 0.004; 17 games | Enforce as an exposure count |
| S9 | **Capped rung.** If the safer ceiling rung on a player is at its exposure cap, choose a different player, in a different game where possible. Do not move to the tighter rung. | Owner rule. CLA-101: tighter rung 73.9%, safer rung on another player 92.1% | Enforce |
| S10 | **Protection.** Protected Picks is on for every Kalshi parlay. Every YES player prop is a `*PROT` contract. NO legs stay on the standard series. CLA-077 reports that the NHL has no `*PROT` series, so NHL player legs are NO legs only. | Owner rules | Enforce |
| S11 | **Re-quote check** (from CLA-077 P7, unchanged): after adding any same-game leg, read every quote and remove the leg if the best quote fell or the base maker dropped out. | §6: maker absent on 4 of 12 same-game additions | Enforce |

On NCAAB: this brief lists NCAAB among the six core sports, so the NCAAB cells are reported and V5 below applies wherever NCAAB legs are allowed. CLA-077 worked under an instruction that excluded NCAAB from Kalshi parlays. If that exclusion is still in force it takes precedence, and V5 then matters only for Dabble.

### 8.2 Vetoes: pairs that must not share a ticket

| ID | Do not pair | Measured | Status |
|---|---|---|---|
| V1 | Scoring YES with a NO on another stat for the **same player** (points floor with rebounds NO, assists NO or threes NO) | −0.12 ± 0.04; `*PROT` points YES + rebounds NO −0.30 ± 0.11 | Enforce (already implied by S1) |
| V2 | NHL skater points or goal NO with the **opponent's** spread NO | −0.22 ± 0.09 (points), −0.09 ± 0.08 (goals); out-of-sample −0.0045 ± 0.0026 | Shadow |
| V3 | NFL receiver yards floor with a **teammate's** rushing yards floor | −0.16 ± 0.06 (64 pairs, 11 games) | Shadow |
| V4 | NBA assists YES with a **teammate's** scoring NO; rebounds NO with a teammate's scoring YES | −0.08 ± 0.03 and −0.07 ± 0.02; the first replicates the December study | Shadow |
| V5 | NCAAB spread NO with total YES from the same game | −0.16 ± 0.08; joint 68.6% against 72.6% at asks (306 pairs, 90 games) | Shadow |
| V6 | NBA rebounds YES with the same game's total YES, or with the opponent's team total YES | −9.2 ± 2.5 points on six games; −0.15 ± 0.07 on real team-total legs | Shadow |
| V7 | NBA scoring NO with the opponent's spread NO ("own team stays close") | −0.10 ± 0.05 | Shadow |
| V8 | The CLA-077 vetoes V1–V4 (floor with total NO or own team total NO; underdog floor with a favorite cover leg; favorite's scoring NO with the favorite's cover) | Not re-tested here; the real team-total NO cells are not measurable (0–3 miss games) | Keep as issued |

### 8.3 Pairings that are aligned, and what to do with them

| Pairing | φ | Use |
|---|---|---|
| NBA floor YES with the opponent's spread NO at a high rung | +0.24 ± 0.12 | Shadow. Worth one point of conditional hit probability at an 86% script leg. Not a reason to add the spread leg. |
| NBA floor YES with own team total YES | +0.30 ± 0.26 | Shadow. Not measurable yet. |
| NBA assists YES with a teammate's scoring YES | +0.13 ± 0.05 | Shadow. Tie-breaker only. |
| NHL teammates' points NO | +0.15 ± 0.05 | Count as one position (S7). |
| NHL skater NO with own team spread NO | +0.31 ± 0.17 | Shadow; needs an NHL same-game quote. |
| NFL passing-game pair | +0.38 ± 0.12 | Count as one position (S8). |

### 8.4 Dabble (always exactly 16 legs)

- Slips stay at exactly 16 legs. Nothing here changes the count.
- At most one leg per player (S1). Same-player scoring pairs are the one place where dependence is large, and Dabble's handling of them is unmeasured.
- Apply V1–V7 in More/Less form: a More on a scorer with a Less on the same player's other stat; a Less on a skater with a leg that needs his team to stay close; a More on a receiver with a More on his team's rusher.
- NHL teammates' Less legs and the NFL passing pair count as one position each when spreading the 16 legs across games.
- No leg is added to a slip for alignment. Dabble's same-game adjustment has no measurement (CLA-055 lists it as an open probe).

### 8.5 Worked example in dollars

A $5.00 ticket is quoted at 10.0x and would pay $50.00. One more leg at 86¢ is wanted.

| Choice | Payout | Leg's conditional hit rate | Expected payout relative to the independent leg |
|---|---|---|---|
| Independent 86¢ leg | $58.14 | 86.0% | 1.000 |
| Same-game aligned 86¢ leg (floor with "not blown out", κ 0.77), 5.7% charge | $55.00 | 89.3% | 0.982 |
| Same-game unrelated 86¢ leg (two teammates' floors, κ 0.98), 5.7% charge | $55.00 | 86.3% | 0.949 |
| Same-game opposed 86¢ leg (κ 1.14), 5.7% charge | $55.00 | 84.0% | 0.924 |
| Independent 90.9¢ leg (pays the same $55.00) | $55.00 | 90.9% | 1.000 |

The best-aligned same-game leg buys 3.3 points of hit probability and gives up $3.14 of payout. An independent leg that pays the same $55.00 hits 90.9%, which is 1.6 points better than the aligned leg and 4.6 points better than the unrelated same-game leg. On hit probability at equal payout, the independent leg wins every row.

## 9. Implementation

### 9.1 Feature definitions

Computed per candidate leg from its ticker and the slate table:

| Feature | Definition |
|---|---|
| `sport` | One of nba, nfl, nhl, cbb, cfb, mlb. Any other sport: reject the leg. |
| `game` | Event segment of the ticker (for example `26DEC23DALSAC`). |
| `level` | `P` player prop; `T` spread, team total, moneyline; `G` total, first-half total. |
| `unit` | Player segment for `P`; team code for `T`; `GAME` for `G`. |
| `team_side` | `A` or `B` by the team's position in the game code; `G` for game legs. |
| `stat`, `side`, `prot`, `rung` | Series stem with `PROT` stripped, `yes`/`no`, whether the series carries `PROT`, threshold. |
| `stat_group` | `SCO` for PTS, PRA, 3PT (NHL: PTS); otherwise the stat itself. |
| `p` | Leg probability used by the builder. Until a calibrated value beats it, the ask (§7.1). |
| `abs_line`, `dog10` | Absolute closing spread for the player's team; true when the team is an underdog of 10 or more. |
| `q3_margin_abs20` | Live only: absolute margin after three quarters is 20 or more. |

Per pair of legs in one game:

| Feature | Definition |
|---|---|
| `relation` | same, ladder, tm, opp, own, oth, pg, tg, sameT, oppT, gg, exactly as in §1.3. |
| `family` | For same, tm, opp: sport + relation + the two `stat_group.side` labels sorted. For pg, own, oth: sport + relation + player label + script label. Otherwise sport + relation + both leg labels. |
| `phi` | Table value if the family is in §9.2, else 0. |
| `joint` | clip(p₁p₂ + φ·√(p₁q₁p₂q₂), max(0, p₁+p₂−1), min(p₁, p₂)). |
| `kappa`, `G` | ((p₁ − joint)/p₁)/q₂ and joint/(p₁p₂). |
| `veto` | ID from §8.2 if the pair matches, else null. |

### 9.2 The fixed correlation table

Stored as `CLA-104_scripts/cla104_phi_table.json`. Only Firm cells carry a non-zero value for probability. Tentative cells are present with `use: "shadow"` so they are logged and graded but do not change any number the builder acts on.

| Family | φ | Shrunk value to use | Use |
|---|---|---|---|
| `* ladder *` | n/a | joint = min(p₁, p₂) for same-direction rungs; forbidden otherwise | Structural (S1) |
| `nba same SCO.yes+SCO.yes` | +0.72 | +0.49 | Probability, if S1 is ever waived |
| `nba same SCO.no+SCO.no` | +0.48 | +0.45 | Probability, if S1 is ever waived |
| `nhl tm SCO.no+SCO.no` | +0.15 | +0.07 | Exposure count; shadow for probability |
| `nfl tm PASSYDS.no+RECYDS.no` | +0.38 | +0.19 | Exposure count; shadow for probability |
| All Tentative rows of §2 | as listed | — | Shadow |
| Everything else | 0 | 0 | Product of legs |

"Shrunk value" is the mean as-of estimate the walk-forward actually used in the test window (games/(games + 10) shrinkage), which is the number that earned the out-of-sample result.

### 9.3 Pseudocode

```
for each candidate ticket T:
    reject T if any leg.sport not in CORE6
    reject T if any YES player prop is not a *PROT contract
    for each game g in T:
        block = legs of T in g
        for each pair (x, y) in block:
            rel = relation(x, y)
            if rel == "ladder":                 reject T            # S1
            if rel == "same":                   reject T            # S1
            v = veto(x, y)                                           # 8.2
            if v is enforced:                   reject T
            log pair record (family, phi, joint, kappa, G, veto=v)
        block_p = product(leg.p for leg in block)                    # S2
        positions = count_positions(block)                           # S7, S8 merge pairs
        log block record (n_legs, positions, block_p, min_p)
    if any game has more than GAME_CAP positions:  reject T or drop lowest-p leg   # S4
    ticket_p = product(block_p over games)
    emit shadow record

on rung cap hit for (player, rung):                                  # S9
    choose another player (different game first); never a tighter rung on the same player
```

`GAME_CAP` is 1 on slates with at least as many eligible games as the ticket needs legs, and otherwise the smallest value that lets the ticket reach its target (the CLA-080 cap ladder already walks this).

### 9.4 Prototype

`CLA-104_scripts/cla104_same_game_joint.py` implements the leg parser, `relation`, `family`, the table lookup, `pair_joint`, `block_joint`, the veto matcher and the shadow record writer, with a `--selftest` that checks the §5.1 values (for example `pair_joint(0.86, 0.87, 0.72)` = 0.832). It reads a JSON list of legs and writes JSONL. It imports nothing from production and touches no database. **It has not been executed**: Python is refused in this runner. Run the self-test before any use.

Integration points for whoever wires it: the gate at `research/live_snipe/preplacement_gate.py` and the booster builder at `research/live_snipe/tail_total_boosters.py`. Neither file was read or changed in this session.

### 9.5 Shadow-output schema

One JSONL file per slate, `same_game_shadow_YYYY-MM-DD.jsonl`, three record types.

```json
{"rec":"pair","schema":"cla104.same_game.v1","slate":"2026-12-27","ticket_id":"…","sport":"nba","game":"26DEC27DALSAC",
 "leg_a":"KXNBAPTSPROT-…|yes","leg_b":"KXNBASPREAD-…|no","relation":"oth","family":"nba oth SCO.yes+SPREAD.no",
 "p_a":0.86,"p_b":0.86,"ask_a":0.86,"ask_b":0.86,"phi_table":0.24,"phi_use":"shadow","joint_indep":0.7396,
 "joint_phi":0.768,"kappa":0.77,"G":1.038,"veto":null,"quote_with":null,"quote_without":null,
 "ts_logged":"2026-12-27T15:02:11-08:00","result_a":null,"result_b":null}
{"rec":"block","schema":"cla104.same_game.v1","slate":"2026-12-27","ticket_id":"…","sport":"nba","game":"26DEC27DALSAC",
 "n_legs":3,"n_players":3,"n_prot":3,"positions":3,"block_p_product":0.636,"block_p_table":0.636,"min_p":0.84,
 "abs_line":11.5,"dog10":true,"s5_flag":true,"result":null}
{"rec":"ticket","schema":"cla104.same_game.v1","slate":"2026-12-27","ticket_id":"…","stake_usd":5.00,
 "n_legs":14,"n_games":9,"max_positions_per_game":2,"ticket_p_product":0.118,"ticket_p_table":0.118,
 "vetoes_hit":[],"shadow_vetoes_hit":["V4"],"rules_failed":[],"result":null}
```

`quote_with` and `quote_without` are filled only when the order-authorised role has already collected both quotes for its own purposes; a research job does not request quotes. Results are back-filled by the existing grader.

## 10. Promotion criteria

**A Tentative cell becomes an enforced veto or a probability entry** when all of the following hold on the forward shadow log:

1. At least 300 pairs from at least 30 games on at least 10 slate dates, with the script leg missing in at least 5 games.
2. φ has the same sign in both chronological halves.
3. |z| ≥ 3 with game-clustered standard errors, and the cell passes a Benjamini–Hochberg screen at 10% across every cell tested in that review.
4. The walk-forward conditional Brier change (§7.3) is negative at z ≤ −2 with date clustering.

**A cell is demoted** when its rolling 30-date φ changes sign, or |z| falls below 1 on 300 or more new pairs.

**The correlation overlay as a whole replaces the product rule for ticket probability** only if, on at least 1,500 graded blocks over at least 30 dates, block-level Brier beats the product of leg probabilities by 0.002 or more at z ≤ −2 (date-clustered) and the calibration slope of the joint forecast is between 0.9 and 1.1. Today it fails by 0.0022 in the wrong direction.

**A same-game pairing is admitted for payout** only when the measured price ratio on that ticket is at or below the cell's G minus one standard error. On today's numbers no different-player cell qualifies at a 5.7% charge.

**Status today:**

| Item | Status |
|---|---|
| S1, S2, S3, S4, S9, S10, S11 | Enforce |
| S6 (live), S7 cap, S8 count | Enforce |
| S5, V2–V7, aligned pairings of §8.3 | Shadow |
| Correlation overlay for ticket probability | Rejected for now (§7.5) |

## 11. Limits

- **Placed legs are selected legs.** The pair and block samples hold legs the builder chose, at asks logged at placement. Dependence estimates are less exposed to that selection than hit rates are, but the leg-level overpricing in §7 describes the builder's picks, not the market.
- **Inherited extracts.** `legs_u.jsonl` and `blocks.jsonl` came from an interrupted earlier run without saved programs. Outcomes were verified against an independent panel; asks were not.
- **Game-level rungs are not expressed against the closing line.** A "spread NO" pools rungs from 3 to 26 points. The §2.3 values are averages over that mix.
- **Thin cells.** Standard errors are clustered by game, which understates uncertainty when the script leg missed in only a handful of games; those cells are marked. NFL cells rest on 10–29 games and 4–5 dates. NCAAF has 42 pairs. MLB has none.
- **Many cells.** About 170 families and 190 single cells were tabulated. Only cells with out-of-sample support or independent replication are marked Firm.
- **One season, and December-heavy.** 4,775 of the 7,669 legs are from December. The tracker sample in §3 covers 15 dates.
- **Box-score script events are not contracts.** §3.1 shows what happens when a game goes a certain way; the purchasable version is in §2.3 and is weaker.
- **Quote width.** CLA-125 found that asks on wide quotes overstate hit rates. Width is not in these extracts, so wide-quote legs could not be filtered out.
- **Maker pricing rests on one evening** (§6). No NHL, NFL or NCAAB same-game quote exists, and none on a Protected collection.
- **Tooling.** Python and DuckDB were refused; all analysis is inline `jq`. The Python prototype is unexecuted.

## Appendix A. Files

All under `research/claude_architect/reports/CLA-104_scripts/`.

| File | Rows | Content |
|---|---|---|
| `legs_u.jsonl` | 7,669 | Inherited. Unique settled placed leg-sides: key, sport, stat, side, `prot`, ask `a`, outcome `y`, date, game, level, unit, team side, rung, ticket count |
| `blocks.jsonl` | 2,045 | Inherited. Same-game blocks with leg keys and joint outcome |
| `pairs.jsonl`, `wf_pairs.jsonl` | 70,539 each | Inherited, not used: no documentation of how they were built |
| `legs_m.jsonl` | 7,669 | `legs_u` plus the as-of type offset estimate `m`, the type key `t` and the count of earlier legs `np` |
| `pairs2.jsonl` | 102,784 | Every pair of unique legs in one game: relation, class, asks, as-of estimates, outcomes, rungs (1,801 ladder pairs included) |
| `wf2.jsonl` | 102,784 | Walk-forward joint forecasts: product of asks, recalibrated product, cell overlay, backed-off overlay |
| `wf3.jsonl` | 102,784 | Walk-forward as-of φ per pair at cell and family level, for the conditional test |
| `blocks2.jsonl` | 2,045 | Blocks joined to asks: product of asks, recalibrated product, lowest ask, outcome, counts of player, `*PROT` and YES legs |
| `cla104_phi_table.json` | — | The fixed table of §9.2 with every Tentative cell flagged `shadow` |
| `cla104_same_game_joint.py` | — | Prototype, unexecuted |
| `README.md` | — | Field notes, the method of each pass and golden values |

## Appendix B. Formulas

- Centered residual: e = y − a − mean(y − a) within the cell.
- φ = Σ e₁e₂ ÷ Σ √(a₁(1−a₁)a₂(1−a₂)). Standard error: √(G/(G−1) · Σ_g (Σ_{i∈g} (e₁e₂ − φ·v))²) ÷ Σ v, over G games.
- Joint = p₁p₂ + φ·√(p₁q₁p₂q₂), clipped to [max(0, p₁+p₂−1), min(p₁, p₂)]. G = joint ÷ (p₁p₂). κ = ((p₁ − joint)/p₁) ÷ q₂.
- Maker-implied φ for a surcharge s: s·p₁p₂ ÷ √(p₁q₁p₂q₂).
- Decomposition: y₁y₂ − a₁a₂ = [(y₁−a₁)a₂ + (y₂−a₂)a₁] + (y₁−a₁)(y₂−a₂).
- Conditional forecast: P(B | A's result) = a_B + φ·v·(y_A − a_A) ÷ (a_A(1 − a_A)), clipped to [0.005, 0.995].
- As-of shrinkage: cell φ × games/(games + 10); leg offset = Σ(y − a) ÷ (n + 50).
- Date-clustered standard error of a mean score difference: √(D/(D−1) · Σ_d (S_d − m·n_d)²) ÷ n, over D dates.
- Residual difference (§3): mean(hit − ask | event) − mean(hit − ask | no event); variance of each mean = Σ_g (Σ_{i∈g} e_i − m·n_g)² ÷ n².
