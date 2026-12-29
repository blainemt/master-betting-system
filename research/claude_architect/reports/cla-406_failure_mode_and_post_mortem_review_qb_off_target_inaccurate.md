# CLA-406 — Failure-mode and post-mortem review: QB off-target / inaccurate throw %

**Worker:** Claude Architect, Worker 4 · **Written:** 2026-12-27, 21:20–21:50 PT · **Catalog item:** NFL-01 (`research/discovery/niche_micro_stats_catalog.md:39`) · **Status:** research/shadow only. No bets, no RFQs, no production edits, no daemon changes, no commits.

This is the fourth brief on NFL-01. CLA-127 found the accuracy twin null as a leg feature. CLA-217 built a shadow prototype. CLA-312 found accuracy buckets null at 80/85/90% floors and mapped same-QB dependence. This brief is the first to start from **settled tickets** and ask which losses were caused by an off-target QB game, whether that could have been known before kickoff, and what each fix costs on both sides.

Tags: **[M]** measured here by a jq program in `CLA-406_scripts/README.md`; **[P]** taken from a prior report; **[J]** my judgement.

---

## 1. Bottom line

1. **Off-target QB games are a real ex-post failure mode [M].** When the team's starter had a bottom-20% CPOE game (≤ −6.46), placed QB passing YES floors went **0 for 7** (41/53 = 77% otherwise). Receiver YES floors hit **61%** (30/49) against 79% (168/213), and side YES legs hit **37%** (11/30) against 68% (106/156). The NO side gained: receiver NO 90% against 84%, TD NO 84% against 78%.
2. **The off-target game is partly predictable, mostly through the line [M].** A six-feature walk-forward logistic regression beats the base rate in all four test seasons (2023–2026): Brier gains of 3.6–6.4%, AUC 0.61–0.69, and calibrated quintiles that run from 10–12% up to 33–37%. The implied team total carries most of it (AUC 0.628 alone). As-of QB accuracy adds a little: pooled Brier 0.15676 → 0.15591, AUC 0.638 → 0.643.
3. **That forecast does not improve placed legs, so a veto would cost money [M].** On placed legs, receiver YES floors behind high-risk passers (top-quintile P(off-target)) hit **85%** (52/61), against 70% for low-risk passers. QB passing YES hit 8/9 against 9/15. Market lines already move down with the implied total. Over the 199 lost NFL-bearing parlays, a pre-game high-risk veto would have dropped **158 winning ticket-legs to save 37 misses, and flipped 0 tickets**.
4. **Ticket losses are dominated by leg count, not by any QB shock [M].** Of 199 lost parlays, 119 missed 6+ legs and only 7 missed exactly one. **No lost ticket was killed solely by one QB's cluster.** Even perfect hindsight (drop every QB-linked YES leg in a realized off-target game) flips **1** ticket. Dropping *every* QB-linked YES leg flips 34 tickets, but it cuts their payout about 8× and throws away 894 winning ticket-legs.
5. **The protected-floor failure is the price band, not accuracy [M].** QB passing `*PROT` YES legs under 96c hit **9/16 (56%)** against an average ask of about 87%. The single one at 96c+ hit. This re-confirms the existing *PROT ≥ 96c rule on a new sport and family. Non-protected QB YES floors with an ask hit 14/16.
6. **Same-player stacking is the measurable dependence [M].** Pairs of legs on the same player co-move at ρ = 0.42 ± 0.15 (22 clusters). Different players behind the same passer co-move at 0.21 ± 0.16, which is not significant and is consistent with CLA-312's 0.10 ± 0.04 population estimate [P]. Opposite teams in the same game: 0.02 ± 0.06. Dropping same-player duplicates removes legs that hit 68%, the same rate as other QB-linked legs (68%). So this is an **exposure** rule, not a hit-rate rule.
7. **Placement after kickoff is the costliest timing failure [M].** 95 unique NFL legs sat on tickets placed after kickoff. The 87 with an ask hit 67.8% against an average ask of 78.9% (−11.1 pp). Pre-game legs ran −2.6 pp (76.9% vs 79.5%, n = 458).

**Recommendations (none promotable today):**
- **Keep:** *PROT ≥ 96c on QB passing YES floors. This is an existing rule, now re-confirmed.
- **Add as lint only (FLAG, no auto-drop):** one leg per player per ticket, and at most two QB-linked YES legs per passer per ticket. These control wave exposure, not hit rate.
- **Shadow only:** P(off-target game) as a feature for the *internal* QB-floor model. On the walk-forward candidate panel it shows −4.5 ± 2.8 pp against model p in the high band, below the forward t ≥ 3 bar.
- **Do not build:** an accuracy-based veto for receiver floors, QB floors or side legs on Kalshi tickets. This is the fourth null in a row on this catalog item.

---

## 2. Data, scope and leakage controls

| Item | Value |
|---|---|
| Ticket source | `data/real_kalshi_combos.jsonl`, `leg_grades` rows, latest `graded_at` per ticket [M] |
| Tickets | 208 NFL-bearing graded tickets whose legs **all** date on or before 2026-12-26: 202 parlays (`KXMVE…`) and 6 single contracts (excluded from ticket analysis) |
| Parlay results | 199 lost, 2 won, 1 lost with zero graded misses (void-driven) |
| Unique NFL legs | 1,468 (ticker + side); 1,459 graded hit/miss, 9 unfinalized or void |
| Placement time | 122 of 208 tickets (fills `placed_at`, else loss-autopsy `placed`). Leg-level: 783 pre-game, 95 in-game, 581 unknown |
| Asks | 889 of 1,468 unique legs carry `side_ask` |
| Realized QB lines | Primary passer per team-game, 2020–2026 through 2026 week 15 plus four week-16 games (Dec 25). Dec 26 games have no box line on disk; their Kalshi outcomes are used, but they carry no realized CPOE |
| Population for forecasting | 3,262 team-games 2021–2026 with a realized label (starter ≥ 15 attempts) |
| Sports | NFL only (one of the six core sports). The topic has no analogue in the other five |
| Holdout | Results for games on Dec 27, 2026 and later are sealed. **Disclosure:** my first raw extract printed aggregate per-date hit/miss counts for Dec 27 NFL legs before I filtered them. No tickers, players or prices were shown. Those rows were deleted and are used nowhere (README, "Holdout handling") |
| Leakage | Every forecast feature is strictly prior: the as-of expected starter (previous game's primary passer) and the last-8 window from CLA-217 [P], opponent CPOE allowed over the previous 8 games, and the closing implied total. No PFF snapshot is used (CLA-127 showed its 4× leak [P]) |

**Definitions [M]**
- *QB-linked YES leg:* side `yes` in family `qb_pass` (KXNFLPASSYDS[PROT], PASSCOMP, PASSTDS[PROT]), `recv` (KXNFLREC[YDS][PROT]), `td` (KXNFLTD[PROT]), `team_total` (KXNFLTEAMTOTAL) or `side` (KXNFLGAME, KXNFLSPREAD), tied to the leg's team.
- *Realized off-target game (OT):* the team's primary passer (most attempts, at least 15) finished with CPOE ≤ −6.46, the 20th percentile of 3,790 starts. *Severe:* ≤ −10.20 (10th percentile). *Low volume:* under 150 passing yards (about the 12th percentile).
- *P(off-target)*, `pOT`: walk-forward logistic probability of OT (§5). Bands: **hi** ≥ 0.263 (top 2026 quintile), **lo** < 0.143 (bottom quintile), **mid** in between.

---

## 3. Failure inventory: what killed the tickets

### 3.1 Attribution classes (202 parlays) [M]

| Class | Definition | Tickets | Median legs | Median misses | Known stake |
|---|---|---:|---:|---:|---:|
| `qb_cluster_sole` | Every miss is a QB-linked YES leg behind **one** passer | **0** | — | — | $0 |
| `qb_linked_multi_team` | Every miss is QB-linked YES, across ≥ 2 passers | 34 | 12 | 5 | $186.18 (22 known) |
| `qb_linked_part` | Some misses QB-linked, others not | 63 | 40 | 7 | $112.49 (44 known) |
| `nfl_nonqb_sole` | Only NFL misses, none QB-linked YES (rush, NO legs, totals) | 37 | 25 | 7 | $105.27 (33 known) |
| `nfl_other_part` | NFL non-QB misses plus other sports | 28 | 39 | 6 | $41.61 (17 known) |
| `non_nfl` | NFL legs all hit; lost on other sports | 37 | 26 | 6 | $22.00 (18 known) |
| won / void-lost | | 2 / 1 | | | |

Miss count across the 199 lost parlays: 1 miss: **7**, 2: 11, 3: 18, 4: 20, 5: 24, 6+: **119** [M].

**Reading [J]:** a single off-target game cannot be the decisive failure on a ticket that misses six legs. The QB topic can only matter on the 18 tickets with one or two misses, and none of those losses was solely QB-linked.

### 3.2 Concentration behind one passer [M]

Largest count of QB-linked YES legs behind a single passer on one ticket (202 parlays): 0 on 32 tickets, 1 on 84, 2 on 33, 3 on 30, 4 on 7, 5 on 4, 6 on 4, 7 on 5, 8 on 2, 10 on 1. In all, **53 tickets carried three or more** YES legs behind one passer, and 50 tickets carried 178 duplicate-player legs. The most common duplicates were receptions plus receiving yards on the same receiver (59), receiver NO + NO (23), and rush + TD (17).

### 3.3 The named post-mortems [M]

| Game | Passer line (CPOE / yds / att / INT) | Pre-game band | Placed QB YES legs | Outcome |
|---|---|---|---|---|
| NE at KC, Dec 21 | Mahomes −21.0 / 109 / 27 / 0 | mid (pOT 0.18), bucket mid | PASSYDSPROT 150 (ask 0.92), 200 (0.70), PASSYDS 175, PASSTDSPROT 1+ (0.85) | 4 of 4 missed, on 7 ticket-legs. A true off-target game |
| DET at MIN, Dec 20 | Goff +1.2 / 167 / 26 / 0 | mid (0.21) | PASSYDSPROT 175, 200, PASSYDS 175, PASSTDSPROT 1+ | 4 of 4 missed. **Volume, not accuracy** |
| GB at CHI, Dec 25 | C. Williams +7.8 / 120 / 28 / 0 | mid (0.14) | PASSYDSPROT 150 (0.93) on 5 tickets | Missed. **Accurate but short**: depth/volume |
| LAR at SEA, Dec 25 | Stafford −6.0 / 191 / 41 / 2 | hi (0.30) | PASSYDSPROT 125 (0.92, 7 tickets), 150 (0.83), PASSYDS 125; PASSTDSPROT 1+ | Yardage floors hit; TD 1+ missed |
| CIN at IND, Dec 26 | Burrow — / 117 / — | lo (0.07), bucket accurate | PASSYDSPROT 225 (0.88), PASSYDS 200 | Both missed (no box line on disk yet) |

Of 19 placed QB passing YES misses that have a realized line, 7 were off-target games and 5 were low-volume games (some were both). Several of the most expensive misses (Goff, Williams) had **normal or good accuracy**. Accuracy is one route into a floor miss; the other is volume and depth.

---

## 4. Leg-level post-mortem: realized off-target games

Unique legs, excluding in-game placements, with a realized passer line for the leg's team [M]:

| Family : side | n | Hit, OT game | Hit, not OT | Hit, low volume (<150 yds) | Mean CPOE, hits / misses |
|---|---:|---:|---:|---:|---:|
| qb_pass : yes | 60 | **0/7** | 41/53 (77.4%) | 1/6 | +3.5 / −5.1 |
| recv : yes | 262 | **30/49 (61.2%)** | 168/213 (78.9%) | 17/34 (50.0%) | +1.6 / −2.2 |
| side : yes | 186 | **11/30 (36.7%)** | 106/156 (67.9%) | 10/12 | +4.2 / −1.7 |
| team_total : yes | 22 | 2/3 | 17/19 | 2/2 | −1.1 / −5.9 |
| td : yes | 95 | 11/19 (57.9%) | 33/76 (43.4%) | 4/8 | 0.0 / −0.1 |
| rush : yes | 94 | 16/24 | 48/70 | 7/7 | +0.5 / −0.8 |
| recv : no | 235 | 44/49 (89.8%) | 156/186 (83.9%) | 34/36 | −1.1 / +0.6 |
| td : no | 178 | 43/51 (84.3%) | 99/127 (78.0%) | 27/31 | −1.0 / +0.4 |
| qb_pass : no | 39 | 3/3 | 32/36 | 5/5 | +3.8 / +4.2 |

Side YES misses also carry multi-interception games: 24 of 69 misses had the leg team's passer throw 2+ INTs, against 5 of 117 hits.

**Reading [J]:** an off-target game is a common shock to the passer's floor, his receivers' floors and his team's side. It is the single clearest ex-post story in these losses. Anytime-TD YES does not follow it, because TDs come from red-zone usage (CLA-319 [P]). This table is **post-hoc attribution, not a selector**. Section 6 tests what could have been known before kickoff.

---

## 5. Was the off-target game predictable? (walk-forward)

**Model [M].** Logistic regression, P(OT) = σ(w·x), with x = [1, `inacc` (as-of last-8 CPOE-based inaccuracy of the expected starter; 0 if no history), `dz.m`/5 (opponent mean CPOE allowed over its prior 8 games), (`itt` − 22)/4 (implied team total), `nh` (no-history starter), `home`]. Trained on seasons 2021…s−1 and tested on season s. Label: realized OT, as defined in §2.

| Test season | Train n | Test n | Base | Brier (base → model) | Log loss (base → model) | AUC | Weights [b0, inacc, def, itt, nh, home] |
|---|---:|---:|---:|---|---|---:|---|
| 2023 | 1,119 | 567 | 0.205 | 0.1679 → 0.1572 | 0.5187 → 0.4864 | 0.687 | −1.344, 0.064, −0.279, −0.331, −0.126, 0.066 |
| 2024 | 1,686 | 565 | 0.208 | 0.1518 → 0.1461 | 0.4816 → 0.4655 | 0.608 | −1.382, 0.097, −0.292, −0.367, 0.058, 0.075 |
| 2025 | 2,251 | 559 | 0.202 | 0.1623 → 0.1564 | 0.5058 → 0.4877 | 0.635 | −1.432, 0.113, −0.266, −0.339, 0.052, 0.156 |
| 2026 (to wk 16) | 2,810 | 452 | 0.202 | 0.1726 → 0.1659 | 0.5295 → 0.5089 | 0.633 | −1.365, 0.111, −0.276, −0.331, −0.075, 0.074 |

**Calibration, 2026 fold (predicted → observed OT %, about 90 team-games per quintile):** 10.5 → 12.2, 15.9 → 15.6, 19.9 → 20.9, 24.0 → 28.9, 33.3 → 33.0 [M]. The 2023 fold runs from 12.5 → 8.0 up to 33.5 → 36.8.

**Bucket view, all seasons [M]:** OT rate is 14.3% for accurate starters (n 777), 19.8% mid (859), 25.7% inaccurate (871), 26.9% no history (234) and **33.0% worst tenth** (294), against a 20.5% base.

**Ablation, pooled 2023–2026 test rows (n 2,143; base Brier 0.16321) [M]:**

| Features | Brier | AUC |
|---|---:|---:|
| Implied total only | 0.15766 | 0.628 |
| QB accuracy + no-history only | 0.15993 | 0.596 |
| Opponent defence only | 0.16173 | 0.566 |
| Everything except QB accuracy | 0.15676 | 0.638 |
| Full | **0.15591** | **0.643** |

**Reading [J]:** the off-target game is forecastable about as well as the box-score accuracy literature suggests. Most of the signal is the market's own implied total, and the accuracy window adds about 0.0009 Brier. Any leg price that already moves with the team total has absorbed most of this.

---

## 6. Two-sided counterfactuals

### 6.1 Placed legs by pre-game risk band (pre-game or unknown timing) [M]

| Family : side | hi: hit (n) | mid: hit (n) | lo: hit (n) | Mean ask hi / mid / lo |
|---|---|---|---|---|
| qb_pass : yes | **88.9% (9)** | 68.1% (47) | 60.0% (15) | 84.2 / 84.4 / 84.6 |
| recv : yes | **85.2% (61)** | 72.4% (163) | 70.0% (70) | 78.1 / 82.4 / 81.5 |
| td : yes | 33.3% (9) | 46.9% (49) | 50.0% (38) | 51.0 / 58.1 / 59.8 |
| side : yes | 50.0% (4) | 60.2% (98) | 66.7% (84) | — |
| team_total : yes | 83.3% (6) | 84.6% (13) | 100% (3) | 77.4 / 80.5 / 72.0 |
| recv : no | 92.3% (52) | 81.7% (131) | 86.8% (53) | 88.1 / 82.9 / 79.5 |
| td : no | 82.2% (45) | 77.5% (80) | 81.1% (53) | 84.7 / 82.7 / 80.7 |

Behind high-risk passers, receiver YES asks were *lower* (78.1 against about 82). Lines were lowered, and the legs hit more often. The opponent's band gave no edge on side YES either: 58.5% with a high-risk opponent (82 legs), 70.2% mid, 66.7% low.

### 6.2 Ticket counterfactuals (199 lost parlays; ticket-leg counts) [M]

A ticket "flips" when every one of its misses (all sports) is among the dropped legs. Dropped hits are **passed winners**; dropped misses are **saved legs**. Base hit rate of QB-linked YES ticket-legs on lost tickets: 894/1,316 = 67.9%.

| Rule (drop these NFL legs) | Tickets touched | Dropped hits | Dropped misses | Hit rate of dropped | Flips | Note |
|---|---:|---:|---:|---:|---:|---|
| Oracle: QB-linked YES in a realized OT game | 97 | 99 | 116 | 46.0% | **1** | Upper bound of a perfect accuracy forecast |
| Pre-game hi band, QB-linked YES | 70 | **158** | 37 | 81.0% | **0** | Removes better-than-average legs |
| One QB-linked YES per passer (keep top ask) | 86 | 308 | 120 | 72.0% | 1 | |
| At most two QB-linked YES per passer | 45 | 84 | 27 | 75.7% | 0 | |
| One leg per player | 36 | 77 | 36 | 68.1% | 1 | |
| One per player + at most two per passer | 58 | 161 | 63 | 71.9% | 1 | |
| Every QB-linked YES leg | 168 | 894 | 422 | 67.9% | 34 | Flipped tickets lose about 8× of multiplier (mean Π 1/ask of dropped hits = 8.01) |
| Every leg on a ticket placed after kickoff | 16 | 83 | 45 | 64.8% | 1 | |

**Reading [J]:** no realistic QB rule flips tickets, because the tickets miss too many other legs. The pre-game band is actively harmful as a veto. The one rule with a clean leg-level case is avoiding in-game placement (§7.3), which existing rules already cover (CLA-396 [P]).

### 6.3 Candidate-pool side: legs we could have picked (walk-forward panels, 2023–2026) [M]

These are model-generated candidates, not market-priced: CLA-312's QB yardage floors at p ≥ 0.90 (ratio-to-last-8 model) and receiver floors at T = 0.80/0.85/0.90. Gap = hit − model p, with week-clustered SE.

| Panel | Band | n | Hit | Model p | Gap ± SE (pp) | Brier |
|---|---|---:|---:|---:|---:|---:|
| QB floors | all | 1,247 | 92.5 | 92.0 | +0.5 ± 0.8 | 0.0693 |
| QB floors | **hi** | 117 | 87.2 | 91.7 | **−4.5 ± 2.8** | 0.1127 |
| QB floors | mid | 691 | 92.2 | 92.0 | +0.2 ± 1.1 | 0.0717 |
| QB floors | lo | 439 | 94.3 | 92.0 | +2.3 ± 1.1 | 0.0540 |
| Receiver T 0.80 | hi / lo | 682 / 1,205 | 85.0 / 86.4 | 84.8 / 85.0 | +0.3 ± 1.6 / +1.4 ± 1.0 | |
| Receiver T 0.85 | hi / lo | 595 / 1,074 | 88.2 / 89.3 | 88.3 / 88.8 | −0.1 ± 1.4 / +0.5 ± 1.0 | |
| Receiver T 0.90 | hi / lo | 251 / 631 | 90.4 / 92.1 | 92.6 / 92.8 | −2.1 ± 1.8 / −0.7 ± 1.0 | |
| Receiver T 0.90, hi | 2023–24 / 2025–26 | 150 / 101 | 94.0 / 85.1 | | +1.6 ± 1.8 / −7.7 ± 3.4 | |

The QB-floor hi-minus-lo contrast is −6.8 pp (SE about 3.0, t ≈ −2.3). The ratio model has no implied-total term, so pOT is mostly supplying the missing team total. That is a model-gap finding, not an edge against Kalshi asks. The receiver late-half value (−7.7) is a single post-hoc half; CLA-127 already warned that apparent game-tail patterns from one half fail [P].

---

## 7. Protected floors, dependence and timing

### 7.1 *PROT QB floors by ask band [M]

| Series | Ask band | n | Hit | Mean ask | Brier vs ask |
|---|---|---:|---:|---:|---:|
| QB pass YES *PROT | < 85c | 4 | 2 | 78.8 | 0.298 |
| | 85–89c | 6 | 3 | 87.2 | 0.390 |
| | 90–95c | 6 | 4 | 92.0 | 0.290 |
| | ≥ 96c | 1 | 1 | 98.0 | 0.000 |
| QB pass YES, not protected | < 85c / 85–89c / 90–95c | 7 / 6 / 3 | 6 / 5 / 3 | 72.9 / 87.8 / 92.0 | |
| Receiver YES *PROT | < 85c / 85–89c / 90–95c / ≥ 96c | 18 / 13 / 9 / 5 | 10 / 11 / 9 / 5 | 81.2 / 87.2 / 92.3 / 96.8 | |

QB *PROT YES under 96c: **9/16 = 56%** against an ask of about 87%, a 31-point shortfall on a small sample. This matches the cross-sport finding that *PROT YES needs 96c+ (CLA-276, CLA-296, CLA-394 [P]). Passing-TD *PROT 1+ legs went 2/7; they belong to CLA-319's TD-floor analysis [P].

### 7.2 Residual dependence among placed YES legs [M]

Unique pre-game YES legs with an ask (n 260, mean gap −1.7 pp); r = (y − ask)/√(ask(1 − ask)); ratio estimator with cluster SE.

| Pair type | Clusters | Pairs | ρ ± SE |
|---|---:|---:|---:|
| Same player, different leg | 22 | 73 | **0.416 ± 0.146** |
| Same passer, different players | 57 | 402 | 0.205 ± 0.159 |
| Receiver–receiver, different players | 34 | 159 | 0.211 ± 0.178 |
| QB floor with own receiver | 18 | 131 | 0.310 ± 0.289 |
| Opposite teams, same game | 34 | 463 | 0.020 ± 0.060 |

**Why this is an exposure rule and not a hit-rate rule [J]:** with the marginal probabilities fixed, positive dependence *raises* the probability that all legs hit. Stacking does not lower a ticket's hit probability. It concentrates **when** the losses come: one off-target game took down 4 Mahomes legs on 7 ticket-legs, and CLA-312 found one QB cluster on 75–88% of a day's NFL-bearing tickets [P]. That is a wave-variance and pricing question. CLA-282 found that stacked same-player legs cost −3.8 pp in pricing [P]. The leg-level table shows no accuracy gain from removing the stacks: the dropped legs hit 68%, the same as the rest.

### 7.3 Placement timing [M]

| Timing | Unique legs | With ask | Hit (with ask) | Mean ask | Gap |
|---|---:|---:|---:|---:|---:|
| Placed before kickoff | 783 | 458 | 76.9% | 79.5 | −2.6 pp |
| Placed after kickoff | 95 | 87 | 67.8% | 78.9 | **−11.1 pp** |
| Unknown (no placement time) | 581 | 342 | 83.6% | 83.4 | +0.2 pp |

The in-game legs sit on 16 tickets. This repeats CLA-217's finding (66.7% against 87.9% [P]) on a larger, partly overlapping ledger.

---

## 8. Dabble 16-leg relevance

`CLA-217_scripts/shadow_rows_dabble_nfl.jsonl` holds 109 Dabble NFL legs from Oct 29 to Dec 17, of which only **40 are graded** (27 wins) and **none is a passing prop**. Anytime-TD "less" went 9/10, anytime-TD "more" 10/16, receiving "less" 2/6 and rushing "less" 6/8 [M]. Split by QB bucket, no cell has more than 7 legs. **No Dabble rule can be tested here [J].** For 16-leg slips, the only transferable rule is the exposure lint (at most one leg per player and two per passer), because a 16-leg slip pays only if all 16 hit. Positive same-passer dependence slightly helps the all-hit probability, but it concentrates the risk of a void or a bad game.

---

## 9. Boosters (tail totals and spreads)

The placed panel has only 21 game-total legs (NO 6/6, YES 8/10), 24 team-total legs and no NO-Over tail booster with an off-target link worth testing [M]. CLA-312 measured the relevant dependence on the population: **NO Over (close + 17) against a same-game passing floor ρ = −0.080 ± 0.016 (QB) and −0.048 ± 0.011 (receiver)** [P]. Off-target games help the NO-Over booster and hurt the passing floors on the same ticket. The existing lint applies: do not pair a same-game NO-Over booster with a three-leg passing cluster.

---

## 10. Fixes, ranked by evidence

| # | Fix | Evidence | Expected effect | Status |
|---|---|---|---|---|
| F1 | **Keep the *PROT YES ≥ 96c rule for QB passing floors** | 9/16 under 96c vs ask ≈ 87% [M]; cross-sport replication [P] | Removes the worst-calibrated protected legs | Existing rule, re-confirmed |
| F2 | **Never place NFL legs after kickoff** on pre-game tickets | −11.1 pp vs ask on 87 legs [M]; CLA-217 [P] | +11 pp on affected legs | Existing rule (pre-bet audit BLOCK); enforce |
| F3 | **Lint: one leg per player per ticket; at most two QB-linked YES per passer** | ρ same player 0.42 ± 0.15 [M]; 53 tickets with 3+ per passer [M] | Cuts single-game wave exposure; no hit-rate change (dropped legs hit 68%) | Shadow FLAG only |
| F4 | **pOT as a feature in internal QB-floor models** (not a Kalshi veto) | −4.5 ± 2.8 pp in the hi band on the walk-forward QB panel; hi–lo t ≈ −2.3 [M] | Calibration of internal QB floors | Shadow; forward test |
| F5 | **Do not veto on QB accuracy** (receiver, QB, side) | Pre-game hi band hits 85% on receivers; 158 winners lost for 37 misses; 0 flips [M]; CLA-127/217/312 nulls [P] | Avoids discarding winners | Close the topic for Kalshi selection |
| F6 | **Post-mortem tag**: record `ot_realized`, `low_volume`, `int2plus` and `passer_cluster_size` on every graded NFL leg | §3–§4 [M] | Separates accuracy misses from volume misses in future audits | Spec below |

### 10.1 Exact feature definitions

| Feature | Definition | Available |
|---|---|---|
| `inacc8` | Expected starter's CPOE-based inaccuracy over his last 8 games with attempts (CLA-217 `tgp.inacc`; higher = less accurate); `nh = 1` if no window | Strictly before kickoff |
| `def_cpoe8` | Mean primary-passer CPOE allowed by the opponent over its last 8 prior games (≥ 15 attempts) | Strictly before kickoff |
| `itt` | Implied team total from the current line: total/2 + spread/2 for the favourite (closing line in the backtest) | At decision time |
| `p_ot` | σ(−1.365 + 0.111·inacc8 − 0.276·def_cpoe8/5 − 0.331·(itt − 22)/4 − 0.075·nh + 0.074·home), using 2026-fold weights; refit each season on prior seasons | At decision time |
| `ot_band` | hi if p_ot ≥ 0.263, lo if < 0.143, else mid | |
| `ot_realized` (post-mortem only) | Primary passer CPOE ≤ −6.46 with ≥ 15 attempts | After the game |
| `low_volume` (post-mortem only) | Primary passer passing yards < 150 | After the game |
| `passer_cluster_size` | Count of QB-linked YES legs on the ticket with the same game and team | At build time |
| `same_player_legs` | Count of YES legs on the ticket with the same game and player segment | At build time |

Team codes: Kalshi uses `JAC` and `LAR`; nflverse uses `JAX` and `LA`.

### 10.2 Pseudocode (pre-bet lint; shadow)

```
for leg in ticket.legs where leg.ticker startswith "KXNFL":
    tg = team_game[leg.game_id, nflverse(leg.team)]
    leg.p_ot = sigmoid(w · features(tg))            # walk-forward weights
    if leg.family == "qb_pass" and leg.side == "yes" and is_prot(leg) and leg.ask < 0.96:
        status = BLOCK  ("prot_qb_floor_under_96c")      # existing rule
    if count_yes(ticket, game, player(leg)) > 1:
        status = max(status, FLAG) ("same_player_multi_leg")
    if leg is QB-linked YES and count_qb_linked_yes(ticket, game, team) > 2:
        status = max(status, FLAG) ("passer_cluster_over_2")
    if decision_ts > kickoff(leg.game_id):
        status = BLOCK ("placed_in_game")                # existing rule
    write shadow row; action = "none"; p_shift = 0
```

A prototype is in `CLA-406_scripts/qb_offtarget_postmortem_shadow.py`. It has **not been executed**; run its `--selftest` first.

### 10.3 Shadow output schema (one JSONL row per NFL leg)

| Field | Type | Notes |
|---|---|---|
| `schema_version` | int | 1 |
| `feature_set` | str | `qb_offtarget_postmortem_v1` |
| `mode` | str | `shadow` |
| `ticket_id`, `decision_ts`, `leg_index`, `ticker`, `side`, `family`, `game_id`, `team`, `ask` | | as built |
| `p_offtarget` | float or null | null if no team-game row |
| `ot_band` | `hi`/`mid`/`lo`/null | |
| `passer_cluster_size`, `same_player_legs` | int | |
| `audit_status` | `PASS`/`FLAG`/`BLOCK`/`UNVERIFIED` | matches `research/preflight/prebet_audit.py` pillar statuses [P] |
| `shadow_reasons` | list[str] | `prot_qb_floor_under_96c`, `same_player_multi_leg`, `passer_cluster_over_2`, `placed_in_game` |
| `p_shift`, `action` | 0.0, `none` | shadow never alters a ticket |
| Post-mortem fields, filled at grading | `result`, `actual`, `ot_realized`, `low_volume`, `int2plus`, `passer_cpoe`, `passer_yds` | |

### 10.4 Promotion criteria (all required; Blaine's approval required before anything goes live)

1. **F4 (pOT in internal QB floors):** forward-only QB floor candidates from 2027-01-02 onward (Dec 27 and later are sealed for research). The hi-band gap against model p must reach a week-clustered **t ≥ 3.0**, with the same sign in both halves of the forward window and a Brier gain over the incumbent of at least 0.002. At the measured −4.5 pp, the SE has to fall from 2.8 to 1.5. That takes about 117 × (2.8/1.5)² ≈ 410 hi-band floors. The one-rung-per-QB panel yields about 30 a season, so the test needs either every priced rung per QB (several per game) or many seasons. **It cannot promote this season** [J].
2. **F3 (exposure lint):** promotion as a FLAG needs no hit-rate test. Promotion to a hard cap needs evidence that it improves the **wave-level** outcome (for example, the variance of daily P&L at equal expected value) on at least 30 forward NFL slates.
3. **Any accuracy veto:** a forward t ≥ 3.0 on **market-priced** legs (hit − ask), not on model-generated legs. Four briefs have not found a hint of this.
4. Every tested version counts in the multiple-testing ledger (§11). One untouched holdout stays sealed.

---

## 11. Multiple-testing ledger (looks run in this brief) [M]

| Family | Looks |
|---|---:|
| Placed legs, family × side × accuracy bucket | 44 |
| Realized off-target post-mortem cells (descriptive, ex-post) | 24 |
| Off-target forecast: four folds plus five ablations | 9 |
| Placed legs, family × side × pre-game band | 36 |
| Ticket counterfactual rules | 8 |
| Candidate panels (QB floors, three receiver thresholds) × band, plus halves | 18 |
| Dependence pair types | 7 |
| *PROT ask bands | 11 |
| Opponent-band and opponent-realized cuts on side legs | 5 |
| **Total** | **≈ 162** |

At about 162 looks, a single |t| near 2.3 is what chance alone would produce. No result here meets the t ≥ 3.0 promotion bar, and none is put forward for promotion.

---

## 12. Limitations

- **Small, clustered placed sample.** Leg counts look large, but they cluster in a few games: the 260 priced pre-game YES legs come from about 60 passer-games. Every placed-panel estimate is fragile [J].
- **Many asks are missing.** Rows before December often lack `side_ask`; some per-family hit rates mix priced and unpriced legs.
- **Placement time is missing for 86 of 208 tickets**, so 581 legs have unknown timing.
- **Dec 26 games have no realized box line** on disk, so their legs enter the hit-rate tables but not the realized-off-target tables.
- **Realized CPOE is a proxy for off-target throws.** PFR bad-throw and FTN catchable-ball fields are not on disk (CLA-127 [P]). CPOE mixes accuracy with depth and drops.
- **The logistic fit is 250 gradient steps** and not run to convergence. Weights are stable across folds, which is enough for the forecast-skill claims but is not a final model.
- **No direct test against Kalshi combo prices.** The ticket counterfactual counts flips and the multiplier given up, but it does not reprice the tickets.

---

## 13. Reproduction

Everything is in `research/claude_architect/reports/CLA-406_scripts/`: extracts, the walk-forward output (`pot_wf.txt`), the prediction lookups, the README with the programs and joins, and the unexecuted Python prototype. Inputs are read-only JSONL, CSV and JSON. No SQLite database, `-wal` or `-shm` file was opened.
