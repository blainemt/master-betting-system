# CLA-356: Leg-selection rules, part 1: what can go into a Kalshi combo right now

Claude Architect, Worker 6. Written December 27, 2026, about 7:53 to 8:45 PM PT.
Status: **research and spec only.** Nothing here changes live tickets, the placer, the gate or the models. Every rule marked NEW needs Blaine's yes before it touches a live ticket. Results for games on or after December 27, 2026 were not opened.

Primary input: `research/discovery/all_sport_booster_universe.md` (GB-145: the Dec 26 combo-eligibility snapshot and the live RFQ multiplier experiments). Data: `research/claude_architect/reports/CLA-356_scripts/asof_slim.jsonl` (18,607 as-of NBA/NHL player-prop legs, Dec 3–27) and `research/claude_architect/reports/CLA-305_scripts/ticket_legs_rung.jsonl` (18,202 real placed ticket-legs, Sep 23 to Dec 26). The commands are in `CLA-356_scripts/README.md`.

Runner note: Python and DuckDB were refused in this runner. All computation used inline `jq`, and every number below came from those programs.

---

## 0. Summary

**What can go in.** The combo collections hold one event list (1,836 events across 187 series on Dec 26). Our usable subset is narrower:

- NBA, NHL, NFL and NCAAF game lines and props. MLB qualifies once it is in season.
- NCAAB is combo-eligible but excluded from every live ticket.
- Soccer, tennis, darts, cricket and international basketball are eligible on Kalshi but excluded by scope.
- YES player props must be `*PROT` series. That makes every NHL YES player prop ineligible, because no NHL `*PROT` series exists.
- NO sides of YES-only events (`KXNBAGAME`, `1H`, `1Q`, `RACE`) cannot be legs.

**What should go in.** Seven findings drive the rules (Section 3). Every result is out-of-sample on the Dec 20–26 test fold unless marked.

1. **The own-book mid is the leg probability, and it is calibrated** on tight-quoted NBA/NHL props in both folds and every band from 80% to 96%. For NO ceilings at 85%+: test fold hit 91.6% against a mid of 90.9% (n = 1,651, 56 games, SE 0.7 pp). For standard YES floors: 89.7% against 90.0% (n = 701). The Brier scores of the mid and the ask tie to the fourth decimal. Use the mid; never the ask, and never a model that overrides the mid.
2. **Empty and wide books are a hard veto.** Legs with an empty book (bid under 30c) at a mean ask of 93–96c hit only 29–48% (89 legs, both folds). Wide-book NO ceilings hit 78.6% in the test fold against a 90.8% anchor (n = 28).
3. **`*PROT` YES below 96c fails; at 96c+ it holds.** On placed legs, Dec 20–26:
   - 90–96c: 85.8% against a 92.3c ask (n = 281, 42 games, SE 2.6 pp, about −2.5 SE).
   - 85–90c: 83.2% against 87.1c (n = 208).
   - 96c+: 94 of 94 against 97.5c.
4. **Independence.** Two legs on the same player, same side, miss together 2.0–2.9× as often as independence predicts (after a calibration adjustment). Two rungs of one ladder miss together about 5×. Different players in the same game are close to independent (0.84–1.04×), and different games are independent. But Kalshi pays same-game additions only 92–96% of their standalone multiplier, and twice the best quote went *down*. So the value is in legs from different games, not in correlation.
5. **Multiplier arithmetic dominates ticket win probability.** A ticket built to a posted multiplier M has P(all legs hit) = R/M, where R = Π(p_i/ask_i) is the return per dollar at posted prices. With a half-spread of about 1c, a 97c leg keeps only 67% of its fair log-multiplier and a 87c leg keeps 93%. A 100x ticket from 93–96c legs needs about 92 legs and has R ≈ 0.38. From 85–90c legs it needs about 37 legs and has R ≈ 0.69. So at a fixed target, ranking legs by multiplier efficiency κ = ln(ask)/ln(p) roughly **doubles** ticket win probability compared with ranking by p. In the replay: R2 R = 0.80 versus R0 R = 0.36 at 100x. Expected P(≤1 miss) per ticket: 4.7% versus 2.4%.
6. **Capacity gate.** On NBA/NHL props alone, with one leg per player, at most three per game and the safest rung, a slate's total posted multiplier was a median 6x and at most 33x over 19 slates. A 100x rung was reachable on 6 of 19 slates with the safest-rung policy (R3) and on 11 of 19 with the efficiency policy (R2). 500x and 1000x rungs were reachable on only 1–4 slates. **Build a rung only if eligible capacity ≥ M.** Otherwise, add independent cross-sport boosters or skip the rung. Do not relax independence.
7. **Dabble 16: rank by p, one leg per player, at most two per game.** Over the 12 slates where the replay filled 16 legs: legs hit 96.9% against a 96.5% mean p (192 legs), 7 of 12 slips went 16/16 against 6.86 expected, and 11 of 12 went 15+/16 against 10.67 expected. Excluding NO ceilings at 96c+ did not help (6 clean against 5.64 expected).

**Leads, not rules** (shadow only, below the t ≥ 3.0 promotion bar):

- **Tail-total NO** at 90–96c on placed tickets hit 49 of 50 against a 92.2c ask (dev 25 of 26, test 24 of 24). This agrees with CLA-298's z of 1.9.
- **NBA NO ceilings at 96c+** under-hit the mid by 1.9 pp (484 legs, about −1.6 SE, same sign in both folds).
- **R2 versus R3:** choosing the most efficient rung per player instead of the safest gives about 10% more R at 100x.

---

## 1. Scope and what the combo collections hold (Dec 26 snapshot)

Source: GB-145, sections 1–2.

| Item | State | Rule consequence |
|---|---|---|
| Collections | `KXMVECROSSCATEGORY-R`, `-SHARD1-R`, `KXMVESPORTSMULTIGAMEEXTENDED-R`, `-1MISS-R` (one leg may miss), `-2MISS-R`; the same 1,836 events | A leg must be an event in the collection. Re-check at build time, because the list changes. |
| NBA | Game, spread, total, team total, 1H/1Q lines, every player prop series, plus `*PROT` series (PTS, REB, AST, 3PT, PRA, STL, BLK, STOCK, 2D, 3D) | Fully usable. YES props only through `*PROT`. |
| NFL | Game, spread, total, team total, win margin, 1H/1Q spread, props, plus `*PROT` (PASSYDS, PASSTDS, PASSINT, REC, RECYDS, RSHYDS, RRYDS, TD) | Fully usable. `*PRECISE` ladders had no tight sides, so treat them as ineligible. |
| NHL | Game, spread, total, team total, 1P lines, goals/points/assists/first goal (NO side). **No `*PROT` series.** | No NHL YES player legs. NHL contributes NO player ceilings, totals and spreads only. |
| NCAAF | Spread, total, team total, game | Usable (bowl season). |
| MLB | Off-season | Rules apply from 2027 opening day. Note CLA-305's trap: MLB game codes carry a four-digit start time. |
| NCAAB / WCBB | Eligible on Kalshi | **Excluded from live tickets** (standing order). This applies to Dabble too. |
| Soccer, tennis (ITF), darts, cricket, intl basketball | Eligible on Kalshi | **Out of scope. Never include.** |
| UFC, golf, esports, boxing, MLS, UCL | Not in the collections | Not possible, and out of scope anyway. |
| YES-only events | `KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE` (plus out-of-scope ones) | The NO side of these is never a leg. |

---

## 2. Data, definitions and method

### 2.1 Samples

| Set | Source | Rows used | Dates | What it can and cannot tell us |
|---|---|---|---|---|
| **As-of pool (A)** | `asof_slim.jsonl` (the CLA-306 v2 replay, priced 30 minutes before each slate's first tip) | 16,945 graded (Dec 3–26); 1,662 sealed (Dec 27) | 19 graded slates | Unselected candidates: a clean calibration test. NBA/NHL props only: no `*PROT` quotes, totals or spreads. |
| **Placed legs (B)** | `CLA-305_scripts/ticket_legs_rung.jsonl`, deduplicated by (market, side) | 7,972 unique graded legs | Sep 23 to Dec 26 | Covers `*PROT`, totals and spreads, but carries selection bias and only the ask. `*PROT` legs are almost all Dec 20–26. |

### 2.2 Feature definitions (exact)

- `ask`, `bid`: best prices for the side being bought, in dollars.
- `width` = ask − bid.
- `quote_state`:
  - `empty_book` if bid < 0.30.
  - `wide` if width > 0.05 (and the book is not empty).
  - `tight` otherwise.
- `p_leg`, the leg probability:
  - own-book mid (bid + ask)/2 when tight;
  - ask − 0.03 when wide or empty (inherited from CLA-306). This is used for vetoes only.
- `band`: the `p_leg` bucket: 80–85, 85–90, 90–93, 93–96, 96–98, 98+.
- `κ` (multiplier efficiency) = ln(ask) / ln(p_leg). This is the share of the leg's fair log-multiplier that the posted price pays. It is 1 when ask = p, and falls quickly as p → 1 at a fixed half-spread: κ ≈ 1 − h / (p·ln(1/p)), where h is the half-spread.
- `R` (return per dollar at posted prices) = Π p_i / Π ask_i.
- `posted_mult` = Π (1/ask_i).
- `P_win` = Π p_i = R / posted_mult.
- `λ` (expected misses) = Σ (1 − p_i).
- `P(≤1 miss)` = Π p_i · (1 + Σ (1 − p_i)/p_i). This is the relevant quantity when Protected Picks allows one miss (the `1MISS` collection).
- `ladder_key` = game | player | stat | side. `player_key` = game | player. `game_key` = game code. `margin_unit` = moneyline and spread of one game (CLA-305: one unit).
- Relation of two legs in one game: `ladder` (same ladder_key), `player` (same player_key, different ladder), `team` (same team prefix), `opp` (opposite teams).
- Co-miss ratio = observed both-miss count / Σ (1 − p_i)(1 − p_j).

### 2.3 Walk-forward protocol

- **Dev fold:** slates Dec 3–19. **Test fold:** Dec 20–26 (for placed legs, Sep 23 to Dec 19 is dev).
- Thresholds were taken from earlier briefs or from the dev fold, then read on the test fold.
- The Dec 27+ holdout stays untouched.
- Standard errors are clustered by game: SE = √(Σ_g (Σ_{i∈g} (y_i − p_i))²) / n.
- Brier scores are reported for the mid and the ask.
- Every policy and cell examined is counted in the ledger entry (Section 9).

---

## 3. Results

### 3.1 As-of leg calibration (unselected candidates)

All quote states, p ≥ 0.80. Columns: n, hit rate, mean p (mid), clustered SE of hit − p, and Brier of p / Brier of ask. Source: `w6_a_asof_cells.jsonl`.

| Class / sport / band | Dev n | Dev hit | Dev p | Dev SE | Test n | Test hit | Test p | Test SE | Test Brier p / ask |
|---|---|---|---|---|---|---|---|---|---|
| NBA NO ceiling 80–85 | 1,023 | 79.9 | 82.4 | 1.3 | 512 | 82.2 | 82.6 | 2.0 | .1463 / .1463 |
| NBA NO ceiling 85–90 | 1,344 | 88.3 | 87.4 | 0.9 | 620 | 87.7 | 87.4 | 1.5 | .1070 / .1071 |
| NBA NO ceiling 90–93 | 779 | 92.6 | 91.3 | 1.0 | 415 | 92.1 | 91.4 | 1.2 | .0733 / .0737 |
| NBA NO ceiling 93–96 | 694 | 92.9 | 94.2 | 1.5 | 310 | 94.2 | 94.3 | 1.5 | .0548 / .0552 |
| NBA NO ceiling 96+ | 322 | 95.0 | 96.7 | 1.4 | 162 | 94.4 | 96.7 | 2.0 | .0530 / .0539 |
| NHL NO ceiling 85–90 | 433 | 88.0 | 87.4 | 1.9 | 75 | 85.3 | 87.5 | 4.2 | .1257 / .1262 |
| NHL NO ceiling 90–93 | 310 | 91.9 | 91.3 | 1.6 | 50 | 96.0 | 91.3 | 3.1 | .0412 / .0393 |
| NHL NO ceiling 93–96 | 140 | 89.3 | 93.9 | 2.8 | 44 | 100 | 93.9 | 1.8 | .0037 / .0021 |
| NBA std YES floor 85–90 | 730 | 89.3 | 87.4 | 1.3 | 363 | 87.1 | 87.5 | 1.8 | .1129 / .1133 |
| NBA std YES floor 90–93 | 358 | 91.1 | 91.2 | 1.6 | 216 | 88.4 | 91.3 | 2.7 | .1033 / .1043 |
| NBA std YES floor 93–96 | 186 | 91.4 | 94.1 | 2.1 | 120 | 92.5 | 94.0 | 2.1 | .0697 / .0711 |
| NBA std YES floor 96+ | 32 | 93.8 | 96.6 | 4.3 | 31 | 100 | 96.5 | 0.7 | .0013 / .0006 |

By quote state (p ≥ 0.85, both classes, NBA + NHL):

| Class / quote state | Dev n | Dev hit vs p | Test n | Test hit vs p | Mean width | Mean κ |
|---|---|---|---|---|---|---|
| NO ceiling, tight | 3,932 | 91.4 vs 90.6 | 1,651 | 91.6 vs 90.9 | 1.9c | 0.87 |
| NO ceiling, wide | 64 | 90.6 vs 91.9 | 28 | **78.6 vs 90.8** | 13–14c | 0.56–0.61 |
| NO ceiling, empty book | 42 | **28.6 vs 92.9** | 7 | 42.9 vs 92.4 | 88c | 0.50 |
| Std YES, tight | 1,284 | 90.7 vs 89.6 | 701 | 89.7 vs 90.0 | 1.8c | 0.90 |
| Std YES, empty book | 27 | **48.1 vs 93.0** | 13 | 46.2 vs 92.9 | 88c | 0.51 |

The mid, the ask and the bid score almost the same on tight legs (test-fold NO ceilings: Brier .07593 / .07588 / .07620). The mid is the leg probability; nothing in this sample beats it. NO-ceiling lint status: PASS 91.5% vs 90.8% (5,496 legs); WARN (all 97c+) 98.9% vs 97.4% (87 legs).

**Reading.**
- Tight-book legs are calibrated across the 85–96 band in both folds.
- There is one negative cell: NBA NO ceilings at 96+. Pooled, 459 of 484 hit (94.8%) against a 96.7% mid, a gap of −1.85 pp with SE 1.1. That is a lead, not a rule (Section 7, F4).
- Empty books are not 93% legs; they are coin flips.

### 3.2 Placed-leg calibration (`*PROT`, totals, spreads)

Deduplicated by (market, side). The anchor is the ask (placed rows carry no bid). Source: `w6_b_placed_cells.jsonl`.

| Class | Band (ask) | Dev n | Dev hit vs ask | Test n | Test hit vs ask | Test clustered SE |
|---|---|---|---|---|---|---|
| **`*PROT` YES** | <85 | 13 | 30.8 vs 63.3 | 195 | 71.3 vs 80.6 | 5.0 |
| **`*PROT` YES** | 85–90 | 2 | — | 208 | **83.2 vs 87.1** | 2.7 |
| **`*PROT` YES** | 90–96 | 1 | — | 281 | **85.8 vs 92.3** | 2.6 |
| **`*PROT` YES** | 96+ | 2 | — | 94 | **100 vs 97.5** | 0.6 |
| Std YES prop (now banned) | 90–96 | 540 | 92.8 vs 92.3 | 41 | 87.8 vs 92.2 | 5.0 |
| NO ceiling | 85–90 | 789 | 88.5 vs 87.2 | 276 | 86.6 vs 87.3 | 2.0 |
| NO ceiling | 90–96 | 966 | 92.8 vs 92.3 | 427 | 93.4 vs 92.4 | 1.2 |
| NO ceiling | 96+ | 133 | 94.7 vs 96.7 | 120 | 97.5 vs 97.7 | 1.3 |
| Total NO (tail) | 85–90 | 28 | 85.7 vs 86.4 | 30 | 96.7 vs 87.0 | 4.7 |
| **Total NO (tail)** | 90–96 | 26 | 96.2 vs 92.5 | 24 | **100 vs 91.9** | 2.0 |
| Total YES (floor) | 90–96 | 78 | 93.6 vs 92.3 | 23 | 87.0 vs 92.0 | 6.7 |
| Spread NO | 85–90 | 22 | 90.9 vs 87.5 | 45 | **80.0 vs 87.5** | 5.8 |
| Spread NO | 90–96 | 25 | 92.0 vs 91.2 | 17 | 88.2 vs 92.5 | 8.0 |
| NCAAB (excluded) | 90–96 | 235 | 91.1 vs 92.5 | 26 | 84.6 vs 91.0 | 6.7 |

**Reading.**
- `*PROT` YES under 96c is the clearest failure in the data. Pooled 85–96c on the test fold: 414 of 489 hit (84.7%) against a mean ask of 90.1c, a gap of −5.5 pp. This repeats CLA-210, CLA-276, CLA-296 and CLA-306 on the same dates, so it is not an independent confirmation.
- `*PROT` YES at 96c+ went 94 of 94 (P = 0.975⁹⁴ ≈ 9% under the ask, so this is not significant on its own).
- Player NO ceilings are priced fairly at the ask on placed legs too.
- Tail-total NO at 90–96c is the strongest booster lead: 49 of 50 against 92.2c. But it rests on 50 legs, 41 games and 10 dates.

### 3.3 Dependence inside a game

Tight legs at p ≥ 0.85, all within-game pairs. Source: `w6_c_pair_comiss.jsonl`. The "adjusted" ratio divides by the calibration factor of each class pair: realized misses run below the mid on these sets (NO ceilings 8.6% realized vs 9.4% predicted), which deflates every raw ratio by about 0.84–0.94.

| Relation | Class pair | Pairs | Both-miss obs / exp | Raw ratio | Adjusted ratio | Implication |
|---|---|---|---|---|---|---|
| Same ladder (two rungs) | NO + NO | 372 | 8 / 1.8 | 4.33 | ≈ 5.2 | Never two rungs of one ladder. |
| Same player, other stat | NO + NO | 5,382 | 77 / 44.6 | 1.72 | ≈ 2.0 | One leg per player. |
| Same player, other stat | YES + YES | 1,291 | 34 / 13.4 | 2.54 | ≈ 2.9 | One leg per player. |
| Same player | YES + NO | 6,022 | 22 / 59.2 | 0.37 | ≈ 0.43 | Opposite tails: worse for a parlay (see below). |
| Teammates | NO + NO | 41,492 | 305 / 350.4 | 0.87 | ≈ 1.04 | Independent. |
| Teammates | YES + YES | 6,716 | 65 / 71.7 | 0.91 | ≈ 1.03 | Independent. |
| Opponents | NO + NO | 47,239 | 282 / 402.1 | 0.70 | ≈ 0.84 | Mildly negative. |
| Opponents | mixed | 38,365 | 307 / 362.1 | 0.85 | ≈ 0.99 | Independent. |

The earlier attempt found cross-game pairs at ρ ≈ 0.001 (1.9M pairs; not recomputed here).

How dependence changes P(both hit). P(A∩B) = 1 − q_A − q_B + P(both miss).

- **Positive co-miss raises P(both hit).** For two same-player NO legs at p = 0.94, independence gives 88.36% and a ratio of 2.0 gives 88.72%, which is +0.36 pp, or 1.004× in multiplier terms. Kalshi takes 4–8% of the second leg's multiplier for a same-game addition (GB-145: credit 92–96%, and twice an outright *decrease*). The correlation benefit (≈ 0.4%) is an order of magnitude smaller than the haircut (≈ 5%).
- **Negative co-miss lowers P(both hit)**, so a same-player YES + NO pair is worse than independent before the haircut.
- **Conclusion:** take legs from different games. Same-game legs from different players cost the haircut and gain nothing. Same-player stacks cost the haircut, gain almost nothing, and concentrate exposure.

### 3.4 Multiplier efficiency by band (why ranking by p loses at a fixed target)

Tight as-of legs, Dec 3–26.

| p band | n | Mean half-spread | Mean κ | Legs for 100x | Legs for 1,000x | R for a 100x ticket | P(all hit), 100x |
|---|---|---|---|---|---|---|---|
| 80–85 | 2,855 | 0.9c | 0.946 | 25 | 38 | 0.769 | 0.77% |
| 85–90 | 3,511 | 0.9c | 0.926 | 37 | 55 | 0.693 | 0.69% |
| 90–93 | 2,091 | 0.9c | 0.889 | 57 | 85 | 0.565 | 0.57% |
| 93–96 | 1,413 | 1.0c | 0.823 | 92 | 138 | 0.380 | 0.38% |
| 96–98 | 521 | 1.1c | 0.672 | 195 | 293 | 0.113 | 0.11% |
| 98+ | 32 | 1.0c | 0.508 | 458 | 687 | 0.011 | 0.01% |

The half-spread is almost constant at about 1c. The log-multiplier a leg contributes, ln(1/ask), shrinks to zero as p → 1. So high-p legs spend almost all of their cost on spread. Because P_win = R/M at a fixed posted M, the ticket's win probability is maximized by maximizing R, which means ranking by κ.

This does **not** trade leg accuracy for quote EV. Every leg is still calibrated, and the ticket's true hit probability is higher. The 85% floor stays, because 80–85c legs fail on placed `*PROT` YES and on placed std YES (Section 3.2). For Dabble, where payout depends on leg count rather than leg prices, κ is irrelevant and p alone ranks (Section 5).

### 3.5 Ladder replay (100x, 250x, 500x, 1000x)

19 graded slates (Dec 3–26). Pool: tight legs at p ≥ 0.85. One ticket per slate and target. Source: `w6_d_ladder_replay.jsonl`, `w6_d2_capacity_r3.jsonl`.

Policies:
- **R0**, greedy by p: no player or game caps.
- **R1**, rules + rank by p: NO ceilings with lint not BLOCK and p < 0.96, plus std YES at p ≥ 0.96 as the `*PROT` twin; one leg per player; at most three per game.
- **R2**, rules + rank by κ over all rungs: the same pool and caps as R1.
- **R3**, rules + the safest rung per player, players ranked by κ.

| Policy | M | Slates reaching M | Mean legs | Mean games | Max legs per game | Σ P_win (expected clean) | Clean | Σ P(≤1 miss) | Tickets ≤1 miss | Σλ / misses | Mean R |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R0 | 100 | 18 | 104.3 | 10.8 | 35 | 0.064 | 0 | 0.43 | 0 | 99.9 / 103 | 0.364 |
| R0 | 1000 | 18 | 136.3 | 11.4 | 49 | 0.005 | 0 | 0.05 | 0 | 145.3 / 148 | 0.280 |
| R1 | any | **0** | — | — | 3 | — | — | — | — | — | — |
| R2 | 100 | 11 | 34.1 | 13.6 | 3 | 0.083 | 0 | 0.52 | 1 | 50.0 / 44 | **0.804** |
| R2 | 250 | 6 | 41.0 | 15.5 | 3 | 0.016 | 0 | 0.12 | 0 | 33.0 / 28 | 0.740 |
| R2 | 500 | 4 | 46.8 | 18.3 | 3 | 0.005 | 0 | 0.04 | 0 | 24.9 / 16 | 0.671 |
| R2 | 1000 | 4 | 53.3 | 19.3 | 3 | 0.002 | 0 | 0.02 | 0 | 27.9 / 18 | 0.618 |
| R3 | 100 | 6 | 41.5 | 17.0 | 3 | 0.041 | 0 | 0.26 | 1 | 28.1 / 25 | 0.726 |
| R3 | 250 | 3 | 51.7 | 20.7 | 3 | 0.006 | 0 | 0.05 | 0 | 17.3 / 10 | 0.580 |
| R3 | 500 | 2 | 59.0 | 22.5 | 3 | 0.002 | 0 | 0.02 | 0 | 13.1 / 4 | 0.527 |
| R3 | 1000 | 1 | 67 | 24 | 3 | 0.001 | 0 | 0.01 | 0 | 7.0 / 3 | 0.608 |

Slate capacity with the safest rung per player, every eligible leg used (posted multiplier, sorted over 19 slates):
- At most 2 per game: 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 5, 5, 5, 5, 7, 9.
- At most 3 per game: 1, 2, 2, 2, 3, 3, 4, 5, 5, 6, 8, 8, 11, 11, 12, 14, 17, 24, 33.

**Reading.**

1. **No ticket-level outcome test is possible at these multipliers.** Expected clean tickets summed to 0.002–0.08 per policy, and 0 were observed. Evaluation must rest on leg calibration plus exact multiplier algebra. Realized misses track λ: R2 100x 44 vs 50.0, R0 100x 103 vs 99.9.
2. **Ranking by p cannot reach 100x under the independence caps** (R1: 0 of 19 slates; the best slate reached 34x). To reach 100x, R0 had to stack up to 35 legs in one game, which violates every independence rule. Its R of 0.36 means a $5 ticket is worth $1.82 at posted prices, compared with $4.02 for R2.
3. **R2 beats R3 on R** (0.80 vs 0.73 at 100x) and on reach (11 vs 6 slates), because the most efficient rung of a player is usually below the safest one. R3 honors "true leg hit probability first" for each player. R2 is the efficiency variant. Default to R3 and shadow R2 (Section 7, F2).
4. **500x and 1000x need boosters from other games and sports.** NBA/NHL props alone reached them on 1–4 slates.

### 3.6 Dabble 16-leg replay

Pool: tight legs at p ≥ 0.90, lint not BLOCK, one leg per player. The Kalshi mid stands in for the probability of the equivalent Dabble line. Source: `w6_e_dabble16_replay.jsonl`.

| Policy | Slates filled to 16 / 19 | Legs | Leg hit vs mean p | 16/16: obs / exp | ≥15/16: obs / exp | Misses obs / exp | Share of std-YES twins |
|---|---|---|---|---|---|---|---|
| D1: top-16 by p, ≤2 per game | 12 | 192 | 96.9% vs 96.5% | **7 / 6.86** | **11 / 10.67** | 6 / 6.7 | 4% |
| D2: D1 without NO ceilings at 96c+ | 12 | 192 | 96.4% vs 95.4% | 6 / 5.64 | 11 / 9.98 | 7 / 8.9 | 33% |
| D3: top-16 by p, 1 per game | 4 | 64 | 95.3% vs 96.5% | 2 / 2.27 | 3 / 3.58 | 3 / 2.2 | 3% |

Test fold (Dec 20–26), D1: Dec 21 16/16 (P = 0.653); Dec 23 one miss (0.653); Dec 26 two misses (0.614). Dec 22 (3 games) and Dec 25 (5 games) could not fill.

**Reading.** P(16/16) is about 0.61–0.65 when the slate has 10+ games of 96–97% legs. A cap of one leg per game fills only 4 of 19 slates. Excluding the 96c+ NO ceilings costs about 1 pp of hit rate per leg with no offsetting gain, so the CLA-356 F4 lead does not apply to Dabble selection.

---

## 4. Kalshi combo leg-selection rules (spec v1)

Status tags:
- **[STANDING]**: already a standing order or a production gate; restated here.
- **[CONFIRMED]**: supported by this report on the test fold and by earlier briefs. Safe as a veto or cap, but still needs Blaine's yes before live use.
- **[NEW]**: needs Blaine's yes plus a forward test.
- **[LEAD]**: shadow only.

### 4.1 Universe gates (every leg, hard)

| ID | Rule | Tag |
|---|---|---|
| U1 | Sport ∈ {NBA, NFL, NHL, NCAAF, MLB}. Reject NCAAB/WCBB (unless Blaine directly changes this), soccer, tennis, UFC, darts, cricket, intl basketball and non-sports events. | STANDING |
| U2 | The event is in the current combo collection, and the side is allowed (no NO on `KXNBAGAME`, `1H`, `1Q`, `RACE`). | STANDING (GB-145) |
| U3 | A YES player prop must be a `*PROT` series market designated protected. Reject standard YES props. Reject every NHL YES player prop (no series exists). | STANDING |
| U4 | Protected Picks is on for the ticket. | STANDING |
| U5 | Pregame only. The injury check is done and timestamped; for NHL legs, both starting goalies are confirmed. | STANDING |

### 4.2 Quote and probability gates

| ID | Rule | Evidence | Tag |
|---|---|---|---|
| Q1 | Veto if bid < 0.30 (empty book). | 29–48% hit at a 93–96c ask, 89 legs | CONFIRMED (CLA-213, CLA-306) |
| Q2 | Veto if width > 5c (wide book). | NO ceilings 78.6% vs 90.8% (test) | CONFIRMED |
| Q3 | `p_leg` = own-book mid. No model promotion or demotion. Blaine's requested floor is checked against `p_leg`, not the ask. | Brier ties; CLA-184/306 | CONFIRMED |
| Q4 | `p_leg` ≥ max(0.85, Blaine's floor). | 80–85c placed YES and `*PROT` fail | CONFIRMED |
| Q5 | Re-quote at build time. If the leg's ask moved by ≥ 2c since the pool snapshot, recompute every gate. | GB-145: asks drifted up to 5c in 13 minutes | NEW (operational) |

### 4.3 Class gates

| ID | Class | Admit if | Evidence | Tag |
|---|---|---|---|---|
| C1 | `*PROT` YES player floor (anchor) | Protected ask ≥ 0.96 and the Q gates pass. No κ requirement. At most 2 anchors per ticket per 100x of target (they add ≈ 3% multiplier each). | 90–96c: 85.8% vs 92.3% (n = 281); 96c+: 94/94 | CONFIRMED |
| C2 | Player NO ceiling (core) | Lint status PASS (WARN only on Blaine's direct request). 0.85 ≤ p_leg < 0.96. κ ≥ 0.75. Not a "ceiling trap": the rung must pass the existing cushion lints (CLA-323/325/332/346). For stars, the spread cell is checked (CLA-346: star short nights follow the spread). | Tight PASS 91.5% vs 90.8%, both folds; placed fair at ask | CONFIRMED |
| C3 | Tail total NO (booster; game or team total) | p_leg ≥ 0.90. From a game with **no other leg on the ticket**. NHL: goalies confirmed, and the backup-goalie flag is logged (CLA-110). Sport vetoes from GB-145 §4 apply. | Placed 49/50 at a 92.2c ask (lead) | CONFIRMED as admissible; the edge is a LEAD |
| C4 | Alt spread NO (booster) | p_leg ≥ 0.90 (not 85). One leg per margin unit (moneyline + spread of one game). From a game with no other leg. | Spread NO 85–90c test 80.0% vs 87.5% (n = 45) | NEW (stricter floor) |
| C5 | Total YES floor / moneyline YES | p_leg ≥ 0.90, one per game, from a game with no other leg. | Thin samples; no evidence either way | NEW |
| C6 | NO ceiling at 96c+ | Excluded from Kalshi ladders by κ (mean 0.67), not by accuracy. | NBA −1.9 pp vs mid (lead) | LEAD |

### 4.4 Independence and exposure caps

| ID | Rule | Evidence | Tag |
|---|---|---|---|
| I1 | Never two rungs of one `ladder_key` on a ticket. | Co-miss ≈ 5× | STANDING (CLA-305/306) |
| I2 | At most one leg per player per ticket, whatever the stat or side. | Same-side co-miss 2.0–2.9×; opposite sides 0.43× | CONFIRMED |
| I3 | At most 3 legs per game per ticket. Each leg after the first in a game must re-quote at ≥ 97% credit (marginal multiplier ÷ 1/ask); otherwise drop it. | GB-145: same-game credit 92–96%, twice negative | CONFIRMED (cap) / NEW (credit check) |
| I4 | Moneyline + spread of one game form one margin unit: at most one leg per unit. Same-direction game/spread stacks are already blocked by CoS-104/BP-90. | CLA-305 | STANDING |
| I5 | Boosters (C3–C5) come only from games not otherwise on the ticket. Cross-game and cross-sport legs are independent (ρ ≈ 0.001) and are paid at 99–101% credit. | GB-145, Section 3.3 | CONFIRMED |
| I6 | **Switch player, never a tighter rung.** If a player's safer rung is at its exposure cap, take the next player's safest eligible rung, never that player's tighter rung. | CLA-306: 96.0% vs 87.7%; CLA-305: +34 pp clean in replay | STANDING |
| I7 | Wave caps: each (ticker, side) on at most 2 tickets per wave (existing gate). Each player on at most ⌈T/3⌉ tickets of a T-ticket wave. Rotate the deal start: copy k of candidate j starts at (j + k·(1 + ⌊j/T⌋)) mod T. Check for duplicate tickets. | CLA-305 deal trap | STANDING (2/wave) / NEW (player cap) |
| I8 | Dollar exposure: Σ stake of tickets that lose if one leg misses (beyond the protected allowance) ≤ 50% of the wave's dollars, and ≤ 60% for any one game. | Policy choice, not measured | NEW |

### 4.5 Ladder construction (100x, 250x, 500x, 1000x)

| ID | Rule | Tag |
|---|---|---|
| L1 | **Capacity gate.** Compute C = Π(1/ask) over the eligible pool after U, Q, C and I1–I5 (safest rung per player, at most 3 per game). Build rung M only if C ≥ 1.08·M, using the 8% rung margin from CLA-267. Otherwise build lower rungs only, and tell Blaine which rungs were not built and why. | NEW |
| L2 | **Fill order:** (a) C1 anchors up to their cap; (b) C2 core legs: the safest rung per player, players ranked by κ (R3); (c) C3–C5 boosters from new games, ranked by κ; (d) stop as soon as posted_mult ≥ M. | NEW |
| L3 | **Report P_win, P(≤1 miss), λ and R for every ticket.** Example: a $5 ticket at R = 0.73 is worth $3.65 at posted prices; a 100x ticket has P_win ≈ 0.73%. Nothing in this report found legs that are +EV against the mid, so every rung is expected to lose money at posted prices. That is a property of the product, not a construction fault. | NEW (audit) |
| L4 | Read every RFQ quote and take the best. If the best maker drops out after a 99c+ addition, remove that leg. | STANDING (GB-145) |

---

## 5. Dabble 16-leg rules (spec v1)

The payout depends on leg count, not on leg prices, so the objective is to maximize Π p. Blaine places Dabble slips himself.

| ID | Rule | Evidence | Tag |
|---|---|---|---|
| D-1 | Exactly 16 legs. Never 15 or 17. | Standing order | STANDING |
| D-2 | Scope as U1. NCAAB is excluded from live slips too. | Standing order | STANDING |
| D-3 | A Kalshi mid is used as p only if the Dabble line is the same event (Dabble "under 19.5 pts" ≡ Kalshi NO 20+). Otherwise the leg needs its own calibrated source, or it is skipped. | — | NEW |
| D-4 | p ≥ 0.90 on a tight Kalshi book (Q1/Q2 apply). Rank by p descending. No κ test. 96c+ legs are allowed. | D1: 96.9% vs 96.5%, 16/16 7 vs 6.86 | CONFIRMED |
| D-5 | One leg per player. At most 2 per game. If that cannot fill 16, allow up to 3 per game with different players only. Never the same player twice. | Different-player co-miss ≈ 1.0; same player 2–3× | CONFIRMED |
| D-6 | NHL slates: finalize only after the goalie and injury reports (about 2:30 PM PT). | Standing order | STANDING |
| D-7 | Report P(16/16) and P(≥15/16). If P(16/16) < 0.40, flag the slip to Blaine; do not change the leg count. | — | NEW |

---

## 6. Pre-bet audit and post-mortem

### 6.1 Pre-bet (every ticket, before any order)

1. Immutable snapshot of every leg: ticker, side, bid, ask, width, `p_leg`, `κ`, lint status, gate results and `built_at`. Write it before placing; never use `--skip-audit`.
2. Recompute U1–U5, Q1–Q5, C1–C6, I1–I8 and L1 on a fresh quote. Any failure blocks the ticket.
3. Ticket metrics: posted_mult, P_win, P(≤1 miss), λ, R, legs per game (max), same-player pairs (must be 0), nested pairs (must be 0), and the count of same-game additions with their re-quoted credit.
4. Duplicate check against existing tickets and the wave (exact ticket-id match, plus each leg's per-wave copy count).
5. Stake in dollars as Blaine requested. Report the posted value: stake × R.

### 6.2 Post-mortem (after settlement)

1. Verify fills in `data/real_kalshi_combos.jsonl` and `data/real_bets/<date>_<label>.json` against the snapshot.
2. Per leg: outcome, `p_leg` at build time, miss attribution (injury, minutes, blowout, overtime, empty book). Watch for the ledger traps: cash-outs counted as wins in `legs_all.jsonl`, and voids.
3. Per ticket: misses against λ, and the z of Σ(y − p) by class.
4. Rolling calibration by class × band (CLA-116 tracker). Alert if any class runs more than 3 pp below `p_leg` over 200+ legs.

---

## 7. Shadow tests and promotion criteria

Every test uses only legs built before tip, with Dec 27 onward as the forward window. The holdout stays untouched until each test's sample is reached. The bar is t ≥ 3.0 with game-clustered SE, as the standing orders require.

| Test | Hypothesis | Metric | Sample to read | Promote / act if |
|---|---|---|---|---|
| F1 | `*PROT` YES below 96c under-hits | hit − ask, 85–96c `*PROT` YES legs in the pool (not only placed ones) | ≥ 300 legs, ≥ 60 games | Gap ≤ −3 pp with t ≤ −3 → keep C1 as a hard veto. If the gap ≥ −1 pp, revisit the floor. |
| F2 | R2 (κ over all rungs) beats R3 (safest rung) | R per ticket at equal M; leg calibration of the chosen sets | ≥ 20 slates, ≥ 800 legs per policy | R2's chosen legs hit within 1 pp of `p_leg` (t > −2) **and** Blaine approves → swap L2(b) to R2. |
| F3 | Tail-total NO at 90–96c beats the ask | hit − ask, clustered by game | ≥ 150 legs, ≥ 100 games | t ≥ 3.0 → raise the C3 rank (an edge, not just admissibility). |
| F4 | NBA NO ceilings at 96c+ under-hit the mid | hit − mid | ≥ 600 legs | t ≤ −3 → also exclude them from Dabble D-4. |
| F5 | The Dabble D1 policy is calibrated | leg hit − p; 16/16 count vs Σ P | ≥ 30 filled slates | Leg gap ≥ −1 pp and the clean-count z within ±2 → D-4/D-5 stay. |
| F6 | The same-game re-quote credit check (I3) helps | Best-quote multiplier with vs without the second same-game leg | ≥ 30 RFQ pairs, **read-only quotes requested by Blaine only** (research workers may not send RFQs) | Mean credit < 97% → keep I3. |

Shadow-output schema `cla356.leg_rules.leg.v1` (one JSON line per candidate leg, per build):

```json
{"schema":"cla356.leg_rules.leg.v1","built_at":"2026-12-28T15:30:00-08:00","slate":"2026-12-28",
 "ticker":"KXNBAREBPROT-26DEC28XXXYYY-...","side":"yes","sport":"nba","series":"KXNBAREBPROT",
 "class":"C1_PROT_YES","is_prot":true,"bid":0.96,"ask":0.97,"width":0.01,"quote_state":"tight",
 "p_leg":0.965,"p_source":"own_mid","band":"96-98","kappa":0.86,
 "ladder_key":"26DEC28XXXYYY|PLAYERKEY|REB|yes","player_key":"26DEC28XXXYYY|PLAYERKEY",
 "game_key":"26DEC28XXXYYY","margin_unit":null,"lint_status":"PASS",
 "gates":{"U1":true,"U2":true,"U3":true,"U5":true,"Q1":true,"Q2":true,"Q4":true,"C":true},
 "veto":[],"admit_kalshi":true,"admit_dabble":true,"tier":"ANCHOR","outcome":null}
```

Ticket schema `cla356.leg_rules.ticket.v1`:

```json
{"schema":"cla356.leg_rules.ticket.v1","built_at":"...","label":"D28-W1-T3","target_mult":100,
 "stake_usd":5.00,"legs":["ticker|side", "..."],"n_legs":34,"n_games":15,"max_legs_per_game":3,
 "same_player_pairs":0,"nested_pairs":0,"same_game_additions":[{"leg":"...","credit":0.97}],
 "capacity_mult":118.4,"posted_mult":101.2,"p_win":0.0079,"p_le1":0.061,"lambda":4.5,"R":0.80,
 "posted_value_usd":4.00,"policy":"R3","checks_failed":[],"misses":null,"clean":null}
```

---

## 8. Prototype

Unexecuted Python: the runner refused Python. The logic matches the executed jq builder in `CLA-356_scripts/README.md`.

```python
import math

CORE = {"nba", "nfl", "nhl", "ncaaf", "mlb"}            # NCAAB excluded on live tickets
YES_ONLY = ("KXNBAGAME", "KXNBA1H", "KXNBA1Q", "KXNBARACE")

def quote_state(bid, ask):
    if bid < 0.30: return "empty_book"
    return "wide" if ask - bid > 0.05 else "tight"

def leg_class(leg):
    s, side, prop = leg["series"], leg["side"], leg["is_prop"]
    if prop and side == "yes": return "C1_PROT_YES" if s.endswith("PROT") else "REJECT_STD_YES"
    if prop: return "C2_NO_CEIL"
    if "TOTAL" in s: return "C3_TOTAL_NO" if side == "no" else "C5_TOTAL_YES"
    if "SPREAD" in s: return "C4_SPREAD_NO" if side == "no" else "REJECT"
    if "GAME" in s and side == "yes": return "C5_ML_YES"
    return "REJECT"

def gate(leg, floor=0.85):
    v = []
    if leg["sport"] not in CORE: v.append("U1_scope")
    if leg["series"].startswith(YES_ONLY) and leg["side"] == "no": v.append("U2_yes_only")
    if leg["sport"] == "nhl" and leg["is_prop"] and leg["side"] == "yes": v.append("U3_no_nhl_prot")
    qs = quote_state(leg["bid"], leg["ask"])
    if qs != "tight": v.append("Q1Q2_" + qs)
    p = (leg["bid"] + leg["ask"]) / 2
    kap = math.log(leg["ask"]) / math.log(p) if 0 < p < 1 else 0
    c = leg_class(leg)
    if c.startswith("REJECT"): v.append(c)
    if p < max(0.85, floor): v.append("Q4_floor")
    if c == "C1_PROT_YES" and leg["ask"] < 0.96: v.append("C1_prot_lt96")
    if c == "C2_NO_CEIL" and (leg.get("lint") != "PASS" or p >= 0.96 or kap < 0.75): v.append("C2")
    if c in ("C3_TOTAL_NO", "C4_SPREAD_NO", "C5_TOTAL_YES", "C5_ML_YES") and p < 0.90: v.append("C3C5_floor")
    return dict(leg, p_leg=p, kappa=kap, cls=c, quote_state=qs, veto=v, admit=not v)

def build_ticket(pool, M, max_per_game=3, capped_players=frozenset()):
    ok = [l for l in map(gate, pool) if l["admit"]]
    safest = {}
    for l in ok:                                   # R3: safest eligible rung per player
        k = l.get("player_key") or l["ticker"]
        if k in capped_players: continue           # I6: switch player, never a tighter rung
        if k not in safest or l["p_leg"] > safest[k]["p_leg"]: safest[k] = l
    cand = list(safest.values())
    anchors = sorted([l for l in cand if l["cls"] == "C1_PROT_YES"], key=lambda l: -l["p_leg"])
    core = sorted([l for l in cand if l["cls"] == "C2_NO_CEIL"], key=lambda l: (-l["kappa"], -l["p_leg"]))
    boost = sorted([l for l in cand if l["cls"].startswith(("C3", "C4", "C5"))], key=lambda l: (-l["kappa"], -l["p_leg"]))
    cap_mult = math.exp(sum(-math.log(l["ask"]) for l in cand))
    if cap_mult < 1.08 * M: return {"built": False, "reason": "L1_capacity", "capacity": cap_mult}
    legs, per_game, units, lm = [], {}, set(), 0.0
    n_anchor_cap = 2 * max(1, round(M / 100))
    for group in (anchors[:n_anchor_cap], core, boost):
        for l in group:
            if lm >= math.log(M): break
            g = l["game_key"]
            if l["cls"].startswith(("C3", "C4", "C5")) and per_game.get(g): continue   # I5
            if per_game.get(g, 0) >= max_per_game: continue                            # I3
            if l.get("margin_unit") and l["margin_unit"] in units: continue           # I4
            legs.append(l); per_game[g] = per_game.get(g, 0) + 1; lm += -math.log(l["ask"])
            if l.get("margin_unit"): units.add(l["margin_unit"])
    lp = sum(math.log(l["p_leg"]) for l in legs)
    lam = sum(1 - l["p_leg"] for l in legs)
    return {"built": lm >= math.log(M), "legs": legs, "posted_mult": math.exp(lm),
            "p_win": math.exp(lp), "p_le1": math.exp(lp) * (1 + sum((1 - l["p_leg"]) / l["p_leg"] for l in legs)),
            "lambda": lam, "R": math.exp(lp + lm), "max_legs_per_game": max(per_game.values(), default=0)}

def build_dabble16(pool):
    ok = [l for l in map(lambda x: gate(x, 0.90), pool) if l["admit"] or l["veto"] == ["C2"]]  # D-4: 96c+ allowed
    ok.sort(key=lambda l: -l["p_leg"])
    for cap in (2, 3):                              # D-5
        legs, players, games = [], set(), {}
        for l in ok:
            if l["player_key"] in players or games.get(l["game_key"], 0) >= cap: continue
            legs.append(l); players.add(l["player_key"]); games[l["game_key"]] = games.get(l["game_key"], 0) + 1
            if len(legs) == 16: break
        if len(legs) == 16:
            p = math.prod(l["p_leg"] for l in legs)
            return {"legs": legs, "p16": p, "p15": p * (1 + sum((1 - l["p_leg"]) / l["p_leg"] for l in legs)), "game_cap": cap}
    return {"legs": [], "reason": "cannot_fill_16"}
```

Known gaps in the prototype:
- `build_dabble16` relaxes the C2 veto wholesale. It should only lift the 96c and κ parts and keep lint PASS.
- The anchor cap formula is a placeholder.
- The `*PROT` quote is assumed to be its own book (CLA-297 confirmed that the pool carries `*PROT` bid/ask).

---

## 9. Worked examples (Dec 26 as-of quotes, 30 minutes before first tip)

**Example 1: gating six real legs.**

| Leg | Bid / ask | p_leg | κ | Kalshi ladder | Dabble | Outcome |
|---|---|---|---|---|---|---|
| NOP Y. Missi NO 15+ pts | .97 / .99 | .980 | 0.50 | Reject (C2: p ≥ .96, κ < .75); adds only 1.010× | Admit (rank 1) | Hit |
| ATL D. Daniels NO 20+ pts | .96 / .97 | .965 | 0.86 | Reject (C2: p ≥ .96) | Admit | **Missed** |
| TB J. Carlson NO 2+ pts (NHL) | .86 / .87 | .865 | 0.96 | Admit (C2 core, top κ); adds 1.149× | Reject (p < .90) | Hit |
| PHX D. Booker NO 5+ 3PM | .88 / .89 | .885 | 0.95 | Admit (C2 core) | Reject (p < .90) | Hit |
| TOR J. Shead YES 2+ ast (std quote .96/.98) | — | .970 | — | Only via `KXNBAASTPROT`; admit (C1) if the protected ask ≥ .96 | Admit | Hit |
| MIN Q. Hughes NO 4+ pts (NHL) | .95 / .99 | .970 | 0.33 | Reject (κ); 99c can also drive the best maker away | Admit | Hit |

**Example 2: 100x rung, Dec 26, policy R2.** 34 legs from 15 games, at most 3 per game, one per player.
- posted_mult ≥ 100, R = 0.794, so P_win = 0.79% and a $5 ticket is worth $3.97 at posted prices.
- λ = 4.5 expected misses, so P(≤1 miss) = e^(−4.5)·(1 + 4.5) ≈ 6.1%.
- Realized: 5 misses (ticket lost).
- R0 built the same target on the same slate from 121 legs in 18 games, with up to 15 legs in one game and R = 0.245. That is $1.22 of posted value per $5, with λ = 5.9 (realized 5 misses). Across all slates, R0 put up to 35 legs in one game.
- R1 (rank by p under the caps) took all 57 eligible legs and stopped short of 100x, with R = 0.43. Ranking by p does not reach the target.

**Example 3: capacity gate.** Dec 22 had 3 games. Safest-rung capacity at 3 per game was about 1x (9 legs, rounded posted product 1; Dec 25, 5 games: 2x from 15 legs), so L1 blocks 100x and every higher rung on NBA/NHL props alone. The only legal ways up are C3–C5 boosters from other games (for example an NFL or NCAAF tail total) or no ticket. Stacking a fourth leg in one game, or a second rung of one player, is not allowed.

**Example 4: cap switch (I6).** Suppose Booker NO 5+ 3PM (88.5%) is already on two tickets of the wave. Do not add Booker NO 4+ 3PM (a tighter rung, lower p). Take the next player's safest rung instead, for example ATL N. Alexander-Walker NO 6+ 3PM (88.5%, κ 0.95). CLA-306's cap replay: next player 96.0% vs tighter rung 87.7%.

**Example 5: tail-total booster (C3), from GB-145 quotes.**
- NHL PIT@CAR NO Over 9.5 at 94c, with no other PIT@CAR leg on the ticket, goalies confirmed. Admit. RFQ credit 99.9%, so it adds about 1.06×.
- DET@CHI NO Over 254.5 at 96c when another DET@CHI leg is already on the ticket. Reject (I5). The RFQ paid 93–96% credit on it.

**Example 6: Dabble 16, Dec 26, policy D1.** 16 legs from 11 games, mean p 0.970, P(16/16) = 0.614, P(≥15/16) ≈ 0.92. Realized: 14 of 16 (Daniels NO 20+ and Morant NO 8+ reb missed).

---

## 10. Multiple-testing ledger entry and caveats

Versions examined in this brief (count all of them in the ledger):
- 5 ladder policies (R0, R1, R2, R3, plus the CAP capacity readout) × 4 targets.
- 3 Dabble policies.
- 6 veto rules (Q1, Q2, C1, C4 floor, C6, the I3 credit check).
- 30 calibration cells read for direction.

Promoted: **0.** Every [NEW] rule is a construction or audit spec awaiting Blaine's yes.

Caveats:
1. The as-of set is NBA/NHL props only. The `*PROT` and booster findings rest on placed legs (ask-anchored, selected, mostly Dec 20–26, overlapping earlier briefs).
2. 19 graded as-of slates. No ticket-level outcome test is possible at 100x+ (expected clean tickets < 0.1 per policy).
3. The std YES at 96c+ in the replays is a twin standing in for `*PROT` YES. The protected ask runs about 1.8c above the standard ask (CLA-303), so the real κ of anchors is lower than in the replay.
4. The pricing of the `1MISS` collection (Protected Picks) was not available here. P(≤1 miss) is reported, but the multiplier a protected ticket actually gets must come from the RFQ quote.
5. Fees are not modelled.
6. The Dabble replay uses Kalshi mids as the probability of the equivalent Dabble line. Dabble's own lines and payout schedule were not checked (CLA-112: mixed payout conventions).
7. The I8 dollar-exposure caps and the C1 anchor-count cap are policy choices, not measured quantities.
8. The earlier attempt's `res_*` files were not reused, because their programs are lost.
