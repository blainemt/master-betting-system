# CLA-494 — Follow-through on CLA-451 (booster-leg counts): same-game booster pairs by orientation

Claude Architect, Worker 2. Written December 28, 2026, shortly after midnight PT. Research, spec and prototype only. No bets, RFQs, production edits, daemon actions, commits or pushes. No SQLite database was opened. No result for a game dated December 27, 2026 or later was read: placed tickets stop at slate Dec 26, and every game table is filtered to `d < 2026-12-27`.

Personas: **Devon** built the orientation vector, the universe test and the prototype. **Maya** red-teamed each one (section 10). **Sora** asked why one geometric quantity should not explain all of CLA-451's pair table. That question drives this report.

Scope: the six core sports. Placed boosters exist for NBA, NHL, NFL and NCAAF. The universe test uses NBA, NFL and NHL, plus NCAAB as research only because NCAAB is retired from live tickets. MLB placed no boosters, and its readable extracts have no game-line closes, so it is not tested here. Dabble slips hold no game-line boosters (CLA-451), so nothing here changes the 16-leg Dabble build.

---

## 0. Summary

**What CLA-451 left open.**
- Same-game booster pairs missed together 2.2 times as often as independence predicts (z 1.96). That was the reason for the GC1 rule, "at most one booster per game".
- Alt-spread NO under 90c was the one weak core-5 family. That was the reason for the W1 rule, "swap it".
- Both rules were shadow-only, with weak evidence.

**Findings, most important first:**

1. **The direction of a pair explains all of its dependence.** Write each booster as the direction in team-score space in which it misses. Spread NO on team T misses when T wins big, so its direction is (+T, −other). The cosine between two legs' directions then sorts every placed pair:

   | Class (cos) | Placed pairs | Both missed | Expected if independent |
   |---|---:|---:|---:|
   | Positive (+0.71) and nested (+1) | 175 | **23** | 4.3 |
   | Neutral (0) | 302 | 10 | 8.1 |
   | Hedge (−0.71, −1) | 131 | **0** | 2.8 |

   The positive class held out of sample: 17 against 3.0 before December and 6 against 1.3 in December. Clustered by game, the excess is +18.7 double misses (SE 6.2, z 3.0, 60 games). CLA-451's worst pattern, spread NO plus the underdog's team total YES, is one case of the positive class.

2. **It is structural, not a sample artefact.** On closing lines and final scores, with thresholds set in a training window and counts taken in a later test window:
   - Positive pairs miss together 3.3–4.0 times as often as independence at an 85% rung, and 4.8–5.8 times at a 90% rung. NFL alone: 1,799 against 454 in 3,263 games.
   - Neutral pairs come out at 0.8–1.2x.
   - Hedge pairs essentially never both miss: 10 against 1,435 expected across four sports and both rungs.

   A lift table taken only from that universe, and never fitted on our tickets, beats independence on the 608 placed pairs. Brier falls from 0.0516 to 0.0486 and log loss from 0.216 to 0.181.

3. **This reverses CLA-451's ticket advice for the tickets we actually place.** For one pair, with the rest of the ticket independent:
   - On an all-or-nothing ticket, a positive pair *raises* P(clean). Two 85c legs gain +8.1% relative; a hedge pair costs −3.1%.
   - On a one-miss ticket (Protected Picks, `1MISS`), a positive pair hurts only when the rest of the ticket has fewer than one expected miss.
   - Our tickets carry a median 3.9 expected misses after the P96 and NCAAB cuts. Only 34 of 413 are under 1.
   - So GC1 cuts legs that were *helping* on every ticket we placed. It is right only for short one-miss tickets.

4. **The combo price did not charge for orientation.** The combo markup (ln price − Σ ln ask), after controlling for leg count, moved −0.028 per positive pair (SE 0.047, 186 tickets). A fair price for an 85c positive pair would be about +0.078. If makers really ignore orientation, a positive pair is free probability on an all-or-nothing ticket. But on our placed tickets the positive-pair legs missed more often than their asks (70 against 52.4), so no realised gain showed up. This is a hypothesis to test, not an edge.

5. **W1 weakens.** Core-5 spread NO under 90c is −2.7 pp outside positive pairs (SE 3.3, 107 games), against −8.9 pp inside them (SE 6.2, 36 games). Most of W1's deficit is the same few blowout games that killed both legs of a pair. W1 stays shadow, and its promotion test now has to exclude pair-driven games (section 9).

6. **Ticket replay** (413 priced tickets, after P96 and no NCAAB boosters):
   - GC2, CLA-451's game cap applied only to positive and nested pairs, drops 180 legs on 51 tickets, against 560 legs on 113 tickets for GC1.
   - GC2 rescues 1 ticket to ≤1 miss and passes up 9 that already had ≤1 miss. GC1 rescues 11 and passes up 17.
   - Every rule tracks its predicted counts. The gains are mechanical leg removal, not better calibration.
   - None of these rules is a ticket-level fix on tickets this long. The pair effect matters only on short tickets.

7. **Status unchanged:** 0 of the 2,284 rows in `data/real_kalshi_combos.jsonl` are in the `1MISS` collection. Which pair rule is right depends on that, and it is still Blaine's call.

**Nothing here is promotable.** One finding is a structural probability fact: positive pairs miss together 3–6 times as often as independence. It passes every statistical bar, but a rule built on it has no forward ticket test yet. The deliverable is the **PD1 pair-direction audit feature**: shadow-only, with the sign set by ticket structure (section 9), plus a corrected GC rule and a narrowed W1 test.

---

## 1. Data and method

| Source | Content | Rows |
|---|---|---:|
| `CLA-206_scripts/tl2.jsonl` | Placed real ticket-legs, graded, Sep 23 – Dec 26 | 18,202 / 561 tickets (413 fully priced) |
| `CLA-085_scripts/nba_feat.jsonl` | NBA 2026-27: closing spread and total, final score | 344 games, to Dec 25 |
| `CLA-086_scripts/nfl_feat.jsonl` | NFL 1999–2026: closing spread and total, final score | 7,473 games, to Dec 25, 2026 |
| `CLA-061_scripts/feat.jsonl` | NCAAB 2026-27 (research only) | 2,233 games, to Dec 23 |
| `CLA-084_scripts/feat.jsonl` | NHL Oct 2023 – Dec 2026, exact scores, league-mean total (no closing lines) | 4,535 games |
| `data/real_kalshi_combos.jsonl` | grep for `1MISS` and `collection` only | 2,284 |

- **Booster** = `cls == "TAIL"` (game total, team total or spread, not `*PROT`), as in CLA-451. Leg probability = ask at placement, which earlier briefs found calibrated (CLA-103, 184, 274).
- **Miss-direction vector.** Each booster is written as (own-team, other-team) score components of the direction in which it misses:

  | Booster | Vector |
  |---|---|
  | Spread NO on T | (+1, −1) |
  | Spread YES on T | (−1, +1) |
  | Team total NO on T | (+1, 0) |
  | Team total YES on T | (−1, 0) |
  | Game total NO | (+1, +1) |
  | Game total YES | (−1, −1) |

  The cosine of two legs in the same game gives five classes: nested (+1), positive (+0.71), neutral (0), hedge (−0.71) and opposite (−1). If team-score residuals had equal variance and no correlation, the cosine would equal the correlation of the two latent residuals. It is a sign-and-size proxy, and it needs no parameters.
- **Placed pairs.** Unique by (slate, pair), the same 608 as CLA-451. Clustered SE by slate and by game.
- **Universe test.** Each game gives a favourite-margin residual (`mres` = favourite margin − closing spread) and a total residual (`tres`). Favourite and underdog score residuals are (tres ± mres)/2. Eight line-relative booster types are defined (SPN, SPY, TON, TOY, FTN, FTY, DTN, DTY; README). Each threshold is the training-window quantile that gives a 15% or 10% miss rate. Lifts are counted only in the test window.

  | Sport | Training window | Test window |
  |---|---|---|
  | NFL | 1999–2014, 4,210 games | 2015 – Dec 25, 2026, 3,263 games |
  | NBA | Oct 20 – Nov 30, 210 games | Dec 1–25, 134 games |
  | NCAAB | Nov, 1,302 games | Dec 1–23, 931 games |
  | NHL | 2023-24 and 2024-25, 2,624 games | Jul 2025 – Dec 22, 2026, 1,911 games |

  NHL has no closing lines in readable files, so it uses home orientation and the league-mean total. That makes it a structural check only.
- **Walk-forward.** Nothing was fitted on placed tickets. The λ lookup used in sections 7–8 comes from the universe test only.
- **Tooling.** `python3`, `jq -f` and `--slurpfile` were refused. Every number is from inline `jq` (programs Q1–Q8 in `CLA-494_scripts/README.md`). The Python port is unexecuted. The CLA-451 parity check passed: the replay reproduced `all B+GC1+W1` exactly (51 / 45.0 / 108 / 98.2 / 4.17).

---

## 2. Placed pairs by orientation (Q1, Q2)

| Class (cos) | Pairs | Both missed | Expected (indep.) | Ratio | Leg misses | Expected at ask | Both hit | Expected |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Nested (+1) | 37 | 5 | 1.2 | 4.2 | — | — | — | — |
| Positive (+0.71) | 138 | 18 | 3.1 | 5.8 | — | — | — | — |
| Nested + positive | 175 | **23** | 4.3 | 5.3 | 70 | 52.4 | 128 | 127.0 |
| Neutral (0) | 302 | 10 | 8.1 | 1.2 | 96 | 95.3 | 216 | 214.8 |
| Hedge (−0.71) | 112 | 0 | 2.3 | 0 | — | — | — | — |
| Opposite (−1) | 19 | 0 | 0.5 | 0 | — | — | — | — |
| Hedge + opposite | 131 | **0** | 2.8 | 0 | 36 | 37.1 | 95 | 96.6 |

Walk-forward and splits:

| Group | Pairs | Both missed | Expected |
|---|---:|---:|---:|
| Positive (incl. nested), Sep–Nov | 96 | 17 | 3.0 |
| Positive (incl. nested), Dec | 79 | 6 | 1.3 |
| Neutral, Sep–Nov / Dec | 145 / 157 | 5 / 5 | 5.0 / 3.2 |
| Hedge, Sep–Nov / Dec | 45 / 86 | 0 / 0 | 1.2 / 1.5 |
| Positive, NBA | 143 | 18 | 3.5 |
| Positive, NHL | 19 | 4 | 0.7 |
| Positive, NFL / NCAAF | 2 / 11 | 1 / 0 | 0.0 / 0.1 |
| Positive, both full-game legs | 141 | 21 | 3.7 |
| Positive, one leg 1H/1Q | 32 | 2 | 0.6 |

Uncertainty for the positive class:
- Clustered by slate: excess +18.7, SE 8.4, z 2.2, 11 slates.
- Clustered by game: excess +18.7, SE 6.2, z 3.0, 60 games. The 23 double misses came from 14 games.
- Dropping Nov 11, the worst slate (7 against 1.7), leaves 16 against 2.6.

How to read it:
- The whole of CLA-451's 33-against-15.2 excess sits in the positive and nested classes.
- Neutral pairs, for example game total NO plus spread NO, are independent: 10 against 8.1.
- Hedge pairs never both missed.
- In the positive class, both-hit was fair (128 against 127.0) because the legs also missed above their asks (70 against 52.4). That is a selection effect on few games (section 6), not part of the dependence.

---

## 3. Universe test on closing lines (Q3, Q4)

Test window only. "Both" = games where both legs missed. "Exp." = test-window marginal miss rates multiplied together, times games.

| Sport | Test games | Miss level | Positive pairs: both / exp. (ratio) | Neutral | Hedge (−0.71) |
|---|---:|---|---|---|---|
| NFL | 3,263 | 15% | 1,799 / 454.4 (**3.96**) | 504 / 452.1 (1.11) | 4 / 453.3 (0.01) |
| NFL | 3,263 | 10% | 1,032 / 193.3 (**5.34**) | 195 / 192.3 (1.01) | 1 / 192.2 |
| NBA | 134 | 15% | 79 / 22.6 (**3.50**) | 23 / 21.8 (1.06) | 0 / 20.8 |
| NBA | 134 | 10% | 37 / 6.4 (**5.78**) | 6 / 6.4 (0.94) | 0 / 6.5 |
| NCAAB (research) | 931 | 15% | 554 / 154.0 (**3.60**) | 153 / 153.5 (1.00) | 1 / 152.3 |
| NCAAB (research) | 931 | 10% | 341 / 70.7 (**4.82**) | 83 / 70.1 (1.18) | 0 / 69.1 |
| NHL (home-oriented) | 1,911 | ~13% | 947 / 285.2 (**3.32**) | 222 / 268.8 (0.83) | 3 / 401.6 |
| NHL (home-oriented) | 1,911 | ~9% | 580 / 121.5 (**4.77**) | 106 / 108.6 (0.98) | 1 / 139.3 |

The NHL hedge column also includes the 4 opposite (−1) pair types. For the other sports it is the −0.71 class only.

The NFL 15% pair rows, positive class, one row per pair type (all eight lie between 3.5x and 4.4x):

| Pair | Both / exp. | Ratio |
|---|---|---:|
| SPN + DTY (favourite does not cover by a lot, underdog team total YES) | 225 / 57.4 | 3.92 |
| SPN + FTN (favourite does not cover, favourite team total NO) | 198 / 46.4 | 4.27 |
| TON + DTN (game total NO Over, underdog team total NO) | 251 / 59.7 | 4.20 |
| TOY + DTY (game total YES Over, underdog team total YES) | 240 / 68.9 | 3.48 |

Reading:
- The lift rises as the rung moves into the tail: about 3.6x at a 15% miss rate and 5.2x at 10%. A bivariate normal with correlation 0.7 gives 3.5x and 4.7x (numerical integration in jq), so the 10% tail is slightly fatter than normal.
- A single function, λ(p) = 3.6 · (0.15 / p)^0.91, fits all four sports to within about 15%. Here p is the geometric mean of the two miss rates, and λ is capped at 1 / max(p).
- One NFL pair type is about 22 standard errors from independence (225 against 57.4).
- This is score arithmetic, not a market inefficiency. The open question is whether the combo price reflects it (section 5).

---

## 4. Exact ticket effect of one pair

Let the pair's miss probabilities be pA = 1 − aA and pB = 1 − aB, and let λ be its lift. Assume the rest of the ticket is independent, with P0 = P(no misses on the rest) and P1 = P(exactly one miss on the rest). Then:

- **All-or-nothing:** ΔP(clean) = (λ − 1) · pA · pB · P0.
- **One miss allowed:** ΔP(≤1 miss) = (λ − 1) · pA · pB · (P1 − P0). If the rest is close to Poisson with mean μ, then P1 = μ · P0, so the sign is the sign of (λ − 1)(μ − 1).

| Pair (two legs at the same ask) | λ | All-or-nothing, relative ΔP(clean) | One-miss, μ_rest = 0.4 (8 legs at 95c) | One-miss, μ_rest = 3.9 (median placed after P96) |
|---|---:|---:|---:|---:|
| Positive, 85c | 3.6 | **+8.1%** | **−2.6%** (0.850 → 0.827) | positive (helps) |
| Positive, 90c | 5.2 | +5.2% | −1.8% (0.883 → 0.867) | positive |
| Hedge, 85c | 0 | −3.1% | +1.0% | negative |
| Neutral | 1 | 0 | 0 | 0 |

The structure therefore decides the rule:

| Ticket structure | Positive / nested pair | Hedge pair |
|---|---|---|
| All-or-nothing (every placed ticket so far) | Keep | Avoid |
| One-miss, μ_rest < 1 (short protected ticket) | Avoid (GC2) | Keep |
| One-miss, μ_rest > 1 | Keep (helps slightly) | Avoid |

CLA-451's GC1 ("at most one booster per game on one-miss tickets") is correct only in the middle row, and it also throws away neutral and hedge pairs that cost nothing there.

---

## 5. Combo multiplier efficiency: is orientation priced? (Q6)

186 fully priced tickets have a recorded combo price. Markup mk = ln(price) − Σ ln(ask). Its mean is +0.73, which is the vig plus maker margin over the product of asks. mk was regressed on leg count, and the residual on the count of positive pairs.

| Quantity | Value |
|---|---:|
| Slope per leg | +0.023 |
| Slope per positive pair | **−0.028** (SE 0.047) |
| Slope per hedge pair | −0.06 |
| Residual SD | 1.12 |
| Fair premium per positive pair at 85c (λ 3.6) | +0.078 |

The observed slope sits 0.106 below the fair premium, z ≈ 2.3. The point estimate says makers priced positive same-game booster pairs as if they were independent.

Maya's limits on this:
- Only 26 tickets carry any positive pair.
- The markup has a large residual (SD 1.1).
- Positive-pair tickets are mostly NBA, so sport mix is a confounder.
- The `price` field is the fill price of the whole ticket, not an RFQ quote at a known time.

CLA-104 and CLA-268 reported that same-game structure costs price. This test does not contradict them, because it measures *orientation* within same-game booster pairs, not same-game legs in general. Research workers may not send RFQs (GB-145 control), so the clean test is a paired quote comparison by the placer (section 9, criterion 3).

---

## 6. Two-sided counterfactuals and replay (Q5)

### 6.1 Rescued tickets and passed winners

Run on 413 priced tickets after P96 and no NCAAB boosters (base B):

| Rule | Tickets changed | Legs dropped | Dropped legs that missed | Rescued to clean | Rescued to ≤1 miss | Passed winners (clean) | Passed winners (≤1 miss) | Multiplier given up on ≤1-miss winners |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GC1: one booster per game | 113 | 560 | 97 (17.3%) | 3 | 11 | 5 | 17 | ×1.66 mean |
| **GC2**: drop positive/nested partners | 51 | 180 | 36 (20.0%) | 0 | 1 | 2 | 9 | ×1.39 |
| **H1**: drop hedge partners | 42 | 129 | 18 (14.0%) | 0 | 3 | 1 | 7 | ×1.21 |

Each rule keeps the higher-ask leg of a pair.
- GC2 drops the legs most likely to miss, but on long tickets that rarely changes the outcome.
- H1 drops legs that almost never miss together with their partner, so it rescues tickets only through leg count.

### 6.2 Ticket replay

| Window | Rule set | Mean legs | Mean boosters | Clean | Predicted clean | ≤1 miss | Predicted ≤1 | Mean −ln multiplier |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| All | placed | 35.3 | 6.3 | 7 | 14.8 | 43 | 43.1 | 5.43 |
| All | B | 28.1 | 3.6 | 45 | 37.2 | 89 | 83.2 | 4.47 |
| All | B + GC1 | 26.7 | 2.3 | 48 | 43.5 | 100 | 95.9 | 4.22 |
| All | **B + GC2** | 27.6 | 3.2 | 45 | 38.3 | 90 | 86.2 | 4.39 |
| All | B + H1 | 27.8 | 3.3 | 45 | 38.2 | 92 | 85.6 | 4.42 |
| All | B + GC1 + W1 | 26.5 | 2.0 | 51 | 45.0 | 108 | 98.2 | 4.17 |
| All | B + GC2 + W1 | 27.0 | 2.5 | 48 | 41.7 | 101 | 91.7 | 4.26 |
| All | B + H1 + W1 | 27.1 | 2.6 | 51 | 41.7 | 103 | 91.1 | 4.28 |
| Dec | B | 27.5 | 2.6 | 37 | 28.7 | 60 | 61.3 | 3.88 |
| Dec | B + GC1 | 26.4 | 1.5 | 40 | 32.6 | 67 | 68.3 | 3.72 |
| Dec | B + GC2 | 27.2 | 2.3 | 37 | 29.3 | 60 | 62.9 | 3.83 |
| Dec | B + H1 | 27.2 | 2.3 | 37 | 29.7 | 63 | 63.5 | 3.83 |
| Sep–Nov | B | 28.9 | 5.2 | 8 | 8.5 | 29 | 21.9 | 5.41 |
| Sep–Nov | B + GC2 | 28.3 | 4.6 | 8 | 9.0 | 30 | 23.3 | 5.28 |

How to read it:
- Every pair rule moves clean and ≤1-miss counts by about what the remaining asks predict. The residual over prediction is +5.8 under B, +4.1 under B + GC1 and +3.8 under B + GC2. None of these differences is distinguishable from noise.
- GC2 keeps ×1.19 more multiplier than GC1 (mean −ln 4.39 against 4.22). Its 10 fewer ≤1-miss tickets match the 9.7 fewer predicted, so GC1's extra rescues were bought at the fair rate.
- **Pair dependence is second-order on 27-leg tickets.** With μ ≈ 4 expected misses, a single pair moves P(clean) by a few percent of a probability near 1%. A pair-adjusted P(clean) moves predicted clean tickets from 14.8 to 15.2 as placed, and from 37.2 to 37.9 under B. That is immaterial next to the `*PROT` under-96c and NCAAB gaps.

---

## 7. Pair-level calibration of the universe λ (Q8)

On the 608 placed pairs, λ comes from the universe fit only:

| λ by class | Value |
|---|---|
| Nested | 1 / max(p) |
| Positive | min(3.6 · (0.15 / max(√(pA·pB), 0.03))^0.91, 1 / max(p)) |
| Neutral | 1 |
| Hedge | 0 |

Predicted P(both miss) = min(λ · pA · pB, min(pA, pB)).

| Window | Pairs | Both missed | Independent prediction | λ prediction | Brier (indep.) | Brier (λ) | Log loss (indep.) | Log loss (λ) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Sep–Nov | 286 | 22 | 9.2 | 15.7 | 0.07266 | **0.06720** | 0.2889 | **0.2366** |
| Dec | 322 | 11 | 6.0 | 8.8 | 0.03290 | **0.03209** | 0.1509 | **0.1321** |
| All | 608 | 33 | 15.2 | 24.5 | 0.05160 | **0.04861** | 0.2159 | **0.1813** |

The λ model improves both scores in both windows without seeing a placed outcome. It still under-predicts (24.5 against 33), because the placed positive-pair legs also missed above their asks.

---

## 8. W1 revisited (Q7)

Unique core-5 spread NO legs, split by whether the leg sat in a positive pair on its slate. SE is clustered by game.

| In positive pair | Ask band | Legs | Hit % | Ask % | Gap (pp) | SE | Games |
|---|---|---:|---:|---:|---:|---:|---:|
| No | <90c | 148 | 79.1 | 81.8 | −2.7 | 3.3 | 107 |
| Yes | <90c | 65 | 73.8 | 82.8 | **−8.9** | 6.2 | 36 |
| No | 90c+ | 32 | 90.6 | 92.1 | −1.4 | 5.2 | 29 |
| Yes | 90c+ | 12 | 91.7 | 91.8 | −0.1 | 8.5 | 8 |

Under 90c by window:
- Not in a pair: +0.2 pp Sep–Nov (n 54), −4.4 pp Dec (n 94).
- In a pair: −8.3 pp Sep–Nov (n 40), −9.9 pp Dec (n 25).

Reading:
- The family's deficit is concentrated where the builder paired "favourite does not cover big" with "underdog scores", and a blowout killed both legs.
- Outside those pairs, W1's out-of-sample signal is −4.4 pp on 94 legs. It is not dead, but it is weaker than CLA-451's −5.6.
- W1 and GC2 overlap. They cannot both be credited with the same misses.

---

## 9. Fixes, features, pseudocode, schema and promotion criteria

### 9.1 Ranked fixes

| # | Fix | Evidence | Status |
|---|---|---|---|
| F1 | Keep `*PROT` YES at 96c+; switch players rather than lowering the threshold | CLA-451: +129 excess misses | Earlier briefs (CLA-394, 396, 424); unchanged |
| F2 | Keep NCAAB boosters off live tickets | CLA-451: +57 excess | Unchanged |
| F3 | **PD1 pair-direction audit**: compute cos, class, λ and exact ΔP for every same-game booster pair; flag only the harmful sign for the ticket's structure (section 4) | Universe 3.3–5.8x; placed 23 vs 4.3, game z 3.0; Brier and log loss gains out of sample | **New. Shadow feature** |
| F4 | **GC2** replaces GC1: on one-miss tickets with μ_rest < 1, never two positive or nested boosters from one game; switch the second to another game, never to a tighter rung | Section 4 algebra; GC1 drops ×1.19 more multiplier for fair-rate gains | Shadow; replaces CLA-451 F3 |
| F5 | **H1** on all-or-nothing tickets: avoid hedge pairs (for example spread NO on T plus team total YES on T) | Exact −3.1% per 85c pair; never both missed (0 vs 2.8 placed, 10 vs 1,435 universe) | Shadow |
| F6 | **W1**, narrowed: core-5 spread NO under 90c, judged only on legs **not** in a positive pair | −2.7 pp (SE 3.3) outside pairs | Shadow; weaker than in CLA-451 |
| F7 | Measure whether the combo price charges for orientation before treating positive pairs as an edge | Markup −0.028 ± 0.047 per positive pair against fair +0.078 | Hypothesis; needs the placer's own quote log |
| — | Count caps on boosters, a booster reuse cap, a 90c floor on totals | CLA-451 | Rejected; not reopened |

### 9.2 Exact feature definitions

- `leg_vec(leg)` = (team, own, other) as in section 1. `team` = last ticker segment with trailing digits and dots removed, or empty for game totals.
- `pair_cos(A, B)`: if either team is empty or the teams are equal, dot = oA·oB + xA·xB; otherwise dot = oA·xB + xA·oB. Divide by √((oA² + xA²)(oB² + xB²)).
- `pair_class`: nested if cos ≥ 0.9, pos if 0.5 ≤ cos < 0.9, zero if −0.5 < cos < 0.5, neg if cos ≤ −0.5.
- `pair_lambda(cos, pA, pB)`: nested → 1/max(pA, pB); pos → min(3.6 · (0.15 / max(√(pA·pB), 0.03))^0.91, 1/max(pA, pB)); zero → 1; neg → 0.
- `mu_rest` = Σ (1 − ask) over the ticket's other legs. `P0_rest` and `P1_rest` come from a Poisson-binomial over the other legs' asks.
- `d_p_clean` = (λ − 1)·pA·pB·P0_rest. `d_p_le1` = (λ − 1)·pA·pB·(P1_rest − P0_rest).
- `pair_harm` = `d_p_clean < 0` on an all-or-nothing ticket, or `d_p_le1 < 0` on a one-miss ticket.
- A period leg (1H/1Q) paired with a full-game leg uses the same cos. Its realised lift was lower (2 vs 0.6 on 32 placed pairs), so the audit reports the flag `period_mix` and does not weight it.

### 9.3 Pseudocode (builder-side advisory, shadow only)

```
for ticket in candidate_tickets:
    structure = "one_miss" if ticket.collection endswith "1MISS-R" else "all_or_nothing"
    for game, boosters in group(ticket.boosters, by=game_key):
        for A, B in pairs(boosters):
            c   = pair_cos(leg_vec(A), leg_vec(B))
            lam = pair_lambda(c, 1-A.ask, 1-B.ask)
            rest = ticket.legs - {A, B}
            d0, d1 = (lam-1)(1-A.ask)(1-B.ask) * (P0(rest), P1(rest) - P0(rest))
            emit pair row
            if structure == "all_or_nothing" and d0 < 0:                  # hedge pair (H1)
                suggest: replace lower-ask leg with an equal -ln(ask) booster from another game
            if structure == "one_miss" and d1 < 0:                        # positive pair, mu_rest < 1 (GC2)
                suggest: move lower-ask leg to another game; never a tighter rung of the same ladder
    emit ticket row (9.4); never block; never edit a live ticket
```

The runnable port is `CLA-494_scripts/cla494_pair_orientation_audit.py` (`leg_vector`, `pair_cos`, `pair_lambda`, `pair_deltas`, `audit_ticket`, `--selftest`, `--legs`, `--collection`, `--max-slate` holdout guard). It is **unexecuted**.

### 9.4 Shadow-output schema (`cla494_pair_orientation_audit_v1`, one JSON row per ticket)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla494_pair_orientation_audit_v1` |
| `tk`, `slate`, `collection` | str | Ticket id, slate date, `all_or_nothing` or `one_miss` |
| `n_legs`, `n_boosters`, `n_booster_games` | int | Counts |
| `n_pairs` | object | Counts by class: `nested`, `pos`, `zero`, `neg` |
| `pairs[]` | list | `g`, `ma`, `mb`, `cos`, `cls`, `lambda`, `d_p_clean`, `d_p_le1` |
| `flags` | list[str] | `pair_pos_hurts_one_miss`, `pair_nested_hurts_one_miss`, `pair_neg_hurts_all_or_nothing`, and so on |
| `priced`, `mu_misses` | bool, float | Every leg priced; Σ(1 − ask) |
| `p_clean_indep`, `p_le1_indep` | float | Poisson-binomial at the asks |
| `sum_d_p_clean`, `sum_d_p_le1` | float | First-order pair corrections (overstated when a game has three or more boosters) |
| `graded`, `both_missed[]` | bool, list | Filled only after Blaine opens the slate |
| `advisory_only` | bool | Always `true` |

### 9.5 Promotion criteria (all must hold; Blaine signs off before any live use)

1. **PD1 as a display feature.** On forward unique same-game core-5 booster pairs, from the date Blaine opens the holdout: at least 300 pairs, and the λ model must beat independence on Brier and log loss in two consecutive calendar blocks. The positive-class double-miss excess must have a game-clustered t ≥ 3.0.
2. **GC2 or H1 as a rule.** A rule needs a paired-by-slate paper test on single-contract tickets of the matching structure: GC2 on short one-miss tickets, H1 on all-or-nothing tickets. The rule must beat the same tickets without it on the structure's hit metric with t ≥ 3.0, at an equal mean −ln multiplier (±0.05). The tickets we place today are too long to show either effect, so this needs short paper tickets.
3. **Orientation pricing (F7).** Before positive pairs are treated as an edge, the placer's own quote log (owned by Blaine's session) must show, at equal leg count, the combo quote for tickets with and without one positive pair. The positive-pair premium must be below 50% of the fair λ premium, with t ≥ 3.0.
4. **W1.** As in CLA-451 (n ≥ 150, gap ≤ −3.0 pp, t ≤ −3.0), but counted only on spread NO legs not in a positive pair, with SE clustered by game.
5. **Bookkeeping.** Log about 40 looks for this brief in the multiple-testing ledger: 5 classes × 2 windows, 4 sports × 2 miss levels × 3 classes, 8 replay rule sets × 3 windows, the markup regression and the W1 split. Keep one untouched holdout month.
6. **No rule promotion** while the meaning of Protected Picks (`1MISS` collection against `*PROT` markets) is unresolved. The sign of GC2 and H1 depends on it.

---

## 10. Maya's red-team notes

- **Cos is a proxy.** Margin and total residuals are nearly uncorrelated: corr(mres, tres) is 0.006 for NCAAB, 0.017 for NBA and 0.049 for NFL. That is close to the assumption. The variances of margin and total differ: NBA SD 14.2 against 17.4, NFL 13.2 against 13.4. So the true correlation of a "positive" pair varies by pair type. The universe ratios still lie within 3.3–4.4x at 15% for every positive pair type in NFL and NCAAB. NBA is noisier, at 2.35–7.27x on 134 games.
- **Selection on placed pairs.** Positive-pair legs missed 70 against 52.4 at their asks. That is 14 games, mostly NBA "underdog stays close" pairs on blowout nights (Nov 11, 13 and 22, Dec 23). It looks like a builder that chases the same script twice, not a mispriced family. It inflates the placed ratio (5.3x) above the universe ratio (about 3.6x).
- **The universe uses book lines, not Kalshi asks.** Thresholds are line-relative quantiles, not the Kalshi rungs we bought. The lift is a property of the score distribution, so it transfers. Price efficiency does not, which is why F7 is a hypothesis.
- **The NHL check is weak.** It uses home orientation and league-mean totals, with no closing lines. It confirms only the structure.
- **Small ticket effects.** Every replay difference is within noise. The pair findings change which rule is right, not today's hit rates.
- **Holdout.** Dec 27+ results were not read. The audit port has a `--max-slate` guard.

---

## 11. Files

All files are in `research/claude_architect/reports/CLA-494_scripts/`:
- `README.md`: programs Q1–Q8, inputs, check values.
- `placed_pairs.jsonl`: 608 oriented placed pairs.
- `ticket_pairs.jsonl`: 561 tickets with pair counts by class and price fields.
- `u_nba.jsonl`, `u_cbb.jsonl`, `u_nfl.jsonl`, `u_nhl.jsonl`: per-game residual tables.
- `universe_pairs.jsonl`: 168 pair-lift rows for NBA, NCAAB and NFL. NHL was summarised inline in the README.
- `u1_universe_pairs.jq`: readable copy of Q4.
- `cla494_pair_orientation_audit.py`: stdlib shadow audit with `--selftest`. Not executed.

Related work: CLA-451 (parent), CLA-305 (pair algebra on one variable; margin unit), CLA-298 (as-of quotes; no booster series in the forward tracker), CLA-104 and CLA-268 (same-game price cost), GB-145 (booster universe and RFQ control).

**Data gap found:** `research/forward_tracker/log.jsonl`, as sliced by CLA-298 (`ft_slim.jsonl`), holds only player-prop series. It has no total, team-total or spread quotes, so booster swaps (W1, GC2, H1) cannot be priced at build time. A shadow capture of `KX*TOTAL`, `KX*TEAMTOTAL` and `KX*SPREAD` quotes for the core-5 sports would close this. That is a spec for Blaine or the owning lane. This worker changed no tracker code.
