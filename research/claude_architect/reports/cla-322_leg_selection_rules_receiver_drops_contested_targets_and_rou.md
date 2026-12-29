# CLA-322 — Leg-selection rules: receiver drops, contested targets and route role (NFL-11)

**Date:** 2026-12-27 (PT) · **Author:** Claude (Chief Quant & Pre-Live Auditor run) · **Scope:** NFL only (catalog item NFL-11; one of the six core sports)
**Status:** research specification and executed shadow prototype. No production code, gate, ticket, RFQ, stake or daemon was touched. Stake moved: **$0**.
**Builds on:** CLA-137 (walk-forward validation), CLA-227 (shadow feed `cla227.nfl11.v1`), and today's sibling leg-rule briefs CLA-312 to CLA-315. Files: `research/claude_architect/reports/CLA-322_scripts/`.

Evidence labels: **[M]** measured in this session, **[C]** cited from an earlier report, **[P]** proposal that needs Blaine's yes before any live use.

## Executive summary

1. **Drops, contested targets and route role do not earn a veto or a probability change on any receiver YES floor.** On 3,291 walk-forward floors rated 90%+ (2023–2026) the drop stand-in missed by +0.4 points (z 0.2), deep route role by −0.7 (z −0.6), and adding either to a snap-and-volume table left Brier unchanged (0.0649 vs 0.0649–0.0651) [M].
2. **Promoting a leg because of its role loses.** Legs that reach a 90% rating only after the depth-role split hit 90.2% against 91.9% predicted (1,971 legs, z −2.1). Role may break ties and demote; it must never promote [M].
3. **What does separate receiver floors is role size: snap share and targets per game.** A four-tier table (ELITE / CORE / FRINGE / PART) is calibrated walk-forward: 11,240 legs rated 85%+ hit 90.7% against 90.4% predicted; 6,170 rated 90%+ hit 92.7% against 92.4% [M]. Only ELITE receivers clear 90% at 2+ receptions and at 15+ and 20+ yards; CORE receivers clear it only at 10+ yards.
4. **The table does not beat the market on real legs.** On 135 graded Kalshi receiver YES legs with a stored ask, the ask scored Brier 0.180 and the table 0.197; a table-based include rule did not separate winners at 85c+ (11 of 13 against 32 of 36) [M]. The table is therefore an audit check and a third input to the existing "lowest of model and mid" rule, not a new gate.
5. **Today's placed receiver legs sit well above their role base rate.** The 22 WR/TE legs on the December 27 tickets average ask 0.898, stored model 0.843, role rate 0.737; 10 of 22 are on FRINGE or PART receivers; 13 of 22 have a stored model probability under 0.85 [M]. A sealed three-way forecast is registered in §6.3 (results not opened).
6. **Structure findings with evidence** [M]: two floors on the same receiver are one bet (correlation 0.70; both missed 55 times against 4.4 expected); two receivers on one offence are independent (0.04); route-role pairing does not matter. On today's tickets one receiver is on 15 of 28 tickets (51.5% of wave dollars) and 11 tickets pair a quarterback floor with his own receiver.
7. **Player NO ceilings stay excluded** (standing order). The topic's only repeatable signals live there: deep role −1.4 points (z −2.6), low relative catch rate −1.9 (z −2.0), part-time −2.1 (z −2.1) on the tightest NO rung [M].
8. **Deliverables:** rule set `cla322.nfl11.legrules.v1`, an executed Python engine with 13 passing tests, shadow rows for today's 8:05 AM pool and all 28 placed tickets, and promotion criteria (§8). Recommendation: everything stays in shadow.

---

## 1. What to do

### 1.1 Rules the data supports

| # | Rule | Evidence | Type |
|---|---|---|---|
| K8a | One leg per receiver per ticket | Same-player receptions × yards floors: correlation 0.70, z 7.5 [M] | Structure |
| K8b | At most two receivers per offence per ticket | Two-receiver blocks all hit 90.1% vs 88.0% if independent (445 blocks); three-receiver blocks 80.0% vs 82.2% (40 blocks) [M] | Structure |
| K8c | Never a quarterback floor with his own receiver's floor | Correlation 0.135–0.14 in CLA-313 and CLA-315 [C]; present on 11 of today's tickets [M] | Structure |
| K7 | No player NO ceilings | Standing order; deep, part-time and low-catch receivers under-hit by 1.4–2.1 points [M] | Standing |
| K9 | A receiver at its ticket cap is replaced by a different receiver, never by a tighter rung | Standing order; coded and tested in the picker | Standing |
| K2 | Part-time receivers (snap share under 0.50 or under 4 targets per game) are not anchors | Base rate 51.5% at 2+ receptions; real YES legs 13 of 21 [M] | Shadow veto [P] |
| K3 | Role-rate lint: flag when ask minus role rate is 10 points or more | Table calibrated walk-forward; not better than the ask on real legs [M] | Shadow lint [P] |

### 1.2 Findings that change current practice

- **The "90" tickets are not 90% on receivers by the program's own model.** On today's placed WR/TE legs only 5 of 22 carry a stored model probability of 0.90 or more [M]. CLA-313 found the same on the C90 tickets [C].
- **The pool offers `*PROT` floors on small-role receivers at 85–93c.** 54 of the 91 matched WR/TE legs in the 8:05 AM pool belong to FRINGE or PART receivers. Historically the best listed rungs hit 78–84% for FRINGE and 52–63% for PART [M].
- **Exposure is concentrated in one passing offence.** Jacksonville receivers are on 18 of 28 tickets, 60.6% of the day's $80.88 [M]; CLA-313 reported the same share from its own tagger [C].

### 1.3 What the data does not support

- A veto, haircut or promotion from drop rate, contested-target share, catch rate over expected, route depth or alignment on YES floors.
- A rule that pairs or separates receivers by route role (same-role pairs −0.06, different-role +0.08, neither reliable).
- Replacing the price anchor with the role table.

---

## 2. Scope, data and method

**How it was run.** Python ran in this session. Every number marked [M] comes from the scripts in `CLA-322_scripts/` (`p1_analysis.py`, `p3_run_d27.py`, `p5_real_leg_role_table.py`, `p6_model_vs_role.py`). No database was opened. No file outside the report folder was written.

| Source | Content | Used for |
|---|---|---|
| `CLA-227_scripts/stage_b_asof.jsonl` | 15,516 WR/TE player-games with a target, 2022–2026, as-of twins and same-game line | Role table, right-tail table |
| `CLA-227_scripts/wf_legs.jsonl` | 34,428 walk-forward legs 2023–2026 rated by the CLA-081 box model, ten leg classes | Floor and ceiling cells, pair dependence |
| `CLA-315_scripts/nfl_graded_legs.jsonl` | 688 unique graded Kalshi NFL legs, October 4 – December 26 | Real-leg test (471 receiver legs joined) |
| `CLA-227_scripts/shadow_nfl11_2026w16.jsonl` | Pre-kickoff feed for the December 27–28 games | Today's tags |
| `data/prewarm_pool/pool_20261227T0805.json` | 8:05 AM PT candidate pool | Worked examples |
| `data/real_bets/2026-12-27_*.json` | 28 placement receipts (no outcomes) | Ticket lint, exposure |

**Timing discipline.** Every feature is computed from games strictly before the game being predicted (CLA-227 stage B). Tables are trained on earlier seasons and tested on the next (2023, 2024, 2025, 2026). The real-leg test rebuilds the table from player-games before each leg's game week. Results for games on or after December 27 were not opened; today's rows are tags and forecasts only.

**Standard errors** are clustered by game. z is the summed residual divided by the root of summed squared per-game residuals.

**Baselines.** The walk-forward panels use model ratings, not prices. Only §4.7 uses real asks.

**Known bias.** The role table is built from player-games with at least one target. Among 4,893 model-rated YES floors only 4 were zero-target games (0.08%), so the effect on high floors is small, but the table's rates are upper bounds [M].

---

## 3. Definitions

All features come from the CLA-227 feed; definitions are as documented in `CLA-227_scripts/README.md` and were not re-derived here.

| Field | Definition |
|---|---|
| Window | Last 8 targeted games strictly before the game; usable when it holds 4+ games and 15+ targets |
| `snsh8` | Mean offensive snap share over the window |
| `snmin4` | Lowest snap share in the last 4 games |
| `tpg8` | Window targets ÷ window games |
| `adot8` | Air yards ÷ targets over the window |
| Depth role | `deep` if `adot8` ≥ prior-season 67th percentile (WR 12.0, TE 7.4); `shallow` if under the 33rd (WR 9.4, TE 5.8); else `mid` |
| `croe8` | Catch rate minus expected catch rate by target depth (curve frozen on 2020–2021) |
| `crel8` | `croe8` minus the same measure for the receiver's quarterbacks. This is the free stand-in for drops |
| Low relative catch | `crel8` below the prior-season 10th percentile (WR −0.070, TE −0.048) |
| Charted drops, contested targets | PFF snapshot of 2026-12-26; display only, because a single snapshot leaks future games into any backtest (CLA-137 [C]) |

**Role tiers (new in this brief)**

| Tier | Rule | Player-games 2022–2026 |
|---|---|---|
| ELITE | `snsh8` ≥ 0.80 and `tpg8` ≥ 8 | 1,077 |
| CORE | `snsh8` ≥ 0.65 and `tpg8` ≥ 6, not ELITE | 2,530 |
| FRINGE | `snsh8` ≥ 0.50 and `tpg8` ≥ 4, not CORE | 3,490 |
| PART | Anything lower | 4,896 |
| NO_ROLE_DATA | No feed row (running backs, unmatched names) or window too short | — |

---

## 4. Evidence

### 4.1 Drops, contested targets and route role on YES floors [M]

Walk-forward floors rated 90%+ by the CLA-081 model, receptions and yards pooled, 2023–2026.

| Cell | Legs | Games | Hit | Rated | Gap (pts) | z | Brier |
|---|---|---|---|---|---|---|---|
| All | 3,291 | 930 | 93.95% | 94.07% | −0.12 | −0.2 | 0.0565 |
| Deep role | 813 | 442 | 92.74% | 93.45% | −0.71 | −0.6 | 0.0677 |
| Mid role | 1,313 | 552 | 93.91% | 94.19% | −0.28 | −0.3 | 0.0570 |
| Shallow role | 1,165 | 514 | 94.85% | 94.36% | +0.49 | 0.6 | 0.0483 |
| Low relative catch (drop stand-in) | 154 | 94 | 93.51% | 93.07% | +0.43 | 0.2 | 0.0601 |
| Catch rate over expected under −0.05 | 213 | 116 | 94.37% | 93.14% | +1.23 | 0.6 | 0.0531 |
| Tight ends | 499 | 312 | 94.99% | 93.34% | +1.65 | 1.5 | 0.0482 |
| Wide receivers | 2,792 | 872 | 93.77% | 94.20% | −0.43 | −0.7 | 0.0580 |
| Snap share 0.65–0.80 | 977 | 464 | 92.53% | 93.51% | −0.98 | −1.0 | 0.0692 |
| Snap share 0.80+ | 2,205 | 764 | 94.65% | 94.37% | +0.28 | 0.5 | 0.0504 |
| 4–6 targets per game | 78 | 65 | 88.46% | 92.02% | −3.56 | −1.0 | 0.1031 |
| 8+ targets per game | 2,049 | 717 | 94.92% | 94.98% | −0.06 | −0.1 | 0.0481 |

No cell reaches |z| = 2. No part-time receiver had a floor rated 90%+.

At 95%+ the deep-role cell is the weakest but still unproven: receptions 94.1% against 96.9% rated (101 legs, z −1.2); yards 93.5% against 95.7% (185 legs, z −1.2). That is a tie-break, not a rule.

Charted contested-target share and alignment were null even with the snapshot leak in CLA-137 [C]. Missed 90%+ floors are volume failures 63% (15+ yards) to 78% (2+ receptions) of the time; the catch shortfalls that remain had no pre-game signal [C].

### 4.2 Does role add to snap share and volume? [M]

A cell table on snap band × volume band (A), then with depth role added (B), then with the drop stand-in added (C). Trained on earlier seasons, tested on 85,743 player-game-rungs (2+, 3+, 4+ receptions; 15+ to 50+ yards).

| Selection | Legs | Hit | Brier A | Brier B (+ route role) | Brier C (+ drop stand-in) |
|---|---|---|---|---|---|
| A rates 85%+ | 6,914 | 90.05% | 0.0893 | 0.0895 | 0.0893 |
| A rates 90%+ | 1,910 | 93.04% | 0.0649 | 0.0649 | 0.0651 |
| All rows | 85,743 | — | 0.19326 | 0.19330 | 0.19295 |

| Legs that enter the 90% set only because of… | Legs | Hit | Predicted | Gap | z |
|---|---|---|---|---|---|
| Route role (B) | 1,971 | 90.21% | 91.92% | −1.72 | −2.1 |
| Drop stand-in (C) | 1,799 | 89.77% | 91.24% | −1.47 | −1.6 |

Raw rates inside the CORE-or-better cell do differ on receptions floors (2+ receptions: deep 89.3%, mid 91.2%, shallow 93.2%; low relative catch 86.3% on 240 games against 91.6%). On yards floors they do not (15+ yards: 89.5%, 90.4%, 90.9%). The differences do not survive as walk-forward shifts, which is why they are used only to order equal legs (§5.1 K5).

### 4.3 The role-tier table, walk-forward [M]

Rates on the test seasons, table trained on earlier seasons only.

| Tier | Rung | Games | Hit | By season 2023 / 24 / 25 / 26 |
|---|---|---|---|---|
| ELITE | 2+ receptions | 828 | 95.2% | 94.0 / 97.8 / 94.6 / 93.8 |
| ELITE | 3+ receptions | 828 | 88.3% | 87.3 / 92.6 / 85.1 / 87.6 |
| ELITE | 10+ yards | 828 | 96.1% | 96.0 / 97.0 / 95.5 / 95.9 |
| ELITE | 15+ yards | 828 | 94.8% | 94.4 / 96.5 / 93.1 / 95.2 |
| ELITE | 20+ yards | 828 | 92.4% | 92.0 / 95.2 / 90.1 / 91.7 |
| ELITE | 25+ yards | 828 | 89.7% | 89.2 / 91.7 / 87.6 / 90.3 |
| ELITE | 30+ yards | 828 | 84.5% | 82.1 / 87.4 / 83.2 / 86.2 |
| CORE | 2+ receptions | 1,991 | 89.5% | 90.4 / 88.8 / 89.8 / 88.8 |
| CORE | 3+ receptions | 1,991 | 77.3% | 78.8 / 77.0 / 76.6 / 76.3 |
| CORE | 10+ yards | 1,991 | 92.4% | 92.9 / 93.3 / 92.5 / 90.3 |

Full-sample rates used for today's tags (`role_floor_table_live.json`, 2022 through December 26):

| Tier | 2+ rec | 3+ rec | 4+ rec | 10+ yds | 15+ yds | 20+ yds | 25+ yds | 30+ yds | 40+ yds |
|---|---|---|---|---|---|---|---|---|---|
| ELITE | 94.2% | 87.0% | 76.6% | 95.5% | 93.7% | 90.5% | 87.7% | 83.0% | 74.2% |
| CORE | 89.8% | 77.5% | 62.7% | 92.6% | 88.5% | 83.9% | 78.5% | 73.4% | 62.3% |
| FRINGE | 77.8% | 58.4% | 38.9% | 83.6% | 75.8% | 67.3% | 59.8% | 52.4% | 40.1% |
| PART | 51.5% | 29.5% | 15.9% | 63.4% | 52.3% | 42.5% | 35.0% | 29.5% | 19.5% |

Calibration of the table as a leg rating:

| Predicted band | Legs | Games | Hit | Predicted | Gap | z | Brier | Brier of a constant |
|---|---|---|---|---|---|---|---|---|
| 90%+ | 6,170 | 1,012 | 92.71% | 92.44% | +0.26 | 0.6 | 0.0673 | 0.0676 |
| 85–90% | 5,070 | 1,012 | 88.34% | 87.83% | +0.51 | 0.9 | 0.1029 | 0.1030 |
| 85%+ | 11,240 | 1,012 | 90.74% | 90.37% | +0.37 | 0.8 | 0.0834 | 0.0840 |
| 80–85% | 5,058 | 1,035 | 84.70% | 82.71% | +1.99 | 3.6 | 0.1303 | 0.1296 |

The 90%+ band held in each season (92.7%, 93.5%, 92.1%, 92.6%). The table is calibrated but barely sharper than a constant inside a band, the same pattern CLA-227 found for the box model [C].

### 4.4 Independence [M]

One 90%+ floor per receiver per game; pairs inside one game.

| Pair | Pairs | Games | Residual correlation | z | Both missed | Expected if independent |
|---|---|---|---|---|---|---|
| Same receiver, receptions × yards | 1,338 | 795 | 0.70 | 7.5 | 55 | 4.4 |
| Two receivers, same offence | 565 | 408 | 0.04 | 0.7 | 3 | 2.2 |
| — WR with WR | 333 | 287 | 0.04 | 0.5 | 2 | 1.2 |
| — WR with TE | 232 | 180 | 0.04 | 0.4 | 1 | 1.0 |
| — same route role | 171 | 156 | −0.06 | −2.1 | 0 | 0.6 |
| — different route role | 394 | 300 | 0.08 | 1.0 | 3 | 1.6 |
| Opposing offences | 988 | 497 | −0.02 | −0.7 | 3 | 3.8 |

The same-role z of −2.1 rests on zero double misses against 0.6 expected; it is not a basis for a rule. CLA-313 and CLA-315 measured receiver-to-receiver dependence at 0.00–0.01 on other panels [C]; this agrees.

Whole-offence blocks: one receiver floor 92.7% (941 blocks); two 90.1% against 88.0% if independent (445); three 80.0% against 82.2% (40).

### 4.5 Right-tail breakouts by role [M]

Share of games reaching the mark, 2023–2026, as-of role.

| Volume | Position, role | Games | 80+ yards | 100+ yards | 7+ receptions |
|---|---|---|---|---|---|
| 8+ targets | WR deep | 235 | 34.9% | 21.3% | 25.5% |
| 8+ targets | WR mid | 418 | 37.3% | 23.2% | 35.7% |
| 8+ targets | WR shallow | 362 | 37.9% | 23.8% | 37.6% |
| 6–8 targets | WR deep | 574 | 27.2% | 15.2% | 13.1% |
| 6–8 targets | WR mid | 497 | 23.3% | 10.9% | 17.9% |
| 6–8 targets | WR shallow | 408 | 22.3% | 14.2% | 19.6% |
| 6–8 targets | TE (all roles) | 415 | 11.4–15.4% | 2.9–6.3% | 17.4–22.1% |
| 4–6 targets | WR deep | 700 | 13.6% | 6.1% | 4.7% |
| 4–6 targets | WR mid | 549 | 9.3% | 4.0% | 5.5% |
| 4–6 targets | WR shallow | 577 | 8.5% | 3.1% | 8.8% |

Breakouts are a volume effect. Route depth matters only for low-volume receivers, where a deep role roughly doubles the 100-yard rate (6.1% against 3.1%). A "NO 100+" on an 8-target wide receiver is a 76–79% leg; it reaches 94%+ only under 6 targets, which is where the deep and part-time shortfalls in §4.6 sit.

### 4.6 NO ceilings (excluded by standing order) [M]

Tightest NO rung rated 90%+, 2023–2026.

| Cell | Market | Legs | Hit | Rated | Gap | z |
|---|---|---|---|---|---|---|
| Deep role | Yards | 2,454 | 92.62% | 94.02% | −1.40 | −2.6 |
| Low relative catch | Yards | 817 | 92.17% | 94.03% | −1.86 | −2.0 |
| Part-time | Yards | 703 | 92.03% | 94.16% | −2.12 | −2.1 |
| Part-time | Receptions | 703 | 91.47% | 93.55% | −2.08 | −2.0 |
| Shallow role | Yards | 2,224 | 94.47% | 94.03% | +0.44 | 0.9 |

These repeat CLA-227 [C]. For completeness: the 124 real NO receiver legs bought at 85c+ hit 95.2% against a 92.8% mean ask (z 1.1), and the 11 on low-relative-catch receivers hit 8 [M]. Nothing here argues for reopening the exclusion.

### 4.7 Real graded Kalshi receiver legs [M]

471 of 571 graded receiver legs joined to an as-of role row (69 games for YES legs). Timing is unknown for 244 of the 258 YES legs, so some were bought in play; treat the asks with care.

| Set | Legs | Games | Hit | Mean ask | Mean role rate | Brier (ask) | Brier (role) |
|---|---|---|---|---|---|---|---|
| YES with a stored ask | 135 | 37 | 74.8% | 79.8% | 73.5% | 0.180 | 0.197 |
| YES at 85c+ | 49 | 22 | 87.8% | 89.0% | 78.9% | 0.108 | 0.138 |
| `*PROT` YES, all | 58 | 8 | 75.9% | — | 73.4% | — | 0.185 |
| `*PROT` YES with ask | 30 | 5 | 66.7% | 85.6% | — | 0.235 | — |
| `*PROT` YES at 85c+ | 15 | 4 | 80.0% | 91.1% | 81.2% | 0.168 | 0.157 |

Readings:

- Overall the ask is the better forecast. The role table under-predicts expensive non-protected legs by about 9 points.
- On `*PROT` legs the role rate tracked outcomes and the ask did not, but this is four to eight games and largely the same legs behind the shortfall CLA-315 reported today (71.8% against 89.2%) [C]. It is not independent confirmation.
- The include rule on legs bought at 85c+: at an 85% floor, included 11 of 13 (84.6%), excluded 32 of 36 (88.9%). At 90%: included 2 of 3, excluded 41 of 46. **No separation.**
- By tier, YES legs: ELITE 33 of 53, CORE 68 of 85, FRINGE 76 of 99, PART 13 of 21. PART legs with an ask hit 7 of 13 against a 70.4% mean ask (z −0.9).

### 4.8 Production model against the role table on today's legs [M]

Pre-bet fields only.

| Set | Legs | Mean ask | Mean mid | Mean stored model p | Mean role rate | Model p ≥ 0.90 | Model p < 0.85 | Ask − role ≥ 10 pts |
|---|---|---|---|---|---|---|---|---|
| 8:05 AM pool, WR/TE | 91 | 0.877 | 0.853 | 0.848 | 0.772 | 21 | 42 | 41 |
| Placed, unique WR/TE | 22 | 0.898 | 0.881 | 0.843 | 0.737 | 5 | 13 | 18 |

The production model sits between the ask and the role rate. Eight pool legs (running backs) have no model probability at all.

### 4.9 Ledger of looks

328 cell-level contrasts were computed (`p7_count_looks.py`): 210 role cells, 10 table comparisons, 4 calibration bands, 16 pair and block cells, 61 real-leg cells and 27 role-table scores on real legs. About 15 would exceed |z| = 2 by chance; 13 did.

| Group | Cells at \|z\| ≥ 2 | Reading |
|---|---|---|
| Walk-forward YES floors | 4 | All four are cells where every leg hit (15 to 30 legs); the clustered error is meaningless there |
| Walk-forward NO ceilings | 7 | Six negative (deep, low relative catch, part-time, snap share under 0.50, high catch rate on receptions); one positive (tight ends at 100+ yards, z 3.0). Excluded by standing order |
| Real YES legs at 85c+ | 2 | Mid-role 19 of 19 and tight ends 10 of 10; again all-hit cells |

Nothing is promoted on this brief's evidence. Add 328 to the multiple-testing ledger.

---

## 5. The rules — `cla322.nfl11.legrules.v1` (shadow only)

### 5.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

Protected Picks stays on for every ticket. Every YES player prop is a `*PROT` market.

| # | Rule | Threshold | Action |
|---|---|---|---|
| K1 | Series | YES receiver prop not on `KXNFLRECPROT` / `KXNFLRECYDSPROT` | BLOCK |
| K2 | Role inclusion | PART tier | VETO as an anchor [P] |
| K3 | Leg probability | `p_used` = lowest of role rate, mid and stored model p; require `p_used` ≥ Blaine's requested floor | VETO below floor [P] |
| K4 | Price band | Ask 85c to under 95.5c on a `*PROT` YES | Tag `PROT_BAND_85_95`; existing haircut work applies (CLA-205, CLA-210, CLA-315 [C]) |
| K5 | Drop and route role | Low relative catch or deep role, receptions floors only | 1c ordering handicap each; never changes `p_used` |
| K6 | Role stability | `snmin4` under 0.40 | Tag `ROLE_UNSTABLE`; audit only |
| K7 | Player NO ceilings | Any NO side on a receiver prop | BLOCK (standing order) |
| K8a | Same receiver | More than one leg per receiver per ticket | Violation |
| K8b | Same offence | More than two receivers per offence per ticket | Violation |
| K8c | Passing tree | Quarterback floor with own receiver's floor | Violation |
| K9 | Wave exposure [P] | A receiver on more than 2 tickets of a ladder wave; an offence on more than 50% of wave dollars | Skip to a different receiver; never a tighter rung |
| K10 | Boosters | Receiver floor in a game that also carries a NO-Over tail total | Keep the tail total 24+ points above the close, or drop the receiver from that ticket (CLA-313 [C]: −0.05 at +17, zero by +24) |

Eligible rungs implied by K3 when price and model agree:

| Requested floor | ELITE | CORE | FRINGE | PART |
|---|---|---|---|---|
| 90% | 2+ receptions; 10+, 15+, 20+ yards | 10+ yards | none | none |
| 85% | adds 3+ receptions; 25+ yards | adds 2+ receptions; 15+ yards | none | none |

Dollar form of K9 for a five-ticket wave at $2.50 per ticket ($12.50): a receiver on at most two tickets is at most $5.00; an offence at most $6.25. These are variance controls. They need Blaine's decision, not a t-stat.

Ladder guidance: receivers are best used at the 100x and 250x rungs, where each ticket needs fewer legs. At 500x and 1000x the ticket needs many more legs, and after ELITE and CORE receivers are used once the remaining candidates are FRINGE. Fill those rungs from other sports rather than descending the receiver tiers.

### 5.2 Dabble 16-leg slips

CLA-315 reports that the Dabble builder currently excludes NFL [C]; I did not verify that. These rules apply if NFL receiver legs are used.

| # | Rule |
|---|---|
| D1 | Exactly 16 legs, always. |
| D2 | Receiver "more than" legs only from ELITE receivers and only at a line at or below the 90% rungs in §5.1. If Dabble lists no such line for the player, skip the player. |
| D3 | No "less than" pick on a receiver with 6+ targets per game (100-yard rate 11–24%), a deep role, a part-time role or low relative catch. |
| D4 | One leg per receiver, at most two receivers per offence, at most four receiver legs per slip. |
| D5 | A vetoed or capped receiver is replaced by a different player. The slip stays at 16. |

Why D2 is strict: sixteen legs at 94% each win 37% of the time; at 95%, 44%; at 97%, 61%. Swapping one 97% leg for a 90% receiver floor multiplies the slip's chance by 0.93.

### 5.3 Pre-bet audit and post-mortem

Pre-bet, per receiver leg: tier, `snsh8`, `tpg8`, depth role, tags, role rate, mid, stored model p, `p_used`, decision, and the ticket's K8 violations. Per wave: tickets and dollars per receiver and per offence.

Post-mortem, classify each missed receiver floor from the box score:

| Class | Test |
|---|---|
| EXIT | Game snap share under 60% of `snsh8` |
| VOLUME | Targets at or under half of `tpg8` with normal snaps |
| CATCH | Targets at 75%+ of `tpg8` and catch rate 25 points under expected (this is where drops and contested targets show up) |
| QB | Main passer was not the expected starter |
| OTHER | None of the above |

CLA-137 found volume behind 63–78% of floor misses [C]. If CATCH misses ever exceed a third over 100 graded misses, reopen the drop stand-in.

---

## 6. Worked examples (pre-bet information only)

### 6.1 The 8:05 AM pool through the rules

99 NFL receiver `*PROT` YES legs. Tiers: ELITE 7, CORE 30, FRINGE 45, PART 9, no role data 8.

| Floor | INCLUDE | VETO | REVIEW |
|---|---|---|---|
| 90% | 0 | 91 (82 below floor, 9 part-time) | 8 |
| 85% | 6 | 85 | 8 |

Of the 82 non-part-time legs, 72 had both a role rate and a mid under 0.90; 9 had a mid at 0.90+ with a role rate under it; 1 the reverse; none had both.

The six includes at an 85% floor, in picker order:

| Receiver | Leg | Ask | Tier | Role rate | `p_used` | Tags |
|---|---|---|---|---|---|---|
| Jakobi Meyers (JAX) | 2+ receptions | 0.93 | CORE | 0.898 | 0.898 | wide quote |
| KC Concepcion Jr. (CLE) | 2+ receptions | 0.91 | CORE | 0.898 | 0.892 | — |
| Garrett Wilson (NYJ) | 2+ receptions | 0.95 | CORE | 0.898 | 0.898 | low relative catch (ordered down 1c) |
| Emeka Egbuka (TB) | 2+ receptions | 0.90 | CORE | 0.898 | 0.863 | — |
| Caleb Douglas (MIA) | 15+ yards | 0.87 | CORE | 0.885 | 0.855 | deep role |
| Mack Hollins (NE) | 10+ yards | 0.87 | CORE | 0.926 | 0.855 | — |

### 6.2 Single legs

- **CeeDee Lamb 40+ yards, ask 0.90.** ELITE (snap 0.853, 10.9 targets). Role rate 74.2%, stored model 0.895. `p_used` 0.742: VETO at either floor. The tier average understates a 10.9-target receiver, which is exactly why the lint is a flag and not a gate.
- **Josh Downs 2+ receptions, ask 0.85.** Snap share 0.455, 5.25 targets: PART. K2 veto regardless of price. Stored model 0.816.
- **Xavier Restrepo 3+ receptions, ask 0.90.** Snap share 0.389, 4.4 targets, `ROLE_UNSTABLE`. Role rate 29.5%, stored model 0.758. Either his role changed this week and the market knows it, or the price is wrong. The rule sends this to a human rather than a ticket.
- **Ashton Jeanty 2+ receptions, ask 0.91.** Running back, no feed row, no model probability: REVIEW. The feed covers WR and TE only.

### 6.3 Today's placed tickets (receipts; results not opened)

28 tickets, $80.88. 20 carry NFL receiver legs; 26 unique receiver legs (22 WR/TE, 4 running back).

| Check | Result |
|---|---|
| Tier mix of the 22 | ELITE 3, CORE 9, FRINGE 8, PART 2 |
| K2/K3 at a 90% floor | 22 of 22 vetoed |
| K8c quarterback with own receiver | 11 tickets |
| K8b three receivers from one offence | 2 tickets |
| K8a same receiver twice | 1 ticket (three receivers) |
| Receivers over the 2-ticket cap | 12 of 16 |

| Receiver / offence | Tickets | Dollars | Share of $80.88 |
|---|---|---|---|
| Parker Washington | 15 | $41.66 | 51.5% |
| Jakobi Meyers | 14 | $39.12 | 48.4% |
| CeeDee Lamb | 10 | $29.43 | 36.4% |
| Jacksonville offence | 18 | $49.01 | 60.6% |
| Las Vegas offence | 11 | $31.81 | 39.3% |

**Sealed forecast for the 22 WR/TE legs** (to be scored once Blaine opens December 27 results):

| Forecaster | Expected hits of 22 |
|---|---|
| Role table | 16.2 |
| Stored production model | 18.6 |
| Ask | 19.8 |

The legs share three games, so one slate cannot settle it. It is the first forward data point for gate G1.

### 6.4 Rung switch at a cap

Jakobi Meyers 2+ receptions is on two tickets of a wave already. For the third ticket the picker skips Meyers entirely and takes KC Concepcion Jr. 2+ receptions. It does not take Meyers 15+ yards, and it does not move to a tighter rung on anyone (`test_picker_switches_player_at_cap_and_keeps_one_leg_per_receiver`).

### 6.5 Same-receiver stack

A ticket holding Lamb 4+ receptions and Lamb 40+ yards has one receiver risk, not two. On the walk-forward panel both floors missed together 12 times as often as independence predicts. K8a keeps the one with the higher `p_used`.

---

## 7. Prototype

Executed in this session: `cla322_receiver_leg_rules.py` (pure functions, no network or database), `test_cla322_receiver_leg_rules.py` (13 tests, all passing), and the run scripts.

### 7.1 Pseudocode

```
table = build_role_table(as-of player-games before the slate)        # tier -> stat distributions

for leg in pool:
    pl = parse_leg(leg)                                              # series, market, rung, side, bid/ask/mid
    if pl is not an NFL receiving or passing prop: skip
    if receiver and side == NO:            BLOCK  (K7)
    if receiver and series not *PROT:      BLOCK  (K1)
    row = feed[(game teams, name key)]                               # suffix-insensitive name key
    if row missing or window < 4 games / 15 targets:  REVIEW
    if status != OK:                       VETO
    tier   = tier_of(snsh8, tpg8)
    p_role = share of tier games with stat >= rung
    p_used = min(p_role, mid, model_p)                               # whichever are present
    tags  += WIDE_QUOTE (> 5c), PROT_BAND_85_95, DEEP_ROLE, LOW_REL_CATCH, ROLE_UNSTABLE
    if tier == PART:                       VETO  (K2)
    elif p_used < floor:                   VETO  (K3)
    else:                                  INCLUDE
    order_p = p_used - 0.01 * (DEEP_ROLE + LOW_REL_CATCH)            # receptions floors only

validate_ticket(rows):  K8a (same receiver), K8b (> 2 per offence), K8c (QB with own receiver)
pick_receivers(rows, used_counts): best order_p first; skip a receiver at its cap; never a tighter rung
wave_exposure(tickets): dollars and tickets per receiver and per offence, with cap flags
```

### 7.2 Shadow-output schema

Leg row (`shadow_legs_2026-12-27_pool0805.jsonl`):

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla322.nfl11.legrules.v1` |
| `mode`, `source` | string | `shadow`; pool or receipt name |
| `ticker`, `series`, `side`, `market`, `rung` | — | Leg identity; market is `rec` or `recy` |
| `player`, `player_id`, `team`, `position`, `game_key` | — | Join keys |
| `prot`, `bid`, `ask`, `mid`, `model_p` | — | Quote and stored model probability |
| `tier`, `snsh8`, `snmin4`, `tpg8`, `adot8`, `crel8`, `croe8`, `depth_role`, `snap_role` | — | Role inputs |
| `charted_drop_rate_display_only`, `charted_contested_targets_display_only` | number | PFF snapshot; never used by a rule |
| `p_role`, `p_role_n`, `p_used`, `order_p`, `floor` | number | Role rate, its sample, the probability used, ordering key |
| `decision`, `decision_floor85` | string | INCLUDE, VETO, BLOCK, REVIEW |
| `tags`, `reasons` | list | Audit tags and rule codes |

Ticket row (`shadow_tickets_2026-12-27.jsonl`): `id`, `stake`, `n_legs`, `rc_legs`, `qb_legs`, `tiers`, `decisions`, `violations`, `n_viol`.

To be appended after grading: `result`, `miss_class` (§5.3), `targets`, `snap_share_game`.

---

## 8. Promotion criteria [P]

Nothing here goes into live parlays, Dabble slips or live model code until Blaine has seen it and said yes. Tests run on single contracts on paper first.

| Gate | Claim | Pass | Retire |
|---|---|---|---|
| G1 | Role-rate lint (ask − role rate ≥ 10 points) marks weaker `*PROT` receiver floors | Flagged legs at 85c+ hit 5+ points below unflagged, game-clustered t ≤ −3.0, on 300+ flagged legs and 40+ games; unflagged legs within ±2 points of their mid | Gap inside ±2 points after 300 flagged legs |
| G2 | PART veto | PART legs at 85c+ hit 8+ points below ask, t ≤ −3.0, 100+ legs, 25+ games | Gap inside ±3 points after 100 legs |
| G3 | Receptions ordering handicap (deep role, low relative catch) | Handicapped legs hit 2+ points below unhandicapped legs of equal `p_used`, t ≤ −3.0 | No difference after 500 legs |
| G4 | Structure caps K8, K9 | Blaine's decision. Report double-miss counts and worst-case dollars monthly | — |

Rules for every gate: forward t-stat of 3.0 or more in size; count this brief's 328 looks in the multiple-testing ledger; keep the holdout untouched (December 27 onward); score against the mid, not the model.

---

## 9. Limits and what was not verified

- **The role table excludes zero-target games.** Small for high floors (0.08%), unmeasured for FRINGE and PART.
- **Tiers are coarse.** A 10.9-target receiver gets the 8+ average. A continuous version would narrow the gap to price; I did not build one because CLA-081 already is one and is the stored model.
- **A trailing window lags role changes.** Injuries to a starter promote a backup before his window shows it. The market sees the news; the table does not.
- **Real-leg timing.** 244 of 258 real YES legs have unknown purchase time. Some were in play.
- **The `*PROT` shortfall is not new evidence.** My 58 protected legs overlap the sibling briefs' sample; four to eight games.
- **Running backs are outside the feed.** Eight pool legs and four placed legs got REVIEW.
- **Not read:** `fast_parlay_placer.py`, `prewarm_pool.py`, the Dabble builder. I make no claim about how the floor is applied in production; the statement that the "90" label follows the ask comes from stored fields and from CLA-313 [C].
- **Feature definitions** are taken from the CLA-227 README, not re-derived.
- **Charted drops and contested targets** remain a single leaky snapshot. A dated weekly archive is the only way to test them properly; none exists on disk.

---

## 10. Files (`research/claude_architect/reports/CLA-322_scripts/`)

| File | Content |
|---|---|
| `cla322_receiver_leg_rules.py` | Rule engine (executed) |
| `test_cla322_receiver_leg_rules.py` | 13 tests, passing |
| `p1_analysis.py`, `analysis.json` | Role cells, table comparisons, pair dependence, right tail, real-leg cells |
| `p3_run_d27.py`, `p3_out.json` | Tier-table walk-forward, pool and receipt runs |
| `p5_real_leg_role_table.py`, `p5_out.json` | Role table scored on real graded legs |
| `p6_model_vs_role.py`, `p6_out.json` | Stored model against role rate; sealed forecast |
| `role_floor_table_live.json` | Tier × rung rates through December 26 |
| `real_rc_legs_roles.json` | 471 real receiver legs with as-of roles |
| `shadow_legs_2026-12-27_pool0805.jsonl` | 99 shadow leg rows |
| `shadow_tickets_2026-12-27.jsonl` | 28 shadow ticket rows |
| `p7_count_looks.py` | Count of looks and list of cells at \|z\| ≥ 2 |
| `p0_inspect.py`, `p2_print.py`, `p4_print.py` | Inspection and print helpers |
