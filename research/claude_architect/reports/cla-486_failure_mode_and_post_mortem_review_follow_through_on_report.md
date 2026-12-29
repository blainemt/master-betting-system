# CLA-486: Follow-through on CLA-450 ("What can go into a Kalshi combo right now"): failure modes and post-mortem

**Worker:** Claude Architect, Worker 7. **Written:** Sunday, December 27, 2026, 23:28 to about 23:45 PT.
**Status:** research, spec and shadow only. I placed no bet, RFQ or order, changed no live code, restarted no daemon, and made no commit or push. I opened no SQLite database (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `-wal`/`-shm`). I read no result for a game on or after December 27. The Dec 28 shadow file holds quotes only.
**Scope:** the core six sports. Placed tickets contain NBA, NHL, NFL, NCAAF and NCAAB legs. There are no MLB legs in December. No soccer, tennis or UFC rows are used.
**Reference input:** `research/claude_architect/reports/cla-450_failure_mode_and_post_mortem_review_1_what_can_go_into_a_kal.md` and its `CLA-450_scripts/` extracts.
**Scripts and outputs:** `research/claude_architect/reports/CLA-486_scripts/`. Every number comes from the single-line `jq` programs in that folder's `README.md`. The runner refused `python3`, so no Python was executed. A fork sub-agent desk-checked CLA-450's unexecuted Python port (`port_desk_check.md`, section 8).

---

## 0. Bottom line

1. **CLA-450's main result reproduces, but its 96¢ cutoff was picked in-sample.** I re-ran its gate: drop `*PROT` YES floors under 96¢ and you rescue 23 lost tickets, against 5.85 expected from a random drop of the same size. P&L goes from −$512.13 to −$359.11. The catch is that 96¢ is simply the lowest cent above which no placed protected floor ever missed.
   - I re-chose the threshold walk-forward, using only earlier slates: the lowest cent at which pooled prior YES floors hit at least their ask, with 10+ legs. That rule picks **95¢** for Dec 22–26. On Dec 21 it picks 91¢, from the standard-YES history, and misfires.
   - The walk-forward gate still beats chance: 13 rescued vs 4.52 random (2.9×), P&L −$512 → −$411.
   - The real finding is about **2.9×**, not 3.9×.
2. **The gate bucket is consistently short of its ask, but not yet at the promotion bar.** Dec 22–26, protected floors under 95¢: 389 unique legs in 32 games hit 82.3% against an 88.0% ask. That is −5.7 pp with a game-clustered z of −2.59. Floors at 95¢ and up hit 97.9% against 97.3% (97 legs).
   - A walk-forward Brier offset improves Brier from 0.15529 to 0.15280 on 591 legs (−0.00248, date SE 0.00132, t ≈ −1.9).
   - Forward t ≤ −3 needs about 520 more unique legs.
3. **"Zero winners hurt" is uninformative.** No ticket that carried a protected leg ever won: 0 of 104. All 4 December winners were placed Dec 15–16, before protected markets were in use. Three of them were made only of player NO ceilings. The passed-winner cost of G1 therefore has to be judged leg by leg. The gate removes about 320 hitting legs from Dec 22–26, and replacement supply is thin: tonight's Dec 28 pool has 8 protected floors at 95¢+ (2 games) and 5 at 96¢+ (1 game).
4. **The live placer enforces the class bans but not the evidence-backed gate.** `research/live_snipe/fast_parlay_placer.py:342-382` (`standing_rule_problems`) already hard-blocks:
   - NCAAB;
   - YES player props that are not `*PROT`;
   - **every player NO**;
   - asks outside 0.80–0.99;
   - spreads over 8¢.

   It has **no** protected-floor price gate (G1) and no alt-spread-NO gate (G2).
   - The 277 placed tickets still carried 1,285 unprotected YES ticket-legs, including 138 on Dec 26 across 17 wave tags. A `blaine_manual_*` tag carried them on both Dec 25 and Dec 26. So those waves did not go through that function.
   - The fix is one mandatory pre-bet choke point (F2), not new research.
5. **The player-NO block in live code is the one rule here that the data argues against.** It follows Blaine's standing order, and nothing here changes it. But the class is calibrated: CLA-450 measured 88.5% hit against an 88.1% ask on 2,360 unique legs, and replacing those legs with other eligible legs at the same price lowered expected wins by 0.40. It also built 3 of the 4 December winners. Under live rules plus the gates, only 1 of the 4 winners keeps two or more legs. **This is a question for Blaine**, not a change.
6. **Leg reuse is a variance problem, not a hit-rate fix.**
   - Capping a leg at 3 tickets per wave rescues 18 tickets against 15.2 random (1.18×). A cap of 2 gives 28 against 20.8 (1.35×). Both caps hurt one winner.
   - Heavily reused legs (8+ tickets) ran −7.4 pp against the ask (121 unique legs). Even after removing protected floors under 96¢, NCAAB and unprotected YES, they ran −5.9 pp (55 legs, z −1.34).
   - So reuse was not a confidence signal: legs that were reused more did not hit more. Keep the exposure cap (switch player, never a tighter rung) as wave-variance control.
7. **The fixes raise hit rate only by shrinking tickets.**
   - Research rule set (hard rules, walk-forward G1, G2, missing-ask block; NO ceilings allowed): 8 of 277 tickets were compliant as placed, and none won. After dropping flagged legs, 210 tickets keep two or more legs and 32 would have hit every leg (38.3 expected at the ask). 30 of those 32 are under 10x, and none of the 38 at 50x or more survives (0.28 expected).
   - Live rules plus gates (NO ceilings blocked): 53 of 98 tickets hit every leg (49.8 expected), with **0 at 10x or more**.
   - Fills make it worse. Across 62 combo fills (Dec 23–27 placements), filled ÷ posted averaged 0.98 under 10x, 0.69 at 10–50x, 0.72 at 50–250x and **0.44 at 250x+**. The slope is −0.342 per log-unit of posted multiple (HC0 SE 0.062).
   - Blaine's 50x–1000x ladder cannot be reached with legs that pass today's rules. That is a supply and κ (kappa) problem, not an accuracy problem.
8. **Tail-total NO boosters behave as independent of the other legs in their game, outside NCAAB.**
   - Core-five tail-total NO ticket-legs: 218 in 70 games (125 unique), 93.6% against an 87.0% ask, game-clustered z 2.54.
   - When all of the ticket's other same-game legs hit, the booster hit 94.1% (85 blocks). When at least one of them missed, it hit 94.6%.
   - A first pass that included NCAAB suggested the booster fails exactly when the ticket is still alive (83.5% when partners all hit). That came from NCAAB and is withdrawn.
   - This supports the standing order's "vetted independent extreme tail-total booster" as a core-five rule. There is still no core-sport universe file to rule out the result being a placement-selection effect (section 5.3).
9. **Port defects (fork desk-check of `cla450_combo_elig_lint.py`).**
   - Missing-ask tickets come out "pass" instead of "block": 17 tickets. The verdict split is 212/40/25 instead of 229/40/8.
   - The pool lint and the ticket lint disagree on player NO ceilings (28 tickets would flip).
   - G2 is missing from the ticket lint.
   - 681 ticket-legs have a same-game-extra flag (E7) decided only by ledger order, because the top asks in their game block are tied. That affects CLA-450's E7 numbers, not its E6 numbers.

---

## 1. Data and method

| Source | Rows | Use |
|---|---:|---|
| `CLA-450_scripts/legs450.jsonl` | 10,953 ticket-legs, 277 tickets, slates Dec 3–26 | ask `a` at placement (null on 1,472), result `y`, class `cls`, family, game, flags E1–E9 |
| `CLA-441_scripts/tk441.jsonl` | 277 tickets | `contracts` (payout if won), `won` |
| `CLA-486_scripts/tickets486.jsonl` (built here) | 277 tickets | one row per ticket with its legs; checks: 4 winners, $661.14 staked, `won == (misses == 0)` on all 277 |
| `CLA-450_scripts/fills_in.jsonl` | 62 combo fills | posted and filled multiples (placement data from Dec 23–27; no game results) |
| `CLA-452_scripts/res_offered_cells.jsonl` | offered-universe cells | passed-side reference for totals (NCAAB only) |
| `CLA-452_scripts/res_dabble_sport.json` | 902 Dabble slip legs | Dabble reference only |
| `data/prewarm_pool/placer_compat_pool.json` | 83 legs, file time 23:26:50 PT | Dec 28 shadow lint, quotes only |
| `research/live_snipe/fast_parlay_placer.py` | read only | live rule coverage (lines 224–238, 342–382, 1063–1065) |

Conventions, as in CLA-450:
- A **unique leg** is ticker + side (plus slate, where noted). A **ticket-leg** is one copy of a leg on one ticket.
- **Rescue:** a lost ticket is rescued if every miss is among the dropped legs and at least two legs remain.
- **Random-drop null** for a lost ticket with n legs, m misses and k dropped legs: Π_{i<m} (k−i)/(n−i) if k ≥ m and n−k ≥ 2, else 0. This is C(n−m, k−m)/C(n, k).
- **Counterfactual P&L:** a rescued ticket pays `contracts × Π(ask of dropped legs)`. A ticket left with fewer than two legs is void ($0). Every other ticket loses its stake.
- `zg` is game-clustered, z is date-clustered.
- **Walk-forward:** a threshold or offset used on slate D comes only from slates before D.

---

## 2. Protected-floor gate (G1): walk-forward threshold and two-sided cost

### 2.1 The threshold sweep (in-sample, `q1_g1_threshold_sweep.jsonl`)

Protected YES floors priced below t are dropped; unpriced protected legs are kept unless marked.

| t | Ticket-legs dropped | Misses dropped / expected at ask | Rescued | Random null | Ratio | Winners hurt |
|---|---:|---|---:|---:|---:|---:|
| 0.90 | 839 | 178 / 127.8 | 6 | 2.18 | 2.75 | 0 |
| 0.92 | 1,166 | 223 / 158.8 | 13 | 3.90 | 3.33 | 0 |
| 0.94 | 1,602 | 293 / 191.9 | 14 | 4.66 | 3.00 | 0 |
| 0.95 | 1,771 | 313 / 202.0 | 14 | 5.68 | 2.46 | 0 |
| **0.96** | 1,877 | 337 / 207.3 | **23** | 5.85 | **3.93** | 0 |
| 0.97 | 1,952 | 337 / 210.3 | 23 | 6.63 | 3.47 | 0 |
| 0.98 | 2,006 | 337 / 211.9 | 23 | 7.08 | 3.25 | 0 |
| 0.96, unpriced protected also dropped | 2,307 | 417 / 271.8 | 26 | 7.08 | 3.67 | 0 |

The jump from 14 to 23 rescues happens in the one-cent step from 95¢ to 96¢: 106 ticket-legs with 20 misses. Above 96¢ the dropped-miss count stops growing (337), because no placed protected floor at 96¢ or more ever missed. The cutoff was picked where the misses end, which is a look-ahead choice.

### 2.2 Walk-forward threshold choice

**Rule** (run as written, nothing tuned afterwards): before slate D, pool every earlier priced unique YES player floor (protected and standard, ticker + side). For c = 90, 91, …, 97, take the legs with ask ≥ c¢. The threshold `t_D` is the first c where there are 10 or more such legs and mean(hit) − mean(ask) ≥ 0.

| Slate | Prior YES floors (protected) | t_D | Prior gap at ≥94¢ / ≥95¢ / ≥96¢ (pp) |
|---|---:|---:|---|
| Dec 21 | 459 (0) | 0.91 | −6.2 / +5.0 (4 legs) / none |
| Dec 22 | 763 (292) | 0.95 | −4.0 / +4.6 / +4.0 |
| Dec 23 | 785 (310) | 0.95 | −3.3 / +4.5 / +4.0 |
| Dec 24 | 1,042 (484) | 0.95 | −0.9 / +3.3 / +2.8 |
| Dec 25 | 1,044 (486) | 0.95 | −0.9 / +3.3 / +2.8 |
| Dec 26 | 1,183 (566) | 0.95 | −1.5 / +2.1 / +2.9 |

A protected-only prior gives 95/95/94/94/95 for Dec 22–26 and nothing on Dec 21. **The forward evidence supports 95¢. It does not support 96¢.**

### 2.3 Walk-forward ticket counterfactual (`q2_walkforward_threshold_cf.jsonl`)

| Policy | Ticket-legs dropped | Misses / expected | Rescued | Null | Ratio | P&L | Gross on rescues |
|---|---:|---|---:|---:|---:|---|---:|
| `wf_prot`: protected floors below t_D | 1,489 | 262 / 181.0 | **13** | 4.52 | **2.88** | −$512.13 → **−$411.35** | $97.89 |
| `wf_yes`: protected **and** standard YES floors below t_D | 2,429 | 445 / 316.9 | 17 | 6.98 | 2.44 | −$512.13 → −$366.80 | $141.44 |
| fixed 0.95 | 1,771 | 313 / 202.0 | 14 | 5.68 | 2.46 | → −$408.61 | $100.64 |
| fixed 0.96 (CLA-450) | 1,877 | 337 / 207.3 | 23 | 5.85 | 3.93 | → −$359.11 | $143.88 |

The walk-forward gate keeps about 57% of CLA-450's rescues (13 of 23) and about 66% of its P&L gain ($101 of $153). That is still about 2.9× the random rescue rate, so the gate is real. It is smaller than reported.

### 2.4 Leg-level calibration and Brier, walk-forward (`q7_g1_walkforward_brier.json`, `q9_g1_family_cells.json`)

For each slate, the gate bucket is protected floors priced below t_D. Prediction B is ask + offset, where the offset is the mean of (y − ask) over earlier YES floors below t_D, shrunk with 50 pseudo-legs and capped at 0.995.

| Slate | t_D | Offset (pp) | Gate legs | Hit | Ask | Kept legs (≥ t_D) | Kept hit | Kept ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 21 | 0.91 | −1.6 | 202 | 77.2% | 83.7% | 90 | **84.4%** | 93.1% |
| Dec 22 | 0.95 | −3.4 | 17 | 88.2% | 86.0% | 1 | 100% | 95.0% |
| Dec 23 | 0.95 | −3.4 | 140 | 81.4% | 89.1% | 34 | 100% | 97.6% |
| Dec 24 | 0.95 | −4.2 | 2 | 50.0% | 81.5% | 0 | | |
| Dec 25 | 0.95 | −4.3 | 69 | 81.2% | 86.8% | 11 | 100% | 96.0% |
| Dec 26 | 0.95 | −4.4 | 161 | 83.2% | 87.8% | 51 | 96.1% | 97.5% |
| **Total** | | | **591** | | | 187 | | |

- **Brier on the gate bucket:** 0.15529 at the ask and 0.15280 with the walk-forward offset. The difference is −0.00248 per leg (date-clustered SE 0.00132, t −1.9).
- **Dec 22–26 only, game-clustered:**

| Bucket | Unique legs | Games | Hit | Ask | Gap | zg | Brier at ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| Protected under 95¢ | 389 | 32 | 82.3% | 88.0% | −5.7 | **−2.59** | 0.1467 |
| Protected 95¢ and up | 97 | 28 | 97.9% | 97.3% | +0.6 | +0.45 | 0.0194 |
| 95¢ band only (95–96¢) | 10 | 8 | 80.0% | 95.0% | −15.0 | −1.11 | 0.1825 |

The Dec 21 row shows the walk-forward rule's weakness: with no protected history, it borrowed a 91¢ cut from standard YES floors, and the kept bucket then missed by 8.7 pp. A rule fixed before any protected data existed would have needed a floor price. That is why F1 (section 7) adds a hard minimum of 95¢ and counts the change as a new tested version.

**By family (protected under 95¢, Dec 22–26, cells with 10+ legs):**

| Family | Legs | Games | Hit | Ask | Gap | zg |
|---|---:|---:|---:|---:|---:|---:|
| NBA PTS | 79 | 23 | 78.5% | 87.6% | −9.1 | −1.71 |
| NBA AST | 54 | 21 | 81.5% | 87.6% | −6.1 | −1.22 |
| NBA 3PT | 58 | 23 | 84.5% | 88.5% | −4.0 | −0.84 |
| NBA REB | 120 | 26 | 86.7% | 89.7% | −3.0 | −1.03 |
| NBA PRA | 23 | 8 | 87.0% | 85.2% | +1.8 | +0.18 |
| NFL RECYDS | 23 | 6 | 65.2% | 84.4% | −19.2 | −1.46 |
| NFL PASSYDS | 11 | 5 | 72.7% | 88.2% | −15.5 | −1.27 |
| NFL REC | 14 | 5 | 85.7% | 87.4% | −1.7 | −0.36 |

Seven of the eight cells are negative. None is significant alone, so there is no family-specific gate: the shortfall applies across the protected-floor class. NBA points and NFL yardage floors are worst, which fits CLA-321's "floor is a script leg" finding.

### 2.5 The passed-winner side

- At ticket level, G1 cannot hurt a winner in this sample, because **no ticket with a protected leg won** (0 of 104 tickets, Dec 20–26; 11 of them lost by two or fewer legs). The CLA-450 "0 winners hurt" line holds for every threshold, for that reason alone.
- At leg level, the gate removes 389 Dec 22–26 legs, of which about 320 hit. Those legs carried about 0.128 log-units of multiple each (−ln 0.88). Replacing them needs protected 95¢+ floors or other eligible legs. On tonight's pool there are 8 protected floors at 95¢+ in 2 games, and 5 at 96¢+ in 1 game (section 6). CLA-450's walk-forward substitution test found that a same-band eligible replacement adds only +0.20 expected wins. Most of the gain comes from removing a bad leg, not from finding a better one.

---

## 3. Ticket-level cascade: what the fixes do to multiples (`q5_compliance_cascade.json`, `q5b_cascade_live_rules_plus_gates.json`, `q8_fill_size_all62.json`)

### 3.1 Research rule set (NO ceilings allowed)

Rules: NCAAB, unprotected YES props, ask missing, ask under 80¢, protected floor under t_D, and alt-spread NO under 90¢.

- 8 of 277 tickets were compliant as placed. None won.
- After dropping flagged legs, 210 tickets keep at least two legs, and 32 hit every remaining leg. The product of asks predicts 38.3, so the kept legs still ran about 16% short at ticket level.

| Remaining naive multiple (Π 1/ask) | Tickets | Hit every leg | Expected at ask |
|---|---:|---:|---:|
| under 2x | 27 | 11 | 16.97 |
| 2–10x | 71 | 19 | 17.08 |
| 10–50x | 74 | 2 | 3.94 |
| 50–100x | 13 | 0 | 0.18 |
| 100–250x | 12 | 0 | 0.08 |
| 250x+ | 13 | 0 | 0.02 |

12 of the 32 clean results are pre-protected-era tickets (before Dec 20).

### 3.2 Live placer rules plus the gates (NO ceilings blocked, as in `fast_parlay_placer.py`)

- 98 tickets keep at least two legs, and 53 hit every remaining leg (49.8 expected, so on the ask).
- **None of the 53 is at 10x or more.** Only 1 ticket keeps a remaining multiple of 50x or more.
- Of the 4 real winners, only 1 keeps two or more legs.

### 3.3 Realized multiple per posted multiple (62 combo fills)

| Posted multiple | Fills | Mean filled ÷ posted |
|---|---:|---:|
| under 10x | 6 | 0.978 |
| 10–50x | 5 | 0.690 |
| 50–250x | 23 | 0.717 |
| 250x+ | 28 | 0.438 |

OLS of ln(filled/posted) on ln(posted): slope **−0.342** (HC0 SE 0.062), intercept 1.105. The fitted ratio is about 0.63 at 100x, 0.46 at 250x, 0.36 at 500x and 0.29 at 1,000x. The intercept is not meaningful under 25x, where fills are close to 1.0. This is steeper than CLA-450's −0.169 on 33 joined tickets because it adds the Dec 27 placements and the unjoined 250x+ fills. Fill ratios are placement data, not game results, so the Dec 27 holdout is not breached.

### 3.4 What this means

The fixes raise ticket hit rate by making tickets short. With today's rules, a 50x–1000x rung has to be built from player legs whose class κ is about 1 (NO ceilings, blocked live) or above 1 (protected floors under 95¢). The rungs then lose a further 30–60% of their multiple at fill. The only class with κ well below 1 is core-five tail-total NO (CLA-450 κ 0.26–0.50), and it made up 2.7% of placed ticket-legs.

This is the open design question for Blaine: either accept 10–25x tickets built from compliant legs, or allow a class the current order blocks. It is not a selection bug that research can fix.

---

## 4. Leg reuse (`q3_reuse_cap_cf.jsonl`, `q4_reuse_vs_accuracy.jsonl`)

### 4.1 Cap counterfactual

Within each slate, tickets are taken in wave-tag order. A leg may appear on at most `cap` tickets, and later copies are dropped.

| Cap per slate | Tickets touched | Ticket-legs dropped | of which protected under 96¢ | Misses / expected | Rescued | Null | Ratio | Winners hurt |
|---|---:|---:|---:|---|---:|---:|---:|---:|
| 2 | 178 | 3,166 | 776 | 511 / 375.8 | 28 | 20.80 | 1.35 | 1 |
| 3 | 139 | 1,940 | 487 | 327 / 232.4 | 18 | 15.20 | 1.18 | 1 |
| 4 | 105 | 1,278 | 306 | 222 / 155.9 | 15 | 11.68 | 1.28 | 1 |

### 4.2 Does reuse signal quality? (unique leg × slate)

| Copies on the slate | All legs: n / hit / ask / gap / z | Without E6, NCAAB, unprotected YES: n / gap / z | E6 only: n / gap |
|---|---|---|---|
| 1 | 2,831 / 86.5 / 87.1 / −0.6 / −0.89 | 1,713 / +1.0 / +1.17 | 261 / −5.0 |
| 2–3 | 1,328 / 85.6 / 87.4 / −1.8 / −1.41 | 847 / +0.4 / +0.31 | 244 / −9.0 |
| 4–7 | 471 / 86.4 / 88.9 / −2.5 / −1.49 | 255 / −1.0 / −0.46 | 141 / −5.3 |
| 8+ | 121 / 81.0 / 88.4 / **−7.4** / −1.84 | 55 / **−5.9** / −1.34 | 38 / −6.7 |

The gradient runs the wrong way for a confidence signal: legs that were reused more hit less often relative to their ask. This matches CLA-452 (−0.1 → −4.5 pp). A cap barely beats random rescue, because its job is to stop one miss from killing a whole wave, not to pick better legs. The CLA-450 example still applies: one 90¢ protected rebounds floor killed four one-miss tickets on Dec 25. Keep R5 as variance control at 3 copies per wave. When the cap binds, switch player, never move to a tighter rung.

---

## 5. Boosters and game-line classes

### 5.1 Tail-total NO by sport and half (unique legs, ask ≥ 80¢, NCAAB excluded, `q11_team_class_halves.json`)

| Cell | Legs | Games | Hit | Ask | Gap | zg |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 85 | 37 | 92.9% | 86.5% | +6.4 | 1.86 |
| NHL | 34 | 26 | 97.1% | 89.3% | +7.8 | 2.10 |
| NFL | 7 | 3 | 100% | 87.1% | +12.9 | |
| ≤ Dec 15 | 29 | 17 | 96.6% | 90.8% | +5.8 | 1.14 |
| Dec 16–26 | 98 | 50 | 93.9% | 86.3% | +7.6 | **2.56** |

By slate (legs, hits): Dec 8 15/14, Dec 11 14/14, Dec 16 5/5, Dec 17 1/1, Dec 18 7/5, Dec 21 28/27, Dec 23 31/28, Dec 25 13/13, Dec 26 13/13. The hit rate was at or above the ask on every slate with 10 or more legs.

### 5.2 Independence from the other legs in the same game (`q12_booster_conditional.json`)

The test asks whether a booster still hits in the worlds where the rest of its game block on the ticket survives. That is the condition under which an all-or-nothing ticket can still cash.

| Core-five tail-total NO, ticket-game blocks | Blocks | Games | Unique boosters | Hit | Ask | Gap | zg |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 218 | 70 | 125 | 93.6% | 87.0% | +6.5 | 2.54 |
| Alone in its game on the ticket | 21 | 17 | 17 | 85.7% | 82.9% | +2.9 | 0.35 |
| With other same-game legs | 197 | 59 | 110 | 94.4% | 87.5% | +6.9 | 2.64 |
| — other same-game legs all hit | 85 | 44 | 55 | **94.1%** | 88.1% | +6.0 | 1.67 |
| — with a YES floor, total, spread or ML partner, all hit | 52 | 31 | 36 | 96.2% | 88.2% | +8.0 | 2.44 |
| — only NO partners, all hit | 33 | 16 | 21 | 90.9% | 88.1% | +2.8 | 0.39 |
| — at least one other same-game leg missed | 112 | 36 | 67 | **94.6%** | 87.0% | +7.7 | 2.23 |

94.1% against 94.6% means the booster's result does not depend on whether its partners hit. Over-type YES partners might have been expected to anti-correlate with a NO Over (a low-scoring game kills both), but the booster did best with them. CLA-451's 2.2× double-miss rate for same-game booster *pairs* is a separate effect, and it still argues for one booster per game.

**Withdrawn first pass:** with NCAAB included, the "partners all hit" cell fell to 83.5% (170 blocks) against an 88.5% ask. That pattern came entirely from NCAAB blocks, a class already banned live.

### 5.3 Is this selection, or is the market mispriced? The passed side

There is no core-sport tail-total universe among the readable extracts. CLA-298's as-of universe holds player props only, and CLA-452's offered panel holds NCAAB totals only. For NCAAB, offered total NO at 85¢+ hit 90.6% against a 90.3% mid (1,818 legs, z −0.84 against the ask). CLA-198 found the over-tail already priced in the universe.

So the placed tail-total NO edge is most likely a selection effect of the BP-88 vetting filter (goalies, xG, referees). That is good if the filter keeps working, but it means the edge belongs to the filter, not to the class. The forward test must grade **vetted** tail-total NO legs against their ask, and log the unvetted ones it rejects as the passed side (F4).

### 5.4 Alt-spread NO under 90¢ (G2)

| Cell | Legs | Games | Hit | Ask | Gap | zg |
|---|---:|---:|---:|---:|---:|---:|
| Dec 16–26 | 113 | 61 | 76.1% | 82.7% | −6.6 | −1.52 |
| ≤ Dec 15 | 6 | 3 | 100% | 87.3% | +12.7 | |
| NBA | 80 | 35 | 80.0% | 84.7% | −4.7 | −0.94 |
| NHL | 31 | 22 | 71.0% | 79.0% | −8.1 | −1.01 |
| NFL | 8 | 7 | 75.0% | 80.4% | −5.4 | |

The direction is consistent across sports but the result is weak: G2 stays shadow-only. CLA-450 showed that alt-spread NO at 90¢+ is on the ask.

---

## 6. Enforcement gaps and the live placer

### 6.1 What `fast_parlay_placer.py` enforces (read at 23:3x PT; no commits to it since 20:00)

| Rule | Live in `standing_rule_problems` | Line |
|---|---|---|
| NCAAB / non-core excluded | yes | 352–354 |
| YES player prop must be `*PROT` with "designated as protected" | yes | 364–367 |
| Player NO of any kind | **blocked** ("fragile NO ceiling") | 368–370 |
| Game-total NO must clear the BP-88 extreme-tail floor and vetting | yes | 371–374, 224–238 |
| Ask within [0.80, 0.99] | yes (defaults) | 378, 1063–1064 |
| Bid-ask spread ≤ 8¢ | yes (default) | 380, 1065 |
| Protected floor ≥ 95/96¢ (G1) | **no** | |
| Alt-spread NO ≥ 90¢ (G2) | **no** | |
| Exposure cap per leg across a wave (R5) | not in this function | |
| Missing pre-bet snapshot blocks the ticket (A1) | not in this function | |

### 6.2 Unprotected YES props still placed, after protected markets existed (`legs450`, E2)

| Slate | Ticket-legs | Tickets | Wave tag prefixes |
|---|---:|---:|---|
| Dec 20 | 101 | 6 | D17_NFLTD, U17_*, U_* (5) |
| Dec 21 | 94 | 13 | D17_NFLTD, D21_ALL85, U_* (8) |
| Dec 22 | 12 | 5 | D22_TODAY, U_* |
| Dec 23 | 110 | 17 | D22_LOCK, D22_P80, D23N, D23_LIVE, U_* |
| Dec 25 | 129 | 12 | D22_LOCK, D25W3L, D25W3, D25W4, U_*, `blaine_manual_20261225_*` |
| Dec 26 | 138 | 19 | D26W2B_*, D26W2_*, D26W3_*, D26W4_*, D26_80_{50,100,500,1000}X, D26_85_50X, D26_COS089, `blaine_manual_20261226_*` |

Those waves cannot have passed through `standing_rule_problems`, which would have dropped every one of these legs. So several placement paths exist. The `U_*` tags and the manual tags are from other tools, and `D22_LOCK` ran again on Dec 25. The highest-value fix in this report is to send **every** live order through one shared pre-bet check (F2). That is an engineering task that needs Blaine's go-ahead. No new research is required.

---

## 7. Fixes: definitions, thresholds, pseudocode, schema, promotion

None of these changes live behaviour. **enforce** means an existing standing order becomes a hard check; **shadow** means log-only until Blaine signs off.

| ID | Type | Definition | Action |
|---|---|---|---|
| F1 / G1-wf | shadow | protected YES floor with `ask < max(0.95, t_D)`, where t_D comes from the walk-forward rule in 2.2 (pooled earlier YES floors, grid 90–97¢, n ≥ 10, mean(hit) ≥ mean(ask)) | demote; prefer a different player's floor at or above the threshold, or a core-five tail-total NO in another game |
| F1b / G1-96 | shadow (comparison arm) | protected floor at 95–96¢ | log only, so the 95 and 96 cutoffs can be compared forward |
| F2 | enforce | every live order, including manual and `U_*` paths, must pass `standing_rule_problems` plus A1 (a priced pre-bet snapshot exists for every leg) before submission | block |
| F3 / G2 | shadow | alt-spread NO with `ask < 0.90` | demote |
| F4 / B1 | shadow | core-five tail-total NO that passed `tail_total_boosters` vetting; one per game; NCAAB never | prefer as booster; log vetted **and** rejected candidates with quotes, so the passed side can be graded |
| F5 / R5 | shadow | the same ticker + side already on 3 tickets in this wave | demote; switch player, never a tighter rung |
| F6 | warn | `exp_fill = exp(1.105 − 0.342·ln posted)`, capped at 1.0; log `exp_realized_mult = posted × exp_fill` and `p_all_at_ask = Π ask` | log |
| F7 | lint fix | port defects in section 8 | fix before any use |

### 7.1 Pseudocode (Python-shaped; the jq versions ran)

```
def g1_threshold(prior_yes_floor_legs, grid=range(90, 98), min_n=10, floor=0.95):
    # prior legs: unique (ticker, side) YES player floors, protected or standard,
    # graded on slates strictly before D; ask = mean ask over copies
    for c in grid:
        S = [l for l in prior_yes_floor_legs if l.ask * 100 >= c - 1e-3]
        if len(S) >= min_n and mean(l.y for l in S) - mean(l.ask for l in S) >= 0:
            return max(floor, c / 100)
    return 0.96                                   # no evidence: stay strict

def lint_leg(leg, t_D, wave_copies):
    hard, soft = [], []
    if leg.sport == "ncaab": hard.append("H1_ncaab")
    if leg.ask is None:     hard.append("A1_no_ask")
    elif leg.ask < 0.80:    hard.append("H5_sub80")
    if leg.side == "yes" and is_player_prop(leg) and not leg.protected:
        hard.append("H2_unprot_yes")
    if leg.protected and leg.side == "yes" and leg.ask is not None:
        if leg.ask < t_D: soft.append("G1_prot_sub_wf")
        elif leg.ask < 0.96: soft.append("G1b_prot_95c_band")
    if leg.leg_type == "spread_no" and leg.ask is not None and leg.ask < 0.90:
        soft.append("G2_altspread_no_sub90")
    if wave_copies.get((leg.ticker, leg.side), 0) >= 3: soft.append("R5_reuse_cap")
    if leg.ask is not None and leg.ask >= 0.99: soft.append("W1_ask99")
    if leg.bid is not None and leg.ask is not None and leg.ask - leg.bid > 0.05:
        soft.append("W3_wide_gt5c")
    shadow = "block" if hard else ("shadow_demote" if any(s[:2] in ("G1", "G2", "R5") and s != "G1b_prot_95c_band" for s in soft) else "eligible")
    return hard, soft, shadow

def lint_ticket(legs, t_D, wave_copies):
    rows = [lint_leg(l, t_D, wave_copies) for l in legs]
    if any("A1_no_ask" in h for h, _, _ in rows): verdict = "block"          # audit gap first
    elif any(h for h, _, _ in rows):              verdict = "block"
    elif any(s == "shadow_demote" for _, _, s in rows): verdict = "shadow_demote"
    else:                                          verdict = "pass"
    posted = prod(1 / l.ask for l in legs)
    exp_fill = min(1.0, exp(1.105 - 0.342 * log(posted)))
    return verdict, posted, posted * exp_fill, prod(l.ask for l in legs)
```

### 7.2 Shadow schema `cla486.combo_elig_shadow.v2` (one row per pool leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla486.combo_elig_shadow.v2` |
| `pool_file_mtime_pt` | string | pool file timestamp, Pacific |
| `ticker`, `side`, `sport`, `leg_type`, `game` | string | leg identity |
| `protected` | bool | `*PROT` market |
| `ask`, `bid`, `width` | number | quote at lint time |
| `start_utc`, `sharp_p` | string, number | start time; book probability (logged only) |
| `game_legs_in_pool` | int | pool legs in the same game |
| `hard` | list | H1, A1, H5 (H2 is enforced upstream by the pool builder) |
| `soft` | list | G1_prot_sub95_wf, G1b_prot_95c_band, G2_altspread_no_sub90, W1_ask99, W3_wide_gt5c |
| `booster_rule` | string or null | `B1_prefer_core5_tail_no` for tail-total and team-total NO |
| `live_action` | `block` / `eligible` | today's rules |
| `shadow_action` | `block` / `shadow_demote` / `eligible` | with G1-wf and G2 |
| `graded`, `outcome` | bool, 0/1 or null | filled only by a later job allowed to read Dec 28 results |

A ticket row (`cla486.combo_elig_ticket.v2`) adds `t_D`, `verdict`, `posted_mult`, `exp_fill`, `exp_realized_mult`, `p_all_at_ask`, `n_games`, `max_legs_one_game`, `reuse_flags` and `missing_snapshot_legs`.

### 7.3 Tonight's registered shadow (`shadow_cla486_pool_20261228_2326.jsonl`, quotes only)

The pool was rewritten at 23:26:50 PT. It has 83 legs in 14 games, no NCAAB, and sports NBA 48, NHL 21, NFL 8, NCAAF 6. Against CLA-450's 22:38 file: 69 legs are common, 14 were added and 9 dropped. 13 common legs moved, 1 by 2¢ or more, and none crossed 96¢.

| Outcome | Legs |
|---|---:|
| Live-eligible | 83 |
| Shadow-eligible | 48 |
| Shadow-demoted | 35 (G1 protected under 95¢: 28; G2 alt-spread NO under 90¢: 7) |
| Protected floors 95–96¢ (G1b, logged only) | 3 |
| Protected floors at 95¢+ / 96¢+ | 8 in 2 games / 5 in 1 game |
| Wide quotes over 5¢ | 22 |
| Ask 99¢+ | 1 |

Shadow-eligible legs by type, with mean ask:

| Sport and type | Legs | Mean ask |
|---|---:|---:|
| NBA protected floor | 7 | 96.3¢ |
| NBA spread NO | 8 | 97.4¢ |
| NBA team-total NO | 4 | 97.0¢ |
| NBA team-total YES | 4 | 95.8¢ |
| NHL team-total NO | 7 | 95.1¢ |
| NHL team-total YES | 7 | 87.0¢ |
| NHL spread NO | 1 | 90.0¢ |
| NFL protected floor | 1 | 95.0¢ |
| NFL spread NO | 2 | 95.5¢ |
| NFL tail-total NO | 1 | 93.0¢ |
| NFL team-total YES | 1 | 98.0¢ |
| NCAAF spread NO / team-total NO / team-total YES | 2 / 1 / 2 | 96.5 / 96.0 / 97.5¢ |

### 7.4 Promotion criteria (all must hold; Blaine approves)

1. **G1-wf:** forward unique protected floors under the walk-forward threshold, from slates after Dec 26, must give a game-clustered t of (hit − ask) ≤ −3.0, with the gap negative on at least 70% of slates that have 10+ such legs.
   - At a −5.7 pp gap, per-leg SD about 0.38 and a design effect of about 1.28 (from zg −2.59 against a naive 2.93), this needs about **520 unique legs**.
   - Floors at or above the threshold must stay within 1.5 pp of their ask.
   - Kill G1-wf if the gap is above −2 pp at 400 legs.
   - G1b (the 95–96¢ band) is promoted only if its own forward gap is ≤ −5 pp on 60+ legs; otherwise the threshold stays at 95¢.
2. **G2:** forward alt-spread NO at 80–90¢ must reach t ≤ −3.0 on 150+ unique legs in 60+ games. Kill if the gap is above −2 pp at that size.
3. **B1:** vetted core-five tail-total NO must show forward t ≥ +3.0 on 150+ legs. The booster hit rate conditional on partners all hitting must stay within 3 pp of the unconditional rate. Rejected (unvetted) candidates must be graded as the passed side.
4. **F2** needs no statistical bar. It enforces orders Blaine has already given, but the code change still needs his explicit go-ahead.
5. **Multiple testing:** this brief ran about 45 looks (section 9). Count them in the ledger; the family-wise bar stays at t ≥ 3.0. One holdout stays untouched: odd-numbered slate days in January.
6. **Paper-test on single contracts first.** No change reaches a live parlay, Dabble slip or model code until Blaine has seen it and said yes.

---

## 8. Desk-check of CLA-450's Python port (fork, `CLA-486_scripts/port_desk_check.md`)

Python was refused, so the port was read, not run. Row counts come from jq on real data. I re-checked the first count myself: 45 tickets carry an unpriced leg, and 17 of those have no hard flag.

| # | Defect | Effect on real data |
|---|---|---|
| 1 | Ticket verdict ignores the missing-ask check (`cla450_combo_elig_lint.py:200-201`) although the report's pseudocode blocks those tickets first | 17 tickets "pass" instead of "block"; verdicts 212/40/25 instead of 229/40/8 |
| 2 | Pool lint hard-blocks player NO ceilings (H4); ticket lint does not, and the report's rule table has no H4 | 28 of 218 tickets with a NO ceiling would flip; the Dec 28 pool has none, so the shadow file is unaffected |
| 3 | No G2 in the ticket lint; prop detection matches the substring "floor" (a future game or team-total floor would be blocked); a missing ask blocks in jq (`null < 0.80` is true) but passes in the port | 0 rows today |
| 4 | Same-game rank ties: 455 ticket-game blocks have a tied top ask, so E7 depends on ledger order for 681 ticket-legs; 216 blocks have no ask at all | E7 is unreliable for 1,071 ticket-legs; CLA-450's E6 results are unaffected |
| 5 | E3 ("YES with no protected series") is 30 NHL legs plus 3 NFL passing-completion legs, not all NHL | no verdict change (E2/E3 both block) |
| 6 | W3 is strict "over 5¢", so 14 of 78 legs at exactly 5¢ are not flagged; R5 is not applied in either pool lint | warning only |
| 7 | `placer_compat_pool.json` was rewritten (78 → 83 legs). The frozen CLA-450 shadow file still reproduces its golden values | re-runs must use the frozen file |

---

## 9. Dabble 16-leg note

Dabble has no `*PROT` and no RFQ haircut, so G1, F2 and R5 do not carry over directly. The panel has no Dabble legs. As a reference: CLA-452's 902 graded Dabble slip legs hit 66.9% against a logged 67.1%. CLA-466 found that Dabble 16-leg failure happens at the leg level, with a per-leg floor near 0.92.

What carries over from this review:
- Rank by mid.
- NO ceilings at 90–96¢ are calibrated (the deepest 90%+ supply).
- Tail-total NO is the most efficient class.
- One leg per player.

At 95.6% per leg, a 16-leg slip clears about 49% of the time. Per-leg accuracy, not eligibility, is still the Dabble constraint.

---

## 10. Maya's red-team notes

1. **The 96¢ cliff is a stopping-rule artifact.** It sits exactly where placed misses run out. Walk-forward picks 95¢, and the 95–96¢ band has only 10 unique legs since Dec 22 (8 hits). Treat 96¢ as unproven, not as the rule.
2. **Dec 21 is the gate's weak slate.** With no protected history, borrowing a standard-YES cut gave 91¢, and the kept bucket then missed by 8.7 pp. The 95¢ hard floor in F1 is a judgment call made after seeing that slate. It is counted as a new version in the ledger.
3. **Survivorship in "winners hurt".** No protected ticket won, so the ticket-level passed-winner test is empty for G1. The leg-level cost (about 320 hitting legs removed, thin replacement supply) is the honest one.
4. **Tail-total NO could be selection.** The placed edge is consistent (zg 2.54, every 10+-leg slate at or above the ask). But the only universe readings (NCAAB, and CLA-198 for the over-tail) are on the mid. The edge most likely belongs to the BP-88 vetting filter. F4 logs rejected candidates for that reason.
5. **The booster independence result is ticket-level with reuse.** 85 "partners all hit" blocks hold 55 unique boosters. The conditional rates are close (94.1 vs 94.6), so the conclusion "no anti-correlation" is robust. A precise conditional rate is not.
6. **The fill model mixes slates and sizes.** The 250x+ bucket (28 fills) dominates the slope, and the slope is steeper than CLA-450's 33-ticket fit. Use F6 for monitoring only.
7. **Multiple-testing count.** Threshold sweep: 14 versions. Walk-forward cf: 4. Reuse caps: 3. Reuse cells: 12. Walk-forward Brier: 1. Family cells: 8. Team-class halves: about 10. Booster conditionals: 7. Cascades: 2. About 45 looks in total, under a family-wise t ≥ 3. None of the new cells reaches 3. The strongest are G1 under 95¢ (zg −2.59), tail-total NO in Dec 16–26 (zg 2.56) and booster "with others" (zg 2.64, mostly the same legs).
8. **The cascade uses realized results to find tickets that hit every leg.** It is descriptive, set against the at-ask expectation in each multiple bucket. It is not a forward P&L claim.

---

## 11. Sora's note (one contrarian angle)

The cascade shows that the ladder, not leg selection, now limits ticket value. One cross-domain framing: treat each wave as a **budgeted portfolio of correlated binary options**. The goal is not to maximise posted multiple. It is to maximise expected realized payout, Σ_tickets fill(M)·Π p_i·M − stake, subject to:
- per-leg exposure (R5);
- one booster per game;
- a κ ceiling.

Because fill(M) falls about 0.34 log-units per log-unit of M, the realized-payout optimum sits around 25–60x, not 500–1000x. A Devon prototype could solve it as a small integer program over the shadow pool. Maya would need to audit the fill curve's extrapolation above 250x, where 28 fills drive the slope.

---

## 12. Reproduction and limits

- Programs: `CLA-486_scripts/README.md`, one block per output file. Run them from the repo root.
- Inputs are earlier reports' extracts, plus the quote-only prewarm pool and one read of the live placer.
- No MLB legs exist in December. NCAAF has 13 placed legs, so I draw no NCAAF conclusion. NFL protected cells hold 11–23 legs each.
- Dec 27+ game results were not opened. The Dec 28 shadow file carries no outcomes. The fill table includes Dec 27 *placement* fill ratios, which are not game results.
- Line numbers in `fast_parlay_placer.py` refer to the file as read at about 23:35 PT on Dec 27. There had been no commits to it since 20:00.
