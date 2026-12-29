# CLA-467 — Failure-mode and post-mortem review: "What we ALREADY do (so these are NOT gaps)"

Claude Architect, worker 4. Written December 27, 2026, 11:00–11:35 PM PT.
Research and spec only. No bets, no RFQs, no production-code edits, no daemon restarts, no commits, no SQLite opened.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "What we ALREADY do (so these are NOT gaps)" (lines 5–19).
Scripts, stage outputs and the prototype are in `research/claude_architect/reports/CLA-467_scripts/`.

---

## 0. Bottom line

The December 23 gap audit listed twelve external ideas that we "already do". This review checks each claim against what actually happened on the **277 settled Kalshi parlays placed December 3–26** (10,953 ticket-legs, 4,724 unique legs, 4 tickets won) and against the code the live placer runs today.

1. **Half of the "covered" rows were covered by research, not by the live placer.** Seven of the twelve rows have a study behind them that the live leg selector does not use. The live placer (`fast_parlay_placer.py`, last changed in commit `c3203d137`, Dec 26 8:48 PM) enforces *PROT on YES player props, the NCAAB ban and the ban on player NO legs. It does **not** enforce three gates the research already proved:
   - the 96c floor on *PROT YES;
   - a quote-width gate tighter than 8c (`--max-spread 0.08`, inclusive);
   - a same-player cap. Its de-duplication covers only identical ticker/side and same-game totals and spreads.
   It also ranks legs by **ask** (`build_ladder`, line 480), not by mid.
2. **Rows that hold on the placed tickets (truly not gaps):**
   - same-game independence (copula row): the both-miss rate is 2.1% observed vs 2.2% expected from the mids, over 24,008 pairs;
   - NHL goalie/xG: 774 NHL legs hit 85.8% vs an 85.8% ask;
   - model tails never beat the mid. Legs where the model sat 5c or more above the mid hit 76.4%, against a 79.4% mid and an 87.8% model price;
   - the favourite–longshot / NO-side pattern: NO legs at 85–93c ran +1.0 to +1.3 pp over the ask, and YES legs were the expensive side;
   - the Dabble no-vig price: Brier 0.2292 vs 0.2305 for the slip model on 293 legs.
3. **Rows that are "covered" but leaking on placed tickets:**
   - **5-gate risk engine.** Sub-96c *PROT YES made up 683 of 1,765 placed legs on Dec 21 and 690 of 1,718 on Dec 26. Unprotected YES props were still being placed on Dec 26 (138 legs).
   - **Steam/stale quotes.** Wide standard and protected YES legs (5c or more) hit 83.8% vs an 88.8% ask (z −2.01). Bid-backed wide YES legs hit 70.4% vs 87.9% (z −2.75).
   - **Copulas, same-player case.** Same-player pairs double-miss at 2.37 times independence (phi 0.246).
   - **Devig and price anchor.** When the bid is junk, the mid is not a probability. NO legs on empty books show a mid of 50c but hit 93.3%.
4. **Two-sided ticket counterfactuals.** Each veto is compared with dropping the same number of legs at random.
   - The standing G1+G2+G3 set (*PROT under 96c, NCAAB, unprotected YES) "rescues" 49 of 273 lost tickets vs 30.7 by random drop (1.59x).
   - The *PROT-under-96c rule alone rescues 26 vs 8.85 (**2.94x**). It is the only single veto clearly above the null.
   - Every rescued ticket is short: the median kept multiplier is **3.3x**, only 4 of 49 stay at 10x or more, and 16 rescues empty the ticket entirely.
5. **Walk-forward (rules learned only from earlier dates).** The *PROT-under-96c and wide-quote vetoes switch on from Dec 24. On the Dec 24–26 test days:
   - vetoed legs hit 83.2% vs an 87.9% ask (268 legs);
   - kept legs hit 88.1% vs an 86.2% ask (421 legs);
   - 21 of 56 lost tickets would have had every miss removed, but only 3 of those at 10x or more (12.1x, 20.5x, 46.7x).
6. **Replaying today's live placer rules on December's legs.**
   - The rules as coded keep 889 unique legs: 86.5% hit vs an 88.7% ask, so −2.2 pp.
   - Adding the 96c *PROT floor leaves 327 legs: **91.4% vs 89.2%, Brier 0.074**. The accuracy problem is solved.
   - But the leftover legs make only short tickets: 3 of 92 re-built tickets reach 10x, and none of those won.
   - **The binding constraint is now multiplier supply, not leg accuracy.** Paid multipliers ran at 0.657 of the ask-fair value (median, 229 tickets) and 0.41 of the mid-fair value. There was 1 win against 4.7 expected at the mid, Poisson P(≤1) ≈ 0.05.
7. **Fixes, in order:**
   - F1: enforce the 96c *PROT YES floor in the placer;
   - F2: a 4c quote-width gate, with rank-by-mid instead of rank-by-ask;
   - F3: one leg per player per ticket (if that player's safer rung is capped, switch players, never tighten);
   - F4: compute the mid only from a two-sided book with bid ≥ 30c; otherwise use the ask;
   - F5: shadow only — tail-total NO at 85c+ (86 of 89, +7.1 pp over the ask), and spread NO under 90c (−5.6 pp, so a veto candidate).

   None of these goes live without Blaine's sign-off and a forward t ≥ 3.0.

---

## 1. Data, scope, guardrails

| Item | Value |
|---|---|
| Placed-leg panel | `CLA-453_scripts/legs453.jsonl`: 10,953 ticket-legs, 277 tickets, slates Dec 3–26, all ticker date tokens ≤ `26DEC26` |
| Placement quotes | ask, bid, width and mid at placement from `data/real_kalshi_combos.jsonl` fill rows (CLA-453 stage 1); model fields `model_p` (5,291 legs), `cal_p` (7,411), `p_engine` (9,481) |
| Ticket fills | `CLA-454_scripts/tickets454.jsonl`: fill multiplier, revenue, cash-out. Joined on the `S2026…` combo id: 277 of 277 matched, 274 with a fill multiplier |
| Universe (passed legs) | `CLA-264_scripts/panel_cls.jsonl`: tracker legs with bid, ask and result, Dec 3–26, NCAAB removed. It holds no *PROT series |
| Dabble | `CLA-055_scripts/legs_graded.jsonl`: 537 unique graded slip legs, Oct 21–Dec 11; 293 carry the Dabble no-vig price `q` |
| Sports | NBA 6,903 placements, NHL 2,018, NCAAB 1,162, NFL 857, NCAAF 13. No MLB (off-season). No soccer, tennis or UFC |
| Holdout | Nothing from Dec 27+ games was opened. Every ticker carries a `26DEC26`-or-earlier token |
| Tooling | Inline single-line `jq` only (`python3` needs approval in this runner). The prototype in §9 is **unexecuted**; its logic mirrors the jq stages in the README |

Unique-leg statistics use the first placement of each `ticker|side`. Ticket statistics use every placement. Every z is clustered by game: the sum of (y − p) per game, divided by the root of the summed squares.

---

## 2. The audit table, row by row

Each row gives the research that covered the idea, what the live code does today, what the placed tickets show, and a verdict.

| # | "Already do" row (Dec 23 audit) | Research coverage | Live wiring today | Placed-ticket evidence (Dec 3–26) | Verdict |
|---|---|---|---|---|---|
| 1 | Shin / power / additive devig | XRES-001/006, FBQ-061; CLA-188 (power devig calibrates); CLA-281 (tight mid beats every devig arm) | `prewarm_pool._devig_two_way` (line 622) is **proportional** devig, used only for `sharp_p`. The ladder ranks by `side_ask` | Ask overall −1.2 pp (4,724 legs, z −1.83). On two-sided tight books the mid beats the ask for YES by Brier −0.00048 | **Holds for the formula.** The devig method is not what fails. See row 1b |
| 1b | (implied) "mid = leg probability" | CLA-184/274/453: mid is the leg probability | The pool carries the bid, but the placer never uses the mid | EMPTY_BOOK NO legs: mid 50.0, hit 93.3%, Brier mid − ask +0.187. Bid-backed wide NO: Brier mid − ask −0.0095 | **Leak.** A mid from a book with a bid under 30c is not a probability. Fix F4 |
| 2 | Sharp / fresh-book consensus weighting | FBQ-260/279; CLA-284 (book loses to the mid on props) | `sharp_p` = proportional devig of Odds API books, blended into `best_p` | No book price on placed legs, so this cannot be tested here | **Holds (by citation).** The book does not beat the mid |
| 3 | Steam / stale-quote detection | FBQ-155/234/306/344 (no edge); CLA-113 (one-for-one pass-through); CLA-125 (filter quotes under 5c) | `max_spread=0.08` in both the pool and the placer, **inclusive**, so an 8c quote passes. Rank-by-ask *prefers* wide quotes, because a wide quote has a higher ask for the same mid | Placed YES, 5–7c wide: 320 legs, 83.8% hit vs 88.8% ask (z −2.01). Bid-backed wide YES: 71 legs, 70.4% vs 87.9% (z −2.75). Universe, 8c+: standard YES 64.1% vs 91.2% ask but **64.0% mid**; standard NO 59.8% vs 91.6% ask, 69.5% mid | **Leak.** Studied but gated at the wrong width. Fix F2 |
| 4 | NB2 / ZIP / ZINB tails, market-implied dispersion | FBQ-054/070/079, GH-015/016, FBQ-408 | `best_p` blends model and sharp prices. The placer's price filter uses the ask | Legs where model or cal_p sat 5c+ over the mid: 415 legs, hit 76.4% vs mid 79.4% vs model 87.8%. Brier: model 0.1154, mid 0.1139, min(model, mid) 0.1141 | **Holds as "never let the model override the mid".** When the model sees extra edge, the legs underperform |
| 5 | Copulas / game-script conditioning | FBQ-069/084/119/158/353; CLA-104/348/457 | `dedupe_conflicts`: one total per game, one spread per team per game. **No same-player cap** | Pairs inside tickets. Same game, different player: 24,008 pairs, both missed 2.1% vs 2.2% expected from the mids (phi 0.033). Cross-game: 1.9% vs 2.1%. **Same player: 858 pairs, 5.5% vs 2.2%, lift 2.37, phi 0.246** | **Same-game holds; same-player leaks.** Fix F3 |
| 6 | Possession Monte Carlo sims | FBQ-367/421; CLA-282 (game-script simulator rejected) | Not wired | Nothing new: same-game pairs are already independent given the mid (row 5) | **Holds (not needed)** |
| 7 | Kalman / state-space skill | FBQ-305/368 | Not wired | Covered by row 4: model disagreement with the mid does not help | **Holds (not needed)** |
| 8 | Defence vs position, minutes, teammate-out | FBQ-166/177/172/393; CLA-440 (40% of misses are minutes swings) | Not wired | Covered by row 4. Minutes swings are not visible before tip-off | **Holds (priced)** |
| 9 | NHL goalie save % / backup flags, xG | FBQ-178/207; CLA-110/120 | Not wired (manual checks before goalie confirmation) | NHL unique legs: 774, 85.8% hit vs 85.8% ask (z 0.01). NHL player NO ceilings: 656 legs, 86.1% vs 86.0% | **Holds** |
| 10 | Maker vs taker, fee bands | FBQ-034/186/217/252, ESS-001; CLA-394 (fill tick grid) | Taker RFQ combos only | Paid multiplier / ask-fair: median 0.657 (229 tickets). Paid / mid-fair: 0.41. 21+ leg tickets: 0.641 | **Holds as a cost measure.** It is now the main cost (§6) |
| 11 | Kalshi favourite–longshot bias / longshot NO | FBQ-354, XRES-026 (retail YES bias) | Not wired as a rule | NO legs at 85–90c: 88.5% vs 87.2% ask; 90–93c: 92.1% vs 91.0%. YES legs at 80–96c: −2.2 to −7.4 pp. YES at 96c+: 97 of 97 | **Holds.** Our YES legs are the expensive side unless they are 96c+ |
| 12 | 5-gate risk engine / drawdown governors | `scripts/placer_gate.py`, `kalshi_order_validator.py`, SLQ-022/024, FBQ-391; CLA-297 (audit always BLOCK) | Placer standing rules (§2.1). No 96c, no 4c, no same-player cap, no reuse cap | Compliance by date in §3.1 | **Leak.** These rules are in the runbook and memory but not in code |

### 2.1 What the live placer enforces today (`fast_parlay_placer.py` at `c3203d137`, 1,116 lines)

- `standing_rule_problems` (lines 342–382):
  - excluded sports, including NCAAB;
  - a YES player prop must be *PROT and carry "designated as protected";
  - no player NO legs; game-total NO must pass `extreme_tail_problem`;
  - `min_price ≤ ask ≤ max_price` (defaults 0.80 and 0.99);
  - `spread ≤ max_spread` (default 0.08).
- `dedupe_conflicts` (lines 406–448): exact ticker/side, at most one total per game, at most one spread per team per game.
- `build_ladder` (line 474): legs ordered by `−side_ask`.
- **Not present:** a 96c floor for *PROT YES; a width gate under 8c; a same-player cap; a cross-wave reuse cap; ranking by mid.

`prewarm_pool.build_candidates` (line 285) has the same `max_spread=0.08` and also drops NCAAB *PROT props.

---

## 3. Failure attribution on the placed tickets

### 3.1 Compliance by slate date (placements)

| Date | Tickets | Legs | Misses | G1 *PROT <96c | G2 NCAAB | G3 unprotected YES | G4 wide 5c+ | G7 same-player extra | G9 3rd+ copy | Clean |
|---|---|---|---|---|---|---|---|---|---|---|
| Dec 3 | 30 | 842 | 153 | 0 | 207 | 132 | 0 | 24 | 348 | 94 |
| Dec 8 | 16 | 636 | 94 | 0 | 366 | 28 | 249 | 41 | 90 | 31 |
| Dec 11 | 18 | 866 | 115 | 0 | 199 | 34 | 4 | 0 | 536 | 90 |
| Dec 16 | 19 | 804 | 103 | 0 | 47 | 62 | 53 | 65 | 127 | 179 |
| Dec 21 | 36 | 1,765 | 264 | **683** | 107 | 94 | 343 | 262 | 485 | 144 |
| Dec 23 | 30 | 1,231 | 181 | 237 | 4 | 110 | 342 | 108 | 128 | 179 |
| Dec 25 | 34 | 825 | 113 | 201 | 0 | 131 | 119 | 98 | 276 | 63 |
| Dec 26 | 38 | 1,718 | 248 | **690** | **0** | **138** | 246 | 370 | **939** | 146 |

(All 22 dates are in `pH_compliance_by_date.json`. *PROT series first appear in the placed legs on Dec 21.)

- **NCAAB:** enforced. Zero placed NCAAB legs since Dec 24.
- ***PROT under 96c:** not enforced. About 40% of placed legs on Dec 21 and Dec 26.
- **Unprotected YES props:** still placed on Dec 26, from placers other than `fast_parlay_placer.py`. The current placer would drop them.
- **Reuse:** 939 of the 1,718 Dec 26 placements were the third or later copy of the same leg.

### 3.2 Leg-level flag calibration (unique legs, ask present)

| Flag | Definition | n | Games | Hit | Ask | Gap (pp) | z | Mid |
|---|---|---|---|---|---|---|---|---|
| G1 | `cls = PROT_FLOOR_YES` and ask < 0.96 | 686 | 43 | 80.9 | 87.4 | **−6.5** | **−2.83** | 85.1 |
| G2 | sport = NCAAB | 544 | 161 | 82.7 | 85.4 | −2.7 | −1.37 | 81.1 |
| G3 | `cls = STD_PROP_YES` (unprotected YES prop) | 639 | 95 | 84.7 | 86.8 | −2.2 | −1.35 | 85.8 |
| G4 | quote class WIDE_5_7C, WIDE_BID_BACKED or EMPTY_BOOK | 649 | 102 | 84.0 | 89.1 | **−5.1** | **−2.79** | 78.8 |
| G5 | ask < 0.80 or > 0.98 | 548 | 174 | 73.4 | 75.6 | −2.2 | −1.07 | 74.6 |
| G6 | max(model_p, cal_p) − mid ≥ 0.05 | 415 | 154 | 76.4 | 80.8 | −4.4 | −1.58 | 79.4 |
| G7 | second or later leg on the same player in a ticket | 355 | 46 | 81.1 | 86.0 | −4.9 | −2.05 | 83.1 |
| G8 | third or later leg from the same game in a ticket | 2,449 | 139 | 86.6 | 88.4 | −1.7 | −2.02 | 86.2 |
| none | no flag | 826 | 163 | **90.2** | 88.6 | **+1.6** | +1.31 | 87.8 |

G9 (reuse) does not appear at unique-leg level, because the first copy of a leg is never a reuse. It is tested on placements in §4.

**Time split.** Before Dec 18, unflagged legs ran +2.5 pp (445 legs); from Dec 18, +0.5 pp (381 legs). From Dec 18 the leaking cells are:
- G1 −6.5 (686 legs; all of G1 falls in this half);
- G4 −6.1 (490);
- G7 −5.1 (295);
- G6 −4.7 (138);
- G3 −2.7 (340).

G2 (NCAAB) was +0.2 from Dec 18 (76 legs) and −3.2 before. It is already retired.

### 3.3 Price-band calibration by side (rows 1 and 11)

| Side | Ask band | n | Hit | Ask | Gap | z | Brier mid − ask |
|---|---|---|---|---|---|---|---|
| NO | 80–85 | 391 | 81.6 | 82.2 | −0.6 | −0.30 | +0.0016 |
| NO | 85–90 | 925 | 88.5 | 87.2 | +1.3 | +1.29 | +0.0087 |
| NO | 90–93 | 668 | 92.1 | 91.0 | +1.0 | +0.96 | +0.0067 |
| NO | 93–96 | 525 | 93.5 | 93.7 | −0.2 | −0.14 | +0.0111 |
| NO | 96–98 | 122 | 95.9 | 97.0 | −1.1 | −0.69 | +0.0328 |
| YES | 80–85 | 330 | 76.1 | 82.3 | **−6.2** | −2.06 | −0.0028 |
| YES | 85–90 | 505 | 85.0 | 87.2 | −2.2 | −1.38 | −0.0008 |
| YES | 90–93 | 382 | 88.2 | 91.0 | −2.8 | −1.64 | −0.0016 |
| YES | 93–96 | 249 | 86.3 | 93.7 | **−7.4** | **−3.02** | −0.0022 |
| YES | 96–98 | 75 | 100 | 96.9 | +3.1 | — | −0.0021 |

- **YES legs:** the mid beats the ask by Brier in every band.
- **NO legs:** the ask beats the mid in every band. The NO-side mids are dragged down by empty or bid-backed books. For example, the mean mid of NO 96–98c legs is 87.7.
- **Rule:** use the mid only where the bid is ≥ 30c and the width is ≤ 4c; otherwise use the ask. This is fix F4.
- Splitting by quote class shows the same thing. On TIGHT books, YES mid − ask is −0.00048 and NO is +0.00028 (both small). On EMPTY_BOOK NO it is +0.187.

### 3.4 Model tails vs the mid (rows 4, 7, 8)

The sample is the 4,161 unique legs with a model price, a mid and an ask.

| Model − mid | n | Hit | Mid | Model | Ask |
|---|---|---|---|---|---|
| < −5c | 38 | 89.5 | 91.2 | 82.9 | 92.2 |
| −5 to −2c | 178 | 89.3 | 90.0 | 87.0 | 91.0 |
| ±2c | 2,555 | 87.2 | 87.5 | 88.1 | 88.5 |
| +2 to +5c | 975 | 86.6 | 85.3 | 88.4 | 86.9 |
| ≥ +5c | 415 | **76.4** | 79.4 | **87.8** | 80.8 |

- Brier: ask 0.1145, **mid 0.1139**, model 0.1154, min(model, mid) 0.1141.
- In the ≥5c-over cell by class: *PROT YES 28 legs at 67.9% (mid 84.0); TOTAL_FLOOR_YES 56 at 62.5% (mid 78.1); STD_PROP_YES 24 at 62.5%; player NO ceiling 236 at 80.9% (mid 79.4, so these are fine).
- The research claim "NB2/ZIP tails are covered" holds in the form "the market already prices the tail". Whenever the model saw more edge than the mid, the YES legs underperformed even the mid.

### 3.5 Same-game and same-player dependence (row 5)

| Pair relation (within a ticket, unique pairs) | Pairs | Miss rate | Both missed | Independent (observed rates) | Independent (mids) | Lift | phi |
|---|---|---|---|---|---|---|---|
| Different game | 165,188 | 12.9% | 1.9% | 1.6% | 2.1% | 1.16 | 0.024 |
| Same game, different player | 24,008 | 14.0% | 2.1% | 1.7% | 2.2% | 1.21 | 0.033 |
| **Same player** | 858 | 16.7% | **5.5%** | 2.3% | 2.2% | **2.37** | **0.246** |

- Against the mids, cross-game and same-game pairs are independent: 1.9 vs 2.1 and 2.1 vs 2.2. The lift over the *observed* rates comes from low-priced legs sitting together in the same tickets.
- Same-player pairs fail together at 2.4 times independence. This agrees with CLA-457 (rho 0.32).
- Today's de-duplication blocks only an exact duplicate ticker. It does not block a second stat or rung on the same player.

---

## 4. Two-sided ticket counterfactuals (placements, 277 tickets, 1,648 missed legs)

A ticket is **rescued** if it lost and every missed leg is flagged. A **passed winner** is a flagged leg that hit. The **random-drop null** is the exact probability that dropping the same number of legs at random removes every miss: C(L − m, k − m) / C(L, k), where L is the ticket's legs, m its misses and k its flagged legs, summed over tickets. The ratio is rescued divided by that null. "Kept multiplier" is 1 / ∏ ask over the kept legs.

| Rule | Legs flagged | Misses flagged | Passed winners | Rescued | Random null | Ratio | Median kept multiplier | Rescued at ≥10x | Rescues that empty the ticket |
|---|---|---|---|---|---|---|---|---|---|
| R1 *PROT <96c | 1,877 | 337 | 1,540 | 26 | 8.85 | **2.94** | 2.4 | 3 | 3 |
| R2 NCAAB | 1,162 | 183 | 979 | 10 | 9.80 | 1.02 | 7.6 | 1 | 6 |
| R3 unprotected YES | 1,318 | 267 | 1,051 | 13 | 11.28 | 1.15 | 7.1 | 0 | 7 |
| R4 wide 5c+ | 1,394 | 230 | 1,164 | 11 | 6.56 | 1.68 | 3.0 | 1 | 2 |
| R5 out of band | 1,123 | 315 | 808 | 14 | 13.06 | 1.07 | 1.8 | 0 | 6 |
| R6 model over mid by 5c+ | 1,082 | 255 | 827 | 10 | 7.45 | 1.34 | 2.4 | 0 | 0 |
| R7 same-player extra | 1,198 | 226 | 972 | 1 | 0.65 | 1.54 | 26.5 | 1 | 0 |
| R8 3rd+ leg in a game | 6,153 | 875 | 5,278 | 36 | 28.21 | 1.28 | 3.7 | 1 | 0 |
| R9 3rd+ copy of a leg | 3,178 | 517 | 2,661 | 32 | 25.92 | 1.23 | 1.5 | 0 | 4 |
| S1 = G1+G2+G3 (standing rules) | 4,357 | 787 | 3,570 | 49 | 30.73 | 1.59 | 3.3 | 4 | 16 |
| S2 = S1 + wide | 4,837 | 845 | 3,992 | 57 | 37.66 | 1.51 | 3.3 | 4 | 21 |
| S3 = S2 + same-player | 5,362 | 923 | 4,439 | 59 | 39.39 | 1.50 | 3.1 | 4 | 21 |
| S4 = S3 + reuse | 6,966 | 1,157 | 5,809 | 95 | 77.03 | 1.23 | 2.0 | 3 | 35 |
| S5 = S4 + model | 7,280 | 1,215 | 6,065 | 111 | 88.83 | 1.25 | 1.7 | 1 | 37 |

How to read the table:
- R1 is the only single rule well above its random null (2.94x).
- Wide-quote (1.68x) and same-player (1.54x) are positive but small at ticket level. Same-player rescued 1 ticket against a null of 0.65.
- Every stack beyond S3 converges to the null (ratio about 1.2), because it removes most of the legs.
- Two-sided cost of R1: it removes 337 misses and 1,540 winning placements. Removing those winners is what collapses the multiplier.

### 4.1 Walk-forward (`pW_walkforward_vetoes.json`)

A veto switches on at date D if, on unique legs from dates before D, it has n ≥ 50, gap ≤ −3 pp and game-clustered z ≤ −2.

- **Activation:** G1 and G4 from Dec 24. G3, G5, G6, G7 and G8 never reach the bar.
- **Test days Dec 24–26:** vetoed legs 268, hit 83.2% vs 87.9% ask and 86.0% mid. Kept legs 421, hit 88.1% vs 86.2% ask.
- **Tickets on test days:** 56, all lost. 21 would have had every miss removed. Their kept multipliers are 0 (emptied), 1.2 ×4, 1.7 ×2, 1.8, 1.9, 2.4 ×2, 3.3 ×2, 3.7, 4.2, 5.5, 8.6, 12.1, 20.5 and 46.7.
- So 3 of the 21 rescues are at 10x or more. The other 18 would have paid less than the 10x minimum of a normal rung.

---

## 5. Replay of the live placer's rules on December's legs

Rule L0 approximates `standing_rule_problems` plus the defaults. A leg is kept only if all of these hold:
- the sport is not NCAAB;
- the ask is between 0.80 and 0.99;
- the width is known and ≤ 8c;
- a YES leg is a moneyline (`…GAME`), a team total, or a *PROT prop that is not a team booster;
- a NO leg is in `TEAM_BOOSTER_SERIES` (game totals, team totals, full-game spreads).

The `extreme_tail_problem` line floor could not be replayed, so L0 keeps every tail-total NO and is an upper bound on supply.

The added gates:
- L1 = L0 + *PROT YES ask ≥ 0.96;
- L2 = L1 + width ≤ 4c;
- L3 = L2 + first leg per player in the ticket.

| Level | Unique kept legs | Hit | Ask | Mid | Brier (ask) | Tickets with any kept leg | Kept sub-ticket all-win | Expected all-win (mid) | Rescued vs null | Median kept multiplier | Kept ≥10x (won) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| L0 as coded | 889 | 86.5 | 88.7 | 86.9 | 0.1149 | 113 | 37 | 32.4 | 36 vs 26.9 | 4.8x | 38 (0) |
| **L1 + 96c *PROT** | 327 | **91.4** | 89.2 | 88.0 | **0.0740** | 92 | 61 | 48.8 | 60 vs 39.3 | 1.6x | 3 (0) |
| L2 + 4c width | 279 | 90.0 | 88.0 | 87.1 | 0.0863 | 92 | 61 | 54.1 | 60 vs 45.8 | 1.6x | 1 (0) |
| L3 + one per player | 261 | 89.3 | 88.0 | 87.2 | 0.0910 | 92 | 61 | 55.2 | 60 vs 46.9 | 1.5x | 1 (0) |

Kept classes at L0:
- *PROT YES: 652 legs at 85.9% vs an 89.7% ask;
- ALT_SPREAD_NO: 112 at 82.1% vs 85.7%;
- TAIL_TOTAL_NO: 101 at **94.1%** vs 86.4%;
- moneyline YES: 8 at 87.5%;
- team-total YES: 16 at 93.8%.

At L3, the 44 *PROT YES legs at 96c+ hit **44 of 44**.

**Reading.**
- The live placer's own rules, plus a 96c *PROT floor, turn December's legs into a 91% pool that beats its ask by 2.2 pp.
- That pool is thin. Spread across December's tickets it builds 1.1x–5.7x sub-tickets, which win as often as their mid predicts (61 actual vs 49–55 expected).
- At this leg quality a 100x rung needs about 40–45 legs at a 90% ask (0.9⁴⁴ ≈ 1/100). At a 91% hit rate that ticket wins about 1.6% of the time, before the 0.66 fill haircut.
- More rule stacking will not fix this. The fixes are supply (more 96c+ *PROT and 85c+ tail-total NO candidates per slate) and fill efficiency (§6).

L2 and L3 lower leg accuracy slightly against L1 on these few legs (−1.4 and −2.1 pp). That is a sample effect: they remove 48 and 66 legs, not a reversal. The leg-level evidence for width and same-player is in §3.2–3.5.

---

## 6. Combo multiplier efficiency (row 10)

The sample is the 229 tickets with a fill multiplier and an ask on every leg.

| Legs per ticket | Tickets | Won | Median fill multiplier | Median paid / ask-fair | Expected wins at ask | Expected wins at mid | Stake ($) |
|---|---|---|---|---|---|---|---|
| ≤ 4 | 1 | 0 | 1.4 | 1.00 | 0.73 | 0.71 | 1.05 |
| 5–8 | 2 | 0 | 2.7 | 1.08 | 0.90 | 0.82 | 2.55 |
| 9–12 | 3 | 1 | 3.4 | 0.95 | 0.67 | 0.61 | 5.00 |
| 13–20 | 32 | 0 | 76.9 | 0.81 | 1.55 | 1.30 | 53.36 |
| 21+ | 191 | 0 | 163.9 | **0.64** | 1.97 | 1.27 | 369.28 |
| **All** | 229 | 1 | — | 0.657 | 5.82 | 4.71 | 431.24 |

- Expected value at the ask: $292.70 returned on $431.24 staked (0.68). At the mid: $188.18 (0.44).
- One win against 4.71 expected at the mid has Poisson P(≤1) ≈ 0.051. That is consistent with legs that are about 1 pp worse than their mid, compounded over 25+ legs.
- The fill haircut grows with leg count: about 1.0 for 12 or fewer legs, 0.81 for 13–20 and 0.64 for 21+. A long ticket pays twice, once in leg accuracy and once in fill.
- This matches CLA-452 (ticket EV 0.49 of fair) and CLA-394 (the fill tick grid).

---

## 7. Boosters (tail-total NO and spread NO), by band and half

Unique legs, NCAAB removed.

| Class | Ask band | n | Games | Hit | Ask | z | Dec 18–26: n, hit, ask |
|---|---|---|---|---|---|---|---|
| Spread NO | 80–84 | 65 | 50 | 72.3 | 79.1 | −1.24 | 50, 70.0, 81.1 |
| Spread NO | 85–89 | 54 | 29 | 83.3 | 87.4 | −0.83 | 48, 81.3, 87.4 |
| Spread NO | 90+ | 28 | 24 | 92.9 | 92.5 | +0.06 | 18, 88.9, 92.4 |
| Tail-total NO | 80–84 | 50 | 39 | 86.0 | 80.4 | +1.18 | 41, 87.8, 81.2 |
| **Tail-total NO** | **85–89** | 45 | 27 | **95.6** | 86.8 | **+2.17** | 32, 93.8, 87.0 |
| **Tail-total NO** | **90+** | 44 | 36 | **97.7** | 92.2 | **+2.05** | 24, 100, 91.9 |

- **Tail-total NO at 85c+:** 86 of 89 legs hit (96.6%) against an 89.5% mean ask (27 + 36 game-band cells; some games appear in both bands). This agrees with CLA-452 (103 of 107).
- **Spread NO under 90c:** 119 legs at 77.3% against an 82.9% ask. It is the weakest booster family. This agrees with CLA-451/452.

Both are shadow candidates, not live rules. They are below the forward t-stat bar (z about 2.1).

---

## 8. Dabble 16-leg accuracy (rows 1 and 2 applied to Dabble)

- On 293 recent-era legs with Dabble's no-vig price (`q`, 20 slips, Nov 28–Dec 11):
  - hit 62.8%, slip model `p` 63.7%, Dabble `q` 63.2%;
  - Brier: model 0.2305, **no-vig 0.2292**, min(p, q) 0.2294;
  - the model never sat 5c or more above `q`.
- The no-vig price is the better anchor. "Devig is covered" holds for Dabble, and the slip probability should not exceed `q`.
- On all 537 legs (both eras): the model's 70–80% band hit 64.6% vs 75.3% predicted (96 legs). That band is all from the older era, which had no `q`.
- For the 20 complete 16-leg slips: 0 were clean vs 0.31 expected. Mean misses were 5.15 vs 5.42 expected.
- Dabble's binding constraint is leg price (mean p ≈ 0.64 per leg), not calibration. CLA-393 found that legs with a mid ≥ 0.965 hit about 95%. A 16-leg slip needs per-leg p ≥ 0.957 for a 50% clean chance.

---

## 9. Fixes: exact specification

All of these are shadow-first. None changes live code until Blaine approves.

### F1 — 96c floor on *PROT YES (row 12; strongest evidence)
- **Feature:** `prot_sub96 = series endswith "PROT" and side == "yes" and side_ask < 0.96`.
- **Rule:** drop the leg. If the player's 96c+ rung is at its exposure cap, take a **different player's** 96c+ *PROT rung. Never move to a tighter rung.
- **Evidence:** −6.5 pp (z −2.83, 686 legs). Rescues 2.94x its random null. Walk-forward active from Dec 24, with vetoed legs at −4.7 pp on test days. At L3 the 96c+ *PROT legs went 44 of 44.

### F2 — 4c quote-width gate, and rank by mid (row 3)
- **Features:** `width_c = round((side_ask − side_bid) × 100)` and `mid = (side_ask + side_bid) / 2`.
- **Rule:** keep a leg if `side_bid ≥ 0.30` and `width_c ≤ 4`. Order the ladder by `mid` descending, breaking ties by `side_ask` descending, instead of by `side_ask` alone.
- **Evidence:** wide YES −5.1 to −17.5 pp. Universe legs at 8c+ hit at the mid, 27–32 pp under the ask. Walk-forward active from Dec 24.

### F3 — one leg per player per ticket (row 5)
- **Feature:** `entity = game_token + "|" + player_token`, taken from the ticker. Key on team plus token: CLA-438 found name-token collisions.
- **Rule:** at most one leg per `entity` per ticket. If that player's safer rung is capped, switch to another player.
- **Evidence:** same-player pairs double-miss at 2.37 times independence (phi 0.246, 858 pairs). G7 is −4.9 pp (z −2.05).

### F4 — probability anchor from two-sided books only (rows 1 and 1b)
- `p_anchor = mid` if `side_bid ≥ 0.30` and `width_c ≤ 4`; otherwise `p_anchor = side_ask − 0.01` for YES and `side_ask` for NO.
- `p_leg = min(p_anchor, model_p)` if `model_p` is present, else `p_anchor`. The model may lower a leg's probability, never raise it.
- **Evidence:** EMPTY_BOOK NO mid Brier +0.187 against the ask. On NO legs the ask beats the mid in every band. When the model sits 5c+ over the mid, legs underperform the mid by 3 pp.

### F5 — shadow-only booster flags (row 11)
- `B_tailNO85 = series in GAME_TOTAL_SERIES ∪ TEAMTOTAL_SERIES and side == "no" and side_ask ≥ 0.85 and extreme_tail_problem is None` (preferred booster).
- `B_spreadNO_sub90 = series in TEAM_SPREAD_SERIES and side == "no" and side_ask < 0.90` (veto candidate).
- Log both. Do not enforce either.

### Prototype

`CLA-467_scripts/cla467_coverage_lint.py` is unexecuted. It implements G1–G9, F1–F5 and the L0–L3 replay as pure functions over pool or ticket JSON, with no network calls, and emits the shadow schema below. The jq stage programs it mirrors are in `CLA-467_scripts/README.md`.

Pseudocode for the pre-placement lint:

```
for leg in candidate_pool:
    q = quote(leg)                               # side_ask, side_bid
    leg.width_c = round((q.ask - q.bid) * 100) if q.bid else None
    leg.two_sided = q.bid is not None and q.bid >= 0.30 and leg.width_c <= 4
    leg.p_anchor = (q.ask + q.bid) / 2 if leg.two_sided else (q.ask - 0.01 if side == "yes" else q.ask)
    leg.p_leg = min(leg.p_anchor, leg.model_p) if leg.model_p else leg.p_anchor
    leg.flags = [F1 if prot_yes and q.ask < 0.96,
                 F2 if not leg.two_sided,
                 B_tailNO85 / B_spreadNO_sub90 (shadow)]
pool = [l for l in pool if not ({F1, F2} & set(l.flags))]
pool.sort(key=(-p_leg, -ask))
ticket = []
for leg in pool:
    if entity(leg) in {entity(x) for x in ticket}:
        continue                                 # F3: switch player, never tighten
    ticket.append(leg)
    if prod(1/ask) * expected_fill_ratio(len(ticket)) >= rung_target:
        break
emit shadow rows; never send orders
```

### Shadow-output schema (`shadow_cla467_<slate>.jsonl`, one row per candidate leg per wave)

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `wave_label`, `ts_pt` | str | Slate date, wave label, and build time (Pacific) |
| `ticker`, `side`, `series`, `sport`, `cls` | str | Leg identity and class (classes as in `legs453`) |
| `entity` | str | `game_token|player_token`, or `game_token|TEAM` for team legs |
| `side_ask`, `side_bid`, `width_c`, `mid` | num | Quote at build time |
| `two_sided` | bool | bid ≥ 0.30 and width ≤ 4c |
| `p_anchor`, `model_p`, `p_leg` | num | F4 anchor, model price, and min of the two |
| `flags` | list[str] | Any of `G1_prot_sub96`, `G3_unprot_yes`, `G4_wide_quote`, `G5_out_of_band`, `G6_model_over_mid`, `G7_same_player_extra`, `G8_same_game_3plus`, `G9_reuse_3rd_copy`, `B_tailNO85`, `B_spreadNO_sub90` |
| `live_rule_l0` | bool | Would the current placer keep it |
| `shadow_keep_l3` | bool | Would L3 (L0 + F1 + F2 + F3) keep it |
| `prior_copies` | int | Earlier placements of this ticker and side today |
| `y` | int or null | Filled at grading (1 hit, 0 miss, null void) |

### Promotion criteria (each fix separately, counted in the multiple-testing ledger)

1. Score forward slates only, starting with the first slate after this report (Dec 28). The Dec 27+ results stay sealed for the holdout.
2. **Leg level:** on at least 150 flagged forward legs from at least 40 games, flagged legs hit below the ask with game-clustered **t ≤ −3.0**, and kept legs are not worse than the ask (gap ≥ −0.5 pp).
3. **Ticket level:** rescued tickets exceed the random-drop null by at least 1.5x, and at least 25% of rescues keep a multiplier of 10x or more. F1 meets the ratio today but not the 10x share (3 of 26).
4. **Supply check:** with the fix, a slate still yields at least one compliant ticket at 50x or more, with expected wins at the mid ≥ 0.015 per ticket after the measured fill ratio for its leg count (§6).
5. Blaine reviews the shadow file and says yes. Until then nothing changes in `fast_parlay_placer.py`, `prewarm_pool.py` or any live gate.

---

## 10. Multiple-testing ledger (this brief)

| Family | Versions tested |
|---|---|
| Leg flags G1–G8 (unique legs), plus G9 on placements | 9 |
| Ticket rules R1–R9 and stacks S1–S5 | 14 |
| Live-placer replay levels L0–L3 | 4 |
| Walk-forward activation rule (n ≥ 50, gap ≤ −3 pp, z ≤ −2) | 1 |
| Booster band cells (2 classes × 3 bands) | 6 |
| Dabble anchors (p, q, min) | 3 |
| Price-band × side cells | 14 |
| **Total** | **51** |

With 51 looks, a Bonferroni threshold at α = 0.05 is |z| ≥ 3.3. No cell in this brief clears it. The strongest are YES 93–96c (z −3.02), *PROT under 96c (−2.83) and wide quotes (−2.79). F1 rests on its agreement with CLA-276/296/394/450/452/457, which found the same gap on separate looks, not on this brief's z alone.

---

## 11. Limits and traps

- **L0 is an approximation of the placer.** `extreme_tail_problem` was not replayed, and moneyline detection uses the `GAME` suffix. The supply figures are upper bounds.
- **Missing quotes.** 1,347 placements have no fill row (manual or untracked tickets) and 450 have no bid. They are excluded wherever a width or mid is needed.
- **Missing results.** The ticket table counts a leg as missed only when `y = 0`. Voids are not represented in `legs453` (no null `y`).
- **The mid as a probability fails on one-sided books.** Any study that says "mid is the leg probability" should state its bid floor. CLA-453 used two-sided books, which is why it found mid better than ask.
- **Line numbers** refer to `fast_parlay_placer.py` (1,116 lines) and `prewarm_pool.py` (1,290 lines) at commit `c3203d137`, read at 11:07 PM PT.
- **No MLB legs** were in December's placed tickets. NCAAF had 13 placements. Neither sport is evaluated.
- **No Python ran.** Every number comes from the jq programs in the README.
