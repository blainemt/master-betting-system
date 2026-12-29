# CLA-731: Leg-selection rules from CLA-684 (walk-forward validation of CLA-659: live and sharp-market integration, reverse-engineered top traders), pass 2

Author: Claude Architect, worker 6. Written 2026-12-28, 08:31 to about 09:05 PT.

This builds on CLA-684 (`cla-684_walk_forward_validation_follow_through_on_report_cla_659_liv.md`) and does not repeat its tests. It adds six things:
- a join of every placed `*PROT` leg to its standard-market twin quote, which tests the veto against a tight mid rather than the ask;
- a dose-response curve;
- game, player and pair dependence checks;
- a nested walk-forward choice of the veto margin;
- the Dec 26 tickets, which CLA-684 did not replay;
- an in-play audit of the 96c+ tier.

It then turns the results into leg-selection rules for Kalshi protected ladders (100x, 250x, 500x, 1000x) and for Dabble 16-leg slips.

Scope: NBA, NFL, NHL, NCAAB, NCAAF and MLB only. The measured results are NBA player props, because the as-of book exists only there. This is research only:
- I placed no bets and sent or accepted no RFQs.
- I opened no SQLite database or `-wal`/`-shm` file.
- I edited no production code, restarted nothing and ran no git command.
- I read no secret.
- I read no result for a game on or after Dec 27, 2026. Every leg is dated Dec 21–26, and the 3 Dec 26 fills that carry a Dec 27+ leg are excluded.

Tooling: `python3` needed approval in this runner, so every number comes from inline `jq`. The programs and check values are in `CLA-731_scripts/README.md`. My extract reproduces CLA-684's headline split exactly (vetoed 59 of 80, kept 145 of 160).

---

## Executive summary

1. **The veto is not just the ask sitting above the mid.** 445 of 550 placed `*PROT` YES legs have a tight (≤ 5c) quote on the standard twin market (same player, stat and rung, with `PROT` removed from the ticker). The two contracts settled the same way on every joined leg. Inside 90–96c:
   - Kept legs hit **119 of 131 (90.8%)** against a twin mid of **90.4**, so they are calibrated to the mid.
   - Vetoed legs hit **52 of 71 (73.2%)** against a twin mid of **89.2**, which is **16 pp below the market**.
   - The gap in residuals against the mid is −16.4 pp, game-clustered z −2.67.

   The twin quote is usually later than placement (median 2.2 h later), so the market had more information than the bot did at placement and still did not price these misses in.
2. **The effect is a step at −3c, not a gradient.** By book gap `pwf − ask`:
   - ≤ −10c: 78.6% (n 14)
   - −10 to −5c: 77.8% (n 18)
   - −5 to −3c: 70.8% (n 48)
   - −3 to 0c: 90.5% (n 126)
   - 0 to +3c: 90.6% (n 32)

   The twin mid barely moves across these bins (88.6 to 90.3). A nested walk-forward that picks the margin on earlier dates chose **0.03 once and 0.04 three times**. On the test dates, legs vetoed under the chosen margin hit 23 of 32 and kept legs hit 99 of 114.
3. **The veto is leg-specific. It does not mark a game or a player.**
   - Kept legs in games that also hold a vetoed leg hit **91.6% (143 legs)**.
   - Kept legs of a player who had a vetoed leg that day hit **31 of 33**.
   - That player's other-family legs hit **30 of 32** (kept) and **19 of 19** (96c+).
   - Different-player legs in the same game are close to independent. Kept pairs show **2 double misses against 3.2 expected**, and mixed kept–vetoed pairs 8 against 5.9.

   No game cap or player ban should follow from a veto. Switch the leg, not the game.
4. **A tier table for placed `*PROT` YES legs.** Prices are asks; the twin column is hit minus the twin mid.

   | Tier | Legs | Hit | Ask | Hit − ask | Hit − twin mid |
   |---|---:|---:|---:|---:|---:|
   | P96 (≥ 96c) | 71 | 100% | 97.6 | +2.4 | +6.6 |
   | KEPT (90–96c, book gap > −3c) | 158 | 90.5% | 92.5 | −2.0 (SE 1.9) | +0.8 (SE 2.1) |
   | VET (90–96c, book gap ≤ −3c) | 80 | 73.8% | 92.1 | **−18.3 (SE 5.8)** | **−16.0 (SE 6.3)** |
   | Under 90c | 241 | 78.4% | 84.0 | −5.5 | −3.5 |

   The CLA-296/CLA-369 finding that "`*PROT` under 96c runs about −6 pp" is almost entirely the VET subset.
5. **The 96c+ tier is thinner than its 71 of 71 suggests.** Only **24 of the 71 legs have a verified pregame placement (24 of 24 hit, ask 96.9)**. The other 47 have no placement or tip stamp; 32 of them are from Dec 26, and 18 were bought at 99c or higher. CLA-700 found the Dec 26 D26LATE waves were all placed in-game. The 96c floor stays the live rule, but its evidence is about 24 pregame legs, not 71.
6. **Dec 26 tickets (new).**
   - 37 Dec 26 fills carry no Dec 27+ leg. Of these, 17 hold `*PROT` legs, and 15 of those hold at least one vetoed leg ($89.12 staked).
   - 19 distinct vetoed legs appear **102 times across 12 of those tickets**. The most-copied leg is on 12 tickets.
   - Eight of the 15 tickets lost a vetoed leg, but **none was lost only to vetoed legs**: each also had at least one other `*PROT` miss.

   As in CLA-684, the veto rescues no ticket. Its value is compounding. Per leg, ln(hit/ask) is −0.022 for KEPT and −0.222 for VET. The 15 vetoed legs on the 126-leg D26_PROT_1000X ticket therefore cut its P(win) to about **1/20 of what 15 kept legs at the same asks would give** (0.80¹⁵ against 0.978¹⁵).
7. **Ladders built only from 90c+ `*PROT` legs cannot pay at ask pricing.** Reaching 100x with KEPT legs at 92.5c takes 59 legs and gives P(win) ≈ 0.28% against 1% break-even. Mixing KEPT and P96 at 94.1c takes 76 legs and gives 0.57% against 1%. Ladders need boosters whose hit rate is above their price (CLA-403: total NO +6.7 pp at 85–96c), and a ticket-level budget on Σ ln(hit/ask) (rule M1).
8. **Verdict.**
   - **KEEP the 96c `*PROT` floor (R1) as the live research rule.**
   - **Do not promote VT-684-1.** Add a **shadow-only carve-out R2**: admit 90–96c `*PROT` YES only when it is KEPT and passes every other gate, with leg p of record = min(twin mid, ask).
   - R2 would roughly triple `*PROT` anchor supply (229 placed legs against 71). On this sample, P96 plus KEPT hit 93.4% against 94.1c (−0.6 pp, SE 1.3).
   - It fails promotion for three reasons. The clustered t is −2.8 to −3.0 depending on the estimator. It does not survive Holm across 87 cumulative looks. The Dec 26 forward slate is weaker: KEPT 30 of 34, −4.4 pp against the ask.
   - Blaine has not reviewed it.
   - Standing rules are unchanged:
     - Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop.
     - Dabble slips have exactly 16 legs.
     - A capped safer rung means switching to a different player, never moving to a tighter rung.
     - Stakes are in dollars.

---

## 1. What was verified and what was not

| Claim | Status |
|---|---|
| Every number in sections 2–6 | **Verified**: inline jq in this session over files under `research/claude_architect/reports/` (README) |
| Reproduction of CLA-684 split (59/80 vs 145/160) | **Verified**: dedupe = first placement ask inside 90–96c per ticker |
| Twin mid = the tracked standard market with identical player, stat, rung | **Verified by ticker** (`PROT` removed); outcomes identical on all joined legs (0 mismatches) |
| Twin mid timing | **Verified**: later than the first placement on 287 of 359 stamped legs, median +2.2 h; it is the last pre-tip tracked quote, never a post-tip quote |
| `pwf` uses only pre-decision data | **Inherited from CLA-684** (expanding refit, `d < D`; open book about 12 h before tip) |
| Pregame status of 96c+ legs | **Verified for 24 legs only**; 47 lack a placement or tip stamp |
| Dabble effect | **Not measured.** No graded Dabble legs with an as-of book exist for Dec 16–26; section 7 is arithmetic |
| Safer-rung (same family) substitute | **Untested**: the placed set holds no same-family lower rung of any vetoed leg |
| Exposure-cap values in section 6 | **Design choices**, not fitted; labelled as such |

---

## 2. T-A: the veto against the twin mid (new)

**Why it matters.** The house standard (CLA-184, CLA-369, CLA-684) is that the tight Kalshi mid is the leg probability. Placed `*PROT` legs carry no bid, so CLA-684 could only compare against the ask, which sits about 2 pp above the mid on `*PROT`. If vetoed legs simply had a low mid, the veto would duplicate a floor on the mid and add nothing. The standard twin gives a tight mid for 85% of placed `*PROT` legs.

**Placed `*PROT` YES, 90–96c, twin tight (width ≤ 5c):**

| Group | Legs | Hit | Mean ask | Twin mid | Hit − twin mid |
|---|---:|---:|---:|---:|---:|
| Kept | 131 | 119 (90.8%) | 92.6 | 90.4 | +0.4 |
| Vetoed | 71 | 52 (73.2%) | 92.0 | 89.2 | **−16.0** |
| Difference (game-clustered) | | −17.6 pp, z −2.83 | | | −16.4 pp, z −2.67 |

**Crossed with a low-mid flag** (twin mid < ask − 2c):

| Veto | Twin mid < ask − 2c | Legs | Hit | Twin mid | Ask |
|---|---|---:|---:|---:|---:|
| Kept | no | 66 | 89.4% | 90.8 | 92.4 |
| Kept | yes | 65 | 92.3% | 89.9 | 92.8 |
| Vetoed | no | 25 | 80.0% | 90.6 | 92.0 |
| Vetoed | yes | 46 | 69.6% | 88.5 | 92.0 |

Reading:
- A low twin mid alone does not predict a miss: kept legs with a low mid hit 92.3%.
- The veto works whether or not the mid is low (80.0% and 69.6%).
- The two signals stack, but the veto carries most of the weight.
- **The book open line holds information the Kalshi tight mid had not absorbed hours later.** That fits the CLA-659 mechanism hypothesis (makers anchor on a stale rung shape), but it is not a proof of it.

**Same estimator, two answers.** My game-clustered z for the CLA-684 headline split is −3.03 (sandwich, no small-sample factor; −2.98 with the G/(G−1) factor, G = 33). CLA-684 reported −2.78 for the same counts. The t = 3 bar therefore sits inside the choice of estimator. I treat the rule as **not past t = 3** and use CLA-684's conservative figure for promotion.

---

## 3. T-B to T-E: shape, threshold, dependence (new)

### 3.1 T-B dose-response (placed `*PROT` YES, 90–96c)

| Book gap `pwf − ask` | Legs | Games | Hit | Ask | Twin mid (n) | Points legs |
|---|---:|---:|---:|---:|---|---:|
| ≤ −0.10 | 14 | 10 | 78.6% | 91.9 | 88.6 (10) | 9 |
| −0.10 to −0.05 | 18 | 12 | 77.8% | 91.8 | 89.1 (14) | 11 |
| −0.05 to −0.03 | 48 | 24 | 70.8% | 92.2 | 89.4 (47) | 19 |
| −0.03 to 0 | 126 | 29 | 90.5% | 92.5 | 90.3 (107) | 7 |
| 0 to +0.03 | 32 | 21 | 90.6% | 92.5 | 90.3 (27) | 1 |
| > +0.03 | 2 | 2 | 100% | 90.0 | 85.8 (2) | 0 |

There is a step at −0.03 and no slope on either side. Two consequences:
- The rule should be a **binary veto, not a probability**, which agrees with CLA-684's Brier result that the book is ranking-only.
- A bigger book gap does not mean a bigger miss rate, so a graded haircut is not supported.

### 3.2 T-C nested walk-forward choice of the margin

For each test date D, I chose m ∈ {0, 0.01, …, 0.06} to minimise the two-group Brier score on placed legs dated before D, then scored D.

| Test date | Training legs | Chosen m | Vetoed | Kept |
|---|---:|---:|---|---|
| Dec 22 | 94 | 0.03 | 4 of 5 | none |
| Dec 23 | 99 | 0.04 | 10 of 15 | 47 of 54 |
| Dec 25 | 168 | 0.04 | 1 of 2 | 15 of 17 |
| Dec 26 | 187 | 0.04 | 8 of 10 | 37 of 43 |
| **Pooled** | | | **23 of 32 (71.9%)** | **99 of 114 (86.8%)** |

The margin is stable at 3–4c. At 0.04 the Dec 26 forward split weakens to 80% against 86%. The rule keeps CLA-659's pre-registered **0.03**. 0.04 is logged as a sensitivity field (`veto_m04`), not as a second rule. Kept legs at 86.8% on the test dates are 5–6 pp below a 92.5c ask, which is why R2 prices kept legs at the twin mid, not the ask (section 5).

### 3.3 T-D game and player spillover

| Population | Legs | Hit |
|---|---:|---:|
| Kept legs in a game that holds ≥ 1 vetoed leg | 143 (27 games) | 91.6% |
| Kept legs in games with no vetoed leg | 17 (4 games) | 82.4% |
| Kept-band legs of a player with a vetoed leg that day | 33 | 93.9% |
| Kept-band legs of other players | 127 | 89.8% |
| Other-family legs of vetoed players, KEPT | 32 | 30 hit |
| Other-family legs of vetoed players, P96 | 19 | 19 hit |
| Other-family legs of vetoed players, VET | 27 | 19 hit |

A veto points at one market (player × stat × rung). It is not a game-level or player-level shock. Vetoed legs spread over 29 games: 8 games have 1, 7 have 2, and 14 have 3–6.

### 3.4 T-E within-game pair dependence (one leg per player per day)

| Pair type | Pairs | Both missed | Expected if independent |
|---|---:|---:|---:|
| Kept × kept, same game | 234 | 2 | 3.24 |
| Vetoed × vetoed, same game | 45 | 4 | 4.43 |
| Kept × vetoed, same game | 159 | 8 | 5.9 |

Different-player `*PROT` floors in one game are close to independent. This agrees with CLA-403, CLA-348 and CLA-399: same-game caps are about fill price and exposure, not accuracy. Same-player stacks do couple (CLA-362: 3.8x; CLA-721: 23 against 6.9), and that rule stands.

### 3.5 T-F substitute supply

On Dec 21, 23, 25 and 26, every vetoed leg had at least 15 different-player KEPT or P96 legs on the same slate inside the *placed* set alone (at least 9 in other games). On Dec 22 it had none: 5 vetoed, 0 kept, 0 at 96c+. This is the CLA-684 gap, and it is the case where R2 must **skip the slot**, never fall back to the vetoed leg. CLA-723 found that switching players is always possible in the full pool. The placed set is a lower bound.

---

## 4. T-G and T-H: tiers, in-play audit and Dec 26 tickets

### 4.1 Admission tiers (placed `*PROT` YES, Dec 21–26; SE game-clustered)

| Tier | Legs | Games | Hit | Wilson 95% | Price | Hit − price | Twin n | Hit − twin mid | Brier (vs price) | ln(hit/price) |
|---|---:|---:|---:|---|---:|---|---:|---|---:|---:|
| P96 | 71 | 24 | 100% | 94.9–100 | 97.6 | +2.4 (0.2) | 39 | +6.6 (0.5) | 0.00072 | +0.024 |
| KEPT | 158 | 31 | 90.5% | 84.9–94.2 | 92.5 | −2.0 (1.9) | 134 | +0.8 (2.1) | 0.0859 | −0.022 |
| VET | 80 | 29 | 73.8% | 63.2–82.1 | 92.1 | −18.3 (5.8) | 71 | −16.0 (6.3) | 0.2283 | −0.222 |
| Under 90c | 241 | 34 | 78.4% | 72.8–83.1 | 84.0 | −5.5 (2.9) | 211 | −3.5 (3.2) | 0.1688 | −0.068 |
| **R1 only (P96)** | 71 | 24 | 100% | 94.9–100 | 97.6 | +2.4 | | | | +0.024 |
| **R1 + R2 (P96 + KEPT)** | 229 | 33 | 93.4% | 89.5–96.0 | 94.1 | −0.6 (1.3) | 173 | +2.1 (1.6) | 0.0595 | −0.007 |
| All 90c+ (no veto) | 309 | 34 | 88.3% | 84.3–91.5 | 93.6 | −5.2 (1.9) | 244 | −3.1 (2.3) | 0.1032 | −0.057 |
| KEPT, Dec 26 only | 34 | 6 | 88.2% | 73.4–95.3 | 92.7 | −4.4 (3.6) | 33 | −2.7 (3.7) | 0.1068 | −0.049 |
| P96, Dec 26 only | 32 | 7 | 100% | 89.3–100 | 97.8 | +2.2 | 18 | +7.4 | 0.00063 | +0.022 |

The P96 twin gap of +6.6 is not an edge. Many 96c+ asks were in-play quotes on a player who had nearly reached the rung, compared against a pre-tip standard mid (section 4.2).

### 4.2 In-play audit (placement epoch against tip)

| Tier | Pregame verified | In play | Timing unknown |
|---|---|---|---|
| P96 | **24 of 24 hit, ask 96.9** | 0 | 47 of 47 hit (32 Dec 26; 18 at 99c+) |
| KEPT | 109 of 120 (90.8%), ask 92.4 | 2 of 2 | 32 of 36 (34 Dec 26) |
| VET | 39 of 55 (70.9%), ask 91.6 | 4 of 5 | 16 of 20 (19 Dec 26) |

The pregame KEPT and VET rows confirm the split with in-play legs removed: 90.8% against 70.9%. The pregame 96c+ evidence is 24 legs. A one-sided 95% lower bound for 24 of 24 is 88.3%, so R1 is supported but not proven above its price.

### 4.3 Dec 26 tickets (new; Dec 27+ legs excluded)

| Item | Value |
|---|---:|
| Dec 26 combo fills | 40 |
| Fills with a Dec 27+ leg (excluded, holdout) | 3 |
| Clean fills | 37 |
| Clean fills with `*PROT` legs | 17 |
| …holding ≥ 1 vetoed leg | **15 ($89.12 staked)** |
| …of which a vetoed leg missed | 8 |
| Tickets lost only to vetoed legs | **0** |
| Vetoed-leg appearances / distinct legs / tickets | 102 / 19 / 12 |
| Most copies of one vetoed leg | 12 (`KXNBAPTSPROT-26DEC26MEMLAC-MEMCCOWARD23-10`, hit) |

The three D26 PROT ladder tickets were the largest:
- D26_PROT_250X: 99 legs, 73 `*PROT`.
- D26_PROT_500X: 113 legs, 80 `*PROT`.
- D26_PROT_1000X: 126 legs, 85 `*PROT`.

Of their `*PROT` legs, 48, 54 and 59 were under 96c. Each carried 14–15 vetoed legs, of which 3 missed, and each had 8–10 `*PROT` misses in total. Every `*PROT` leg under 96c is blocked by R1 already. These tickets show that the 96c floor was not enforced on Dec 26, which CLA-693 traced to the `is_prop` and `prot_prop` detection gap.

---

## 5. Leg-selection rules

### 5.0 Standing rules (unchanged, restated so the lint can cite them)

- **S1** Protected Picks on for every Kalshi parlay. `*PROT` mandatory on every YES player prop (series-suffix check, not substring: the Protas trap in CLA-709 and CLA-712).
- **S2** No NCAAB legs on live tickets. Core 6 sports only; no soccer, tennis or UFC.
- **S3** No player NO ceiling traps. If a safer rung is capped, switch to a different player; never move to a tighter rung of the same player.
- **S4** Dabble slips have exactly 16 legs.
- **S5** Stakes in dollars. Prices are the market ask at placement, checked against the probability floor using the leg p of record.

### 5.1 Inclusion thresholds

| Rule | Leg class | Admit when | Leg p of record | Status |
|---|---|---|---|---|
| **R1** | `*PROT` YES player floor | ask ≥ 0.96, verified pregame (placement < trusted tip − 5 min; trusted tip = min(ESPN, Odds API) per CLA-700/704), width ≤ 5c on the twin if quoted | min(twin mid, ask) when a twin is tight, else ask − 0.01 | **Live research rule (existing)** |
| **R2** | `*PROT` YES, NBA, 0.90 ≤ ask < 0.96 | KEPT: `pwf > ask − 0.03` with VT-684-1 parameters; twin tight (≤ 5c); twin mid ≥ Blaine's floor; all v3 gate rules pass | **min(twin mid, ask)** | **Shadow only.** Blocked live by R1 until promoted |
| R2-x | `*PROT` YES, non-NBA, 90–96c | never (no as-of book model) | — | Blocked by R1 |
| R3 | Boosters (tail-total NO, filtered) | existing booster rules (CLA-403, CLA-643); total NO only | tight mid | Unchanged |

### 5.2 Vetoes

| Veto | Condition | Scope | Evidence |
|---|---|---|---|
| **V1 book gap** | NBA `*PROT` YES, 0.90 ≤ ask < 0.96, `pwf ≤ ask − 0.03` | Every ladder rung and every wave; Dabble NBA floors as a tie-break only (section 7) | −16.0 pp against twin mid; step at −3c; 0.03–0.04 chosen walk-forward |
| V1-cap | Never fire V1 at ask ≥ 0.96 | — | 35 of 35 would-be vetoes at 96c+ hit (CLA-684) |
| V1-miss | Book open line missing, ambiguous name key, or `book_main_ts > now` | Treat as NOT_EVALUATED. Under R2 that means **not admitted**; R1 legs are unaffected | Missing evidence never passes |
| V2 width | Twin width > 5c | R2 not admitted | CLA-363 |
| V3 in-play | Placement after trusted tip | R1 and R2 not admitted | 18 of 47 unstamped P96 legs at 99c+; CLA-375, CLA-700 |
| **No game veto** | A V1 fire does not block other legs in the game | — | Kept legs in V1 games 91.6% |
| **No player ban** | A V1 fire does not block that player's other families | — | 30 of 32 KEPT, 19 of 19 P96 |

### 5.3 Substitution order when V1 fires (or a cap binds)

1. **A different player, KEPT or P96, in a different game**, at ask ≥ (vetoed ask − 0.01) or ≥ 0.96. The player must not already be on the ticket. This is the default, and it held for every vetoed leg on 4 of 5 slates.
2. A different player in the same game, if the per-game cap allows. The pair test shows no accuracy cost.
3. The same player, **different stat family**, KEPT or P96, only if that player has no other leg on the ticket (one leg per player per ticket, CLA-717 and CLA-721).
4. The same player and family at a **safer** rung (lower N on a YES floor), only if it passes V1 on its own and is not at its exposure cap. **Untested**: there is no placed example.
5. **Never a tighter rung of the same player** (S3). If none of 1–4 exists (the Dec 22 case), leave the slot empty and rebuild the ticket to a lower ladder rung rather than keep the vetoed leg.

### 5.4 Exposure caps

| Cap | Value | Basis |
|---|---|---|
| E1 legs per player per ticket | 1 | CLA-717, CLA-721 (same-player double misses 23 against 6.9) |
| E2 legs per game per ticket | Existing cap (≤ 3) | Fill and price only. This pass finds no accuracy basis (pair test 2 against 3.2) |
| **E3 copies of one leg per slate** | **≤ 4 tickets, and ≤ $20 of summed stake on tickets carrying it** | **Design choice.** On Dec 26 one vetoed leg sat on 12 tickets; a single miss there kills every copy, because one miss pays zero (CLA-401). CLA-391's wave-overlap cap is the closest tested rule |
| E4 sub-96c `*PROT` share | 0 live (R1). Under shadow R2: ≤ 40% of a ticket's `*PROT` legs | Keeps the ticket's anchors weighted to P96 while R2 is unproven |
| E5 ticket leg count | ≤ 30 legs for 100x–250x and ≤ 40 for 500x–1000x, unless a booster lane supplies hit/price ≥ 1 | Dec 26 ladders at 99–126 legs. CLA-716: 21+ leg tickets fall short only through `*PROT` under 96c, NCAAB or reuse |

### 5.5 Independence requirements

- **I1** Different-player `*PROT` floors in one game count as independent for ticket P(win). The measured pair excess is not significant.
- **I2** Same-player legs are dependent: E1 applies.
- **I3** A floor that is anti-aligned with a booster in the same game (for example a star's points floor with a same-game total NO Under) needs the CLA-380 anti-aligned check. Not tested here.
- **I4** Cross-game legs are independent (CLA-087, CLA-683: rho about 0.002).

### 5.6 Multiplier efficiency (rule M1)

The ticket win probability relative to break-even is about Π(hit_i / price_i), before RFQ markup. Track the **ticket log budget** B = Σ ln(p_record_i / ask_i), where p_record is the leg p of record:
- P96: about +0.02 per leg (upper bound).
- KEPT: −0.022 per leg against the ask, about +0.00 against the twin mid.
- VET: −0.222 per leg (blocked).
- Under 90c `*PROT`: −0.068 per leg (blocked).

Rule M1 is to block a ticket when B < −0.25. On the measured rates that allows about 11 KEPT legs priced at the ask and no VET leg. This complements the CLA-716 edge budget Σ ln(p̂/mid).

**Ladder arithmetic: tickets built only from one tier** (legs needed = ln M / −ln price; P(win) = hit^legs):

| M | Tier (price, hit) | Legs needed | P(win) | P(win) × M |
|---:|---|---:|---:|---:|
| 100 | KEPT at ask (0.925, 0.905) | 59 | 0.28% | 0.28 |
| 100 | KEPT if the RFQ priced at the twin mid (0.904, 0.905) | 46 | 1.05% | 1.05 |
| 100 | P96 + KEPT mix (0.941, 0.934) | 76 | 0.57% | 0.57 |
| 100 | All 90c+, no veto (0.936, 0.883) | 70 | 0.02% | 0.02 |
| 100 | VET (0.921, 0.738) | 56 | ~0 | ~0 |
| 250 | P96 + KEPT mix | 91 | 0.20% | 0.51 |
| 500 | P96 + KEPT mix | 102 | 0.09% | 0.47 |
| 1000 | P96 + KEPT mix | 114 | 0.04% | 0.43 |

Reading: no tier of 90c+ `*PROT` floors reaches any ladder rung at break-even when priced at the ask. Even the cleanest mix loses about half its value, and removing the veto costs two orders of magnitude at 100x. Ladders must get most of their multiplier from legs whose true hit rate exceeds their price. Today the only such class is filtered total NO boosters (CLA-403). The `*PROT` floors anchor; they cannot carry the multiplier. CLA-707 reached the same conclusion from the other side: compliant tickets top out near 25x posted.

---

## 6. Worked examples (Dec 26, real legs)

**E1, veto then switch player.**
- Jalen Suggs points 10+ `*PROT` YES, ask 0.91. `pwf` 0.854, book gap −0.056, so V1 fires. Twin mid 0.885. The leg **missed**.
- Substitute (order 1): Trey Murphy III threes 1+ `*PROT`, ask 0.95, `pwf` 0.929 (gap −0.021, KEPT), twin mid 0.935, NOP–BKN rather than TOR–ORL. It **hit**.
- On a $5.00 ticket the substitution changes price by 0.95/0.91, and ticket P(win) by about 0.905/0.738 under the tier rates.

**E2, veto on a rebound floor.**
- Brice Sensabaugh rebounds 2+ `*PROT`, ask 0.92, `pwf` 0.872 (gap −0.048), so V1 fires. Twin mid 0.885. It **missed**.
- No same-family safer rung was in the pool, so the substitute is a different player (order 1).

**E3, a veto that costs a winner.**
- Cooper Flagg points 20+ `*PROT`, ask 0.92, `pwf` 0.795 (gap −0.125), so V1 fires. Twin mid 0.895. It **hit**, and it sat on 8 tickets.
- V1 is a probability statement: vetoed legs still hit 74%. Copy cap E3 would have held it to 4 tickets whether or not it was vetoed.

**E4, borderline kept leg.**
- Dejounte Murray rebounds 2+ `*PROT`, ask 0.92, `pwf` 0.891 (gap −0.029), so it is KEPT by 0.1c. It **missed**.
- At the walk-forward-chosen margin of 0.04 it is still kept. Leg p of record = min(0.895, 0.92) = 0.895. That is below a 0.90 floor, so under R2 with Blaine's 90% floor it is **not admitted** on the mid test.

**E5, ticket lint on D26_PROT_1000X** (126 legs, 85 `*PROT`, 59 under 96c, 15 VET):
- R1 blocks all 59 sub-96c `*PROT` legs (live rule).
- Under shadow R2, 15 VET legs are blocked and the remaining 44 sub-96c legs are KEPT candidates. E4 then limits KEPT to 40% of `*PROT` legs.
- M1 blocks the ticket as built: B ≈ 15 × (−0.222) + 44 × (−0.022) ≈ −4.3.
- E5 blocks it on leg count as well.
- Action: rebuild at ≤ 40 legs, using P96 anchors, KEPT legs within the budget, and filtered total NO boosters for the multiplier, or step down a ladder rung.

**E6, Dabble 16-leg slip** (arithmetic): see section 7.

---

## 7. Dabble 16-leg slips

There are no graded Dabble legs with an as-of book in the test window, so nothing here is measured on Dabble.

- **D1** Exactly 16 legs, always. A veto replaces a leg and never shortens the slip.
- **D2** For each NBA player floor on a slip, look up the Kalshi standard twin at the same line. If the twin quote is 90–96c and V1 fires on it, swap the leg for the best non-flagged candidate. Evidence is weaker than for `*PROT`: tracked standard YES legs show −15.1 pp (z −2.07), but placed standard YES legs are null (13 of 15 against 15 of 17, CLA-684). So D2 is a **tie-break and swap-on-equal-price rule**, not a hard veto.
- **D3** The per-game cap stays max(3, ⌈16/games⌉) (CLA-722). Per pair test T-E, a V1 fire does not reduce other legs from that game.
- **D4** On NHL slates, finalize after goalie and injury reports (about 2:30 PM PT). V1 does not apply to NHL: it is inert there (CLA-684 W7).
- **E6 worked arithmetic.** A slip holds 3 NBA floors whose twins V1 flags. Swapping all three for kept candidates at the same Dabble price multiplies slip P(win) by about 1.13³ ≈ 1.44 under the NO-ceiling union rates, or 1.23³ ≈ 1.86 under the `*PROT` rates. The placed-standard null argues for the lower figure or none. Log every swap in the shadow so the factor can be measured.

---

## 8. Implementable spec

### 8.1 Pre-bet lint (pseudocode; the jq equivalent of the leg stage is executed in the README)

```python
def lint_leg(leg, params, now, floor_p):
    """leg: ticker, side, sport, fam, rung_n, is_prot_series, ask, placement_ts, trusted_tip,
       book_n0, book_p0, book_ts, twin_ask, twin_bid. params: VT-684-1 row (r by fam, c_yes)."""
    out = {"missing": [], "tier": None, "admit": False, "reasons": []}
    if leg.side == "yes" and leg.is_player_prop and not leg.is_prot_series:
        return block(out, "S1_unprotected_yes_prop")          # series-suffix check, not substring
    if leg.sport == "NCAAB":
        return block(out, "S2_ncaab_live")
    if leg.trusted_tip is None:
        out["missing"].append("trusted_tip"); return block(out, "NOT_EVALUATED")
    if leg.placement_ts >= leg.trusted_tip - 300:
        return block(out, "V3_in_play")
    twin_tight = leg.twin_bid is not None and leg.twin_ask - leg.twin_bid <= 0.05
    twin_mid = (leg.twin_ask + leg.twin_bid) / 2 if twin_tight else None
    p_rec = min(twin_mid, leg.ask) if twin_mid is not None else leg.ask - 0.01
    if leg.is_prot_series and leg.side == "yes":
        if leg.ask >= 0.96:
            out["tier"] = "P96"
        elif leg.ask >= 0.90 and leg.sport == "NBA":
            if None in (leg.book_n0, leg.book_p0, leg.book_ts) or leg.book_ts > now:
                out["missing"].append("book_open"); return block(out, "NOT_EVALUATED")
            pwf = vt684_pwf(leg, params)                     # NB inversion + c_yes, CLA-684 s8.1
            out["pwf"], out["book_gap"] = pwf, pwf - leg.ask
            out["veto_m04"] = pwf <= leg.ask - 0.04          # sensitivity only
            if pwf <= leg.ask - 0.03:
                out["tier"] = "VET"; return block(out, "V1_book_gap")
            if not twin_tight:
                out["tier"] = "KEPT"; return block(out, "V2_no_tight_twin")
            out["tier"] = "KEPT"
            if not SHADOW_R2_PROMOTED:
                return block(out, "R1_floor_96c")             # live: shadow-scored only
        else:
            out["tier"] = "LT90"; return block(out, "R1_floor_96c")
    if p_rec < floor_p:
        return block(out, "floor_on_p_record")
    out.update(admit=True, p_record=p_rec)
    return out

def lint_ticket(legs, slate_copies, slate_dollars, stake):
    if any(not l["admit"] for l in legs): return "REBUILD"
    players = [l.player_key for l in legs]
    if len(players) != len(set(players)): return "BLOCK_E1_same_player"
    if any(slate_copies[l.ticker] >= 4 or slate_dollars[l.ticker] + stake > 20.0 for l in legs):
        return "BLOCK_E3_copies"
    prot = [l for l in legs if l.is_prot_series]
    if prot and sum(l["tier"] == "KEPT" for l in prot) / len(prot) > 0.40: return "BLOCK_E4"
    B = sum(math.log(l["p_record"] / l.ask) for l in legs)
    if B < -0.25: return "BLOCK_M1_budget"
    if len(legs) > (30 if target_mult <= 250 else 40) and not booster_lane_ok(legs): return "BLOCK_E5"
    return "PASS"
```

`NOT_EVALUATED` is never a pass. Every block names its rule, so post-mortems can count blocks by rule.

### 8.2 Substitution search (pseudocode)

```python
def substitute(vetoed, pool, ticket):
    on_ticket = {l.player_key for l in ticket}
    def ok(c):  # c already linted with tier P96 or KEPT(admitted)
        return c.ticker != vetoed.ticker and c.admit and c.player_key not in on_ticket \
               and (c.ask >= vetoed.ask - 0.01 or c.ask >= 0.96) and copies_ok(c)
    tiers = [
        lambda c: c.player_key != vetoed.player_key and c.game != vetoed.game,
        lambda c: c.player_key != vetoed.player_key and game_cap_ok(c, ticket),
        lambda c: c.player_key == vetoed.player_key and c.fam != vetoed.fam,
        lambda c: c.player_key == vetoed.player_key and c.fam == vetoed.fam and c.rung_n < vetoed.rung_n,
    ]   # never: same player, same family, rung_n > vetoed.rung_n (tighter rung)
    for t in tiers:
        cands = sorted([c for c in pool if ok(c) and t(c)], key=lambda c: -c.p_record)
        if cands: return cands[0]
    return None   # leave the slot empty; rebuild at a lower ladder rung
```

### 8.3 Shadow output schema `cla731.prot_leg_rule.v1`

One row per candidate leg per evaluation. It extends `cla684.vt_wf_leg.v1`. An executed sample over the 550 placed legs is `CLA-731_scripts/shadow_cla731_legs.jsonl`.

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla731.prot_leg_rule.v1` |
| `ticker`, `side`, `d`, `g`, `fam`, `rung_n`, `player_key` | str/int | Identity; `player_key` = ticker segment 3 without its trailing digits |
| `evaluated_at`, `placement_ts`, `trusted_tip` | epoch | `trusted_tip` = min(ESPN, Odds API) |
| `ask_used` | num | Ask at evaluation |
| `twin_ticker`, `twin_ask`, `twin_bid`, `twin_mid`, `twin_width` | str/num | Standard market for the same player, stat and rung; `twin_mid` null if width > 5c |
| `params_date`, `pwf`, `book_gap`, `veto_m04` | str/num/bool | VT-684-1 parameters and outputs |
| `tier` | enum | `P96`, `KEPT`, `VET`, `LT90`, `NOT_EVALUATED` |
| `admit_kalshi` | bool | Shadow admission under R1 + R2 |
| `admit_basis` | str | `R1_96c_floor`, `R2_carveout_shadow_only`, `BLOCK_V1_book_gap`, `BLOCK_below_90`, `V3_in_play`, … |
| `leg_p_of_record` | num | min(twin mid, ask), or ask − 0.01 without a tight twin. **Never `pwf`** |
| `substitute_ticker`, `substitute_rule` | str | Section 8.2 output and the tier (1–4) that produced it; null if none |
| `ticket_ids`, `copies_on_slate`, `dollars_on_slate` | list/int/num | Exposure at evaluation (E3) |
| `missing` | list | Absent inputs |
| `y` | int/null | Filled only after Blaine unseals the slate |

### 8.4 Post-mortem fields (per settled ticket)

Record the following:
- `n_prot`, `n_p96`, `n_kept`, `n_vet`, `n_lt90`, `n_inplay`;
- `vet_misses`, `other_misses`, `lost_only_to_vet` (bool);
- `B_budget`, `max_copies_leg`;
- `would_block_rules` (a list).

On Dec 26 these fields would have read `lost_only_to_vet = false` on all 15 tickets that carried a vetoed leg.

### 8.5 Promotion criteria for R2 (all forward, Dec 27+, scored only after Blaine unseals)

1. At least 150 pregame-verified KEPT legs across at least 8 slates and 40 games.
2. KEPT hit − leg_p_of_record within ±2 pp, with a game-clustered 95% CI half-width ≤ 3 pp. KEPT hit − ask ≥ −2.5 pp.
3. VET − KEPT ≤ −6 pp with game-clustered t ≤ −3.0 under **both** estimators (with and without the G/(G−1) factor), and a game-bootstrap 97.5th percentile below 0.
4. VET hit − twin mid ≤ −5 pp. This shows the veto beats the mid, not just the ask.
5. P96 pregame-verified tier: at least 60 legs with hit ≥ ask. This confirms the R1 base, which rests on 24 pregame legs today.
6. A ticket replay with R1 + R2 + E3 + M1 does not lower the realized ticket hit rate against R1 alone, and substitute supply exists on ≥ 80% of slates.
7. The multiple-testing ledger is updated, and the rule survives Holm at α 0.05 or is pre-registered as the single primary test of the next brief.
8. Blaine reviews and says yes.

**Kill R2** if after 60 forward KEPT legs the KEPT hit − leg_p_of_record is below −4 pp. **Kill V1** if after 60 forward VET legs VET − KEPT is above −2 pp.

---

## 9. Multiple-testing ledger (proposed; not appended to any shared ledger)

This brief took **32 looks**:

| Test | Looks |
|---|---:|
| T-A twin split, twin-tight split, residual vs mid, 2×2 | 4 |
| T-B dose-response | 1 |
| T-C threshold candidates | 7 |
| T-D game and player spillover | 5 |
| T-E pair tests | 3 |
| T-F supply | 1 |
| T-G tiers | 8 |
| In-play split | 1 |
| Dec 26 tickets | 2 |

The three dedupe variants used to reproduce CLA-684 were replication, not hypothesis tests. The cumulative count is CLA-659 24 + CLA-684 31 + CLA-731 32 = **87**.

The strongest new statistic, VET residual against the twin mid (z −2.67, p about 0.008), does not survive Holm across 87 looks. **No result here is promotable on this data.** No holdout was used: every input predates Dec 27, and the Dec 26 slate had been viewed by CLA-285, CLA-659 and CLA-684.

---

## 10. Limits

- NBA only, 5 slates, 33 games. Vetoed legs cluster in 29 games, so every SE is game-clustered and still wide.
- The twin mid is the last pre-tip tracked quote, usually after placement, so it is not the placement mid. A placement-time twin mid has to be logged forward (`twin_*` fields). Using a later mid is conservative against the veto.
- The `*PROT` and standard contracts may settle differently when a player does not play. No joined leg differed, but a DNP case would.
- 96c+ evidence is 24 pregame-verified legs. The other 47 include in-play buys.
- Safer-rung substitution (order 4) and Dabble effects are untested.
- E3, E4, E5 and M1 thresholds are design choices, not fitted values.
- My clustered z differs from CLA-684's on the same counts (−3.03 against −2.78). I did not resolve which estimator CLA-684 used.
- I did not re-read `prewarm_pool.py`, `fast_parlay_placer.py` or `preplacement_gate.py` in this pass. The `*PROT` detection references (CLA-693, CLA-709, CLA-712) describe their state earlier on Dec 28.

---

## 11. Files (`research/claude_architect/reports/CLA-731_scripts/`)

| File | Content |
|---|---|
| `x731_prot.jsonl` | 550 placed NBA `*PROT` YES legs with walk-forward `pwf`, twin standard quote, placement and tip stamps |
| `d26_fills.jsonl` | 40 Dec 26 combo fills with leg lists and a Dec 27+ leg count |
| `shadow_cla731_legs.jsonl` | Executed shadow rows, schema `cla731.prot_leg_rule.v1` |
| `README.md` | Exact jq programs, check values, and the superseded lower-rung pass |
