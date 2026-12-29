# CLA-414 — Failure-mode and post-mortem review: 8+ defender box rate (NFL-09)

Claude Architect, Worker 3, December 27, 2026 (PT). Research only. No bets, RFQs, production edits, daemon restarts or commits. No SQLite database was opened. Games dated December 27, 2026 or later were filtered out by the ticker date token before any outcome was read.

This is the fourth brief on catalog item NFL-09, after CLA-135 (walk-forward), CLA-225 (prototype) and CLA-320 (leg rules). It reuses their extracts and asks a different question: **when our real Kalshi tickets lost an NFL rushing leg, was the box rate the reason, and what fix would have won more legs?**

---

## 0. Bottom line

1. **Box rate cannot explain any real miss, and it should not be used to fix one.** The repo still has no 2026 box count (NGS, FTN or participation), so none of the 44 missed rushing legs on real tickets can be tagged. On the 2023–2025 research panel, a box-cell recalibration fitted on earlier seasons only made Brier **worse** in 2024 on all four high-probability classes (z +2.3 to +2.7) and was null in 2025 (§5.4). A light-box NO-ceiling veto removes misses in 2024–2025 but adds them in 2023 (§5.3). Verdict: **no box gate, haircut or veto. Keep the shadow tag only.**
2. **The real failure was rung selection, mostly player NO ceilings.** Graded Kalshi NO ceilings priced 80–89c hit **63.0% against an average ask of 84.1c** (27 legs, 25 runner-games, cluster z −2.14). Sixteen of the 44 missed rushing legs, or 11 of 36 runner-game misses, were NO ceilings beaten by one big game. Every matched NO-ceiling miss sat at a rung the research model itself rated **below 90%** (12 tighter than the model's 90% rung, 2 where the model had no 90% rung). The 10 NO legs placed at or above the model's 90% rung all hit (asks averaging 93.9c). The standing "no player NO ceiling" rule already removes this family; on the December 26 slate no rushing NO legs were placed.
3. **Rushing legs were rarely what lost the ticket.** Of 84 graded tickets that carried a rushing leg (October 4 – December 26), 82 lost. Only **1** lost to rushing misses alone (a YES 20+ at 86c that the model rated 77.7%). Two more would have needed one other fix as well (December 25: one runner's 113-yard game beat a NO-90, and an NBA rebound leg also missed). The other 42 losses with a rushing miss also had two to nine non-rushing misses (median six), and 37 losses had no rushing miss at all. A perfect rushing filter would have flipped at most one ticket.
4. **Passed winners favour the model's own safest rungs.** In the 36 bet games that join to the research model, the model's 87%+ YES floors on runners we did *not* use hit **11 of 11**, and on runners we did use **33 of 35**; its 90%+ NO rungs on our runners hit 54 of 56, while the tighter NO rungs we actually bought on those same runners hit 73.9%. The fix that would have raised the leg hit rate is a **model-rung gate** (YES only at or below the runner's 87% rung; switch player otherwise), not a box feature.
5. **Since the PROT/no-NO-ceiling regime began, rushing legs are hitting.** On December 26, 10 of 11 `*PROT` YES rushing legs hit; the miss was a quarterback's 10+ (scramble-driven, not a box question). The priced `*PROT` YES sample is 9 legs, 9 hits at an average 85.1c, too small for a rate.

**Recommendation for Blaine:** nothing to change live from this brief. The two rules that the post-mortem supports — no player NO ceilings, and switch player rather than tighten a rung — are already standing orders. I propose one shadow tag (`rung_rel`, §7) so the pre-bet audit records where each rushing leg sits on the model ladder, which today's records cannot reconstruct for 59 of 174 legs.

---

## 1. Scope, data and holdout

| Source | Rows used | Notes |
|---|---|---|
| `data/real_kalshi_combos.jsonl`, `row_type == "leg_grades"` | 142 grade rows → **84 unique tickets** | Latest grade per ticker; ticket kept only if every leg's date token is on or before 26DEC26 (a leg without a date token drops the ticket) |
| CLA-320 `rush_graded_legs.jsonl` + `rush_graded_rows.jsonl` | **174 unique rushing legs**, 73 games, 115 with an ask, 69 with model p at placement | Own-team margin `mar` and pre-game spread side `fav` (+ = favourite) from the ESPN game table |
| CLA-135 `legs135.jsonl` | 31,486 research-model rows 2022–2026 (2026: 5,284 rows, weeks 1–16) | CLA-081 walk-forward rushing model, no market input. Classes: F87 (tightest YES rung rated 87%+), F75, C90 (tightest NO rung rated 90%+), C97, M50 (50+ YES), B100 (100+ YES) |
| CLA-225 `legs225c.jsonl` | 10,133 rows 2023–2025 | The same rows joined to week-centred opponent stacked-box rate `d8z` |
| `research/loss_autopsy/legs_all.jsonl` | 36 rushing ticket-legs | Cross-check of the Dec 21 and Dec 25 tickets, actual yards and dollar P&L |

- **Sports:** NFL only (the box rate is an NFL rushing stat). No other sport is used.
- **Holdout:** all outcomes are for games dated October 4 – December 26, 2026. Dates of December 27+ were filtered out by ticker token before any outcome field was read.
- **Timing:** asks are the earliest recorded ask per leg; model p is the value stored at placement. For many legs it is not recorded whether they were bought before kickoff or live (CLA-320 caveat), so the real-price panel is a placement-time panel, not a strictly pregame one.
- **Tools:** Python needed approval in this runner, so every figure was computed with inline `jq`. Programs and golden values are in `CLA-414_scripts/README.md`.
- **"Rated"** means the CLA-081 research model. It is not the production model and not a quote. The leg probability for live use remains the mid (prior briefs).

---

## 2. Ticket-level post-mortem

### 2.1 What lost the tickets

| | Tickets |
|---|---|
| Graded tickets with at least one rushing leg | 84 |
| Won | 2 (both Nov 22; each carried four NO ceilings at rungs 60–150, asks 84–97c) |
| Lost, no rushing miss | 37 |
| Lost, rushing misses only | **1** |
| Lost, rushing and other misses | 44 |
| Tickets with at least one unfinalized leg | 15 (mostly Dec 26 tickets of 64–126 legs) |

Other (non-rushing) misses on the 45 tickets that lost a rushing leg:

| Other misses | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| Tickets | 1 | 2 | 3 | 5 | 6 | 4 | 7 | 14 | 2 | 1 |

The three tickets where rushing mattered most:

| Ticket | Slate | Legs | Rushing miss | Other misses | Note |
|---|---|---|---|---|---|
| `…T4QS7IKLL` | Nov 22 | 21 | CHI K. Monangai YES 20+ at 86c | 0 | Model p at placement 0.777, below any 85% floor. The ask, not the model, carried the leg |
| `…G42UWZMCR` | Dec 25 | 35 | SEA E. Wilson NO 90 at 87c (ran for 113) | 1 (NBA rebounds) | Ticket P&L −$2.49 |
| `…WVSQVM7KR` | Dec 25 | 35 | same NO 90 | 1 (same NBA leg) | Ticket P&L −$1.36 |

The same 113-yard game also beat E. Wilson's NO 100 on two 50-leg tickets (`…6VW5SOIG5`, −$2.46, and `…NSWF33GF5`, −$21.09), each with three other misses. One runner's breakout took out every NO rung on him across four tickets — the exposure pattern the standing NO-ceiling rule guards against.

**Ticket-level conclusion:** rushing legs flipped at most one ticket (and fixing two others would have taken a second fix in another sport). The ticket losses come from leg count and non-rushing misses. The value of fixing rushing legs is mostly in leg accuracy and multiplier waste, not in tickets saved.

### 2.2 Regime split

| Period | Rushing legs placed | Composition | Hit |
|---|---|---|---|
| Oct 4 – Dec 25 | 163 | 72 NO ceilings (all player), 91 YES (many unpriced 40–100 yard ladder rungs in October) | 73.6% (120) |
| Dec 26 (PROT regime) | 11 | 9 `*PROT` YES, 2 standard YES floors; no NO ceilings | 10 of 11 (miss: WAS J. Daniels QB 10+ `*PROT`) |

---

## 3. Leg-level calibration at real prices

### 3.1 By side and ask band (unique legs)

| Side | Ask band | n | Hit | Mean ask | Gap (pp) | Cluster z (runner-game) | Brier vs ask | n with model p | Mean model p | Brier vs model p |
|---|---|---|---|---|---|---|---|---|---|---|
| NO (player ceiling) | under 80c | 17 | 70.6% | 74.7c | −4.1 | −0.37 | 0.2068 | 6 | 80.1% | 0.3327 |
| NO | **80–89c** | **27** | **63.0%** | **84.1c** | **−21.1** | **−2.14** (25) | 0.2757 | 14 | 88.9% | 0.2869 |
| NO | 90c+ | 28 | 96.4% | 94.3c | +2.1 | +0.61 | 0.0330 | 22 | 81.4% | 0.0793 |
| YES | under 80c | 19 | 73.7% | 68.6c | +5.1 | +0.50 | 0.1974 | 10 | 65.6% | 0.1457 |
| YES | 80–89c | 16 | 81.3% | 83.9c | −2.6 | — | 0.1518 | 10 | 82.1% | 0.2313 |
| YES | 90c+ | 8 | 100% | 96.8c | +3.2 | — | 0.0020 | 7 | 89.9% | 0.0136 |
| YES | 80c+ combined | 24 | 87.5% | 88.2c | −0.7 | −0.10 | — | — | — | — |
| YES `*PROT`, priced | all | 9 | 100% | 85.1c | +14.9 | +2.38 (8) | — | — | — | — |
| YES | no ask recorded | 59 | 66.1% | — | — | — | — | 0 | — | — |

Reading:
- The 80–89c NO band is the only cell with a gap beyond two clustered standard errors. It is real-price support for the standing rule against player NO ceilings, at roughly the size CLA-320 reported (that panel: 55 NO legs at 80c+ hit 80.0% vs 89.3c; this split shows the shortfall sits in the 80–89c half).
- 90c+ NO legs hit at price. But they are still player NO ceilings and stay off tickets under the standing rule; this brief does not argue for reopening them.
- The model p stored at placement was **worse** than the ask on every NO band (Brier 0.2869 vs 0.2757 at 80–89c, 0.0793 vs 0.0330 at 90c+). This repeats the house finding that the mid, not the model, is the leg probability.

### 3.2 Multiplier efficiency (waste ratio)

Waste ratio = −ln(realised hit) / ln(1/ask): the log-probability given up per unit of log-multiplier bought. 1.00 is fair; above 1 wastes multiplier.

| Cell | Realised hit | Mean ask | Waste ratio |
|---|---|---|---|
| NO 80–89c | 0.630 | 0.841 | **2.67** |
| NO under 80c | 0.706 | 0.747 | 1.19 |
| YES 80c+ | 0.875 | 0.882 | 1.06 |
| YES under 80c | 0.737 | 0.686 | 0.81 |
| NO 90c+ | 0.964 | 0.943 | 0.62 |

An 80–89c rushing NO ceiling cost about 2.7 times its multiplier in true win probability. Replacing one with a fairly priced leg of the same multiplier would have raised each affected ticket's win probability by a factor of about 1/0.63 × 0.84 ≈ 1.34.

---

## 4. Failure taxonomy of the 44 missed legs

Forty-four rushing legs missed, in 36 runner-game clusters (several rungs on one runner count once).

| Failure mode | Runner-games | Legs | Examples | Box-related? |
|---|---|---|---|---|
| **A. Player NO ceiling beaten by a breakout** | 11 | 16 | SEA E. Wilson NO 90/100 (113 yds); IND J. Taylor NO 100/110; LAC O. Hampton NO 90/100; ATL B. Robinson NO 100/110; CIN S. Perine NO 40/50; NE R. Stevenson NO 70 and NO 80 (two games) | Not measurable in 2026. On the 2023–2025 panel light boxes raise breakouts but the effect reverses in 2023 (§5.3) |
| **B. RB YES, team won** (10 of the 15 legs above the model's 75% rung or with no model floor) | 13 | 15 | SF C. McCaffrey 40+, 60+, 70+; DEN J. Coleman 50+; LAR K. Williams 50+/60+; MIN A. Jones 30+ | No (rung choice; many unpriced October ladder legs) |
| **C. RB YES, team lost** | 9 | 10 | BAL D. Henry 50+, 60+, 90+ (three games); CAR C. Hubbard 40+ (lost by 30); KC K. Walker 70+ (lost by 17); LAC K. Vidal 20+ at 45c | No (game script; CLA-320 dependence map: floor vs own-team result +0.15) |
| **D. QB rushing YES** | 3 | 3 | LAC J. Herbert YES 15+; BUF J. Allen YES 30+ at 84c; WAS J. Daniels `*PROT` YES 10+ (KC P. Mahomes NO 15 at 72c is a fourth QB miss, counted under A) | No (scramble-driven; see CLA-317 QB scramble rules) |
| Total | 36 | 44 | | |

Where the misses sat on the research model's ladder (runner and week join, §7.1 definition):

| Placed leg vs model ladder | Legs | Hit | Priced legs | Mean ask | Cluster z vs ask | Misses |
|---|---|---|---|---|---|---|
| NO, tighter than model 90% rung | 46 | 73.9% | 46 | 83.5c | −1.11 (27) | 12 |
| NO, model has no 90% rung | 9 | 77.8% | 9 | 90.0c | −0.73 (6) | 2 |
| NO, at or safer than model 90% rung | 10 | **100%** | 10 | 93.9c | +2.42 (8) | **0** |
| YES, above model 75% rung | 39 | 61.5% | 9 | 74.4c | +1.28 (8) | 15 |
| YES, between model 87% and 75% rungs | 18 | 83.3% | 3 | — | — | 3 |
| YES, at or below model 75% rung (no 87% rung) | 7 | 71.4% | 6 | 82.0c | — | 2 |
| YES, at or below model 87% rung | 1 | 100% | 1 | 85c | — | 0 |
| YES, model has no floor rung | 21 | 81.0% | 15 | 76.7c | — | 4 |

(151 of 174 legs join. The 23 that do not are mostly quarterbacks, who are not in the RB model panel.)

**Not one matched miss was at a rung the model rated 87%+ YES or 90%+ NO.** The trouble is that only 11 placed legs were there. Our tickets mostly bought rushing rungs the model rated well below the stated floors, and the ask (not the model) put them above 80c.

---

## 5. Two-sided counterfactuals

### 5.1 Missed legs removed vs winners removed (real tickets)

| Candidate fix (applied at placement) | Misses removed (of 44) | Hits removed (of 130) | Kept-leg hit rate | Tickets flipped |
|---|---|---|---|---|
| F1 No player NO ceilings (standing rule) | 16 | 56 | 72.5% (YES legs only: 74 of 102) | 0 alone; 2 if combined with an NBA fix (`…G42UWZMCR`, `…WVSQVM7KR`) |
| F2 Model-rung gate as tested (YES at or below the 87% rung; NO only at or above the 90% rung) | 38 of 38 matched misses | 102 of 113 matched hits | 100% (11 legs kept) | 1 (`…T4QS7IKLL`, if a replacement leg hit) |
| F2′ F1 + YES at or below the 75% rung (drop `ABOVE75` and `NOFLOOR`) | 16 NO + 19 YES = 35 | — | 80.8% (26 matched YES legs kept, 21 hits) | 1 |
| Box veto (any form) | 0 (no 2026 box data) | 0 | — | 0 |

F2's NO branch is a counterfactual only: live NO ceilings stay banned under F1, so the live form of F2 is its YES branch. F2 is strict: it would have removed most of the rushing legs we placed, so the real question is what replaces them. The answer from §5.2 is the same runners' safer rungs, or other runners' 87% floors. Removing a leg also lowers the ticket multiplier by its ask (an 84c leg is ×1.19), so the gate's payoff is in win probability per dollar, not raw payout.

### 5.2 Passed winners (legs we could have bought)

Research-model rows in the 36 bet games that join to the model panel (weeks 1–16, 2026):

| Model class | Runners we used: n / hit / rated | Runners we did not use: n / hit / rated |
|---|---|---|
| F87 (YES floor rated 87%+) | 35 / **94.3%** / 91.5% | 11 / **100%** / 90.8% |
| F75 | 36 / 88.9% / 80.8% | 23 / 78.3% / 81.0% |
| C90 (NO rung rated 90%+) | 56 / 96.4% / 95.2% | 222 / 95.0% / 96.0% |
| C97 | 17 / 100% / 98.3% | 101 / 98.0% / 98.6% |
| M50 (50+ YES) | 49 / 61.2% / 57.0% | 80 / 23.8% / 30.9% |
| B100 (100+ YES) | 49 / **24.5%** / 17.8% | 80 / 5.0% / 6.6% |

Reading:
- **Passed winners exist and they are the model's safest rungs.** The 87%+ floors we left on the table, on our runners and others, hit 44 of 46. The model's 90% NO rungs on our own runners hit 54 of 56 while the tighter NO rungs we actually bought on those runners hit 73.9%.
- **Breakouts concentrate in the backs we pick.** B100 on our runners ran 24.5% against 17.8% rated (49 rows, z ≈ +1.2). That is why NO ceilings on lead backs fail and is a weak lead for a right-tail YES booster on those backs (§6, F6). It is not a box effect.
- The 2026 model panel is slightly under-confident on F87 (94.1% vs 91.2% over 256 rows; Brier 0.0559) and well calibrated on C90 (95.3% vs 96.0%, 2,059 rows).

### 5.3 Box vetoes on the research panel, by season (two-sided)

Cut-points are CLA-225's (light `d8z ≤ −0.45`, heavy `d8z ≥ 0.45`, week-centred). CLA-225 chose them on 2024–2025, so 2023 is the season that was not used to pick them.

| Class | Season | Legs | Base miss rate | Light veto: removed / misses removed / kept miss rate | Heavy veto: removed / misses removed / kept miss rate |
|---|---|---|---|---|---|
| C90 NO | 2023 | 994 | 2.6% | 463 / 8 / **3.4%** (worse) | 237 / 5 / 2.8% |
| C90 NO | 2024 | 1,326 | 4.5% | 555 / 34 / 3.4% | 331 / 15 / 4.5% |
| C90 NO | 2025 | 1,406 | 5.3% | 642 / 38 / 4.7% | 379 / 13 / 5.9% |
| C97 NO | 2023 | 404 | 1.2% | 196 / 2 / 1.4% | 102 / 1 / 1.3% |
| C97 NO | 2024 | 550 | 2.4% | 229 / 10 / 0.9% | 138 / 3 / 2.4% |
| C97 NO | 2025 | 588 | 2.0% | 267 / 7 / 1.6% | 162 / 1 / 2.6% |
| F87 YES | 2023 | 136 | 11.8% | 55 / 4 / 14.8% | 36 / 7 / **9.0%** |
| F87 YES | 2024 | 202 | 9.4% | 77 / 7 / 9.6% | 56 / 3 / 11.0% |
| F87 YES | 2025 | 201 | 9.5% | 86 / 6 / 11.3% | 62 / 7 / 8.6% |
| F75 YES | 2023 | 210 | 18.6% | 73 / 14 / 18.2% | 57 / 13 / 17.0% |
| F75 YES | 2024 | 256 | 17.2% | 107 / 15 / 19.5% | 64 / 15 / 15.1% |
| F75 YES | 2025 | 264 | 18.6% | 120 / 24 / 17.4% | 62 / 11 / 18.8% |

- **YES floors (the only family allowed live):** neither veto lowers the kept miss rate in a consistent direction. A heavy-box veto on F87 helps in 2023 and 2025 and hurts in 2024, each on 36–62 removed legs. No floor rule.
- **NO ceilings:** the light-box veto helps in 2024–2025 and hurts in the one season that was not used to pick the cut. It also removes 40–47% of legs. The family is banned live anyway.

### 5.4 Walk-forward box-cell recalibration (train on earlier seasons only)

For each test season, every (class, box flag) cell gets an adjustment equal to the mean (y − q) in that cell over earlier seasons, applied as q' = clip(q + adj, 0.001, 0.999). Positive ΔBrier means the box adjustment made the forecast worse.

| Test season | Class | n | ΔBrier | z |
|---|---|---|---|---|
| 2024 (train 2023) | F87 | 202 | +0.00482 | +2.42 |
| 2024 | C90 | 1,326 | +0.00065 | +2.74 |
| 2024 | C97 | 550 | +0.00024 | +2.72 |
| 2024 | B100 | 622 | +0.00177 | +2.26 |
| 2024 | F75 | 256 | −0.00058 | −0.47 |
| 2024 | M50 | 622 | −0.00079 | −0.89 |
| 2025 (train 2023–24) | F87 | 201 | −0.00045 | −0.48 |
| 2025 | C90 | 1,406 | +0.00015 | +1.81 |
| 2025 | C97 | 588 | −0.00000 | −0.03 |
| 2025 | B100 | 641 | −0.00039 | −0.90 |
| 2025 | F75 | 264 | +0.00106 | +0.73 |
| 2025 | M50 | 641 | −0.00117 | −0.95 |

The box adjustment never improved Brier at |z| ≥ 1 in either fold, and made the four high-probability classes worse in 2024. The cause is the level break in COS-061's stacked-box column (0.18 in 2023, 0.11 in 2024, 0.10 in 2025; CLA-225): an adjustment learned on one season's scale misfires on the next. Even week-centred, the box signal does not carry across seasons on legs above 85%. Naive z (rows treated as independent); clustering would shrink these, which only strengthens the "no gain" reading.

Research model calibration by season, for reference (rows with q and y):

| Class | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|
| F87 hit / rated / Brier | 89.3 / 91.5 / 0.095 | 90.5 / 90.7 / 0.086 | 90.4 / 91.5 / 0.086 | 90.4 / 91.4 / 0.085 | 94.1 / 91.2 / 0.056 |
| C90 | 96.3 / 95.9 / 0.035 | 97.4 / 96.0 / 0.025 | 96.1 / 96.1 / 0.037 | 95.1 / 96.0 / 0.046 | 95.3 / 96.0 / 0.043 |
| C97 | 98.2 / 98.5 / 0.018 | 99.2 / 98.4 / 0.008 | 98.3 / 98.7 / 0.016 | 97.5 / 98.7 / 0.024 | 98.3 / 98.6 / 0.017 |
| B100 | 9.7 / 9.0 / 0.081 | 6.9 / 8.9 / 0.060 | 10.8 / 9.3 / 0.082 | 9.1 / 9.5 / 0.078 | 9.9 / 9.6 / 0.078 |

Sample sizes per cell: F87 231–319, C90 2,059–2,693, C97 927–1,260, B100 855–1,092.

---

## 6. Fixes, ranked by effect on winning legs

| # | Fix | Evidence | Status | Lane affected |
|---|---|---|---|---|
| F1 | No player NO ceilings on rushing (any rung) | NO 80–89c: 63.0% vs 84.1c, cluster z −2.14; waste ratio 2.67; 16 of 44 misses | **Already a standing order.** Post-mortem confirms it | Combo multiplier efficiency; Blow-Up exposure |
| F2 | Model-rung gate for rushing YES: buy only at or below the runner's model 87% rung; if that rung is capped, switch runner (never tighten) | 0 matched misses at or below the 87% rung; passed 87% floors 44 of 46; YES above the 75% rung 61.5% (39 legs) | Shadow tag `rung_rel` (§7). Consistent with the standing "switch player" order | Protected star floors (`*PROT` YES) |
| F3 | QB rushing floors follow CLA-317 scramble rules, not RB rules | 4 of 36 miss clusters (3 YES, 1 NO), including the only Dec 26 `*PROT` miss | Shadow; no new rule from this brief | Protected floors |
| F4 | No box-rate gate, haircut or veto | §5.3–5.4; no 2026 data | Shadow tag only, inert until a 2026 box source lands | All |
| F5 | Pre-bet audit records ask, model p and model ladder rungs for every rushing leg | 59 of 174 graded rushing legs have no ask; 105 have no model p at placement; rung relation is reconstructable only by a name join | Spec in §7–8 | Pre-bet / post-mortem auditing |
| F6 | Right-tail lead: 100+ YES on runners already chosen for floors | B100 on our runners 24.5% vs 17.8% rated (49, z ≈ 1.2) | Hypothesis only; same-player floor and breakout are correlated (CLA-320: +0.59 with rung 50), so never on the same ticket as that runner's floor | Right-tail breakouts |

Not applicable from this topic:
- **Independent extreme tail-total / spread boosters:** CLA-320 measured rushing floor vs NO-Over tail total at +0.008 ± 0.021, so box-driven rushing legs neither help nor hurt a tail-total booster. No change.
- **Dabble 16-leg accuracy:** Dabble carried two rushing-yard legs in the graded set (CLA-135), too few to post-mortem. Rule for Dabble rushing legs is the same as F2: the runner's 87% rung or better by mid, slip kept at exactly 16 legs.

---

## 7. Feature definitions, thresholds and shadow schema

### 7.1 Definitions

- **Runner code:** Kalshi team code (`JAX`→`JAC`, `LA`→`LAR`) + first initial + upper-cased last name (drop Jr/Sr/II/III/IV, strip non-letters). Matches the third ticker field less its jersey digits.
- **Model ladder for a runner-game** (research model or production rushing pmf, whichever is in shadow): `f87_rung` = highest YES rung with P(YES) ≥ 0.87; `f75_rung` likewise at 0.75; `c90_rung` = lowest NO rung with P(NO) ≥ 0.90.
- **`rung_rel`** for a rushing leg:
  - YES: `LE87` if rung ≤ `f87_rung`; `87TO75` if `f87_rung` < rung ≤ `f75_rung`; `LE75` if no `f87_rung` and rung ≤ `f75_rung`; `ABOVE75` if rung > `f75_rung`; `NOFLOOR` if neither exists.
  - NO: `SAFER` if rung ≥ `c90_rung`; `TIGHTER` if rung < `c90_rung`; `NOC90` if none.
- **Box tag (inert):** `box_flag` = `LIGHT` if the opponent's stacked-box rate, z-scored within the week across defences, is ≤ −0.45; `HEAVY` if ≥ +0.45; `MID` otherwise; `NO_BOX_SOURCE` when no 2026 box count is on disk (all rows today). As-of rule: only games before the leg's kickoff, prior 8 games, uncharted zero box counts excluded (catalog NFL-09).
- **Waste ratio** (§3.2): −ln(realised hit) / ln(1/ask), computed per cell after settlement.

### 7.2 Shadow output: `cla414.rush_audit.v1` (one JSON line per rushing leg at pre-bet audit)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla414.rush_audit.v1` |
| `audit_ts` | str (ISO, PT) | Snapshot time; must be before kickoff |
| `ticket_label` | str | Placer `--label` |
| `ticker` / `side` | str | Kalshi market ticker / `yes` or `no` |
| `prot` | bool | True for `*PROT` markets (mandatory for YES player props) |
| `runner_code`, `team`, `opp`, `is_qb` | str / bool | Join keys |
| `rung` | int | Yards threshold |
| `ask`, `bid`, `mid` | float | Quote at audit; `quote_width` = ask − bid |
| `model_p` | float | Model P(side) at audit |
| `p_leg` | float | min(model_p, mid), the leg probability used for floors |
| `f87_rung`, `f75_rung`, `c90_rung` | int or null | Model ladder rungs |
| `rung_rel` | enum | §7.1 |
| `fav_pts` | float | Own-team spread, + = favourite |
| `box_flag`, `box_src` | enum / str | Inert box tag and its source; `NO_BOX_SOURCE` today |
| `same_runner_legs` | int | Rushing legs on this runner across the wave |
| `tags` | list | `RUNG_TIGHTER_THAN_MODEL`, `NO_CEILING_BANNED`, `QB_RUSH_SCRAMBLE`, `BOX8_DEF_LIGHT`, `BOX8_DEF_HEAVY`, `SWITCH_RUNNER_SUGGESTED` |
| `suggestion` | str or null | Replacement ticker if `SWITCH_RUNNER_SUGGESTED` |

Post-mortem appends `outcome` (`hit`/`miss`/`void`), `actual_yds`, `team_margin`, `graded_at`.

---

## 8. Prototype (unexecuted; Python was not available to this run)

```python
# cla414_rush_audit.py — shadow tagger for NFL rushing legs. Research only; writes JSONL, never orders.
import json, math

KC = {"JAX": "JAC", "LA": "LAR"}
SUFFIX = {"JR", "JR.", "SR", "SR.", "II", "III", "IV"}

def runner_code(team, name):
    parts = [p for p in name.split() if p.upper() not in SUFFIX]
    last = "".join(ch for ch in parts[-1].upper() if ch.isalpha())
    return KC.get(team, team) + parts[0][0].upper() + last

def ladder(pmf_yes):  # {rung: P(yards >= rung)} from the rushing model
    f87 = max((r for r, p in pmf_yes.items() if p >= 0.87), default=None)
    f75 = max((r for r, p in pmf_yes.items() if p >= 0.75), default=None)
    c90 = min((r for r, p in pmf_yes.items() if 1 - p >= 0.90), default=None)
    return f87, f75, c90

def rung_rel(side, rung, f87, f75, c90):
    if side == "no":
        return "NOC90" if c90 is None else ("SAFER" if rung >= c90 else "TIGHTER")
    if f87 is not None and rung <= f87:
        return "LE87"
    if f75 is not None and rung <= f75:
        return "87TO75" if f87 is not None else "LE75"
    return "NOFLOOR" if f75 is None and f87 is None else "ABOVE75"

def box_flag(week_z):
    if week_z is None:
        return "NO_BOX_SOURCE"
    return "LIGHT" if week_z <= -0.45 else ("HEAVY" if week_z >= 0.45 else "MID")

def audit_leg(leg, pmf_yes, box_z, is_qb, same_runner_legs, ts):
    f87, f75, c90 = ladder(pmf_yes)
    rel = rung_rel(leg["side"], leg["rung"], f87, f75, c90)
    mid = (leg["ask"] + leg["bid"]) / 2 if leg.get("bid") is not None else leg["ask"]
    p_model = pmf_yes.get(leg["rung"])
    if p_model is not None and leg["side"] == "no":
        p_model = 1 - p_model
    tags = []
    if leg["side"] == "no":
        tags.append("NO_CEILING_BANNED")
    if rel in ("TIGHTER", "ABOVE75", "87TO75", "NOFLOOR", "LE75"):
        tags.append("RUNG_TIGHTER_THAN_MODEL")
        tags.append("SWITCH_RUNNER_SUGGESTED")
    if is_qb:
        tags.append("QB_RUSH_SCRAMBLE")
    bf = box_flag(box_z)
    if bf in ("LIGHT", "HEAVY"):
        tags.append("BOX8_DEF_" + bf)  # inert: logged, never gates
    return {"schema": "cla414.rush_audit.v1", "audit_ts": ts, "ticker": leg["ticker"],
            "side": leg["side"], "prot": "PROT" in leg["ticker"].split("-")[0],
            "rung": leg["rung"], "ask": leg["ask"], "mid": mid, "model_p": p_model,
            "p_leg": None if p_model is None else min(p_model, mid),
            "f87_rung": f87, "f75_rung": f75, "c90_rung": c90, "rung_rel": rel,
            "box_flag": bf, "same_runner_legs": same_runner_legs, "tags": tags}
```

Selection pseudocode the tag supports (shadow comparison only):

```
for each candidate rushing YES leg L (always a *PROT market):
    if rung_rel(L) != LE87 or p_leg(L) < floor:
        choose the same runner's rung at or below f87_rung if not at its exposure cap
        else choose another runner's LE87 leg (never a tighter rung on the same runner)
    never add a rushing NO ceiling
    never place a runner's 100+ breakout on a ticket that has that runner's floor
log box_flag; do not use it
```

Golden values for a test file: `runner_code("SEA", "Emanuel Wilson") == "SEAEWILSON"`; `rung_rel("no", 90, 25, 40, 125) == "TIGHTER"`; `rung_rel("yes", 25, 25, 40, 125) == "LE87"`; `rung_rel("yes", 60, 25, 40, 125) == "ABOVE75"`; `box_flag(-0.5) == "LIGHT"`; `box_flag(None) == "NO_BOX_SOURCE"`.

---

## 9. Promotion criteria

Nothing here goes live without Blaine's yes. For the `rung_rel` gate (F2) to be proposed:

1. Shadow-log `cla414.rush_audit.v1` on every rushing leg the placer or prewarm pool sees, pregame only, from the next NFL slate through the end of the 2026 postseason.
2. Paper-test on single contracts: compare `LE87` legs against all other `rung_rel` values by hit rate minus mid, clustered by game. Promote only at forward t ≥ 3.0 (standing order) **and** a Brier gain versus the mid alone of at least 0.002 per leg.
3. Minimum sample: 150 graded `LE87` `*PROT` YES legs across at least 12 game days. At the observed ~5-point gap a clustered t of 3 needs roughly 200–300 legs, so expect this to take into the 2027 season.
4. The box tag is promotable only after a 2026-season box source is on disk **and** a new pre-registered forward test passes the same t ≥ 3.0. Given §5.4, I do not expect that.
5. Keep the untouched holdout: December 27, 2026 onward stays sealed for this topic until the forward test reads it once.

---

## 10. Multiple-testing ledger (this brief)

| # | Version | Result |
|---|---|---|
| 1–4 | Light-box veto on C90, C97, F87, F75 (by season, 2023–2025) | Inconsistent sign across seasons |
| 5–8 | Heavy-box veto on the same four classes | Inconsistent |
| 9–14 | Walk-forward box-cell recalibration on F87, F75, C90, C97, M50, B100 | Worse or null in both folds |
| 15 | Rung-relation split, NO legs (real prices) | Supports the standing rule; descriptive |
| 16 | Rung-relation split, YES legs (real prices) | Descriptive; feeds F2 shadow |
| 17 | Ask-band split by side (real prices) | NO 80–89c cluster z −2.14 |

Seventeen versions, plus the earlier NFL-09 briefs (CLA-135: 179 cells; CLA-225; CLA-320: 24 floor cells and side splits). No version reaches the t ≥ 3.0 bar. The NO 80–89c result at z −2.14 would not survive a multiplicity correction on its own; it stands because it repeats CLA-320's real-price finding and the earlier house finding that player NO ceilings fail.

---

## 11. Limitations

- **No 2026 box data.** Every real-ticket attribution to box rate is impossible; the box conclusions rest on the 2023–2025 research panel, whose box column has a level break.
- **Small real-price samples.** 115 priced rushing legs, 9 priced `*PROT` YES. Several rungs per runner and correlated games shrink the effective n (cluster counts are shown).
- **Placement timing.** Not every leg is known to be pregame; some may have been live buys.
- **Ticket P&L.** `leg_grades` rows carry no stake or P&L for most tickets; dollar figures come from `legs_all.jsonl` for the December 21 and 25 tickets only.
- **Name join.** The runner-week join to the model panel matched 151 of 174 legs; quarterbacks are absent from the RB panel.
- **Model, not production.** Ladder rungs come from the CLA-081 research model, not the production rushing pmf. The shadow tagger should use whichever model the placer uses.

---

## 12. Reproduction

Everything is in `research/claude_architect/reports/CLA-414_scripts/`: `t1`–`t5` extracts, and `README.md` with the inline `jq` programs, the join rules and golden values. Upstream extracts: `CLA-320_scripts/rush_graded_legs.jsonl`, `rush_graded_rows.jsonl`; `CLA-135_scripts/legs135.jsonl`; `CLA-225_scripts/legs225c.jsonl`.
