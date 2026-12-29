# CLA-451 — Failure-mode and post-mortem review: 2. Booster-leg counts

Claude Architect, Worker 7. Written December 27, 2026, about 10:50 PM PT. Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. No result for a game dated December 27, 2026 or later was read: every graded row stops at slate date December 26.

Personas: **Devon** built the counterfactuals and the prototype. **Maya** red-teamed each one (sections 5.3 and 7). **Sora** looked for an angle nobody had tested and found the same-game pair dependence in section 4.

Scope: the six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). NCAAB is reported separately because it is retired from live tickets. MLB has only 9 placed legs, all moneylines, so it says nothing about boosters.

---

## 0. Summary

**Question.** Did the number of booster legs on our real Kalshi tickets, or the kind of booster, cause tickets to lose? Which fixes would have raised ticket hit rates without just shrinking the multiplier?

**Data.** 561 settled real tickets, Sep 23 – Dec 26 (67 slates, 18,202 ticket-legs). 413 have an ask on every leg. Booster = a game total, team total or spread leg (GB-145 section 2 class `TAIL`): 3,216 ticket-legs (17.7%) on 293 tickets. A fully priced ticket carried 6.3 boosters on average (5.4 before December, 6.8 in December).

**Findings, most important first:**

1. **Booster count is not a failure mode on its own.** Outside NCAAB, boosters hit at their ask whether a ticket carried 1–5 of them (+1.2 pp, SE 3.7), 6–10 (+3.7, SE 2.2) or 11 or more (−0.4, SE 1.7). The all-sport 11+ deficit (−3.1 pp, SE 1.2) comes entirely from NCAAB legs, 842 of the 1,869 in that bucket. Capping the booster count only turns down the multiplier. It does not fix calibration.
2. **The losing boosters were NCAAB totals.** Measured as misses above what the asks implied, per unit of log multiplier: NCAAB total NO +0.89 (+25 excess misses), NCAAB total YES +0.45 (+32). Every core-5 booster family was close to fair or better. This supports the existing NCAAB retirement.
3. **Core-5 alt-spread NO under 90c is the one weak core-5 family.** On unique legs it ran −3.4 pp before December (SE 3.6, n 94) and −5.6 pp in December (SE 3.9, n 119). The direction held out of sample, but the forward t is 1.4, so it does not qualify for promotion. Core-5 total NO, by contrast, was +7.2 pp in December under 90c (SE 1.9, n 96).
4. **Sora's finding: two boosters from the same game miss together.** There were 608 unique core-5 same-game booster pairs. Both legs missed in 33 of them, against 15.2 if the legs were independent (2.2x; slate-clustered excess +17.8, SE 9.1, z 1.96, 21 slates). It held forward: 22 vs 9.2 before December, 11 vs 6.0 in December. The chance that at least one leg missed was fair (169 vs 169.6), so each leg is priced right but the misses cluster. That is harmless on an all-or-nothing ticket and harmful on a one-miss-allowed (Protected Picks) ticket. The worst pattern is "favourite does not win by X" NO paired with "underdog scores Y+" YES: 9 double misses against 1.6 expected. Both legs are bets that the underdog stays close, so one blowout kills both.
5. **The biggest ticket killer on the same tickets is not a booster.** It is `*PROT` YES floors under 96c: +129 excess misses, 0.54 per log-unit. That is 2.3x the worst core-5 booster family. In December, dropping only those floors moved clean tickets from 2 (8.0 predicted) to 28 (21.3 predicted).
6. **Two-sided ticket replay** of the recommended advisory set (drop `*PROT` YES under 96c, no NCAAB boosters, at most one booster per game, no core-5 spread NO under 90c), on 413 priced tickets:
   - Clean tickets: 7 → 51 (45.0 predicted).
   - Tickets with at most one miss: 43 → 108 (98.2 predicted).
   - The cost is the multiplier: mean −ln multiplier 5.43 → 4.17, so the geometric-mean multiplier is about ×3.5 smaller.
   - Most of the clean-ticket gain is the mechanical effect of fewer legs. Only the ≤1-miss count edges above its prediction, by about 4 tickets, which is within noise.
   - The ticket-calibration ratio (realised clean ÷ predicted clean) goes from 0.47 to 1.13.
7. **Rejected, and why:**
   - A 90c floor on every booster reversed out of sample: total NO under 90c went from −8.1 pp before December to +7.2 in December. It would have discarded 96 December legs that hit 90.6% at 83.5c.
   - Spread YES (+16.1 pp before December) reversed to −2.5.
   - Booster reuse was null: core-5 boosters on one ticket and on several tickets both ran +0.5 to +0.9 pp.
   - Dabble: the number of "less" legs per slip did not affect accuracy. Dabble slips hold no game-line boosters.
8. **Flag for Blaine.** None of the 2,284 rows in `data/real_kalshi_combos.jsonl` is in the `KXMVECROSSCATEGORY-1MISS-R` (Protected Picks, one leg may miss) collection. If "Protected Picks always on" means that collection, then as of Dec 26 the placed tickets were all-or-nothing. If it means `*PROT` markets on YES props, the ledger complies. This report gives both views: "clean" means all legs hit, and "≤1 miss" means the ticket would have paid under the one-miss collection. I do not resolve this; it is Blaine's call.

**Nothing here is promotable today.** The one fix with a forward t of 3.0 or more is the `*PROT` 96c floor, which belongs to earlier briefs (CLA-394/396/424). The two booster rules, GC1 (game cap) and W1 (spread NO floor), are shadow-only with explicit promotion tests (section 8).

---

## 1. Data and method

| Source | Content | Rows |
|---|---|---:|
| `research/claude_architect/reports/CLA-206_scripts/tl2.jsonl` | Real ticket-legs from `CLA-175_scripts/tl.jsonl`, graded, with class `cls` (ML, NO_CEIL, PROT_YES, TAIL, YES_PROP) and `c7` | 18,202 / 561 tickets |
| `research/claude_architect/reports/CLA-088_scripts/legs_all.jsonl` | Dabble slip legs, graded (NBA, NFL, NHL) | 1,425 |
| `data/real_kalshi_combos.jsonl` | Read only to count collection tickers (no `1MISS`) | 2,284 |
| `research/discovery/all_sport_booster_universe.md` | GB-145 booster definition and series list | — |

- **Booster.** `cls == "TAIL"`: series containing TOTAL, TEAMTOTAL or SPREAD and not `*PROT`. Family = `{game_total, team_total, spread}` × side. Player NO ceilings (`NO_CEIL`) are not boosters under the standing orders.
- **Leg probability.** The ask at placement (`a`). Earlier briefs (CLA-103, 184, 274) found the mid or ask is the calibrated leg probability, and no model column beats it. Brier is reported at the ask.
- **Ticket prediction.** Poisson-binomial over the leg asks gives P(clean) and P(≤1 miss), assuming independent legs. Section 4 shows this assumption is the weak point.
- **Walk-forward.** The training window is Sep 23 – Nov 30 (160 priced tickets) and the test window is Dec 1–26 (253). Rules are named from the training window and judged on the test window. No parameter was fitted on December.
- **Uncertainty.** Standard errors are clustered by slate date, SE = sqrt(Σ_s (r_s − gap·n_s)²) / N. For leg families, unique legs are the first ticket-leg per (slate, market). This avoids counting one leg once per copy.
- **Tooling.** `python3` was refused in this runner, so every number comes from inline `jq` (programs P1–P5 in `CLA-451_scripts/README.md`). The Python port is unexecuted.

---

## 2. Ticket outcomes by booster count

All 561 tickets. "1 miss" counts tickets with exactly one missed leg. The last three columns cover fully priced tickets only.

| Boosters on ticket | Tickets | Clean | 1 miss | Mean legs | Mean boosters | Mean misses | Booster misses | Priced | Exp. misses at ask | Realised misses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 268 | 7 | 26 | 31.6 | 0 | 5.25 | 0 | 189 | 4.77 | 4.90 |
| 1–2 | 33 | 1 | 3 | 24.1 | 1.5 | 5.27 | 10 | 21 | 4.57 | 5.19 |
| 3–5 | 59 | 1 | 2 | 26.5 | 4.2 | 5.19 | 53 | 47 | 4.13 | 4.89 |
| 6–10 | 84 | 1 | 5 | 32.9 | 8.2 | 5.24 | 114 | 63 | 4.83 | 5.19 |
| 11+ | 117 | 0 | 4 | 39.5 | 19.0 | 6.55 | 449 | 93 | 5.45 | 6.41 |
| **All** | **561** | **10** | **40** | **32.4** | — | **5.52** | **626** | 413 | — | — |

The 11+ bucket is the only one where realised misses clearly exceed expected (+0.96 per ticket). Section 3 traces that to NCAAB. Every bucket loses on its sheer leg count: a 32-leg ticket at a mean ask of about 0.86 has a clean probability near 1%.

### 2.1 Booster gap by ticket booster count, core 5 only (ticket-legs, priced)

| Boosters on ticket | Legs | Hit | Ask | Gap (pp) | SE | Slates | Brier at ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1–5 | 140 | 82.1 | 81.0 | +1.2 | 3.7 | 15 | 0.1348 |
| 6–10 | 332 | 86.1 | 82.4 | +3.7 | 2.2 | 16 | 0.1104 |
| 11+ | 1,027 | 83.0 | 83.4 | −0.4 | 1.7 | 18 | 0.1345 |

There is no decline as more boosters are added. The idea that "the more boosters we add, the worse filler we use" is not supported outside NCAAB.

---

## 3. Which boosters fail

### 3.1 Excess misses per unit of multiplier, all priced ticket-legs (P2)

"Excess" = realised misses − Σ(1 − ask). "Per log-unit" divides by Σ(−ln ask), the multiplier the class bought. A fair class scores 0. A class scoring above 0 buys multiplier at a worse rate than a fair leg.

| Class / family | Legs | Expected misses | Realised | Excess | Log-units | Excess per log-unit |
|---|---:|---:|---:|---:|---:|---:|
| `*PROT` YES floor | 2,222 | 221 | 350 | **+129** | 238 | **+0.54** |
| NCAAB total NO | 250 | 27 | 52 | +25 | 29 | **+0.89** |
| NCAAB total YES | 408 | 64 | 96 | +32 | 72 | +0.45 |
| Core-5 spread NO | 418 | 66 | 83 | +17 | 73 | +0.23 |
| Player NO ceiling | 6,541 | 833 | 852 | +19 | 918 | +0.02 |
| Standard YES prop | 3,111 | 520 | 530 | +10 | 605 | +0.02 |
| Core-5 total YES (game + team) | 651 | 114 | 106 | −8 | 130 | −0.06 |
| Moneyline | 211 | 40 | 32 | −8 | 47 | −0.17 |
| Core-5 total NO (game + team) | 351 | 50 | 40 | −10 | 56 | −0.18 |
| NCAAB spread NO | 376 | 47 | 37 | −10 | 51 | −0.19 |
| Core-5 spread YES | 79 | 25 | 17 | −8 | 32 | −0.26 |
| NCAAB spread YES | 72 | 13 | 7 | −6 | 16 | −0.41 |

Booster misses were 626 of 3,094 ticket misses (20.2%), on 17.7% of legs. NCAAB totals account for 57 excess misses and core-5 spread NO for 17. Core-5 totals were better than fair.

### 3.2 Unique booster legs: family × period × band (P3, walk-forward view)

Core 5 (NBA, NFL, NHL, NCAAF; no MLB boosters were placed):

| Family | Window | Ask band | Unique legs | Hit % | Ask % | Gap (pp) | SE | Slates | Brier at ask |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| spread NO | train (Sep–Nov) | <90c | 94 | 77.7 | 81.1 | −3.4 | 3.6 | 7 | 0.1746 |
| spread NO | **test (Dec)** | <90c | 119 | 77.3 | 82.9 | **−5.6** | 3.9 | 9 | 0.1772 |
| spread NO | train | 90c+ | 16 | 87.5 | 91.0 | −3.5 | 5.0 | 3 | 0.1096 |
| spread NO | test | 90c+ | 28 | 92.9 | 92.5 | +0.3 | 4.1 | 7 | 0.0680 |
| total NO | train | <90c | 62 | 72.6 | 80.6 | −8.1 | 9.1 | 7 | 0.1977 |
| total NO | **test** | <90c | 96 | 90.6 | 83.5 | **+7.2** | 1.9 | 9 | 0.0867 |
| total NO | train | 90c+ | 8 | 100 | 93.4 | +6.6 | 0.6 | 3 | 0.0046 |
| total NO | test | 90c+ | 44 | 97.7 | 92.3 | +5.5 | 2.2 | 7 | 0.0258 |
| total YES | train | <90c | 243 | 79.0 | 77.7 | +1.3 | 3.1 | 14 | 0.1517 |
| total YES | test | <90c | 70 | 84.3 | 83.7 | +0.6 | 4.4 | 7 | 0.1283 |
| total YES | train | 90c+ | 91 | 94.5 | 92.8 | +1.7 | 2.6 | 11 | 0.0523 |
| total YES | test | 90c+ | 23 | 87.0 | 92.0 | −5.1 | 5.6 | 5 | 0.1136 |
| spread YES | train | <90c | 54 | 79.6 | 63.5 | +16.1 | 4.3 | 9 | 0.1933 |
| spread YES | test | <90c | 13 | 76.9 | 79.5 | −2.5 | 10.1 | 6 | 0.1564 |

Pooled, core 5: spread NO 257 legs, 79.8% vs 83.8 (−4.0, SE 2.6, Brier 0.160); total NO 210, 87.1% vs 84.8 (+2.3, SE 3.2, Brier 0.104); total YES 427, 83.6% vs 82.7 (+0.9, SE 1.9); spread YES 70, 78.6% vs 67.8 (+10.8, SE 5.6).

NCAAB (retired from live, kept for research): total NO 93, 82.8% vs 87.9 (−5.1, SE 6.1); total YES 243, 77.0% vs 84.2 (−7.2, SE 6.7); spread NO 224, 86.2% vs 87.2 (−1.0, SE 2.2); spread YES 57, 87.7% vs 80.7 (+7.1).

By sport (ticket-legs), core-5 spread NO is negative everywhere it was used: NBA −2.5 pp (SE 4.0, n 237), NHL −5.7 (SE 6.8, n 150), NFL −3.8 (n 18). NBA game-total NO was +4.7 (SE 2.6, n 130), and NHL game-total NO −0.4 (SE 4.3, n 132). This matches CLA-298 on its own unique-leg count: alt-spread NO −4.8 pp, tail-total NO +6.6 pp.

### 3.3 Reuse of one booster across tickets

| Group (priced, unique per slate) | Legs | Hit % | Ask % | Gap (pp) |
|---|---:|---:|---:|---:|
| Core 5, on one ticket | 604 | 82.3 | 81.8 | +0.5 |
| Core 5, on 2+ tickets | 360 | 84.2 | 83.2 | +0.9 |
| NCAAB, on one ticket | 397 | 81.1 | 84.9 | −3.8 |
| NCAAB, on 2+ tickets | 220 | 84.1 | 86.7 | −2.6 |

Reuse is not a booster-quality problem. It is an exposure problem: one missed leg costs every ticket that holds it. The worst single booster misses were all NCAAB totals on Dec 11 (UNI-UCI 168 on 10 tickets; LAMOR-ST 190 and WYO-CSU 172 on 9 each), plus NHL CAR-VGK VGK3 spread NO on 7 tickets on Dec 21. The existing two-copies-per-wave cap (CLA-305) already addresses this.

---

## 4. Same-game booster pairs (Sora's angle)

Every pair of core-5 boosters from the same game on the same ticket, unique by slate and pair (P4):

| Group | Unique pairs | Both missed | Expected if independent | At least one missed | Expected |
|---|---:|---:|---:|---:|---:|
| All | 608 | **33** | 15.2 | 169 | 169.6 |
| Train (Sep–Nov) | 286 | 22 | 9.2 | — | — |
| Test (Dec) | 322 | 11 | 6.0 | — | — |
| NBA | 484 | 26 | 12.1 | — | — |
| NHL | 91 | 6 | 2.7 | — | — |
| NFL / NCAAF | 11 / 22 | 1 / 0 | 0.2 / 0.2 | — | — |

Slate-clustered excess is +17.8 double misses (SE 9.1, z 1.96, 21 slates).

By pair family:

| Pair family | Pairs | Both missed | Expected |
|---|---:|---:|---:|
| game total NO + spread NO | 135 | 5 | 3.6 |
| game total YES + spread NO | 77 | 2 | 1.6 |
| **spread NO + team total YES** | 72 | **9** | 1.6 |
| game total YES + team total YES | 53 | 5 | 1.4 |
| spread NO + team total NO | 53 | 2 | 1.1 |
| team total YES + team total YES | 49 | 3 | 1.5 |

**Mechanism.** Typical double misses were NBA ORL@WAS on Nov 28 (ORL by 16 NO plus WAS 101+ YES, on 4 tickets), GSW@SAS on Nov 13 (SAS by 25 NO plus GSW 89+ YES) and DEN@LAL on Dec 23 (DEN 1H by 11 NO plus LAL 113+ YES). Each pair is one game script, "the underdog stays close", sold as two legs. The production gate CoS-104 / BP-90 blocks same-direction GAME/SPREAD stacks, but it does not see SPREAD + TEAMTOTAL or TEAMTOTAL + GAME TOTAL.

**Why this matters for the count question.** The marginal-miss count is fair, so on an all-or-nothing ticket same-game pairs cost nothing: clustered misses slightly raise P(clean). On a one-miss-allowed ticket, a double miss inside one game uses the single allowed miss and then one more. If tickets move to the `1MISS` collection, the booster count that matters is **distinct games with a booster**, not booster legs.

---

## 5. Two-sided counterfactuals

### 5.1 Raw rescue and passed-winner counts (all 561 tickets)

| Counterfactual | Tickets changed |
|---|---:|
| Tickets with at least one booster miss | 213 |
| Drop every booster → ticket becomes clean (all misses were boosters) | 48 |
| Drop every booster → ticket reaches ≤1 miss | 71 (20 in December) |
| Drop only `*PROT` YES legs → ticket reaches ≤1 miss | 35 |
| **Passed winners**: tickets already at ≤1 miss that carried boosters (would lose booster multiplier) | 17 (3 clean) |
| Booster multiplier on those 15 priced passed winners | mean ×7.4, median ×1.83 |

Dropping legs always rescues tickets, so raw rescue counts flatter any veto. The fair test is whether realised outcomes beat the outcomes the remaining asks predict (5.2), and what multiplier was given up.

### 5.2 Ticket replay on 413 fully priced tickets (P5 and variants)

Rule codes:
- **P96**: drop `*PROT` YES under 96c.
- **B**: P96, plus drop NCAAB boosters.
- **W1**: drop core-5 spread NO under 90c.
- **GC1**: keep at most one booster per game (the highest ask). It runs as `G1` in the jq programs. It is not the CLA-394 G1 gate.
- **nob**: drop all boosters.
- **F90**: drop boosters under 90c.
- **b93**: drop boosters under 93c.
- **b90k2**: at most 2 boosters, each at least 90c.

| Window | Rule set | Mean legs | Mean boosters | Clean | Pred. clean | ≤1 miss | Pred. ≤1 | Mean −ln mult |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| All | as placed | 35.3 | 6.3 | 7 | 14.8 | 43 | 43.1 | 5.43 |
| All | nob | 29.1 | 0 | 36 | 43.2 | 91 | 90.3 | 4.33 |
| All | b93 | 30.1 | 1.1 | 30 | 38.2 | 84 | 85.2 | 4.40 |
| All | b90k2 | 29.6 | 0.5 | 31 | 40.5 | 90 | 88.0 | 4.37 |
| All | P96 | — | — | 34 | 29.3 | 71 | 67.7 | 4.87 |
| All | B | 28.1 | 3.6 | 45 | 37.2 | 89 | 83.2 | 4.47 |
| All | B + GC1 | 26.7 | 2.3 | 48 | 43.5 | 100 | 95.9 | 4.22 |
| All | **B + GC1 + W1** | 26.5 | 2.0 | **51** | 45.0 | **108** | 98.2 | 4.17 |
| All | P96 + nob | — | 0 | 73 | 67.3 | 136 | 122.8 | 3.77 |
| Dec | as placed | 39.1 | 6.8 | 2 | 8.0 | 18 | 23.3 | 5.39 |
| Dec | W1 only | 38.4 | — | 2 | 8.3 | 19 | 24.7 | 5.24 |
| Dec | F90 | 35.1 | 2.8 | 5 | 13.4 | 28 | 38.0 | 4.58 |
| Dec | NCAAB boosters off | 34.9 | — | 11 | 15.3 | 34 | 37.9 | 4.76 |
| Dec | P96 | 31.7 | 6.8 | 28 | 21.3 | 44 | 46.4 | 4.51 |
| Dec | B | 27.5 | 2.6 | 37 | 28.7 | 60 | 61.3 | 3.88 |
| Dec | B + GC1 | 26.4 | 1.5 | 40 | 32.6 | 67 | 68.3 | 3.72 |
| Dec | **B + GC1 + W1** | 26.2 | 1.2 | **43** | 33.6 | **73** | 69.7 | 3.66 |
| Dec | P96 + core-5 totals only | 26.5 | 1.6 | 40 | 31.7 | 69 | 66.8 | 3.70 |
| Dec | P96 + nob | 24.9 | 0 | 44 | 40.8 | 77 | 76.7 | 3.48 |
| Train | as placed | 29.3 | 5.4 | 5 | 6.8 | 25 | 19.8 | 5.51 |
| Train | B | 28.9 | 5.2 | 8 | 8.5 | 29 | 21.9 | 5.41 |
| Train | B + GC1 | 27.1 | 3.4 | 8 | 10.8 | 33 | 27.6 | 5.00 |
| Train | B + GC1 + W1 | 26.9 | 3.2 | 8 | 11.4 | 35 | 28.5 | 4.97 |
| Train | P96 + nob | 23.8 | 0 | 29 | 26.5 | 59 | 46.1 | 4.23 |

Booster count-cap grid (keep the K highest-ask boosters; all 413 tickets): K = all: 7 clean / 43 with ≤1 miss; K 0: 36 / 91; K 1: 35 / 87; K 2: 23 / 82; K 3: 19 / 77; K 5: 15 / 67. The same order holds in both windows. Every cut in K buys clean probability at its fair rate and gives up multiplier, so the cap is a sizing dial, not a fix.

How to read the table:
- **Realised clean ÷ predicted clean** measures ticket calibration. It is 0.47 as placed, 0.83 with no boosters but `*PROT` under 96c kept, 1.21 under B, and 1.13 under B + GC1 + W1. The as-placed shortfall is mostly NCAAB boosters plus `*PROT` under 96c, not booster count.
- **December, after P96.** Keeping core-5 boosters (B) gives 37 clean against 28.7 predicted and 60 with ≤1 miss against 61.3. Core-5 boosters are fair passengers at the ticket level.
- **Multiplier cost of GC1 + W1 on top of B.** Mean −ln falls by 0.30 across all tickets (×1.35 less multiplier). It adds 6 clean tickets (+7.8 predicted from the composition change) and 19 with ≤1 miss (+15.0 predicted). The clean gain is entirely the expected mechanical one. About 4 tickets of the ≤1-miss gain go beyond what the asks predict, which matches the pair dependence in section 4.

### 5.3 Maya's red-team notes on the replay

- Leg removal is not leg substitution. A live builder would refill the multiplier with other legs. The rows above therefore give an upper bound on hit-rate gain and a lower bound on multiplier. The honest form of each rule is "swap to an equal-multiplier leg from a better family" (section 6).
- `*PROT` YES has priced legs on only 7 slates. Its SE of 0.8 pp rests on few clusters. The 96c finding stands on CLA-394/396/424 as well, not on this sample alone.
- The ≤1-miss column is hypothetical: no placed ticket was in the `1MISS` collection, and that collection pays a lower multiplier than the all-or-nothing one. GB-145 RFQs did not price that difference.
- About 30 ticket-level rule sets and about 35 leg cells were examined (about 65 looks). At that count a Bonferroni-style bar is |z| ≈ 3.4. No booster finding here reaches it.

---

## 6. Fixes, ranked by impact on winning each leg

| # | Fix | Evidence | Status |
|---|---|---|---|
| F1 | Keep `*PROT` YES floors at 96c+ and switch players instead of lowering the threshold | +129 excess misses, 0.54 per log-unit; Dec clean 2 → 28 | From earlier briefs; already in the gate lineage (CLA-394). Not new here |
| F2 | Keep NCAAB boosters off live tickets | +57 excess misses from NCAAB totals; 11+ bucket deficit is NCAAB | Confirms the current rule |
| F3 | **GC1**: at most one booster per game on any ticket that allows a miss; on all-or-nothing tickets, advisory only | 33 vs 15.2 double misses (z 1.96), forward 11 vs 6.0 | Shadow; promotion test in 8 |
| F4 | **W1**: core-5 alt-spread NO under 90c → swap to a core-5 total NO at 85c+ or to another game, at equal −ln ask | −3.4 pp train, −5.6 pp test (t 1.4) | Shadow; promotion test in 8 |
| F5 | Count distinct booster *games*, not booster legs, when sizing a protected ticket | Follows from F3 | Spec only |
| — | Booster floor at 90c on totals | Reversed forward (−8.1 → +7.2) | **Rejected** |
| — | Booster count cap K | Fair-rate trade, null calibration | **Rejected as a fix**; keep as a sizing dial |
| — | Reuse cap specific to boosters | Null (+0.5 vs +0.9) | **Rejected**; the CLA-305 two-per-wave cap covers exposure |
| — | Dabble booster-count rule | Leg hit rate 62.5 / 60.5 / 67.9 / 63.2% for 0–8 / 9–12 / 13–14 / 15–16 "less" legs per slip (72 slips) | **Null**; Dabble 16-leg slips have no game-line boosters |

### 6.1 Exact feature definitions

- `is_booster` = `cls == "TAIL"`: the series matches `TOTAL|TEAMTOTAL|SPREAD` and does not match `PROT`.
- `booster_family` = (`spread` if `c7 == "spread"` else `total`) + `_` + side, with `_cbb` added when the sport is NCAAB.
- `game_key` = the event code `g` (for example `26DEC21CARVGK`). For MLB, strip the four-digit start time after the date before matching teams (CLA-305 trap).
- `n_booster_games` = count of distinct `game_key` among boosters on the ticket.
- `same_game_booster_pairs` = Σ over games of C(boosters in that game, 2).
- `flag_core5_spread_no_lt90` = `is_booster ∧ sport ≠ NCAAB ∧ c7 == "spread" ∧ side == "no" ∧ ask < 0.90`.
- `flag_prot_yes_lt96` = `cls == "PROT_YES" ∧ ask < 0.96`.
- `p_clean`, `p_le1` = Poisson-binomial over the asks (independence; GC1 exists because this underestimates double misses inside a game).

### 6.2 Pseudocode (builder-side advisory, shadow only)

```
for ticket in candidate_tickets:
    legs = ticket.legs
    flags = []
    for leg in legs:
        if leg.cls == PROT_YES and leg.ask < 0.96: flags.add("prot_yes_below_96c")      # F1
        if is_booster(leg) and leg.sport == NCAAB: flags.add("ncaab_booster_retired")  # F2
        if flag_core5_spread_no_lt90(leg):                                             # F4
            flags.add("core5_spread_no_below_90c")
            suggest swap: best core-5 total NO with ask >= 0.85 on a game not on the ticket,
                          with |(-ln ask_new) - (-ln ask_old)| <= 0.03; else any core-5 booster
                          on a new game; never a tighter rung of the same ladder (switch, do not tighten)
    for game, bs in group(boosters(legs), by=game_key):
        if len(bs) >= 2:
            flags.add("same_game_booster_pair")                                        # F3
            if ticket.collection allows a miss:
                keep max-ask booster, suggest moving the rest to other games
    emit shadow row (6.3); never block, never edit the live ticket
```

The runnable port is `CLA-451_scripts/cla451_booster_count_audit.py` (`audit_ticket`, `apply_rules`, `replay`, `--selftest`). It is unexecuted.

### 6.3 Shadow-output schema (`cla451_booster_count_audit_v1`, one JSON row per ticket)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla451_booster_count_audit_v1` |
| `tk`, `slate` | str | Ticket id, slate date |
| `n_legs`, `n_boosters`, `n_boosters_core5` | int | Counts |
| `booster_families` | list[str] | Families present |
| `same_game_booster_pairs` | int | Section 6.1 |
| `flags` | list[str] | `prot_yes_below_96c`, `ncaab_booster_retired`, `core5_spread_no_below_90c`, `same_game_booster_pair` |
| `dropped_markets` | list[str] | Legs the rule set would remove |
| `n_legs_after` | int | After the rules |
| `priced` | bool | Every leg has an ask |
| `p_clean_at_ask`, `p_le1_at_ask`, `p_clean_after`, `p_le1_after` | float | Poisson-binomial |
| `log_mult_at_ask`, `log_mult_after` | float | Σ −ln ask |
| `rules` | list[str] | Rule set applied |
| `graded`, `misses`, `misses_after` | bool, int, int | Filled only after the owner opens the slate |
| `advisory_only` | bool | Always `true` |

---

## 7. What the post-mortem does not show (Maya)

- **No as-of pool.** Tickets were judged only on legs that were actually placed. The swap targets in F4 were not priced at build time. CLA-298's `asof_quotes.jsonl` can replay them, but that was not done here.
- **Small December pair counts.** There were 11 double misses in December. The direction holds, but one blowout-heavy slate could shift it.
- **The ask is the probability.** These rules move legs between families. They do not claim a model beats the market on any single leg.
- **Holdout.** December 27 and later results are sealed. Section 8 uses them only after Blaine opens them.

---

## 8. Promotion criteria (all must hold; Blaine signs off before any live use)

1. **W1.** On forward unique core-5 spread NO legs under 90c, from the date Blaine opens the holdout: at least 150 legs, gap ≤ −3.0 pp, and slate-clustered t ≤ −3.0. In the same window, the proposed swap family (core-5 total NO at 85c+) must not be negative (gap ≥ 0, n ≥ 150).
2. **GC1.** On forward unique core-5 same-game booster pairs: at least 400 pairs, a double-miss ratio of at least 1.5x independence, and slate-clustered excess t ≥ 3.0. Then a paper test on single-contract `1MISS` tickets must beat the same tickets without GC1 on ≤1-miss rate, with t ≥ 3.0 paired by slate.
3. **Bookkeeping.** Log both rules in the multiple-testing ledger as about 65 looks (section 5.3), and keep one untouched holdout month.
4. **No promotion while** the Protected Picks meaning (section 0, item 8) is unresolved, because GC1's value depends on it.

---

## 9. Files

- `research/claude_architect/reports/CLA-451_scripts/README.md`: programs P1–P5 (bodies run inline), inputs and check values.
- `research/claude_architect/reports/CLA-451_scripts/tickets.jsonl`: 561 per-ticket rows with booster counts and misses by class.
- `research/claude_architect/reports/CLA-451_scripts/cla451_booster_count_audit.py`: stdlib shadow audit with `--selftest`, `--replay`, `--audit`. Not executed.

Related earlier work: CLA-172 / 262 / 305 / 357 (booster counts), CLA-298 (booster engine, exposure ledger), CLA-394 / 396 / 424 (`*PROT` 96c), CLA-106 (ticket-miss attribution), GB-145 (`all_sport_booster_universe.md`).
