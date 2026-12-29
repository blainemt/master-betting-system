# CLA-578: Follow-through on CLA-549, cross-sport transfer of the "Practical rule from the experiments"

**Worker:** Claude Architect, worker 5 · **Written:** 2026-12-28, from 02:42 AM PT · **Mode:** research, spec and prototype only
**Parent:** `research/claude_architect/reports/cla-549_cross_sport_transfer_practical_rule_from_the_experiments.md` (CLA-549). It turned the four GB-145 bullets into a cluster rule (at most one leg per player, at most one leg per game-line cluster), registered four shadow items (S549-1 to S549-4) and left a linter, `CLA-549_scripts/cla549_cluster_rule.py`, that was never run.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. No other sport appears in any table.
**Safety:** No database was opened. No RFQ, quote request or order was sent. No production file was edited, nothing was committed or pushed, and no daemon was touched. No result for a game on Dec 27, 2026 or later was opened. The Dec 28 pool was read for quotes only. `python3` needed approval in this runner and was not used, so every number below comes from inline single-line `jq` over extracts saved by earlier briefs. The v2 linter (`CLA-578_scripts/cla578_cluster_rule_v2.py`) has **not been executed**.

---

## 0. Verdict

**The cluster form of the rule holds out of sample for game-line clusters. Three parts of CLA-549 need correcting, and its linter has six defects that matter. 0 promotions. Shadow items: two narrowed, one merged, two new.**

| # | Question this follow-through asked | Answer |
|---|---|---|
| F1 | Does CLA-549's dependence map hold in both chronological halves? | **Line clusters, yes:** NCAAB 0.214 then 0.205; NBA 0.186 then 0.140. **Same player, yes:** NBA 0.090 then 0.125; NFL B half 0.143 (SE 0.026). **"Different players in one game are independent" is an average, not a constant.** NBA was −0.026 (SE 0.005) in the first half and +0.009 (0.006) in the second. Cross-game stays at about 0 in every sport and half |
| F2 | Does adding the ρ term to the joint probability help on held-out pairs? | **Line clusters: yes.** NBA joint-hit Brier gain +173 ×10⁻⁵ (SE 95). Realized joint hit was 0.831, against 0.783 under independence and 0.801 with ρ. NCAAB +34 (46). **Same player: no.** −17 (SE 6): the lift moves the estimate the wrong way, because those legs' marginals are already too high (realized joint 0.815 against 0.825 under independence). Lift line clusters only. Never lift a stack whose marginals are uncorrected |
| F3 | What is inside the "different players, same game" average? | NBA **opposing-team YES floors on 3PT and REB** are anti-correlated: ρ −0.139 (SE 0.025, 687 pairs, 20 dates). Second half: joint hit 0.770 against 0.804 under independence, a Brier gain of 51 (SE 24) using the first-half ρ. **The box score shows no such mechanism:** on 344 games, an opponent's 1+ three against a player's rebound floor gives φ −0.009 (SE 0.013). The split was chosen after seeing the data. It is a shadow WARN (S578-5), not a rule |
| F4 | S549-1 (NHL solo NO ceilings beat the ask): is it independence? | **No. It comes from which player gets picked within a game.** Solo legs hit 57 of 58 (98.3%) at an 89.3c ask, against 90.9% for same-game legs. The gap is the same **inside the same game on the same day**: +8.4 pp (SE 5.1, 31 games), and +8.4 (SE 3.2) within date × ask band. 54 of the 58 are NO on 2+ or 3+ points. This is the same lead as CLA-212 (NHL depth) and CLA-547 (S547-1): **one lead, counted once** (S578-1) |
| F5 | S549-3 (98c+ padding veto, NBA): does it survive Dec 26, and where does it sit? | It survives (291 legs, 94.8% hit against a 97.0c mid; Dec 26: 22 of 23). But it is **almost all rebounds NO**: 62 of 69 (89.9%) against a 96.9c mid, z −1.9, and stable by half (89.5 / 90.0). The other 98c+ NBA legs run 214 of 222 (96.4%) against a 97.0c mid (−0.6 pp). Points NO at 98c+ went 37 of 37. Narrowed to S578-3 |
| F6 | S549-4 (98c+ extreme tail totals): can the NBA/NHL/NFL/MLB analogs be measured? | **Not on market asks.** No placed or tracked NBA, NHL, NFL or MLB tail-total leg sits at 97.5c+. The research rungs give base rates: NHL NO Over 9.5 at 92.6% and NO Over 10.5 at 95.2% (3,531 games; 2026-27: 94.4% on 592). The walk-forward model is calibrated but never exceeds 95.6%. **A 98c+ NHL total NO is therefore 2.7+ pp above the unconditional base rate** and needs a conditional model before any booster use. In NCAAB, model margin NO at 97.5c+ is overconfident: 95.4% against 98.3% (414 games, z −2.75) |
| F7 | Is the CLA-549 linter correct? | **No. Six defects matter (D1–D6, section 9).** The worst: (D1) a player regex that needs a jersey number misreads 85 of 4,271 placed player legs (2.0%) as game lines; (D2) the `ML` substring matches every `KXMLB` series, so every MLB player prop would become a line leg; (D4) the 96c `*PROT` floor is checked on the ask, and in the Dec 28 pool 4 of the 5 `*PROT` YES legs asked 96c+ have a mid below 96c (quote widths 5–8c) |

**Practical rule, cross-sport form v2 (shadow only; supersedes CLA-549 section 0):**

1. Build tickets from **dependence clusters**: one player, or the game-level lines of one game. At most one leg per cluster. Unchanged from CLA-549.
2. Joint-probability audit: **add the ρ lift for line clusters only.** Same-player stacks stay blocked by rule 1. Where one exists anyway, price it at the product of **haircut** marginals (mid, minus the `*PROT` haircut under 96c), with no lift.
3. **Different-player same-game legs are allowed**, but the NBA pair "opposing-team 3PT YES + REB YES" gets a shadow WARN (`OPP_3PT_REB_YES`). It is not a block.
4. **98c+ padding:** the evidence supports a veto candidate only for **NBA rebounds NO at 98c+**. Other 98c+ legs get the flag `PAD_UNMEASURED` in NHL, NFL, NCAAF and MLB, and no flag in NBA, until measured.
5. **`*PROT` YES floor at 96c is checked on the mid, with quote width ≤ 4c**, not on the ask. This is a lint correction only; the threshold is unchanged.
6. Standing rules are unchanged: Protected Picks on every parlay; `*PROT` on every YES player prop; no NCAAB on live tickets (now a BLOCK in the linter, not a WARN); Dabble exactly 16 legs; if the safer rung is capped, switch player rather than move to a tighter rung.

**Dollar view, $5 ticket, fees ignored.**
- One NBA rebounds-NO leg at 98c+ multiplies the payout by 1/0.982 = 1.018 and survival by 0.899 (realized). Ticket value falls 8.4%, about −$0.42 of expected value on a fairly priced $5 ticket. Any other NBA 98c+ leg: about −1.9% (−$0.10).
- One opposing 3PT-YES / REB-YES pair: survival ×0.958 (second-half realized against independence), about −$0.21 on a fairly priced $5 ticket. This rests on a post hoc split with no mechanism.
- Line-cluster stack: true joint is above the product, but the maker takes about 2% per same-game leg (CLA-548), so that stays a pricing question for the S549-2 collector.

---

## 1. What CLA-549 left open and what this brief did

CLA-549 measured, pooled over Nov 1 to Dec 26 placed legs: where dependence sits (T2), what it does to block and ticket survival (T3–T4), same-game quote credit (T5), padding (T6) and Dabble (T7). Its open items were:

| CLA-549 item | Status before | What this brief did | Section |
|---|---|---|---|
| T2 dependence map | One pooled estimate per sport | Split each sport at its median test date and recomputed every pair type | 3 |
| `p_joint_est` (ρ lift) | Defined, never validated | Walk-forward: ρ fit on half A, joint-hit Brier and double-miss counts scored on half B | 4 |
| "Different players are independent" | Pooled ρ ≈ 0 | Split by teammate or opponent, by side pair, and by stat pair; checked the box score for a mechanism | 5 |
| S549-1 NHL solo NO ceilings | z 2.7, within date × class | Halves, ask bands, rungs, players, and **within the same game**; reconciled with CLA-212 and CLA-547 | 6 |
| S549-3 98c+ padding | NBA 268 legs, through Dec 25 | Added Dec 26 (`CLA-274_scripts/panel_trk26.jsonl`); split by stat family and side | 7 |
| S549-4 98c+ tail-total NO | NCAAB only | Placed legs at 95c+ by sport; CLA-543 research rungs by sport and top band; NHL NO Over 8.5/9.5/10.5 base rates; Dec 28 pool, quotes only | 8 |
| `cla549_cluster_rule.py` | Never executed | Ran its classifier logic in jq against the extract's ground-truth unit field (4,271 player legs, 875 line legs) and against the Dec 28 pool; desk-checked every branch; wrote v2 | 9 |
| S549-2 same-game credit by sport | Needs a quote collector | Not testable without RFQs (forbidden here). Spec kept; schema field added | 11 |

---

## 2. Data and leakage controls

| Source (all read-only JSONL, under `research/claude_architect/reports/`) | Rows used | Dates | Used for |
|---|---|---|---|
| `CLA-178_scripts/wf_legs.jsonl` | 5,146 unique priced placed legs at 85–99c (dedup on market + side), from 8,300 | Nov 1 – Dec 26 | F1–F4, F7 |
| `CLA-274_scripts/panel_trk26.jsonl` | 26,977 tracked legs; 1,689 with an ask of 97.5c+ and a result (NBA 291, NCAAB 1,395, NHL 3) | Dec 3 – Dec 26 | F5 |
| `CLA-543_scripts/legs_{nba,nfl,nhl,mlb,ncaab,ncaaf}.jsonl` | Walk-forward research rungs: NHL 38,841; MLB 69,524; NFL 97,972; NCAAB 28,995; NBA 3,555; NCAAF 3,234 | MLB 2023–2025; NHL 2024 – Dec 22, 2026; NFL 2000 – Dec 25, 2026; others in 2026-27 | F6 |
| `CLA-067_scripts/pg.jsonl` | 344 final NBA games of 2026-27 with player boxes | Oct 20 – Dec | F3 mechanism check |
| `CLA-542_scripts/shadow_pool_legs_20261228.jsonl` | 86 pool legs, **quotes only** | Dec 28 (generated Dec 27, 11:50 PM PT) | F6, F7 |
| `CLA-542_scripts/sport_registry_20261226.jsonl` | Series registry | Dec 26 snapshot | F7 |

- **Holdout:** every graded row is dated Dec 26 or earlier. The Dec 28 pool was read for asks, bids, mids and tickers only; it has no outcomes.
- **Walk-forward:** the residual is `r = y − p2`, where `p2` is the ask plus a class-by-rule-status offset learned from strictly earlier dates (CLA-178). In F2, ρ comes from half A only and is scored on half B. The CLA-543 rung probabilities are walk-forward by construction.
- **Split dates (median test date per sport):** NBA Dec 16, NHL Dec 8, NCAAB Dec 8, NFL Nov 29, NCAAF Nov 28. Half A is before the split date; half B is on or after it.
- **Count note:** CLA-549's T1 quoted 3,463 NBA test legs before deduplication on market + side; after deduplication there are 3,426 (NHL 808, NFL 409, NCAAB 456, NCAAF 47). Its T2 already deduplicated, and its T2 pair counts were reproduced exactly here: NBA different-player pairs total 37,361 in both briefs.
- **Clustering:** standard errors are clustered by game date unless the table says game. Half B has 4–8 dates per sport, so half-B SEs are rough.

---

## 3. F1: split-half stability of the dependence map

Residual pair correlation: estimate (date-clustered SE) [pairs]. File: `CLA-578_scripts/t2_halves.jsonl`.

| Sport | Half | Same player | Other player, same game | Game-line cluster | Player × line, same game | Different games |
|---|---|---|---|---|---|---|
| NBA | A | **0.090** (0.040) [833] | **−0.026** (0.005) [9,982] | 0.186 (0.121) [271] | −0.009 (0.052) [947] | −0.003 (0.001) |
| NBA | B | **0.125** (0.048) [2,120] | **+0.009** (0.006) [27,379] | **0.140** (0.010) [509] | −0.009 (0.010) [5,535] | −0.002 (0.001) |
| NFL | A | −0.016 (0.125) [18] | 0.021 (0.008) [652] | [1] | — | 0.012 (0.005) |
| NFL | B | **0.143** (0.026) [184] | 0.006 (0.014) [3,283] | 0.201 (0.422) [24] | 0.040 (0.027) [608] | −0.003 (0.010) |
| NHL | A | — | −0.004 (0.026) [1,158] | [1] | 0.096 [30] | 0.007 (0.009) |
| NHL | B | 0.067 (0.170) [57] | 0.039 (0.020) [3,875] | 0.113 (0.080) [53] | −0.038 (0.018) [694] | −0.014 (0.008) |
| NCAAB | A | — | — | **0.214** (0.034) [151] | — | −0.006 (0.002) |
| NCAAB | B | — | — | **0.205** (0.047) [337] | — | −0.011 (0.002) |
| NCAAF | A | — | — | −0.224 (0.054) [12] | — | 0.139 (0.241) [24] |
| NCAAF | B | — | — | −0.071 (0.016) [17] | — | −0.020 [480] |
| MLB | — | no placed legs (offseason) | | | | |

**Reading.**
- **The NCAAB line cluster is the most stable number in the brief** (0.214 then 0.205). The NBA line cluster (0.186 then 0.140) and NBA same player (0.090 then 0.125) keep sign and size. Cross-game correlation stays within ±0.015 everywhere it has more than 400 pairs. CLA-549's two positive dependence units transfer.
- **NBA "other player, same game" flips sign**, from −0.026 (z −5) to +0.009. CLA-549's pooled 0.000 is a mix of two regimes, not evidence of a constant zero. The players are not independent at every point; the market-plus-builder residual averaged out over the season. Section 5 decomposes it.
- **NHL other player rises to 0.039 (SE 0.020) in half B**, consistent with CLA-549's shared-scoring-environment note (0.029 pooled). It is still under z 2.
- NCAAF stays uninterpretable: 29 line pairs, 4 dates, and opposite signs from the other sports.

---

## 4. F2: does the ρ lift help on held-out pairs?

For every same-game pair of unique legs in half B, the joint-hit prediction is `p_i·p_j` (independence) or `p_i·p_j + ρ_A·√(p_i q_i p_j q_j)` (ρ from half A), with `p = p2`, scored against `y_i·y_j`. File: `CLA-578_scripts/t9b_wf_joint_brier.jsonl`. Positive gain means the ρ version is better.

| Sport | Pair type | Half-B pairs / dates | ρ_A | Joint hit: realized / independent / with ρ | Brier gain ×10⁻⁵ (SE) |
|---|---|---|---|---|---|
| NBA | Game-line cluster | 509 / 5 | 0.186 | 0.831 / 0.783 / 0.801 | **+173 (95)** |
| NCAAB | Game-line cluster | 337 / 4 | 0.214 | 0.834 / 0.819 / 0.837 | +34 (46) |
| NBA | Same player | 2,120 / 7 | 0.090 | 0.815 / 0.825 / 0.832 | **−17 (6)** |
| NBA | Opposing 3PT YES × REB YES | 473 / 6 | −0.075 | 0.770 / 0.804 / 0.798 | +51 (24) |
| NBA | Other player | 26,906 / 8 | −0.025 | 0.804 / 0.826 / 0.824 | +7 (3) |
| NBA | Player × line | 5,535 / 7 | −0.009 | 0.789 / 0.809 / 0.808 | +2 (3) |
| NFL | Other player | 3,283 / 4 | 0.021 | 0.764 / 0.822 / 0.824 | −20 (19) |
| NHL | Other player | 3,875 / 7 | −0.004 | 0.810 / 0.841 / 0.841 | +2 (1) |

Double-miss counts on the same half-B pairs (`t9_wf_double_miss.jsonl`), realized / independence / ρ_A: NBA lines 10 / 6.8 / 16.4; NCAAB lines 10 / 3.0 / 8.9; NBA same player 44 / 17.9 / 32.8; NBA opposing 3PT × REB 0 / 5.1 / 1.9.

**Reading.**
- **Line-cluster ρ is a real out-of-sample improvement** (NBA z 1.8, NCAAB z 0.7, both positive). In NBA the realized joint (0.831) is above even the ρ version (0.801), so half-A ρ is if anything too small for the joint-hit event. NCAAB double misses (10 against 3.0 under independence and 8.9 with ρ) match the ρ model.
- **Same-player lift fails, and the reason is marginal calibration, not the correlation.** Half-B same-player pairs hit jointly at 0.815, *below* the independence product of 0.825, even though their residual correlation is positive (0.125). Their marginals are too high: the `*PROT` YES shortfall of −3.5 pp per leg (CLA-549 T1) sits mostly in these stacked players. Lifting a product of optimistic marginals makes it worse. **Rule for `p_joint_est`: no lift for same-player clusters. Use haircut marginals.** The cluster rule already blocks these stacks; this only matters for audit rows.
- Every independence prediction is above the realized joint in NBA, NFL and NHL half B (0.826 against 0.804; 0.822 against 0.764; 0.841 against 0.810). Half-B marginals at `p2` were optimistic everywhere, which is CLA-549's `*PROT` and NFL late-season shortfall again. This is the main reason ticket survival misses the product of asks. Dependence is second-order next to marginal calibration.

---

## 5. F3: what sits inside "different players, same game"

**5.1 By teammate or opponent, and by side pair** (`t2b_team_side.jsonl`; team is the first three letters of the player block, which is exact for NBA and approximate for NHL's two-letter codes LA, SJ, TB and NJ):

| Sport | Pair | Pairs | ρ (SE) | Half A / half B |
|---|---|---|---|---|
| NBA | Opponents, YES + YES | 4,788 | **−0.057 (0.015)** | −0.023 / −0.069 |
| NBA | Opponents, NO + NO | 6,932 | 0.003 (0.015) | −0.036 / 0.019 |
| NBA | Opponents, mixed sides | 8,017 | 0.021 (0.012) | −0.019 / 0.034 |
| NBA | Teammates, YES + YES | 3,958 | 0.033 (0.027) | −0.034 / 0.057 |
| NBA | Teammates, NO + NO | 6,748 | −0.001 (0.007) | −0.012 / 0.004 |
| NBA | Teammates, mixed | 6,918 | −0.007 (0.009) | −0.037 / 0.003 |
| NFL | Opponents, NO + NO | 2,086 | −0.030 (0.018) | |
| NFL | Opponents, mixed | 787 | 0.048 (0.020) | |
| NHL | Opponents, NO + NO | 2,881 | 0.024 (0.035) | |
| NHL | Teammates, NO + NO | 2,143 | 0.037 (0.025) | −0.019 / 0.054 |

Teammate YES floors do not show the usage-competition anti-correlation a sharing model would predict (0.033, not negative). The only cell that is negative in both halves is **opponents, YES + YES**.

**5.2 NBA opponents, YES + YES, by stat pair** (post hoc; cells with 150+ pairs):

| Stat pair | Pairs / dates | ρ (SE) |
|---|---|---|
| **3PT + REB** | 687 / 20 | **−0.139 (0.025)** |
| 3PT + 3PT | 175 / 17 | −0.158 (0.065) |
| REB + REB | 837 / 23 | −0.044 (0.034) |
| PRA + REB | 160 / 5 | −0.211 (0.135) |
| 3PT + AST | 287 / 19 | −0.049 (0.047) |
| AST + PTS | 321 / 19 | −0.035 (0.072) |
| PTS + REB | 718 / 19 | −0.016 (0.025) |
| AST + REB | 721 / 22 | −0.012 (0.054) |
| PTS + PTS | 182 / 16 | +0.031 (0.078) |
| 3PT + PTS | 310 / 16 | +0.043 (0.052) |

By class: `*PROT` + `*PROT` 2,307 pairs, −0.062 (0.009) on only 5 dates; `*PROT` + unprotected YES 664 pairs, −0.126 (0.045); unprotected + unprotected 1,817 pairs, −0.025 (0.023).

**5.3 Mechanism check in the box score.** The obvious story is that one team's made threes leave fewer misses for the other team's rebounders. On 344 final NBA games of 2026-27, players with 20+ minutes and 5+ games, demeaned by player:
- Opponent's threes made against own rebounds: count correlation −0.007 (game-clustered SE 0.005), 26,578 ordered pairs. Against defensive rebounds: −0.008.
- Floor events (opponent shooter with average 1.5+ threes makes 1+; rebounder with average 6+ reaches 60% of his average): φ −0.009 (SE 0.013) on 5,102 pairs. Teammates: +0.026 (0.018).

**Reading.** The −0.139 leg-level anti-correlation has **no box-score counterpart**. The rebound-share story does not hold at the floor rungs that get placed. So the pattern most likely comes from which opposing pairs got placed (shared builder picks on particular games and dates), or from price errors that move together, not from basketball. It also persists out of sample: half B joint 0.770 against 0.804, Brier gain z 2.1. Because the stat split was chosen after seeing the side split, this stays a **shadow WARN, S578-5**. Under this brief's ledger the pooled z of −5.6 would clear Bonferroni (about 3.7), but it is date-clustered on 20 dates with post hoc selection, and the out-of-sample z is 2.1.

---

## 6. F4: S549-1, the NHL solo NO-ceiling lead

NHL `NO_CEIL` legs, 85–99c, unique, Nov 1 – Dec 26. `I` = only leg from its game on its ticket.

| Cut | Solo (`I`) | Same-game (`S`) |
|---|---|---|
| Half A (to Dec 7) | 26 legs, 3 dates: 100% at 88.8c | 356 legs: 91.0% at 88.8c |
| Half B (Dec 8 on) | 32 legs, 6 dates: 96.9% at 89.7c | 326 legs: 90.8% at 90.9c |
| 85–89c | 29: 96.6% at 87.0 | 340: 88.5% at 87.2 |
| 90–94c | 26: 100% at 91.1 | 298: 93.3% at 92.0 |
| NO on 2+ points (`KXNHLPTS` rung 2) | 47: **97.9%** at 89.4 | 331: **88.8%** at 88.7 |
| NO on 3+ points | 7: 100% at 89.6 | 104: 96.2% at 90.6 |
| Within date × ask band effect | **+8.4 pp (SE 3.2)**, 446 legs, 9 dates | |
| **Within the same game and date** | **+8.4 pp (SE 5.1)**, 31 games, 8 dates: solo 41 legs at 97.6% (88.8c), same-game 282 legs at 92.6% (90.3c) | |
| Distinct players / games | 53 players / 39 games | 322 / 89 |
| By date (solo misses) | Nov 28 0/10, Dec 3 0/15, Dec 8 1/6, Dec 26 0/17; others 0 | |

**Reading.**
- The lead is real in both halves and every ask band, and it is not a game-environment effect. **31 of the 39 solo games also had same-game NO ceilings placed on other tickets that day, and inside those games the solo pick still beat its same-game neighbours by 8.4 pp.** So the solo legs are not drawn from quieter games. They are different players in the same games.
- The mechanism CLA-212 proposed fits: the leg placed alone is the builder's **first pick per game by stored edge** (CLA-212: first pick +7.7, n 93). Deep same-game picks are the ones near or under the ask. That is a ranking property of the builder, not a dependence property of the ticket.
- **CLA-212 (NHL depth), CLA-547 (S547-1) and CLA-549 (S549-1) measure one lead on the same placed legs.** It is registered once, as S578-1, with one forward test. The within-game z is 1.6 and the within-band z 2.6. Neither clears 3.0.
- **The ticket rule does not change.** "Put an NHL NO ceiling alone in its game" would not move hit probability. Picking the builder's top-ranked NO ceiling per game might, and that is what the forward test has to isolate.

---

## 7. F5: S549-3, the 98c+ padding veto, with Dec 26 added

Tracker legs with an ask of 97.5c or more and a result, Dec 3 – Dec 26 (`panel_trk26.jsonl`). Game-clustered z against the mid.

| Sport | Family | Side | Legs / games | Ask | Mid | Hit | z vs mid | Half A / B hit | Dec 26 |
|---|---|---|---|---|---|---|---|---|---|
| NBA | Rebounds | NO | 69 / 52 | 98.2 | 96.9 | **89.9** | **−1.9** | 89.5 / 90.0 | 4 of 5 |
| NBA | Assists | NO | 83 / 58 | 98.3 | 97.1 | 95.2 | −0.8 | 91.9 / 97.8 | 1 of 1 |
| NBA | Threes | NO | 71 / 50 | 98.3 | 96.8 | 95.8 | −0.4 | 95.8 / 95.7 | 9 of 9 |
| NBA | Points | NO | 37 / 29 | 98.4 | 97.0 | **100** | +4.4 | 100 / 100 | 4 of 4 |
| NBA | Assists | YES | 26 / 24 | 98.4 | 97.1 | 96.2 | −0.3 | | 3 of 3 |
| NBA | Rebounds | YES | 5 | 98.0 | 96.2 | 100 | | | 1 of 1 |
| NCAAB | Total | NO | 177 / 108 | 98.6 | 97.1 | **93.2** | −1.3 | 92.7 / 96.2 | — |
| NCAAB | Spread | NO | 951 / 490 | 98.5 | 97.2 | 97.9 | +1.2 | | — |
| NCAAB | Moneyline / spread YES / total YES | | 53 / 125 / 89 | 98.4–98.6 | 96.9–97.9 | 98.9–100 | | | — |
| NHL | Points | NO | 3 | 98.7 | 96.7 | 100 | | | 2 of 2 |

NBA 98c+ in all: 291 legs, 276 hit (94.8%) against a 97.0c mid, the same as CLA-549's 268-leg figure. Dec 26 alone: 22 of 23. **Without rebounds NO: 214 of 222 (96.4%) against 97.0c, −0.6 pp. Rebounds NO alone: −7.0 pp.**

Placed legs at 95–99c (`wf_legs`, unique): NBA NO ceilings 232 legs at 96.8c hit 96.6%, and the 76 of them at 97.5c+ hit 100%. NBA `*PROT` YES 108 at 96.9c hit 97.2% (43 at 97.5c+: 100%). NFL NO ceilings 84 at 96.1c hit 96.4%. NHL NO ceilings 45 at 95.5c hit 93.3%, none at 97.5c+. Placed legs were picked by the builder, so they read better than the tracker; the tracker is the unselected test.

**Reading.**
- **A blanket "no 98c+ legs" rule is not supported.** The measured damage sits in NBA rebounds NO (and NCAAB total NO, research only). Rebound ceilings have the fattest right tail among NBA counting stats: one 18-board game from a 6-rebound player breaks a 98c ceiling. Points NO ceilings at 98c+ went 37 of 37.
- S578-3 is narrowed to an **NBA rebounds-NO 98c+ veto candidate**: z −1.9, stable across halves, needs t ≥ 3 forward.
- **Mirror:** rebounds YES floors at 98c+ went 5 of 5. Too few to read.

---

## 8. F6: S549-4, 98c+ extreme tail totals, by sport

**8.1 Market data at 97.5c+.** There are no NBA, NHL, NFL, NCAAF or MLB tail-total legs at 97.5c+ in the placed legs (placed tail NO at 95c+: NBA 3, NHL 8, NCAAB 13, and none at 97.5c+) or in the tracker (it covers NBA player props, NHL player points and NCAAB lines only). **The Dec 28 pool has no `KXNHLTOTAL` legs at all.** Its 98c+ legs are 5 NBA spread NO, 1 NBA team-total NO, 1 NHL team-total NO, 1 NFL team-total YES, 1 NCAAF team-total YES and 3 NBA `REBPROT` YES (quotes only).

**8.2 Model calibration in the top bands** (CLA-543 walk-forward research rungs, one row per game × class × rung; game-clustered z of hit against p):

| Sport | Class | Band of p | Legs | p | Hit | z |
|---|---|---|---|---|---|---|
| NHL | NO Over 8.5 (`TA` k8) | ~82.5 | 3,531 | 82.5 | 82.4 | −0.06 |
| NHL | **NO Over 9.5** (`TA` k9) | ~92.5 | 3,531 | 92.5 | **92.6** | +0.24 |
| NHL | **NO Over 10.5** (`TA` k10) | ~95.3 | 3,531 | 95.3 | **95.2** | −0.23 |
| NHL | NO Over 10.5, 2026-27 only | | 592 | 95.3 | 94.4 | |
| NHL | Away margin NO (`AN`) | 97.5+ | 2,095 | 97.6 | 97.4 | −0.41 |
| NHL | Home margin NO (`HN`) | 95–97.5 | 3,531 | 96.4 | 96.5 | +0.38 |
| NCAAB | **Underdog margin NO (`DN`)** | **97.5+** | 414 | **98.3** | **95.4** | **−2.75** |
| NCAAB | Underdog margin NO | 95–97.5 | 1,686 | 95.9 | 95.3 | −1.15 |
| NCAAB | Favourite margin NO (`FN`) | 95–97.5 | 1,933 | 96.5 | 96.6 | +0.35 |
| NFL | Total NO Over (`TN`) | 90–95 | 6,998 | 92.4 | 92.9 | +1.70 |
| MLB | Total YES Over (`TY`) | 90–95 | 6,201 | 93.7 | 94.0 | +1.05 |
| MLB | Favourite run-margin NO (`FA`) | 90–95 | 5,348 | 91.4 | 91.7 | +0.87 |
| NBA, NCAAB, NCAAF, NFL, MLB | Total NO Over (`TN`) | 95+ | 0 | rungs stop below 95% | | |

**Reading.**
- For NHL the booster family's base rates are firm: **NO Over 9.5 hits 92.6% and NO Over 10.5 hits 95.2%** over 3,531 games, with the walk-forward p within 0.1 pp. The research p is close to an unconditional base rate (maximum 95.6%). A Kalshi quote of 98c on NO Over 10.5 therefore claims 2.8 pp more than the base rate and needs conditioning (a 5.5 line, both starting goalies, xG), per the standing booster filter. **Spec for S578-4:** a 98c+ NHL tail-total NO is eligible as a booster only if a conditional model built before the game gives p ≥ mid on that game. Until that model exists, flag it `TAIL_ABOVE_BASE_RATE`.
- **NCAAB near-certain margins are overconfident in the model** (−2.9 pp at 97.5c+, z −2.75), matching the tracker's NCAAB total NO shortfall at 98c+. NCAAB is research only, so this is a calibration note for the NCAAB models, not a ticket rule.
- NHL margin NO at 97.5c+ is calibrated (97.6 against 97.4). The near-certain shortfall is not universal.
- NFL and MLB research rungs are calibrated at 90–95%. There is no evidence about 98c+ either way.

---

## 9. F7: desk-check of the CLA-549 linter, and v2

The v1 `unit_key` was reproduced in jq and run on every unique placed leg, then compared with the extract's own unit field (`u == "T"` marks a game-level leg):

| Sport | Truth: player → linter: player / line | Truth: line → linter: line / player |
|---|---|---|
| NBA | 3,083 / **75** | 264 / 4 |
| NFL | 380 / **9** | 20 / 0 |
| NHL | 723 / **1** | 84 / 0 |
| NCAAB, NCAAF | — | 456 / 0 and 47 / 0 |

| Id | Defect | Evidence | Effect | v2 fix |
|---|---|---|---|---|
| D1 | Player regex `^[A-Z]{2,4}[A-Z]+[0-9]+$` needs a jersey number. Some Kalshi player blocks end in a position code or carry no digits (`LACMSTRUSSF`, `MINBHYLANDPG`, `DETKHUERTERSF`, NFL `KCKCDST`) | 85 of 4,271 player legs (2.0%) read as lines: KXNBA3PT 15, REB 19, AST 14, PTS 13, `*PROT` variants 13, KXNFLTD 9, KXNHLGOAL 1. 19 of 947 player keys have no digits | False `LINE_CLUSTER_STACK` with any line leg of that game, and a missed `SAME_PLAYER_STACK` if one player appears in two block forms | A leg is a player leg when its series is not in the explicit line-series set and the ticker has a third block. Strip one trailing jersey number, or one position code, to form the key |
| D2 | `LINE_SERIES` matched by substring: `ML` is inside every `KXMLB…` series, and `1H` is inside `KXNFL1HTD` (first-half touchdown scorer, a player prop) | Code reading plus the registry list (`KXNFL1HTD` present) | Every MLB player prop (starter Ks, outs) becomes a game-line leg. MLB tickets would be clustered wrongly from the first day of the 2027 season | Exact-match set of line series taken from the registry `kind` field (game, spread, total, team total, 1H/1Q/1P/F5 variants). Unknown series fall back to `UNKNOWN_SERIES`, a WARN |
| D3 | `NCAAB_LIVE_EXCLUDED` is a WARN | Standing order: no NCAAB legs on live tickets | A live ticket with NCAAB passes the linter | BLOCK when `context == "live"`. WARN only in research context |
| D4 | The 96c `*PROT` YES floor is checked on the **ask** | Dec 28 pool: 5 of 39 `*PROT` YES legs ask 96c+, and 4 of those 5 have a mid below 96c (widths 5–8c; for example REBPROT YES at 98c ask, 94.5c mid). The mid is the leg probability (CLA-274, CLA-184); quotes 5c and wider are a trap (CLA-125) | Wide-quote `*PROT` legs pass the floor although their probability is about 94c | Check the floor on `mid ≥ 0.96` and `width ≤ 0.04` |
| D5 | `p_joint_est` lifts same-player clusters by ρ on raw mids | Section 4: same-player Brier gain −17 ×10⁻⁵ (SE 6) | Audit overstates the joint for exactly the stacks that lose | Lift line clusters only. Haircut `*PROT` YES marginals under 96c by 6 pp (CLA-296) before multiplying |
| D6 | `PAD_98C_PLUS` fires on every ask ≥ 0.975 | Section 7: shortfall concentrated in NBA rebounds NO; points NO 37 of 37 | Flag noise, and it collides with D4 (a 98c `*PROT` YES gets both flags) | `PAD_REB_NO_98` (NBA rebounds NO, ask ≥ 0.975), WARN; `PAD_UNMEASURED` for 98c+ legs in sports without tracker data; nothing for other NBA 98c+ legs |
| D7 (minor) | Self-test bound `p_joint_est > ask_product × 0.99` passes by 0.0011 (0.8587 against 0.8576) | Hand computation | Any small ρ change breaks the test spuriously | Assert exact values computed by hand |
| D8 (minor) | No team identity, so section 5's opposing-pair flag cannot be computed | — | — | Parse the two team codes from the game block with a known-code list, so two-letter NHL codes (LA, SJ, TB, NJ) work. Ambiguous → `null` |

The v1 classifier handles the Dec 28 pool's tickers correctly. Its non-player third blocks are all line blocks, such as `TB6`, `VT21`, `SJ3` and `71`. D1 and D2 are latent, not active on that pool.

The v2 prototype is `CLA-578_scripts/cla578_cluster_rule_v2.py`. It is a pure function with no I/O except stdin/stdout, and a `--selftest` that covers D1–D8. **It has not been executed.**

---

## 10. Sport-by-sport transfer (analog, data, expected effect, test plan)

| Sport | Analog of the rule | Data on disk now | Expected effect on leg hit probability | Status after this brief | Test plan |
|---|---|---|---|---|---|
| **NBA** | Clusters: each player; each game's lines (total, spread, team totals, 1H/1Q). WARN on opposing 3PT YES + REB YES | Strong: 3,426 placed test legs on 30 dates; 12,886 tracker legs to Dec 26; 17 GB-145 quotes; 344 box games | None from independence. Line cluster +ρ (helps the joint, out of sample). Same-player +ρ, but marginals optimistic. Rebounds NO 98c+ −7 pp | Cluster rule holds. Line lift validated (z 1.8). S578-3 and S578-5 are shadow | Forward tracker: rebounds NO 98c+ (≥150 legs, ≥15 dates). Opposing 3PT × REB YES pairs (≥400 pairs, ≥10 dates). Per-type same-game credit through the S549-2 collector |
| **NFL** | Clusters: each player (yards, receptions, TD); each game's lines | Moderate: 409 placed test legs on 12 dates; nflverse game file 1999–2026; CLA-543 rungs to Dec 25 | Same player +0.143 (half B); other player ≈ 0. Late-season floors weak (CLA-105) | Cluster rule holds where measurable | Weeks 17–18 and playoffs, forward: same-player pairs, line pairs; ≥30 same-game credit quotes |
| **NHL** | Lines and NO ceilings only (no `*PROT` series). Clusters: each player; each game's lines (total, puck line, team totals, 1P) | Moderate: 808 placed test legs on 21 dates; 2,172 tracker legs; 3,531 games of research rungs | Other player +0.039 in half B (shared scoring). Builder's top-ranked NO ceiling per game +8.4 pp (S578-1). NO Over 9.5 / 10.5 base rates 92.6% / 95.2% | Cluster rule holds. S578-1 and S578-4 are shadow | S578-1: ≥200 forward NHL NO-ceiling legs on ≥15 dates, with the builder's within-game rank logged for unplaced legs too (CLA-212 spec). S578-4: conditional tail model, then hit against mid at 98c+ |
| **NCAAB** | Lines only. Excluded from live tickets | 456 placed test legs; 11,919 tracker legs; 1,933 games of research rungs | Line cluster ρ 0.21, the most stable value. Near-certain margins overconfident in the model (−2.9 pp) | Research only | Calibration fix for NCAAB 97.5c+ margin and total NO in the research models. No ticket use |
| **NCAAF** | Lines (spread NO, team totals) | Thin: 47 placed legs, 29 line pairs; 231 games of research rungs | Unknown; signs unstable | Not shown | Bowls and playoffs, forward: line pairs. Treat ρ as 0 until there are ≥200 pairs |
| **MLB** | Clusters: starter (Ks, outs); each game's lines (total, run line, team totals, F5). The starter and the game total probably belong in one cluster | Research rungs 2023–2025 (5,348 games); CLA-548 total NO × favourite margin NO φ 0.158; no Kalshi legs (offseason) | Strong positive line-cluster dependence expected | Design only. The linter needs fix D2 before the 2027 season | On opening week: classify the live series with v2, log same-game quotes, and fit ρ for starter K × game total from the research extract before any MLB ticket |

---

## 11. Implementable output

### 11.1 Feature definitions (v2)

| Feature | Definition | Use |
|---|---|---|
| `line_series` | Exact set from `sport_registry` rows with `kind` in {game, spread, total, team_total} plus registry 1H/1Q/1P/F5 line series. `KXNFL1HTD` is a player series | Classifier |
| `unit_key` | If the series is not in `line_series` and the ticker has a third block → `("P", strip_jersey_or_position(block3))`; otherwise `("L", game)` | Cluster identity |
| `team` | The prefix of the player block that matches one of the two team codes parsed from the game block; `null` if ambiguous | Opposing-pair flag |
| `cluster` | `(sport, unit_key)` | At most 1 leg per cluster |
| `p_leg` | `mid`. For `*PROT` YES with mid < 0.96: `mid − 0.06` (CLA-296 haircut) | Probability |
| `rho_line` | NBA 0.16, NCAAB 0.21, NHL 0.11, NFL 0 (25 pairs only), NCAAF 0, MLB 0 until fit | Line-cluster lift only |
| `p_joint_est` | Product over clusters. For a line cluster: `min(min p, Π p + Σ_{i<j} ρ √(p_i q_i p_j q_j))`. For a player cluster: `Π p` | Audit; never raises stake |
| `prot_floor_ok` | `*PROT` YES with `mid ≥ 0.96` and `width ≤ 0.04` | Standing finding, checked on the mid |
| `pad_flag` | `PAD_REB_NO_98`: NBA rebounds NO with ask ≥ 0.975. `PAD_UNMEASURED`: ask ≥ 0.975 in NHL, NFL, NCAAF or MLB | WARN |
| `opp_3pt_reb_yes` | Two NBA YES legs, opposite teams, one `3PT`, one `REB` series (`*PROT` or not) | WARN (S578-5) |
| `tail_above_base` | NHL total NO with mid > the base rate for its line (9.5: 0.926; 10.5: 0.952) plus 0.02, and no conditional model p | WARN `TAIL_ABOVE_BASE_RATE` (S578-4) |
| `nhl_within_game_rank` | The builder's rank of the leg among NO ceilings of its game by stored edge, logged for every pool leg | S578-1 forward test input |

### 11.2 Pseudocode (shadow ticket hook)

```
legs = pre-game pool, core 6 sports, Protected Picks on
if context == live: drop NCAAB legs (BLOCK if present)
for leg: leg.cluster = (sport, unit_key(leg)); leg.p = p_leg(leg)
sort by leg.p descending (mid is the leg probability), tie-break keep_ratio
ticket, used = [], {}
for leg in legs:
    if yes_player_prop(leg) and not prot(leg): BLOCK                   # standing rule
    if yes_player_prop(leg) and not prot_floor_ok(leg): skip           # mid >= 0.96, width <= 4c
    if leg.cluster in used:
        if safer rung of this player is capped: try a different player # standing rule
        skip                                                           # one leg per cluster
    if pad_flag(leg) == PAD_REB_NO_98: warn (shadow veto candidate)
    if any(opp_3pt_reb_yes(leg, x) for x in ticket): warn
    ticket.append(leg); used.add(leg.cluster)
    requote; log credit_same / credit_new with pair type (S549-2)
stop at the posted target, or when sum(1 - p) >= 1.0 (CLA-299)
emit cla578.cluster_rule.v2 row
```

### 11.3 Shadow output schema `cla578.cluster_rule.v2`

The v1 fields are kept (`ticket_id`, `label`, `slate_date`, `built_at_utc`, `n_legs`, `n_games`, `n_clusters`, `n_stacked_clusters`, `ask_product`, `posted_mult_at_ask`, `keep_ratio`, `exp_misses_at_mid`, `credit_log`, `verdict`, `live_effect`, and the post-mortem fields). Changes and additions:

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla578.cluster_rule.v2` |
| `context` | str | `live` or `research`. Controls whether NCAAB is a BLOCK |
| `p_joint_est` | float | Section 11.1: line lift only, haircut marginals |
| `p_joint_indep` | float | Product of `p_leg`, for comparison |
| `n_opp_3pt_reb_pairs` | int | S578-5 |
| `legs[]` | list | Per leg: `ticker`, `side`, `cluster`, `team`, `p_leg`, `mid`, `width`, `flags`, `nhl_within_game_rank` |
| `credit_log[]` | list | Adds `pair_type` ∈ {new_game, other_player_same_game, line_cluster, same_player} so that S549-2 can test whether makers charge a flat same-game discount |
| `flags` | list | v1 flags plus `PAD_REB_NO_98`, `PAD_UNMEASURED`, `OPP_3PT_REB_YES`, `TAIL_ABOVE_BASE_RATE`, `PROT_YES_WIDE_OR_MID_UNDER_96`, `UNKNOWN_SERIES`. `PAD_98C_PLUS` is removed |
| `miss_cluster_type` | str, post-settlement | For a lost ticket: `single`, `line_cluster`, `same_player`, `opp_pair`, `spread` (misses in different clusters) |

Verdict: BLOCK if Protected Picks are off, a YES prop is not `*PROT`, a sport is out of scope, or NCAAB is on a live ticket. WARN if any other flag fires. Otherwise OK. `live_effect` is always `none (shadow)`.

### 11.4 Promotion criteria (unchanged in kind, sharpened per item)

Nothing goes live without Blaine's yes. An item can be proposed for review only if all of these hold:
1. Forward data only, from a window that starts after Blaine releases it. The Dec 27+ holdout stays sealed until then.
2. It passes per sport, not pooled.
3. Forward t ≥ 3.0 on the item's own metric, clustered by game date, **and** above the Bonferroni bar for the combined ledger of CLA-549 and CLA-578 (283 looks; z ≈ 3.7) for items first seen post hoc (S578-5).
4. Walk-forward Brier of mid plus the item beats the mid alone on the forward window.
5. It is counted in the multiple-testing ledger, and one untouched holdout slate block stays unopened.
6. Paper test on single contracts first.

Item metrics:

| Item | Metric | Pass bar |
|---|---|---|
| S578-1 | Hit − mid of the builder's rank-1 NHL NO ceiling per game against ranks 2+ in the same game | t ≥ 3, ≥ 200 legs, ≥ 15 dates |
| S549-2 | `credit` by `pair_type` | ≥ 30 adds per sport per type; flat-discount hypothesis rejected at t ≥ 3 |
| S578-3 | Hit − mid of NBA rebounds NO at 98c+ | ≤ −1.5 pp at t ≥ 3 → veto proposal |
| S578-4 | Hit − mid of NHL total NO quoted ≥ 98c, with and without the conditional model | Conditional p ≥ mid holds at t ≥ 3 before any booster use |
| S578-5 | Joint hit − independence product for opposing 3PT × REB YES pairs | t ≥ 3.7 forward, ≥ 400 pairs, ≥ 10 dates |
| S578-6 | Line-cluster ρ lift: joint-hit Brier gain | Gain > 0 at t ≥ 3 per sport (NBA forward first) |

---

## 12. Shadow register after this brief

| Id | Item | Status | Evidence |
|---|---|---|---|
| **S578-1** (merges S549-1, S547-1, CLA-212 depth) | NHL builder's rank-1 NO ceiling per game | Shadow | 57 of 58 solo; within game +8.4 (5.1); within date × band +8.4 (3.2) |
| S549-2 | Same-game credit by sport and pair type | Shadow, needs collector | NBA 0.905 (n 12) only |
| **S578-3** (narrows S549-3) | NBA rebounds NO 98c+ veto candidate | Shadow | 62 of 69 against a 96.9c mid, z −1.9, stable by half |
| **S578-4** (replaces S549-4) | NHL tail-total NO above base rate | Shadow, needs conditional model | Base rates 92.6% (9.5) and 95.2% (10.5) on 3,531 games |
| **S578-5** (new) | NBA opposing 3PT YES × REB YES anti-correlation | Shadow WARN | ρ −0.139 (0.025); half B joint 0.770 against 0.804; no box mechanism |
| **S578-6** (new) | Line-cluster ρ lift in `p_joint_est` | Shadow, audit only | NBA Brier +173 (95), NCAAB +34 (46); same-player lift rejected |

---

## 13. EE² notes, Dabble, and auditing

- **Horizontal.** The line-cluster unit carries over to 1H, 1Q, 1P and F5 lines of the same game (the same script drives them). v2 puts all period lines of one game in one cluster. There is no period-level data in these extracts, so this is untested.
- **Vertical.** The largest lever found here is marginal calibration, not dependence: half-B independence products were 2–6 pp above realized joint hits in NBA, NFL and NHL. Pre-bet audits should log `p_joint_indep` on haircut mids beside the posted multiplier.
- **Mirror.** Anti-correlated pairs (S578-5) are a hedge inside a parlay: they lower P(all hit) and also lower P(two misses). That is bad for an all-or-nothing Kalshi ticket and neutral-to-good for a Protected Picks "one miss allowed" structure. CLA-465 found that protection did not pay out on 26 tickets, so it is not worth pursuing.
- **Second-order.** If makers charge a flat same-game discount (S549-2), different-player adds are overcharged (ρ ≈ 0) and line stacks undercharged (ρ ≈ 0.14–0.21). The per-`pair_type` credit log is the test.
- **Dabble 16-leg slips.** No new graded slips exist before Dec 27. CLA-549 T7 stands: same-team pairs 0.106 (SE 0.078) on 66 slips. v2 applies to Dabble as an audit only: spread players across games and teams, and avoid opposing 3PT/REB overs if S578-5 holds forward. Slips stay exactly 16 legs, and Blaine places them himself.
- **Post-mortem.** Record `miss_cluster_type` for every lost ticket. A rising share of `line_cluster` or `opp_pair` misses is the early signal that ρ or the builder's selection has shifted.

---

## 14. Limits

- **Half-B SEs rest on 4–8 dates per sport.** Treat every half-B z as approximate.
- **The `p2` marginals carry the December `*PROT` shortfall**, which confounds the double-miss counts in section 4. The Brier comparison isolates the ρ term, but both arms share the same marginals.
- **S578-5 was found by a post hoc split** (side, then stat), and the box score does not support it.
- **Team split** uses three-letter prefixes. That is exact for NBA and approximate for NHL.
- **No market data at 98c+ exists** for NBA, NHL, NFL or MLB tail totals. S578-4 is a base-rate argument, not a test.
- **MLB** has no Kalshi legs (offseason). Its column is a design.
- **The v2 linter is unexecuted.** Run `python3 cla578_cluster_rule_v2.py --selftest` first.
- **Sibling briefs that landed during this run:** CLA-582 also attributes the same-player stack deficit to `*PROT` under 96c, which agrees with section 4. CLA-576 reports that the NHL NO Over 9.5 hit rate drifted to 0.911 in its sample. Its sample is not the CLA-543 rung table, so the 92.6% base rate in section 8 is the long-run figure and the recent one may be lower. Use the lower figure for the S578-4 flag until the two are reconciled.
- **Multiple testing:** this brief made 187 looks (ledger in `CLA-578_scripts/multiple_testing_ledger.jsonl`); with CLA-549, the total is 283.

---

## Appendix: programs

The exact single-line `jq` bodies are saved in `CLA-578_scripts/README.md`, with inputs, outputs and golden values. The main ones:
- `t2_halves`: the CLA-549 T2 program with `h` = half by sport median date, grouped by `[sp, h]`.
- `t2b_team_side`: explicit enumeration of within-game player pairs, typed by team prefix and side pair, with date-clustered SE.
- `t9` / `t9b`: within-game pair enumeration on half B, using ρ from half A; double-miss counts and joint-hit Brier.
- NHL S549-1 decomposition: halves, bands, rungs, within date × band and within date × game slopes (demeaned within cell, date-clustered sandwich SE).
- Tracker 98c+ table on `panel_trk26.jsonl`; CLA-543 top-band table; NHL `TA` by k; v1 classifier replay against `u`; Dec 28 pool quote checks.
