# CLA-362: Leg-selection rules from the GB-145 "Findings"

Worker 3, 2026-12-27, about 8:40–9:30 PM PT. Reference input: `research/discovery/all_sport_booster_universe.md`, section 3, "Findings" (items 1–6, the RFQ multiplier experiments of December 26).

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB numbers are reported for research, but NCAAB stays out of live Kalshi tickets. This is research and specification only. No database was opened, no order or RFQ was sent, no production file was edited, nothing was committed or pushed, and no secret was read.

**Holdout.** No result for a game dated December 27, 2026 or later was read. Every graded number ends on December 26.

**How it was run.** `python3` is refused in this runner. Every number comes from inline `jq` programs run on extracts that earlier briefs had already saved. The programs and golden values are in `research/claude_architect/reports/CLA-362_scripts/README.md`. The Python in section 8 is a specification and **has not been executed**.

**Relation to earlier work.** CLA-177 (walk-forward), CLA-206 (follow-through) and CLA-267 (executed shadow engine) already tested the six Findings as pricing claims. They rejected them as hit-rate features, confirmed the tick grid, withdrew the fixed same-game haircut, and gated 98.5¢+ surplus legs. This brief does not redo that work. It does three new things:

1. It turns the Findings into **one leg-selection rulebook per rung** (100X, 250X, 500X, 1000X) plus Dabble 16, with exact thresholds.
2. It measures **where the dependence actually sits**, by splitting the same-game residual correlation into same entity, same team and the rest of the game. That split shows that Finding 2's "same game" is the wrong unit: the unit is the **entity**.
3. It measures **marginal leg credit and tick share at each ladder rung** on real fills. That shows Finding 1 ("full credit") fails exactly where the ladder lives.

---

## 1. Summary

1. **Dependence lives in the entity, not the game.** An entity is one player across every stat and rung, or one game-market ladder. Correlations below are of residuals (outcome minus ask), on unique placed Kalshi legs priced 80–99.5¢, excluding NCAAB (6,079 legs, 43 dates):

   | Pair type | Residual correlation | SE |
   |---|---|---|
   | Same entity | **0.166** | 0.022 |
   | Same team, different player | 0.019 | 0.010 |
   | NHL teammates | 0.046 | 0.015 |
   | Rest of the same game (other side, game markets) | 0.005 | 0.004 |
   | Different games, same date | 0.0001 | 0.0017 |

   Different players from the same NBA game are close to independent. Two legs on the same player are not.

2. **Same-entity stacks break Protected tickets.** On placed tickets there were 445 distinct same-entity blocks (one per entity and date, 21 dates).
   - **27 blocks had two or more misses**, against **7.1** expected if the legs were independent (3.8x; Poisson z ≈ 7.5; spread over 12 dates).
   - Same-direction blocks (two ceilings, or two floors, on one player) went **25 against 5.6**.
   - The excess appears in every chronological fold: 10 against 3.1 to Nov 30, 2 against 0.9 on Dec 1–13, and 23 against 5.7 on Dec 14–26.
   - Protected Picks forgives one miss, so a second miss inside one entity turns a survivable ticket into a dead one.
   - **97 of 191 tickets placed Dec 14–26 (51%) carried at least one such stack**, against 74 of 369 earlier.

3. **Finding 1's "full credit" does not hold at ladder rungs.** On 134 real fills with a rung target, the share of the paid price explained by the legs (`credit = ∏ask / P`) was:

   | Rung | Fills | Median credit | Median tick (% of price) | A 92¢ leg moves the price by |
   |---|---|---|---|---|
   | 100X | 28 | 0.78 | 1.1% | 6.2% |
   | 250X | 30 | 0.60 | 2.4% | 4.8% |
   | 500X | 37 | 0.47 | 5.0% | 3.7% |
   | 1000X | 39 | 0.48 | 7.1% | **3.8%, under one tick** |

   - At 1000X a 92¢ leg was sub-tick (under half a tick) on 20 of 39 fills.
   - Real 1000X fills paid a median **0.71 of the rung**, which is about 710x.
   - Every added leg costs its full miss probability but buys only `credit × (1 − ask)` of price.

4. **Leg calibration by class and band is what to select on, not quote EV.** These are unique placed legs, Brier scores at the ask (§5).
   - `*PROT` YES under 96¢ is the one badly miscalibrated class: −3.5 to −8.3 pp per band, on 623 legs.
   - At 95¢+, `*PROT` YES is calibrated: 71 legs, −0.1 pp; and 47 of 47 at 98¢+.
   - NO ceilings and team-level boosters at 85–95¢ are calibrated or slightly better: +0.5 to +1.3 pp.
   - A compliance flag built from the standing rules was stable across all three chronological folds: compliant legs ran +0.5 / +1.4 / +0.6 pp against the ask, non-compliant legs +0.3 / −2.4 / −3.3 pp. Brier was 0.076–0.080 against 0.107–0.131.

5. **Dabble.** Two legs on the same player correlate at **0.384** (SE 0.058). Every other pair type is near the date-level model error (cross-game 0.044). The single extra lead is **NHL opponents in one game, 0.144 (SE 0.039)**.

**What to change (shadow only; nothing goes live without Blaine):**

- **R-E1, one leg per entity per ticket.** This is the statistical form of the standing "switch player, never a tighter rung" rule.
- **R-T1 to R-T3, rung-aware leg admission.** Use the fewest legs that reach the rung, add no sub-tick legs, and treat 1000X as best effort.
- **Per-team caps** from a variance-inflation budget of 1.10.

The full rulebook is in §7. Worked examples are in §9. Promotion criteria are in §10.

---

## 2. Inputs, method and limits

| Input | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-206_scripts/tl2.jsonl` | 18,202 graded ticket-leg rows. 6,602 unique priced core-sport leg-sides at 80–99.5¢ (6,079 excluding NCAAB) | Sep 23 – Dec 26 | Dependence split, entity blocks, class × band calibration, fold stability |
| `CLA-079_scripts/obs.jsonl` | 134 all-core fills with a rung target of 100X, 250X, 500X or 1000X | Dec 3 – Dec 26 | Credit and tick share by rung |
| `CLA-361_scripts/tickets.jsonl` | 3,834 legs on targeted tickets | Nov 30 – Dec 26 | Sub-tick legs by rung |
| `CLA-088_scripts/legs_u.jsonl` | 869 unique graded Dabble legs with engine probability `pf` | 37 dates to Dec 26 | Dabble dependence |
| GB-145 tables (reference doc) | Dec 26 quotes | Dec 26 | Worked examples only (prices, no outcomes) |

**Method.**

- **Residual correlation.** With `r = a − y` and `v = a(1 − a)`, the pairwise correlation for a grouping is `Σ[(Σr)² − Σr²] / Σ[(Σ√v)² − Σv]`. Nested groupings are differenced: entity ⊂ team ⊂ game ⊂ date. Standard errors are clustered by date.
- **Calibration offset.** A common calibration offset on a date shows up in the cross-game term. It came out at 0.0001, so calibration drift is not driving the same-entity number.
- **Block expectations.** Expected double misses use the Poisson-binomial at the leg asks, which is exact for independent legs.
- **Chronological folds.** F1 is Sep 23 – Nov 30, F2 is Dec 1–13 and F3 is Dec 14–26. Thresholds were fixed by earlier reports and are applied here unchanged: 96¢ for `*PROT`, 98.5¢ cap and the 85–95¢ band. The fold tables are therefore a **stability** check, not a fresh walk-forward fit. No parameter in §3–§6 was tuned on the outcome.

**Limits.**

1. No ticket, RFQ or graded leg after Dec 26 is used (holdout). Every result here is a replay.
2. The ticket-leg table carries asks, not bids, so the mid is not available here. Earlier work showed the mid is the better leg probability (CLA-103, CLA-184, CLA-273), and the ask runs about 1 pp high at 90¢+.
3. Entity is parsed from the ticker. Player codes are reliable for NBA and NFL. Game-level ladders are grouped by series with `PROT` removed, so spread and total on one game are two entities.
4. The fill panel has 134 targeted fills across 11–13 dates per rung. The credit quantiles are descriptive.
5. **MLB:** there is no priced, settled combo leg on disk, so MLB rules are inherited, not measured. **NCAAF:** 47 unique legs on 4 dates, too few for its own rows.
6. The Dabble table uses the engine probability, not Dabble's own price.

---

## 3. Finding 2 restated: dependence is an entity property

### 3.1 Residual-correlation split (Kalshi, unique placed legs, ask 80–99.5¢)

| Sport | Days | Legs | Same entity | Same team, other player | Rest of game | Cross-game, same date |
|---|---|---|---|---|---|---|
| All, excluding NCAAB | 43 | 6,079 | **0.166 (0.022)** | 0.019 (0.010) | 0.005 (0.004) | 0.0001 (0.0017) |
| NBA | 35 | 4,352 | 0.166 (0.024) | 0.016 (0.010) | 0.000 (0.005) | −0.0002 (0.0028) |
| NHL | 23 | 1,084 | 0.174 (0.108) | **0.046 (0.015)** | 0.019 (0.018) | 0.0018 (0.0079) |
| NFL | 17 | 596 | 0.159 (0.073) | 0.020 (0.043) | 0.022 (0.012) | −0.0004 (0.010) |
| NCAAB (research only) | 15 | 523 | **0.821 (0.075)** | n/a | −0.071 (0.038) | −0.0081 (0.0020) |

Chronological folds, excluding NCAAB:

| Fold | Same entity | Different entity, same game |
|---|---|---|
| F1 | 0.232 (0.054) | 0.016 (0.015) |
| F2 | 0.028 (0.057) | −0.001 (0.005) |
| F3 | 0.186 (0.023) | 0.011 (0.006) |

F2 holds only 8 days and few stacks.

Reading:

- **Cross-game legs are independent.** This repeats CLA-087 and confirms the outcome half of Finding 1.
- **Different players in the same NBA game are effectively independent** (0.016 for teammates, 0.000 against the other side). The 92–96% same-game quote haircut in Finding 2 is therefore a **maker charge, not a hit-probability fact** for NBA cross-player legs. CLA-177 found that this charge also failed to replicate on short real tickets.
- **NHL teammates carry real dependence** (0.046). This matches CLA-340's same-unit pair result (0.21 within a power-play unit against 0.05 otherwise).
- **The same entity carries strong dependence** (0.17). In NCAAB it is 0.82, because those blocks are rungs of one total. That is mechanical nesting.

### 3.2 What that does to a ticket: double misses inside entity blocks

Placed tickets, one block per entity and date (the largest block kept), ask 80–99.5¢:

| Set | Blocks | Dates | Observed 2+ misses | Expected if independent | Observed / expected | Observed misses / expected |
|---|---|---|---|---|---|---|
| All entity blocks | 445 | 21 | **27** | 7.1 | 3.8 | 125 / 100.6 |
| Same-direction blocks (two floors, or two ceilings) | 362 | | **25** | 5.6 | 4.5 | |
| NBA | 399 | | 25 | 6.5 | 3.8 | |
| NFL | 39 | | 2 | 0.5 | | |
| NHL | 7 | | 0 | 0.1 | | |

With every distinct leg-set kept (614 blocks), by fold:

| Fold | Blocks | Observed 2+ misses | Expected | Observed misses / expected |
|---|---|---|---|---|
| F1 | 195 | 10 | 3.1 | 48 / 44.0 |
| F2 | 64 | 2 | 0.9 | 17 / 14.8 |
| F3 | 355 | 23 | 5.7 | 116 / 80.8 |

Mixed-direction blocks, such as a floor and a ceiling on one player, went 4 against 2.4. That is weak, and expected, because opposite tails are negatively linked.

There are two consequences, and both matter for Protected Picks:

- **The one-miss cushion is spent by one bad player night.** For a pair at 92¢ each:

  | Pair correlation | P(both miss) | Ratio to independent |
  |---|---|---|
  | 0 (independent) | 0.0064 | 1.0x |
  | 0.016 (NBA teammates) | 0.0076 | 1.2x |
  | 0.046 (NHL teammates) | 0.0098 | 1.5x |
  | 0.166 (same entity) | 0.0064 + 0.166·0.0736 = **0.0186** | **2.9x** |

- **Stacked legs also hit below their ask.** Stacked non-`*PROT` legs ran −0.6 / −1.7 / −1.0 pp against the ask in F1 / F2 / F3 (SE 2.0 / 3.9 / 2.0). Single-entity legs ran +0.6 / +0.6 / +0.1 pp (SE 0.8 / 1.0 / 1.0). Stacked `*PROT` legs on F3 ran −6.4 pp (n 299) against −4.1 pp unstacked (n 432). Each fold sits inside its SE, but the direction is the same in all three. This agrees with CLA-282 (stacked same-player legs −3.8 pp) and CLA-346 (same-player YES stacks under-hit).

This is the measured basis for the standing order "if the safer rung is capped, switch players". A tighter rung on the same player is not a new independent leg; it is the same risk again, at a worse price.

---

## 4. Finding 1 restated: credit per leg by rung

### 4.1 Real fills with a rung target (all core sports, Dec 3–26)

| Rung | Fills | Dates | Median legs | Median paid price | Credit `∏ask/P`, 25% / 50% / 75% | Paid multiple ÷ rung, median | Tick ($0.0001) as % of price | 92¢ leg: price move at median credit | Fills where a 92¢ leg is sub-tick |
|---|---|---|---|---|---|---|---|---|---|
| 100X | 28 | 11 | 39 | 0.0094 | 0.55 / 0.78 / 0.94 | 1.10 | 1.1% | 6.2% | 1 / 28 |
| 250X | 30 | 13 | 40 | 0.0043 | 0.44 / 0.60 / 0.84 | 0.95 | 2.4% | 4.8% | 4 / 30 |
| 500X | 37 | 12 | 40 | 0.0020 | 0.38 / 0.47 / 0.61 | 1.00 | 5.0% | 3.7% | 4 / 37 |
| 1000X | 39 | 11 | 38 | 0.0014 | 0.17 / 0.48 / 0.62 | **0.71** | **7.1%** | 3.8% | **20 / 39** |

Finding 1 was measured on a 1.3x base. There the legs are almost the whole price, so the credit is about 1. On our rungs the legs are only 47–78% of the price at the median; the rest is the maker's dollar floor (CLA-266: about $0.0015 entering Dec 27). The posted multiple needed to be paid `T` is `1/(1/T − f)` (CLA-361): **118x for 100X, 404x for 250X and 2,105x for 500X**. 1000X is above the cap at the median floor. Fills at 1000X happen only when a maker's floor is lower that day, and then at about 710x.

### 4.2 Sub-tick legs on placed tickets

A leg is sub-tick if removing it raises the posted product by less than half a tick: `∏ask · (1/a − 1) < 0.00005`.

| Rung | Legs | Sub-tick legs | Sub-tick: hit / ask | Other legs: hit / ask |
|---|---|---|---|---|
| 100X | 544 | 2 | 100 / 90.5 | 83.8 / 86.7 |
| 250X | 817 | 50 (6%) | 84.0 / 87.7 | 83.2 / 85.3 |
| 500X | 1,213 | 170 (14%) | 85.3 / 91.0 | 84.1 / 85.9 |
| 1000X | 1,260 | **511 (41%)** | 87.5 / 89.3 | 78.2 / 82.3 |

These flags are per leg against the full ticket. They are not jointly removable, because removing one changes the next. The trim-to-rung rule (CLA-206/267, with an 8% margin) is the joint version. The point for leg selection: at 500X and 1000X, a large share of each ticket's legs was buying a fraction of a tick while costing a full 8–15% of survival.

---

## 5. Hit rate, calibration and Brier by class and band

Unique placed legs in NBA, NFL, NHL and NCAAF, Sep 23 – Dec 26. Unprotected YES props are historical only; they are now barred.

| Class | Band | n | Days | Ask | Hit | Gap, pp (date SE) | Brier at ask |
|---|---|---|---|---|---|---|---|
| NO ceiling (player NO) | 80–85¢ | 492 | 28 | 82.2 | 81.5 | −0.7 (2.3) | 0.1502 |
| NO ceiling | 85–90¢ | 1,062 | 26 | 87.2 | 88.3 | +1.1 (0.9) | 0.1028 |
| NO ceiling | 90–95¢ | 1,280 | 24 | 92.1 | 92.6 | +0.5 (0.8) | 0.0687 |
| NO ceiling | 95–98¢ | 298 | 18 | 96.0 | 95.0 | −1.0 (0.8) | 0.0483 |
| NO ceiling | 98¢+ | 77 | 5 | 98.5 | 100 | +1.5 | 0.0003 |
| `*PROT` YES floor | 80–85¢ | 154 | 7 | 82.3 | 74.0 | **−8.3 (4.4)** | 0.1985 |
| `*PROT` YES floor | 85–90¢ | 206 | 7 | 87.0 | 83.5 | **−3.5 (1.6)** | 0.1384 |
| `*PROT` YES floor | 90–95¢ | 263 | 6 | 92.0 | 85.2 | **−6.8 (1.4)** | 0.1314 |
| `*PROT` YES floor | 95–98¢ | 71 | 5 | 95.9 | 95.8 | −0.1 (2.1) | 0.0398 |
| `*PROT` YES floor | 98¢+ | 47 | 4 | 98.4 | 100 | +1.6 | 0.0003 |
| Team-level (tail totals, spreads, moneylines) | 80–85¢ | 284 | 20 | 82.0 | 80.3 | −1.7 (3.1) | 0.1589 |
| Team-level | 85–90¢ | 227 | 18 | 87.3 | 88.5 | +1.3 (1.8) | 0.1010 |
| Team-level | 90–95¢ | 186 | 18 | 92.0 | 92.5 | +0.5 (1.7) | 0.0699 |
| Team-level | 95–98¢ | 26 | 11 | 95.8 | 100 | +4.2 | 0.0019 |
| Unprotected YES prop (barred) | 98¢+ | 22 | 4 | 98.4 | 90.9 | −7.5 (2.7) | 0.0894 |

Earlier reports add three facts:

- 98.5¢+ legs on the wider quoted panel hit 97.6% against the 99.2–99.8% they need (CLA-206).
- The realised efficiency of 95–98¢ and 98¢+ legs is 0.77 and 0.31 (CLA-361).
- Filler at 95¢+ loses at the ask (CLA-357).

That is why the 85–95¢ band is the default booster band, and 95¢+ legs are core legs rather than filler.

**Fold stability of the compliant-leg flag.** Compliant means:

- not NCAAB;
- not an unprotected YES prop;
- ask from 85¢ to 98.5¢;
- and, for `*PROT` YES, ask at 96¢ or more.

| Fold | Compliant n | Ask | Hit | Gap | Brier | Non-compliant n | Ask | Hit | Gap | Brier |
|---|---|---|---|---|---|---|---|---|---|---|
| F1 Sep 23 – Nov 30 | 988 | 90.8 | 91.3 | +0.5 | 0.0781 | 1,123 | 87.0 | 87.3 | +0.3 | 0.1074 |
| F2 Dec 1–13 | 734 | 89.9 | 91.3 | +1.4 | 0.0797 | 826 | 88.0 | 85.6 | −2.4 | 0.1209 |
| F3 Dec 14–26 | 1,470 | 91.0 | 91.6 | +0.6 | 0.0761 | 1,461 | 87.5 | 84.3 | −3.3 | 0.1313 |

Compliant legs beat their ask in every fold. Non-compliant legs worsened as the `*PROT` volume under 96¢ and the NCAAB volume grew.

---

## 6. Dabble 16-leg slips

Dabble pays fixed leg decimals and has no RFQ, so only the dependence findings transfer. The table has 869 unique graded legs on 37 dates; the hit rate was 65.9% against a mean engine probability of 67.5%.

| Pair type | All | NBA | NHL |
|---|---|---|---|
| Same player (different stat or line) | **0.384 (0.058)** | 0.371 (0.096) | 0.437 (0.220) |
| Same team, other player | 0.060 (0.039) | 0.069 (0.043) | 0.019 (0.084) |
| Opponents, same game | 0.009 (0.012) | −0.037 (0.016) | **0.144 (0.039)** |
| Cross-game, same date | 0.044 (0.022) | 0.048 (0.020) | 0.053 (0.064) |

The cross-game value is a shared model error on a date (CLA-206 §2.7), not true game dependence. The other values should be read against it. Only "same player" is far above it. NHL opponents (0.144) is the only other cell clearly above the 0.044–0.053 date level. It fits low-event game scripts that sink or lift both teams' skaters together.

At the engine's 67.5% average, an all-16 slip has about `0.659^16 ≈ 0.13%` survival at the realised rate. Leg accuracy, not structure, sets the ceiling. Structure can only avoid making it worse.

---

## 7. The rulebook

Notation:

- `a` is the leg ask and `mid` is the leg mid; the leg probability is `p = min(model, mid)` (CLA-184).
- `T` is Blaine's rung.
- `A` is the posted product of asks and `P` is the ticket's own quoted price.
- `c = A/P` is the credit share.
- Entity `e` is one player (every stat and rung), or one game-market ladder (a series with `PROT` removed, on one game).

Rules marked **HARD** are already standing orders or earlier promoted gates. Rules marked **SHADOW** are proposals that log a verdict and block nothing until Blaine approves.

### 7.1 Inclusion thresholds (per leg)

| ID | Rule | Status | Evidence |
|---|---|---|---|
| I-1 | Sports: NBA, NFL, NHL, NCAAF, MLB on Kalshi. **No NCAAB on live tickets.** No soccer, tennis or UFC. | HARD | Standing order. NCAAB totals −7.2 pp (CLA-177); NCAAB same-entity correlation 0.82 |
| I-2 | Every YES player prop is a `*PROT` market, and Protected Picks is on for every Kalshi ticket. | HARD | Standing order |
| I-3 | `*PROT` YES requires `a ≥ 0.96` (core anchor). | Standing research rule (CLA-171–302 series, CLA-296); confirmed here. Check that the pre-bet audit enforces it | −3.5 to −8.3 pp under 96¢ (623 legs); −0.1 pp at 95–98¢ |
| I-4 | Default booster band `0.85 ≤ a ≤ 0.95` for NO ceilings and team-level tails. | SHADOW (CLA-357) | Calibrated (+0.5 to +1.3 pp); efficiency about 0.95 |
| I-5 | Legs at `0.95 < a ≤ 0.985` are **core** legs only (anchors, `*PROT` floors), never filler added to raise the multiple. | SHADOW | Efficiency 0.77; 95c+ filler loses (CLA-357) |
| I-6 | No surplus leg at `a > 0.985`. A core leg above 98.5¢ needs a re-quote showing the best maker still quotes (Finding 3). | HARD for surplus (CLA-206); warning for core | 97.6% hit against 99.2%+ needed |
| I-7 | Quote width `ask − bid ≤ 0.05`. | Research rule (CLA-125) | Quote-width trap |
| I-8 | Leg probability `p` is the mid (or `min(model, mid)`), never the ask and never a model above the mid. | SHADOW (consistent with every price-anchor brief) | CLA-103/184/273 |

### 7.2 Vetoes

| ID | Veto | Status |
|---|---|---|
| V-1 | `*PROT` YES under 96¢ → replace with a 96¢+ `*PROT` floor, or a NO ceiling, **on a different player**. | HARD |
| V-2 | Player NO ceiling "traps": no NO ceiling on a player whose role or usage is in flux (returning from injury, new starter). Role-locked ceilings only. | HARD (standing order) |
| V-3 | **Never move to a tighter rung on the same player when the safer rung is at its cap; switch player.** This is enforced by E-1 below. | HARD (standing order) |
| V-4 | NHL tail totals: veto when the starting goalie is unconfirmed or a backup starts, or when xG and the referee filter fail (existing booster filters). | HARD (existing filters) |
| V-5 | **Sub-tick leg** at 250X+: veto an added leg if `A·(1/a − 1) < 0.00005` on the current quote, unless it is a core anchor. | SHADOW (new here, from §4) |
| V-6 | Price added after the final injury check: if a leg's mid moved 3¢ or more against us since the injury check, drop it (Kalshi lags ESPN by 10–20 minutes, CLA-114). | SHADOW |

### 7.3 Independence requirements

These are derived from a **variance-inflation budget**. For `k` legs sharing pairwise correlation ρ, the variance of the miss count inflates by `VIF = 1 + (k − 1)·ρ`. Budget: VIF ≤ 1.10 for any group, which gives `k_max = 1 + floor(0.10/ρ)`.

| ID | Group | Measured ρ | `k_max` | Rule | Status |
|---|---|---|---|---|---|
| E-1 | Same entity | 0.166 | **1** | **One leg per entity per ticket.** No second stat or rung on the same player, and no two rungs of one game-market ladder. | **SHADOW, top priority** (§3.2: 27 against 7.1 double misses) |
| E-2 | NHL teammates | 0.046 | **3** | At most 3 legs per NHL team per game. | SHADOW |
| E-3 | NBA teammates | 0.016 | 7 | At most 7 legs per NBA team per game. | SHADOW |
| E-4 | NFL teammates | 0.020 (SE 0.043) | 6 | At most 6 legs per NFL team per game. | SHADOW |
| E-5 | Other side and game markets | about 0 to 0.02 | n/a | No hit-side cap. The price-side legs-per-game term (CLA-177 R6) stays a shadow column. | Telemetry |
| E-6 | Cross-game | 0.000 | n/a | Unrestricted on outcome grounds. Independent cross-game boosters are the preferred way to add multiple (Finding 1). | Confirmed |

E-1 also replaces the fixed 92–96% "same-game haircut" from Finding 2 as the structural rule. The haircut is a maker behaviour to measure on the day (CLA-206 R4′ re-quote ratio). The entity rule is a property of the legs.

### 7.4 Rung-aware multiplier-efficiency rules (Kalshi)

| ID | Rule | Status |
|---|---|---|
| R-T1 | **Fewest legs that reach the rung.** Build to `need_posted(T) = 1/(1/T − f_t)`, where `f_t` is the day's walk-forward floor (CLA-361), then trim to the rung with an 8% margin (CLA-267). Never add a leg after the quote meets `T`. | SHADOW |
| R-T2 | **Credit-weighted admission.** An added leg buys `Δln(mult) ≈ c·(1 − a)` and costs `−ln(p)` of survival. Rank candidates by `−ln(p) / (c·(1 − a))`, lowest first. This is lowest at 85–95¢ in cross-game, single-entity slots. | SHADOW |
| R-T3 | **1000X is best effort.** Expect about 0.71 of the rung at the median (about 710x). Stop adding legs when two successive re-quotes have not moved `P` by one tick, and report the realised multiple. Do not stack 95¢+ legs to chase the last tick. | SHADOW |
| R-T4 | Read every quote and take the best (Finding 4). The second-best quote paid 16% less (median). Maker identity is not a rule. | HARD (CLA-177) |
| R-T5 | The ticket's own quote gives `c` and `f_t = P − A` before acceptance. Log both. | SHADOW |

### 7.5 Exposure caps (across a wave)

| ID | Cap | Status | Evidence |
|---|---|---|---|
| X-1 | Any single leg on at most 50% of a wave's tickets (rotating deal, CLA-305). | SHADOW | Legs carried by 2+ tickets hit −2.2 pp against +0.7 pp single-use (CLA-361, SE 1.7) |
| X-2 | Any single **entity** on at most 3 tickets per wave. When an entity is at its cap, switch to a different player; never a tighter rung. | SHADOW | E-1 plus X-1 |
| X-3 | Per-game dollar-at-risk ledger: log the summed stake of tickets touching each game. Warn when one game is on more than 60% of the wave's stake. | Telemetry | CLA-340 ledger |
| X-4 | Distinct `--label` per wave; check existing tickets before placing, to avoid duplicates. | HARD (runbook) | |

### 7.6 Per-rung summary

Leg counts assume an average ask of 90¢ (−ln 0.9 = 0.1054 per leg) and the median floor `f` = $0.001525.

| Rung | Posted target | Approx. legs at 90¢ | Expected misses `Σ(1 − a)` | Credit `c` at the median | Booster band | Special rules |
|---|---|---|---|---|---|---|
| 100X | 118x | 45 | 4.5 | 0.78 | 85–95¢ | E-1 to E-4; I-5 (no 95c+ filler) |
| 250X | 404x | 57 | 5.7 | 0.60 | 85–95¢ | Plus V-5 (sub-tick) |
| 500X | 2,105x | 73 | 7.3 | 0.47 | 85–93¢ (leave the 93–95¢ legs for 100X/250X) | V-5 binds on about 14% of legs |
| 1000X | not reachable at the median floor | stop at the R-T3 tick stall | 7+ | 0.48 | 85–92¢ | R-T3; expect about 710x |

### 7.7 Dabble 16-leg rules

| ID | Rule | Status |
|---|---|---|
| D-1 | Exactly 16 legs. Blaine places Dabble slips himself. | HARD |
| D-2 | **One leg per player** (same-player correlation 0.384). | HARD (existing guard); confirmed |
| D-3 | At most 2 legs per game. For NHL, **at most 2 legs per game in total, counting both teams** (NHL opponents 0.144). | SHADOW |
| D-4 | NHL slates: finalise after the goalie and injury reports (about 2:30 PM PT). | HARD |
| D-5 | Use the leg probability `min(engine, de-vigged book)`. The engine runs 1.6 pp high. Prefer the 16 highest true-probability legs that satisfy D-2 and D-3. | SHADOW |
| D-6 | Same core sports. NCAAB is allowed on Dabble for research only if Blaine permits it; the Kalshi exclusion does not automatically extend to Dabble. | Needs Blaine |

### 7.8 Pre-bet and post-mortem audit fields

Pre-bet, per ticket:

- `n_entity_dupes` (must be 0 under E-1);
- `max_legs_per_team` by sport;
- `prot_under_96` (must be 0);
- `surplus_985`;
- `n_subtick` (V-5);
- `credit_c`, `f_t`, `need_posted`, `paid_over_rung`;
- the `VIF` of the largest group.

Post-mortem, per settled ticket:

- misses by entity block: `block_double_miss` (0/1 per block);
- `misses_in_single_entity_legs` against `misses_in_stacked_legs`;
- realised against expected misses at the mid;
- whether the ticket died on a second miss inside one entity. This is the event E-1 prevents.

---

## 8. Prototype (specification; not executed in this runner)

```python
# cla362_leg_rules.py  (spec; standard library only; not executed: python3 refused in this runner)
import math
from collections import Counter, defaultdict

TICK = 0.0001
RHO = {"entity": 0.166, "team_nhl": 0.046, "team_nba": 0.016, "team_nfl": 0.020,
       "team_ncaaf": 0.020, "team_mlb": 0.020}      # MLB/NCAAF inherited (no data)
VIF_BUDGET = 1.10
KMAX = {k: 1 + math.floor((VIF_BUDGET - 1) / r) for k, r in RHO.items()}  # entity 1, nhl 3, nba 7, nfl 6

def entity(ticker: str) -> str:
    p = ticker.split("-")
    game = p[1] if len(p) > 1 else ""
    return game + ":" + (p[2] if len(p) >= 4 else p[0].replace("PROT", ""))

def team(ticker: str) -> str:
    p = ticker.split("-")
    return (p[1] + ":" + p[2][:3]) if len(p) >= 4 else (p[1] + ":GAME")

def leg_flags(leg, sport, is_core):
    a, cls = leg["ask"], leg["cls"]          # cls in PROT_YES, NO_CEIL, TEAM
    f = []
    if sport == "ncaab":                      f.append("I1_NCAAB")
    if cls == "YES_PROP":                     f.append("I2_UNPROTECTED_YES")
    if cls == "PROT_YES" and a < 0.96:        f.append("V1_PROT_UNDER_96")
    if leg.get("ask") - leg.get("bid", 0) > 0.05: f.append("I7_WIDE")
    if a > 0.985 and not is_core:             f.append("I6_SURPLUS_985")
    if 0.95 < a <= 0.985 and not is_core:     f.append("I5_95PLUS_FILLER")
    if a < 0.85:                              f.append("BAND_LOW")
    return f

def ticket_audit(legs, quote_P, rung_T, f_t):
    A = math.prod(l["ask"] for l in legs)
    c = A / quote_P if quote_P else None
    ent = Counter(entity(l["ticker"]) for l in legs)
    tm = Counter(team(l["ticker"]) for l in legs)
    dupes = {e: n for e, n in ent.items() if n > 1}
    team_over = {}
    for t, n in tm.items():
        if t.endswith(":GAME"):
            continue
        sport = next(l["sport"] for l in legs if team(l["ticker"]) == t)
        if n > KMAX.get("team_" + sport, 99):
            team_over[t] = n
    subtick = [l["ticker"] for l in legs if not l.get("core") and A * (1 / l["ask"] - 1) < TICK / 2]
    need = (1 / (1 / rung_T - f_t)) if (1 / rung_T) > f_t else None
    leg_rows = [{"ticker": l["ticker"], "flags": leg_flags(l, l["sport"], l.get("core", False)),
                 "rank_cost": (-math.log(l["p"]) / (c * (1 - l["ask"]))) if c and l["ask"] < 1 else None}
                for l in legs]
    hard_fail = bool(dupes) or any(("V1_PROT_UNDER_96" in r["flags"] or "I1_NCAAB" in r["flags"]
                                    or "I2_UNPROTECTED_YES" in r["flags"]) for r in leg_rows)
    return {
        "n_legs": len(legs), "posted_A": A, "quote_P": quote_P, "credit_c": c, "f_t": f_t,
        "need_posted": need, "rung_reachable": need is not None,
        "paid_over_rung": (1 / quote_P) / rung_T if quote_P else None,
        "n_entity_dupes": sum(n - 1 for n in dupes.values()), "entity_dupes": dupes,
        "team_over_cap": team_over, "n_subtick": len(subtick), "subtick": subtick,
        "vif_max": max([1 + (n - 1) * RHO["entity"] for n in ent.values()] + [1.0]),
        "legs": leg_rows,
        "verdict": "BLOCK_SHADOW" if hard_fail else ("WARN" if team_over or subtick else "PASS"),
    }

def pick_replacement(capped_leg, pool, ticket_entities):
    """V-3/E-1: when the safer rung is capped, switch player: never a tighter rung on the same entity."""
    e0 = entity(capped_leg["ticker"])
    cands = [l for l in pool if entity(l["ticker"]) != e0 and entity(l["ticker"]) not in ticket_entities
             and not leg_flags(l, l["sport"], False)]
    return min(cands, key=lambda l: -math.log(l["p"]) / max(1e-9, 1 - l["ask"]), default=None)

def dabble_check(slip):
    assert len(slip) == 16, "Dabble slips are exactly 16 legs"
    by_player = Counter(l["player"] for l in slip)
    by_game = Counter(l["event"] for l in slip)
    nhl_games = Counter(l["event"] for l in slip if l["league"] == "nhl")
    return {"player_dupes": {k: v for k, v in by_player.items() if v > 1},
            "game_over_2": {k: v for k, v in by_game.items() if v > 2},
            "nhl_game_over_2": {k: v for k, v in nhl_games.items() if v > 2}}
```

### 8.1 Shadow output schema (one JSON line per ticket, `cla362_leg_rules_shadow.jsonl`)

| Field | Type | Meaning |
|---|---|---|
| `ts_pt` | string | Build time (PT) |
| `slate_date`, `label`, `rung_T` | string, string, number | Wave identity |
| `n_legs`, `posted_A`, `quote_P`, `credit_c`, `f_t`, `need_posted`, `rung_reachable`, `paid_over_rung` | numbers or bool | Rung arithmetic (§4) |
| `n_entity_dupes`, `entity_dupes` | int, object | E-1 |
| `team_over_cap` | object | E-2 to E-4 |
| `vif_max` | number | Largest group VIF |
| `n_subtick`, `subtick` | int, list | V-5 |
| `prot_under_96`, `surplus_985`, `filler_95plus`, `ncaab_legs` | ints | Inclusion breaches |
| `legs[]` | list of `{ticker, side, ask, bid, mid, p, cls, sport, entity, team, core, flags, rank_cost}` | Per-leg row |
| `verdict` | `PASS` / `WARN` / `BLOCK_SHADOW` | Shadow verdict; never blocks live |
| `post.block_double_miss`, `post.misses_single`, `post.misses_stacked`, `post.died_on_entity_second_miss` | Filled after settlement | Post-mortem (§7.8) |

---

## 9. Worked examples

Prices are from the GB-145 Dec 26 tables in the reference document. No outcomes are used.

### 9.1 Admitting legs to a 100X Protected ticket

| Candidate (Dec 26) | Ask | Class | Verdict | Rule |
|---|---|---|---|---|
| DETCHI Norman Powell 10+ pts `*PROT` YES | 94¢ | `*PROT` floor | **Veto** | V-1 (under 96¢). Replace with a 96¢+ floor on another player |
| PROT YES D. Robinson 1+ 3PM | 93¢ | `*PROT` floor | Veto | V-1 |
| PROT YES Giddey 4+ ast | 93¢ | `*PROT` floor | Veto | V-1 |
| PROT YES Hockenson 2+ rec (NFL) | 95¢ | `*PROT` floor | Veto | V-1 (95 < 96) |
| PROT YES Claxton 2+ reb | 98¢ | `*PROT` floor | **Admit as core** | I-3 met; under 98.5¢ |
| NHL PIT@CAR NO Over 9.5 | 94¢ | Team tail | Admit | I-4 band; cross-game; V-4 goalie check |
| NHL CBJ@WSH / VGK@SJ NO Over 9.5 | 92¢ each | Team tail | Admit both | Different games (E-6) |
| NHL NYI@BOS NO Over 9.5 | 85¢ | Team tail | Admit (band floor) | Highest cost per unit of credit; first to trim |
| NHL UTA@LA NO Over 9.5 **and** UTA@LA YES Over 2.5 | 92¢ / 98¢ | Same game-market ladder | **Keep one** (NO 9.5) | E-1: one entity. The YES 2.5 at 98¢ is also I-5 filler |
| NHL TB@FLA NO Over 9.5 | 97¢ | Team tail | Reject as filler | I-5 (95¢+ filler) |
| NFL MIN NO wins by 23.5+ | 90¢ | Team tail | Admit | I-4 |
| NBA NO Naji Marshall 20+ pts | 98¢ | NO ceiling | Core only | I-5. Only if role-locked (V-2) |
| NBA NO Max Christie 5+ 3PM | 98¢ | NO ceiling | Core only | I-5 |
| NBA NOP NO wins by 11.5+ | 100¢ | Team tail | **Reject** | I-6 (surplus at 98.5¢+; it drove off the best maker in GB-145) |

**Survival arithmetic for the NHL block.** Five NHL tails are admitted: PIT@CAR 94¢, CBJ@WSH 92¢, VGK@SJ 92¢, UTA@LA 92¢ and NYI@BOS 85¢. They come from five different games, so they are five independent legs.
- Their product is `0.94·0.92·0.92·0.92·0.85 ≈ 0.622`, about 1.61x of posted multiple.
- At `c = 0.78` they lower the quoted price by about `0.78 · Σ(1 − a) = 0.78 · 0.45 ≈ 0.35` in log terms.
- Their expected misses at the ask total 0.45.

### 9.2 Same-entity stack: switch player

A candidate ticket holds DETCHI Tre Jones NO 20+ pts (96¢). The builder then proposes Tre Jones NO 4+ 3PM (93¢) to add multiple.

- **E-1 blocks it.** It is the same entity, a same-direction block, and the measured double-miss ratio for such blocks is 4.5x.
- **Replacement:** a NO ceiling on a **different** player, from a **different game** where possible, in the 85–95¢ band, with at least 96¢ if it is a `*PROT` floor. Cross-game gives E-6 independence.
- **Exposure:** if Tre Jones is already on 3 tickets in the wave, X-2 also blocks him from this ticket.

**Pair arithmetic at 92¢ each.** With independent legs, P(both miss) = 0.0064. For a same-entity pair it is 0.0186. On a Protected ticket that already expects one miss elsewhere, the same-entity pair roughly triples the chance that this pair alone ends the ticket.

### 9.3 1000X tick stall

The current ticket has `A = 0.0005` and own quote `P = 0.0012`, so `f_t = 0.0007` and `c = 0.42`. The candidate is a 92¢ NO ceiling from a new game.

- Modelled new price: `0.0005·0.92 + 0.0007 = 0.00116`. `ΔP = 0.00004`, which is under half a tick (0.00005). The price either stays at 0.0012 (833x) or prints 0.0011 (909x).
- Expected price gain is about `0.00004/0.0012 = 3.3%`, against an 8% survival cost at the ask.
- On expected value per dollar at fair prices the leg multiplies EV by about `0.92 × 1.033 ≈ 0.95`.
- **Verdict:** V-5 sub-tick and R-T3 tick stall. Stop adding legs and report the realised multiple (833x). Do not swap in a 97¢ leg to "buy one more tick": that is I-5 filler at an efficiency of 0.77.

### 9.4 100X marginal leg

The ticket has `A = 0.0085` and `P = 0.0100`, so `c = 0.85`. Adding a 90¢ cross-game NO ceiling gives `P' = 0.00765 + 0.0015 = 0.00915`. That is a +9.3% multiple for −10% survival, so EV moves by `0.90 × 1.093 ≈ 0.984`.

Under the maker floor **every** extra fair leg is slightly negative EV, and the cost grows as `c` falls. R-T1 therefore says: reach the rung Blaine asked for with the fewest compliant legs, and stop.

### 9.5 Dabble 16 on an NBA + NHL night

1. Take the 16 legs with the highest `min(engine, de-vigged book)` probability.
2. Apply D-2: drop the second leg on any player and replace it with the next best **other** player.
3. Apply D-3: at most 2 legs per game, and on NHL at most 2 per game across both teams. If, for example, two COL skater unders and one VGK skater under come from COL@VGK, drop the lowest-probability one and replace it from a different game.
4. Apply D-4: hold NHL legs until the 2:30 PM PT goalie report, then finalise at exactly 16.

---

## 10. Promotion criteria and testing ledger

The runbook requires each change to be paper-tested on single contracts first, counted in the multiple-testing ledger, and to reach a forward t-stat of at least 3.0 on an untouched holdout. Blaine must see it and approve it.

| Rule | Forward test (on graded slates from Dec 27 onward, once Blaine unseals them) | Pass bar |
|---|---|---|
| E-1 (one leg per entity) | Shadow-log every candidate same-entity pair the builder proposes, and grade it. Compare double misses inside those pairs with the independent expectation at the **mid**. | `(O − E)/√E ≥ 3.0` and `O/E ≥ 2`, over at least 8 forward dates. The in-sample value is z ≈ 7.5 (27 against 7.1), but that is not forward evidence |
| E-2 (NHL team cap of 3) | Forward residual correlation of NHL teammates. | ρ ≥ 0.03 with t ≥ 3 on at least 10 NHL dates |
| V-5 / R-T3 (tick rules) | On every 500X and 1000X request, log `P` before and after each leg the builder adds (the re-quote is order-authorised only). | Share of sub-tick additions where the price did not move by a tick ≥ 60%, on at least 30 additions |
| X-1 / X-2 (exposure) | Reused against single-use leg gap at the mid. | Gap ≤ −2 pp with t ≥ 3 |
| D-3 (NHL Dabble game cap) | Forward NHL opponents residual correlation on Dabble legs. | ρ ≥ 0.08 with t ≥ 3 |
| I-3 / V-1 (`*PROT` 96¢) | Already HARD; keep monitoring. | Revert only if `*PROT` 90–95¢ legs reach within 1 pp of the mid over 10+ dates |

**Ledger for this brief.** The tested families were P1 to P8 in the scripts README:

- P1: 4 pair types × 5 sport splits, plus 3 folds;
- P2 and P3: 4 rungs each;
- P4: 20 class × band cells;
- P5: 3 folds × 2 groups;
- P6: 3 variants;
- P7: 10 cells;
- P8: 12 cells.

That is about 95 cells in total. The headline (P6, z ≈ 7.5) survives a Bonferroni correction over 95 cells (it needs z ≈ 3.5). E-2 (t ≈ 3.1) and D-3 (t ≈ 2.8 above the date level) do not survive it, so they stay leads. Nothing is promoted.

---

## 11. What this brief does not change, and open items

- **Not changed:**
  - Protected Picks stays on for every Kalshi ticket.
  - `*PROT` stays mandatory on every YES player prop.
  - Dabble slips stay at exactly 16 legs.
  - No NCAAB on live Kalshi tickets.
  - Live cash-out stays off.
  - Stakes stay in dollars, as Blaine requests.
- **Not a hit-rate model.** The Findings are pricing facts. The only hit-side content here is structural: entity dependence and band calibration. No feature here makes a single leg more likely to hit.
- **Open: mixed-direction pairs.** A floor plus a ceiling on one player went 4 against 2.4 (weak). E-1 blocks them for simplicity. Blaine could allow them as a shadow exception.
- **Open: MLB.** There is no combo history. E-1 applies to MLB entities by construction. Team caps use the NFL value until data exist.
- **Open: Dabble NCAAB.** It needs one line from Blaine (D-6).
- **Engine work.** The rules need only the pool fields that already exist (ticker, side, ask, bid, mid) and the ticket's own RFQ quote. No model change is required.
