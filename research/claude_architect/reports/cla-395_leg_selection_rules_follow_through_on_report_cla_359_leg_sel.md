# CLA-395: Leg-selection rules, follow-through on CLA-359 (by series, Dec 26, tight liquidity)

Claude Architect. Written Dec 27, 2026, about 8:40–9:20 PM PT. Research and spec only. Nothing was placed, quoted or changed in production, and no RFQ was created. No database was opened. Every input row is dated before Dec 27, 2026, and each script asserts it, so the Dec 27+ holdout stays sealed. Scope is the six core sports. NCAAB appears only as an exclusion.

## Executive summary

1. **CLA-359's numbers reproduce exactly.** Protected YES legs under 96¢ ran 639 legs at a −6.16-point gap (game-clustered SE 2.03).
   - **The forward evidence is weaker than CLA-359 says.** Clustering by date instead of by game, R1 is z −1.73 on Dec 20–26 and z −1.43 on Dec 23–26. CLA-359 reported game-clustered z −2.8.
2. **The 96¢ Protected floor is sharp.** Protected legs at 96¢+ went 92 of 92 on Dec 20–26. Below 96¢, they hit about 84% whatever the price from 85¢ to 96¢, so a 93¢ Protected leg is no safer than an 87¢ one.
   - A walk-forward rule re-finds the floor at 95–96¢ without hindsight.
3. **CLA-359's rules, applied as written, cannot build any ladder rung.** Replayed on all 162 graded tickets, they keep 2.1% of legs. On the Dec 20–26 placed-leg pools, the best slate capacity is 12–14x, so 100x, 250x, 500x and 1000x are all unbuildable.
4. **The binding rule is the ban on every player NO ceiling (S2).** The live placer enforces the same ban (`fast_parlay_placer.py:368-370`). Yet those legs hit at their ask: 2,618 legs at 85–98¢ ran +0.6 points (SE 0.6). Only NFL rushing yards and NFL TD NO ceilings look like traps.
   - **The standing order's own wording assumes ceiling legs are used:** "switch to a different player rather than dropping to a tighter rung". **Blaine needs to say which reading he wants.**
5. **With a narrow trap screen (S2′), 100x becomes buildable on 3 of 5 slates and 250x on 1. 500x and 1000x stay out of reach on every slate.**
   - Only kappa ranking (`ln(ask)/ln(p)`) reaches a posted 100x target.
   - Ranking by highest probability fills the per-game slots with 97¢ legs and stalls at 3x. Anchoring with Protected floors first stalls at 27x.
6. **CLA-359's efficiency rule M1 can never pass a same-game leg,** because its 0.92–0.96 credit is always below the 0.97 bar. That silently reduces its 4–6 per-game caps to 1 per game. M1 is downgraded to a logged field.
7. **Dabble:** CLA-359's D3 class floor reversed out of sample (+19.0 points, SE 9.4, 21 legs, Dec 12–25). It is withdrawn. The Dec 12+ `p_est` source under-states hits by 11.9 points (SE 5.5), so no Dabble probability floor can be set on it.

## 1. Decisions for Blaine

| # | Decision | My recommendation | Evidence |
|---|---|---|---|
| 1 | Meaning of "no player NO ceiling traps". Option (a): every player NO is banned, which is today's placer and CLA-359 S2. Option (b): only proven trap classes are banned (S2′) | (b) is consistent with the standing order's "switch players instead of a tighter ceiling rung" clause, and with the data. Under (a), no Kalshi rung of 100x+ is buildable on any Dec 20–26 slate. Until you choose, the placer and these rules stay at (a) | §4.3, §4.5 |
| 2 | R1 (Protected YES under 96¢) | Keep in shadow until the forward test in §10 passes. Note that R1 can only remove legs: if it is wrong, it costs capacity, not hit rate. The 96¢+ arm is 92 of 92 | §4.1 |
| 3 | Kalshi rung ambition | Build 100x only when the L1 capacity gate passes. 250x only on deep slates. Do not build 500x or 1000x under compliant rules, and report "supply short" instead | §4.5, §4.6 |
| 4 | Ranking inside the admitted pool | Rank by kappa = `ln(ask)/ln(p_use)`, not by the safest leg. The placer ranks safest-first (`fast_parlay_placer.py:557`). Proposal only | §4.6 |

Nothing here changes live code. Every rule below is tagged LIVE (already in the placer), SHADOW (log only), PROPOSED (needs your yes) or WITHDRAWN.

## 2. Inputs, method and limits

| Input | Rows | Use |
|---|---|---|
| `CLA-359_scripts/placed_legs_d26.jsonl` | 10,217 contract × side; 6,356 at 80–99¢ from Nov 1 | Every placed-leg number in §4 |
| `CLA-361_scripts/tickets.jsonl` | 162 fully priced, graded tickets, Nov 30 – Dec 26, 5,784 ticket-legs | Ticket lint replay (§4.4) |
| `CLA-088_scripts/legs_u.jsonl` | 1,089 unique Dabble legs; 96 graded NBA/NHL legs from Dec 12–25 | Dabble out-of-sample check (§4.8) |
| `research/live_snipe/fast_parlay_placer.py` (last commit c3203d137, Dec 26 20:48) | — | What production already enforces (§9.3) |

- **Gap** is the hit rate minus the mean price, in points.
- **SE** is reported two ways:
  - game-clustered, as in CLA-359;
  - date-clustered: `sqrt(k/(k−1) · Σ_d (Σ(y−ask))²)/n`.
- **Date clustering matters** because a bad night moves many games at once. With only 4–6 dates, though, the date SE is itself imprecise. I report both and use both in the promotion bar.
- **Placed legs were chosen by the production builder.** Gaps describe those legs, not the whole board. The capacity numbers in §4.5 are a lower bound on what the board offered.
- **No bids are on file for placed legs.** In the builder replay, the mid is assumed to be the ask − 1¢ for lines and props, and the ask − 1.8¢ for Protected legs (the CLA-303 mean). With a constant assumed half-spread, kappa becomes a monotone function of the ask, which pushes selection toward the 85¢ band floor (§4.6 caveat).
- **Every variant tested is in `CLA-395_scripts/multiple_testing_ledger.jsonl`** (23 rows).

## 3. CLA-359 claim audit

| CLA-359 claim or rule | Status after this follow-through | Section |
|---|---|---|
| Series identity is not a selector | **Holds** for standard props and lines. Inside Protected <96¢, series differ (3PT −0.5 vs PTS −10.4) but not significantly; lead only | 4.1 |
| R1: Protected YES <96¢ under-hits (z −2.8 forward) | **Holds in direction.** Date-clustered z is −1.43 on the forward window. A walk-forward re-discovery picks 95–96¢. 96¢+ went 92 of 92 | 4.1 |
| R2: line legs <85¢ under-hit | **Narrowed.** The shortfall is spread NO (80–85¢: −7.9, 92 legs). Game-total NO at 80–85¢ is +0.4 (56 legs) | 4.2 |
| B1: game-total NO needs a 90¢+ ask | **Holds, and production is stricter.** The placer also requires absolute tail lines: NHL ≥ 9.5, NBA ≥ 255.5, NFL ≥ 58.5. NCAAF and MLB totals fail closed (`fast_parlay_placer.py:77`, `:224-238`). Total NO at 85–90¢ ran +8.1 (38 legs): a lead | 4.2 |
| B4: YES Over a low total at 96¢+ | **Conflicts with production.** The placer rejects all YES on game totals and spreads (`:362-363`). Withdrawn | 4.2 |
| S2: never a player NO ceiling | **Not supported by accuracy data.** It is the main reason no rung is buildable. It is also today's placer rule. Decision 1 | 4.3 |
| I1/I3: one leg per player, one rung per ladder | **Holds** (CLA-359 §5 and CLA-362: same-entity correlation 0.166). Not in the placer: its dedupe key is only (ticker, side) (`:499-500`) | 9.3 |
| I6: same-game caps of 4/5/6/6 | **Replaced by 3 per game on every rung.** Capacity work (CLA-363, CLA-377) shows 3 per game is the minimum that reaches 100x; same-game accuracy is roughly independent (CLA-363) | 5.3 |
| M1: f = c·p/ask ≥ 0.97 | **Internally inconsistent.** With same-game c ≤ 0.96, f < 0.97 for every leg. Downgraded to a logged field | 4.7 |
| D3: Dabble SOG-less and threes-less floor 0.70 | **Withdrawn.** It reversed out of sample | 4.8 |
| 1000x needs 30+ games | **Stronger:** no Dec 20–26 slate supports 500x or 1000x under any compliant variant | 4.5 |
| CLA-359 prototype | **Bugs fixed:** p_use crashed on a missing bid; the "neutral release" was not implemented; wave counters were never updated; and so on (F1–F9 in `cla395_leg_rules.py`). The new prototype was executed: `--selftest` PASS | 8 |

## 4. Evidence

### 4.1 The Protected floor (R1)

**Reproduction.** Using CLA-359 Appendix B logic (Dec 20–26, sport ≠ cbb), the numbers are identical:

| Arm | Legs | Hit % | Ask ¢ | Gap | SE game | SE date | z game | z date |
|---|---|---|---|---|---|---|---|---|
| R1 dropped (Protected <96¢) | 639 | 82.2 | 88.3 | −6.16 | 2.03 | 3.57 | −3.03 | −1.73 |
| R2 dropped (line <85¢) | 108 | 77.8 | 81.7 | −3.95 | 4.29 | 4.86 | −0.92 | −0.81 |
| Kept | 1,356 | 90.3 | 90.4 | −0.01 | 0.85 | 0.48 | −0.01 | −0.02 |
| R1 dropped, Dec 23–26 only | 372 | 81.5 | 88.6 | −7.11 | 2.56 | 4.96 | −2.78 | −1.43 |
| Kept, Dec 23–26 only | 928 | 90.4 | 90.3 | +0.14 | 1.03 | 0.72 | +0.14 | +0.19 |

**Fine price bands** (Protected YES, core sports, Dec 20–26):

| Ask band | Legs | Games | Hit % | Ask ¢ | Gap | SE game |
|---|---|---|---|---|---|---|
| 80–85 | 147 | 35 | 74.1 | 82.3 | −8.2 | 4.8 |
| 85–90 | 206 | 37 | 84.0 | 87.0 | −3.1 | 2.3 |
| 90–93 | 165 | 37 | 84.2 | 91.2 | −7.0 | 3.2 |
| 93–95 | 95 | 35 | 85.3 | 93.6 | −8.3 | 4.2 |
| 95–96 | 26 | 16 | 88.5 | 95.0 | −6.6 | 6.6 |
| 96–97 | 27 | 18 | 100.0 | 96.0 | +4.0 | 1.1 |
| 97–98 | 17 | 12 | 100.0 | 97.0 | +3.0 | 1.0 |
| 98–99 | 48 | 20 | 100.0 | 98.5 | +1.5 | 0.4 |

What this means:
- From 85¢ to 96¢ the hit rate barely moves (84.0 → 88.5%) while the ask rises 8 points. In that range, a Protected ask carries almost no information about the hit rate.
- At 96¢+, 92 of 92 hit (mean ask 97.4¢, so 2.4 misses were expected). The rule-of-three upper bound on the miss rate is 3.3%.
- This set overlaps CLA-377's 79 of 79 (Dec 21–26); it is the same data, not a second sample.

**By day, the <96¢ arm missed its ask on 5 of 6 dates.** The exception is Dec 22, at +2.3 on 18 legs. By sport: NBA 574 legs at −5.1 (SE 2.0); NFL 65 legs at −16.0 (SE 9.6).

**By series, under 96¢** (lead only; 7 subgroups):

| Series | Legs | Gap | SE game |
|---|---|---|---|
| KXNBA3PTPROT | 113 | −0.5 | 3.1 |
| KXNBAREBPROT | 200 | −3.4 | 2.5 |
| KXNBAPRAPROT | 33 | −4.7 | 8.0 |
| KXNBAASTPROT | 94 | −6.6 | 4.2 |
| KXNBAPTSPROT | 134 | −10.4 | 4.4 |
| KXNFLRECPROT | 20 | −3.2 | 4.1 |
| KXNFLRECYDSPROT | 27 | −22.2 | 13.9 |

Threes floors under 96¢ look calibrated. Points and NFL receiving yards look worst. The 3PT-vs-pooled difference is about 5.7 points with an SE near 3.7, so it is not a rule. It is the first cell to test once forward data exist.

**Walk-forward re-discovery.** For each test date D, the rule picks the lowest t in {85, 88, 90, 92, 93, 94, 95, 96, 97, 98¢} such that Protected legs at ≥ t on dates before D have a gap ≥ −1.0 point and n ≥ 30.
- t* was 98¢ on Dec 21–23, because history was too short, and 95¢ from Dec 24.
- Scored on D: the dropped arm ran 643 legs at 82.7% against 88.4¢ (−5.7, SE game 1.9, SE date 3.3). The kept arm ran 88 legs at 96.6% against 97.3¢ (−0.7).
- The 95–96¢ legs the walk-forward admitted are where the kept arm's misses were. So 96¢ is the right floor, and it can be found without hindsight.

**The builder's `pcal` does not rescue sub-96¢ legs** (418 Protected legs with `pcal`, 3 dates):
- Brier: ask 0.12652, `pcal` 0.12626, min(`pcal`, ask) 0.12584.
- Under 96¢, `pcal` within 2¢ of the ask: −3.5 (298 legs). `pcal` 2¢+ below the ask: −5.7 (77 legs).
- This agrees with CLA-377: no light or model re-admits Protected legs under 96¢.

### 4.2 Line legs: spread NO and game-total NO behave differently

Core sports, Nov 1 – Dec 26, period lines excluded:

| Side, kind, band | Legs | Hit % | Ask ¢ | Gap | SE game | SE date |
|---|---|---|---|---|---|---|
| NO spread 80–85 | 92 | 73.9 | 81.8 | −7.9 | 4.9 | 5.7 |
| NO spread 85–90 | 62 | 83.9 | 87.5 | −3.7 | 4.7 | 4.9 |
| NO spread 90+ | 43 | 93.0 | 91.9 | +1.1 | 4.0 | 3.1 |
| NO game total 80–85 | 56 | 82.1 | 81.8 | +0.4 | 5.6 | 7.2 |
| NO game total 85–90 | 38 | 94.7 | 86.6 | +8.1 | 4.1 | 4.2 |
| NO game total 90+ | 41 | 97.6 | 92.5 | +5.0 | 2.6 | 3.1 |
| YES game total, all | 122 | 88.5 | 86.9 | +1.6 | 4.4 | 4.4 |
| YES team total 80–85 | 38 | 92.1 | 82.1 | +10.0 | 6.0 | 7.2 |
| YES team total 85–90 | 42 | 83.3 | 87.4 | −4.1 | 5.8 | 5.1 |
| YES team total 90+ | 58 | 93.1 | 92.8 | +0.3 | 4.1 | 4.1 |

NO tails at 90¢+, by sport:
- NBA: 37 of 37 (92.3¢).
- NHL: 94.3% against 92.7¢ (35 legs).
- NFL: 4 of 4.
- NCAAF: 6 of 8 (75.0% against 90.5¢).

Reading:
- The "near the main line" NO shortfall that CLA-359 found is a spread effect. NHL spread NO near the main line is the worst cell (CLA-359: 61.1% against 81.8¢; empty-net margins, CLA-343).
- Game-total NO legs hold up even at 85–90¢. That is a lead (ledger CLA395-06), not a rule, because the placer already requires absolute tail lines for game-total NO.
- CLA-359's B4 (YES Over a low total) is withdrawn, because the placer rejects YES on totals and spreads.

### 4.3 Player NO ceilings: accurate at the ask, banned by the current reading

| Player NO, core sports, Nov 1 – Dec 26 | Legs | Hit % | Ask ¢ | Gap | SE game | SE date |
|---|---|---|---|---|---|---|
| 80–85¢ | 477 | 82.0 | 82.3 | −0.3 | 1.9 | 2.4 |
| 85–98¢ | 2,618 | 91.1 | 90.5 | +0.6 | 0.6 | 0.6 |
| 98¢+ | 76 | 100.0 | 98.4 | +1.6 | 0.4 | 1.5 |
| Train (≤ Dec 19), all bands | 2,248 | 89.4 | 89.1 | +0.4 | 0.7 | 0.8 |
| Test (Dec 20–26), all bands | 923 | 91.2 | 90.5 | +0.8 | 1.1 | 0.6 |

By series at 85–98¢, every series with 20+ legs is within ±2.4 points except three:

| Series | Legs | Gap | Train / test gap |
|---|---|---|---|
| KXNFLRSHYDS | 38 | −5.5 | −0.6 / −17.6 (11 legs) |
| KXNFLTD | 72 | −4.1 | −5.7 / 0.0 |
| KXNHLAST | 67 | −6.7 | −12.7 / +1.6 |

- **The walk-forward trap screen was null.** Flagging a series once its prior shrunk gap reached ≤ −2.5 caught only KXNHLAST, and there were no legs left to score.
- **The trap list S2′ = {NFL rushing yards NO, NFL TD NO}** therefore rests on earlier reports: CLA-321 found rushing NO ceilings 8 points under the ask, and CLA-385 found scorer NO at 3+ −2.6. It is not fitted here.
- **NHL points NO, same team:** 698 pairs had 10 joint misses against 7.5 expected (1.3×, approximate team key). That is weaker than CLA-385's 2.3×. Keep CLA-385's one-per-team cap as a shadow rule.
- **The interpretation question.** CLAUDE.md says "No player NO ceiling traps. Never move to a tighter ceiling rung on the same player when the safer rung is capped; switch players." This brief repeats the switch-player clause. A rule about which ceiling rung to take only makes sense if ceiling legs can be on a ticket. The placer reads it as a total ban (`fast_parlay_placer.py:370`, "player/non-team NO not allowed (fragile NO ceiling)"), and so did CLA-359. The data says the class is calibrated except the trap series. That is Decision 1.

### 4.4 Lint replay on 162 real tickets

The CLA-359 rules were applied to every leg of the 162 graded tickets in `CLA-361_scripts/tickets.jsonl`. Each dropped leg is attributed to the first rule it fails, then I1/I3 (one per entity) and a cap of 3 per game are applied.

| First failed rule | Legs | Hit % | Ask ¢ | Gap | SE game | SE date |
|---|---|---|---|---|---|---|
| S2 player NO ceiling | 2,934 | 86.1 | 86.7 | −0.6 | 1.4 | 0.8 |
| X1 NCAAB | 1,043 | 83.8 | 86.0 | −2.2 | 2.2 | 2.2 |
| S1 standard YES (not `*PROT`) | 810 | 80.1 | 83.1 | −3.0 | 3.4 | 3.9 |
| R1 Protected <96¢ | 614 | 81.1 | 88.1 | −7.0 | 4.6 | 8.4 |
| R2 line <85¢ | 119 | 77.3 | 77.0 | +0.4 | 4.8 | 2.4 |
| B1/B2 line NO 85–90¢ | 102 | 84.3 | 87.1 | −2.8 | 7.3 | 8.9 |
| B4 total YES <96¢ | 35 | 97.1 | 90.7 | +6.5 | 3.8 | 5.2 |
| Kept | 124 | 98.4 | 91.7 | +6.7 | 2.6 | 3.7 |

| Ticket outcome | Strict (CLA-359 as written) | S2 off (player NO 85–97¢ allowed) |
|---|---|---|
| Legs kept per ticket (from 35.7) | 0.8 (2.1%) | 8.0 (22.4%) |
| Kept-leg misses vs expected at ask | 2 vs 10.3 | 113 vs 122.4 |
| Median kept multiplier | 1.0x | 1.6x |
| Tickets whose kept legs reach 20x | 0 | 5 |
| Dec 20–26 tickets (35; 53 legs, 7.6 misses on average) | 1.5 legs kept | 9.0 legs kept; 24 misses vs 27.3 expected |

Reading:
- The real tickets lost on four classes: Protected <96¢ (−7.0), standard YES that broke the standing order (−3.0), NCAAB (−2.2), and spread NO near the main line.
- The player NO ceilings, the largest class by far, hit at their ask.
- Every rule that removes an under-hitting class is pointing the right way. The S2 ban is the only one that removes a calibrated class, and it removes most of the legs.

### 4.5 Slate capacity under each reading

Capacity is the upper bound on ln(posted multiplier) from admitted legs. Per game it takes up to the cap, one leg per entity, lowest asks first. Pools are the placed legs for each date, so this is a lower bound on the board. The build gate L1 (CLA-377) requires capacity ≥ ln(fair) + 0.5, with fair = 140x / 400x / 1,000x / 3,000x for the 100x / 250x / 500x / 1000x rungs.

| Date | Games | Strict S2, cap 3: capacity (x) | S2′, cap 1 | S2′, cap 2 | S2′, cap 3 | Rungs buildable (S2′, cap 3) |
|---|---|---|---|---|---|---|
| Dec 21 | 16 | 4.9 | 8.3 | 49 | 247 | 100x |
| Dec 22 | 3 | 1.2 | 1.6 | 2.4 | 3.4 | none |
| Dec 23 | 15 | 4.7 | 10.8 | 96 | 720 | 100x, 250x |
| Dec 25 | 7 | 2.1 | 2.8 | 6.2 | 12.4 | none |
| Dec 26 | 21 | 14.0 | 13.3 | 81 | 305 | 100x |

The prototype (`cla395_leg_rules.py`) also applies the 97¢ ceiling to non-Protected legs, so its capacities are slightly lower: Dec 21 is 220x, which fails the gate; Dec 23 is 719x; Dec 26 is 260x (§4.6).

- **No variant reaches 500x or 1000x on any slate.**
- **At one leg per game, nothing reaches 100x.** This matches CLA-363 T1 and CLA-377.

### 4.6 Builder replay: ranking decides whether the rung exists

The executed prototype built one ticket per rung on each Dec 20–26 placed-leg pool, with all caps (I1–I6, W1–W3) and the L1 gate. Posted targets are the placer's (220x for the 100x rung, `fast_parlay_placer.py:60`).

| Ranking (S2′ reading) | Dec 21 | Dec 23 | Dec 26 |
|---|---|---|---|
| kappa = ln(ask)/ln(p_use) | gate fails (220x) | **100x built**: 35 legs, posted 234x, 2 misses | 204x posted (target 220): not built |
| Highest p_use (CLA-359 prototype) | gate fails | 3.2x posted after 45 legs | 16x |
| All Protected anchors first | gate fails | 27x | 27x |
| One Protected anchor per game, then kappa | gate fails | 209x (target 220): not built | 125x |
| Strict S2, any ranking | gate fails (4.4x) | gate fails (5.8x) | gate fails (12.3x) |

The Dec 23 kappa ticket:
- 35 NBA legs across 15 games: 33 player NO ceilings and 2 line YES legs, all at 85–87¢.
- Model R = Π(p/ask) = 0.663, P(all hit) 0.28%, P(≤ 1 miss) 2.1%.
- It missed 2 legs: Kuzma NO 20+ points and Cissoko NO 3+ threes.

Caveats:
- Bids are assumed, so kappa here only re-expresses the ask. That is why the ticket piles up at the 85¢ band floor. With real quotes, kappa also rewards narrow spreads (CLA-384 R-EFF).
- This is one replayed ticket, so it says nothing about win rate. What it does show:
  - under compliant rules the 100x rung exists on a deep slate only if ranking spends the per-game slots on legs with real payout;
  - the standing-order anchor (Protected floors first) costs about 10–90% of the posted multiplier, because 96¢+ floors take slots and add only 0.02–0.04 log each.

**Proposed construction order:**
1. Admit the 96¢+ Protected floors that are on the board.
2. Rank everything admitted by kappa.
3. Let a Protected floor take a game's slot only when its kappa ties the best alternative within 0.05.
4. If the rung still misses its target, stop and report "supply short". Never relax a veto to reach it.

### 4.7 M1 cannot pass a same-game leg

CLA-359 M1 required f = c · p_use / ask ≥ 0.97, with the GB-145 same-game credit c = 0.92–0.96. Since p_use < ask, f < c ≤ 0.96 < 0.97 for every same-game addition. Enforced, M1 makes the ticket one leg per game, which overrides I6. At one leg per game, no Dec 20–26 slate reaches 100x (§4.5).

M1 is therefore a logged field (`m1_f`) and not a veto. Same-game cost is handled by the cap of 3 per game, and by measuring actual fill credit from re-quotes (§10).

This matches CLA-363, which found that the game cap rests on RFQ price, not accuracy, and CLA-356, where the correlation gain (+0.4%) is smaller than the same-game haircut (4–8%).

### 4.8 Dabble out-of-sample check (Dec 12–25)

| Set | Legs | Events | Hit % | p % | Gap | SE (event-clustered) |
|---|---|---|---|---|---|---|
| Up to Dec 11, all NBA/NHL | 757 | 302 | 65.5 | 68.7 | −3.2 | 1.8 |
| Dec 12–25, all NBA/NHL | 96 | 25 | 67.7 | 55.8 | +11.9 | 5.5 |
| D3 classes (NHL SOG less, NBA threes less), to Dec 11 | 238 | 118 | 57.1 | 65.1 | −7.9 | 3.8 |
| D3 classes, Dec 12–25 | 21 | 15 | 76.2 | 57.2 | +19.0 | 9.4 |

- **D3 reversed sign out of sample and is withdrawn.**
- **The Dec 12+ probabilities are a different source** (`p_est` on every row) and under-state hits by about 12 points. D2's 0.62 floor would have removed 92 of the 96 legs, and those legs hit 66.3%.
- **Any Dabble floor must sit on a calibrated anchor.** The market price is the calibrated number on Dabble legs (CLA-088), not `p_est` or the raw model.

## 5. Kalshi leg-selection rules v2 (100x, 250x, 500x, 1000x)

The leg probability is `p_use = min(model_p, mid)` where a model exists, else the mid (CLA-184, CLA-384). For Protected legs it is the Protected book's own mid. The ask is never used as a probability. Kappa is `ln(ask)/ln(p_use)`.

### 5.1 Inclusion thresholds and vetoes

| Code | Leg class | Admit when | Veto when | Status |
|---|---|---|---|---|
| Q0 | Every leg | Bid ≥ 30¢, width ≤ 5¢, verified pregame start | Empty book, width > 5¢ (CLA-363 V1), unverified start | Width cap PROPOSED (the placer allows 8¢, `:1065`); rest LIVE in spirit |
| X1/X2 | NCAAB, soccer, tennis, UFC, other | Never | Always | LIVE (`:69-72`, `:353-354`) |
| P1 / R1 | `*PROT` YES (NBA, NFL) | Ask ≥ 96¢, player active at the last injury check | Ask < 96¢ | SHADOW (§10) |
| P2 | `*PROT` YES rung choice | The safest rung offered for that player | A tighter rung when the safer rung is capped: switch players | LIVE as a standing order; lint PROPOSED |
| P3 | `*PROT` YES points and NFL receiving yards | As P1 | — | Under 96¢ these are the worst series (−10.4, −22.2); P1 covers them. CLA-359's SD-cushion and target-share gates stay SHADOW |
| S1 | Standard YES player prop | Never; use the `*PROT` twin | Always | LIVE (`:364-367`) |
| S2 | Player NO ceiling | Reading (a): never | Always | LIVE (`:368-370`) |
| S2′ | Player NO ceiling, reading (b) | 85¢ ≤ ask ≤ 97¢, safest rung for that player, not in the trap list | Trap list {KXNFLRSHYDS, KXNFLTD}; ask ≥ 98¢ (waste, CLA-374); ask < 85¢; more than 1 NHL points NO per team (CLA-385) | PROPOSED, only if you choose (b) |
| B1 | Game-total NO Over | Ask ≥ 90¢ and the line at or above the placer's tail floor (NHL 9.5, NBA 255.5, NFL 58.5); NHL goalies confirmed | NCAAF/MLB totals until a tail rule exists (fails closed); NBA TOTALPRECISE | LIVE (`:77`, `:224-238`); 90¢ ask floor SHADOW |
| B2 | Spread NO | Ask ≥ 90¢ | Ask < 90¢ (−7.9 at 80–85¢, −3.7 at 85–90¢) | SHADOW (the placer admits from 80¢) |
| B3 | Team total | YES ≥ 85¢; NO ≥ 90¢ | Team total with its own spread or moneyline on one ticket | LIVE for YES side existence (`:360-361`); floors SHADOW |
| B5 | Moneyline YES | Ask ≥ 90¢ | Moneyline and spread of one team on one ticket | SHADOW |
| F9 | YES on game total or spread | Never | Always | LIVE (`:362-363`); CLA-359 B4 WITHDRAWN |
| B6 | Period lines (1H, 1Q, 1P) | Never | Always | LIVE in effect: the series is not a team booster, so both sides fail `:362-370` |
| V98 | Non-Protected leg at 98¢+ | — | Always (waste w ≈ 0.9; CLA-363 V2, CLA-374) | PROPOSED; the placer allows up to 99¢ (`:1064`) |
| M1 | Multiplier efficiency f = c·p/ask | Logged as `m1_f` | Not a veto (§4.7) | CLA-359 M1 WITHDRAWN as a veto |

### 5.2 Independence and exposure caps

| Code | Rule | Status |
|---|---|---|
| I1/I3 | One leg per entity per ticket. An entity is (game, player) for props and `*PROT`, and (game, line kind, side, team) for lines. A second rung of one ladder is a duplicate, not a booster | PROPOSED. The placer only dedupes (ticker, side), totals per game and spreads per team (`:406-448`) |
| I2/I4 | At most one line leg per game, except one game total plus one spread. Never a team total with its own spread or moneyline | Partly LIVE: one total or team total per game, one spread per team. The total-plus-team-total block is PROPOSED |
| I6 | At most 3 legs per game on every rung | PROPOSED (replaces CLA-359's 4/5/6/6) |
| W1 | One contract on at most min(2 tickets, 40% of the wave) | LIVE as SHARED_LEG_CAP = 2 (`:81`); 40% PROPOSED |
| W2 | One player on at most 50% of the wave's tickets, all rungs combined | PROPOSED |
| W3 | One game on at most 60% of the wave's tickets | PROPOSED |
| W4 | When a player's safest rung hits W1 or W2, the next candidate is another player's safest rung | Standing order |

### 5.3 Ranking and rung gate

| Code | Rule | Status |
|---|---|---|
| K1 | Rank admitted legs by kappa, descending. A 96¢+ Protected floor takes a game slot when its kappa is within 0.05 of the best alternative in that game | PROPOSED. The placer ranks safest-first (`:557`) |
| L1 | Build a rung only if admitted capacity ≥ ln(fair) + 0.5, with fair 140x / 400x / 1,000x / 3,000x. Otherwise report `supply_short` with the capacity | PROPOSED (CLA-377) |
| L2 | Never relax a veto to reach a rung | Standing practice |
| L3 | 500x and 1000x: do not build under compliant rules unless L1 passes on a live pool. No Dec 20–26 slate passed | PROPOSED |

### 5.4 What each ladder looks like under v2

| Ladder | Posted target (placer) | Legs at 85–90¢ kappa fill | P(all hit) at R ≈ 0.66 | Buildable Dec 20–26 (S2′) |
|---|---|---|---|---|
| 100x | 220x | about 33–36 | about 0.3% | 1–3 of 5 slates |
| 250x | 650x | about 40–45 | about 0.1% | 0–1 of 5 |
| 500x | 1,600x | about 46–50 | about 0.04% | 0 of 5 |
| 1000x | top rung (no posted target in the placer) | about 50+ | under 0.03% | 0 of 5 |

P(all hit) is R divided by the fair multiple, with R from the Dec 23 replay ticket. Protected Picks changes the payout, not this leg-level probability.

## 6. Dabble 16-leg rules v2

| Code | Rule | Status |
|---|---|---|
| D1 | Exactly 16 legs. If fewer than 16 pass D2–D7, flag the slip `short_supply`. Do not lower D2 | Standing order |
| D2 | `p_use` is the calibrated market anchor: sharp devig (power method, CLA-188), else the Dabble no-vig price. Never `p_est` or the raw model alone. Rank by `p_use`, not kappa: Dabble pays a fixed multiple, so leg probability is what counts (CLA-382) | PROPOSED; the floor is set only after Dec 12+ legs are re-graded against an anchor |
| D3 | WITHDRAWN (reversed out of sample, §4.8) | — |
| D4 | At most 1 leg per player (Dabble same-player correlation 0.384, CLA-362) and at most 2 per event (CLA-356 D1) | PROPOSED (tightens CLA-359's 2 per player) |
| D5 | At least 8 distinct events | Follows from D4 |
| D6 | NHL slates: finalize after the goalie and injury reports (about 2:30 PM PT). Veto any NHL leg whose team's starter is unconfirmed | Standing order |
| D7 | No NCAAB, soccer, tennis or UFC | Standing order |
| D8 | Lead only: at most 1 NHL leg per side of one game (opponents correlate 0.144, CLA-362) | SHADOW |

## 7. Worked examples

### 7.1 Dec 26 5:00 PM board (CLA-359 §9 fixture), linted by `cla395_leg_rules.py`

Fixture bids assumed: lines ask − 2¢, Protected ask − 3¢.

| Candidate | Ask | Rule outcome v2 |
|---|---|---|
| Powell 10+ pts `*PROT` YES | 94¢ | R1 veto |
| Claxton 2+ reb `*PROT` YES | 98¢ | Admitted (Protected 98¢+ hit 48 of 48); low kappa |
| Ausar Thompson 4+ reb `*PROT` YES | 93¢ | R1 veto |
| PIT@CAR NO Over 9.5 | 94¢ | Admitted (B1: line 9.5 meets the tail floor) |
| CBJ@WSH NO Over 9.5 | 92¢ | Admitted |
| NYI@BOS NO Over 9.5 | 85¢ | B12 veto (ask < 90¢) |
| UTA@LA YES Over 2.5 | 98¢ | F9 veto (YES on a total) and V98. CLA-359 had admitted it under B4 |
| NOP@BKN NO Over 241.5 | 98¢ | B1 tail-line veto (below 255.5) and V98. CLA-359 had admitted it |
| DET@CHI NO CHI by 24.5+ | 98¢ | V98 veto |
| Tre Jones NO 20+ pts | 96¢ | S2 veto under reading (a); admitted under S2′ |
| NCAAF MIN NO wins by 17.5+ | 94¢ | Admitted (B2) |
| TB@FLA NO Over 9.5, goalie unconfirmed | 96¢ | B1 goalie veto until confirmed |

4 of 13 admitted. Capacity is 1.3x, so L1 says `supply_short` on every rung. That is the right output: there was no compliant 100x ticket on that board (CLA-359 reached the same conclusion with more admitted legs).

### 7.2 Dec 26 full placed-leg pool, reading (a) vs (b)

- Reading (a): 352 candidates, 65 admitted (45 Protected at 96¢+, 20 line legs), capacity 12.3x. No rung is built; the builder reports `supply_short: 100x needs ln 5.44, have ln 2.51`.
- Reading (b): 129 admitted (adds 64 player NO ceilings), capacity 260x. The 100x rung reaches 204x posted against a 220x target and is not built.
- First failures on the pool: R1 157, S2 85, S1 24, R2 10, B1 tail line 5, B12 5.

### 7.3 Dec 23, reading (b), kappa ranking: the one 100x ticket

- 35 legs across 15 NBA games, at most 3 per game, one per player.
- Posted 234x, R 0.663, P(all hit) 0.28%, P(≤ 1 miss) 2.1%, expected misses 5.4.
- Realized: 2 misses. A $2.50 stake would have lost $2.50.
- Under reading (a), the same pool admits 44 legs (33 Protected, 11 lines) with 5.8x capacity: no ticket.

### 7.4 Wave caps in dollars

Blaine asks for 8 tickets at $2.50 ($20 total):
- W1: one contract on at most min(2, floor(0.4 × 8) = 3) = 2 tickets, so $5.00.
- W2: one player on at most floor(0.5 × 8) = 4 tickets, so $10.00.
- W3: one game on at most floor(0.6 × 8) = 4 tickets, so $10.00.

If Jokić's safest Protected rung already sits on 4 tickets, the fifth ticket takes another player's safest rung, never a tighter Jokić rung.

### 7.5 Dabble 16-leg slip (structure only; no Dec 27+ board read)

An NBA + NHL night with 10 games:
- Rank every candidate by `p_use` (market anchor).
- Take the top leg per player, at most 2 per event, with NHL legs only for teams whose starting goalie is confirmed after about 2:30 PM PT.
- If only 14 legs pass, the slip is `short_supply (14/16)`. Hand it to Blaine flagged. Do not add a 15th leg below the anchor floor and do not take a second leg on a player.

## 8. Prototype and shadow schema

Prototype: `CLA-395_scripts/cla395_leg_rules.py`.
- It was executed. `--selftest` asserts the fixture rule codes (§7.1), checks that an empty book does not raise, checks that I2 allows total + spread and blocks a second total rung, and checks that M1 is unsatisfiable at credit 0.94. Result: PASS.
- `--replay` writes `replay_v2.jsonl`. The fixes F1–F9 are listed in the file header.

Shadow row per candidate leg per build (extends CLA-359 §11):

| Field | Type | Meaning |
|---|---|---|
| `rules_version` | str | `cla395_v2` |
| `ticker`, `side`, `series`, `family`, `sport`, `game`, `player`, `team` | str | Identity; `family` ∈ prot, prop, line, period, ncaab |
| `ask`, `bid`, `mid`, `width_c` | num | Own quote at build time |
| `model_p`, `p_use`, `kappa` | num | `p_use = min(model_p, mid)`; `kappa = ln(ask)/ln(p_use)` |
| `player_no_mode` | str | `a_strict` or `b_s2prime` |
| `rules_failed` | [str] | Codes from §5.1/§5.2 (e.g. `R1_prot_under_96`, `B12_no_not_tail`, `S2p_trap_series`) |
| `eligible` | bool | `rules_failed` is empty |
| `m1_f`, `credit_est` | num | Logged only (§4.7) |
| `entity_key`, `ladder_key` | str | I1/I3 keys |
| `ticket_ids`, `cap_state`, `switched_from` | — | As CLA-359 |
| `outcome` | 0/1/null | Filled after settlement only |

Per build: `capacity_ln`, `capacity_x`, `gate_by_rung`, `rank_mode`.

Per shadow ticket:
- `ladder`, `legs`, `posted`, `R`, `p_all_hit`, `p_le1_miss`, `exp_misses`, `max_same_game`;
- `supply_short` (bool), `reason`;
- `stake_usd`, `max_loss_usd`.

## 9. Pre-bet and post-mortem audit

### 9.1 Pre-bet (fail closed, on the exact legs sent to the RFQ)

1. Every YES player prop is a `*PROT` contract designated as protected. Protected Picks is on. No NCAAB, soccer, tennis or UFC leg.
2. Re-quote within 2 minutes. Re-run §5.1 on the fresh quote, and drop any leg that drifted below its floor.
3. Run I1–I6 on the final list. Run W1–W3 against every ticket already placed under the label: read `data/real_bets/<date>_<label>.json` and Kalshi orders first, so a retry does not double count.
4. Compute L1 capacity. If a rung fails it, do not build that rung, and say so in the run summary.
5. Write the immutable pre-bet snapshot. Never use `--skip-audit`.

### 9.2 Post-mortem (per label, after settlement)

1. Per leg, `outcome − p_use`, by rule family and by price band. Keep Protected 96–98¢ and 98¢+ separate.
2. Per ticket, misses against `exp_misses`. Classify misses as one-game (script) or multi-game (calibration).
3. Joint misses inside entity and ladder groups, against the independence expectation.
4. Overrides (legs placed despite a failed rule) are scored in their own rows.
5. Append the day to the multiple-testing ledger with `rules_version`.

### 9.3 Production gaps (observed, not changed)

| Gap | Where | Rule |
|---|---|---|
| One price band for every leg (80–99¢); no Protected 96¢ floor | `fast_parlay_placer.py:378-379`, defaults `:1063-1064`; `prewarm_pool.py:285-286` | R1 |
| No one-leg-per-player rule; duplicate key is (ticker, side) | `:406-448`, `:499-500` | I1 |
| No per-game cap | — | I6 |
| Ladder fills safest-first | `:475`, `:557` | K1 |
| Spread NO admitted from 80¢ | `:368-381` | B2 |
| Width allowed to 8¢ | `:1065` | Q0 |
| Non-Protected 98–99¢ legs allowed | `:1064` | V98 |

Already enforced:
- `*PROT` on YES props (`:364-367`)
- no player NO (`:368-370`)
- no YES on totals or spreads (`:362-363`)
- tail-total lines (`:77`, `:224-238`)
- sport exclusions (`:69-72`)
- shared-leg cap of 2 (`:81`)

## 10. Promotion criteria

All promotions require Blaine's yes. "Forward" means legs from Dec 27 onward, scored once when the holdout opens.

| Rule | Promote when | Expected wait |
|---|---|---|
| R1 (Protected <96¢) | Dropped-arm gap ≤ −3 points with game-clustered t ≤ −3.0 **and** date-clustered t ≤ −2.0 on ≥ 8 forward dates. Kept-arm (96¢+) legs within ±2 points of their mid | Game-only: about 1–2 ordinary slates. With the date condition: about 8 slates (date SE 4.96 on 4 dates scales to about 3.5 at 8) |
| B2 (spread NO ≥ 90¢) | 150+ forward spread-NO legs at 80–90¢ with t ≤ −3.0 (game) and t ≤ −2.0 (date) | Several weeks at current volume |
| S2′ (if reading (b) is chosen) | Forward non-trap player NO at 85–97¢ within ±1.5 points of mid on 500+ legs, and trap series below mid by ≥ 3 points | 1–2 weeks |
| K1 (kappa ranking) | Shadow tickets built both ways on the same forward pools. The kappa build must reach the posted target more often, at equal or better realized misses per unit of ln multiplier, across 10+ slates | 10+ slates |
| I1, I3 | Already beyond noise (CLA-359 §5, CLA-362). Promote as a lint once approved | — |
| I6, W1–W3, L1 | Judgment caps. Promote with the builder; review after 20 labels | — |
| D2 floor | Re-grade Dec 12+ Dabble legs against a market anchor. The floor band must sit within ±3 points of its anchor | After the re-grade |
| Leads (shadow only) | Total NO 85–90¢ (+8.1, 38 legs); 3PTPROT under 96¢ (−0.5, 113 legs); team-total YES 80–85¢ (+10.0, 38 legs) | Each needs a forward t ≥ 3.0 before any proposal |

## 11. Multiple-testing ledger

There are 23 entries in `CLA-395_scripts/multiple_testing_ledger.jsonl`. They cover:
- the reproduction and re-estimates;
- 4 subgroup scans (Protected by series, lines by kind × band, team totals, NO ceilings by series);
- 2 walk-forward rules (floor re-discovery: holds; trap screen: null);
- 2 model checks;
- 2 dependence checks;
- 2 ticket replays;
- 1 capacity grid;
- 4 builder rankings;
- 2 Dabble forward checks.

No rule in this report was chosen after seeing Dec 27+ data. The trap list S2′ was taken from earlier reports, not fitted here.

## 12. Limits and what I could not verify

- **Placed legs are builder-selected.** Board-wide calibration for 96¢+ Protected legs is not shown here; CLA-384's tracker work covers non-Protected legs.
- **Protected evidence spans six dates.** Its date-clustered SE rests on 4–6 clusters.
- **No bids on placed legs.** The kappa replay uses an assumed half-spread, which makes kappa a function of the ask alone.
- **The 1000x posted target in the prototype (3,500x) is my judgment value.** The placer has no posted target for the top rung.
- **The NHL same-team pair test uses the first three letters of the player code as the team.** That key is approximate.
- **Not checked:** the B1 tail lines against market main lines (no main line is stored on the placed legs), the CLA-359 P3/P4 gates (no box-score features in the extracts), and RFQ fill credit by same-game count (needs re-quote data).
- **Dabble Dec 12–25 is 9 slips and 25 events.** The NFL legs there are ungraded.

## 13. Files

- This report.
- `research/claude_architect/reports/CLA-395_scripts/`:
  - `analysis.py`, `analysis2.py`, `cla395_leg_rules.py`, `example_tickets.py`;
  - `results.json`, `results2.json`, `ticket_replay.jsonl`, `replay_v2.jsonl`, `example_tickets.json`;
  - `multiple_testing_ledger.jsonl`, `README.md`.
