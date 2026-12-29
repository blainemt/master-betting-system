# CLA-393: Leg-selection rules, follow-through on CLA-363 ("the practical rule from the experiments")

Claude Architect, worker 8. Written Dec 27, 2026, from 9:02 PM PT. This is research and spec only: no bets, RFQs, production edits, commits or daemon actions. No SQLite database was opened. No result for any game on or after Dec 27 was read. `python3` was refused in this runner, so every number comes from inline `jq` programs (`CLA-393_scripts/README.md`, Q1–Q9). `CLA-393_scripts/cla393_rules.py` is an **unexecuted** reference port.

Reference: `cla-363_leg_selection_rules_practical_rule_from_the_experiments.md` (CLA-363). That report turned the GB-145 rule ("stack independent 85–99c legs, avoid same-game add-ons, re-quote after each add, `*PROT` on every YES player prop") into vetoes V1–V6, admission tiers T1/T2/ANCHOR, independence and exposure caps I1–I6, a Dabble rule and a post-mortem spec. It used binomial SEs and left four items open:
- game-clustered SEs;
- the game-total YES lead (V6), to be split by series;
- the stability of each cutoff;
- running the post-mortem on real tickets.

This brief closes those four items and audits CLA-363's own numbers.

---

## 0. Bottom line

1. **V6 (game-total YES lead) is an NCAAB artifact. Retire it for live sports.** 226 of the 268 placed game-total YES legs were NCAAB (`KXNCAAMBTOTAL`): they hit 77.4% against an 84.3c ask (−6.9 pp, game-clustered SE 4.3). The 42 legs from live sports (NBA, NFL, NHL) hit **38 of 42 (90.5%) against an average ask of about 85.3c**.
   - The NCAAB over-ask does replicate on the pre-game tracker. NCAAB total-floor YES legs fell below the ask in all 8 band × half cells from 80c to 97c, and the pooled 85–97c tight cell is −2.6 pp (z −2.06, n 1,491, 595 games). NCAAB tail-total NO legs were fair in the same cells.
   - NCAAB is already excluded from live tickets, so this changes no live rule. It is filed as a research note.
2. **With game-clustered SEs, only V1 (width > 5c) clears |z| ≥ 3.** It hit 70.9% against a 91.2c ask (−20.3 pp, SE 5.2, z −3.89, n 399 legs in 89 games, both halves pooled). The other vetoes look like this:
   - **V2 (98c+):** an efficiency veto, e = −1.64 ± 0.66 (z −2.52 against the ask). Hit 95.6% against a 97.0c mid.
   - **V4 (width 4–5c):** flips sign between halves (+2.3 pp, then −4.7 pp). Pooled it is −2.3 pp against the ask (z −1.59), but **calibrated against the mid** (−0.2 pp). It is a price rule, not an accuracy rule.
   - **V5 (`*PROT` YES under 96c):** on CLA-363's own ticket extract, −7.0 pp, but the clustered SE is 4.6 (z −1.52). The 296 legs come from only 23 games, and 84% of them are from Dec 21. The veto stays, because the forward evidence comes from other briefs (CLA-299, CLA-359 forward z −2.8). It is not "the most-replicated veto" on clustered evidence.
3. **New `*PROT` lead: the shortfall sits in points-type series.** Below 96c, NBA PTS/PRA/AST `*PROT` legs hit 74.4% against 82.9c (under 90c) and 78.7% against 92.2c (90–95c). NBA REB/3PT `*PROT` legs were fair (82.9% against 82.9c; 91.8% against 92.3c). NFL `*PROT` hit 16 of 28 against about 83c.
   - This does **not** relax V5 for REB/3PT (143 legs in 13 games, not significant either way).
   - It adds a shadow flag, `PROT_PTS_PRA_AST`, which still applies above 96c. Only one such leg in this extract was at 96c or above.
4. **The T1 band (85–94c, width ≤ 3c) holds and should not be fine-tuned.** Pooled over both halves: 6,638 legs, 89.3% hit against an 89.5c ask, **e = −0.02 ± 0.04**, Brier 0.0987 (A) and 0.0911 (B), the same at the mid and the ask.
   - In two-cent bins, every bin from 87c to 94c changes sign between halves.
   - By slate, 12 of 19 slates are below the ask and none is beyond −2 SE.
   - T2 (95–97c) is worse than CLA-363 reported. Pooled e = −0.31 ± 0.17, and 95c, 96c and 97c NO ceilings were all below the ask in half A.
5. **CLA-363's capacity table counted blocked legs.** Its T1 pool included standard (non-PROT) player YES legs, which B2 blocks.
   - With NO ceilings only (T1+T2), 100X (118x posted) is buildable at ≤ 3 legs per game on 5 of 8 slates, the same as CLA-363.
   - **250X (404x) fits on 1 of 8 slates (Dec 26), not 3 of 8.** At ≤ 2 per game, only Dec 26 reaches 100X.
6. **Dabble: near-certain legs are not more certain.** Legs with a mid of 0.965 or more hit **95.1% against a 97.0% mid** (n 366, about −1.9 pp, z ≈ −1.7). Legs at 0.95–0.965 hit 96.5% against 95.6% (n 512).
   - So CLA-363's "0.98^16 = 0.72" is not supported. Realistic P(16/16) is about 0.955^16 ≈ **0.48** at best.
   - Rule D2 credits each leg with min(mid, 0.955) and spends the ranking on independence and quote quality, not on chasing 98c legs. This is a lead, not a promotion.
7. **Post-mortem on 162 real tickets ($218.29 staked, 2 wins):**
   - **653 of 900 misses (73%) came from legs the rules do not admit:**
     - asks under 85c: 207;
     - NCAAB: 169;
     - non-PROT player YES: 161;
     - `*PROT` under 96c: 116.
   - T1 legs missed 10.2% of the time. Anchors (`*PROT` 96c+) missed 0 of 8.
   - The admitted subsets were small: median 2.4x, against a full-ticket median of 268x. Only 12 reached 118x, and none of those was clean.
   - Among the 131 admitted subsets under 25x, **76 were clean against 82.2 expected at the asks.** That is fair pricing, no edge.
   - **The real tickets got their multiplier from the legs the rules veto.**
8. **Net:** the rules still create no edge. A fully compliant ticket wins at P ≈ R/M with R ≈ 1, so a 100X rung on a $2.50 stake pays $250 about 0.85% of the time, before any RFQ haircut. What the rules do is stop the avoidable losses, as CLA-363 said. Nothing is promoted. §9 lists the forward tests.

---

## 1. Data, splits and definitions

| Source | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-268_scripts/stage1_legs_panel.jsonl` (source `d26_res` dropped) | NBA/NHL 80–99c: 11,858 legs; NCAAB 85–97c tight total YES: 1,491 | Dec 3–26 | rule groups, clustered SE, cutoff stability, Dabble calibration, capacity |
| `CLA-361_scripts/tickets.jsonl` | 162 tickets, 5,784 ticket-legs; 3,539 unique (slate, leg) | Nov 30 – Dec 26 | V5/V6 splits, tier post-mortem, admitted-subset replay |

- **Walk-forward.** Half A (Dec 3–14) is where CLA-363 set its thresholds, and half B (Dec 15–26) is where it scored them once. This brief changes **no threshold** using half B. Every new item (the V5 series split, the Dabble cap, the V6 retirement) is a shadow lead or a scope correction, not a refit.
- **Information timing.** Leg features (`a` ask, `b` bid, `mid = (a+b)/2`, `width = a − b`, class, series, game, player, rung) come from the last pre-game tracker quote or the placement-time ask. The outcome `y` is the settled result.
- **Clustered SE.** `SE = sqrt(Σ_g (Σ_{i∈g} (y_i − a_i))²)/n`, clustered by game. `z = (hit − ask)/SE`.
- **Efficiency.** `e = ln(hit/ask)/ln(1/ask)`, with delta-method SE `(SE/hit)/ln(1/ask)`. e = 0 is fair; e = −1 means the leg costs as much win probability as the payout it adds.
- **Ticket algebra (CLA-356).** For a priced combo, `P(all hit) = R/M` with `R = Π(hit_i/ask_i)`. Posted need: 118x for 100X, 404x for 250X and 2,105x for 500X. 1000X is above the cap.
- **Panel caveat (unchanged from CLA-363).** The tracker panel has no `*PROT` series and no NBA/NHL team totals. Those come from the placed-leg extract.

---

## 2. CLA-363's vetoes, rescored with game-clustered SEs (Table 1; Q1, Q2)

NBA+NHL tracker legs, asks from 80c to under 100c, grouped first-match in CLA-363's order.

| Group | Half | n | Games | Hit | Ask | Hit − ask, pp (clustered SE) | z | e (SE) | Brier mid / ask |
|---|---|---|---|---|---|---|---|---|---|
| **T1** 85–94c, w ≤ 3c | A | 3,180 | 127 | .888 | .894 | −0.6 (0.6) | −1.07 | −0.06 (0.06) | .0987 / .0987 |
| | B | 3,458 | 100 | .897 | .896 | +0.1 (0.5) | +0.23 | +0.01 (0.05) | .0911 / .0910 |
| | **A+B** | **6,638** | 227 | **.893** | **.895** | **−0.2 (0.4)** | −0.59 | **−0.02 (0.04)** | — |
| **T2** 95–97c, w ≤ 3c | A | 506 | 79 | .939 | .959 | −2.0 (1.1) | −1.83 | −0.51 (0.28) | .0575 / .0578 |
| | B | 641 | 92 | .953 | .959 | −0.6 (0.8) | −0.69 | −0.15 (0.21) | .0444 / .0444 |
| | A+B | 1,147 | 171 | .947 | .959 | −1.2 (0.7) | −1.81 | **−0.31 (0.17)** | — |
| **V1** w > 5c | A | 173 | 41 | .624 | .909 | −28.5 (10.3) | −2.76 | −3.96 (1.74) | .1750 / .3252 |
| | B | 226 | 48 | .774 | .914 | −14.0 (4.7) | −2.97 | −1.84 (0.68) | .1478 / .1954 |
| | **A+B** | **399** | 89 | **.709** | **.912** | **−20.3 (5.2)** | **−3.89** | −2.73 (0.80) | — |
| **V2** a ≥ 98c | A | 116 | 45 | .940 | .983 | −4.3 (2.1) | −2.02 | −2.60 (1.32) | .0574 / .0584 |
| | B | 228 | 65 | .965 | .983 | −1.9 (1.2) | −1.56 | −1.14 (0.74) | .0339 / .0341 |
| | A+B | 344 | 110 | .956 | .983 | −2.7 (1.1) | −2.52 | **−1.64 (0.66)** | — |
| **V3** a < 85c | A+B | 2,850 | 223 | .813 | .821 | −0.8 (0.8) | −0.98 | −0.05 (0.05) | — |
| **V4** w 4–5c | A | 162 | 46 | .938 | .915 | +2.3 (2.2) | +1.06 | +0.28 (0.26) | .0599 / .0586 |
| | B | 318 | 60 | .862 | .908 | −4.7 (1.9) | −2.42 | −0.55 (0.23) | .1180 / .1195 |
| | A+B | 480 | 106 | .888 | .911 | −2.3 (1.5) | −1.59 | −0.28 (0.18) | — |

The same cells measured against the **mid** (A+B, clustered):

| Group | Hit − mid, pp | z (mid) |
|---|---|---|
| T1 | +0.6 | +1.44 |
| T2 | −0.3 | −0.49 |
| V1 | −3.8 | −1.69 |
| V2 | −1.3 | −1.29 |
| V3 | +0.1 | +0.10 |
| V4 | −0.2 | −0.14 |

Readings:
- **Clustering roughly doubles the SE on the small vetoed cells** (V1 in half B: binomial 1.9, clustered 4.7). CLA-363's §10 expected a factor of 1.4–2. For V1 the factor is 2.5, and in half A it is 4: wide quotes cluster in a few games.
- **V1 is the only accuracy veto that survives clustering on its own.** Even then, the mid is only 3.8 pp too high. Wide quotes are bad mainly because their **ask** is meaningless, not because their mid is.
- **V2 and V4 are price rules.** Their mids are calibrated within 1.3 pp. They lose through the ask − mid gap: about 1.3c for V2, against only ln(1/0.983) ≈ 0.017 of log-payout, and about 2.2c for V4.
- **T1 is the fairest class on the board** in both halves. A split by class (Q1b) shows the T1 NO ceilings at −1.1 pp (A) and +0.5 pp (B). Standard player YES legs, which are blocked anyway, were at +0.8 and −0.7.

---

## 3. V6, the game-total YES lead, split by sport and series (Tables 2–3; Q3, Q4)

CLA-363 pre-registered this split in its §8.

**Table 2.** Placed game-total and team-total YES legs, unique by (slate, leg).

| Sport | Series | n | Games | Hit | Ask | Hit − ask, pp (clustered SE) |
|---|---|---|---|---|---|---|
| NCAAB | KXNCAAMBTOTAL | **226** | 116 | **.774** | .843 | **−6.9 (4.3)** |
| NBA | KXNBATOTAL | 20 | 16 | .900 | .855 | +4.5 (7.1) |
| NBA | KXNBATEAMTOTAL | 2 | 2 | 1.000 | .905 | — |
| NFL | KXNFLTOTAL | 3 | 3 | 1.000 | .793 | — |
| NFL | KXNFLTEAMTOTAL | 3 | 2 | 1.000 | .893 | — |
| NHL | KXNHLTOTAL | 14 | 13 | .857 | .848 | +0.9 (11.0) |
| **Live sports, pooled** | | **42** | 36 | **.905** | **≈ .853** | ≈ +5 |

**Table 3.** The NCAAB pattern on the independent pre-game tracker (width ≤ 3c). Each cell shows hit / mid / ask, then hit − ask in pp with the clustered SE in parentheses.

| Class | Band | Half A | Half B |
|---|---|---|---|
| Total-floor YES | 80–84c | .785 / .808 / .819, −3.4 (2.9) | .807 / .809 / .819, −1.2 (3.3) |
| Total-floor YES | 85–89c | .828 / .858 / .869, −4.1 (2.3) | .842 / .861 / .870, −2.8 (2.8) |
| Total-floor YES | 90–94c | .900 / .911 / .922, −2.2 (1.7) | .919 / .912 / .922, −0.3 (1.9) |
| Total-floor YES | 95–97c | .903 / .947 / .959, −5.5 (3.3) | .929 / .948 / .958, −2.9 (2.7) |
| Tail-total NO | 85–89c | −1.9 (2.6) | +1.2 (3.1) |
| Tail-total NO | 90–94c | −0.3 (1.8) | −1.3 (2.4) |
| Tail-total NO | 95–97c | +1.5 (1.5) | −1.2 (3.3) |

Pooled NCAAB total-floor YES, 85–97c tight: n 1,491 (595 games), hit .884 against mid .899 and ask .910. That is −2.6 pp against the ask (z −2.06) and −1.5 pp against the mid (z −1.22).

**Verdict.**
- V6 is retired as a live-sport rule. For NBA, NFL and NHL, game-total YES legs get no special flag and are admitted under T1/T2 like any team leg, after the injury check. The non-NCAAB evidence is thin (42 legs), so it is no reason to prefer them either.
- The NCAAB over-side shortfall is real in direction on two independent sources, but it is not at z ≤ −3. Because NCAAB is already blocked, it changes nothing live. It is a research note for any future NCAAB lane, consistent with CLA-298's "the NO tail is fair".

---

## 4. V5 (`*PROT` YES under 96c) by series, ask band and date (Table 4; Q4b)

| Series group | Ask band | n | Games | Hit | Ask | Hit − ask, pp (clustered SE) |
|---|---|---|---|---|---|---|
| NBA PTS / PRA / AST `*PROT` | < 90c | 78 | 16 | .744 | .829 | **−8.5 (5.6)** |
| | 90–95c | 47 | 12 | .787 | .922 | **−13.5 (9.7)** |
| | 96c+ | 1 | 1 | 1.000 | .960 | — |
| NBA REB / 3PT `*PROT` | < 90c | 82 | 13 | .829 | .829 | 0.0 (5.2) |
| | 90–95c | 61 | 13 | .918 | .923 | −0.5 (2.5) |
| | 96c+ | 6 | 6 | 1.000 | .962 | +3.8 (1.6) |
| NFL `*PROT` (all series) | < 96c | 28 | 7 | .571 | .834 | −26 (≈ 25) |
| All `*PROT` under 96c, by date | Dec 21 | 248 | 11 | .786 | .864 | −7.8 (5.3) |
| | Dec 22 | 37 | 10 | .784 | .847 | −6.4 (8.9) |
| | Dec 25 | 11 | 3 | 1.000 | .907 | +9.3 (5.8) |
| **All `*PROT` under 96c** | — | **296** | **23** | **.794** | **.864** | **−7.0 (4.6), z −1.52** |

By series, unpooled: PTS −11.1 pp (n 63), PRA −25.2 (n 11), AST −6.1 (n 52), REB −0.6 (n 87), 3PT +0.7 (n 62).

Readings:
- **V5 stays a veto.** The ticket extract alone cannot carry it under clustering: 23 games, and one date supplies 84% of the legs. It rests on CLA-296, CLA-299 (492 legs on four dates, each date −4.5 to −7.0 pp) and CLA-359 (forward z −2.8). It also rests on a structural reason: the Protected book prices the miss protection, not the leg (CLA-303: PROT mid = standard mid). §9 needs a clustered forward test before V5 is called promoted.
- **The new lead is that the shortfall is concentrated in points-type series and NFL.** This matches the NBA sub-index note "Protected points under-hit". REB/3PT `*PROT` were fair below 96c. That is no licence to admit them: 143 legs in 13 games, with SEs of 2.5–5.2 pp.
- **The rule change is a shadow flag, `PROT_PTS_PRA_AST`.** It applies even at 96c+, where only one such leg exists in this extract. If an anchor slot can go to a REB/3PT `*PROT` at 96–97c or to a PTS/PRA/AST `*PROT` at 96–97c, take the REB/3PT one.
- **96c+ `*PROT` anchors went 7 of 7 here** (91 of 91 in CLA-299). Clustered over 7 games that is z +2.6, which is reassuring but small.

---

## 5. Cutoff stability (Tables 5–6; Q5, Q6)

**Table 5.** NBA/NHL player NO ceilings, width ≤ 3c, by ask cent. Each cell: hit − ask in pp, with the clustered SE in parentheses.

| Ask | Half A | Half B | e, A / B |
|---|---|---|---|
| 85–86c | −2.5 (1.7) | −0.4 (1.7) | −0.19 / −0.03 |
| 87–88c | +1.8 (1.5) | −2.0 (1.8) | +0.15 / −0.18 |
| 89–90c | −1.8 (1.5) | +1.1 (1.2) | −0.19 / +0.11 |
| 91–92c | −1.0 (1.2) | +1.9 (1.1) | −0.13 / +0.23 |
| 93–94c | −2.0 (1.2) | +1.6 (1.3) | −0.32 / +0.26 |
| 95c | −2.9 (2.2) | −1.6 (1.8) | −0.60 / −0.32 |
| 96c | −2.9 (1.9) | −0.4 (1.8) | −0.74 / −0.10 |
| 97c | −1.9 (2.2) | +1.3 (1.0) | −0.64 / +0.45 |

Each bin has n of 123–501 per half.

**Table 6.** T1 NO ceilings (85–94c, width ≤ 3c) by slate: 19 slates. 12 are below the ask and 0 are beyond −2 clustered SE. The worst is Dec 4 (−6.8 pp, SE 4.5, 6 games) and the best is Dec 9 (+7.3, SE 5.0, 3 games).

Readings:
- **There is no stable structure inside 85–94c.** Every bin from 87c to 94c changes sign between halves. A finer band would be a fit to noise, so T1 stays one band.
- **95–97c NO ceilings were negative in all three cents in half A** and mixed in half B. The pooled T2 e of −0.31 ± 0.17 means each T2 leg wastes about a third of its log-payout. Keep T2 as "only when T1 is exhausted". At e ≈ −0.3 a T2 leg costs more than a second same-game T1 leg, whose RFQ credit of 0.94 is worth about −0.06 of log-payout at 89c. So the build order is:
  1. T1 in new games;
  2. T1 as a second leg in a game;
  3. T2 in new games;
  4. T1 as a third leg in a game.

---

## 6. Dabble: calibration at the top of the mid scale (Table 7; Q7)

NBA/NHL tracker legs, width ≤ 3c, by mid. The Kalshi mid stands in for leg probability, and Dabble pays fixed odds, so only probability matters.

| Mid bin | Half | n | Games | Hit | Mid | Hit − mid, pp (clustered SE) | P(16/16) at hit | P(16/16) at mid |
|---|---|---|---|---|---|---|---|---|
| 0.93–0.95 | A / B | 352 / 462 | 85 / 92 | .929 / .935 | .939 / .940 | −1.0 (1.4) / −0.5 (1.2) | .31 / .34 | .37 |
| 0.95–0.965 | A / B | 228 / 284 | 53 / 81 | .956 / .972 | .955 / .956 | +0.1 (1.2) / +1.6 (1.0) | .49 / .63 | .48 |
| 0.965–0.975 | A / B | 108 / 138 | 43 / 61 | **.935 / .957** | .967 / .967 | −3.2 (2.3) / −1.0 (1.7) | .34 / .49 | .58 |
| 0.975–0.985 | A / B | 47 / 67 | 29 / 37 | **.957 / .955** | .976 / .976 | −1.9 (2.8) / −2.1 (2.5) | .50 / .48 | .68 |
| ≥ 0.985 | A / B | 4 / 2 | — | 1.000 | .985 | — | — | — |

Pooled:
- mid ≥ 0.965: 348 hits in 366 legs (**95.1%**) against a mid of 97.0%;
- mid 0.95–0.965: 494 hits in 512 legs (96.5%) against 95.6%.

Readings:
- **Above about 0.965 the mid overstates by about 2 pp in both halves.** That is roughly z −1.7 combined, so it is a lead, not a rule. CLA-363's Dabble example (0.98^16 = 0.72, "near-certain legs preferred on Dabble") is therefore **not supported**. The V2 98c+ cell in Table 1 says the same: 95.6% hit against a 97.0% mid.
- **Practical consequence.** Ranking a Dabble slate by raw mid fills it with 0.97–0.98 legs that behave like 0.955 legs. The realistic ceiling for 16/16 is about 0.955^16 ≈ 0.48. The CLA-356 D1 replay (7 of 12 slips 16/16 against 6.86 expected; legs 96.9% against p 96.5%) is consistent with this.
- **Rule D2 (shadow).** Credit `p_dab = min(mid, 0.955)`. Among the many legs this ties at 0.955, prefer (in order): tighter width, a game not yet on the slip, a player not yet on the slip, and a NO-ceiling or team leg over a `*PROT`-type points floor (§4 lead).

---

## 7. Capacity, corrected to legs the rules allow (Table 8; Q8)

CLA-363's Table 7 used T1 legs of every class, which included standard (non-PROT) player YES legs. Rule B2 blocks those, so this table uses NO ceilings only (T1+T2, 85–97c, width ≤ 3c, safest rung per unit, half B). Each value is the largest posted multiplier the slate can supply, as the product of 1/ask.

| Slate | Games | 1 per game | ≤ 2 per game | ≤ 3 per game | Legs at ≤ 3 | Realized misses at ≤ 3 | Expected misses at mid |
|---|---|---|---|---|---|---|---|
| Dec 16 | 17 | 8.8x | 55.5x | 283x | 51 | 3 | 5.7 |
| Dec 17 | 11 | 5.1x | 23.0x | 84x | 33 | 2 | 4.4 |
| Dec 18 | 16 | 8.2x | 49.7x | 228x | 48 | 7 | 5.5 |
| Dec 21 | 14 | 6.8x | 37.0x | 157x | 42 | 7 | 5.1 |
| Dec 22 | 3 | 1.6x | 2.4x | 3x | 9 | 3 | 1.2 |
| Dec 23 | 15 | 6.9x | 33.7x | 136x | 45 | 3 | 5.0 |
| Dec 25 | 5 | 1.9x | 3.4x | 5x | 15 | 1 | 1.7 |
| Dec 26 | 19 | 13.8x | 141x | 1,245x | 57 | 11 | 7.1 |
| **≥ 118x (100X)** | | 0 of 8 | **1 of 8** | **5 of 8** | | 37 total | 35.7 total |
| **≥ 404x (250X)** | | 0 | 0 | **1 of 8** (CLA-363: 3) | | | |

Readings:
- **100X is buildable on full NBA+NHL slates only at 3 legs per game.** 250X is a one-slate-in-eight product, and 500X/1000X are not buildable. NFL, NCAAF, MLB legs and anchors add capacity this panel cannot see, so on football days check the real pool before declaring `CAPACITY_SHORT`.
- **The full-capacity selections were calibrated:** 37 realized misses against 35.7 expected at the mid. Even then, no slate's 3-per-game set came close to clean (minimum 1 miss on a 5x slate).

---

## 8. Post-mortem on 162 real tickets (Tables 9–10; Q9)

Tier assignment uses only placement-time fields. The ticket extract has no bid, so V1/V4 cannot be applied.

**Table 9.** Ticket-legs (5,784) and misses (900) by tier.

| Tier | Ticket-legs | Misses | Miss rate | Admitted? |
|---|---|---|---|---|
| T1 (85–94c) | 2,287 | 234 | 10.2% | yes |
| T2 (95–97c) | 170 | 13 | 7.6% | yes |
| ANCHOR (`*PROT` 96c+) | 8 | 0 | 0% | yes |
| V3 (ask < 85c) | 849 | 207 | 24.4% | no |
| B (NCAAB) | 1,043 | 169 | 16.2% | no |
| B (non-PROT player YES) | 810 | 161 | 19.9% | no |
| V5 (`*PROT` < 96c) | 614 | 116 | 18.9% | no |
| V2 (98c+) | 3 | 0 | 0% | no |
| **Not admitted, total** | 3,319 | **653 (73%)** | 19.7% | |

**Table 10.** Unique placed legs by tier, clustered by game.

| Tier | n | Games | Hit | Ask | Hit − ask, pp (clustered SE) | Brier (ask) |
|---|---|---|---|---|---|---|
| T1 | 1,340 | 124 | .905 | .898 | +0.7 (0.9) | .0854 |
| T2 | 91 | 31 | .945 | .955 | −1.0 (2.5) | .0526 |
| ANCHOR | 7 | 7 | 1.000 | .961 | +3.9 (1.5) | .0015 |
| V3 | 540 | 112 | .774 | .771 | +0.4 (2.0) | .1704 |
| B NCAAB | 620 | 184 | .824 | .853 | −2.9 (2.0) | .1367 |
| B non-PROT YES | 642 | 91 | .838 | .830 | +0.8 (1.7) | .1255 |
| V5 | 296 | 23 | .794 | .864 | −7.0 (4.6) | .1616 |

Ticket-level replay:
- **74 of 162 tickets lost with every miss on a non-admitted leg.** 100 had at most one admitted-leg miss.
- **That does not mean compliant tickets would have won.** The admitted subsets were small: median 2.4x, against a 268x median for the full ticket. Only 12 subsets reached 118x, and **none of the 12 was clean**.
- **For the 131 admitted subsets under 25x (mean 4.4x), 76 were clean against 82.2 expected** at the product of asks. Admitted legs are fair in ticket form, with no edge. The two winning tickets had 0 misses.
- **The losing pattern was a fair core plus a multiplier bought with vetoed legs.** V3 (<85c) and V5 legs supply payout at a miss rate of 19–24%. NCAAB legs and non-PROT player YES legs are standing-order breaks, so they should not have been on the tickets at all.

---

## 9. The rules, v2 (spec)

Changes from CLA-363 are marked **[new]**, **[changed]** or **[retired]**. Every rule uses pre-bet quotes captured at most 10 minutes before build time. `p_leg = mid`, and the ask is the cost. Rules apply in this order.

### 9.1 Hard blocks (standing orders)

| Code | Rule |
|---|---|
| B1 `OUT_OF_SCOPE` | Sport not in {NBA, NFL, NHL, NCAAF, MLB} for live tickets; NCAAB is research-only. Soccer, tennis, UFC and everything else are blocked. |
| B2 `PROT_REQUIRED` | YES player prop whose series does not end in `PROT`. 810 such ticket-legs were placed (Table 9), so this lint must run before submission. NHL has no `*PROT` series, so NHL player legs are NO-side only. |
| B3 `PROTECTED_PICKS_OFF` | Ticket not built with Protected Picks: block the ticket. |
| B4 `NO_CEILING_TRAP` / `TIGHTER_RUNG` | No player NO ceiling as a substitute for a capped floor. Never a tighter rung on a player whose safer rung is capped; switch players. |
| B5 `NOT_PREGAME` | Quote later than start minus 5 minutes. |
| B6 `DABBLE_NOT_16` | Dabble slip with anything other than 16 legs. |

### 9.2 Vetoes

| Code | Condition | Applies to | Evidence (clustered) |
|---|---|---|---|
| V1 `WIDE_QUOTE` | width > 5c | Kalshi and Dabble | −20.3 pp vs ask, z −3.89; mid itself −3.8 pp |
| V2 `NEAR_CERTAIN` | ask ≥ 98c | Kalshi only | e −1.64 ± 0.66; drove off the best maker in GB-145 |
| V3 `BELOW_FLOOR` | mid < F (Blaine's floor; default 0.85) | both (Dabble F = 0.95) | calibrated; it is a floor, not an accuracy veto |
| V4 `SOFT_QUOTE` **[changed]** | 3c < width ≤ 5c → at most **one** per ticket, as the last filler | Kalshi only | the mid is calibrated (−0.2 pp); the cost is about 2.2c of ask − mid; halves disagree in sign |
| V5 `PROT_UNDER_96` | `*PROT` YES with ask < 96c | Kalshi | −7.0 pp (z −1.52 clustered here); forward z −2.8 in CLA-359 |
| V6 `TOTAL_YES_LEAD` **[retired]** | — | — | NCAAB artifact (§3); non-NCAAB 38/42 |

Shadow flags (logged, no effect on admission):
- `PROT_PTS_PRA_AST` **[new]**;
- `NCAAB_OVER_SIDE` **[new]**, research lane only;
- `DABBLE_TOP_MID` **[new]**: mid ≥ 0.965, credited at 0.955.

### 9.3 Admission tiers (Kalshi)

- **ADMIT_ANCHOR** (at most 3 per ticket): `*PROT` YES at 96–97c with width ≤ 2c, or a winning-side team YES leg with mid ≥ 0.90 and width ≤ 2c after the injury check. Prefer REB/3PT `*PROT` over PTS/PRA/AST `*PROT` **[new]**.
- **ADMIT (T1):** 85c ≤ ask ≤ 94c, width ≤ 3c, mid ≥ F. Classes:
  - player NO ceilings at the safest rung;
  - tail-total and alt-spread NO legs;
  - NHL NO Over 9.5/10.5 with the goalie, xG and referee filters;
  - live-sport game-total YES **[changed: no longer flagged]**.
- **ADMIT_LOW (T2):** 95–97c, width ≤ 3c. It enters only at step 3 of the build order below **[changed]**.

### 9.4 Independence and exposure caps

| Code | Rule |
|---|---|
| I1 `ONE_PER_PLAYER` | At most one leg per player per ticket. |
| I2 `ONE_RUNG_PER_LADDER` | Never two rungs of one ladder. |
| I3 `GAME_CAP` | Small tickets (≤ 25x posted): 1 leg per game. Rungs: the smallest cap from {1, 2, 3} that reaches the posted need (Table 8). Never more than 3. NHL player NO legs: at most 1 per team (CLA-385: same-team double misses 2.3×). |
| I4 `BUILD_ORDER` **[changed]** | Fill in this order: (1) T1 in new games, (2) T1 as a 2nd leg in a game, (3) T2 in new games, (4) T1 as a 3rd leg in a game, (5) at most one V4 filler. Within a step, rank by κ = ln(ask)/ln(mid). |
| I5 `SLATE_EXPOSURE` | Across one wave: a leg in at most ceil(0.5 × tickets); a player in at most 60% of tickets; any game at most 35% of the wave's dollar stake. |
| I6 `CAP_SWITCH` | If a unit's safest rung hits I5, take the next player by κ. Never a tighter rung on the same player. |

### 9.5 Rungs

1. Posted need N: 118x / 404x / 2,105x for 100X / 250X / 500X. **1000X: `RUNG_INFEASIBLE`.** 500X: no slate in the panel can supply it.
2. Add legs per I4 until Σ ln(1/ask) ≥ ln N. If the pool runs out: `CAPACITY_SHORT`. Never relax V1–V5 or I1–I3 to fill the gap.
3. Drag check: `R_hat = Π(mid/ask)`. Block if ln(R_hat)/ln N < −0.14.
4. Re-quote guard (CLA-268/299, same-read): keep an add only if credit ≥ 0.98 for a new-game leg or ≥ 0.94 for a same-game leg, and the best maker is still present. This needs RFQs, so it is spec only for research workers.

### 9.6 Dabble 16 (rule D2, shadow)

- Exactly 16 legs. Admit mid ≥ 0.95 and width ≤ 5c; V1 applies, V2 and V4 do not.
- One leg per player, at most 2 per game. NCAAB is excluded. NHL slips wait for the roughly 2:30 PM PT goalie and injury report.
- Rank by `p_dab = min(mid, 0.955)`. Break ties by narrower width, then a new game, then a non-points-floor leg.
- Report the expected 16/16 rate as Π p_dab, not Π mid.

### 9.7 Pre-bet audit and post-mortem

- **Pre-bet lint** (on every ticket, before submit): B1–B6, V1–V5, I1–I3, `RUNG_INFEASIBLE`, `DRAG_BUDGET`. Any hit means the ticket is not placed. Report the failing code.
- **Post-mortem** (`cla393.ticket_audit.v2`, one row per graded ticket):
  - misses by tier;
  - Σ(1 − mid) by tier;
  - `all_misses_non_admitted`;
  - the admitted-subset multiplier, `adm_log_mult`.
- **Rolling alert:** any admitted class with a 14-day hit − mid below −3 pp, n ≥ 150, and clustered z ≤ −2.

### 9.8 Prototype

`CLA-393_scripts/cla393_rules.py` (unexecuted) implements `leg_status` (venue-aware), `build_rung` (I1–I6; I4 is an explicit step list of anchors, T1 at cap 1, T1 at cap 2, T2 at cap 1, T1 at cap 3, and one soft filler, each step capped by `max_game_cap`, which small tickets set to 1), `pick_dabble16` (D2) and `ticket_audit`. The core decision logic:

```python
def leg_status(leg, floor=0.85, venue="kalshi"):
    if leg["sport"] not in CORE_SPORTS: return "BLOCK", "OUT_OF_SCOPE", []
    if leg["sport"] == "ncaab":        return "BLOCK", "NCAAB_LIVE_EXCLUDED", []
    player_yes = leg["kind"] == "player" and leg["side"] == "yes"
    prot = leg["series"].endswith("PROT")
    if player_yes and not prot:        return "BLOCK", "PROT_REQUIRED", []
    if leg["quote_ts"] > leg["start_ts"] - 300: return "BLOCK", "NOT_PREGAME", []
    mid, width = (leg["a"] + leg["b"]) / 2, leg["a"] - leg["b"]
    if width > 0.05: return "VETO", "WIDE_QUOTE", []
    if mid < floor:  return "VETO", "BELOW_FLOOR", []
    if venue == "dabble":
        return ("ADMIT", "DABBLE", []) if mid >= 0.95 else ("VETO", "DABBLE_FLOOR", [])
    if leg["a"] >= 0.98: return "VETO", "NEAR_CERTAIN", []
    if player_yes and prot:
        if leg["a"] < 0.96: return "VETO", "PROT_UNDER_96", []
        return ("ADMIT_ANCHOR", "PROT_96_97", []) if width <= 0.02 else ("SOFT", "PROT_SOFT_QUOTE", [])
    if width > 0.03: return "SOFT", "SOFT_QUOTE", []
    return ("ADMIT", "T1", []) if leg["a"] <= 0.94 else ("ADMIT_LOW", "T2", [])
```

Port notes, from desk-checking against the jq:
- Compare widths with a 1e-9 tolerance. Exact 5c and 3c widths are common and float subtraction can land either side (the CLA-328 trap).
- `build_rung` expects per-player usage under `used_counts["_player"]`.
- `rung_rank` must be 0 (the safest rung) for player legs. That is how I6 is enforced.

### 9.9 Shadow-output schema

`cla393.leg_rule.v2`, one row per candidate leg per build:

```json
{"schema":"cla393.leg_rule.v2","build_ts":"2026-12-28T10:05:00-08:00","slate":"2026-12-28","venue":"kalshi",
 "ticker":"KXNBAREBPROT-...","side":"yes","sport":"nba","series":"KXNBAREBPROT","cls":"PROT_YES",
 "series_group":"nba_reb_3pt","kind":"player","game":"26DEC28XXXYYY","player_key":"...","ladder_key":"...",
 "rung_rank":0,"a":0.96,"b":0.95,"mid":0.955,"width":0.01,"kappa":0.889,"p_dab":null,
 "status":"ADMIT_ANCHOR","reason":"PROT_96_97","flags":[],"build_step":null,
 "quote_ts":"...","start_ts":"...","y":null}
```

`cla393.ticket_rule.v2`, one row per shadow ticket:

```json
{"schema":"cla393.ticket_rule.v2","build_ts":"...","venue":"kalshi","rung":"100X","posted_need":118,
 "protected_picks":true,"n_legs":44,"games":15,"max_per_game":3,"anchors":3,"t2_legs":0,"soft_legs":0,
 "sum_log_mult":4.78,"r_hat":1.00,"e_bar":0.00,"exp_miss_mid":4.7,"p_win_est":0.0085,
 "lints":[],"code":"OK","requote":{"credit":null,"best_maker_present":null},"stake_usd":2.50,"y":null}
```

`cla393.ticket_audit.v2`:

```json
{"schema":"cla393.ticket_audit.v2","ticket":"...","misses":3,"exp_misses_mid":4.4,
 "misses_by_tier":{"T1":3},"all_misses_non_admitted":false,"adm_log_mult":4.78,"payout_usd":0.0}
```

A Dabble slip writes `ticket_rule.v2` with `venue: "dabble"`, `n_legs: 16`, `p16_est = Π p_dab` and `p16_raw = Π mid`.

---

## 10. Promotion criteria

Nothing is promoted by this report, and nothing goes live without Blaine's yes. Every test runs on the sealed Dec 27+ holdout, which only Blaine opens, using game-clustered SEs. Forward t must be at least 3.0.

| Rule | Forward test | Pass |
|---|---|---|
| V1 `WIDE_QUOTE` | Vetoed legs: hit − ask | ≤ −5 pp, clustered z ≤ −3.0, n ≥ 150 |
| V5 `PROT_UNDER_96` | `*PROT` YES under 96c: hit − ask, at least 40 games and at least 4 dates, no date over 40% of legs | z ≤ −3.0 clustered |
| `PROT_PTS_PRA_AST` lead | PTS/PRA/AST against REB/3PT `*PROT`, all asks: difference in hit − ask | difference ≤ −5 pp, t ≥ 3.0; counted as a new tested version |
| T1 band | T1 hit − ask | \|gap\| ≤ 1 pp with n ≥ 1,000 and clustered SE ≤ 0.6 |
| I4 build order (T2 after second same-game T1) | Paired shadow tickets that differ only in order | clean-rate difference t ≥ 3.0, or adopt on price grounds after RFQ credit is measured |
| D2 Dabble cap at 0.955 | Legs with mid ≥ 0.965: hit − mid | ≤ −1.5 pp with z ≤ −3.0 (needs about 1,500 legs); otherwise keep D1 |
| D2 slip calibration | Observed 16/16 count against Π p_dab over at least 20 slips | within 1 SE |
| NCAAB over-side note | Only if an NCAAB lane is ever approved by Blaine | z ≤ −3.0 clustered |

**Multiple testing.** This brief inspected **166 cells in 12 families** (`CLA-393_scripts/multiple_testing_ledger.jsonl`). Together with CLA-363's 49, that makes 215 cells on this rule line. Three families add **new tested versions**: the V6 split, the `*PROT` series split and the Dabble top-mid cap. Only Q1, Q2 and the pre-registered V6 split were scored as tests. At 215 cells, a single |z| = 2 is expected by chance about 10 times, which is why no |z| < 3 result here becomes a rule.

---

## 11. Worked examples

Prices are illustrative, drawn from the panel's typical cells. Stakes are in dollars.

**A. 100X on a full slate (like Dec 26: 19 NBA/NHL games).**
- Need: Σ ln(1/a) ≥ ln 118 = 4.77.
- **Anchors:** three `*PROT` YES at 96–97c with width ≤ 2c, preferring REB/3PT series. Each adds about 0.036, so 0.107 in total.
- **Step 1:** 19 T1 legs at about 89.5c average (0.111 each), one per game. Running total 2.21 (≈ 9x).
- **Step 2:** 19 more T1 legs as a second leg per game, for 38 T1 legs. Running total 4.32 (≈ 75x). Still short.
- **Step 3:** T2 legs in new games. There are none: every game is already used.
- **Step 4:** about 4 more T1 legs as third legs. Total 4.77 at about 45 legs.
- **Expected misses at the mid:** about 42 × 0.107 + 3 × 0.035 ≈ 4.6. P(win) ≈ R/M ≈ 1/118 ≈ **0.85%**.
- **Stake $2.50:** the win pays about $250. Expected gross ≈ 0.0085 × $250 ≈ $2.12 before the RFQ haircut. Same-game adds are credited about 0.94 each, which lowers this further.
- **Exposure:** if a second ticket in the wave needs a player whose safest 3PT NO rung is already in 50% of tickets, I6 takes the next player by κ. It does not use that player's tighter rung.

**B. A thin slate (like Dec 22: 3 games).** At ≤ 3 per game the slate supplies 3x, so every rung returns `CAPACITY_SHORT`. The honest output is a small-ticket lane (≤ 25x, one leg per game, fills at about the product of asks) or no ticket. Do not reach for <85c legs, `*PROT` under 96c or NCAAB to fill it. That is exactly the Table 9 loss pattern.

**C. Triage of an actual placed Dec 22 ticket** (48 legs, $1.00 stake, target 100x; first legs in the Q-extract):
- DAL@GSW `KXNBA3PT` NO at 96c, 87c, 96c, 86c, 91c, 91c and 93c: T2/T1 NO ceilings, but 7 legs in one game breaks I3. Keep the best κ at most 3.
- `KXNBA3PTPROT` YES Podziemski 84c: **V5** (and below the floor).
- `KXNBAAST` YES Podziemski 96c: **B2** (non-PROT YES).
- `KXNBAASTPROT` YES at 80c, 81c, 83c, 88c and 89c: **V5**, with the `PROT_PTS_PRA_AST` flag, several below the floor.
- `KXNBAAST` NO Gafford 82c: **V3**.

Of the ticket's 8 misses, the visible ones fall on legs at 87c (T1 in an overfull game), 93c (T1), 81c (V5) and 82c (V3). Under v2 the ticket is not placed: the lint returns `GAME_CAP`, `PROT_REQUIRED`, `PROT_UNDER_96` and `BELOW_FLOOR`.

**D. Game-total YES on an NBA game at 90c, width 1c.** Under CLA-363 it carried the V6 flag. Under v2 it is plain T1 after the injury check. The same leg on an NCAAB game is blocked (B1) and logged as `NCAAB_OVER_SIDE` research.

**E. A Dabble 16.**
- **Candidates:** 30 legs with mid ≥ 0.95. Twelve have a mid of 0.97–0.98, mostly NO ceilings on bench players and 98c-ask legs.
- **D2 credits all of them 0.955.** So the slip takes the 16 with the narrowest quotes spread over the most games, one per player, at most 2 per game.
- **Estimate:** P(16/16) is reported as 0.955^16 ≈ **0.48**, not Π mid ≈ 0.60–0.70.
- **On an NHL slate,** finalize after the roughly 2:30 PM PT goalie report.

---

## 12. Limits

- **The ticket extract has no bids.** V1/V4 cannot be applied to real tickets, and the post-mortem tiers use the ask only.
- **Clustering choice.** Clustering is by game. Clustering by slate (8–11 per half) would widen the SEs further. Every z here is therefore an upper bound on evidence strength.
- **Thin cells.** The `*PROT` series split rests on 23 games, the non-NCAAB total YES on 42 legs, and the Dabble top-mid cell on 366 legs. All three are leads.
- **Dabble proxy.** Dabble calibration uses Kalshi tracker mids as the probability. Dabble's own prices are not in these extracts (the Dabble board ends Nov 14).
- **What capacity omits.** Table 8 omits NFL, NCAAF and MLB legs, anchors and team legs. On football and MLB days the real pool can be larger.
- **RFQ credit figures** (0.94 same-game, 0.98+ new-game) still come from one GB-145 evening plus the CLA-266/268 replays.
