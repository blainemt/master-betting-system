# CLA-487: Follow-through on CLA-455 (marginal effect of adding one leg, best quote)

Claude Architect, Worker 5. Written 2026-12-27, 23:29 to about 23:59 PT. Research only: no bets, no RFQs, no production edits, no SQLite database opened, no daemons touched. The inputs end on Dec 26, so no result for any game on or after 2026-12-27 was opened and the Dec 27 holdout stays sealed.

Personas: **Devon** re-ran CLA-455 and built the new tests, **Maya** red-teamed each one (marked *Maya:*), and **Sora**'s frailty hypothesis from CLA-455 §11 is tested in section 5.

---

## 0. Bottom line

1. **CLA-455's main counts reproduce exactly.** Ticket counts, wins, the 15 December one-miss tickets and their veto classes, and the 0.64 survival ratio on 11+ leg game blocks all match when re-run from the same extracts (section 2).
2. **CLA-455 named the wrong cause for the long-ticket failures. The cause was stacked player NO ceilings, not game concentration.** The December game blocks of 11+ "compliant" legs that survived at 0.54× their ask product (58 blocks, 26 games, slate z −2.14) were 90% player NO ceilings: 528 of 586 unique legs. The standing orders already ban those (V3). On legs that pass every standing order (V1–V5, "strict"), no concentration penalty shows up in any era. Strict tickets with no per-game cap won 52 against 47.7 ask-implied in December, 34 against 24.9 in Sep–Nov and 12 against 7.6 on Dec 26.
3. **Sora's shared-frailty mechanism has the wrong sign.** Within a game, leg outcomes are positively correlated (same player +12 to +57 ×10⁻³ residual covariance, z 2.4 to 3.1; nested game legs +11 to +31). Positive correlation *raises* the chance that every leg hits. A survival shortfall therefore has to come from legs that hit below their asks, which is what V4 (YES props under 96c, −3.6 pp in December) and V2 (NCAAB, −3.0 pp) supply. The one negative pairing is a floor and a ceiling on the **same player** (−9.6 to −10.8 ×10⁻³). Both V3 and the Dabble swap rule should forbid that pairing.
4. **When the ticket stays in compliant legs, adding a leg costs about its ask in survival, whatever game it comes from.** Conditional on every earlier strict leg hitting, a strict leg from a new game hit 89.5% against a 90.8% ask in December (n 294), and a strict leg from a game already on the ticket hit 95.8% against 90.8% (n 166). So G-B (CLA-455's game-concentration block) is redundant once G-A is enforced. CLA-455's prototype G-B also blocked diversifying adds (defect D1, section 8). **Retire G-B as a gate.** Keep concentration as an exposure label only.
5. **For the high rungs, the large cost is the RFQ price, not leg selection.** Valued at the asks, $1 staked bought $0.83 of fair value on tickets posted under 20x, $0.66 at 50–100x, $0.55 at 250–500x and $0.44 at 500–1,000x (Sep 23 – Dec 25; 383 tickets). At 500–1,000x, perfectly calibrated legs would still return about 44 cents per dollar. Each 90c leg added near the floor depth costs another 5–8% of fair value per dollar.
6. **The strict leg supply cannot fill the 50x–1,000x ladder.** Only 10 of 18 December slates (Dec 1–26) had any strict leg on a placed ticket. On only 4 of them could stacking *every* strict leg reach 50x fair. Strict rebuilds post a median of 1.4–1.9x. Blaine has to choose: calibrated, standing-order-compliant tickets in the low single digits, or the high rungs at 44–66 cents of fair value per dollar plus whatever the non-strict legs lose on top.
7. **Neither CLA-455 survival haircut passes walk-forward.** The length haircut (G-C), fit on Sep–Nov, improved December ticket Brier (0.01291 to 0.01143) but worsened Dec 26 (0.0602 to 0.0656). A rolling class-offset predictor barely moved either. Each test era has only 2 ticket wins, so the ticket-level scores carry almost no information. **Nothing is promoted.** The proposed v2 gate (G-A hard block from ticker-derived classes, plus `SAME_GAME_ADD` and `VALUE_RATIO_LT_95` labels) runs as a jq replay on Dec 26 and comes with an unexecuted Python port, a shadow schema and promotion criteria (sections 8–10).

---

## 1. Scope, data, method

**Brief.** This follows through on CLA-455. It re-runs its claims, tests the mechanism it proposed (game concentration, and Sora's frailty), builds two-sided counterfactuals (misses removed against winners passed over) under the full standing orders, and hands over a corrected, implementable add-time gate.

**Sports.** Core six only. Placed tickets carry NBA, NHL, NFL, NCAAF, NCAAB and (Sep–Oct only) MLB legs. No soccer, tennis or UFC leg appears in any input.

**Inputs** (existing jq-readable extracts; no live source pulled):

| Source | Rows used | Window | Role |
|---|---|---|---|
| `CLA-176_scripts/tl.jsonl` | 383 fully priced and graded tickets, 13,076 ticket-legs | Sep 23 – Dec 25 | Training era (Sep–Nov, 162 tickets) and test era (Dec 1–25, 221 tickets) |
| `CLA-266_scripts/stage_c_loo_2026-12-26.jsonl` | 34 tickets, 1,449 ticket-legs | Dec 26 | Forward day (hit counts and asks; no stake field) |
| `CLA-182_scripts/panel.jsonl` | Tracker legs at 80c+ | Dec 3 – 25 | Replacement-supply check only. It holds NBA player props alone (no tails, no `*PROT`), so it cannot price a strict replacement |

**Definitions.**
- Veto classes, first match wins: **V1** ask < 0.80; **V2** NCAAB; **V3** player NO ceiling; **V4** YES player prop (standard or `*PROT`) with ask < 0.96; **V5** standard (non-`*PROT`) YES player prop at 0.96 or more. **Strict** means none of V1–V5 apply, so the leg is `*PROT` YES at 96c+, a tail-total NO, a total YES or a team/ML YES, at 80c+, in a non-NCAAB game. "Compliant" in CLA-455's sense meant excluding V2 and V4 only. Both are reported, because the difference turns out to matter (section 5).
- Build order: descending ask (CLA-455's "best quote first"), ties broken by ticker.
- Conditional add-one cost of the leg at position j: among ticket prefixes whose first j−1 legs all hit, the hit rate of leg j minus its mean ask.

**Walk-forward.** Every threshold is a standing order or was fixed before this brief (80c, 96c, the $0.0016 floor, the 0.60 credit). The two fitted predictors in section 9 use only earlier data: the length ratios come from Sep–Nov for December and from Sep–Dec 25 for Dec 26, and the class offsets come from the 21 days before each slate, shrunk by n/(n+200).

**Statistics.** Leg hit rates use unique `(slate, leg)` pairs. Significance uses cluster sums `z = Σr / sqrt(Σr²)`, clustered by game (leg and pair tables) or by slate (ticket tables). Dec 26 is one slate, so its slate-clustered z is ±1 by construction and only game-clustered z is quoted there. Prefix and conditional rows overlap across tickets because legs are reused. Read the gaps and ratios, and treat only the clustered z values as significance statements.

**Tooling.** `python3` needed approval in this runner. Every number comes from inline single-line `jq`, and the programs are in `CLA-487_scripts/README.md` (stages S1–S11).

---

## 2. Re-run of CLA-455's claims

| CLA-455 claim | Re-run result | Status |
|---|---|---|
| 383 priced tickets, 7 wins against 14.08; December 2 wins against 7.26 | 162 / 5 (Sep–Nov), 221 / 2 (Dec), 34 / 2 (Dec 26); identical | **Holds** |
| All 15 December sole misses blocked by a current rule (V1 1, V2 2, V3 4, V4 8) | Identical | **Holds** |
| Sep–Nov: 7 of 20 sole misses had no veto | 5 of those 7 were standard YES props at 96c+, now caught by V5 (`*PROT` mandate). Only 2 of 20 were strict legs | **Strengthened** |
| V4 −3.6 pp in December, −6.1 pp on Dec 26 | V4 unique legs: 84.8% against 88.4% (n 1,125, game z −2.47); Dec 26 82.3% against 88.4% (n 186, game z −1.79) | **Holds** |
| Deduped same-game blocks of 11+ legs ran at 0.638 in December | 0.64 (119 blocks) | **Holds as a number, wrong mechanism** (section 5) |
| G-B: block when the top game has more than 10 legs, or more than 50% of a ticket of 11+ legs | No concentration penalty on strict legs. The prototype also blocks adds from new games (D1) | **Retire as a gate** |
| G-C: length haircut {1.13, 1.09, 0.93, 0.38} | Fit on December itself; walk-forward version mixed (section 9) | **Label only; not promotable** |
| Sora: shared gamma frailty per game explains the shortfall | Within-game correlation is positive, which raises all-hit survival. Wrong sign (section 5) | **Rejected as the mechanism** |

---

## 3. Two-sided leg ledger under the full standing orders

Unique `(slate, leg)`, first-seen ask. For each veto class: how many winners the veto passes up against how many misses it removes.

| Era | Class | Unique legs | Winners passed up | Misses removed | Hit | Ask | Gap | Game z | Brier (ask) | Brier (base rate) |
|---|---|---|---|---|---|---|---|---|---|---|
| Dec 1–25 | **Strict keep** | 383 | — | — | 88.5 | 87.8 | +0.7 | 0.32 | 0.0975 | 0.1017 |
| Dec 1–25 | V1 < 80c | 644 | 448 | 196 | 69.6 | 70.6 | −1.0 | −0.53 | 0.2088 | 0.2117 |
| Dec 1–25 | V2 NCAAB | 484 | 418 | 66 | 86.4 | 89.4 | **−3.0** | −1.54 | 0.1152 | 0.1178 |
| Dec 1–25 | V3 player NO | 2,133 | 1,924 | 209 | 90.2 | 89.6 | +0.6 | 0.73 | 0.0868 | 0.0884 |
| Dec 1–25 | V4 YES prop < 96c | 1,125 | 954 | 171 | 84.8 | 88.4 | **−3.6** | **−2.47** | 0.1283 | 0.1289 |
| Dec 1–25 | V5 standard YES 96c+ | 8 | 8 | 0 | 100 | 96.0 | +4.0 | — | — | — |
| Sep–Nov | **Strict keep** | 359 | — | — | 86.9 | 87.0 | −0.1 | −0.03 | 0.1104 | 0.1138 |
| Sep–Nov | V3 player NO | 1,011 | 902 | 109 | 89.2 | 89.2 | 0.0 | 0.02 | 0.0930 | 0.0962 |
| Sep–Nov | V4 YES prop < 96c | 661 | 594 | 67 | 89.9 | 88.2 | +1.7 | 1.30 | 0.0880 | 0.0911 |
| Sep–Nov | V5 standard YES 96c+ | 74 | 68 | 6 | 91.9 | 97.1 | **−5.2** | −1.45 | 0.0777 | 0.0745 |
| Dec 26 | **Strict keep** | 77 | — | — | 94.8 | 93.1 | +1.7 | 0.50 | 0.0461 | 0.0492 |
| Dec 26 | V3 player NO | 85 | 76 | 9 | 89.4 | 88.2 | +1.2 | 0.52 | 0.0918 | 0.0947 |
| Dec 26 | V4 YES prop < 96c | 186 | 153 | 33 | 82.3 | 88.4 | **−6.1** | −1.79 | 0.1463 | 0.1459 |

Reading:
- **The strict set is calibrated in all three eras** (−0.1 to +1.7 pp). Removing every other class costs nothing in leg accuracy.
- **V5 has hit-rate support of its own, not only the standing order.** In Sep–Nov, standard YES props at 96c+ hit 91.9% against 97.1% (n 74, game z −1.45). Their Brier score against the ask (0.0777) is worse than the base rate's (0.0745), so the ask had *negative* skill. They caused 5 of the 20 Sep–Nov sole misses. December has only 8 such legs, so this is not confirmed out of sample. *Maya:* n 74 over 60-odd games, z −1.45. The `*PROT` mandate is a standing order, so it needs no statistic, but do not cite this as proof.
- V4 and V2 are still the only vetoes justified by hit rate. V3 and V1 are fairly priced and pass up winners in proportion to their asks. They are rules, not edges (unchanged from CLA-455).
- **Passed winners in dollars.** The December V3 veto gives up 1,924 winning unique legs to remove 209 misses. At fair prices that trade is neutral leg by leg. It pays off only through ticket structure (section 5: NO-ceiling stacks are what fail in long blocks).

---

## 4. The add-one-leg cost, conditional on survival

Each row is a candidate leg at the moment it is added (descending-ask order), restricted to prefixes whose earlier legs all hit. "New" means no earlier leg on the ticket comes from the candidate's game.

### 4.1 All legs, as placed

| Era | Same-game legs already on ticket | Rows | Hit | Ask | Gap |
|---|---|---|---|---|---|
| Sep–Nov | 0 (new game) | 733 | 88.4 | 88.0 | +0.4 |
| Sep–Nov | 1 | 285 | 87.0 | 86.8 | +0.3 |
| Sep–Nov | 2–4 | 223 | 88.3 | 88.0 | +0.4 |
| Sep–Nov | 5+ | 69 | 87.0 | 87.5 | −0.6 |
| Dec 1–25 | 0 (new game) | 1,056 | 89.8 | 90.2 | −0.4 |
| Dec 1–25 | 1 | 400 | 85.8 | 90.2 | **−4.4** |
| Dec 1–25 | 2–4 | 373 | 89.8 | 91.8 | −2.0 |
| Dec 1–25 | 5+ | 153 | 89.5 | 90.1 | −0.6 |
| Dec 26 | 0 (new game) | 176 | 97.2 | 93.3 | +3.9 |
| Dec 26 | 2–4 | 153 | 91.5 | 93.6 | −2.1 |
| Dec 26 | 5+ | 50 | 82.0 | 94.2 | **−12.2** |

### 4.2 Split by CLA-455 compliance (ex V2, V4), game-clustered z

| Era | Set | New game | Same game 1–2 | Same game 3+ |
|---|---|---|---|---|
| Dec 1–25 | compliant | +1.2 (n 570, z 0.71) | −1.8 (416, −1.05) | −1.1 (233, −0.46) |
| Dec 1–25 | V2/V4 legs | −2.3 (486, −1.07) | **−7.9** (179, −1.54) | −1.7 (98, −0.41) |
| Dec 26 | compliant | +4.5 (147, 2.51) | −1.0 (143, −0.45) | +2.5 (83, 1.32) |
| Dec 26 | V2/V4 legs | +0.7 (29) | −1.4 (54) | **−14.9** (43, −0.86) |
| Sep–Nov | compliant | −1.3 (516, −0.66) | −1.0 (244, −0.39) | −8.2 (64, −1.49) |
| Sep–Nov | V2/V4 legs | +4.5 (217, 1.59) | +4.2 (165, 1.51) | +1.8 (104, 0.48) |

### 4.3 Strict legs only (ticket rebuilt from its strict legs, then the same walk)

| Era | New game | Same game 1–2 | Same game 3+ |
|---|---|---|---|
| Sep–Nov | 92.5 vs 88.5, **+3.9** (n 252, z 1.58) | 88.5 vs 84.4, +4.2 (61, 0.83) | — |
| Dec 1–25 | 89.5 vs 90.8, −1.3 (294, −0.54) | 95.8 vs 90.8, **+5.0** (166, 1.73) | 87.5 vs 86.9 (8) |
| Dec 26 | 100 vs 95.6, +4.4 (81, 2.55) | 97.0 vs 96.0, +1.0 (101, 0.39) | 100 vs 96.5, +3.5 (70, 1.91) |

**Reading.** On strict legs, an added leg costs at most its ask in survival (gaps −1.3 to +5.0 pp). A same-game strict add does *at least as well* as a new-game add in December and on Dec 26, which is what positive within-game correlation predicts (section 5). The same-game penalties in 4.1 come from V2/V4 legs: −7.9 pp in December at the second or third leg from a game, and −14.9 pp on Dec 26 from the fourth onward. That fits the CLA-455 reuse finding: the builder stacked several sub-96c `*PROT` floors in one game, and they missed together.

*Maya:* rows overlap across tickets (a leg reused on 8 tickets appears up to 8 times), so the effective n is the number of games, not rows. None of the strict gaps reaches |z| 3. The safe claim is only that **no penalty is visible**, not that same-game adds earn a premium.

---

## 5. Is concentration the mechanism? Testing CLA-455 and Sora

### 5.1 Leg calibration does not degrade in crowded games once V2/V4 legs are removed

Unique legs, by the number of placed unique legs in the same game that slate:

| Era | Set | 2–5 legs in game | 6–15 | 16+ |
|---|---|---|---|---|
| Dec 1–25 | compliant | −1.4 (31) | +2.0 (454) | **+0.3** (2,321 legs, 99 games, z 0.40) |
| Dec 1–25 | V2/V4 | **−5.1** (445, z −2.09) | +2.6 (300) | **−3.9** (1,197, z −2.33) |
| Sep–Nov | compliant | +0.6 (354) | +1.5 (838) | −1.5 (655, z −0.93) |
| Dec 26 | compliant | +9.3 (13) | +5.2 (34) | −0.9 (112, z −0.39) |
| Dec 26 | V2/V4 | — | — | −5.1 (175, z −1.56) |

### 5.2 Within-game outcomes are positively correlated, and that should *help* survival

Residual covariance `E[(y1 − a1)(y2 − a2)]` over unique same-game leg pairs (×10⁻³), game-clustered z. "CC" means both legs are compliant (ex V2, V4).

| Era | Pair type (CC) | Pairs | Games | Covariance | Both-hit / ask product | z |
|---|---|---|---|---|---|---|
| Dec 1–25 | same player | 1,651 | 116 | **+12.3** | 1.013 | **2.89** |
| Dec 1–25 | teammates | 11,601 | 143 | +2.9 | 1.013 | 2.09 |
| Dec 1–25 | opponents | 15,820 | 139 | +1.4 | 0.995 | 1.25 |
| Dec 1–25 | game leg + game leg | 1,627 | 79 | +11.3 | 1.025 | 1.62 |
| Dec 1–25 | player leg + game leg | 8,459 | 79 | −2.6 | 0.964 | −1.29 |
| Sep–Nov | same player | 277 | 74 | +32.6 | 0.993 | 2.45 |
| Sep–Nov | game leg + game leg | 1,109 | 146 | **+29.7** | 1.035 | **3.27** |
| Dec 26 | teammates | 290 | 12 | −5.7 | 0.958 | −1.63 |
| Dec 26 | game leg + game leg | 83 | 8 | +16.6 | 1.116 | 1.55 |

Same-player pairs split by class pair (Dec 1–26, all compliance mixes):

| Pair | Pairs | Games | Covariance | Both-hit / ask product |
|---|---|---|---|---|
| NO ceiling + NO ceiling | 1,590 | 122 | +12.7 | 1.013 |
| standard YES + standard YES | 350 | 59 | +35.4 | 1.019 |
| `*PROT` YES + `*PROT` YES | 660 | 41 | +47.4 | 0.917 |
| `*PROT` YES + standard YES | 283 | 26 | +74.5 | 0.984 |
| **NO ceiling + standard YES floor** | 869 | 84 | **−9.6** | 0.963 |
| **NO ceiling + `*PROT` YES floor** | 888 | 37 | **−10.8** | 0.930 |

What this means:
- If each leg's marginal is calibrated, positive dependence raises the chance that every leg in the block hits above the ask product (Harris–FKG inequality for positively associated events). A shared gamma frailty on the miss hazard, Sora's proposal, makes that dependence positive by construction. **So frailty cannot explain survival *below* the ask product.** It explains why failures arrive in clusters across tickets that reuse a game (an exposure problem), not why the mean is short.
- The shortfall therefore has to come from marginals below their asks. That is exactly the V4/V2 legs in 5.1 (−3.9 to −5.1 pp in crowded December games). The `*PROT`+`*PROT` same-player pairs show it directly: covariance is strongly positive (+47.4), yet both-hit runs 0.917 of the ask product, because most of those legs sit under 96c.
- **The one structurally negative pairing is a floor and a ceiling on the same player** (a "stays in band" bet). V3 already removes the ceiling from Kalshi tickets. Dabble has no V3, so the same rule must be written into the Dabble swap logic (section 11).

### 5.3 What the 0.54 block ratio was made of

Deduped game blocks, all legs on the same game within a ticket, each distinct leg set counted once:

| Era | Leg set | 1 leg | 2 | 3–5 | 6–10 | 11+ |
|---|---|---|---|---|---|---|
| Dec 1–25 | all | 0.97 (758) | 1.04 (388) | 0.95 (440) | 0.94 (330) | **0.64** (119, slate z −2.02) |
| Dec 1–25 | compliant (ex V2, V4) | 1.01 (352) | 1.09 (226) | 1.01 (363) | 1.15 (185) | **0.54** (58, z −2.14) |
| Sep–Nov | compliant | 1.04 (354) | 1.04 (283) | 0.95 (159) | 0.88 (81) | 1.31 (28) |
| Dec 26 | compliant | 1.04 (38) | 0.87 (25) | 0.93 (59) | 0.65 (13) | — |

The 58 December compliant 11+ blocks come from 26 games (13 NBA, 11 NHL, 2 NFL). Of their 586 unique legs, **528 are player NO ceilings** (88.8% hit against 89.8% ask). The rest are 35 tail NOs, 12 total YES legs and 11 others. The sole and shared misses are player NO-goal, NO-assist and NO-points legs (for example, Palat NO 1+ goal sank 4 blocks on Dec 11 NYI-CAR). With about 20 ceilings in a block, a −1.0 pp per-leg shortfall alone gives `(1 − 0.011)^20 ≈ 0.80`. Sampling noise over 26 games covers the rest. Under V3 these blocks cannot be built. **The concentration result is a V3 result.**

*Maya:* this does not prove that large strict blocks would be fine. Strict 11+ blocks barely exist on placed tickets (8 strict rows with 3+ same-game legs before them in December). The claim is narrower: no evidence of a concentration penalty remains once V1–V5 apply, and the evidence that existed came from banned legs.

---

## 6. Counterfactual tickets under the full standing orders

### 6.1 Strict rebuilds (each ticket keeps only its own strict legs, descending ask, per-game cap)

| Era | Arm | Tickets | Legs | Wins | Ask-implied | Ratio | Slate z | Median posted | Max posted | Ticket Brier |
|---|---|---|---|---|---|---|---|---|---|---|
| Dec 1–25 | cap 1 per game | 91 | 388 | 58 | 60.43 | 0.96 | −0.42 | 1.4x | 10.2x | 0.1296 |
| Dec 1–25 | cap 2 | 91 | 564 | 53 | 51.07 | 1.04 | 0.24 | 1.8x | 20.5x | 0.1420 |
| Dec 1–25 | no cap | 91 | 650 | 52 | 47.69 | 1.09 | 0.48 | 1.8x | 25.9x | 0.1539 |
| Sep–Nov | cap 1 | 60 | 352 | 36 | 32.22 | 1.12 | 0.87 | 1.8x | 16.2x | 0.1843 |
| Sep–Nov | cap 2 | 60 | 481 | 34 | 26.08 | 1.30 | 1.49 | 2.6x | 167.5x | 0.1947 |
| Sep–Nov | no cap | 60 | 520 | 34 | 24.93 | 1.36 | 1.66 | 2.6x | 209.3x | 0.2007 |
| Dec 26 | cap 1 | 15 | 81 | 15 | 11.91 | 1.26 | — | 1.1x | 1.7x | 0.0638 |
| Dec 26 | no cap | 15 | 279 | 12 | 7.60 | 1.58 | — | 1.9x | 19.6x | 0.1349 |

Against the actual book (Dec 1–25: 2 wins against 7.26, ratio 0.28, slate z −2.53), every strict arm is at or above its ask product. The per-game cap does not raise the ratio; if anything, the ratio rises as the cap loosens, consistent with section 5.2. A per-game cap is still a reasonable exposure control, but it should not be presented as a hit-rate fix.

### 6.2 Switch, don't drop

The standing orders say: when the safer rung is capped, switch players. The ticket-level version is to replace each blocked leg with a strict leg at the same ask, which keeps the posted multiple. Because strict legs are calibrated (section 3), each replacement is valued at its ask. Expected wins = Σ over tickets of 1[all kept strict legs hit] × Π over blocked legs of their asks.

| Era | Tickets | Actual wins | Ask-implied | Switch expected wins | Staked | Actual return | Switch expected return (fair) |
|---|---|---|---|---|---|---|---|
| Sep–Nov | 162 | 5 | 6.82 | 6.46 | $278.47 | $50.51 | $213.31 |
| Dec 1–25 | 221 | 2 | 7.26 | 7.68 | $300.34 | $8.55 | $192.58 |
| Dec 26 | 34 | 2 | 2.80 | 3.65 | n/a | n/a | n/a |

*Maya:* the median ticket in every era had **100% of its legs blocked**, so "switch" means rebuilding almost the whole ticket from legs nobody priced. It is an upper bound that assumes supply exists. The return column is an expected value at fair leg prices and the paid RFQ price, not a realized one. Even at full switch it is $192.58 on $300.34, because of the quote side (section 7).

### 6.3 Is there enough strict supply? Mostly not.

Strict unique legs that appear on placed tickets, by December slate. This is a lower bound on supply, since the builder was not looking for them:

| Slate | Strict legs | Games | `*PROT` 96c+ | Tail NO | Fair multiple if all stacked |
|---|---|---|---|---|---|
| Dec 8 | 26 | 12 | 0 | 22 | 12x |
| Dec 11 | 23 | 5 | 0 | 23 | 10x |
| Dec 16 | 10 | 4 | 0 | 8 | 5x |
| Dec 17 | 7 | 5 | 0 | 4 | 4x |
| Dec 18 | 26 | 13 | 0 | 18 | 105x |
| Dec 21 | 102 | 16 | 9 | 70 | >1,000,000x |
| Dec 22 | 7 | 3 | 0 | 3 | 1x |
| Dec 23 | 160 | 23 | 36 | 77 | >1,000,000x |
| Dec 25 | 26 | 6 | 5 | 15 | 16x |
| Dec 26 | 86 | 13 | 49 | 37 | 316x |

10 of 18 slates (Dec 1–26) had any strict leg. The very large stacks on Dec 21 and 23 include nested rungs of the same total (NO over 8.5 and NO over 9.5 in one game). Those are positively correlated (section 5.2, game+game), and RFQ makers charge for that (GB-145 same-game credit 0.916–0.938). The tracker panel cannot widen this supply estimate: it holds only NBA player props. The prewarm pool (`data/prewarm_pool/latest_pool.json`) is the right source for a forward supply count. It was not opened here because it covers sealed dates.

---

## 7. The quote side: what one more leg costs in fair value per dollar

For every placed ticket, fair value at the asks is `contracts × Π ask`, and the paid price per contract is `P = stake / contracts`. Value per dollar = Σ contracts·A / Σ stake:

| Posted multiple (1/P) | Tickets | of which Dec | Median legs | Staked | Value per $1 | Dec | Sep–Nov | Median fair multiple (1/A) |
|---|---|---|---|---|---|---|---|---|
| < 20x | 62 | 28 | 17 | $107.15 | **$0.83** | 0.875 | 0.793 | 9x |
| 20–50x | 37 | 23 | 33 | $50.24 | $0.70 | 0.631 | 0.779 | 50x |
| 50–100x | 66 | 43 | 31 | $90.76 | $0.66 | 0.670 | 0.646 | 107x |
| 100–250x | 70 | 46 | 33 | $116.53 | $0.64 | 0.584 | 0.692 | 254x |
| 250–500x | 61 | 35 | 36 | $96.59 | $0.55 | 0.593 | 0.491 | 768x |
| 500–1,000x | 67 | 41 | 39 | $93.97 | **$0.44** | 0.392 | 0.512 | 1,529x |
| 1,000x+ | 20 | 5 | 42 | $23.57 | $0.74 | 0.754 | 0.730 | 2,560x |

(The 1,000x+ row is mostly legacy October–November tickets on different pricing; Dec has 5.)

- At the asks, a ticket posted around 700x carried a median ask product of 1/1,529. Before any leg misses, the posted multiple was less than half of what the legs implied.
- GB-145's finding that "an independent tight add-on is credited at 99.4–99.9% of 1/ask" is a statement about the *marginal* quote at moderate depth. It does not hold near the additive floor. Under CLA-266's price model `P = A + f`, adding a leg with ask `a` changes fair value per dollar by the factor `value_ratio_after = a(A + f) / (A·a + f)`:

| Ask product before the add (A) | posted before | 97c add | 90c add | 85c add |
|---|---|---|---|---|
| 0.05 | ~19x | 0.999 | 0.997 | 0.995 |
| 0.01 | ~86x | 0.996 | 0.985 | 0.976 |
| 0.002 | ~278x | 0.986 | **0.953** | 0.927 |
| 0.0005 | ~476x | 0.977 | **0.922** | 0.881 |

(f = $0.0016. Computed with jq from the formula; nothing was fit.)

- **Interpretation for "add one leg".** Below about 50x, an added fair leg is close to free: it costs its ask in survival and pays close to 1/ask in multiple. Past about 250x posted, each added 90c leg costs 5–8% of fair value per dollar *even when it is perfectly calibrated*. Every non-strict leg adds its own shortfall on top (V4 −3.6 pp, V2 −3.0 pp).
- **Dollars at Blaine's ladder.** At the runbook's example $2.50 stake, a 500–1,000x ticket carried about $1.10 of fair value and a sub-20x ticket about $2.07, before any leg-selection loss. *Maya:* the CLA-311 caveat applies in reverse. Small tickets get worse RFQ prices than the additive model says, so the sub-20x value per dollar of 0.83 is measured, not assumed, and should be used as is.

---

## 8. Desk-check of the CLA-455 prototype (`CLA-455_scripts/cla455_marginal_add_gate.py`)

The CLA-455 script was not executed (Python is blocked here). Desk-checked line by line:

| ID | Defect | Effect | Fix in v2 |
|---|---|---|---|
| D1 | G-B computes `top_game_share` on the whole ticket after the add, whatever the candidate's game. A candidate from a new game is blocked whenever the ticket is already concentrated. | It blocks exactly the diversifying add the report recommends ("switch to a different game"). Example: 12 DET-CHI legs plus an NHL total NO gets `GB_TOP_GAME_SHARE_GT_50` and `GB_GAME_LEGS_GT_10`. | No concentration block. `SAME_GAME_ADD` label only when the candidate's game is already on the ticket. |
| D2 | `n_compliant` uses `vetoes()` (V1–V5), but `LENGTH_RATIO` was fit on prefixes compliant "ex V2, V4". | The label and its haircut refer to different leg sets. | Length haircut removed (it fails walk-forward, section 9). |
| D3 | The `LENGTH_RATIO` bucket is chosen by `n_after` (all legs), not by compliant prefix length. | The wrong haircut is applied on mixed tickets. | Removed with D2. |
| D4 | `*PROT` status is read from the caller's `cls`. | A mislabelled standard YES prop passes V5. | Derived from the ticker series (`…PROT`). |
| D5 | A player prop is recognised only by four dash-parts in the ticker. | `KXNBA2DPROT` tickers have three parts; 10 such legs exist Sep–Dec 25, and V4/V5 would miss them. | A player prop is a ticker with 4+ parts **or** a `…PROT` series. (The jq replay S9 still has the old rule; there are no such legs on Dec 26.) |
| D6 | `float(leg["ask"])` raises on a missing ask. | The gate crashes instead of blocking. | `V0_NO_ASK` BLOCK. |
| D7 | Only the before-add `credit_hat` is reported. | Says nothing about what this particular add does to value per dollar. | `value_ratio_after` plus a `VALUE_RATIO_LT_95` label, and `value_per_dollar_hat_after` from table 7. |

Validation of the ticker-derived classes against the extract's `cls` labels across all 13,076 Sep–Dec 25 ticket-legs: the only disagreement is those 10 `KXNBA2DPROT` legs (D5).

---

## 9. Walk-forward scoring of ticket-survival predictors

Actual placed tickets. Each predictor uses only earlier data (section 1).

| Era | Tickets | Wins | Predictor | Σ predicted | Brier | Log loss |
|---|---|---|---|---|---|---|
| Dec 1–25 | 221 | 2 | ask product | 7.26 | 0.01291 | 0.0455 |
| Dec 1–25 | | | length haircut (Sep–Nov ratios) | 5.78 | **0.01143** | **0.0386** |
| Dec 1–25 | | | rolling class offsets | 7.33 | 0.01257 | 0.0454 |
| Dec 26 | 34 | 2 | ask product | 2.80 | **0.06019** | **0.1720** |
| Dec 26 | | | length haircut (Sep–Dec 25 ratios) | 2.40 | 0.06557 | 0.1808 |
| Dec 26 | | | rolling class offsets | 2.50 | 0.06324 | 0.1770 |

Length ratios fit on Sep–Nov: k 1–5 1.007, 6–10 0.861, 11–20 0.803, 21–40 0.621, 41+ 0.271. The ratios fit on Sep–Dec 25 had an unstable 41+ cell (1.033 on very few survivors).

- The length haircut helped in December and hurt on Dec 26. The class offsets barely moved December, because the V4 offset flipped sign between eras (+1.7 pp Sep–Nov, −3.6 pp December; CLA-394 regime break) and the n/(n+200) shrinkage slowed the update.
- Two wins per test era gives almost no power. The length haircut is a symptom of the V3/V4 legs inside long tickets (sections 4–5). Once G-A blocks those legs, the strict prefixes need no haircut (section 6.1). **G-C retired; nothing promoted.**

---

## 10. Fixes, specified (all shadow; none promoted)

### 10.1 Features (computed when a candidate leg is considered)

| Feature | Definition |
|---|---|
| `ask` | Best ask of the candidate side at add time (the `*PROT` market for protected props) |
| `series`, `is_prot` | Ticker prefix before the first dash. `is_prot` is true when the series ends in `PROT` |
| `is_player_prop` | Ticker has 4 or more dash-separated parts, **or** `is_prot` |
| `side` | `yes` / `no` from the leg key |
| `game` | Second dash-part of the ticker (for example `26DEC26DETCHI`) |
| `A_before` | Product of the asks already accepted on the ticket |
| `f_floor` | Walk-forward additive dollar floor per contract (CLA-266; $0.0016 entering late December) |
| `same_game_before` | Number of accepted legs already from `game` |
| `credit_hat` | `A_before / (A_before + f_floor)` |
| `value_ratio_after` | `ask · (A_before + f_floor) / (A_before · ask + f_floor)` |
| `posted_after` | `1 / (A_before · ask + f_floor)` |
| `value_per_dollar_hat_after` | Table 7 lookup by `posted_after`, refit weekly on settled tickets only |

### 10.2 Gate (G-A, BLOCK, never WARN)

- `V0_NO_ASK`: ask missing or outside (0, 1).
- `V1_ASK_LT_80`: ask < 0.80.
- `V2_NCAAB`: NCAAB game (sport field, or series `KXNCAAMB…`).
- `V3_PLAYER_NO_CEILING`: player prop on the NO side.
- `V5_YES_PROP_NOT_PROT`: player prop on the YES side whose series is not `…PROT`.
- `V4_YES_PROP_LT_96`: player prop on the YES side with ask < 0.96 (behind the CLA-394 G1 regime gate if Blaine prefers; the standing research floor is 96c).

Labels (do not block): `SAME_GAME_ADD` (`same_game_before > 0`), `ADD_INEFFICIENT` (`credit_hat < 0.60`), `VALUE_RATIO_LT_95` (`value_ratio_after < 0.95`).

Retired from CLA-455: G-B game-concentration block (no penalty on strict legs, plus defect D1) and G-C length haircut (fails walk-forward). If Blaine wants an exposure cap per game across waves, keep the existing wave-overlap cap (CLA-293/299). That is risk control, not a hit-rate rule.

**Builder rule when a candidate is blocked:** move to the next candidate. Prefer a strict leg from a game not yet on the ticket (a tail-total NO at 90c+, or a `*PROT` 96c+ floor on a different player). Never drop to a tighter rung on the same player.

### 10.3 Pseudocode

```
accepted = []
for cand in pool sorted by descending ask (then kappa_mid / mid, CLA-176/207):
    rec = evaluate_add(accepted, cand, f_floor)      # cla487_marginal_add_gate_v2.py
    write rec to shadow file
    if rec.decision == "BLOCK": continue
    if rec.posted_after >= rung_target: accepted.append(cand); stop
    accepted.append(cand)
pre-bet audit: re-run vetoes() on every final leg from its ticker; any block -> BLOCK the ticket
post-mortem: sole-miss legs grouped by distinct leg; ledger by block code (table 3 layout)
```

Prototype: `CLA-487_scripts/cla487_marginal_add_gate_v2.py` (pure functions, no I/O, `build_shadow()` reproduces stage S9, eight asserts in `__main__`; **not executed**).

### 10.4 Executed shadow replay on Dec 26 (stage S9, `shadow_replay_d26.jsonl`)

| Decision | Rows | Hit | Ask |
|---|---|---|---|
| BLOCK | 1,170 | 84.9 | 89.2 |
| ADD_LABELLED (all `SAME_GAME_ADD`) | 198 | 94.4 | 94.8 |
| ADD_OK | 81 | 100 | 95.6 |

Blocks by code: V4 789, V3 375, V5 116, V2 6. The replay builds 15 tickets; 12 won against 7.6 expected, median posted 1.93x (floor included). This equals the strict no-cap arm in table 6.1, which cross-checks the ticker-derived classes against the extract classes.

### 10.5 Shadow-output schema `cla487.marginal_add.v2` (one JSON line per candidate considered)

```
schema, slate_date, wave_label, ticket_build_id, ts_pt,
candidate (ticker:side), ask, bid, mid, series, is_prot, is_player_prop, sport, game,
n_before, same_game_before, posted_before, posted_after,
f_floor, credit_hat, value_ratio_after, value_per_dollar_hat_after,
blocks [V0..V5], labels [SAME_GAME_ADD, ADD_INEFFICIENT, VALUE_RATIO_LT_95],
decision (BLOCK | ADD_LABELLED | ADD_OK), promoted=false
```

Grading, after settlement and only for released dates: join `y` on `candidate`. Report (a) unique-leg hit minus ask, Brier against the ask and against the base rate, and game-clustered z, by block code and label; (b) the conditional add-one table (4.3 layout) for accepted legs; (c) realized return per staked dollar against `value_per_dollar_hat_after` by rung.

### 10.6 Promotion criteria

1. **G-A V0, V1, V2, V3, V5** enforce standing orders. They need Blaine's sign-off to move from the shadow file into the builder and the pre-bet audit, but no statistic. Paper-run for at least 5 forward slates to confirm that the ticker-derived classes match the placer's own classes on 100% of legs.
2. **G-A V4** follows CLA-394 G1's own criteria. This brief adds only "block at add time, derived from the ticker".
3. **`SAME_GAME_ADD` → ordering preference ("new game first")**: only if, over at least 10 forward slates, the strict same-game conditional gap (table 4.3) falls below the strict new-game gap by at least 2 pp with game-clustered t ≥ 3.0, **or** paired RFQ quotes show the same-game credit haircut exceeding the measured survival lift by 3 pp or more with t ≥ 3.0. Otherwise it stays a label.
4. **`VALUE_RATIO_LT_95`** is arithmetic. It can be shown to Blaine next to each rung immediately on his OK, with the table 7 values refit weekly. It never blocks.
5. Every variant is counted: this brief adds 18 entries (`CLA-487_scripts/multiple_testing_ledger.jsonl`). One holdout stays untouched, and Dec 27+ results stay sealed until released.

---

## 11. By brief priority

- **Protected star floors.** `*PROT` YES at 96c+ went 50 for 50 in December (mean ask 97.2%) and 49 for 49 on Dec 26 (97.8%). That is consistent with calibration (0.972^50 = 0.24), not proof of an edge. YES props under 96c, standard or `*PROT`, are the largest single failure class: −3.6 pp in December, −6.1 pp on Dec 26, and 8 of 15 December sole misses. Anchor on 96c+ `*PROT` floors only, and never pair a player's floor with a ceiling on the same player (−10.8 ×10⁻³ covariance).
- **Right-tail breakouts.** No right-tail YES legs at 80c+ appear on these tickets in volume, so there is no evidence here (unchanged from CLA-455).
- **Independent extreme tail-total and spread boosters.** Strict tail NO legs, Dec 1–26: NBA 80–90c 85.3% against 84.8% (n 143, 40 games), NBA 90–95c 97.4% against 92.2% (n 39), NHL 80–90c 83.3% against 84.3% (n 42), NHL 90–95c 91.7% against 91.9% (n 24), NHL 95c+ 8 for 8. In Sep–Nov, the 80–90c tails ran short (NHL 72.2% against 83.0%, n 36, z −1.34; NBA 77.4% against 82.9%, n 62). **Prefer 90c+ tails from games not already on the ticket**, filtered by goalies, xG and referees as the standing orders say. Nested rungs of one total are positively correlated, and makers charge for that.
- **Dabble 16-leg accuracy.** There are no Dabble slips in these inputs. With 16 legs fixed, the lever is the swap, not the add. Two rules carry over: (1) never hold a floor and a ceiling on the same player in one slip, because they are negatively correlated; (2) swap the weakest leg for the highest-mid alternative (CLA-266: weakest leg 57.9% against 68.8% for the rest, 38 slips).
- **Combo multiplier efficiency.** This is the largest cost found here: $0.44–0.66 of fair value per staked dollar at 50–1,000x posted (table 7). Under the floor model, a 90c add at ~280x posted costs ~5% of value per dollar and at ~480x ~8%. Low rungs (< 20x) keep $0.83.
- **Pre-bet and post-mortem auditing.** Derive veto classes from the ticker, not from a caller label (D4, D5). BLOCK, never WARN. Post-mortems should report the two-sided ledger (table 3) and the conditional add-one table (table 4.3) per slate.
- **Sora (open-exploration note, revised).** The shared-frailty model is still the right tool, pointed at a different question. Fit one positive frailty variance per sport per game on strict legs (estimable from the pair covariances in 5.2) and use it for **cross-ticket exposure**: the probability that one game sinks several tickets in the same wave. Do not use it to haircut a single ticket's survival. That is a Devon/Maya brief on these same extracts, with no new data needed.

---

## 12. Limits

- Counterfactual tickets use only legs that were placed. The strict replacement supply in section 6.3 is a lower bound, and the "switch" column in 6.2 is an upper bound that assumes supply exists.
- Rows in the conditional and pair tables overlap heavily (leg reuse across tickets). Only clustered z values are significance statements, and none of the new strict-leg results reaches |t| 3.
- Dec 26 is one slate with heavily shared legs. It agrees with December directionally and is weak alone.
- Value per dollar is measured at the asks. Mids are lower, so true fair value per dollar is at or below table 7.
- Unique-leg counts depend on dedupe order. The same leg can carry different asks on different tickets. Table 3 uses the first-seen ask (Dec strict 383, Dec 26 strict 77). The strict-first pass behind section 6 keeps any qualifying instance (387 and 86).
- The team assignment for player pairs (first three letters of the player token) is an approximation. The same-player and class-pair results do not depend on it.
- `tl.jsonl` labels MLB props `TEAM_YES` (CLA-266 trap). No MLB leg is in the December or Dec 26 windows.
- Sibling briefs written the same evening, not re-read here and not independent of these tickets: CLA-488 reports a paid-price ratio A/P of 0.47 at 500x+, in line with table 7's 0.44 at 500–1,000x. CLA-486 reports a walk-forward `*PROT` threshold of 95c rather than 96c. This brief keeps the 96c standing research floor in V4. If Blaine adopts 95c, only the `PROT_YES_MIN_ASK` constant changes.

## 13. Files

`research/claude_architect/reports/CLA-487_scripts/`:
- `README.md`: inputs, stage programs S1–S11, golden values, traps
- `legs_a.jsonl` (13,076), `legs_b.jsonl` (1,449), `pos.jsonl` (14,525), `pairs.jsonl` (106,942), `class_offsets_wf.jsonl` (44 slates)
- `shadow_replay_d26.jsonl` (1,449 `cla487.marginal_add.v2` records)
- `cla487_marginal_add_gate_v2.py`: corrected gate, not executed
- `multiple_testing_ledger.jsonl` (18 entries)
