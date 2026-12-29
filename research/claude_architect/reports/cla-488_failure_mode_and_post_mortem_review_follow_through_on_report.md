# CLA-488 — Follow-through on CLA-456: GB-145 "Findings" post-mortem, walk-forward tests of the proposed fixes

Worker 3, Claude Architect. Written December 27, 2026, 11:30 PM – 12:15 AM PT. Research only: no orders, no RFQs, no database, no production code, no daemons touched. The runner refuses `python3`, so every number comes from inline `jq` over saved JSONL extracts (programs in `CLA-488_scripts/README.md`). The holdout stays sealed: every ticket and leg here was placed and graded between September 23 and December 26, 2026. Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only (the one `cwbb` ticket-leg set is dropped).

---

## 0. Summary

CLA-456 post-mortemed GB-145 §3 ("Findings": F1 independent legs paid at full odds, F2 same-game haircut, F3 near-certain legs, F4 maker spread, F5 tick rounding, F6 caveats) on 561 settled Kalshi combo tickets. It proposed six fixes (X1–X6) for shadow testing. This follow-through checks CLA-456's ticket-level conclusions on a larger priced set and runs walk-forward or replay tests on each fix. Maya-style questions throughout: does the fix beat the ask out of sample, and what does it cost in passed winners?

**Headline results:**

1. **Tickets won about half as often as their asks implied, and the whole shortfall sits on tickets carrying a flagged-class leg.** On the 403 tickets where every leg has an ask: 7 wins against 14.75 expected from the ask product (exact Poisson-binomial P(≤ 7) = 0.0074).
   - Tickets with **no** NCAAB, `*PROT` YES under 96c or standard YES ≥ 97c leg: **5 wins against 7.52 expected** (P(≤ 5) = 0.18), so they won as priced.
   - Tickets with **any** such leg: **2 wins against 7.23** (P(≤ 2) = 0.010).

   All three classes are already handled by live rules: NCAAB is excluded; the `*PROT` mandate now bans standard YES props (no standard YES floor at 97c+ was placed after Nov 30, though standard YES props under 97c still appear on tickets through Dec 26); *PROT YES needs 96c+. The post-mortem result is that these existing rules, applied throughout, would have closed the gap. It is not evidence for a new rule.
2. **CLA-456's X1 near-certain prior fails walk-forward. Do not shadow it as written.** The `Beta(19, 1)` prior has mean 0.95, below every 97c+ ask. So `min(ask, p_nc)` rejects 200 of 280 test legs (71%), which then hit 96.5% against a 97.9c ask. Brier gets worse by 0.00034 (date-clustered SE 0.00073; better on only 4 of 18 dates). An ask-centred variant (V2) is null (+0.00004, SE 0.00039). The one bad class, standard YES at 97c+ (91.4% against 97.7c, n = 35, 5 dates), no longer exists on live tickets.
3. **Leg reuse is a variance problem, not a calibration problem.** Legs placed on 6+ tickets in a slate hit 3.5 pp under the ask (SE 1.0, 261 legs, 11 dates), against −0.2 pp for single-use legs. After removing `*PROT` <96c and NCAAB, the gradient goes away: −1.4 pp (SE 1.9) at 6+, and +0.5 / +0.1 / +0.2 at 1 / 2 / 3–5. The builder reused its worst-class legs most.

   Replaying the X2 cap (≤ 3 per slate, ≤ 2 per wave) with calibrated same-ask substitutes:
   - expected wins go from 10 to 12.11;
   - over-cap legs alone killed 24 tickets against 21.9 expected (z = 1.84);
   - the cap binds on 184 of 551 tickets (3,043 ticket-legs).

   Keep X2 as a risk control in shadow. It is not a hit-rate fix.
4. **CLA-456 §3.2's "small per-leg gap compounds" explanation does not hold walk-forward.** The −1.2 pp pooled gap is weighted by ticket-leg rows, so reused legs count many times. On unique legs, the trailing ratio `Σy/Σa` sits at 0.997 to 1.002 in every month. A walk-forward uniform haircut makes ticket Brier worse (0.016895 → 0.016927) and log loss worse (−23.16 → −23.24). CLA-456's class-shrunk `Π p_adj` leaves expected wins unchanged: 14.656 at the ask against 14.655. The ticket shortfall is class mix plus reuse, not a uniform haircut.
5. **The dollar floor (X3) stays the largest dollar lever, and it is a walk-forward fact.** Median `A/P` (ask product over fill) is:

   | Posted multiple | Median `A/P` |
   |---|---|
   | under 5x | 0.997 |
   | 5–20x | 0.90 |
   | 20–100x | 0.84 |
   | 100–500x | 0.61 |
   | 500x+ | 0.47 |

   On the 148 tickets posted above 5x with a walk-forward floor estimate, $282.56 was staked for 0 wins against 2.35 expected at the ask. The walk-forward floor model `P = A + f_wf` cuts the median fill error from 51.6% to 29.6% at 100–500x, but it is still poor at 500x+ (53.8%).
6. **The `*PROT` YES 85–96c gate (X5) replicates on every date.** On unique legs, all 5 December dates are 4.1–7.0 pp under the ask:

   | Date | Legs | Hit | Ask |
   |---|---|---|---|
   | Dec 21 | 182 | 83.0% | 90.0c |
   | Dec 22 | 32 | 84.4% | 90.4c |
   | Dec 23 | 104 | 85.6% | 90.4c |
   | Dec 25 | 42 | 85.7% | 89.8c |
   | Dec 26 | 128 | 85.9% | 90.3c |

   Pooled: −5.4 pp, n = 491. Its conditional kill test on tickets: 19 killed against 15.1 expected (z = 2.76).

**Revised fix list:**
- **Drop X1.** Do not shadow the near-certain prior.
- **Keep X2 as a variance control.**
- **X3 stays first.**
- **X4** (no same-game veto) is unchanged.
- **Confirm X5.**
- **Add X7, a ticket-level flagged-class audit.** It blocks any ticket holding an NCAAB, `*PROT` <96c or standard YES ≥ 97c leg. It encodes rules that already exist, so it is a lint, not a promotion.
- **Add X8.** Ticket win forecasts use the leg ask, never a uniform reuse-weighted haircut.

---

## 1. What a follow-through needs to answer

CLA-456 left five open claims. This report tests each one with information available before each prediction date:

| CLA-456 claim | Test here | Section |
|---|---|---|
| Long tickets lose because a small per-leg gap compounds (§3.2) | Ticket-level calibration of `Π ask`, overdispersion, walk-forward uniform ratio | §3, §5.4 |
| X1: shrink near-certain classes toward `Beta(19, 1)` and seat by κ ≤ 1.25 | Walk-forward, two variants, Brier and rejected-leg hit rate | §5.1 |
| X2: cap reuse at 2 per wave, 3 per slate | Reuse gradient (raw and class-controlled), cap replay with two-sided counterfactual | §5.2 |
| X3: price at the dollar floor; stop at the rung | Walk-forward `f_wf`, fill error and `A/P` by posted bucket | §5.3 |
| X5: `*PROT` 85–96c gate | Date-by-date consistency, conditional kill | §4, §5.5 |
| Which classes actually killed tickets? | Conditional kill test per class on all 403 priced tickets (CLA-456 used 186) | §4 |

---

## 2. Data and methods

- **Ticket-leg table:** `CLA-206_scripts/tl2.jsonl` (18,202 graded ticket-legs, 561 tickets; the same table CLA-456 validated against settlements: `win == (misses == 0)` on all 561). Voided legs are absent, so a ticket wins if and only if all its graded legs hit.
- **Priced tickets:** CLA-456 needed a fill price and a contract count, which leaves 186 tickets. The ticket-level calibration here needs only that every leg has an ask in (0, 1), which leaves **403** tickets (397 also have CLA-456's walk-forward `p_adj` on every leg). Expected wins = `Σ Π a`.
- **Unique legs:** earliest placement of each `[market, side]`, standard filter `0.03 < a < 0.995`, as in CLA-456.
- **Overdispersion:** for each ticket, `z = (misses − Σ(1 − a))/sqrt(Σ a(1 − a))`. With independent, calibrated legs, z has mean 0 and variance 1.
- **Conditional kill test (per class c):** among tickets whose non-c legs all hit, count the tickets a c-leg killed. Expected count is `Σ(1 − Π a_c)`, variance `Σ Π a_c(1 − Π a_c)`. This removes the luck of the rest of the ticket.
- **Walk-forward:** every trailing statistic uses only legs or tickets placed on strictly earlier dates. Test window for leg tests: Nov 1 – Dec 26.
- **Errors:** leg gaps use a date-clustered SE. Brier differences use `sqrt(Σ_d D_d²)/N`, with `D_d` the per-date sum of score differences.
- **Exact tails:** a Poisson-binomial DP over the tickets' `Π a` (P8).

**Independence caveat.** Tickets share legs, so the exact tails in §3 treat tickets as independent and overstate significance. §5.2 shows how much reuse correlates tickets.

---

## 3. Ticket-level calibration: where did the wins go?

### 3.1 Overall, by length, by same-game share, by period (403 priced tickets)

| Group | Tickets | Wins | Expected at ask (`ΣA`) | Mean z | Var z | Median legs |
|---|---|---|---|---|---|---|
| All | 403 | **7** | **14.75** | +0.18 | 1.08 | 33 |
| ≤ 6 legs | 14 | 3 | 4.46 | +0.21 | 1.52 | 4 |
| 7–12 legs | 28 | 1 | 3.16 | −0.10 | 0.57 | 10 |
| 13–20 legs | 75 | 1 | 3.60 | −0.10 | 0.82 | 16 |
| 21–30 legs | 68 | 2 | 1.68 | +0.22 | 1.06 | 25 |
| 31+ legs | 218 | 0 | 1.85 | +0.31 | 1.19 | 43 |
| Same-game share < 1/3 | 32 | 0 | 2.28 | +0.14 | 1.20 | 16 |
| Same-game share 1/3–2/3 | 37 | 0 | 1.77 | +0.43 | 0.69 | 20 |
| Same-game share > 2/3 | 334 | 7 | 10.70 | +0.16 | 1.12 | 35 |
| Placed before Dec 1 | 161 | 5 | 6.81 | −0.05 | 1.03 | 25 |
| Placed Dec 1–26 | 242 | **2** | **7.94** | **+0.34** | 1.06 | 35 |

- The exact Poisson-binomial P(wins ≤ 7 | asks) is **0.0074**, and the SD of wins is 3.17 (z = −2.4).
- **Pre-December tickets won as priced** (5 against 6.81, mean z ≈ 0). The shortfall is a **December** effect: 2 against 7.94, with tickets missing about a third of an SD more legs than priced.
- **Variance of z is 1.08:** only mild overdispersion beyond the binomial (sampling SE about 0.07). Same-game structure does not show up as clumped misses: tickets with more than 2/3 same-game share have var z 1.12, against 1.20 for the least same-game tickets. This agrees with CLA-456's F2 verdict (X4).
- **Expected wins are concentrated in short tickets.** The 57 tickets with `A ≥ 0.05` carry 12.33 of the 14.75 expected wins and produced all 7 wins (P(≤ 7) = 0.036). A post-mortem that counts tickets weights the 218 long tickets that never had a chance. The meaningful population is the short tickets.

### 3.2 What killed the short tickets (57 tickets, 953 ticket-legs)

| Leg class on short tickets | Ticket-legs | Hit | Ask | Hit − ask, pp |
|---|---|---|---|---|
| `*PROT` YES | 55 | 78.2 | 89.9 | **−11.7** |
| Moneyline | 11 | 81.8 | 92.2 | −10.4 |
| Game total (mostly NCAAB solo) | 67 | 80.6 | 88.2 | **−7.6** |
| Player NO ceiling | 487 | 89.7 | 90.3 | −0.6 |
| Standard YES prop | 246 | 91.9 | 90.1 | +1.8 |
| Spread | 48 | 89.6 | 87.6 | +2.0 |
| Team total | 39 | 92.3 | 86.5 | +5.8 |
| All | 953 | 89.0 | 89.8 | −0.8 |

The decisive misses on the one-miss short tickets (§`short_tix.json`) fall into four groups:
- **Dec 25 Giannis 8+ reb `*PROT` at 90c:** 4 tickets, `A` = 0.11–0.39.
- **NCAAB solo game totals or spreads:** Nov 28, Dec 3 and Dec 9, `A` = 0.52–0.73.
- **Nov 2 DET@CHA 97c standard floors:** 3 tickets.
- **Scattered NBA YES floors at 74–96c and NHL NO ceilings:** the rest.

The player NO ceilings and standard YES props that make up 77% of these ticket-legs ran close to price.

---

## 4. Conditional kill test by class (403 priced tickets)

| Class | Tickets holding it | Rest-of-ticket all hit | Killed by class | Expected at ask | z |
|---|---|---|---|---|---|
| Standard YES ≥ 97c | 18 | 5 | **4** | 0.49 | **5.39** |
| `*PROT` YES < 96c | 81 | 19 | **19** | 15.12 | **2.76** |
| NCAAB (any) | 115 | 12 | 11 | 9.11 | 1.80 |
| Standard YES prop < 97c | 251 | 63 | 59 | 55.91 | 1.74 |
| Player NO ceiling | 276 | 84 | 81 | 78.54 | 1.17 |
| Game total (non-NCAAB) | 138 | 5 | 2 | 1.48 | 0.53 |
| Team total | 81 | 3 | 3 | 2.89 | 0.34 |
| Spread (non-NCAAB) | 139 | 3 | 1 | 1.29 | −0.59 |
| `*PROT` YES ≥ 96c | 26 | 0 | — | — | — |
| Moneyline | 47 | 0 | — | — | — |

The two classes that kill more tickets than priced are the two that live rules already cover:
- **Standard YES ≥ 97c** no longer exists under the `*PROT` mandate. Its z of 5.4 rests on 4 kills on 3 dates.
- **`*PROT` YES < 96c** is covered by the "*PROT YES needs 96c+" rule.

**NCAAB** is excluded live. Every other class is within 1.8 SD of the ask. Note that player NO ceilings are *not* worse than priced on a conditional basis. That agrees with the CLA-410–458 post-mortems: NO ceilings are calibrated, and the standing ban on NO ceiling traps rests on payout structure, not hit rate.

**Flagged-class split** (P10; a ticket is flagged if it holds any of standard YES ≥ 97c, `*PROT` YES < 96c, NCAAB):

| Tickets | n | Wins | Expected at ask | Exact P(≤ obs) |
|---|---|---|---|---|
| No flagged leg | 197 | 5 | 7.52 | 0.18 |
| Any flagged leg | 206 | 2 | 7.23 | **0.010** |

Two-sided counterfactual, dropping every flagged leg from the 206 flagged tickets:
- **Missed legs removed:** the kept legs all hit on 37 tickets, against 27.15 expected at the kept ask product.
- **Passed winners:** both actual winners stay winners (dropping legs cannot lose a hit). Their cost is a lower posted multiple, which CLA-456 measured as $2.43 of $50.51 for the 97c+ part.
- **Caveat:** "wins after" is mechanically higher for shorter tickets. The 37 against 27.15 says the *kept* legs ran about 1.9 SD above their asks, and part of that is chance. The informative number is the split: unflagged tickets won as priced, flagged tickets did not.

---

## 5. Walk-forward verdicts on CLA-456's fixes

### 5.1 X1 near-certain class prior: rejected

Test: unique legs at ask ≥ 0.97 placed Nov 1 – Dec 26. That is 280 legs on 18 dates, hitting 96.43% against 97.71c. Trailing class counts use strictly earlier dates.

| Version | Leg p | Brier (ask 0.034301) | Δ Brier vs ask (SE) | Dates better | Legs rejected (κ > 1.25) | Rejected legs: hit vs ask |
|---|---|---|---|---|---|---|
| V1 (CLA-456 X1) | `min(ask, (h+19)/(n+20))` | 0.034644 | **−0.00034 (0.00073)** | 4 of 18 | 200 (71%) | 96.5% vs 97.9c |
| V2 (ask-centred) | `clip(ask + (h − Σa)/(n+20), 0.5, 0.995)` | 0.034264 | +0.00004 (0.00039) | 9 of 18 | 152 (54%) | 95.4% vs 97.9c (7 misses vs 3.2 exp) |

By class (test window):

| Class | n | Misses | Hit | Ask | Brier ask / V1 / V2 | Dates |
|---|---|---|---|---|---|---|
| Other 97c+ (NO, team-level) | 183 | 7 | 96.2 | 97.6 | 0.03659 / 0.03716 / 0.03682 | 13 |
| `*PROT` YES 97c+ | 62 | 0 | 100 | 98.0 | 0.00044 / 0.00128 / 0.00025 | 4 |
| Standard YES 97c+ | 35 | 3 | 91.4 | 97.7 | 0.08233 / 0.08061 / 0.08115 | 5 |

**Why V1 fails.** A prior mean of 0.95 lies below every ask it is applied to. With few trailing legs, `p_nc` is about 0.95, so κ = ln 0.95 / ln 0.975 ≈ 2.0, and nearly every 97c+ leg is rejected. That includes `*PROT` 97c+ legs, which went 62 of 62.

**Two-sided cost of V1.** It removes 7 misses and passes up 193 hits. On tickets that is a ticket-construction cost (each 97c+ leg adds 1–3% of multiple), not a rescue.

**V2.** It keeps 98c `*PROT` floors and is Brier-neutral. Its rejected set does miss more than priced (7 against 3.2), but 3 of those 7 are standard YES floors from a class that no longer exists.

**Verdict.** Remove X1's `p_nc` term from the seat test. Keep κ ranking with `p = min(mid, p_adj)` (CLA-456 §7 without the `p_nc` clause). If a near-certain prior is wanted at all, centre it on the ask (V2) and keep it in shadow logging only.

### 5.2 X2 leg-reuse cap: keep, but as a variance control

**Reuse gradient** (unique `[market, side, slate]`, `r` = tickets on that slate holding the leg):

| Reuse `r` | All classes: n, hit − ask (SE), dates | Excluding `*PROT` <96c and NCAAB | At 90c+ (excluding) |
|---|---|---|---|
| 1 | 5,076, −0.2 (0.5), 42 | 4,363, +0.5 (0.5) | 1,691, +0.4 (0.6) |
| 2 | 1,570, −0.7 (0.9), 34 | 1,331, +0.1 (1.0) | 514, +0.4 (1.2) |
| 3–5 | 1,195, −1.1 (1.1), 30 | 866, +0.2 (1.3) | 341, −0.6 (1.3) |
| 6+ | 261, **−3.5 (1.0)**, 11 | 167, −1.4 (1.9) | 61, +1.9 (2.6) |

By period, the 3–5 and 6+ buckets are bad only in Dec 16–26: −3.7 (SE 1.2) and −4.1 (SE 1.6), which is the `*PROT` regime. Before Dec 1, the 3–5 bucket ran +3.0 (SE 1.6).

**Reading.** Reused legs are not worse at a given class. The builder reused its worst-class legs most, which is why the CLA-456 ticket-leg-weighted pooled gap (−1.2 pp) is larger than the unique-leg gap (−0.2 pp).

**Cap replay** (P11): 551 tickets, 193 waves (a new wave after a 20-minute gap). Over-cap means the leg's 4th+ use on the slate or 3rd+ use in the wave.

| Quantity | Value |
|---|---|
| Tickets with ≥ 1 over-cap leg | 184 of 551 |
| Over-cap ticket-legs | 3,043 |
| Actual wins (all on tickets with 0 over-cap legs, except 1) | 10 (1) |
| Tickets whose within-cap legs all hit | 25 |
| ... of which an over-cap leg killed | **24**, against 21.89 expected (var 1.32, **z = 1.84**) |
| Expected wins with calibrated same-ask substitutes | **12.11** (against 10 actual) |
| Slates of the 24 killed tickets | Dec 3 (8), Dec 11 (5), Dec 26 (5), Dec 25 (4), Nov 4 (1), Dec 22 (1) |

**Two-sided reading:**
- **Missed legs removed:** 24 tickets killed only by over-cap legs.
- **Passed winners:** one winner held over-cap legs and keeps only `Π a` of its win under substitution.

The net +2.1 expected wins assumes the substitutes are calibrated at the same ask. §5.2's gradient shows that holds only if the substitutes do not come from the same bad classes.

**Correlation is the real gain.** The 24 kills cluster on 6 slates, and on Dec 3 the same 6–9 legs killed 8 tickets. A cap turns one slate-level loss into several independent chances.

**Feasibility.** The cap as specified binds on a third of tickets. Before shadowing it, measure pool depth: the number of distinct candidate legs per wave at the floor price. If that is under about 3× the ticket length × tickets per wave, the cap forces lower-ask substitutes.

**Verdict.** Keep X2 in shadow as a concentration control, with a soft form: `reuse_slate ≤ 3` and `reuse_wave ≤ 2`, *or* the leg is in a class with trailing gap ≥ 0 and n ≥ 200. Log `pool_depth`. Do not expect a mean hit-rate gain.

### 5.3 X3 dollar floor: confirmed

Walk-forward `f_wf` = median of `P − A` over earlier-date fills posted at 20x+ (needs ≥ 10). 158 tickets qualify.

| Posted | Tickets | Median `f_wf` | Median abs. fill error: `A + f_wf` / `A` alone | Median `A/P` | Wins | Expected at ask / at fill | Stake |
|---|---|---|---|---|---|---|---|
| < 5x | 10 | $0.00128 | 1.7% / 2.0% | 0.997 | 3 | 3.52 / 3.48 | $15.27 |
| 5–20x | 19 | $0.00128 | 9.6% / 10.3% | 0.897 | 0 | 1.44 / 1.95 | $43.43 |
| 20–100x | 45 | $0.00122 | 16.4% / 19.7% | 0.840 | 0 | 0.76 / 1.03 | $91.63 |
| 100–500x | 42 | $0.00079 | 29.6% / 51.6% | 0.605 | 0 | 0.13 / 0.19 | $84.42 |
| 500x+ | 42 | $0.00136 | 53.8% / 56.1% | 0.466 | 0 | 0.03 / 0.05 | $63.07 |

- **Fair value lost to the floor.** `A/P` is the share of fair value each dollar buys at the ask. At 100x+, $147.49 bought about 0.16 expected wins.
- **The floor model is useful below 500x and weak above.** The 500x+ fills scatter widely: the CLA-302 `1/f` cap and the sub-cent tick grid (CLA-177) dominate there.
- **This is also the GB-145 F1/F5 answer.** "Full odds" and "tick immaterial" hold below 5x and fail progressively above it.

### 5.4 Ticket forecasts: no uniform haircut (new X8)

| Ticket forecast (397–398 tickets, 7 wins) | Expected wins | Brier | Log loss | P(wins ≤ 7) |
|---|---|---|---|---|
| `Π ask` | 14.66 | 0.016938 | −23.160 | 0.0079 |
| `Π p_adj` (CLA-456 class shrink, walk-forward) | 14.66 | 0.016929 | −23.144 | — |
| `Π ask · r_d^n`, `r_d` = trailing unique-leg `Σy/Σa` | 14.86 | 0.016927 | −23.243 | 0.0065 |
| In-sample uniform 0.986 per leg (CLA-456 §3.2) | 12.17 | — | — | 0.047 |

- **The trailing unique-leg ratio is essentially 1.** Month means of `r_d` are 0.997 (Oct), 1.002 (Nov) and 1.002 (Dec). So a walk-forward uniform haircut cannot exist.
- **The in-sample 0.986 is a ticket-leg-weighted number.** It "explains" the shortfall only because it was measured on the same reused legs.
- **The class shrink moves Brier by 0.00001,** because its downward `*PROT` adjustment is offset by NCAAB's wrong-signed upward one (CLA-456 §5).

**X8 rule.** The ticket win probability is `Π p_leg`, with `p_leg = min(mid, p_adj)` per leg and no uniform per-leg factor. Ticket-level miscalibration is diagnosed by class (§4), not corrected by a global factor.

### 5.5 X5 `*PROT` YES 85–96c gate: confirmed

All 5 December dates are under the ask (table in §0). The only two earlier legs, on Nov 10 and Nov 27, both hit. A sign test on the 5 dates gives a one-sided p of 1/32. The class conditional kill is 19 against 15.1 (z = 2.76). Every date sits inside the Dec 16–26 `*PROT` regime, so the regime-break question from CLA-394 still applies: the gate must be re-estimated, not frozen.

### 5.6 X4 (same-game) and X6 (quote logging)

No new data. §3.1's var-z by same-game share (1.12 against 1.20) adds one more piece of evidence that same-game structure does not clump misses. X4 stands: no same-game hit-rate veto. X6 stands: without multi-quote logs, F3/F4 maker behaviour cannot be post-mortemed.

---

## 6. Which fixes would have raised ticket hit rates? (revised ranking)

| Fix | Status after this follow-through | Missed legs removed | Passed-winner cost | Evidence |
|---|---|---|---|---|
| **X3** shortest leg set reaching the rung after the floor | **Strongest** | Indirect (fewer legs) | Lower posted multiple at the same rung | `A/P` 0.47–0.61 at 100x+; 0 wins on $282.56 above 5x |
| **X7** (new) ticket lint: block NCAAB, `*PROT` YES <96c and standard YES ≥ 97c legs | **Adopt as a lint; it encodes existing rules** | 37 tickets' kept legs all hit, against 27.15 expected | Both winners kept; multiple loss small (CLA-456 R2c $0.16) | Unflagged 5 vs 7.52 (P 0.18); flagged 2 vs 7.23 (P 0.010) |
| **X5** `*PROT` 85–96c gate | Confirmed, re-estimate nightly | 19 kills vs 15.1 | 1,551 hits (CLA-456 R3) | 5 of 5 dates −4.1 to −7.0 pp |
| **X2** reuse cap | Variance control only | 24 tickets vs 21.9 exp | 1 winner at risk; binds on 184 tickets | Gradient vanishes within class |
| **X8** (new) no uniform per-leg haircut | Adopt for ticket forecasts | — | — | Trailing `r` ≈ 1.00; walk-forward Brier worse |
| X4 no same-game veto | Unchanged | — | — | var z 1.12 vs 1.20 |
| **X1** `Beta(19, 1)` near-certain prior | **Drop** | 7 misses | 193 hits | Brier −0.00034; 71% rejected |

---

## 7. Exact feature definitions and thresholds (revised)

Everything is computed at placement time from information dated strictly before the slate.

- `stage`, `cls`, `trail_n`, `trail_gap`, `p_adj`, `gate_on`: as CLA-456 §7, unchanged.
- **Seat probability:** `p_seat = min(mid, p_adj)`. The `p_nc` term is removed (§5.1). Optional shadow-only field: `p_v2 = clip(ask + (h − Σa)/(n + 20), 0.5, 0.995)` for classes at 97c+.
- **κ:** `κ = ln(p_seat)/ln(ask)`; candidate if `κ ≤ 1.25`; rank lowest first. At 97c+ also log `κ_ask = ln(ask)/ln(ask) = 1` beside it, so the half-spread effect stays visible.
- **X7 flagged-class lint**, evaluated per ticket. The ticket fails if any leg has:
  1. `sport == NCAAB` (live exclusion);
  2. `*PROT` YES with `ask < 0.96`;
  3. a non-PROT YES player prop (any ask), which the `*PROT` mandate already bans; standard YES ≥ 97c is the post-mortem case.

  Output: `lint_flags` (list), `lint_pass` (bool).
- **X2 reuse:** `reuse_slate(leg)` = count of earlier tickets on this slate holding `[market, side]`, plus 1. `reuse_wave` is the same within the wave; a new wave starts after a 20-minute gap between consecutive placements. `cap_hit = reuse_slate > 3 or reuse_wave > 2`. Soft exemption: `trail_n(cls) ≥ 200 and trail_gap(cls) ≥ 0`. On a cap hit, switch to a different player; never a tighter rung on the same player.
- **Pool depth (new):** `pool_depth = number of distinct candidate legs with seat_ok and ask ≥ the rung's floor price, at wave start`. Shadow X2 only where `pool_depth ≥ 3 · n_legs · tickets_in_wave`.
- **X3:** `f_wf` = median of `P − A` over earlier-date fills posted at 20x+ (n ≥ 10). Otherwise as CLA-456 §7. Also log `A_over_P_pred = A/(A + f_wf)`. Reject a ticket whose `A_over_P_pred < 0.60` (about the 100x+ region) unless Blaine has asked for that rung explicitly.
- **X8:** `p_ticket = Π p_seat`; no global per-leg factor.

---

## 8. Prototype Python (unexecuted)

`python3` is refused in this runner, so this code was **not run**. The jq programs in `CLA-488_scripts/README.md` are the reference implementation. It extends the CLA-456 `cla456_shadow.py` prototype and never places, quotes or reads a database.

```python
# cla488_shadow.py  (prototype, research only)
import math
from collections import defaultdict, Counter

WAVE_GAP_S = 1200
REUSE_SLATE_CAP, REUSE_WAVE_CAP = 3, 2
SOFT_EXEMPT_N, SOFT_EXEMPT_GAP = 200, 0.0
KAPPA_MAX = 1.25
MIN_A_OVER_P = 0.60

def lint_flags(leg):
    """X7: rules that already exist live, applied per leg."""
    f = []
    if leg["sport"] == "NCAAB":
        f.append("NCAAB_EXCLUDED")
    is_prop = leg["is_player_prop"]
    prot = "PROT" in leg["series"]
    if is_prop and leg["side"] == "yes" and not prot:
        f.append("YES_PROP_NOT_PROT")              # *PROT mandate
    if is_prop and leg["side"] == "yes" and prot and leg["ask"] < 0.96:
        f.append("PROT_YES_UNDER_96C")
    return f

def seat(leg, trail, mid):
    """X1 removed: p_seat = min(mid, p_adj). p_v2 is logged only."""
    c = trail.cls(leg)
    p_adj, gate_on = trail.p_adj(c, leg["ask"])
    p_seat = min(mid if mid is not None else leg["ask"], p_adj)
    out = {"cls": c, "p_adj": p_adj, "p_seat": p_seat, "gate_on": gate_on,
           "kappa": math.log(p_seat) / math.log(leg["ask"])}
    if leg["ask"] >= 0.97:
        n, h, sa = trail.n[c], trail.hits[c], trail.ask_sum[c]
        out["p_v2"] = min(max(leg["ask"] + (h - sa) / (n + 20), 0.5), 0.995)
    out["seat_ok"] = out["kappa"] <= KAPPA_MAX and not gate_on
    return out

class ReuseTracker:
    """X2: causal reuse counts within slate and wave."""
    def __init__(self):
        self.slate = Counter(); self.wave = Counter(); self.last_t = None
    def new_ticket(self, t):
        if self.last_t is not None and t - self.last_t > WAVE_GAP_S:
            self.wave = Counter()
        self.last_t = t
    def check(self, key, cls_n, cls_gap):
        rs, rw = self.slate[key] + 1, self.wave[key] + 1
        exempt = cls_n >= SOFT_EXEMPT_N and cls_gap >= SOFT_EXEMPT_GAP
        return rs, rw, (rs > REUSE_SLATE_CAP or rw > REUSE_WAVE_CAP) and not exempt
    def commit(self, keys):
        for k in keys:
            self.slate[k] += 1; self.wave[k] += 1

def ticket_row(legs, seats, f_wf, target):
    A = math.prod(l["ask"] for l in legs)
    P_pred = A + f_wf
    flags = sorted({f for l in legs for f in lint_flags(l)})
    return {"n_legs": len(legs), "A": A, "f_wf": f_wf, "P_pred": P_pred,
            "A_over_P_pred": A / P_pred,
            "p_ticket": math.prod(s["p_seat"] for s in seats),    # X8: no global haircut
            "lint_flags": flags, "lint_pass": not flags,
            "floor_ok": A / P_pred >= MIN_A_OVER_P, "target": target}

def flagged_split_report(graded_tickets):
    """Nightly post-mortem: wins vs sum(A) for lint-pass and lint-fail tickets, exact tail."""
    def pb_cdf(ps, k):
        dist = [1.0]
        for p in ps:
            dist = [(dist[i] if i < len(dist) else 0) * (1 - p) + (dist[i-1] * p if i > 0 else 0)
                    for i in range(len(dist) + 1)]
        return sum(dist[:k + 1])
    out = {}
    for grp in (True, False):
        T = [t for t in graded_tickets if t["lint_pass"] is grp]
        w = sum(t["won"] for t in T)
        out[grp] = {"n": len(T), "wins": w, "exp": sum(t["A"] for t in T),
                    "p_le": pb_cdf([t["A"] for t in T], w)}
    return out
```

---

## 9. Shadow-output schema

Write to `research/claude_architect/reports/CLA-488_scripts/shadow/<slate_date>_{legs,tickets}.jsonl`. These are research files; the live placer reads neither. The schema extends CLA-456 §9 with these fields:

**Leg row (added fields):**

```json
{"p_v2":0.9712,"kappa_ask":1.0,"lint_flags":["PROT_YES_UNDER_96C"],
 "reuse_slate":4,"reuse_wave":2,"cap_hit":true,"cap_exempt":false,"pool_depth":118,
 "shadow_action":"keep|drop|switch_player","reason_codes":["REUSE_SLATE_GT_3"]}
```

**Ticket row (added fields):**

```json
{"A_over_P_pred":0.61,"floor_ok":true,"p_ticket":0.0041,"lint_flags":[],"lint_pass":true,
 "n_cap_hits":0,"wave_id":"2026-12-28_w3"}
```

**Nightly post-mortem row** (`<slate_date>_postmortem.json`, released dates only):

```json
{"slate_date":"2026-12-28","lint_pass":{"n":12,"wins":1,"exp":0.94,"p_le":0.61},
 "lint_fail":{"n":0,"wins":0,"exp":0,"p_le":null},
 "cond_kill_by_class":{"prot_lt96":{"cond_n":0,"killed":0,"exp":0}},
 "reuse_overcap_kills":{"cond_n":0,"killed":0,"exp":0},
 "A_over_P_by_bucket":{"lt5":null,"5_20":0.91}}
```

---

## 10. Promotion criteria

Nothing here goes live without Blaine's explicit yes. X7 and X8 restate rules that are already in force (NCAAB exclusion, the `*PROT` mandate, *PROT YES at 96c+, ask/mid as the leg probability), so they are audit lints for the pre-bet and post-mortem tooling, not new betting rules. Blaine should still see them before any code change.

1. **Paper first.** Score everything on paper tickets and single contracts. The Dec 27+ holdout stays sealed until Blaine releases it; after that, one more untouched slate block is held back.
2. **X3:** over at least 10 released slates, shadow rung plans must keep median `A/P_fill ≥ 0.80` and raise `Σ Π ask` per dollar staked by ≥ 10% against the actual builds, with a date-clustered t ≥ 3.0.
3. **X5:** forward `*PROT` YES 85–96c unique legs must sit under the ask with t ≥ 3.0 over at least 5 new dates. If a forward date comes in at or above the ask with n ≥ 50, re-open the gate (regime break).
4. **X2:** must show a lower slate-level loss concentration (the share of a slate's dead tickets killed by its single most-reused missed leg) at an unchanged mean `Σ Π ask`, and `pool_depth` must support it on ≥ 80% of waves. No hit-rate criterion: X2 is not expected to move the mean.
5. **X7 lint:** over at least 10 released slates, lint-pass tickets must stay within 2 SD of `Σ Π ask` (the test that can fail: a well-calibrated lint-pass group must not drift).
6. **X1 V2 (logging only):** promote only if its Brier gain over the ask reaches t ≥ 3.0 on a forward block of at least 300 unique 97c+ legs. The current estimate is t ≈ 0.1.
7. **Multiple testing:** this brief adds 17 versions to the ledger (below). With CLA-456's 12, the Bonferroni bar for this family is two-sided α = 0.05/29, |z| ≥ 3.15. The only in-sample statistic above it is the standard YES ≥ 97c conditional kill (z = 5.39), and that class is already gone.

**Multiple-testing ledger entries (17):**
- P3: class-shrunk ticket product.
- P4: conditional kill for 8 testable classes.
- P5: reuse gradient (1 family).
- P6: X1 V1 and V2.
- P7: walk-forward floor model.
- P9: walk-forward uniform ratio.
- P10: flagged-class split.
- P11: X2 cap replay.
- P12: `*PROT` by-date check.

No threshold was tuned: the caps, the prior, κ ≤ 1.25, the 20-minute wave gap and the class cut-points all come from CLA-456, CLA-394 or CLA-302 and were fixed before this run.

---

## 11. Limitations

- **Tickets share legs,** so the exact ticket-level tails (0.0074, 0.010) overstate significance. §5.2 shows that 24 cap-relevant kills cluster on 6 slates.
- **The flagged-class split is in-sample.** Its classes were defined by earlier briefs (CLA-394, CLA-456) on overlapping data. It is a consistency check on rules already in force, not an out-of-sample discovery.
- **The X2 counterfactual assumes calibrated substitutes at the same ask.** The real builder would pick other legs, and §5.2 shows that matters only if the substitutes come from flagged classes.
- **X3's floor estimate rests on 158 tickets** with fill prices, and the walk-forward model is weak at 500x+.
- **The `*PROT` result is one regime** (5 dates, Dec 21–26).
- **Dabble.** There are no Dabble slips in this table, so this follow-through adds no Dabble evidence. CLA-456's Dabble rule stands: slips stay exactly 16 legs; no same-player pairs (pair correlation +0.369); same-event legs on different players are fine (+0.027); rank by mid (mid ≥ 0.965 hits about 95%, CLA-393). The reuse result transfers as a concentration rule: across several Dabble slips on one slate, apply the same `reuse_slate ≤ 3` cap so one leg cannot sink every slip.
- **F3/F4 maker behaviour** still cannot be tested from fills that log one quote (X6).

### 11.1 Consistency checks against CLA-456

| Quantity | CLA-456 | This run |
|---|---|---|
| Graded tickets / ticket-legs | 561 / 18,202 | same table |
| Wins | 10 | 10 (551 non-cwbb tickets; 7 of them among the 403 fully asked) |
| `*PROT` YES 85–96c, unique | 500 legs, −5.3 pp | 491 legs, −5.4 pp (`prot_yes` class only, by `c7`) |
| Standard YES 97c+ conditional kill | 4 / 0.49 (z 5.39) | 4 / 0.49 (z 5.39) on 403 tickets |
| Giannis 8+ reb `*PROT` killed tickets on Dec 25 | 4 | 4 in the cap replay (3 single-miss plus 1 multi-miss over-cap) |

---

## 12. Reproducibility

Programs are in `research/claude_architect/reports/CLA-488_scripts/README.md` (P1–P12). Saved extracts: `tix_priced.jsonl` (403 tickets) and `short_tix.json` (57 short tickets with every miss). Inputs are `CLA-206_scripts/tl2.jsonl` and `CLA-456_scripts/wf_gate_rows.jsonl`. No SQLite file was opened.
