# CLA-341 — Leg-selection rules from NHL referee whistle rate (catalog item NHL-08)

Written December 27, 2026, 4:42–5:32 PM PT. Research only: no bet, RFQ, production edit, database or network call. Results for games on or after December 27 were not opened.

This brief is the NHL half of the referee topic. The NBA crew rules are in CLA-333; where the two overlap, the thresholds are the same.

## Executive summary

1. **No NHL referee rule should select, veto or re-price a leg.** Over four seasons (4,037 games with a rated crew), crew-bucket hit rates improved walk-forward Brier in 12 of 33 folds across eleven game-level leg types. No gain exceeded 0.0002.
2. **NHL legs on a Kalshi ticket are game-level only today.** No NHL Protected series exists in the series table, the pool, the fills ledger or the placed-leg file. The *PROT order therefore removes every NHL YES player prop, and the no-ceiling order removes every NHL player NO. Today's pool holds 38 NHL legs: 16 spreads and 22 team totals.
3. **NO Over 9.5 hits the same under every crew:** 92.8% under high-whistle crews, 92.7% under ordinary crews, 93.6% under low-whistle crews. Even perfect foresight of the whistle count would be worth at most 0.4 points for a high-whistle crew.
4. **The live referee veto costs boosters and buys nothing.** Replayed on December pregame crews it removes 23 of 87 games and leaves 3 of 11 slates with fewer than four booster games. Demoting it is Blaine's decision.
5. **When a booster is blocked or capped, switch game and keep the rung.** NO Over 8.5 hits 82.7% against 92.8% for NO Over 9.5. Placed NO Over 7.5 legs went 3 of 5 in December.
6. **One lead survives as a tag only.** Low totals are rarer under high-whistle crews: YES Over 3.5 hits 88.9% against 86.1% (same sign in four seasons, z 2.2). The bucket rule still failed walk-forward (better in 1 of 3 folds), and the gap is four to five times what the whistle count can explain.
7. **Same-game NHL legs are one unit, with or without an extreme crew.** A team that scores 6+ also wins by 3+ in 78% of cases, and every 10-goal game has a 6-goal team. The joint failure rate is 30.6%, 31.2% and 30.5% under high, ordinary and low crews.
8. **Dabble: no referee rule.** On 352 graded NHL slip legs the signed slope is +2.0 points per unit of crew z (SE 2.4).
9. **Deliverables:** the rule set (§4), an executed jq rule stage with shadow rows for today's 7 crews, 38 pool legs and four lint fixtures (§5, §6), a switch-game booster picker with fixtures, and promotion criteria (§7). No Python port was written; Python is refused in this runner.
10. **A fault in a sibling file:** CLA-333's shadow leg rows book all 45 NO-side legs at the YES-side quote (§3.9).

Evidence tags: **[M]** measured in this brief, **[C]** carried from an earlier brief, **[P]** proposed by judgment, **[H]** hypothesis.

---

## 1. What to do

### 1.1 Rules the data supports

| # | Rule | Basis |
|---|---|---|
| 1 | Book every NHL leg at the mid of its own side's quote when that quote is under 5c wide. The referee crew never shifts it | §3.3, §3.4 [M]; CLA-148, 156, 246, 333 [C] |
| 2 | Never add or drop an NHL leg because of the crew. An unknown crew counts as an ordinary crew | §3.3, §3.4 [M] |
| 3 | NHL NO Over boosters stay at 9.5 or higher. If one is blocked or at its cap, take another game at the same or a safer rung, or leave the ticket without it | §3.3, §3.7 [M]; standing order on rungs |
| 4 | Treat all legs from one NHL game as one unit for exposure and expected misses. One booster per game per ticket | §3.6 [M]; standing order on independent boosters |
| 5 | Record the crew, its z, its bucket and the live veto state on every pre-bet snapshot; code misses in the post-mortem | §4.3 |

### 1.2 Findings that change current practice

- **The veto has no support on any index build.** `check_nhl_referees` (`research/live_snipe/tail_total_boosters.py:899-926`, thresholds at lines 40–42, added in commit `e5fe9f6c9` on December 26 at 5:07 PM PT) blocks an NHL NO Over booster when the crew's power-play z or penalty-minute z is 1.0 or higher, or either raw index is over its cap, and fails closed when the index is missing. Three separate index builds now show no hit-rate gap (§3.3, §3.8).
- **The veto's cost is concentrated on short slates.** December 9 kept 1 of 3 games, December 13 kept 2 of 4, December 11 kept 3 of 4 (§3.8) [M].
- **The production crew index is not refreshed.** Today's context file says its index is "as of 12/8/26, not refreshed daily" (§5.1) [M].
- **NHL player props are off Kalshi tickets under the current orders** (§3.1). Any skater rule in the earlier referee briefs now applies to Dabble only.
- **Half of today's pregame NHL pool legs have no usable quote.** 13 of 24 are 5c or wider, all of them team totals (§5.2) [M].

### 1.3 What the data does not support

- A referee veto on NO Over 9.5, NO Over 10.5, team NO 6+ or any spread tail (§3.3, §3.4).
- A referee preference for low-total floors as a pricing rule (§3.5).
- Any referee rule on skater floors, skater ceilings or right-tail breakouts (§3.9) [C].
- A same-game haircut that depends on the crew (§3.6).
- Any Dabble rule (§3.10).
- Any referee rule for NFL, NCAAB, NCAAF or MLB. NBA is covered by CLA-333 [C].

### 1.4 Decisions for Blaine

1. **Keep referee whistle out of NHL leg selection.** Recommended. Nothing changes in live code.
2. **NHL referee veto:** demote from block to logged warning, let a missing index pass, and fix the name lookup behind the missing indices. Recommended. It is a production change and needs your yes. Until then the shadow row says `BLOCKED_PRODUCTION_VETO` and the rules follow the code.
3. **One booster per NHL game per ticket (`RW-I3`):** I set it to block because the standing order asks for independent boosters. On accuracy alone a same-game pair hits together more often than the product of its prices says (77.9% against 72.4%, §3.6). If you prefer a warning, it is one word in the stage.
4. **Low-total tie-break (`RW-B3`), off by default:** between two low-total floors priced within half a cent, take the game with the high-whistle crew. It changes no price. I would leave it off until the forward test in §7 has run; the walk-forward says the edge is not there.
5. **CLA-333's leg file:** do not read `p_book` on its NO-side rows until `pool_example.py` is fixed (§3.9). It is a research file with no live effect.

---

## 2. Scope, data and method

**Sports.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Every measurement here is NHL. The other five get no referee rule from this brief.

**Inputs (JSON and JSONL files only; no database was opened).**

| Input | Rows | Use |
|---|---:|---|
| `CLA-246_scripts/ref_asof.jsonl` | 4,535 games | As-of referee index and season-centred z, 2023-24 to Dec 22, 2026 |
| `CLA-084_scripts/feat.jsonl` | 4,535 games | Final scores, overtime flag |
| `CLA-246_scripts/shadow_ref_games_dec2026.jsonl` | 87 games | Pregame crews, Dec 8–26, with the production index |
| `research/loss_autopsy/legs_all.jsonl` | 1,829 NHL ticket-legs | Placed legs, Dec 1–22 |
| `CLA-088_scripts/legs_u.jsonl` | 446 graded NHL legs | Dabble slip legs, Oct 28–Dec 17 |
| `CLA-333_scripts/shadow_crew_rules_games_2026-12-27.jsonl` | 7 NHL games | Today's pregame crews, scored by the CLA-246 port |
| `research/context/2026-12-27.json` | 7 NHL games | Today's officials and the production crew index |
| `data/prewarm_pool/placer_compat_pool.json` | 38 NHL legs | Candidate pool, file stamped 4:50 PM PT |
| `research/discovery/gb145_rfq_experiments/series_table.json` | 12 NHL series | Which series exist |

**Feature definitions.**

- **Referee index.** Per referee, the sum of past game residuals (power-play chances per 60 minus the league's season-to-date mean, team terms removed) divided by games + 100, with 0.6 carried across seasons. The crew index is the sum over the two referees. Strictly prior-date (CLA-246 stage B) [C].
- **Centred z.** Index minus the mean, over the SD, of rated games of the current season strictly before the game.
- **Usable crew.** Fetched before puck drop, each referee has 10+ effective games, rating snapshot dated before the slate.
- **Bucket.** `HIGH` z ≥ +1.0, `LOW` z ≤ −1.0, `MID` otherwise, `UNKNOWN` if not usable.
- **Book price.** Mid of the leg's own side (`side_bid`, `side_ask`) when the quote is under 5c wide.
- **Family.** Legs that fail together when one team runs hot: that team's NO 6+ (or NO 5+), that team's NO win-by-N, and the opponent's YES 2+. NO Over legs form the game's high-total family, YES Over legs its low-total family.
- **Booster.** A NO leg on a game total, a team total or a spread.

**Panel.** 4,037 games have a rated crew and a centred z (778 `HIGH`, 2,556 `MID`, 703 `LOW`). 498 games have none: 321 at the start of 2023-24 while ratings warm up, 62 in the next two seasons, 115 in 2026-27 (105 with no crew on disk). For games before December 8 the crew is the list in the NHL game record, not a pregame post.

**Method.** Hit rates with binomial standard errors on games; game-clustered errors on legs. Walk-forward by season: bucket rates and the pooled rate are fitted on all earlier seasons, then scored on 2024-25, 2025-26 and 2026-27 (to December 22). Baselines are base rates, not prices: no quote history for NHL totals was joined here.

**Looks taken.** About 330 cells, slopes and folds. Leads: 1, carried from CLA-333 and still unconfirmed. Promotions: 0.

**What ran.** Python is refused in this runner. Every number came from single-line `jq` programs, saved as `CLA-341_scripts/an_*.jq` with their commands in the README.

---

## 3. Evidence

### 3.1 Which NHL legs can sit on a Kalshi ticket today [M]

| Check | Result |
|---|---|
| NHL series in the series table | 12: `KXNHLGAME`, `SPREAD`, `TOTAL`, `TEAMTOTAL`, `PTS`, `GOAL`, `AST`, `FIRSTGOAL`, `F10G`, `1P`, `1PSPREAD`, `1PTOTAL`. None Protected |
| NHL Protected tickers in the fills ledger, both pool files and the placed-leg file | 0 |
| Today's pool | 38 NHL legs: 16 `KXNHLSPREAD` NO, 22 `KXNHLTEAMTOTAL` (YES 2+ and NO 5+ or 6+). No player legs, no game totals |
| Placed NHL legs, Dec 1–22 | 1,634 of 1,829 were player NO ceilings; 26 were unprotected points YES |

Under the standing orders (YES player props must be `*PROT`; no player NO ceilings) no NHL player prop qualifies. NHL contributes moneylines, spreads, game totals and team totals. The referee question on Kalshi is therefore about game-level legs.

### 3.2 Mechanism size, and an upper bound from realised whistles [M]

Per unit of crew z, on 4,037 games: +0.21 power-play chances per 60 and +0.051 goals (SE 0.032). CLA-156 measured +0.20 chances and +0.06 goals on its own build [C].

The second table sorts games by the power-play chances actually called. No pregame forecast can beat it.

| Realised chances per 60 | Games | Mean | NO Over 9.5 hits | YES Over 3.5 hits | Win by 4+ | Mean goals |
|---|---:|---:|---:|---:|---:|---:|
| Under 4 | 870 | 2.7 | 95.2% | 82.6% | 12.9% | 5.87 |
| 4 to 6 | 1,530 | 4.7 | 93.4% | 86.5% | 15.7% | 6.10 |
| 6 to 8 | 1,266 | 6.6 | 92.3% | 87.6% | 17.5% | 6.28 |
| 8 or more | 869 | 9.1 | 89.0% | 91.0% | 21.1% | 6.64 |

Across the full range (6.4 chances) NO Over 9.5 moves 6.2 points, about 1 point per chance. A `HIGH` crew averages 6.03 chances against 5.58 for `MID` and 5.30 for `LOW`. So a perfect whistle forecast would be worth at most 0.4 points on a `HIGH` game and 0.7 points between the extremes. The true figure is lower, because blowouts cause penalties as well as the reverse. The standard error on a 780-game bucket is 0.9 points.

### 3.3 History by crew bucket [M]

2023-24 to December 22, 2026:

| Bucket | Games | NO Over 9.5 | NO Over 8.5 | YES Over 3.5 | YES Over 4.5 | NO win by 4+ | Mean goals |
|---|---:|---:|---:|---:|---:|---:|---:|
| `HIGH` | 778 | 92.8% | 82.0% | 88.9% | 80.5% | 82.6% | 6.28 |
| `MID` | 2,556 | 92.7% | 82.7% | 85.9% | 77.8% | 83.2% | 6.18 |
| `LOW` | 703 | 93.6% | 83.4% | 86.6% | 78.7% | 82.4% | 6.13 |
| No rated crew | 498 | 90.2% | 79.5% | 89.6% | 81.3% | 86.3% | 6.37 |

`HIGH` against the other rated games (3,259):

| Leg | `HIGH` | Rest | Difference | SE |
|---|---:|---:|---:|---:|
| NO Over 8.5 | 82.0% | 82.9% | −0.9 | 1.5 |
| NO Over 9.5 | 92.8% (722 of 778) | 92.9% (3,028 of 3,259) | −0.1 | 1.0 |
| NO Over 10.5 | 94.7% | 95.4% | −0.7 | 0.9 |
| YES Over 3.5 | 88.9% | 86.1% | +2.9 | 1.3 |
| YES Over 4.5 | 80.5% | 78.0% | +2.5 | 1.6 |

Team totals, per team (two rows per game):

| Bucket | Team rows | Team YES 2+ | Team YES 3+ | Team NO 5+ | Team NO 6+ |
|---|---:|---:|---:|---:|---:|
| `HIGH` | 1,556 | 81.6% | 60.7% | 78.2% | 90.1% |
| `MID` | 5,112 | 80.1% | 60.3% | 79.3% | 90.7% |
| `LOW` | 1,406 | 80.8% | 59.5% | 79.7% | 90.6% |

Margins: a win by 3+ occurs in 40.2%, 40.2% and 40.1% of `HIGH`, `MID` and `LOW` games.

The booster rungs matter far more than the crew: one rung tighter costs 10 points of hit rate; the most extreme crew costs under 1.

The unrated row is mostly October and November 2023 plus a three-week gap this season. Its fatter over tail (z about 1.9 against rated games) is season timing, not an "unknown crew" effect, and it is not the production fail-closed case.

### 3.4 Walk-forward [M]

Brier score with the pooled base rate, then with bucket rates, both fitted on earlier seasons only. Test games: 1,271, 1,290 and 485 (team legs: twice that).

| Leg | 2024-25 | 2025-26 | 2026-27 | Folds better |
|---|---|---|---|---:|
| NO Over 8.5 | 0.13697 → 0.13691 | 0.14661 → 0.14684 | 0.14862 → 0.14869 | 1 of 3 |
| NO Over 9.5 | 0.06852 → 0.06850 | 0.06623 → 0.06621 | 0.06342 → 0.06353 | 2 of 3 |
| NO Over 10.5 | 0.03930 → 0.03943 | 0.04789 → 0.04789 | 0.04892 → 0.04890 | 1 of 3 |
| YES Over 3.5 | 0.12503 → 0.12556 | 0.11174 → 0.11157 | 0.09959 → 0.09960 | 1 of 3 |
| YES Over 4.5 | 0.18592 → 0.18697 | 0.15743 → 0.15754 | 0.15457 → 0.15477 | 0 of 3 |
| NO win by 4+ | 0.14162 → 0.14162 | 0.13691 → 0.13688 | 0.14593 → 0.14616 | 1 of 3 |
| NO win by 5+ | 0.05217 → 0.05234 | 0.05204 → 0.05208 | 0.05622 → 0.05619 | 1 of 3 |
| Team YES 2+ | 0.16250 → 0.16270 | 0.15193 → 0.15189 | 0.14937 → 0.14947 | 1 of 3 |
| Team YES 3+ | 0.24184 → 0.24200 | 0.23724 → 0.23725 | 0.23771 → 0.23768 | 1 of 3 |
| Team NO 5+ | 0.16039 → 0.16043 | 0.16601 → 0.16596 | 0.18009 → 0.18018 | 1 of 3 |
| Team NO 6+ | 0.08297 → 0.08296 | 0.08406 → 0.08405 | 0.09088 → 0.09091 | 2 of 3 |

Twelve of 33 folds improve. The largest gain is 0.00017 (YES Over 3.5, 2025-26); the largest loss is 0.00105 (YES Over 4.5, 2024-25).

Calibration of the bucket rate for NO Over 9.5, predicted from earlier seasons against realised:

| Bucket | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| `HIGH` | 93.0% → 93.4% (196) | 93.2% → 92.2% (205) | 92.9% → 91.9% (62) |
| `MID` | 93.1% → 92.1% (850) | 92.5% → 92.7% (831) | 92.6% → 93.9% (325) |
| `LOW` | 93.7% → 93.8% (225) | 93.7% → 94.1% (254) | 93.9% → 91.8% (98) |

The pooled rate was 93.1%, 92.8% and 92.9% going in, and the leg hit 92.6%, 92.9% and 93.2%. The base rate is calibrated; the bucket adds nothing.

### 3.5 The low-total lead (`H4`) [M]

CLA-333 logged that totals of 3 or fewer are rarer under high-whistle crews. Rebuilt here on a different index:

| Season | `HIGH`: total ≤ 3 | Rest: total ≤ 3 | YES Over 3.5 gain | SE |
|---|---|---|---:|---:|
| 2023-24 | 36 of 315 (11.4%) | 99 of 676 (14.6%) | +3.2 | 2.3 |
| 2024-25 | 27 of 196 (13.8%) | 159 of 1,075 (14.8%) | +1.0 | 2.7 |
| 2025-26 | 18 of 205 (8.8%) | 147 of 1,085 (13.5%) | +4.8 | 2.2 |
| 2026-27 | 5 of 62 (8.1%) | 49 of 423 (11.6%) | +3.5 | 3.8 |
| All | 86 of 778 (11.1%) | 454 of 3,259 (13.9%) | +2.9 | 1.3 |

Among the 76 games with a true pregame crew (December 8–22): 0 of 6 `HIGH` games ended at 3 or fewer, against 9 of 70.

Reasons not to act on it:

- The bucket rule lost in walk-forward (§3.4): `LOW` games also beat `MID` games in the test seasons, so the relationship is not monotone.
- The realised-whistle bound in §3.2 allows about 0.6 points for a `HIGH` crew on this leg. The measured 2.9 is four to five times that.
- It is one of roughly 330 looks.
- There is no price history to say whether the market already has it.

It stays as tag `RW-H4`, with a forward test in §7.

### 3.6 Same-game dependence [M]

All 4,535 games. "Team" rows take each team in turn (9,070 rows).

| Event | Rate | If independent |
|---|---:|---:|
| A1: the team scores 6+ | 9.4% | |
| A2: the team wins by 3+ | 20.1% | |
| A3: the opponent is held to 0 or 1 | 19.2% | |
| A1 and A2 | 7.3% | 1.9% |
| A2 and A3 | 10.6% | 3.9% |
| A1 and A3 | 1.4% | 1.8% |
| Any of the three | 30.8% | 41.5% |
| Game total 10+ (per game) | 7.4% | |
| Game total 10+ and this team scores 6+ | 3.9% | 0.7% |
| Game total 10+ and a win by 5+ by either side (per game) | 1.2% | 0.4% |
| Some team scores 6+, given a total of 10+ (per game) | 100% | |

By bucket the any-of-three rate is 30.6% (`HIGH`), 31.2% (`MID`) and 30.5% (`LOW`). Total 10+ with a win by 5+ is 0.6%, 0.9% and 1.7%. An extreme crew adds no common failure.

What this means for a ticket:

- Team NO 6+ and the same team's NO win-by-3+ both hit 77.9% of the time. The product of their rates is 72.4%. The pair is safer than the product says, but it fails as a pair: given the first misses, the second misses 78% of the time.
- NO Over 9.5 and a team NO 6+ in the same game are nested. The team leg fails in every 10-goal game if it is on the higher scorer.
- Opponent YES 2+ and team NO 6+ are close to independent (1.4% against 1.8%).
- Summing the legs' miss rates overstates expected misses for a same-game family; the lint reports families as `units`.

### 3.7 Placed NHL legs by pregame crew [M]

747 unique graded legs, December 1–22 (live entries dropped). 373 fall on the ten slates with a pregame crew on disk (32 games: 3 `HIGH`, 7 `LOW`, 22 `MID`). The other 374 are from December 1–4 and December 21, which have no pregame snapshot.

| Class | Bucket | Legs | Games | Hit | Ask | Difference |
|---|---|---:|---:|---:|---:|---:|
| All | `HIGH` | 58 | 3 | 75.9% | 86.0% | −10.1 |
| All | `MID` | 229 | 22 | 84.7% | 85.2% | −0.5 (SE 2.4) |
| All | `LOW` | 86 | 7 | 90.7% | 84.1% | +6.6 (SE 2.3) |
| Points NO | `HIGH` | 21 | 3 | 57.1% | 77.6% | −20.5 |
| Points NO | `MID` | 72 | 14 | 86.1% | 82.3% | +3.9 (SE 4.9) |
| Points NO | `LOW` | 43 | 6 | 86.0% | 82.9% | +3.1 (SE 4.6) |
| Goal NO | `HIGH` | 20 | 2 | 90.0% | 90.7% | −0.7 |
| Goal NO | `MID` | 86 | 13 | 87.2% | 88.9% | −1.7 (SE 2.9) |
| Goal NO | `LOW` | 31 | 3 | 100% | 85.3% | +14.7 |
| Spread NO | `MID` | 15 | 13 | 93.3% | 80.6% | +12.8 (SE 5.6) |
| Total NO | `MID` | 12 | 10 | 83.3% | 82.3% | +1.0 (SE 9.3) |
| Total YES | `MID` | 9 | 8 | 77.8% | 83.2% | −5.4 (SE 16.1) |

The `HIGH` rows rest on three games; no error can be put on them. The points-ceiling cell points the way the mechanism says and is about forty times too large for it. These are the same games as CLA-246's in-window cell (73.1% against an 82.4% ask), which turned to 86.3% against 82.9% on December 26 [C]. The class is banned now in any case.

Placed NO Over legs by rung (16 legs, December 8–18):

| Rung | Legs | Hit | Asks |
|---|---:|---:|---|
| Over 9.5 or higher | 7 | 7 of 7 | 82c to 93c, median 92c |
| Over 8.5 | 4 | 4 of 4 | 81c to 94c |
| Over 7.5 | 5 | 3 of 5 | 70c to 78c |

Two of the 16 were in games the veto would have blocked and two in games where it would have failed closed. All four hit. (The veto did not exist yet.)

### 3.8 The live veto: evidence and cost [M, C]

| Source | Games | Vetoed or `HIGH` | Kept or other |
|---|---:|---|---|
| This brief, CLA-246 index, centred z ≥ 1 [M] | 4,037 | 92.8% (778) | 92.9% (3,259) |
| CLA-333, CLA-148 index [C] | 4,011 | 92.8% (781) | 92.6% `MID`, 93.6% `LOW` |
| CLA-156, fixed z ≥ 1 [C] | 3,042 | 92.2% (617) | 92.9% (2,425) |
| CLA-148, replay of the deployed rule [C] | 3,042 | 93.3% | 92.7% |
| CLA-246, December pregame crews [C] | 87 | lost 1 of 13 | lost 5 of 64; failed-closed games lost 1 of 10 |

Capacity under the replayed veto, by slate [M]:

| Slate | Games | Kept | Vetoed | Failed closed |
|---|---:|---:|---:|---:|
| Dec 8 | 10 | 7 | 3 | 0 |
| Dec 9 | 3 | 1 | 2 | 0 |
| Dec 10 | 11 | 10 | 0 | 1 |
| Dec 11 | 4 | 3 | 0 | 1 |
| Dec 12 | 13 | 10 | 1 | 2 |
| Dec 13 | 4 | 2 | 1 | 1 |
| Dec 16 | 4 | 4 | 0 | 0 |
| Dec 17 | 8 | 5 | 2 | 1 |
| Dec 18 | 8 | 5 | 2 | 1 |
| Dec 22 | 11 | 10 | 0 | 1 |
| Dec 26 | 11 | 7 | 2 | 2 |
| All | 87 | 64 | 13 | 10 |

Eight of 11 slates keep four or more booster games; without the veto ten would. Of the 13 vetoed games, 7 are `HIGH` on this brief's z and 6 are `MID`; one `HIGH` game is not vetoed. The two indices agree only loosely.

The ten failed-closed games are all crews with T.J. Luxmore or Frederick L’Ecuyer, whose names do not match the index table (`research/context/build_context_2026-12-08.py:129`) [C].

Timing: crews were fetched between 8:26 and 10:35 AM PT on ten of the eleven slates (3:06 PM on December 8, the feed's first day) [M]. Goalies confirm later, so the crew never delays a ticket. A ticket built the evening before has no crew and fails closed.

### 3.9 Skater legs, right-tail breakouts, and a sibling fault

Carried, since no NHL player prop can be placed on Kalshi today:

- One crew SD is worth about 0.015 points to a first-unit skater. A 2+ points rate moves about 0.5 points per z and a 3+ rate 0.2 [C, CLA-156].
- 17,789 out-of-sample model legs: Brier 0.05384 at the model, 0.05392 with a crew term, worse in all eight leg types [C, CLA-156].
- 279 real points legs on December 26: Brier 0.12126, and 0.12428 with the crew term fitted on December 8–18 [C, CLA-246].
- Right-tail breakouts: a first-unit 2+ points slope of +2.2 (SE 1.0) vanished on a held-out block [C, CLA-156]. Nothing new was measured here.

**Sibling fault [M].** `CLA-333_scripts/pool_example.py:68-69` reads `yes_ask` and `yes_bid` before `side_ask` and `side_bid`. In its file `shadow_crew_rules_legs_2026-12-27_pool.jsonl` all 45 NO-side rows (29 NBA, 16 NHL) carry a `p_book` under 0.50; no YES-side row does. An NHL spread NO leg quoted 98c bid, 99c ask is booked at 0.015 to 0.025. The crew tags in that file are unaffected. Its `pick_replacement` ordering and any product of mids over NO legs are.

### 3.10 Dabble [M]

446 graded NHL slip legs (148 shots, 143 assists, 120 points, 35 goals); 352 fall in a game with a rated crew.

| Side | Bucket | Legs | Games | Hit | SE | Model |
|---|---|---:|---:|---:|---:|---:|
| Less | `HIGH` | 36 | 17 | 69.4% | 8.1 | 73.9% |
| Less | `MID` | 160 | 78 | 71.9% | 3.8 | 73.2% |
| Less | `LOW` | 75 | 34 | 65.3% | 6.9 | 71.7% |
| More | `HIGH` | 9 | 5 | 88.9% | 8.4 | 56.5% |
| More | `MID` | 48 | 19 | 66.7% | 7.5 | 60.6% |
| More | `LOW` | 24 | 11 | 62.5% | 9.8 | 57.4% |
| All | `HIGH` | 45 | 18 | 73.3% | 6.2 | 70.3% |
| All | `MID` | 208 | 83 | 70.7% | 3.2 | 70.6% |
| All | `LOW` | 99 | 36 | 64.6% | 5.5 | 68.2% |

Signed slope (More legs count +z, Less legs −z): +2.0 points per z, SE 2.4. The More cell under `HIGH` crews is 8 of 9 legs in five games; CLA-156 saw the same handful as 17 of 18 with a different cut [C]. No rule follows. These legs hit about 70%; none is the deep floor a 16-leg slip needs.

---

## 4. The rules

Rule IDs are the codes the stage writes. Everything referee-specific is shadow-only until §7 is met and Blaine says yes.

### 4.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

Protected Picks stays on for every ticket. Every YES player prop is on a `*PROT` series. Nothing below loosens that.

**Booked probability**

| ID | Rule |
|---|---|
| `RW-P1` | `p_book` = mid of the leg's own side when the quote is under 5c wide. `p_shift` = 0 for every crew state |
| `RW-P2` | A quote 5c or wider, or with a side missing, has no book price. The leg is `NO_BOOK_PRICE` and a ticket holding it gets a warning |

**Inclusion**

| ID | Rule | Threshold |
|---|---|---|
| `RW-IN-1` | The crew never qualifies or disqualifies a leg | Existing gates decide |
| `RW-IN-2` | A crew tag is usable only if fetched before puck drop, each referee has 10+ effective games, and the rating snapshot predates the slate | Else `UNKNOWN` |
| `RW-IN-3` | `UNKNOWN` is treated as `MID` in every shadow decision | Covers every game before about 8:30 AM PT on game day |
| `RW-IN-4` | Extreme crew | Centred z ≥ +1.0 (`HIGH`) or ≤ −1.0 (`LOW`) |
| `RW-IN-5` | Rating state older than 14 days | `state_stale` true; no tie-break use |
| `RW-IN-6` | NFL, NCAAB, NCAAF, MLB | No referee rule. NBA: CLA-333 |

**Vetoes.** None comes from the referee.

| ID | Trigger | Basis |
|---|---|---|
| `RW-V0_LEG_NOT_IN_POOL` | Ticket leg absent from the pool | Audit |
| `RW-V1_YES_PLAYER_NOT_PROT` | YES player prop off a Protected series. Today this is every NHL YES player prop | Standing order; §3.1 |
| `RW-V2_NO_PLAYER_CEILING` | NO side on a player prop | Standing order |
| `RW-V3_TOTAL_RUNG_BELOW_9_5` | NO Over on a game total below 9.5 | Matches `NHL_MIN_RUNG = 10` in production; §3.3 |
| `RW-V4_IN_PLAY` | The game has started | Pre-game tickets |

Referee vetoes tested and rejected: NO Over 9.5 and 10.5 under `HIGH`; team NO 6+ under `HIGH`; any spread tail; skater ceilings under `HIGH`; skater floors under `LOW`.

**Boosters (independent extreme tail totals and spreads)**

| ID | Rule |
|---|---|
| `RW-B1` | NHL NO Over 9.5 and higher: the production veto is followed as coded. The game row records `no_over_live` (`ELIGIBLE`, `BLOCKED_PRODUCTION_VETO`, `BLOCKED_FAIL_CLOSED`) beside `no_over_shadow` (`ELIGIBLE` always). A ticket holding a blocked leg gets `RW-B1_PRODUCTION_BLOCK` |
| `RW-B2` | Blocked or capped booster: take another game at the same or a safer rung. Never a tighter rung, in that game or any other. If no game qualifies, leave the ticket without an NHL booster or use another sport's vetted one |
| `RW-B3` | Tie-break only [H], off by default: between two low-total floors (YES Over a low line, team YES 2+) within half a cent, take the `HIGH` game; between two high-total boosters within half a cent, take the `LOW` game |
| `RW-B4` | Spreads: no referee rule. Win-by-3+ frequency is 40.2% in every bucket |

**Exposure caps**

| ID | Cap | Value | Effect | Basis |
|---|---|---|---|---|
| `RW-I3_TWO_BOOSTERS_ONE_GAME` | Boosters from one NHL game per ticket | 1 | Block | Standing order; §3.6 |
| `RW-E1_GT3_LEGS_ONE_GAME` | NHL legs from one game per ticket | 3 | Warning | Matches the per-game guide in the stat briefs [P] |
| `RW-E2_GAME_OVER_50PCT` | One NHL game across a wave | Over 50% of the wave's dollars | Warning | Concentration only [P] |
| `RW-E3` | Live booster capacity | Kept games on the slate | Information | §3.8 |

In dollars: a ladder of four $2.50 tickets ($10.00) may carry one NHL game on $5.00 of tickets before the warning. On a slate like December 9, with one kept game, that means at most two of the four tickets take the NHL booster while the veto is live.

**Independence**

| ID | Requirement |
|---|---|
| `RW-I1` | Crews are independent across games: a referee works one game per slate. The slate row lists any name that appears twice in `dup_ref` (a data fault) |
| `RW-I2_SAME_FAMILY_STACK` | Two legs of one family on a ticket: warning. Count the family once in expected misses |
| `RW-I3` | Two boosters from one game: block (above) |
| `RW-I4` | An extreme crew adds no dependence within a game (§3.6) and none across slates |
| `RW-I5` | NO Over 9.5 and a team NO 6+ in the same game are the same bet on the higher scorer. Pick one |

**Rung switch.** The standing rule for players (switch player, never a tighter rung) applies to boosters as "switch game, never a tighter rung". `stage_pick_booster.jq` implements it: candidates share the blocked leg's class, sit in another game, and have a line at or above the blocked line; they are sorted by `p_book` in half-cent steps.

**Multiplier efficiency.** Referee tags change no price, so they change no multiplier. Three things do:

- The veto. A NO Over 9.5 leg at a 92c ask adds 1.087x. The December replay removes it from 26% of games (§3.8).
- The rung. Dropping to NO Over 8.5 at a typical 84c ask adds 1.19x and hits 10 points less often. That trade loses: the multiplier rises 9.5% and the hit rate falls 10.9%.
- Quote width. A 7c-wide team-total quote costs 3.5c against the mid on entry, more than any referee effect measured here.

### 4.2 Dabble 16-leg slips

The slip is always exactly 16 legs. Blaine places it.

| ID | Rule |
|---|---|
| `RW-D1` | The referee never adds or removes a slip leg (§3.10) |
| `RW-D2` | `UNKNOWN` counts as `MID`. The crew posts hours before goalies confirm (about 2:30 PM PT), so it never holds the slip |
| `RW-D3` | At most 3 legs per NHL game: warning `RW-E1_GT3_LEGS_ONE_GAME` [P] |
| `RW-D5_DABBLE_NOT_16_LEGS` | Fewer or more than 16 legs: block |
| `RW-D6` | Tie-break as in `RW-B3`, off by default |

Scale: 16 legs at 0.97 clear 61.4% of the time. The largest skater effect the mechanism allows (about 1 point on one leg at the most extreme crew seen in December) moves that by 0.6 points.

### 4.3 Pre-bet audit and post-mortem

**Pre-bet, per ticket.** The immutable snapshot records for every NHL leg: referee names, fetch time, z, bucket, rating-state age, `no_over_live`, family, booster flag, `p_book` and quote status. Per ticket: legs per game, families (`units`), legs under unknown and extreme crews. Per wave: dollars by game. Only the standing-order vetoes and `RW-I3` block.

**Post-mortem, per missed NHL leg.** Add the pregame bucket, the realised chances per 60 against the league mean (SD 2.25), power-play goals, and one code:

| Code | Test |
|---|---|
| `REF_CONSISTENT` | The leg has a whistle sign (totals and team totals only), the pregame bucket was against it, realised chances per 60 were 1+ SD the same way, and power-play goals cover the shortfall (for NO Over 9.5: total minus 9 ≤ power-play goals) |
| `REF_NOT_CAUSE` | Any other miss, including every spread and moneyline miss |
| `TIGHT_RUNG` | A NO Over below 9.5, whatever the crew |
| `SAME_GAME_PAIR` | Two missed legs from one family; count as one event |

Expect `REF_CONSISTENT` to be rare: 28.6% of 10-goal games had 8+ chances per 60, against 19.2% of all games, and a `HIGH` crew raises the chance of such a game only slightly. If the code becomes common, §3.2 is wrong and the brief should be reopened.

---

## 5. Worked examples

### 5.1 Today's pregame crews [M]

Crews were fetched at 8:31 AM PT. Ratings are five days old.

| Game | Referees | z | Bucket | Production index (PP z, PIM z) | `no_over_live` |
|---|---|---:|---|---|---|
| PHI@CHI | Sullivan, Blandina | +0.32 | `MID` | 0.44, 0.47 | `ELIGIBLE` |
| NYR@STL | Betker, McCauley | −1.24 | `LOW` | −0.39, −0.03 | `ELIGIBLE` |
| EDM@CBJ | Dwyer, Brace | +1.77 | `HIGH` | 1.95, 0.98 | `BLOCKED_PRODUCTION_VETO` |
| DAL@MTL | Furlatt, Hamilton | −0.92 | `MID` | 0.34, 0.32 | `ELIGIBLE` |
| BOS@NJ | Markovic, Sutherland | +0.17 | `MID` | 0.62, −0.05 | `ELIGIBLE` |
| OTT@NYI | St-Laurent, Dunning | +0.07 | `MID` | −0.05, −0.12 | `ELIGIBLE` |
| COL@ANA | Chmielewski, Maaskant | −0.50 | `MID` | −0.68, −0.71 | `ELIGIBLE` |

EDM@CBJ trips three of the four production triggers (PP z 1.95, PP index 0.29 over 0.15, PIM index 0.758 over 0.75). Slate row: 7 games, 6 kept, 1 vetoed, 0 failed closed, no duplicate referee. `leg_action` is `NONE` on all seven. On history a NO Over 9.5 leg in a game like EDM@CBJ hits 92.8%, the same as the six kept games.

The context file notes that the production index is "as of 12/8/26, not refreshed daily".

### 5.2 Today's pool through the stage [M]

The pool was stamped 4:50 PM PT. Of 38 NHL legs, 14 belong to games already in play; their quotes were blanked before use and the stage marks them `RW-V4_IN_PLAY`. The 24 pregame legs are COL@ANA tonight and seven December 28 games, whose crews are not yet posted (`UNKNOWN`).

| Class | `INCLUDE` | `NO_BOOK_PRICE` (wide quote) |
|---|---:|---:|
| Spread NO (win by 3+) | 8 | 0 |
| Team total NO (5+ or 6+) | 2 | 6 |
| Team total YES (2+) | 1 | 7 |

COL@ANA, the one pregame game with a crew:

| Ticker | Side | Bid / ask | `p_book` | Family | Booster | Decision |
|---|---|---|---:|---|---|---|
| `KXNHLTEAMTOTAL-26DEC27COLANA-ANA6` | NO | 91 / 92 | 0.915 | `ANA_HOT` | yes | `INCLUDE` |
| `KXNHLTEAMTOTAL-26DEC27COLANA-COL2` | YES | 88 / 90 | 0.890 | `ANA_HOT` | no | `INCLUDE` |
| `KXNHLSPREAD-26DEC27COLANA-ANA3` | NO | 86 / 87 | 0.865 | `ANA_HOT` | yes | `INCLUDE` |

All three legs bet that Anaheim does not run away with the game. The pool offers one such family per game. The crew (`MID`, z −0.50) changes nothing; had it been `HIGH`, the COL 2+ leg would carry `RW-H4_LOW_TOTAL_TAILWIND` and still be booked at 0.890.

### 5.3 Four lint fixtures in dollars [M]

NHL legs only, $2.50 each ($10.00). They are lint fixtures, not tickets to place: a real ladder ticket mixes sports and carries Protected floors.

| Fixture | Legs | Games | Units | Product of mids | Result |
|---|---:|---:|---:|---:|---|
| T1: ANA 6+ NO, DET win-by-3 NO, TB win-by-3 NO, VGK win-by-3 NO | 4 | 4 | 4 | 0.578 | `PASS` |
| T2: ANA 6+ NO, ANA win-by-3 NO, NSH win-by-3 NO | 3 | 2 | 2 | 0.689 | `BLOCK`: `RW-I3_TWO_BOOSTERS_ONE_GAME` |
| T3: COL 2+ YES, ANA 6+ NO, SJ win-by-3 NO | 3 | 2 | 2 | 0.672 | `WARN`: `RW-I2_SAME_FAMILY_STACK` |
| T4: ANA win-by-3 NO, VAN win-by-3 NO, EDM win-by-3 NO, VGK 6+ NO (89 / 95) | 4 | 4 | 4 | 0.651 on 3 priced legs | `WARN`: `RW-P2_LEG_WITHOUT_BOOK_PRICE` |

Wave: `WARN`, `RW-E2_GAME_OVER_50PCT` on COL@ANA, which sits under $10.00 of $10.00. VGK@MIN sits under exactly $5.00 and does not warn.

For T2, history puts the two Anaheim legs' joint hit rate near 78% where the product of two such legs says 72% (§3.6, all teams). The block is about independence, not accuracy.

### 5.4 Booster switch [P]

Suppose a 250x ticket wants NO Over 9.5 on EDM@CBJ at a 92c ask and the production veto blocks it. Options, with history's hit rates:

| Option | Hit rate | Multiplier added | Verdict |
|---|---:|---:|---|
| NO Over 9.5 in a kept game at the same price | 92.8% | 1.087x | Take it (`RW-B2`) |
| NO Over 8.5 in any game at about 84c | 82.7% | 1.19x | Never: 10 points of hit rate for 9.5% more payout |
| No booster | | 1.00x | Acceptable. A $2.50 ticket at 250x pays $625.00; at 230x it pays $575.00 |

Today's pool holds no game-total legs, so there is nothing for the picker to switch to. On the stage fixture, a blocked EDM@CBJ NO Over 9.5 leg switches to a NO Over 10.5 leg in another game: a safer rung, never a tighter one.

### 5.5 Post-mortem, December 16–17 [M]

Seven placed total and spread legs missed on slates with a pregame crew.

| Leg | Ask | Crew z | Code |
|---|---:|---:|---|
| NYI@COL NO Over 7.5 | 78c | −0.70 | `TIGHT_RUNG`, `REF_NOT_CAUSE` |
| STL@BOS NO Over 7.5 | 71c | −0.76 | `TIGHT_RUNG`, `REF_NOT_CAUSE` |
| CAR@UTA YES Over 4.5 | 83c | −0.60 | `REF_NOT_CAUSE`, `SAME_GAME_PAIR` |
| CAR@UTA YES Over 5.5 | 63c | −0.60 | `REF_NOT_CAUSE`, `SAME_GAME_PAIR` |
| VAN@ANA spread NO | 70c | +0.19 | `REF_NOT_CAUSE` |
| DAL@EDM spread NO | 71c | +1.80 | `REF_NOT_CAUSE` (spreads carry no whistle sign) |
| DET@WSH spread NO | 81c | −1.68 | `REF_NOT_CAUSE` |

No total leg missed under an extreme crew. Two of the seven misses are the tighter rung; none can be laid on the referee.

### 5.6 What the veto costs a wave [M]

December 13 had four games; the replayed veto keeps two. A four-ticket $10.00 wave that wants one NHL booster per ticket must either put each kept game on two tickets ($5.00 each, at the `RW-E2` guide) or run two tickets without. Without the veto all four tickets get their own game, at the same 92.8% hit rate per leg.

---

## 6. Prototype

### 6.1 What ran

| File | What it is | Status |
|---|---|---|
| `CLA-341_scripts/stage_r_nhl_rules.jq` | Rule stage as first run: game, slate, leg, ticket and wave rows | Executed inline on today's inputs |
| `CLA-341_scripts/stage_r_nhl_rules_fixed.jq` | The same stage with seven edge-case fixes (§6.5). Use this one | Executed inline; today's 51 rows are byte-identical |
| `CLA-341_scripts/shadow_nhl_ref_rules_2026-12-27.jsonl` | 7 game rows, 1 slate row, 38 leg rows, 4 ticket rows, 1 wave row | Written |
| `CLA-341_scripts/stage_pick_booster.jq` | Switch-game picker | Executed inline on fixtures |
| `CLA-341_scripts/tests/` | Synthetic fixtures and expected outputs | Built by running the stages inline |
| `CLA-341_scripts/an_*.jq` (15 files) | Every analysis program in §3 | Executed inline |
| Python port | Not written | §6.2 is the specification |

The stage accepts game rows in either the CLA-333 schema (`whistle_z`, `bp88_veto_fires`) or the CLA-246 schema (`ref_z`, `prod_veto_would_fire`, `prod_pp_opp_z`). A re-run after that change reproduced the first output byte for byte.

### 6.2 Pseudocode

```
game_row(g):
    usable = fetched_before_start and min_ref_games >= 10 and snapshot_date < slate
    bucket = UNKNOWN if not usable or z is None else HIGH if z >= 1 else LOW if z <= -1 else MID
    prod   = VETO if production veto fires else FAILCLOSED if production index missing else KEPT
    return {bucket, prod, no_over_live: from prod, no_over_shadow: ELIGIBLE, leg_action: NONE, p_shift: 0}

leg_row(leg, g):
    cls    = PLAYER_YES | PLAYER_NO | TOTAL_NO | TOTAL_YES | TEAM_TOTAL_NO | TEAM_TOTAL_YES | SPREAD_NO | MONEYLINE
    quote  = IN_PLAY | NO_QUOTE | WIDE_QUOTE (round(100 * (ask - bid)) >= 5) | OK
    p_book = (side_bid + side_ask) / 2 if quote == OK else None
    family = game + hot team      (team NO, spread NO: that team; team YES: the opponent)
             game + HIGH_TOTAL / LOW_TOTAL for game totals
    vetoes = standing orders only (V1 not Protected, V2 player NO, V3 rung under 9.5, V4 in play)
    block  = TOTAL_NO and (no crew row or prod in {VETO, FAILCLOSED})
    rank   = +1 if the bucket favours the leg's whistle sign, -1 if against, else 0
    decision = VETO if vetoes else LIVE_BLOCKED if block else NO_BOOK_PRICE if p_book is None else INCLUDE
    return {..., p_shadow: p_book, ref_effect: none}

ticket_lint(t):
    BLOCK on any leg veto, two boosters in one game, a production-blocked leg, or a Dabble slip not of 16 legs
    WARN  on two legs of one family, more than 3 legs in one game, or a Kalshi leg with no book price

wave_lint(tickets):
    WARN if one game carries more than 50% of the wave's dollars

pick_booster(blocked, legs):
    keep INCLUDE boosters of the same class, another game, line >= blocked line
    sort by p_book (half-cent steps), then rank if the tie-break is on, then ticker
    return the first, or NO_BOOSTER_AVAILABLE_LEAVE_EMPTY (BLOCKED_LEG_NOT_FOUND if the blocked leg is not in the pool)
```

### 6.3 Shadow-output schemas

**`cla341.nhl_ref_rules.game.v1`** — `kind`, `slate_date`, `game_key`, `pool_game_key`, `refs`, `ref_z`, `ref_bucket`, `usable_prebet`, `state_age_days`, `state_stale`, `prod_veto_state` (`KEPT`, `VETO`, `FAILCLOSED`), `no_over_live`, `no_over_shadow`, `watch`, `leg_action` (always `NONE`), `p_shift` (0), `stake_delta_usd` (0), `promoted` (false).

**`cla341.nhl_ref_rules.slate.v1`** — `slate_date`, `games`, `kept`, `vetoed`, `fail_closed`, `high`, `low`, `unknown`, `no_over_games_live`, `no_over_games_shadow`, `dup_ref`.

**`cla341.nhl_ref_rules.leg.v1`** — `ticker`, `side`, `cls`, `game_key`, `team`, `line`, `phase`, `bid`, `ask`, `quote_status`, `p_book`, `p_shadow`, `p_shift` (0), `ref_bucket`, `ref_z`, `family`, `booster`, `whistle_sign`, `tie_break_rank`, `tie_break_applied` (false), `watch`, `vetoes`, `live_block`, `decision`, `ref_effect` (`none`), `stake_delta_usd` (0), `promoted` (false), `outcome` (null until graded).

**`cla341.nhl_ref_rules.ticket.v1`** — `ticket_id`, `platform`, `stake_usd`, `n_legs`, `games`, `max_legs_one_game`, `units`, `legs_unknown_crew`, `legs_extreme_crew`, `priced_legs`, `p_product_of_mids`, `expected_misses_naive`, `blocks`, `warnings`, `status`.

**`cla341.nhl_ref_rules.wave.v1`** — `tickets`, `wave_usd`, `usd_by_game`, `warnings`, `status`.

Consumer contract: nothing in these rows changes a price, a stake or a leg list. `promoted` is false on every row.

### 6.4 Known gaps

- The pool has no game-total legs today, so `RW-B1`, `RW-V3` and the picker ran on fixtures only.
- `expected_misses_naive` sums marginal miss rates. It overstates for same-family legs; read it with `units`.
- The wave lint counts a ticket's full stake against every game it touches.
- Dabble legs are matched by a `DABBLE:<game_key>:<player>:<stat>:<side>` string. No Dabble board was linted.
- Family assignment needs the pool's `team` field. A leg without it falls into a class-level family.
- The stage reads the production veto state from the upstream game row. It does not recompute the production triggers, and it mirrors the veto on game-total NO legs only.
- `p_product_of_mids` multiplies priced legs only; read it with `priced_legs` (fixture T4 covers 3 of 4 legs).
- The wave lint counts blocked tickets. Leaving them out would put today's fixture wave at $7.50 with VGK@MIN at 67%.
- Not handled, in either stage file: a leg listed twice in the pool is emitted twice; a game-total NO leg with no line is vetoed as `RW-V3`; a series the stage does not map falls to `OTHER` and is included; a leg with no `phase` is treated as pre-game.

### 6.5 Fixtures, picker and stage review

A separate pass built synthetic fixtures, ran both stages on them inline and read every expected row against the rule text.

| Item | Result |
|---|---|
| Main fixture | 47 input rows → 48 output rows: 8 games, 1 slate, 29 legs, 9 tickets, 1 wave |
| Fixture slate | 8 games: 4 kept, 2 vetoed, 2 failed closed; 2 `HIGH`, 2 `LOW`, 2 `UNKNOWN`; one duplicated referee reported |
| Fixture leg decisions | 17 `INCLUDE`, 5 `LIVE_BLOCKED`, 5 `VETO`, 2 `NO_BOOK_PRICE` |
| Fixture tickets | Clean pass (product of mids 0.723); the other eight return the code each was built for: two boosters in one game, same family, missing leg, production-blocked total, player NO, wide quote, a Dabble slip of 15 legs (block) and one of 16 with four legs in a game (warning) |
| Edge fixture | 15 input rows → 17 output rows |
| Picker | 8 requests: 5 switches to another game at the same or a safer rung, 2 `NO_BOOSTER_AVAILABLE_LEAVE_EMPTY` (only tighter rungs on offer), 1 `BLOCKED_LEG_NOT_FOUND` |
| Checks that passed | A quote exactly 5c wide is `WIDE_QUOTE`; z of exactly ±1 is extreme; opponent parsing for two- and three-letter codes; a ticker on both sides; a wave share of exactly 50% does not warn |

Seven edge cases behaved wrongly in the stage as first run. None occurs in today's inputs, and the fixed stage reproduces today's 51 rows byte for byte.

| Fault in the first stage | Fixed stage |
|---|---|
| Two game rows for one game double-count the slate and raise a false duplicate referee | One row per game |
| A crossed quote (ask below bid) was priced | `CROSSED_QUOTE`, no price |
| `ref_z` was carried on legs whose bucket is `UNKNOWN` | Null |
| The same leg twice on a ticket had no code | `RW-V6_DUPLICATE_LEG` |
| An empty ticket passed | Block, `RW-V5_EMPTY_TICKET` |
| Dabble legs never picked up a crew bucket | They do |
| Dabble dollars were added to the Kalshi wave | Excluded |

Not done: the `.jq` files were never run from file (`jq -f` is refused), so each is the text of a program that ran inline, not a byte-checked copy. No Python port was written.

---

## 7. Promotion criteria

Nothing here goes into a live ticket, a Dabble slip or live model code until Blaine has seen it and said yes.

| Item | Test, on games from December 27 onward, pregame crews only | Pass | Kill |
|---|---|---|---|
| `RW-H4` low-total tailwind → tie-break by default | YES Over 3.5, YES Over 4.5 and team YES 2+ legs in `HIGH` games, hit minus mid, game-clustered | t ≥ 3.0, gap ≥ +2 points, 150+ `HIGH` games, placebo (z from the next game) inside ±1, then paper on single contracts | Gap under +1 point after 150 `HIGH` games |
| Any referee price shift | Offset slope per z on real legs with a tight quote | t ≥ 3.0 and a Brier gain in 3 of 4 forward blocks | No gain after 300 games |
| NHL veto demotion | Vetoed against kept NO Over 9.5 | Blaine's yes; evidence is four seasons on three index builds plus 87 December games | Vetoed games miss 5+ points more often over the next 100 vetoed games |
| `RW-I3` block → warning | None needed for accuracy | Blaine's yes | |
| `RW-E1`, `RW-E2` guides | None; they warn only | | |

Timing: December's pregame crews were `HIGH` in 8 of 87 games; history says 19%. At 9% to 19% of about 1,300 games, 150 `HIGH` games take most of a season to more than one. `RW-H4` cannot be confirmed quickly, which is itself a reason to leave it as a tag.

Every look counts in the multiple-testing ledger: about 330 looks, 1 carried lead, 0 promotions. The December 27 onward holdout was not touched.

---

## 8. Limits and what was not verified

- **Base rates, not prices.** The totals, team-total and margin tests compare hit rates with seasonal base rates. Whether the market already prices any of it could not be tested; no NHL total or team-total quote history was joined.
- **No sides.** The game table has no favourite, so spreads were tested as either-side margins and team totals as all-team averages. The pool picks particular sides.
- **Crew lists before December 8** come from the game record. For NBA the pregame and post-game lists matched in 59 of 60 games [C]; the NHL match was not checked.
- **Ratings** stop learning from box scores on November 28 and roll forward on pregame crews to December 22 [C]. Today's z values come from CLA-333's run of the CLA-246 port.
- **The replayed veto** uses the production index stored in each day's context file. The veto has existed since December 26; I did not verify whether the live placer calls it.
- **Placed legs** cover three `HIGH` games. The 374 legs without a pregame crew were not scored against a post-game crew.
- **The realised-whistle bound** treats chances per 60 as given. Score effects run both ways, so it is an upper bound, not an estimate.
- **Dabble** legs end on December 17 and hit near 70%; no deep-floor leg was available.
- **In-play quotes.** The 4:50 PM pool's in-play quotes were blanked before use. Earlier in the session I printed the 21 NHL rows of CLA-333's leg file to read its schema; that file holds 4:10 PM quotes, some for games then in play. None was used in any table.
- **Line numbers** in `tail_total_boosters.py` (1,281 lines) and `build_context_2026-12-08.py` are as read today at about 4:50 PM PT. Other agents edit these files.
- **Not tested at all:** first-period markets, moneylines, goalie props, and any NHL Protected series (none exists).
- **Python** did not run and no port was written. §6.2 and the jq stage are the specification.

---

## 9. Files

All under `research/claude_architect/reports/`.

| Path | Content |
|---|---|
| `cla-341_leg_selection_rules_referee_whistle_rate.md` | This report |
| `CLA-341_scripts/gz.jsonl` | 4,535 games: crew z, total, margin, overtime, realised chances per 60 |
| `CLA-341_scripts/placed_nhl_crew.jsonl` | 747 unique placed NHL legs with pregame crew z and replayed veto state |
| `CLA-341_scripts/dabble_nhl_crew.jsonl` | 446 graded Dabble NHL legs with crew z |
| `CLA-341_scripts/pool_nhl_2026-12-27.jsonl` | 38 NHL pool legs, in-play quotes blanked |
| `CLA-341_scripts/tickets_example_2026-12-27.jsonl` | Four lint fixtures |
| `CLA-341_scripts/shadow_nhl_ref_rules_2026-12-27.jsonl` | 51 shadow rows (§6.1); `..._fixed.jsonl` is the identical output of the fixed stage |
| `CLA-341_scripts/stage_r_nhl_rules.jq`, `stage_r_nhl_rules_fixed.jq`, `stage_pick_booster.jq` | Rule stage as run, fixed stage, picker |
| `CLA-341_scripts/tests/` | `fixture_r_inputs` (47), `expected_r` (48), `fixture_r_edge` (15), `expected_r_edge` (17), `expected_r_fixed_both` (63), `fixture_pick` (21), `expected_pick` (8) |
| `CLA-341_scripts/an_01` … `an_11` `.jq` | The 15 analysis programs behind §3 |
| `CLA-341_scripts/README.md` | Commands, inputs and golden values |

`jq -f` is refused in this runner, so each `.jq` file is run by pasting its body inline between single quotes; the README gives the commands.
