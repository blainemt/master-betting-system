# CLA-315 — Leg-selection rules: time-to-throw vs opponent pressure (NFL-04)

**Date:** 2026-12-27 (PT) · **Author:** Claude Architect, Worker 5 · **Scope:** NFL only (catalog item NFL-04; one of the six core sports)
**Status:** research specification and shadow prototype. No production code, gate, ticket, RFQ, stake or daemon was touched. Stake moved: **$0**.
**Builds on:** CLA-130 (walk-forward validation) and CLA-220 (shadow prototype `cla220.nfl04.v1`). Files: `research/claude_architect/reports/CLA-315_scripts/`.

Evidence labels: **[M]** measured in this session, **[C]** cited from an earlier report, **[P]** proposal that needs Blaine's yes before any live use.

---

## 1. Bottom line

1. **Time-to-throw × pressure does not earn a veto or a probability change on any Kalshi leg.** That was the CLA-130 and CLA-220 result and nothing here overturns it [C]. The rules below therefore use the topic for three narrower jobs: ordering between otherwise equal legs, independence and exposure caps, and audit tags.
2. **New: the dependence between passing-game legs runs through the quarterback, not between receivers** [M]. On 3,172 walk-forward floors rated 90%+ (one per player per game, 2023–2026):
   - quarterback floor × same-offence receiver floor: residual correlation **0.135** (z = 3.4); both legs missed 26 times against 10.2 expected under independence (2.6×);
   - receiver × receiver on the same offence: **0.00** (525 pairs; 3 double misses against 3.8 expected);
   - opposing offences in the same game: 0.004; different games in the same week: 0.004.
   Two sibling briefs (CLA-312, CLA-313) measured the same map today on different panels and got 0.10–0.14 and zero [C].
3. **The tag does not change that dependence measurably.** Same-offence correlation is 0.18 (SE 0.12) on `SLOW_VS_HEAT` offences and 0.09 (SE 0.04) elsewhere [M].
4. **New: a real-leg panel four times larger than CLA-220's.** 688 unique graded Kalshi NFL passing and receiving legs from 91 games (Oct 4 – Dec 26) joined to the shadow tags, 493 with a stored ask [M]. On it:
   - the tags again separate nothing reliably (receiver YES legs at 85c+: tagged 8 of 11, untagged 44 of 50; z = −1.3);
   - a quarterback with no usable history is not a risk flag (YES legs 34 of 44 against 244 of 344 for the rest);
   - **the price band matters far more than any tag:** `*PROT` YES legs priced 85–95c hit 71.8% against a mean ask of 89.2% (39 legs, six games, game-clustered z = −2.1). The seven legs at 95c or better all hit.
5. **Sack-under legs (Dabble) are mildly dependent within a defence** (correlation 0.021, z = 3.4; double misses 122 against 77.4 expected) and independent of the opposing offence's quarterback and receiver floors [M]. In the 95%+ zone `RISK` legs hit 96.8%, `NEUTRAL` 97.4%, `CLEAN` 98.0% [M].
6. **Rules proposed** (§4), all in shadow:
   - Kalshi: one quarterback-dependence group per offence; at most one quarterback floor per group per ticket; never a quarterback floor with a same-offence receiver floor; at most two receivers per offence (one when tagged); a group in at most two of the four ladder tickets (one when tagged); a 1c ordering handicap for tagged receiver floors. `*PROT` stays mandatory on every YES player prop and Protected Picks stays on.
   - Dabble (dormant while the builder excludes NFL): sack-under legs from defensive backs at 95%+ only; `CLEAN` before `NEUTRAL` before `RISK`; at most two per defence and four per slip; every swap is to a different player and the slip stays at exactly 16 legs.
7. **The rule engine ran today on real pre-kickoff quotes** [M]: 151 NFL `*PROT` YES legs from the 8:05 AM PT pool, joined 151 of 151 to the slate tags. Output: `shadow_legs_2026-12-27_pool0805.jsonl` (schema `cla315.nfl04.rules.v1`) and `worked_examples_2026-12-27.json`. Results for these games are inside the sealed holdout and were not opened.
8. **Recommendation:** keep everything in shadow. Of the items here, the one most likely to move money is not a tag rule: it is the price band on NFL `*PROT` YES floors, which rests on six games and needs a forward count before anyone acts on it (§10).

---

## 2. What this brief adds

| # | New measurement | Data | Section |
|---|---|---|---|
| 1 | Pair dependence between 90%+ floors: same offence, opposing offence, cross-game; split by tag and by leg family | CLA-130 walk-forward legs, 2023–2026 | §3.2 |
| 2 | Pair dependence among same-defence sack-under legs; hit rates by tag and position group at 95%+ | CLA-130 defender legs, 2022–2026 | §3.3 |
| 3 | Dependence between offence floors and the opposing defence's sack-under legs | Both | §3.3 |
| 4 | Receiver floors when the quarterback has no usable history or has just changed | CLA-118 receiver table + CLA-130 features | §3.4 |
| 5 | Real-leg panel: 688 graded Kalshi legs with tags, asks and (where known) pre-game timing | `data/real_kalshi_combos.jsonl` grading rows | §3.5 |
| 6 | Stacking audit of 33 placed tickets | `research/loss_autopsy/legs_all.jsonl` | §3.6 |
| 7 | Executed rule engine, ticket picker and ladder allocator on today's pre-kickoff pool | `data/prewarm_pool/pool_20261227T0805.json` | §6–§8 |

**How it was run.** Every `python3` call was refused in this runner, as in CLA-220. All numbers come from inline `jq` programs. A Python port of the rule engine is saved beside the report and has **not been executed**.

**Baselines.** The walk-forward panels use the CLA-130 and CLA-081 box models as the leg probability (themselves walk-forward), not market prices. Only §3.5 uses real asks.

---

## 3. Evidence

### 3.1 Carried forward from CLA-130 and CLA-220 [C]

| Finding | Number | Use here |
|---|---|---|
| Hold-time twin tracks PFF time to throw | r = 0.76 over 37 quarterbacks | The tag is a proxy, not the measured stat |
| `SLOW_VS_HEAT` on 90%+ quarterback floors | gap −1.4 points, z = −0.7; walk-forward shift worse | No action |
| `SLOW_VS_HEAT` on 90%+ receiver floors | 89.6% against 93.0% predicted, 412 legs, z = −1.9; walk-forward shift t = −0.8 | Ordering handicap only (K3) |
| `QB_SLOW_HOLD_CEIL` on quarterback NO ceilings | +2.9 points in-sample, z = 3.5; walk-forward t = −1.4; reversed in 2026 | Log only; player NO ceilings are excluded by standing order anyway |
| Sack-under delta from the opposing quarterback's sack rate | Walk-forward Brier t = −3.2 (all), −2.9 (90%+); gain shrinking each season | Dabble preference order (D2) |
| Tail totals and alternate spreads | 15 of 16 classes worse with the game-level feature | Boosters ignore NFL-04 (K6) |

### 3.2 Independence between 90%+ floors [M]

Panel: quarterback floors (YES on 150–225 pass yards, 12–20 completions, 1+ touchdown) and receiver floors (YES on 15/25/40 yards, 2/3/4 receptions) with baseline probability 0.90 or higher, seasons 2023–2026. One leg per player per game (the qualifying rung with the lowest probability), so no pair is two rungs of one player. 1,617 offence-games, 3,172 legs, 266 misses (91.6% hit), 82 season-weeks.

Residual correlation = Σ eᵢeⱼ / Σ √(vᵢvⱼ) over pairs, with e = outcome − probability and v = p(1 − p). Standard errors are clustered by season-week.

| Pair type | Pairs | Correlation | SE | z | Double misses | Expected if independent |
|---|---:|---:|---:|---:|---:|---:|
| Same offence, any two players | 2,045 | 0.099 | 0.034 | 2.9 | 29 | 14.0 |
| — quarterback × receiver | 1,520 | **0.135** | 0.040 | **3.4** | 26 | 10.2 |
| — receiver × receiver | 525 | **0.000** | 0.039 | 0.0 | 3 | 3.8 |
| Same game, opposing offences | 2,435 | 0.004 | 0.023 | 0.2 | 17 | 16.3 |
| Same week, different games | 64,980 | 0.004 | 0.004 | 0.9 | 468 | 438.0 |

Split of the same-offence row by the tag inputs:

| Offence profile | Pairs | Correlation | SE | Double misses | Expected |
|---|---:|---:|---:|---:|---:|
| `SLOW_VS_HEAT` (hold ≥ 0.5 and pressure ≥ 0.5) | 197 | 0.18 | 0.12 | 5 | 1.3 |
| Pressure only | 596 | 0.12 | 0.07 | 10 | 4.1 |
| Slow hold only | 282 | 0.13 | 0.13 | 4 | 1.9 |
| Neither | 970 | 0.06 | 0.04 | 10 | 6.6 |
| All not `SLOW_VS_HEAT` | 1,848 | 0.09 | 0.04 | 24 | 12.7 |

All legs hit, for offence-games with two or more floors:

| Slice | Offence-games | All hit | Product of probabilities |
|---|---:|---:|---:|
| All | 1,103 | 82.2% | 81.4% |
| `SLOW_VS_HEAT` | 126 | 77.0% | 82.4% |
| Not `SLOW_VS_HEAT` | 977 | 82.9% | 81.2% |
| Three or more floors | 414 | 80.0% | 76.5% |

Reading:

- **A quarterback floor and a receiver floor on the same offence fail together.** When the quarterback has a bad day, his receivers' floors go with him. The estimate survives a Bonferroni correction over the roughly 54 looks in this brief (two-sided p ≈ 0.0007).
- **Two sibling briefs written today reached the same map from different leg panels and baselines** [C]: CLA-312 found quarterback floor × own receiver floor +0.102 ± 0.036, two same-team receivers +0.008 ± 0.015 and different games +0.003 ± 0.003; CLA-313 found 0.14, 0.01 and 0.01 (opposing teams). Three builds agree on 0.10–0.14 for the quarterback link and zero between receivers.
- **Two receivers on the same offence are as independent as two legs in different games.** Shared quarterback quality and competition for targets cancel.
- **Opposing offences and different games are independent**, in line with the earlier cross-game result [C: CLA-087].
- **The tag does not earn a different dependence figure.** 0.18 against 0.09 is a difference of 0.09 with a standard error near 0.13. The tagged all-hit shortfall (77.0% against 82.4%) is z ≈ −1.6 on 126 offence-games and is mostly the receiver-floor mean shift already known.
- **Positive correlation helps a single all-must-hit ticket and hurts a set of tickets.** Two 93% legs with correlation 0.135 both hit 87.4% of the time instead of 86.5%, but both miss 1.37% of the time instead of 0.49%. That is why K4 and K5 are written as exposure rules, not accuracy rules.

### 3.3 Sack-under legs [M]

Same-defence pairs, defender under-0.5-sacks legs with baseline 0.90+, 2022–2026: 2,250 defence-games, 15,740 legs (7.0 per defence-game), 663 misses.

| Slice | Pairs | Correlation | SE | z | Double misses | Expected |
|---|---:|---:|---:|---:|---:|---:|
| All | 50,192 | 0.021 | 0.006 | 3.4 | 122 | 77.4 |
| `RISK` | 17,520 | 0.012 | 0.012 | 1.1 | 52 | 27.7 |
| `NEUTRAL` | 26,220 | 0.023 | 0.009 | 2.7 | 61 | 40.0 |
| `CLEAN` | 6,452 | 0.035 | 0.014 | 2.5 | 9 | 9.7 |
| All, baseline 0.85+ | 78,884 | 0.025 | 0.005 | 4.8 | 351 | 243.6 |

Every 90%+ leg on a defence hitting (about seven legs): all defences 75.3% against a 75.8% product; `RISK` defences 69.0% against 75.5%; others 78.6% against 76.0%. Misses per defence-game: none 1,694, one 463, two 80, three 12, four 1.

Hit rate by tag, test seasons 2023–2026:

| Zone | `RISK` n · hit · baseline | `NEUTRAL` | `CLEAN` |
|---|---|---|---|
| 0.95+ (all defensive backs) | 3,088 · 96.8% · 97.5% | 4,768 · 97.4% · 97.6% | 1,100 · 98.0% · 97.6% |
| Defensive backs, 0.90+ | 3,323 · 96.6% · 97.2% | 5,097 · 97.1% · 97.3% | 1,155 · 97.9% · 97.4% |
| 0.85–0.90 | 1,090 · 84.0% · 87.7% | 1,719 · 87.8% · 87.7% | 391 · 91.6% · 87.7% |

Linebackers at 0.90+: 2,639 legs, 91.7% hit (baseline 91.9%). `RISK` against the rest at 0.95+, by season: 97.0 vs 97.5 (2023), 97.9 vs 97.5 (2024, reversed), 95.9 vs 97.2 (2025), 96.2 vs 97.8 (2026).

Cross-family, same game, 2023–2026:

| Pair | Pairs | Correlation | SE | Double misses | Expected |
|---|---:|---:|---:|---:|---:|
| Quarterback floor × opposing defence's sack-under legs | 10,079 | 0.009 | 0.012 | 40 | 30.4 |
| Receiver floor × opposing defence's sack-under legs | 11,818 | −0.011 | 0.009 | 27 | 38.8 |

Reading: sack-under legs on one defence share a small common factor; a sack split between two players is a miss for both. They are independent of the passing floors on the other side of the ball. The `RISK` tag lowers the level for the whole defence at once, which is the reason for a per-defence cap.

### 3.4 Does a quarterback without history, or a quarterback change, endanger receiver floors? [M]

The shadow row is blind (`NO_QB_HISTORY`) for 15% of 2026 offence-games and 36 of today's 151 pool legs. Test: receiver floors at 0.90+, 2023–2026, by the listed starter's count of qualifying prior starts. Unlike §3.2, this table keeps one leg per player, game **and market** (receiving yards and receptions separately): 3,293 legs from 1,954 player-games. Standard errors are clustered by week, so the repeat does not shrink them, but the leg counts are not independent players.

| Starter's prior qualifying starts | Legs | Hit | Baseline |
|---|---:|---:|---:|
| 6 or more (row usable) | 2,935 | 92.5% | 92.3% |
| 3 to 5 | 143 | 92.3% | 92.3% |
| 0 to 2 | 215 | 89.8% | 92.1% |

| Contrast | Flagged | Rest | Gap (points) | z |
|---|---|---|---:|---:|
| Fewer than 6 starts vs 6+ | 358 · 90.8% · 92.2% | 2,935 · 92.5% · 92.3% | −1.6 | −0.8 |
| 0–2 starts vs the rest | 215 · 89.8% · 92.1% | 3,078 · 92.5% · 92.3% | −2.5 | −1.0 |
| Listed starter differs from the previous game's main passer | 300 · 89.0% · 92.3% | 2,993 · 92.6% · 92.3% | −3.7 | −1.5 |

Quarterback-change legs by season: 88.2% (85 legs), 93.0% (86), 85.0% (80), 89.8% (49). Three of four seasons below the baseline.

Reading: no veto. Missing history is not a warning by itself. A change of starter is a lead at z = −1.5 and is added to the schema as a log-only field (`QB_CHANGE`).

### 3.5 Real Kalshi legs [M]

Source: grading rows (`row_type = leg_grades`) in `data/real_kalshi_combos.jsonl`. 688 unique legs (ticker + side) with a final outcome, series `KXNFLPASS*` and `KXNFLREC*`, from 66 tickets and 91 games, Oct 4 – Dec 26. 688 of 688 joined to `cla220.nfl04.v1` rows, whose features use only games before the leg's week. 493 carry a stored ask. The latest game date in the panel is Dec 26; no Dec 27 leg had a final outcome in the extract and none was used.

Timing: a ticket placement stamp exists for 84 legs (69 placed before kickoff, 15 in play); for 604 it is unknown. Tables below use all legs unless stated.

**Hit rate against ask.**

| Ask band | `*PROT` YES n · hit · ask | Standard YES | NO |
|---|---|---|---|
| Under 80c | 7 · 14% · 0.74 | 54 · 70% · 0.69 | 63 · 65% · 0.62 |
| 80–85c | 22 · 64% · 0.82 | 27 · 70% · 0.82 | 52 · 79% · 0.82 |
| 85–90c | 23 · 70% · 0.87 | 32 · 91% · 0.87 | 42 · 98% · 0.87 |
| 90–95c | 16 · 75% · 0.92 | 9 · 89% · 0.91 | 71 · 93% · 0.92 |
| 95c+ | 7 · 100% · 0.97 | 3 · 100% · 0.96 | 65 · 95% · 0.96 |

| Slice (85c to under 95c unless stated) | Legs | Games | Hit | Mean ask | Gap (points) | z (game-clustered) |
|---|---:|---:|---:|---:|---:|---:|
| `*PROT` YES | 39 | 6 | 71.8% | 89.2% | −17.4 | −2.1 |
| — quarterback legs | 12 | 6 | 58.3% | 89.7% | −31.3 | −2.5 |
| — receiver legs | 27 | 4 | 77.8% | 89.0% | −11.2 | −1.6 |
| — known pre-game only | 23 | 3 | 78.3% | 88.4% | −10.2 | −1.4 |
| `*PROT` YES, 80c to under 95c | 61 | 7 | 68.9% | 86.6% | −17.7 | −2.4 |
| Standard YES | 41 | 22 | 90.2% | 87.8% | +2.4 | +0.5 |
| NO, 85c and up | 178 | 31 | 94.9% | 92.4% | +2.5 | +1.5 |

The `*PROT` YES legs with asks come from Dec 21, 24, 25 and 26 only (7 of 18, 1 of 2, 19 of 24, 23 of 31). Six or seven games is one long weekend of dependence. The direction matches the standing finding that `*PROT` YES legs under 96c under-hit [C: CLA-210, CLA-276], and the size here is larger. A leg that hits 71.8% at an 89.2c ask multiplies a ticket's expected value by 0.80.

The NO row is reported for completeness. Player NO ceilings stay excluded by standing order; nothing here proposes them.

**Tags on real legs** (rows with usable status and an ask; gap is hit minus ask, flagged minus rest):

| Test | Flagged n · hit · ask | Rest n · hit · ask | Gap | z | Games |
|---|---|---|---:|---:|---:|
| Receiver YES ≥ 85c × `SLOW_VS_HEAT` | 11 · 72.7% · 0.899 | 50 · 88.0% · 0.893 | −15.9 | −1.3 | 21 |
| All YES ≥ 85c × `SLOW_VS_HEAT` | 16 · 81.3% · 0.901 | 66 · 81.8% · 0.894 | −1.3 | −0.1 | 23 |
| All YES × `SLOW_VS_HEAT` | 25 · 76.0% · 0.854 | 156 · 71.8% · 0.812 | 0.0 | 0.0 | 41 |
| YES ≥ 85c × `NO_QB_HISTORY` | 8 · 100% · 0.879 | 82 · 81.7% · 0.895 | +20.0 | (8 legs) | 26 |
| All YES × `NO_QB_HISTORY` | 19 · 84.2% · 0.794 | 181 · 72.4% · 0.818 | +14.2 | +1.1 | 42 |
| Quarterback NO × `QB_SLOW_HOLD_CEIL` | 6 · 100% · 0.885 | 27 · 88.9% · 0.890 | +11.6 | +1.4 | 18 |

Without the ask requirement: YES legs on tagged offences 32 of 42 (76.2%), others 246 of 346 (71.1%); `NO_QB_HISTORY` 34 of 44 (77.3%), usable rows 244 of 344 (70.9%).

**Forward day.** Dec 26 is the first slate after CLA-220's replay window. YES legs not known to be in play:

| Offence | Row | Legs | Hits | Mean ask (legs with ask) |
|---|---|---:|---:|---:|
| WAS | `SLOW_VS_HEAT` | 13 | 9 | 0.886 (9) |
| MIN | untagged | 12 | 11 | 0.878 (10) |
| CIN | untagged | 4 | 1 | 0.830 (4) |
| IND | `NO_QB_HISTORY` | 3 | 2 | 0.847 (3) |

Tagged 9 of 13; untagged with usable rows 12 of 16. Two games. Not evidence either way.

**Pairs on real legs.** YES legs at 80c+, one per player per game, residual against the ask: quarterback × same-offence receiver, 32 pairs, 5 double misses against 0.67 expected at the asks; receiver × receiver, 40 pairs, 2 against 0.96. These residuals share the level shortfall above, which inflates both figures; the ordering (quarterback pairs far above receiver pairs) agrees with §3.2 and that is all it shows.

### 3.6 Stacking on placed tickets [M]

33 placed tickets, Dec 14–25, carried NFL passing or receiving legs (268 ticket-leg rows, 229 hits, 39 misses; `research/loss_autopsy/legs_all.jsonl`).

| Measure | Count |
|---|---:|
| Tickets with a quarterback leg and a same-offence receiver leg | 18 of 33 |
| — of which had a quarterback and a receiver miss together in that group | 4 |
| Tickets with three or more such legs from one offence | 25 of 33 |
| Largest number of legs from one offence on one ticket | 17 |

These tickets mix YES and NO legs and come from five games, so win rates by stack type mean nothing. The table shows only that the caps in §4 would have bound on most of them.

---

## 4. The rules

Status column: **Standing** = already Blaine's rule, restated, unchanged. **Shadow** = computed and logged, changes nothing. **[P]** = proposed; needs the §10 gate and Blaine's yes.

### 4.1 Standing rules (unchanged)

| ID | Rule |
|---|---|
| S1 | Every Kalshi parlay keeps Protected Picks on |
| S2 | Every YES player prop is a `*PROT` market. No tag, cap or swap below ever waives this |
| S3 | No NCAAB legs on live tickets; no soccer, tennis or UFC anywhere |
| S4 | No player NO ceiling traps. If a ceiling rung is ever used and the safer rung is at its exposure cap, switch to a different player; never move to a tighter rung on the same player |
| S5 | Dabble slips are always exactly 16 legs |
| S6 | Stakes in dollars; live bets only on Blaine's request |

### 4.2 Kalshi protected combos (100x, 250x, 500x, 1000x)

Definitions. A **QB group** is one offence in one game: its quarterback's passing legs and its receivers' receiving legs (`qb_group = game_id:offence`). A group is **tight** when its shadow row is usable and carries `SLOW_VS_HEAT`. Rushing-yard and touchdown legs are outside the group caps (not tested here).

| ID | Rule | Threshold | Status | Evidence |
|---|---|---|---|---|
| K1 | Use the NFL-04 row only when it was generated before kickoff and `status = OK`. Otherwise log the status and apply no tag action. A missing or thin row is never a veto | `generated_at_utc < kickoff_utc` | Shadow | §3.4: no-history receiver floors −1.6 points, z = −0.8; real legs 34 of 44 |
| K2 | Label each NFL `*PROT` YES passing or receiving floor by its protected ask: `SECURE_96`, `BAND_90_95`, `BAND_85_89`, `BELOW_85`. No tag upgrades a band. Proposed inclusion for research tickets: `SECURE_96` only | Ask ≥ 0.96 | Shadow label; inclusion [P] | §3.5: 85–95c legs 71.8% against 89.2c (z = −2.1, six games); CLA-210 and CLA-276 [C] |
| K3 | `SLOW_VS_HEAT` on a receiver floor is an ordering handicap of 1c: sort candidates by `eff_ask = ask − 0.01`. It is not a veto, never changes a rung and never changes the leg probability. On quarterback floors, and for `QB_SLOW_HOLD_CEIL`, log only | 1c | [P] | CLA-220: −4.1 points, z = −1.9, walk-forward t = −0.8; §3.5: 8 of 11 against 44 of 50 |
| K4a | At most one quarterback floor per QB group per ticket | 1 | [P] | Two rungs of one player are one bet; same-player correlation 0.18 [C: CLA-175] |
| K4b | Never a quarterback floor and a receiver floor from the same QB group on one ticket | 0 pairs | [P] | §3.2: correlation 0.135, z = 3.4, double misses 2.6× |
| K4c | At most two receiver floors per QB group per ticket, different players; one when the group is tight | 2 / 1 | [P] | Receivers are independent (0.00), so two is free on accuracy; the cap limits what one quarterback can sink. Tight cap is a precaution (77.0% against 82.4%, z ≈ −1.6) |
| K4d | One leg per player per ticket | 1 | [P] | Same as K4a |
| K5a | Within one wave of four ladder tickets, a ticker appears on at most one ticket | 1 | [P] | A copied 93% leg sinks every ticket holding it 7% of the time; copy cap 1 beat 4 [C: CLA-269] |
| K5b | A QB group appears on at most two of the four ladder tickets; one when tight | 2 / 1 | [P] | §3.2: a split quarterback and receiver still fail together 1.37% against 0.49% |
| K5c | Dollar form: the summed stake of tickets holding one QB group is at most 50% of the wave's stake; 25% when tight | 50% / 25% | [P] | Same. On four $2.50 tickets ($10.00): at most $5.00 on one group, $2.50 when tight |
| K6 | Tail-total and alternate-spread boosters take no input from NFL-04 | — | Shadow | 15 of 16 classes worse [C: CLA-130] |
| K6b | A NO-Over tail-total booster does not share a ticket with a passing floor from the same game. This comes from the sibling briefs, not from NFL-04; it is listed so the passing-leg rules are complete in one place | 0 pairs | [P] | NO Over at close + 17 against a same-game quarterback floor −0.080 ± 0.016, receiver floor −0.048 ± 0.011 [C: CLA-312]; −0.04 to −0.06 [C: CLA-313]. Not re-measured here |
| K7 | Legs on opposing offences, and legs in different games, need no independence adjustment from this topic | — | Shadow | §3.2: 0.004 and 0.004 |

When a cap blocks a leg, the builder takes the next candidate by `eff_ask`: a **different player**, at the same or a safer price. It never reaches for a tighter rung on a player already used (S4), and it never substitutes a non-`*PROT` market (S2).

### 4.3 Dabble 16-leg slips

| ID | Rule | Threshold | Status | Evidence |
|---|---|---|---|---|
| D0 | Nothing below is active while `build_dabble16_v2.py` keeps `DABBLE_SPORTS = ('nba', 'nhl')`. Re-enabling NFL is Blaine's decision | — | Dormant | [C: CLA-220] |
| D1 | A sack-under leg qualifies only for a defensive back with builder probability 0.95 or higher | DB, p ≥ 0.95 | [P] | §3.3: 97.2% on 8,956 legs; linebackers at 0.90+ hit 91.7% |
| D2 | Preference order `CLEAN`, then `NEUTRAL`, then `RISK`. `UNKNOWN` (no quarterback window) ranks with `NEUTRAL`; there is no evidence either way. In shadow a `RISK` leg is logged. After promotion it is swapped for a different player facing a `NEUTRAL` or `CLEAN` offence | `RISK`: opposing QB `qsk_z ≥ 1` or `hold_z ≥ 1` | [P] | 98.0 / 97.4 / 96.8% at 0.95+; three of four seasons |
| D3 | At most two sack-under legs per defence per slip, at most one from a `RISK` defence, at most four per slip | 2 / 1 / 4 | [P] | Correlation 0.021, double misses 1.6×; `RISK` lowers a whole defence at once. The four-per-slip figure is judgment, not a measured optimum (the six November slips averaged five) |
| D4 | Never a quarterback floor with a same-offence receiver floor on one slip. Sack-under legs may share a game with the opposing offence's floors | — | [P] | §3.2 and §3.3 (0.009, −0.011). Dabble pays by miss count, so double misses cost tiers |
| D5 | Every veto is a swap from the builder's backups. The slip is rejected unless it has exactly 16 legs | 16 | Standing | S5 |

### 4.4 What is explicitly not a rule

- No veto of any Kalshi leg on `SLOW_VS_HEAT`, `QB_SLOW_HOLD_CEIL`, `NO_QB_HISTORY` or `QB_CHANGE`.
- No change to any leg probability, multiplier target or stake.
- No game-level tag for boosters.
- No relaxation of a price band because a row is `CLEAN` or untagged.

---

## 5. Feature definitions

Inputs are the `cla220.nfl04.v1` rows; formulas and windows are unchanged from CLA-220 §3 (strictly prior last-8 windows; constants from 2020–2021):

```
hold_z       = (0.5·qscr_z + 0.3·qsk_z + 0.2·adot_z − 0.000078) / 0.72381     quarterback hold-time twin
def_qbhit_z  = ((d.qb_hits + 22.5) / (d.att + d.sacks + 150) − 0.15009) / 0.01943
SLOW_VS_HEAT = hold_z ≥ 0.5 and def_qbhit_z ≥ 0.5
RISK         = qsk_z ≥ 1.0 or hold_z ≥ 1.0        CLEAN = qsk_z ≤ −0.5 and hold_z ≤ −0.5
```

New fields defined by this brief:

| Field | Definition |
|---|---|
| `family` | From the series: `PASS` → `qb_floor`; `REC` → `rc_floor`; `RSH` → `rush_floor`; otherwise `td` |
| `qb_group` | `game_id + ":" + offence`. Join: `kalshi_teams` = game key after the 7-character date token; `offence` = the team whose Kalshi code starts the ticker's player segment (`JAX` → `JAC`, `LA` → `LAR`; longest matching code wins) |
| `K2_price_band` | From the protected ask: ≥ 0.96, 0.90–0.95, 0.85–0.89, below 0.85 |
| `rank_penalty` | 1 when the row is usable, tagged `SLOW_VS_HEAT` and the leg is an `rc_floor`; else 0 |
| `eff_ask` | `ask − 0.01 × rank_penalty`. Ordering only |
| `tight` | Row usable and tagged `SLOW_VS_HEAT` (any family) |
| `QB_CHANGE` (proposed, log only) | Listed starter differs from the main passer of the team's previous game |
| `QB_NEW_0_2` (proposed, log only) | Listed starter has two or fewer qualifying prior starts |

Candidate order for a ticket: `eff_ask` descending, then quote width ascending (no bid counts as widest), then ticker.

---

## 6. Prototype

### 6.1 What ran

| Stage | Program | Output | State |
|---|---|---|---|
| R0 | Pull NFL player legs from the pool file | `pool0805_nfl_player.jsonl` (151) | Executed (jq) |
| R1 | Join to slate rows; family, group, bands, tag action, caps | `shadow_legs_2026-12-27_pool0805.jsonl` (151) | Executed (jq) |
| R2 | Ticket picker (K3, K4) and ladder allocator (K5a, K5b) | `worked_examples_2026-12-27.json` | Executed (jq) |
| R3 | Ticket and ladder validator (K4a–K4d, K5a, K5b, same player on several tickets) | `tests/validator_expected.json` | Executed (jq) |
| Port | `leg_rules_nfl04.py`, `test_leg_rules_nfl04.py` (K1–K5c, D1–D5) | — | Written by a helper pass; desk-checked against the jq; **not executed** |

Checks on the executed stages [M]:

- R1 saved as one program (`r1_leg_rules.jq`) and re-run: 151 of 151 rows equal the shadow file. The one-receiver cap sits on the same 18 rows that carry the handicap; 24 receiver rows on `NO_QB_HISTORY` offences keep the cap of two.
- R3 on the Example A tickets: the naive block returns `K4c_RECEIVER_CAP` on San Francisco (three against a cap of two) and `K4b_QB_WITH_RECEIVER` on Las Vegas; the rule-built blocks of eight and twelve return none.
- R3 on the Example B ladder: all four tickets clean, no ticker on two tickets, no group over its K5b cap, and two players (Pitts, K. Allen) on two tickets each with different markets.
- The 19 `.jq` files are copies of the programs that ran. The runner refuses `jq -f`, so the files themselves were pasted inline, not executed from disk.

Two gaps between the written rules and the executed R1, both without effect today:

- K1's kickoff comparison is not in R1; it checks `status` only. Every pool leg today was pre-game and the slate file predates every kickoff. The Python port has the comparison (`require_pregame`), unexecuted.
- K2 labels by ask alone. Quote width is reported (48 of 151 wider than 5c) but is not part of the band; the existing width filter [C: CLA-125] is a separate rule.

### 6.2 Reference logic

```python
def why_blocked(ticket, leg):                     # K4, one ticket
    g = ticket.groups.get(leg.qb_group, {"q": 0, "r": 0})
    if leg.player_seg in ticket.players:                      return "ONE_LEG_PER_PLAYER"      # K4d
    if leg.family == "qb_floor" and g["q"] >= 1:              return "K4a_ONE_QB_LEG"
    if leg.family == "qb_floor" and g["r"] >= 1:              return "K4b_QB_WITH_RECEIVER"
    if leg.family == "rc_floor" and g["q"] >= 1:              return "K4b_QB_WITH_RECEIVER"
    if leg.family == "rc_floor" and g["r"] >= leg.group_cap:  return "K4c_RECEIVER_CAP"         # 2, or 1 if tight
    return None

def candidates(legs, ask_floor):
    c = [l for l in legs if l.s2_prot_yes and l.ask >= ask_floor and l.family in ("qb_floor", "rc_floor")]
    return sorted(c, key=lambda l: (-(l.ask - 0.01 * l.rank_penalty), l.width if l.width is not None else 1, l.ticker))

def deal_ladder(cands, need):                     # need = {"100": n1, "250": n2, "500": n3, "1000": n4}
    tickets = {r: Ticket() for r in need}; group_tickets = {}
    for leg in cands:                             # each ticker is dealt at most once: K5a
        order = sorted([r for r in need if len(tickets[r].legs) < need[r]],
                       key=lambda r: len(tickets[r].legs) / need[r])          # emptiest ticket first
        cap = 1 if leg.tight else 2                                           # K5b
        seen = group_tickets.get(leg.qb_group, set())
        for r in order:
            if why_blocked(tickets[r], leg) is None and (r in seen or len(seen) < cap):
                tickets[r].add(leg); group_tickets[leg.qb_group] = seen | {r}; break
    return tickets

def check_ladder(tickets, stake_usd):             # K5c, dollars
    wave = sum(stake_usd.values())
    for group, rungs in groups_to_rungs(tickets).items():
        share = sum(stake_usd[r] for r in rungs) / wave
        if share > (0.25 if is_tight(group) else 0.50): yield ("K5c", group, share)
```

The allocator is a demonstration of the caps, not a replacement for the placer. It deals only the NFL passing and receiving block; NBA and NHL legs fill the rest of each ticket under their own rules.

---

## 7. Shadow-output schema

### 7.1 Leg row, `cla315.nfl04.rules.v1` (written today)

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `pool_generated_pt` | string | Version; time the quotes were read |
| `ticker`, `side`, `series`, `title` | string | Kalshi leg |
| `family`, `player_seg` | string | §5 |
| `game_key`, `kalshi_teams`, `offence`, `qb_group` | string | Join keys and the exposure unit |
| `ask`, `bid`, `mid`, `width` | float | Protected quote at pool time |
| `start_utc` | string | Kickoff from the pool |
| `nfl04_status`, `nfl04_tags`, `hold_z`, `def_qbhit_z` | string, string[], float | From the CLA-220 row |
| `checks.S2_prot_yes` | bool | Standing rule S2 |
| `checks.K1_row_usable` | bool | K1 |
| `checks.K2_price_band` | string | K2 |
| `checks.K3_tag_action` | string | `NONE`, `TIEBREAK_LAST`, `LOG_ONLY`, `NO_TAG_LOG_STATUS` |
| `checks.K4_group_cap_per_ticket` | int or null | 1 for a quarterback floor; 2 or 1 for a receiver floor; null outside the group caps |
| `rank_penalty` | 0 or 1 | K3 |
| `promoted`, `decision_used` | false | Constants while in shadow |

Real row from today's file [M]:

```json
{"schema_version":"cla315.nfl04.rules.v1","pool_generated_pt":"2026-12-27T08:05:23-08:00",
 "ticker":"KXNFLRECYDSPROT-26DEC28NYGDET-NYGMNABERS1-25","side":"yes","series":"KXNFLRECYDSPROT","family":"rc_floor",
 "game_key":"26DEC28NYGDET","kalshi_teams":"NYGDET","offence":"NYG","qb_group":"2026_16_NYG_DET:NYG",
 "player_seg":"NYGMNABERS1","title":"Malik Nabers: 25+","ask":0.94,"bid":0.86,"mid":0.9,"width":0.08,
 "start_utc":"2026-12-29T01:15:00+00:00","nfl04_status":"OK",
 "nfl04_tags":["OPP_QB_SACK_RISK","QB_SLOW_HOLD_CEIL","SLOW_VS_HEAT"],"hold_z":1.5851,"def_qbhit_z":0.7243,
 "checks":{"S2_prot_yes":true,"K1_row_usable":true,"K2_price_band":"BAND_90_95","K3_tag_action":"TIEBREAK_LAST",
           "K4_group_cap_per_ticket":1},
 "rank_penalty":1,"promoted":false,"decision_used":false}
```

### 7.2 Ticket audit row, `cla315.nfl04.ticket.v1` [P]

Written by the pre-bet audit as context. It never changes a check status while `promoted = false`.

```json
{"schema_version":"cla315.nfl04.ticket.v1","ticket_tag":"<label>","rung":"250","stake_usd":2.50,"wave_stake_usd":10.00,
 "n_legs":54,"nfl_pass_rec_legs":6,
 "groups":[{"qb_group":"2026_16_TEN_LV:LV","n_qb":1,"n_rc":1,"tight":false,"status":"NO_QB_HISTORY"}],
 "violations":[{"rule":"K4b_QB_WITH_RECEIVER","qb_group":"2026_16_TEN_LV:LV","tickers":["…","…"]}],
 "wave_group_share":{"2026_16_TEN_LV:LV":0.50},
 "promoted":false,"decision_used":false}
```

### 7.3 Post-mortem row, `cla315.nfl04.postmortem.v1` [P]

One row per graded NFL passing or receiving leg: `ticker`, `ticket_tag`, `result`, `ask`, `K2_price_band`, `nfl04_status`, `nfl04_tags`, `qb_group`, `group_misses_on_ticket`, `qb_and_receiver_comiss` (bool), `violations_at_entry`. Base rates to read misses against [M]:

| Quantity | Base rate |
|---|---|
| `SLOW_VS_HEAT` share of 90%+ receiver floors | 10.6% (412 of 3,901) [C] |
| Quarterback × receiver double miss, per same-offence pair | 1.7% observed (26 of 1,520) against 0.7% if independent |
| Receiver × receiver double miss, per pair | 0.6% (3 of 525) against 0.7% |
| Same-defence sack-under double miss, per pair | 0.24% (122 of 50,192) against 0.15% |

---

## 8. Worked examples

Quotes are the real protected asks at 8:05 AM PT today, before every remaining week-16 kickoff. Tags are from the CLA-220 slate file generated at 5:45 AM PT. These examples show the mechanics. They are not picks, and under K2 only three of these legs would qualify. The games' results are sealed.

**Today's pool through the rule engine** [M]: 151 NFL player legs, all `*PROT` YES (30 quarterback floors, 99 receiver floors, 22 rushing floors).

| Check | Count |
|---|---:|
| Row usable / `NO_QB_HISTORY` | 115 / 36 |
| `SECURE_96` / `BAND_90_95` / `BAND_85_89` / `BELOW_85` | 3 / 44 / 69 / 35 |
| Receiver floors given the 1c handicap (K3) | 18 |
| Tagged, log only (quarterback or rushing legs) | 7 |
| Quote wider than 5c | 48 |
| Quarterback and receiver floors at 90c+ (candidates below) | 47 |

### Example A — one ticket's NFL block of eight legs (K3, K4)

| Naive: top eight by ask | Ask | Rule-built | Ask |
|---|---:|---|---:|
| LV F. Mendoza pass yards 125+ | 0.97 | LV F. Mendoza pass yards 125+ | 0.97 |
| LV B. Bowers receptions 3+ | 0.96 | SF G. Kittle rec yards 20+ | 0.96 |
| SF G. Kittle rec yards 20+ | 0.96 | NYJ G. Wilson receptions 2+ | 0.95 |
| NYJ G. Wilson receptions 2+ | 0.95 | SF K. Allen receptions 2+ | 0.95 |
| SF K. Allen receptions 2+ | 0.95 | ATL K. Pitts receptions 2+ | 0.95 |
| ATL K. Pitts receptions 2+ | 0.95 | DET J. Gibbs receptions 2+ | 0.95 |
| DET J. Gibbs receptions 2+ | 0.95 | TEN E. Ayomanor receptions 2+ | 0.94 |
| SF C. McCaffrey receptions 2+ | 0.94 | TEN G. Helm receptions 2+ | 0.93 |
| **Product of asks** | **0.684** | | **0.663** |

Blocked on the way: Bowers (K4b: his quarterback Mendoza is already on the ticket), McCaffrey (K4c: third San Francisco receiver), Goff 1+ pass TD at 0.94 (K4b: Gibbs is already on the ticket). Each was replaced by a different player at the next best ask. Cost: the block's ask product falls from 0.684 to 0.663, which raises the block's implied multiple from 1.46x to 1.51x. Product of mids for the rule-built block: 0.545.

Extending to twelve legs adds J. Meyers receptions 2+ (0.93), then M. Nabers rec yards 25+ (0.94, tagged: the 1c handicap drops him behind Meyers), then S. Sanders pass yards 125+ (0.92, tagged, log only) and W. Howard pass yards 100+ (0.92, `NO_QB_HISTORY`, no action). Product of asks 0.491; of mids 0.357.

### Example B — the four-ticket ladder (K5)

NFL blocks of 4, 6, 8 and 10 legs for the 100x, 250x, 500x and 1000x tickets, dealt from the same 47 candidates [M].

| Ticket | NFL legs dealt (offence, ask) | Product of asks |
|---|---|---:|
| 100x | LV Mendoza pass yds (0.97) · TEN Ayomanor rec (0.94) · PIT Howard pass yds (0.92) · DAL Pickens rec (0.91) | 0.763 |
| 250x | LV Bowers rec (0.96) · DET Gibbs rec (0.95) · JAX Meyers rec (0.93) · CAR Tremble rec yds (0.92) · DAL Prescott pass yds (0.91) · LV Jeanty rec (0.91) | 0.646 |
| 500x | SF Kittle rec yds (0.96) · ATL Pitts rec (0.95) · DET Goff pass TD (0.94) · NYG Nabers rec yds (0.94, tight) · JAX Washington rec yds (0.92) · CAR Young pass yds (0.91) · NO Olave rec (0.90) · SF Allen rec yds 15+ (0.90) | 0.546 |
| 1000x | NYJ Wilson rec (0.95) · SF Allen rec (0.95) · SF McCaffrey rec (0.94) · TEN Helm rec (0.93) · CLE Sanders pass yds (0.92, tight) · LAC Johnston rec yds (0.92) · ARI Beck pass yds (0.91) · BAL Flowers rec (0.91) · ATL Pitts rec yds 15+ (0.91) · TB Egbuka rec (0.90, tight) | 0.453 |

What the caps did:

- No ticker appears twice (K5a). Eight groups sit on two tickets (LV, SF, ATL, DET, TEN, JAX, CAR, DAL); none on three (K5b).
- The three tight groups (NYG, CLE, TB) each sit on exactly one ticket.
- Las Vegas shows K4b at work: Mendoza is on the 100x ticket and his receivers Bowers and Jeanty on the 250x. They still fail together more often than chance, which is why the group counts as one exposure across both tickets.
- In dollars (K5c), with four $2.50 tickets: any one group rides on at most $5.00 of the $10.00 wave; a tight group on $2.50.
- A caveat the audit should print: K. Allen and K. Pitts each appear on two tickets with different stats. That is inside K5b but is one player twice in a wave. If the one-player-per-slate rule of CLA-268 is in force it is the tighter rule and wins.

### Example C — the price band (K2)

Among today's 47 candidates, three legs are `SECURE_96`: Mendoza pass yards 125+ (0.97, quote 8c wide, `NO_QB_HISTORY`), Kittle rec yards 20+ (0.96) and Bowers receptions 3+ (0.96). Mendoza and Bowers are one QB group, so K4b lets a ticket carry only one of them. A research ticket built under K2 would hold at most two NFL passing-game legs today.

Why the band dominates the tag: at the measured rates, an 85–95c NFL `*PROT` YES leg multiplies a ticket's expected value by 0.718 / 0.892 = 0.80. Five such legs multiply it by 0.34. The largest tag effect on record, the receiver-floor lead of −4.1 points at 93%, is a factor of 0.96 per leg.

### Example D — Dabble sack-under legs (dormant)

A candidate 16-leg slip holds five NFL sack-under legs: two Atlanta defensive backs (facing Tampa Bay's Mayfield, `RISK`), one Detroit defensive back (facing the Giants' McCarthy, `RISK`), one San Francisco defensive back (facing Kansas City's Mahomes, `CLEAN`) and one Jets linebacker at 91%.

- D1 removes the linebacker (not a defensive back, under 0.95).
- D3 allows one leg from a `RISK` defence, so one Atlanta leg goes; and four sack-under legs at most.
- D2 after promotion swaps the remaining `RISK` legs for defensive backs facing `NEUTRAL` or `CLEAN` offences.
- D5: each removal is filled from the backups with a different player, and the slip is rejected unless it has 16 legs.

Size: replacing two `RISK` legs (96.8%) with `NEUTRAL` legs (97.4%) multiplies the slip's all-hit probability by (0.974 / 0.968)² = 1.012; with `CLEAN` legs (98.0%), by 1.025.

### Example E — pair arithmetic for K4b and K5b

Two 93% legs. Independent: both hit 86.49%, both miss 0.49%. Quarterback plus his receiver (correlation 0.135): both hit 86.49% + 0.135 × 0.0651 = 87.37%, both miss 1.37%. A copied leg on two tickets: both tickets lose that leg together 7.00% of the time. So the order of concentration is copy (7.0%), split quarterback and receiver (1.4%), unrelated groups (0.5%). K5a removes the first; K4b and K5b bound the second.

---

## 9. Impact on the brief's priorities

| Priority | Rule | Expected effect | Evidence strength |
|---|---|---|---|
| Protected star floors | K2 band label; K3 handicap | K2 would remove most NFL `*PROT` YES floors under 96c; K3 moves one tagged receiver down one place | K2: six games, z = −2.1, consistent with earlier `*PROT` findings. K3: lead only |
| Right-tail breakouts | None | — | Null [C: CLA-130] |
| Tail-total and spread boosters | K6, K6b | NFL-04 gives boosters nothing. K6b keeps a NO-Over booster off tickets that hold a same-game passing floor | 15 of 16 worse [C]; K6b from sibling briefs [C] |
| Dabble 16-leg accuracy | D1–D5 | About +1.2% to +2.5% relative on slip all-hit probability per two swaps | Walk-forward, shrinking; dormant |
| Combo multiplier efficiency | K4, K5 | Example A: ask product 0.684 → 0.663 for the same leg count; no change in leg accuracy | Dependence z = 3.4; the price effect of same-offence legs on real RFQ quotes was not measured here |
| Pre-bet audit | §7.2 | Violations and group shares printed per ticket | Join proven on 688 graded legs and 151 pool legs |
| Post-mortem | §7.3 | Misses read against base rates | — |

---

## 10. Promotion criteria [P]

Nothing is promoted by this brief. Every probability-moving change must meet the standing bar: walk-forward and forward out-of-sample cluster-robust t ≥ 3.0, an entry in the multiple-testing ledger, a paper test on single contracts, the Dec 28 – Feb 25 holdout left untouched until the test is fixed, and Blaine's explicit yes.

| Rule | Gate | Pass condition | If it fails |
|---|---|---|---|
| K2 as a hard inclusion band | Forward count | 200+ graded pre-game NFL `*PROT` YES passing and receiving legs with a stored protected ask, from 25+ games: legs at 85c to under 96c hit at least 5 points under their ask with game-clustered t ≤ −3.0, and legs at 96c+ hit within 2 points of ask | If 85–95c legs come within 2 points of ask, drop K2 for NFL and say so |
| K3 handicap | CLA-220 gate G6 plus real legs | Receiver-floor gap z ≤ −2.5 on 600+ flagged walk-forward legs with walk-forward shift t ≤ −2; and 150+ flagged real receiver legs not above the unflagged rate | Remove the handicap after the 2028 season |
| K4a, K4b, K4c, K4d | Replay | On 150+ real tickets rebuilt both ways from the same candidate pools: the rule-built tickets' ask product is within 5% of the naive tickets' for the same leg count, and their realised all-hit rate is not lower | Keep as audit warnings only |
| K5a, K5b, K5c | Policy | Exposure caps cannot be proven on hit rate. They need Blaine's decision as a risk limit, then four slates of shadow waves showing the allocator fills every ticket without breaking S1–S6 | Stay as printed warnings |
| D1–D4 | CLA-220 gates G1–G4 | Unchanged from CLA-220 §8, including the owner decision to re-enable NFL on Dabble | Dormant |
| `QB_CHANGE` | Lead | Gap z ≤ −2.5 on 600+ flagged legs (300 now) | Log only |
| Port | Engineering | `python3 -m unittest …/test_leg_rules_nfl04.py` passes where Python runs, including parity with today's 151-row file | The jq programs stay the reference |

---

## 11. Test count and limitations

**Looks taken in this brief: about 54** (18 pair and all-hit cells on floors, 8 on sack-under legs, 2 cross-family, 3 quarterback-status contrasts, 8 real-leg tag contrasts, 6 real-leg pair cells, 9 ask-band cells). Add them to the multiple-testing ledger together with CLA-130's 212 and CLA-220's 8 on the same legs. Two results reach |z| ≥ 3, and both are dependence estimates, not betting edges: quarterback × receiver (z = 3.4) and same-defence sack-under pairs (z = 3.4). No tag contrast survives any correction.

- **Twin, not the stat.** `hold_z` is a box-score proxy for time to throw (r = 0.76). Weekly Next Gen Stats time to throw is still unread.
- **Box baselines.** §3.2–§3.4 measure dependence and gaps against box models, not prices. A market price may already carry some of the quarterback link.
- **Real-leg panel.** 688 legs is four times CLA-220's sample but still small in games for any one slice: six games for `*PROT` YES at 85–95c. Placement time is unknown for 604 legs, so some asks were taken in play. Legs were chosen by the bot, not sampled.
- **RFQ price of stacking not measured.** K4 is justified by exposure, not by a measured quote penalty. Earlier work found same-game stacking costs price rather than accuracy and that a flat per-leg penalty over-predicts real quotes [C: CLA-268, CLA-175].
- **The 1c handicap and the caps of two and four are choices**, sized to be cheap if the lead is noise. They are not fitted values.
- **Holdout hygiene.** The real-leg builder has no date filter; it returned no Dec 27 outcome today only because none was final. Add `game date ≤ 2026-12-26` before any re-run.
- **Team codes.** Two Kalshi code differences are mapped (`JAX`, `LA`). They covered all 688 graded legs and all 151 pool legs.
- **Python port unexecuted.**
- **Mixed season spans.** Same-defence sack-under pairs use 2022–2026; every other walk-forward table uses 2023–2026. The cross-family table keeps sack-under legs whose opposing quarterback has no window.
- **K5a is keyed on the ticker.** One player can still appear on two tickets with different markets (twice in Example B). The validator reports it; a per-player wave cap would be the stricter form.
- **Allocator log.** The skip list stops once all four tickets are full, so it shows 18 of the 19 undealt candidates.
- **Some outputs were printed, not saved** (ask-band shortfall, real-leg pairs, placed-ticket audit, sack-under cells). Their values are in the scripts README and the programs are saved.
- **Other agents edit the files cited.** `build_dabble16_v2.py` and the placer were not re-read in this session; consumer facts are as CLA-220 recorded them this morning.

---

## 12. Next steps [P]

| # | Ticket | Size | Depends on |
|---|---|---|---|
| T1 | Run the Python tests where Python runs; fix any difference from the jq outputs | Small | — |
| T2 | Write the leg row (§7.1) for every pre-kickoff pool on NFL slates; no consumer reads it | Small | T1 |
| T3 | Pre-bet audit prints the ticket row (§7.2): group counts, K4 and K5 violations, group share of wave stake in dollars. Context only | Small | T2 |
| T4 | Start the K2 forward count: store the protected ask and placement time for every NFL `*PROT` YES leg; grade weekly; report hit against ask by band with game clustering | Small | — |
| T5 | Post-mortem rows (§7.3) for every graded NFL leg, read against the base-rate table | Small | T2 |
| T6 | Add `QB_CHANGE` and `QB_NEW_0_2` to the CLA-220 builder as log-only fields | Small | — |
| T7 | Measure the RFQ price of a same-offence pair on paper quotes (the placer's dry run, not a research worker) so K4 can be costed | Medium | Blaine's go-ahead |
| T8 | Add a date filter to the real-leg builder before the next run | Small | — |

Standing rules are unchanged by anything here: Protected Picks on for every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips exactly 16 legs, a capped ceiling rung means a different player, stakes in dollars ($0 moved by this brief).

---

## Appendix. Sources

- Walk-forward legs: `CLA-130_scripts/legs_qb.jsonl`, `legs_rc.jsonl`, `legs_df2.jsonl`, `tf.jsonl`; `CLA-118_scripts/j.jsonl`.
- Shadow rows: `CLA-220_scripts/shadow_offence_2026.jsonl`, `shadow_slate_2026w16.jsonl`.
- Real legs: `data/real_kalshi_combos.jsonl` (grading rows and placement stamps), `research/loss_autopsy/legs_all.jsonl`.
- Quotes: `data/prewarm_pool/pool_20261227T0805.json` (read once, pre-kickoff).
- Catalog: `research/discovery/niche_micro_stats_catalog.md`, row NFL-04.
- Programs and port in `CLA-315_scripts/`: 19 `.jq` files (`a1`–`a7` walk-forward dependence, `b1`–`b6` real legs and placed tickets, `r0`–`r3` rule engine, picker, allocator, validator), `leg_rules_nfl04.py`, `test_leg_rules_nfl04.py`, `tests/validator_expected.json`, `README.md` (run commands and golden values).
- Outputs in `CLA-315_scripts/`: `floors90.jsonl`, `su.jsonl`, `tgp.jsonl`, `pair_floor.json`, `pair_su.json`, `pair_cross.json`, `nohist_rc.json`, `nfl_graded_rows.jsonl`, `placements.jsonl`, `nfl_graded_legs.jsonl`, `real_leg_tests.json`, `pool0805_nfl_player.jsonl`, `shadow_legs_2026-12-27_pool0805.jsonl`, `worked_examples_2026-12-27.json`.
- No SQLite database, `-wal` or `-shm` file was opened. No web source was used. No order, RFQ or production file was touched.
