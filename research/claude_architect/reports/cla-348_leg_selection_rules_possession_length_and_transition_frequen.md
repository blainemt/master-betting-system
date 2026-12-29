# CLA-348 — Leg-selection rules: possession length and transition frequency

Catalog row NCAAB-05 (`research/discovery/niche_micro_stats_catalog.md`). Written 2026-12-27 (PT) by Claude Architect, worker 2.
**Status: research and shadow only.** Nothing here changes a leg probability, a stake, a placer filter or a Dabble slip. No bet was placed, no RFQ was created, no production file was edited, no SQLite file was opened.

Evidence tags: **[M]** measured in this brief, **[C]** carried from an earlier brief (named), **[P]** policy choice, not a measured edge.

---

## 1. What to do

**Do not select, drop, rank or re-price any leg on possession length, transition share or expected pace.** Four briefs have now tested this row against the Kalshi mid and none found a gain. This brief adds 14 walk-forward class cells (all worse than the mid) and shows why: pace is a weak common factor for player legs. The one possession event that does move tails is overtime, and the rules below are built around that and around exposure, not around a pace flag.

### 1.1 Rules

| ID | Rule | Threshold | Basis |
|---|---|---|---|
| R1 | **No pace inclusion, ranking or tie-break.** Pace class, transition class and expected possessions carry `prob_adjustment: 0`. The leg probability stays the Kalshi mid | none | 0 of 14 walk-forward cells beat the mid, all 14 worse (§4.1) [M]; 0 of 114 and 0 of 50 earlier [C: CLA-163, CLA-254] |
| R2 | **No pace veto on `*PROT` YES floors.** No pace class rescues a Protected leg under 96¢ either | none | Protected legs 85.2% vs an 88.9¢ ask; 37 of 37 at 96¢+; classes non-monotone (§4.2) [M] |
| R3 | **Player NO ceilings stay out** (standing order). They are the one player class that moves with the game total. A NO leg Blaine asked for is logged as `OWNER_REQUESTED_NO`, never blocked by this lint | standing | Points NO −2.2 pp per 10 points of total surprise, z −4.4; YES floors −0.3, z −0.6 (§4.5) [M] |
| R4 | **Basketball NO Over booster: distance to the current total.** 25+ points: eligible as a 90%+ leg. 20 to 24.5: WARN. Under 20: not a booster | 25 / 20 points | NO Over at total+25 held 93.0% (NBA, 328 games) and 93.2% (NCAAB, 1,730); at +20, 88.1% and 88.6% (§4.6) [M]; cut-offs [P] |
| R5 | **One same-direction total leg per game per ticket.** A YES Over low rung with a NO Over high rung is allowed; its hit probability is p1 + p2 − 1, not p1 × p2 | same `game_id` and `leg_type` | Placed same-game NCAAB game legs, YES–YES pairs: r 0.80 ± 0.25 (§4.4) [M] |
| R6 | **Booster game.** Put a NO Over booster in a game that has no player points floor on that ticket (WARN). Other floors in the game are logged only | same `game_id` | Points YES floors +1.5 pp per 10 points of total surprise, z 1.5: worth at most about 0.4 pp per pair. Weak [M]; kept as [P], and it agrees with CLA-344 R7 |
| R7 | **Overtime tag (NCAAB, log-only).** `OT_RISK_HI` when the spread is under 3. NCAAB stays off live tickets | spread < 3 | Overtime 10.1% under 3 vs 0.9% at 13+; total 20+ over the close 14.4% vs 10.7%, z 1.8 (§4.6) [M]. No NBA tag: 11 overtime games |
| R8 | **Same-game YES floors on different players count as independent.** No pace haircut, no pace-class adjustment. Planning bound r ≤ 0.03 | — | Pair r 0.002 ± 0.012 (teammates), −0.015 ± 0.010 (opponents); game-level miss dispersion 1.035 (§4.3) [M] |
| R9 | **Game cap per ticket.** Legs from one game ≤ the larger of 3 and 25% of the ticket's legs (base 4 on 500x and 1000x). Player legs from one team ≤ the larger of 2 and 15% | 25% / 15% | Not an accuracy rule: leg hit rate against the ask is flat in the number of same-game legs (§4.7) [M]. Bounds what one game can touch [P] |
| R10 | **One leg per player per ticket** (WARN) | player repeats | Same-player pairs r 0.019 ± 0.009 tracked, 0.094 ± 0.076 placed [M]; cut-off [P] |
| R11 | **Wave cap.** Leg-share dollars on one game ≤ the larger of $10.00 and 25% of the wave | 25% | Dec 1–25: the top game held over 25% of a slate's ticket-legs on 2 of 16 slates; on Dec 27 the top game holds $8.97 of $80.88 (§4.7, §6.3) [M]; cut-off [P], same number as CLA-340 and CLA-344 |
| R12 | **Dabble.** Exactly 16 legs. No pace add or drop. At most 4 legs per game, 2 per team, 1 per player | 4 / 2 / 1 | NBA same-game pair r 0.019 ± 0.033 on 549 pairs; 39 of 44 past slips already held 4 or fewer per game (§4.8) [M]; caps [P] |
| R13 | **Winning side.** No pace or transition rule for picking a side | none | 6 tests on 328 NBA and 2,075 NCAAB games, largest \|z\| 2.0 and in the unintuitive direction (§4.9) [M] |
| R14 | **Post-mortem tags only.** `PACE_SHOCK_ABS` (realised possessions 5+ from expected, centred) and `OVERTIME` | 5 possessions | Game miss score correlates 0.28 with the size of the pace surprise (t 2.7), but that size cannot be predicted before the game (\|r\| ≤ 0.11) (§4.10) [M] |
| R15 | **NFL, NCAAF, NHL, MLB.** No rule from this row. The standing-order checks in the lint apply to every sport | — | Possession length and transition share are basketball quantities |

Standing rules restated because the lint enforces them: Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop; exactly 16 Dabble legs; core six sports only; no NCAAB leg on a live ticket; if a safer rung is at its exposure cap, switch player or game rather than take a tighter rung.

### 1.2 Findings that matter

1. **Pace is a weak common factor.** Realised possessions miss the pre-game expectation by an SD of 4.1 per team (NBA) and 4.6 (NCAAB). That surprise explains 18% of the NBA total's miss against the close and 14% in NCAAB. The closing total predicts realised possessions better than this feed does (r 0.51 vs 0.46 NBA; 0.58 vs 0.55 NCAAB) [M].
2. **Knowing the pace in advance would not have helped.** Regressing leg results on the *realised* pace surprise gives no class with \|z\| above 1.6 across 16 cells (10,283 legs, 88 games). On 85¢+ YES floors the slopes are mixed in sign (points +0.7 pp per SD of surprise, threes −3.3) and none is distinguishable from zero [M].
3. **Same-game player legs behave independently against the mid.** Seven pair classes, 182,000 pairs: every correlation is inside ±0.02. Removing the pace component changes none by more than 0.002. Fast and slow games look the same [M].
4. **Overtime is the possession tail.** It adds about 7 possessions per team. In NCAAB, overtime games are 5.6% of games and 30% of totals that finish 25+ over the close (35 of 117). In the NBA it is 2 of 23 [M].
5. **Real tickets hold 38 to 129 legs.** The Dec 27 receipts (28 tickets, $80.88) put 10 of 12 NBA games on every ticket. A cap written as "3 legs per game" cannot be applied to them, so R9 and R11 are written as shares [M].

### 1.3 What the data does not support

- A pace or transition veto on any floor. The weakest cell (fast-pace games, 85¢+ YES floors) is −2.6 pp against the ask on 17 games, z −1.3.
- A fatter upper tail in high-transition games. NBA: 18.0% vs 11.3% at 20+ over the close, z 1.3. NCAAB, with six times the games: 10.9% vs 11.7%.
- Any link between pace mismatch and the size of the pace surprise, so no "pace uncertainty" flag.
- A game-level accuracy penalty for stacking. Hit rate against the ask is flat from 1 to 4+ same-game legs.
- A forward confirmation. No graded slate is newer than those CLA-253 and CLA-254 already used. Results from Dec 27 onward are sealed and were not read.

---

## 2. Scope, data and method

**Sports.** NBA (live-eligible) and NCAAB (research only; excluded from live tickets by standing order). The other four core sports have no possession-length quantity in this row.

**Tools.** Inline single-line `jq`. Python is refused in this runner. A Python port exists in the scripts folder and was never executed (§7.4).

**Holdout.** No outcome dated Dec 27 or later was read. Dec 27 files were used for pre-game fields only: the CLA-253 feed rows built at 7:50 AM PT and the 28 receipts' pre-game quotes. The pool file was opened once to read its field names; no price from it is used.

| Source | Content | Used for | Newest outcome |
|---|---|---|---|
| `CLA-253_scripts/pm253.jsonl` | 13,174 tracked NBA legs with pre-game features, realised possessions, overtime; 10,283 on 88 games with a summary | §4.3–4.5, 4.10 | Dec 25 |
| `CLA-253_scripts/legs253.jsonl` | same legs with as-of pace and transition percentiles; 351 `*PROT` | §4.1, 4.2 | Dec 25 |
| `CLA-253_scripts/stage_a_nba.jsonl`, `stage_b_nba.jsonl` | 344 NBA games: possessions, as-of expectations, closing total and spread | §4.6, 4.9, 4.10 | Dec 25 |
| `CLA-253_scripts/stage_b_ncaab.jsonl` + `CLA-344_scripts/g344.jsonl` | 1,730 lined D1 games with overtime flag; 2,075 with a spread | §4.6, 4.9, 4.10 | Dec 23 |
| `CLA-163_scripts/nba_gf163.jsonl` | overtime flag for 266 NBA games | §4.6 | Dec 25 |
| `research/loss_autopsy/legs_all.jsonl` | 8,194 priced ticket-legs on 215 placed tickets, 16 slates | §4.4, 4.7 | Dec 25 |
| `CLA-055_scripts/legs_graded.jsonl` | 537 unique graded Dabble legs on 44 slips | §4.8 | Dec 11 |
| `CLA-253_scripts/shadow_poss_nba_2026-12-27.jsonl`, `…ncaab_2026-12-28.jsonl` | pre-game feed rows | §6, stage S1 | none |
| `data/real_bets/2026-12-27_*.json` | 28 receipts, pre-game quotes | §6.3 | none |

**Method.**
- Features are as-of: CLA-253 stage B updates team state only after a slate is emitted. Class cuts use the as-of percentile of the game against earlier games, so they are walk-forward by construction.
- Leg residual = result − mid, where mid = (ask + bid) / 2 at the last tracked pre-game quote. Quotes wider than 5¢ are dropped.
- Standard errors are clustered by game (by date for walk-forward Brier changes, by slate for the cross-game control). A team-level feature has one value per game, so leg counts overstate evidence; game counts are shown.
- Pair correlation: standardised residual u = (result − mid) / √(mid(1 − mid)); the mean of u_i·u_j over pairs in a game is the correlation estimate. One leg per player, market and side (the highest ask between 80¢ and 97¢).
- Walk-forward class test: for each slate from the fifth onward, the class offset is the shrunk mean of (result − mid) on earlier slates, n / (n + 200). The test is the Brier score of mid + offset against the Brier score of the mid on that slate.

---

## 3. Feature definitions

All from ESPN play-by-play as rebuilt in CLA-253 stage A (parity with CLA-163 on 688 team-games).

| Field | Definition |
|---|---|
| Possession | A change of the team with the ball, split on made shots, defensive rebounds, turnovers and period ends. NBA mean 98.7 per team in regulation, NCAAB 68.4 |
| `apl` | Possession seconds ÷ timed possessions. NBA 14.46 s, NCAAB 16.0 s |
| Transition possession | Starts with a defensive rebound or steal; first shot, foul or turnover within 8 s (NBA) or 10 s (NCAAB). 15.9% of NBA possessions |
| `apl_g`, `tr_g` | Expected game possession length and summed transition share: own offence + opponent defence − league, both sides, shrunk rates from strictly earlier slates |
| `poss_exp` | Regulation seconds ÷ `apl_g`, per team. Runs about 2 low in the NBA; rank with it, do not use the level |
| `apl_g_pct`, `tr_g_pct` | As-of percentile of the game against all earlier games |
| **`pace_class`** | FAST if `apl_g_pct` < 1/3, SLOW if > 2/3, else MID; NA without history |
| **`transition_class`** | LO if `tr_g_pct` < 1/3, HI if > 2/3, else MID |
| **`ot_risk`** | NCAAB: HI if \|spread\| < 3, LO if ≥ 13, else MID. NBA: BASE |
| Pace surprise | Realised possessions − `poss_exp`, centred on its sample mean. Post-mortem only |
| Total surprise | Final total − closing total |
| Booster distance | NO Over strike − current game total (leg `close`, else the feed row's total) |

Reliability, for reference: team possession length 0.88 split-half, transition share 0.60, player transition scoring share 0.40 [C: CLA-163].

---

## 4. Results

### 4.1 Walk-forward class table: YES floors [M]

Tracked NBA YES legs, Dec 3–25, ask at or above the floor shown. "WF ΔBrier" is the Brier score of mid + class offset minus the Brier score of the mid, ×10⁴; positive means the class offset made the forecast worse.

| Population | Class | Legs | Games | Hit % | Mid % | Ask % | Hit − ask (pp) | z | Brier (mid) | WF legs | WF ΔBrier | WF z |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Ask ≥ 85¢ | all | 1,894 | 111 | 90.0 | 89.1 | 90.0 | −0.0 | −0.03 | 0.0895 | 1,665 | +3.5 | 1.48 |
| | pace FAST | 262 | 17 | 87.8 | 89.5 | 90.4 | −2.6 | −1.29 | 0.1069 | 224 | +4.0 | 0.73 |
| | pace MID | 716 | 43 | 90.2 | 89.2 | 90.0 | +0.2 | 0.14 | 0.0869 | 620 | +2.9 | 0.49 |
| | pace SLOW | 916 | 51 | 90.4 | 89.0 | 89.9 | +0.5 | 0.53 | 0.0866 | 821 | +2.0 | 0.68 |
| | transition LO | 803 | 45 | 90.4 | 89.0 | 89.8 | +0.6 | 0.50 | 0.0866 | 682 | +1.5 | 0.43 |
| | transition MID | 632 | 38 | 88.8 | 89.1 | 90.0 | −1.2 | −0.84 | 0.0990 | 579 | +3.5 | 1.55 |
| | transition HI | 459 | 28 | 90.8 | 89.4 | 90.3 | +0.5 | 0.38 | 0.0815 | 404 | +2.6 | 1.73 |
| Ask ≥ 90¢ | all | 1,020 | 111 | 91.6 | 91.6 | 92.5 | −0.9 | −0.94 | 0.0768 | 908 | +1.4 | 1.63 |
| | pace FAST | 145 | 17 | 89.7 | 92.1 | 93.0 | −3.3 | −1.25 | 0.0935 | 121 | +2.2 | 0.41 |
| | pace MID | 393 | 43 | 91.9 | 91.7 | 92.6 | −0.7 | −0.40 | 0.0739 | 350 | +2.2 | 1.10 |
| | pace SLOW | 482 | 51 | 91.9 | 91.5 | 92.3 | −0.4 | −0.31 | 0.0742 | 437 | +2.4 | 1.28 |
| | transition LO | 433 | 45 | 91.7 | 91.4 | 92.2 | −0.5 | −0.35 | 0.0765 | 375 | +2.1 | 1.98 |
| | transition MID | 340 | 38 | 90.0 | 91.7 | 92.5 | −2.5 | −1.29 | 0.0892 | 319 | +0.8 | 0.28 |
| | transition HI | 247 | 28 | 93.5 | 92.1 | 93.0 | +0.5 | 0.28 | 0.0604 | 214 | +1.4 | 1.18 |

Calibration: the mid is within 1 pp of the hit rate at 85¢+ (89.1 vs 90.0) and exact at 90¢+ (91.6 vs 91.6). All 14 class offsets raise the Brier score. No class clears its ask by 1 pp. This is the basis for R1.

### 4.2 Protected legs by class [M]

351 `*PROT` YES legs on 29 games (ask only; these rows carry no bid).

| Class | Legs | Games | Hit % | Ask % | Hit − ask (pp) | z | Legs at 96¢+ | Hit at 96¢+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 351 | 29 | 85.2 | 88.9 | −3.7 | −1.75 | 37 | 37 of 37 |
| pace FAST | 65 | 4 | 89.2 | 86.1 | +3.1 | 1.14 | 4 | 4 of 4 |
| pace MID | 195 | 17 | 83.1 | 89.3 | −6.2 | −2.29 | 19 | 19 of 19 |
| pace SLOW | 91 | 8 | 86.8 | 90.2 | −3.4 | −0.91 | 14 | 14 of 14 |
| transition LO | 61 | 7 | 91.8 | 91.1 | +0.7 | 0.16 | 11 | 11 of 11 |
| transition MID | 191 | 12 | 82.2 | 87.7 | −5.5 | −1.72 | 14 | 14 of 14 |
| transition HI | 99 | 10 | 86.9 | 89.9 | −3.0 | −1.13 | 12 | 12 of 12 |

The worst cell is the middle class on both axes, which no pace mechanism predicts. The shortfall is the known one for Protected legs under 96¢ [C: CLA-210, CLA-276], not a pace effect. Basis for R2.

### 4.3 Same-game dependence of tracked legs [M]

5,623 legs (one per player, market and side; ask 80–97¢), 88 games. Mean u 0.016, variance 0.957, so the mid is a fair centre for this test.

| Pair class | Games | Pairs | r | SE | r with pace surprise removed |
|---|---:|---:|---:|---:|---:|
| YES–YES, teammates | 88 | 10,308 | 0.002 | 0.012 | 0.001 |
| YES–YES, opponents | 88 | 12,345 | −0.015 | 0.010 | −0.015 |
| NO–NO, teammates | 88 | 31,140 | 0.003 | 0.006 | 0.002 |
| NO–NO, opponents | 88 | 35,663 | −0.008 | 0.007 | −0.008 |
| YES–NO, teammates | 88 | 35,913 | 0.015 | 0.007 | 0.015 |
| YES–NO, opponents | 88 | 42,070 | −0.002 | 0.006 | −0.002 |
| Same player, two markets | 88 | 14,193 | 0.019 | 0.009 | 0.018 |
| Control: YES–YES, different games, same slate | 15 slates | 189,134 | 0.002 | 0.003 | — |

By expected pace (thirds of `poss_exp`): slow third, 29 games, teammates 0.005 ± 0.018 and opponents 0.008 ± 0.018; fast third, 30 games, −0.005 ± 0.024 and −0.017 ± 0.015.

Game-level check on YES floors at 85¢+ (1,518 legs, 17.3 per game): 151 misses against 170.2 expected at the mid. Variance of misses per game ÷ binomial variance = **1.035**. With 17 legs a game, a pair correlation of 0.03 would give 1.48.

Basis for R8. The upper 95% bound for teammates' YES floors is 0.026, hence the planning value 0.03.

### 4.4 Same-game dependence of placed legs [M]

Unique placed legs from `legs_all.jsonl`, residual against the ask, centred by sport.

| Sport | Legs | Games | YES–YES r | NO–NO r | YES–NO r | Same player r |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 3,006 | 132 | 0.043 ± 0.032 (10,984 pairs) | 0.015 ± 0.009 | −0.002 ± 0.012 | 0.094 ± 0.076 (821) |
| NHL | 763 | 59 | 0.025 ± 0.203 (42) | 0.045 ± 0.016 | −0.112 ± 0.080 | −0.135 ± 0.150 (18) |
| NFL | 220 | 6 | 0.474 ± 0.249 (545, 5 games) | 0.004 ± 0.012 | 0.031 ± 0.039 | 0.113 (184, 2 games) |
| NCAAB | 634 | 185 | **0.797 ± 0.246** (382, 86 games) | 0.168 ± 0.068 | −0.131 ± 0.061 | none |

The NBA row agrees with §4.3. The NCAAB legs are game legs (totals, spreads, moneylines), and two YES rungs of one game are close to one event. That is the measured basis for R5. The NFL figure rests on five games and is noted, not used.

### 4.5 Do player legs move with pace or with the total? [M]

**Realised pace surprise** (legs at 85¢+, non-overtime games, 86 games; pp of hit rate per SD of surprise, SD 3.6 possessions):

| Market | YES legs | Slope | z | NO legs | Slope | z |
|---|---:|---:|---:|---:|---:|---:|
| Points | 299 | +0.7 | 0.38 | 908 | −0.1 | −0.15 |
| Rebounds | 575 | +0.3 | 0.38 | 863 | −0.6 | −0.65 |
| Assists | 352 | −2.0 | −1.51 | 744 | −0.8 | −0.88 |
| Threes | 290 | −3.3 | −1.50 | 1,001 | −0.4 | −0.52 |

The eight all-ask cells are no stronger (largest \|z\| 1.46).

**Total surprise** (legs at 85¢+, 88 games; pp per 10 points of final total minus close):

| Class | Legs | Slope | z | Residual, games ≥ +15 (18) | Residual, games ≤ −15 (15) |
|---|---:|---:|---:|---:|---:|
| All YES | 1,541 | −0.3 | −0.56 | +1.1 | +2.4 |
| All NO | 3,574 | −0.9 | −3.17 | −1.6 | +2.6 |
| Points NO | 922 | **−2.2** | **−4.43** | −3.5 | +5.0 |
| Assists NO | 756 | −1.1 | −1.99 | −4.7 | +1.9 |
| Points YES | 303 | +1.5 | 1.51 | +3.4 | −2.4 |
| Rebounds YES | 584 | −0.9 | −1.47 | −0.1 | +4.2 |
| Assists YES | 358 | −0.4 | −0.50 | +1.1 | +1.6 |
| Threes YES | 296 | −0.9 | −1.09 | +0.8 | +4.7 |
| Rebounds NO | 875 | +0.3 | 0.58 | +1.8 | +1.7 |
| Threes NO | 1,021 | −0.6 | −1.03 | −0.4 | +1.7 |

Player NO ceilings on points are tied to the game total; YES floors are not. That supports the standing ban (R3) and sets the size of R6: a points floor at 90% paired with a NO Over at 93% in one game loses at most about 0.4 pp of joint probability.

### 4.6 Pace, overtime and total tails [M]

| | NBA | NCAAB |
|---|---:|---:|
| Lined games with as-of features | 328 | 1,730 |
| Overtime games | 11 of 266 with a flag (4.1%) | 97 (5.6%) |
| Possessions per team, non-overtime: mean, SD | 98.7, 4.58 | 68.4, 5.31 |
| r(expected, realised possessions) | 0.456 | 0.551 |
| r(closing total, realised possessions) | 0.509 | 0.579 |
| Pace surprise SD | 4.08 | 4.57 |
| Total surprise SD | 17.06 | 15.88 |
| r(pace surprise, total surprise); share of variance | 0.419; 17.6% | 0.374; 14.0% |
| Points per possession of surprise | 1.75 | 1.30 |
| Overtime: mean pace surprise; mean total surprise | +7.1; +14.0 | +6.7; +19.5 |
| Total ≥ close + 15 | 72 (22.0%), 3 in overtime | 307 (17.7%), 53 in overtime |
| Total ≥ close + 20 | 39 (11.9%), 3 | 198 (11.4%), 46 |
| Total ≥ close + 25 | 23 (7.0%), 2 | 117 (6.8%), 35 |

The 62 NBA games without an overtime flag are counted as non-overtime.

In NCAAB, 36.1% of overtime games finish 25+ over the close (35 of 97) against 5.0% of the rest (82 of 1,633).

By as-of class (share of games 20+ over the close):

| Class | NBA games | NBA SD | NBA ≥ +20 | NCAAB games | NCAAB SD | NCAAB ≥ +20 | NCAAB overtime |
|---|---:|---:|---:|---:|---:|---:|---:|
| pace FAST | 58 | 15.8 | 6.9% | 476 | 17.4 | 11.1% | 6.3% |
| pace MID | 91 | 18.2 | 16.5% | 549 | 16.6 | 12.9% | 4.4% |
| pace SLOW | 143 | 17.4 | 12.6% | 704 | 16.6 | 10.5% | 6.1% |
| transition LO | 125 | 16.6 | 11.2% | 685 | 16.3 | 11.7% | 6.0% |
| transition MID | 106 | 17.2 | 11.3% | 558 | 17.3 | 11.6% | 5.0% |
| transition HI | 61 | 19.0 | 18.0% | 486 | 17.1 | 10.9% | 5.8% |

The NBA high-transition lean (18.0% vs 11.3%, z 1.3) is absent in NCAAB. No class rule.

NCAAB overtime and tails by closing spread (1,724 games with a spread):

| Spread | Games | Overtime | ≥ +20 | ≥ +25 | ≥ +25 without overtime |
|---|---:|---:|---:|---:|---:|
| under 3 | 368 | 37 (10.1%) | 53 (14.4%) | 31 (8.4%) | 17 |
| 3 to 6.5 | 473 | 39 (8.2%) | 49 (10.4%) | 30 (6.3%) | 16 |
| 7 to 12.5 | 352 | 16 (4.5%) | 39 (11.1%) | 26 (7.4%) | 19 |
| 13 and up | 531 | 5 (0.9%) | 57 (10.7%) | 30 (5.6%) | 30 |

Under 3 against the rest at +20: 14.4% vs 10.7%, z 1.8. In sample, on box scores, not against a Kalshi quote: a log-only tag (R7). NBA overtime by spread is 2 of 96, 7 of 81 and 2 of 89: no pattern.

Reference hit rates for a NO Over leg (R4): NBA 78.0% at close + 15, 88.1% at + 20, 93.0% at + 25; NCAAB 82.3%, 88.6%, 93.2%.

### 4.7 Placed tickets: stacking and exposure [M]

Leg hit rate against the ask, by how many legs of the same game sat on the ticket (215 tickets, Dec 1–25):

| Same-game legs on the ticket | Ticket-legs | Unique legs | Games | Hit % | Ask % | Hit − ask (pp) | SE |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 1,144 | 814 | 299 | 81.6 | 84.2 | −2.6 | 2.0 |
| 2 | 1,146 | 779 | 216 | 82.5 | 83.5 | −1.0 | 2.1 |
| 3 | 552 | 479 | 97 | 87.7 | 87.5 | +0.2 | 1.9 |
| 4 or more | 5,352 | 3,086 | 137 | 87.0 | 88.6 | −1.6 | 1.1 |
| NBA only: 1 / 2 / 3 / 4+ | 215 / 426 / 384 / 3,840 | | | | | +0.3 / −3.2 / −1.4 / −1.6 | 2.8 / 3.4 / 1.8 / 1.1 |

No gradient. (The SE column uses uncentred per-game sums, so it is slightly wide.) 157 of the 215 tickets held four or more legs from one game and averaged 44.8 legs. One ticket had every leg hit, against 6.9 expected from the product of asks.

Across a slate, the most-used game sat on 78% to 100% of that slate's tickets (100% on 10 of 16 slates). Its share of the slate's ticket-legs ran from 4% to 43% and passed 25% twice: Dec 22 (43%, 4 tickets) and Dec 25 (26%, 25 tickets). Basis for the share form of R9 and R11.

### 4.8 Dabble [M]

537 unique graded legs on 44 slips (Nov 28–Dec 11): NBA 235 legs, 61.7% hit against 62.4% stated; NHL 262, 61.8% against 66.8%; NFL 40.

- Most legs from one game on a slip: 2 on 15 slips, 3 on 13, 4 on 11, 5 or more on 5 (up to 9).
- Same-game pair correlation: NBA 0.019 ± 0.033 (549 pairs, 49 games); NHL 0.097 ± 0.077 (375 pairs); NFL 0.031 ± 0.112 (47 pairs).
- Pace features on Dabble NBA legs: every slope inside one SE on 295 legs [C: CLA-163 §7.7].

No pace rule for Dabble. The caps in R12 are exposure policy.

### 4.9 Winning side [M]

Final margin regressed on the closing spread plus one feature (points per SD of the feature):

| Feature (home minus away) | NBA, 328 games | z | NCAAB, 2,075 games | z |
|---|---:|---:|---:|---:|
| Expected transition share | −0.86 | −1.14 | +0.36 | 1.43 |
| Expected possession length | +0.08 | 0.12 | −0.33 | −1.28 |
| Transition offence rate | −1.56 | −2.01 | +0.08 | 0.31 |

One of six reaches \|z\| 2.0, with the sign against the usual story and no NCAAB echo. No side rule (R13).

### 4.10 Post-mortem attribution [M]

Game miss score z = (misses − expected) / √variance on YES floors at 85¢+, 88 games:

| Correlate | r | t |
|---|---:|---:|
| Pace surprise (signed) | 0.134 | 1.3 |
| Size of pace surprise | 0.282 | 2.7 |
| Total surprise | 0.082 | 0.8 |
| Final margin (absolute) | 0.192 | 1.8 |

Six of the eight worst games had a pace surprise of 5+ possessions in either direction. Margin 20+: 28 misses against 23.0 expected on 213 legs; 10–19: 61 against 71.7; under 10: 62 against 75.5.

Can the size of the surprise be seen coming? Correlation of \|surprise\| with the pace-style gap between the teams, the spread, the total, summed transition and expected possessions: NBA −0.07, 0.01, 0.04, 0.04, 0.08; NCAAB −0.01, −0.03, 0.05, 0.08, 0.11. No. The tag is for explaining a loss afterwards (R14); four correlations were tried, so the 0.28 is a lead, not a finding.

---

## 5. Rules by product

### 5.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

| Step | Rule |
|---|---|
| Leg probability | The mid. Pace fields are logged with `prob_adjustment: 0` (R1) |
| `*PROT` YES floors | Mandatory `*PROT`; no pace inclusion or veto (R2). The 96¢ finding of earlier briefs stands on its own |
| Player NO legs | Not built by the engine. Owner-requested ones pass with an INFO line (R3) |
| NO Over boosters | Distance 25+ (R4); one same-direction total leg per game (R5); in a game without a points floor on that ticket (R6) |
| Rung at its cap | Switch game or player. Never step to a rung closer to the line: a booster at distance 22 in the same game is a WARN, a 25+ rung in another game is not |
| Per ticket | Game ≤ max(3, 25% of legs), base 4 on 500x and 1000x; team ≤ max(2, 15%); one leg per player (R9, R10) |
| Per wave | Leg-share dollars on one game ≤ max($10.00, 25% of the wave) (R11) |
| Ticket probability | Product of mids. No same-game haircut for different players (R8) |

Multiplier efficiency: because same-game player legs are independent against the mid, a second leg from a game adds the same true hit cost as a leg from another game. Whether the quote treats it the same is a pricing question this brief did not measure; CLA-175 and CLA-268 found that same-game legs cost price, not accuracy [C]. So prefer the cross-game leg when both are on offer at the same mid.

### 5.2 Dabble 16-leg slips

Exactly 16 legs. No leg enters or leaves on pace. At most 4 per game, 2 per team, 1 per player. With 16 legs and a 4-per-game cap the slip needs at least 4 games; on a shorter slate fill from another core sport rather than break the cap. A flagged leg is never a reason to shorten a slip.

### 5.3 Protected star floors and right-tail breakouts

- Star floors: no pace gate. The realised-pace slope on points floors is +0.7 pp per SD (z 0.4).
- Right tail: this brief ran no new breakout test. The three transition flags of CLA-254 (including the NO ceiling on transition-dependent scorers) hit below their ask on unseen slates [C]. Overtime is the only possession event with a measured tail effect, and it is not predictable for the NBA here.

### 5.4 Pre-bet audit and post-mortem

- Pre-bet: run S1 then S2 (§7). BLOCK lines are standing-order breaches, same-direction total rungs, or a booster under 20 points. WARN and INFO never stop a ticket.
- Post-mortem: tag each graded game with the pace surprise, overtime and final margin; tag each missed leg `MISS_IN_PACE_SHOCK_GAME` when the surprise is 5+. Keep the tag out of any selection rule.

---

## 6. Worked examples

### 6.1 Dec 27 NBA slate, pre-game tags (S1 output, no outcomes)

| Game | Total | Spread | `poss_exp` | Pace | Transition | Booster needs (R4) |
|---|---:|---:|---:|---|---|---:|
| OKC at HOU | 218.5 | −16.5 | 97.4 | SLOW | LO | 243.5+ |
| WSH at CLE | 228.5 | −11.5 | 99.5 | MID | MID | 253.5+ |
| CHA at MIA | 219.5 | −9.5 | 97.4 | SLOW | MID | 244.5+ |
| BKN at NY | 213.5 | −11.5 | 95.2 | SLOW | LO | 238.5+ |
| MIL at ORL | 220.5 | −7.5 | 98.6 | SLOW | MID | 245.5+ |
| UTAH at SAC | 234.5 | +2.5 | 102.0 | FAST | HI | 259.5+ |
| POR at DET | 217.5 | −3.5 | 98.2 | SLOW | HI | 242.5+ |
| ATL at SA | 220.5 | −5.5 | 100.2 | MID | HI | 245.5+ |
| IND at DEN | 232.5 | −9.5 | 100.8 | MID | MID | 257.5+ |
| MIN at GS | 226.5 | +1.5 | 101.0 | FAST | MID | 251.5+ |
| PHI at LAC | 221.5 | +8.5 | 99.4 | MID | HI | 246.5+ |
| MEM at LAL | 221.5 | −2.5 | 99.8 | MID | HI | 246.5+ |

Totals are the feed's snapshot from 7:50 AM PT. Eleven of the twelve rows are `OK_STALE` (no NBA summaries on disk for Dec 22–24 or Dec 26). Reading it: UTAH at SAC is the fast, high-transition game. Under R1 that changes nothing for its floors; under R4 its NO Over rung must sit at 259.5 or higher.

### 6.2 A six-leg 100x ticket at $2.50 (fixture; prices made up for the test)

Five `*PROT` YES floors in five games (mids 0.965, 0.962, 0.968, 0.970, 0.961) plus NO Over 244.5 on POR at DET (total 217.5, distance 27, mid 0.94).

- Product of mids 0.7874. Verdict PASS (fixture T01).
- Move the booster into MIL at ORL, where the ticket holds a points floor: WARN `PT_BOOSTER_WITH_POINTS_FLOOR` (T07). Fix: put it back in a game with no points floor.
- Use the 239.5 rung (distance 22) because 244.5 is capped: WARN `PT_BOOSTER_DISTANCE` (T06). Fix: a 25+ rung in another game.
- Add a second NO Over rung of the same game: BLOCK `PT_TOTAL_RUNGS_SAME_GAME` (T04).
- Add YES Over 197.5 at 0.94 beside NO Over 244.5 at 0.94: allowed (T20). Joint probability 0.94 + 0.94 − 1 = 0.88; the product 0.8836 overstates it by 0.4 pp.

Independence arithmetic for R8: two YES floors at 0.92 from one game have joint probability 0.8464 if independent and 0.8486 at the planning bound r = 0.03 (0.8464 + 0.03 × 0.92 × 0.08). Eight floors at 0.96 from one game: 0.7214 all hit, so that game alone ends the ticket 27.9% of the time. That number, not a correlation, is what R9 limits.

### 6.3 Dec 27 receipts through the lint (pre-game quotes only)

28 tickets, $80.88 staked, 2,085 ticket-legs, 38 to 129 legs per ticket, 11 to 20 games per ticket.

| Measure | Value |
|---|---|
| Verdicts | 15 PASS, 13 WARN, 0 BLOCK |
| `PT_PLAYER_DUP` | 10 tickets (2 to 18 players with two or more legs) |
| `PT_BOOSTER_DISTANCE` WARN | 4 tickets (the NO90 ladder), 2 NO Over legs each: 23 over the feed total on UTAH at SAC, 24 on IND at DEN |
| `PT_BOOSTER_WITH_POINTS_FLOOR` | 1 ticket |
| `OWNER_REQUESTED_NO` (INFO) | 180 legs on 4 tickets |
| `PT_GAME_CAP`, `PT_TEAM_CAP`, `PROT_REQUIRED`, `PT_TOTAL_RUNGS_SAME_GAME` | 0 |
| Most legs from one game on a ticket | 5 to 17; share of the ticket 9.7% to 17.0% (cap 25%) |
| Top game's share of a ticket's miss risk | 9.6% to 16.9% |
| Games on all 28 tickets | 10 of 12 NBA games |
| Wave, leg-share dollars | UTAH at SAC $8.97 (11.1%), POR at DET $7.99, WSH at CLE $7.35, BKN at NY $7.26; cap $20.22; none over |

The booster distances use the 7:50 AM feed total, not the total at placement, so those four WARN lines are approximate.

Not checked by this replay (lint gaps D3 and D5, §7.4): team-total, spread and period legs get no rung test, and 341 of the 1,396 player floors carry no team, so the team cap skipped them. Counted directly from the receipts: 9 tickets hold two YES team-total legs in one game and 3 hold two NO team-total legs (the adapter does not carry the team, so two rungs of one team cannot be told from one rung on each team); no ticket holds two spread legs or two game-total legs of one direction in a game.

The receipts' own `prebet_audit_verdict` reads BLOCK on all 28; that is the existing audit, not this lint [C: CLA-297].

### 6.4 Dabble

Fixture T15: 16 legs over 6 games, at most 3 per game and 2 per team: PASS. T16: the same 16 legs over 3 games (6, 5, 5): WARN on all three games and three teams. T14: 15 legs: BLOCK `DABBLE_NOT_16`.

---

## 7. Prototype

### 7.1 Stages

| Stage | Input | Output | Run here |
|---|---|---|---|
| S1 game tagger | CLA-253 `cla253.poss.v1` game rows | `cla348.legrules.v1`, one row per game | Yes: 12 NBA games (Dec 27) and 36 NCAAB games (Dec 28) |
| R1 receipts adapter | S1 rows + receipts | lint input keyed by Kalshi game key | Yes: 28 Dec 27 receipts, all 12 NBA games matched |
| S2 ticket and wave lint (v2) | `{games, tickets}` | `cla348.ticketlint.v2` rows and one `cla348.wavelint.v2` row | Yes: 22 fixture tickets (7 BLOCK, 6 WARN, 9 PASS; every code fired) and the 28 receipts |
| Post-mortem game row | CLA-253 post-mortem rows + scores | `cla348.pm.v1` | Aggregation ran as pass p11; no stage file writes the schema yet |

### 7.2 Pseudocode

```
tag_game(row):                       # row = cla253.poss.v1, home side
    pace  = NA if apl_g_pct is null else FAST if < 1/3 else SLOW if > 2/3 else MID
    trans = NA if tr_g_pct  is null else LO   if < 1/3 else HI   if > 2/3 else MID
    ot    = NA if spread is null
            else (HI if |spread| < 3 else LO if |spread| >= 13 else MID) if sport == NCAAB
            else BASE
    return {pace_class, transition_class, ot_risk, no_over_ref[sport],
            prob_adjustment: 0, live_ok: sport != NCAAB}

lint_ticket(t, games):
    n     = len(t.legs)
    gcap  = max(4 if t.mode == dabble or t.rung >= 500 else 3, floor(0.25 * n))
    tcap  = max(2, floor(0.15 * n))
    BLOCK  sport not in core six
    BLOCK  NCAAB leg on a kalshi ticket unless t.shadow
    BLOCK  kalshi player_floor without protected
    BLOCK  kalshi player_ceiling          (INFO OWNER_REQUESTED_NO if leg.owner_requested)
    BLOCK  dabble and n != 16
    BLOCK  two total legs with the same game and the same leg_type
    INFO   total legs of both directions in one game (joint = p1 + p2 - 1)
    for each basketball total_no_over leg:
        d = thr - (leg.close or games[game].feat.total)
        BLOCK if d < 20; WARN if d < 25
        WARN if the ticket has a points floor in that game; INFO if any other floor
        INFO if games[game].ot_risk == HI
    WARN   legs in one game > gcap; player legs of one team in one game > tcap
    WARN   a player appears twice
    INFO   leg in a FAST/SLOW or HI/LO game; leg with no feed row
    verdict = BLOCK if any BLOCK else WARN if any WARN else PASS
    return verdict, findings, product of mids, top-game leg share and risk share

lint_wave(kalshi tickets):
    W   = sum of stakes
    cap = max(0.25 * W, 10.00)
    for each game: dollars_leg_share = sum(stake * legs in game / legs on ticket)
    over_cap = games with dollars_leg_share > cap
```

### 7.3 Shadow-output schema

`cla348.legrules.v1`, one row per game:

| Field | Type | Note |
|---|---|---|
| `sport`, `slate`, `game_id`, `tip_utc`, `home`, `away` | string | ESPN ids; the adapter adds a Kalshi `game_id` and keeps `espn_id` |
| `source_status`, `leak_ok` | string, bool | passed through from CLA-253 (`OK`, `OK_STALE`, `NO_HISTORY`) |
| `shadow_only`, `prob_adjustment`, `live_ok` | true, 0, bool | `live_ok` is false for NCAAB |
| `feat` | object | `poss_exp`, `apl_g`, `tr_g`, `apl_g_pct`, `tr_g_pct`, `total`, `spread` |
| `pace_class`, `transition_class`, `ot_risk` | string | §3 |
| `no_over_ref` | object | `n_games`, `hit_at_close_plus_15/20/25` for the sport |
| `tags` | object | `yes_floor: NO_ACTION`, `no_over_tail: DISTANCE_AND_OT_ONLY`, `side: NO_ACTION`, `dabble: NO_ACTION` |
| `consumer` | object | `parlay_builder: ignore`, `dabble_builder: ignore`, `prebet_audit: log`, `postmortem: tag` |

`cla348.ticketlint.v2`, one row per ticket: `ticket_id`, `mode`, `rung`, `stake` (dollars), `n_legs`, `n_games`, `max_legs_one_game`, `game_cap`, `team_cap`, `top_game_leg_share`, `top_game_risk_share` (share of Σ −ln mid), `n_boosters`, `p_mid_product`, `prob_adjustment` (0), `verdict`, `findings[{code, severity, leg_idx, game_id, …}]`.

`cla348.wavelint.v2`, one row: `wave_dollars`, `n_tickets`, `game_cap_dollars`, `exposure[{game_id, dollars_touching, dollars_leg_share, tickets, share_leg}]`, `over_cap[]`, `verdicts{}`.

`cla348.pm.v1` (specified, not yet written by a stage): `slate`, `game_id`, `n_yes_floor_legs`, `misses`, `expected_misses`, `miss_z`, `pace_surprise`, `overtime`, `total_surprise`, `final_margin`, `tags[]`.

Lint input leg: `sport`, `game_id`, `leg_type` (`player_floor`, `player_ceiling`, `total_no_over`, `total_yes_over`, `team_total_*`, `spread_no`, `moneyline`, `period_market`), `side`, `market`, `player`, `team`, `thr`, `close`, `mid`, `ask`, `protected`, `owner_requested`. Dabble More maps to `player_floor`, Less to `player_ceiling`.

### 7.4 What is and is not executed

- Ran, inline `jq`: thirteen analysis passes, S1, the fixture builder, S2 v1 and v2, the receipts adapter and the receipts replay.
- Not run: any Python. `cla348_legrules.py` and its tests in the scripts folder are an unexecuted port.
- S2 v1 (18 fixture tickets) was replaced by v2 after the Dec 27 receipts showed 38-to-129-leg tickets and owner-requested NO legs. v1 capped a game at 3 or 4 legs outright and blocked every player NO leg; v2 uses share caps, the owner-request exemption, leg-share wave dollars and the feed-total fallback. All 18 v1 verdicts are unchanged under v2.
- A packaging pass recovered every program body from the session log (not re-typed), re-ran all thirteen passes with **no value differing**, and reproduced S1, S2 v1 and S2 v2 byte for byte. The v2 fixture builder was saved but not re-run.
- The same pass desk-checked the stages on 23 constructed edge tickets and found 15 defects in S2 v2 and 7 in S1. **None changes a fixture verdict; none is fixed yet.** The ones to fix before any use beyond this shadow replay:

| Id | Severity | Defect | Fix |
|---|---|---|---|
| D1 | High | A `mode` other than exactly `kalshi` or `dabble` skips every standing-order check and returns PASS | lower-case the mode; BLOCK `MODE_UNKNOWN` otherwise |
| D2 | Medium | A rung passed as a string raises the game cap base to 4 | convert to a number first |
| D3 | Medium | Team-total, spread and period legs are outside the rung and distance checks | key team totals by game, team and type; INFO for unchecked types |
| D4 | Medium | NO Over with YES Under in one game is logged as a corridor, though both need a low total | group on direction, not type name |
| D5 | Medium | Player legs with no team skip the team cap silently | INFO `PT_TEAM_UNKNOWN`, or fill the team in the adapter |
| D6 | Medium | A ticket with no legs returns PASS | BLOCK `EMPTY_TICKET` |

  The low-severity items (case-sensitive sport labels, no finding when a threshold or total is missing, `side` never read, duplicate ticket ids, blocked tickets' dollars counted in the wave, namesake players, S1 dropping games with no home row, S1 classing stale or leak-flagged rows) are listed with inputs and one-line fixes in `CLA-348_scripts/fork_findings.md`. One is a policy question, not a bug: whether the NCAAB exclusion also covers Dabble slips (the lint checks Kalshi mode only).

---

## 8. Promotion criteria and forward test

Nothing here is proposed for live use. R1, R2, R8 and R13 are null results and have nothing to promote. The items that could become live lint lines, and what each needs:

| Item | Forward test | Pass | Retire |
|---|---|---|---|
| R4 booster distance, 20–24.5 band | NBA NO Over legs in the band, one per game, result − mid | ≤ −3 pp with t ≤ −3.0 on 150+ games | \|t\| < 1 after 150 games |
| R6 points floor with booster | Same-game (points floor, NO Over) pairs: joint hit minus product of mids | ≤ −2 pp, t ≤ −3.0, 400+ pairs on 60+ games | \|t\| < 1 after 60 games |
| R7 NCAAB overtime tag | NO Over legs at 90¢+ on the ask, spread under 3 against the rest, one per game, result − mid | t ≤ −3.0 on 300+ flagged games; paper only | \|t\| < 1 after 300 |
| R14 pace-surprise tag | Share of worst-decile games carrying the tag | descriptive; never a selector | — |
| R9–R11 caps | Policy. Show Blaine the wave ledger; his decision | — | — |

Common gates: forward t-stat ≥ 3.0; cells defined on the ask, fixed today; every look entered in the multiple-testing ledger; paper test on single contracts first; results from Dec 27 onward stay sealed until the Backtest 05 sequence opens them; Blaine sees it and says yes before any placer or builder change.

A precondition for R4 and R6: the tracked leg table holds no NBA total legs [C: CLA-344], so NBA total quotes must be logged before either test can start.

---

## 9. Limitations

1. One season, and 88 NBA games for the pair, coupling and dispersion tests (10,283 of 13,174 tracked legs join to a summary). A pair correlation of 0.03 would not be detected.
2. The mid is the last tracked pre-game quote. Stale quotes would add noise to every residual; they would not create a pace pattern.
3. Eleven NBA overtime games. Nothing is concluded about NBA overtime.
4. NBA reference tail rates come from 328 games against the ESPN-listed close, not audited against a book.
5. Class tables for NBA pace use as-of percentiles whose thirds are uneven (58, 91, 143 games).
6. Pair classes pool markets. A positive pair (two rebounders) and a negative pair (two scorers) could cancel; the game-level dispersion of 1.035 says any such structure is small in total.
7. §4.6's spread split and §4.10's correlations are in-sample.
8. The receipts replay uses a morning feed total for booster distance, and the four tickets it flags are owner-requested ladders.
9. R9–R12 caps are policy. The measurements say stacking does not cost leg accuracy; they do not say what cap is best.
10. No new forward day exists for the flags of CLA-253 and CLA-254.
11. The lint has six open defects of medium or high severity (§7.4). On the Dec 27 replay they mean team-total, spread and period legs were not rung-checked and a quarter of the player floors were outside the team cap.
12. The walk-forward class table (§4.1) covers plain YES legs only; Protected legs have no bid in the leg table and are tested against the ask in §4.2.

## 10. Multiple-testing ledger

| Brief | Looks on this row | Promoted |
|---|---:|---:|
| CLA-163 (validation) | 114 walk-forward tests plus bucket tables | 0 |
| CLA-164 (possession types) | 176 synthetic-leg tests, 63 on real legs | 0 |
| CLA-253 (prototype) | 3 flags, one forward day | 0 |
| CLA-254 (prototype) | 50 walk-forward tests, 3 flags on unseen slates | 0 |
| **CLA-348 (this brief)** | about 150: 28 class cells (§4.1), 7 (§4.2), 20 pair cells (§4.3), 13 (§4.4), 26 slopes (§4.5), 16 class and spread contrasts (§4.6), 8 (§4.7), 3 (§4.8), 6 (§4.9), 14 (§4.10) | 0 |

Cells at \|z\| ≥ 2 in this brief, all explained or unconfirmed: points NO against total surprise (−4.4, mechanical); assists NO (−2.0); NCAAB same-game game legs (3.2, nested rungs); NHL placed NO–NO (2.8); same-player pairs (2.1); teammates YES–NO (2.1); Protected mid-pace class (−2.3); NBA transition-offence gap on margin (−2.0); size of pace surprise against game misses (2.7, post-mortem).

## 11. Files

`research/claude_architect/reports/CLA-348_scripts/`

| File | Content |
|---|---|
| `shadow_cla348_legrules_2026-12-27_28.jsonl` | S1 output: 12 NBA games (Dec 27), 36 NCAAB games (Dec 28) |
| `fixtures_input_v2.json`, `fixtures_expected_v2.jsonl` | 22 fixture tickets and the v2 lint output |
| `fixtures_input.json`, `fixtures_expected.jsonl` | v1 pair (18 tickets) |
| `d27_receipts_input.json`, `d27_receipts_lint.jsonl` | Dec 27 receipts in lint form and the v2 output |
| `r1_receipts_adapter.jq` | adapter body (date token `26DEC27` is fixed in it) |
| `s1_legrules.jq`, `s2_ticketlint.jq`, `f1_build_fixture.jq` (v2), `*_v1.jq` | stage bodies as executed |
| `p01`–`p13` `.jq`, `p02b_game_level_ncaab_variant.jq`, `out_p*.json` | analysis bodies and their re-run outputs |
| `edge_input.json`, `edge_expected_v2.jsonl` | 23 edge tickets for the desk check and the v2 output on them |
| `executed_commands.txt` | every command of this session, one per line |
| `cla348_legrules.py`, `test_cla348_legrules.py` | Python port and tests, never executed; the port mirrors defects D1 to D3 so it can be compared with the jq output |
| `README.md`, `fork_findings.md` | run commands, row formats, re-run comparison, defect list |
