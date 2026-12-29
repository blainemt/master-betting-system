# CLA-205 — Follow-through on CLA-173 ("By sport")

Worker 7, 2026-12-27 (run 2:31–3:01 AM PT). Research and spec only. Nothing here was wired, placed, committed or pushed. No SQLite file was opened. No RFQ was created. No production file was edited.

## 0. Read this first

**Verdict: nothing is promoted. CLA-173's rejection of sport as a calibration or selection feature stands on wider Dec 26 data. Two of its open leads get weaker or sharper, and one new lead replaces a "by sport" idea with a "by class" one.**

| CLA-173 item | CLA-173 said | After this follow-through |
|---|---|---|
| Sport-specific shift on the price | Reject | **Reject, confirmed.** On a Dec 26 leg set 26% larger than CLA-173 had (1,043 legs, 21 games), sport shift minus pooled shift is +0.00007 Brier (SE 0.00030). The NHL shift, which helped slightly before, now hurts slightly |
| Sport-cell veto in the pre-placement gate | Do not extend; shadow A/B | **Reject the point-estimate test inside it; keep shadow.** All 198 walk-forward blocks came from two tests that carry no signal. A cell's trailing error predicts its next-slate gap with slope −0.33 (SE 0.24): cold cells do not stay cold. On the widened Dec 26 set the frozen production table passed 383 legs at 93.47% and blocked 200 at 96.50% |
| NHL player-prop NO premium | Shadow | **Shadow, downgraded.** The same 11 NHL games on Dec 26 give +2.7 pp on the rungs the tracker logged and −3.8 pp on the rungs it did not. Combined evidence falls from z = 2.46 to z = 2.19. The registered promotion test has at most 62% power even if the raw +2.2 pp were true |
| Sport correction for protected (`*PROT`) YES floors | Reject; "bad-date effect" | **Reject the sport correction; new class lead.** Dec 26 is a fifth large slate with the same shortfall (147 legs, −4.7 pp). Seven dates, 639 legs: 84.8% hit against an 89.3% ask. A haircut fitted on earlier protected legs only (no sport term) cut the calibration gap from −4.8 pp to −1.1 pp on 386 walk-forward legs. Four test dates only: shadow |
| NFL "NO favourite by k+" beat its table (z = 3.4) | Noted, no verdict | **Reject as a mark-up.** The 2016–2026 window starts where the sign turned. Over all 17 test seasons the excess is +0.44 pp, positive in 10 of 17 seasons, season-level t = 1.5 |
| NHL NO Over 10.5 table runs high | Mark down in shadow; switch to season-to-date at 600 games | **Mark down by a fixed 1.3 pp in shadow.** A season-to-date table tested walk-forward does not fix it (Brier 0.05690 → 0.05677; second-half gap still −1.9 pp). December 2026 is the worst month so far (−3.1 pp) |
| Shadow log for arms A–D, counting from Dec 27 | Spec written | **Not built.** `research/shadow/` does not exist. Zero slates have been counted. Arms A and B can be scored later from the tracker; arm C cannot unless each gate-table version is kept (a copy of today's table is saved beside this report) |
| Prototype `cla173_by_sport_shadow_proto.py` | Not executed | **Still not executed** (Python is refused in this runner). A line-by-line desk check found the fit and walk-forward logic consistent with the `jq` programs, and three defects (§13) |

**What was run.**

| Block | Legs | Dates or games | Source |
|---|---|---|---|
| Replication of CLA-173 golden values | 12,678 tracked test legs; 8,673 gate legs; 1,265 Dec 26 legs | as CLA-173 | `CLA-173_scripts/*.jsonl` |
| Second Dec 26 slice: contracts the tracker did not log | 887 contracts, both sides priced (1,774 sides); 214 sides in the 80–98¢ band | 21 games (NBA 8, NHL 11, NFL 2) | `research/model_continuous/round_550/legs_dec26_qtl_residual.csv` |
| Dec 26 union (CLA-173's slice plus the new one) | 1,043 band legs | 21 games | both |
| Frozen production gate table on the Dec 26 union | 583 legs at the 90% tier, 228 at the 85% tier | 21 games | gate table of Dec 25, 2:21 PM PT |
| Gate-cell persistence, rule variants, cell trace | 7,868 tracked legs with a mature cell | 13 test slates | `CLA-173_scripts/wf_gate_trk.jsonl` |
| Dec 26 placed tickets | 465 unique graded legs on 1,728 ticket-leg rows, 40 combo tickets | 24 games | `data/real_kalshi_combos.jsonl` leg-grade rows |
| Protected YES floors, placed | 639 NBA legs, 73 NFL legs | 7 and 4 dates | `CLA-173_scripts/wf_plc.jsonl` plus Dec 26 |
| NFL tail tables by season | 53,383 legs rated 90%+ | 17 seasons, 2010–2026 | `CLA-086_scripts/nfl_wf_legs.jsonl` |
| NHL NO Over 9.5 and 10.5 by month | 1,740 games × 2 rungs | 2025-26 and 2026-27 | `CLA-084_scripts/wf_lr.jsonl` |

**What was not run, and why.**

| Not run | Reason |
|---|---|
| Any slate after Dec 26 | Dec 27 games had not been played at run time. `research/forward_tracker/results.jsonl` still ends at Dec 25; Dec 26 outcomes come from model-continuous rounds 549 and 550 |
| NCAAB, NCAAF and MLB on new data | No Dec 26 NCAAB or MLB legs exist in either slice. NCAAF has 13 placed legs on Dec 26 |
| Dabble 16-leg accuracy, combo multiplier efficiency, top-16 selection | No new graded data was examined for these; CLA-173's results stand as written |
| Python or DuckDB | Both refused. Every number comes from inline `jq`. No parquet was read |
| A true out-of-sample test of the registered arms | Dec 26 was already exposed to CLA-173. Everything on Dec 26 here is a wider look at an exposed date, not a registered look |

**Labels.** [M] measured here; [C] computed from measured values; [V] read from another report, not re-derived. "Gap" is hit rate minus stated probability in percentage points (pp); negative means the legs hit less often than the price said. "Mid" is (ask + bid) / 2 on the leg's own side. Standard errors are clustered by slate date, or by game where a table says so. "Rung" is the threshold in the ticker (rung 2 on NHL points = 2+ points).

## 1. Bottom line

1. **CLA-173 reproduces.** Every golden value re-run from its saved files matches to the last digit shown. An independent rebuild of the production gate check from `preplacement_gate.py` reproduces its Dec 26 result exactly at the 90% tier (308 passed at 93.51%, 85 blocked at 97.65%) and differs by two legs at the 85% tier (141 passed against 143) [M].
2. **Price still carries the sport.** Dec 26 union, gap to the mid: NBA +0.45 (SE 1.08; 732 legs), NHL +0.55 (SE 2.82; 267), NFL −2.9 (SE 14.3; 44 legs in 2 games), all +0.34 (SE 1.11; 1,043). At 90¢ and above: 94.45% hit against a 93.15% mid on 595 legs [M].
3. **The gate's "performance" blocks are noise at a threshold.** The NBA YES 90–95¢ cell had a trailing hit rate between 89.8% and 91.0% on all eleven test slates. It was blocked on the four slates where that number read 89.8–89.9% and passed on the six where it read 90.1–91.0%. Blocked slates then hit 95.05% (101 legs); passed slates hit 88.35% (412 legs) [M].
4. **A statistically honest version of the same test blocks nothing.** Requiring the cell to be below its tier at one-sided 5% (with a 1.5 design effect) blocked zero of 5,170 legs at the 90% tier. The one variant whose blocked legs under-hit is a deep calibration-error cut (worse than −4 pp): 24 NHL NO legs at 95–99¢ on 3 dates, 91.67% against a 94.19% mid [M].
5. **Most production cells sit on the line.** Six of the nine NBA and NHL tracker cells at 85¢ and above are within 1.5 standard errors of their tier. The NBA YES 90–95¢ cell passes today by 0.2 pp with an SE of 1.2 pp, a 45% chance of reading "fail" on a redraw [C].
6. **At equal volume a sport-blind mid rule did better again.** Dec 26 union, 90% tier: the gate's 383 passed legs hit 93.47%; the 383 highest mids hit 95.30% [M]. As independent 8-leg tickets that is 58.3% against 68.0% all-hit, 90.8% against 94.9% for 7 or more [C].
7. **The NHL NO lead depends on which rungs are logged.** Dec 26, 2+ points NO: 138 tracker legs at a mean mid of 87.7% hit 89.9%; 38 legs the tracker did not log, at a mean mid of 94.0%, hit 86.8%. The registered flag covers both kinds [M].
8. **Protected YES floors priced 90–95¢ have been 85% legs.** 242 placed NBA `*PROT` YES legs on 6 dates: 85.12% hit against a 92.08% ask (gap −6.96, SE 0.81). At 95–98¢: 96.63% against 96.43% (89 legs, 6 dates) [M].
9. **That shortfall is not a market-wide YES collapse.** Tracked NBA YES candidates sat −0.74 pp from the mid on Dec 21–25 (SE 0.72; 755 legs) and +0.33 before [M]. The gap belongs to protected asks and to the legs chosen, not to the sport and not to YES props in general.
10. **Dec 26 tickets: sport shares of misses match shares of legs, class does not.** YES props in the band hit 83.9% against an 89.6% ask (205 legs; gap −5.7, SE 2.5 by game). NO props hit 89.4% against 88.2% (85 legs). None of the 40 combo tickets with Dec 26 legs won; the tickets averaged 44 legs [M].
11. **Nothing in this report supports a stake change.** Every proposed output is a zero-dollar shadow row.

## 2. What CLA-173 left open

| Open item in CLA-173 | Where | Addressed here |
|---|---|---|
| Arm A: sport shift on the mid, 30 new slates | §9.4 | Day-0 look on a wider Dec 26 set (§5). No slate counted yet |
| Arm B: NHL prop NO premium, 26 new NHL slates | §9.4 | Stress tests on the existing panel, wider Dec 26 look, power of the rule (§7) |
| Arm C: sport-cell veto against a mid rule | §9.4 | Why the veto fails, which test inside it fails, wider Dec 26 look (§6) |
| Arm D: NHL NO Over 10.5 table | §9.4 | Monthly path and a walk-forward test of the proposed replacement (§9.2) |
| "It is a YES-floor, bad-date effect" | §7.1 | One more date; class haircut tested walk-forward (§8) |
| NFL NO favourite by k+, z = 3.4 | §7.3 | Season-by-season (§9.1) |
| Unexecuted prototype | §10 | Desk check (§13) |
| Shadow log | §9.2–9.3 | Not built; consequences and a saved table copy (§12.5) |
| Dabble per-league shift, combo efficiency by sport, top-16 ranking | §6.1, §7.4, §7.5 | Not re-run |

## 3. Data and method

**The second Dec 26 slice.** Model-continuous round 550 extracted every Dec 26 contract in the quote-time log that round 549 (the forward-tracker slice CLA-173 used) had not scored: 887 settled YES-side contracts, last valid pre-game row per contract. It is mostly alt-line rungs the tracker skips, plus the NFL spread and total ladders of two games. Each row has the YES ask and bid. On Kalshi the NO ask is one minus the YES bid, so each contract yields two priced sides. 214 sides fall in the booster band (ask 0.80–0.98, width ≤ 5¢): NBA 82, NHL 88, NFL 44. Seven more band sides were wider than 5¢ (all seven hit) and are left out.

Three cautions on this slice. It is the same night and the same games as CLA-173's holdout, so it adds contracts, not independent games; every Dec 26 interval is clustered by game across both slices. It has no quote timestamp column; round 550 states the rows are pre-game. And the two slices differ in kind: the tracker logs rungs near the money, the residual holds the deeper rungs.

**Dec 26 placed legs.** `data/real_kalshi_combos.jsonl` carries `leg_grades` rows with per-leg outcome and ask. Taking the last row per combo ticker and the legs whose market ticker is dated Dec 26 gives 465 unique graded legs on 1,728 ticket-leg rows; 395 have an ask and 330 of those are in the band.

**Gate emulation.** Rebuilt from `research/live_snipe/preplacement_gate.py` lines 1087–1133 and 1343–1391 as they stood at 2:50 AM PT on Dec 27 (4,060 lines, no uncommitted change): tier by ask, 4¢ width cap, mid floors 0.88 and 0.83, the placed-leg cell `sport|STD|side|band`, the series override at 30+ contracts, the tracker cell `sport|side|band`, and the NBA NO 95–99¢ special case. Other gate checks (edge, exposure, ticket-level) are not emulated. The rebuild matches CLA-173's reported 90%-tier result exactly, which is the check that it is the same rule.

**Walk-forward.** As in CLA-173: every fit uses strictly earlier slate dates. The class haircut of §8 is fitted on earlier placed protected legs only.

**Statistics.** Hit rate, mean probability, gap with a clustered SE, Brier score, paired Brier differences on the same clusters. Where only four date clusters exist the SE is shown and called unreliable.

## 4. Replication of CLA-173

Re-run from the saved extracts with fresh one-line programs [M]:

| Check | CLA-173 | Re-run |
|---|---|---|
| Tracked test legs; dates | 12,678; 15 | 12,678; 15 |
| Brier: ask / mid / ask + pooled / ask + sport | 0.09921 / 0.09908 / 0.09912 / 0.09912 | identical |
| Sport − pooled, all | 0.00000 (SE 0.00004) | −0.00000 (0.00004) |
| Sport − pooled, NHL | −0.00072 (0.00048) | identical |
| Mid + sport shift − raw mid | +0.00002 (0.00003) | identical |
| Rebuilt gate, tracked NBA + NHL, 90% tier | pass 2,313 at 92.48%; perf-block 198 at 94.95%; sparse 472 at 91.95% | identical |
| Production table on Dec 26, 90% tier (independent rebuild) | pass 308 at 93.51%; block 85 at 97.65% | identical |
| Production table on Dec 26, 85% tier | pass 143 at 83.22%; block 77 at 84.42% | pass 141 at 82.98%; block 77 at 84.42% |
| Tracked NHL band legs; gap to mid | 1,280; +2.11 | 1,280; +2.11 |

The two-leg difference at the 85% tier was not traced. It does not touch any conclusion.

## 5. Dec 26, widened: does sport add anything to the price?

### 5.1 Hit rate by sport and side [M]

Band 0.80–0.98, width ≤ 5¢. SE by game.

| Slice | Sport, side | Legs | Games | Hit | Mean ask | Mean mid | Gap to mid (SE) |
|---|---|---:|---:|---:|---:|---:|---|
| Tracker (round 549) | NBA NO | 429 | 8 | 89.51% | 89.27% | 88.37% | +1.14 (1.52) |
| Tracker | NBA YES | 221 | 8 | 85.52% | 87.53% | 86.57% | −1.05 (2.34) |
| Tracker | NHL NO | 179 | 11 | 91.06% | 89.24% | 88.35% | +2.71 (2.68) |
| Residual (round 550) | NBA NO | 70 | 8 | 97.14% | 96.70% | 95.61% | +1.53 (1.53) |
| Residual | NBA YES | 12 | 5 | 91.67% | 95.75% | 94.33% | −2.67 (8.54) |
| Residual | NHL NO | 88 | 11 | 90.91% | 95.87% | 94.75% | −3.84 (3.30) |
| Residual | NFL NO | 34 | 2 | 88.24% | 89.97% | 89.47% | −1.24 (11.74) |
| Residual | NFL YES | 10 | 2 | 80.00% | 89.10% | 88.60% | −8.60 (24.32) |
| **Union** | NBA | 732 | 8 | 89.07% | 89.56% | 88.62% | +0.45 (1.08) |
| **Union** | NHL | 267 | 11 | 91.01% | 91.43% | 90.46% | +0.55 (2.82) |
| **Union** | NFL | 44 | 2 | 86.36% | 89.77% | 89.27% | −2.91 (14.34) |
| **Union** | All | 1,043 | 21 | 89.45% | 90.05% | 89.12% | +0.34 (1.11) |
| **Union, ask 90–98¢** | All | 595 | 21 | 94.45% | 94.13% | 93.15% | +1.31 (1.05) |
| | NBA | 384 | 8 | 94.27% | 94.04% | 93.05% | +1.22 (1.29) |
| | NHL | 186 | 11 | 94.09% | 94.35% | 93.33% | +0.76 (2.14) |
| | NFL | 25 | 2 | 100.00% | 93.72% | 93.22% | +6.78 |

CLA-173's panels had no NFL leg with a bid; these 44 are the first in the by-sport tables. Two games cannot say anything about NFL.

### 5.2 Frozen sport shift against frozen pooled shift [M]

Shifts on the mid, frozen by CLA-173 after Dec 25: pooled +0.0046, NBA −0.0161, NHL +0.2058 (logit units). NFL has no fitted shift and falls back to the pooled one.

| Set | Legs | Brier: ask | mid | mid + pooled | mid + sport | Sport − pooled (SE by game) |
|---|---:|---:|---:|---:|---:|---|
| NBA | 732 | 0.09475 | 0.09487 | 0.09487 | 0.09489 | +0.00003 (0.00005) |
| NHL | 267 | 0.07885 | 0.07887 | 0.07887 | 0.07907 | +0.00020 (0.00118) |
| NFL | 44 | 0.11050 | 0.11018 | 0.11023 | 0.11023 | 0 |
| All | 1,043 | 0.09134 | 0.09142 | 0.09142 | 0.09149 | +0.00007 (0.00030) |
| All, ask 90–98¢ | 595 | 0.05228 | 0.05246 | 0.05245 | 0.05247 | +0.00002 (0.00017) |

CLA-173 reported −0.00006 (SE 0.00035) on its 829 legs, with the sign favouring the NHL shift. With the deeper rungs added the NHL sign reverses. Both numbers are inside the noise. Form A stays rejected.

## 6. Arm C: why the sport-cell veto fails

### 6.1 Which cells were blocked [M]

CLA-173's walk-forward rebuild blocked 198 NBA and NHL legs at the 90% tier "for cell performance". They come from three cells:

| Cell | Blocked: legs (dates) | Hit | Mid | Gap (SE) | Same cell on slates it passed: legs (dates), hit, gap (SE) |
|---|---|---:|---:|---|---|
| NBA YES 90–95¢ | 101 (4) | 95.05% | 91.03% | +4.02 (0.84) | 412 (6), 88.35%, −2.45 (0.85) |
| NHL NO 90–95¢ | 61 (1) | 95.08% | 91.02% | +4.06 | 141 (6), 94.33%, +3.34 (2.42) |
| NHL NO 95–99¢ | 36 (6) | 94.44% | 94.46% | −0.01 (2.07) | never passed |

At the 85% tier the picture is the same: NCAAB YES 85–90¢ was blocked on all 12 slates and hit 86.51% against an 85.93% mid (378 legs); NHL NO 85–90¢ was blocked on 3 slates (+3.60 pp, 126 legs) and passed on 4 (+2.11 pp, 79 legs).

Two things follow. Ninety-seven of the 198 blocked legs (49%) are NHL NO legs, so CLA-173's arm B (NHL NO runs above its price) and arm C (blocked legs out-hit passed legs) are partly the same legs counted twice. And the NBA cell flips: blocked slates out-hit passed slates by 6.5 pp relative to the mid.

### 6.2 The flip, slate by slate [M]

NBA YES 90–95¢. "Trailing" is the cell's record on all earlier slates.

| Slate | Trailing legs | Trailing hit | Decision | Legs | Hit | Mid |
|---|---:|---:|---|---:|---:|---:|
| Dec 10 | 145 (6 dates) | 90.3% | sparse | 99 | 91.9% | 90.7% |
| Dec 11 | 244 | 91.0% | pass | 9 | 77.8% | 90.8% |
| Dec 12 | 253 | 90.5% | pass | 74 | 87.8% | 90.9% |
| Dec 13 | 327 | 89.9% | **block** | 24 | 95.8% | 91.1% |
| Dec 16 | 351 | 90.3% | pass | 104 | 88.5% | 90.6% |
| Dec 17 | 455 | 89.9% | **block** | 18 | 94.4% | 91.1% |
| Dec 18 | 473 | 90.1% | pass | 49 | 93.9% | 91.0% |
| Dec 21 | 522 | 90.4% | pass | 55 | 85.5% | 90.6% |
| Dec 22 | 577 | 89.9% | **block** | 10 | 100.0% | 91.3% |
| Dec 23 | 587 | 90.1% | pass | 121 | 88.4% | 90.9% |
| Dec 25 | 708 | 89.8% | **block** | 49 | 93.9% | 90.9% |

The whole decision rests on whether a number that never left the range 89.8–91.0% reads above or below 90.0%. On 300–700 legs its standard error is about 1.1–1.7 pp. The rule is arithmetic on noise, and after a cold slate drags the average under the line the next slate tends to be an ordinary one.

### 6.3 Does a cold cell stay cold? [M]

Leg-level regression of the next-slate result minus the mid on the cell's trailing error (trailing hit minus trailing mean production probability, the quantity the gate tests), date-clustered. A slope of +1 would mean a cell's past shortfall carries over in full; 0 means it carries nothing.

| Legs with a mature cell (30+ contracts, 7+ dates) | Legs | Dates | SD of trailing error | Slope (SE) |
|---|---:|---:|---:|---|
| All three sports, both tiers | 7,868 | 13 | 2.2 pp | −0.33 (0.24) |
| NBA + NHL, both tiers | 4,229 | 11 | 1.3 pp | −0.54 (0.38) |
| All three sports, 90% tier | 5,170 | 13 | 2.0 pp | −0.25 (0.29) |
| NBA + NHL, 90% tier | 2,511 | 11 | 0.9 pp | −0.44 (0.44) |

Every slope is negative. None differs from zero. Full carry-over is 5.5 standard errors away and half carry-over 3.4.

Bucket table, next-slate outcome by the cell's trailing error:

| Trailing cell error | Legs (dates), all sports | Hit | Mid | Gap (SE) | NBA + NHL: legs, gap (SE) |
|---|---|---:|---:|---|---|
| worse than −2.5 pp | 448 (10) | 88.84% | 86.59% | +2.24 (1.32) | 162, +2.79 (3.49) |
| −2.5 to 0 | 3,273 (11) | 90.47% | 90.16% | +0.31 (0.62) | 2,944, +0.27 (0.70) |
| 0 to +2.5 | 1,466 (13) | 90.72% | 90.71% | +0.01 (0.89) | 883, −0.33 (1.25) |
| better than +2.5 pp | 2,681 (12) | 90.97% | 91.55% | −0.58 (0.89) | 240, +0.81 (1.33) |

The cells the gate trusts least did best afterwards, and the cells it trusts most did slightly worse. That is what reversion to the mean looks like when the cells are in truth all about equally well priced.

### 6.4 Which test inside the rule does the blocking [M]

The gate's cell rule has several tests. Each was applied alone to the tracked walk-forward legs (90% tier, NBA + NHL, 2,511 legs with a mature cell):

| Variant | Blocks when | Blocked legs (dates) | Hit | Mid | Gap (SE) | Passed legs: gap (SE) |
|---|---|---|---:|---:|---|---|
| v0 | the full rebuilt rule fails | 198 (9) | 94.95% | 91.65% | +3.30 (0.55) | +0.09 (0.61) |
| v1 | trailing hit < tier (the point test) | 162 (5) | 95.06% | 91.03% | +4.03 (0.51) | +0.09 (0.61) |
| v2 | trailing hit is below tier at one-sided 5%, design effect 1.5 | 0 | | | | +0.35 (0.64) |
| v3 | trailing error against production probability < −2.5 pp | 36 (6) | 94.44% | 94.46% | −0.01 (2.07) | +0.35 (0.64) |
| v4 | the same error < −4.0 pp | 24 (3) | 91.67% | 94.19% | −2.52 (1.47) | +0.37 (0.64) |

v1 and v3 together account for all 198 blocks. The point test produces 162 of them and they out-hit their mid by 4 pp. The −2.5 pp calibration test produces 36 that hit at their mid. A significance version of the point test blocks nothing at all, in any of the three sets tried (90% tier all sports; 90% tier NBA + NHL; both tiers NBA + NHL). Only the deep cut v4 points the right way, on 24 legs.

### 6.5 The frozen production table on the widened Dec 26 set [M]

| Tier | Slice | Set | Legs (games) | Hit | Mean mid | Gap to mid (SE by game) |
|---|---|---|---|---:|---:|---|
| 90% | Tracker | passed | 308 (19) | 93.51% | 91.86% | +1.64 (1.38) |
| | Tracker | blocked | 85 (18) | 97.65% | 93.92% | +3.72 (1.41) |
| | Residual | passed | 75 (17) | 93.33% | 94.64% | −1.31 (3.53) |
| | Residual | blocked | 115 (21) | 95.65% | 95.19% | +0.46 (2.29) |
| | **Union** | **passed** | 383 (19) | 93.47% | 92.41% | +1.07 (1.32) |
| | **Union** | **blocked** | 200 (21) | 96.50% | 94.65% | +1.85 (1.36) |
| 85% | Union | passed | 142 (19) | 83.10% | 86.18% | −3.08 (2.50) |
| | Union | blocked | 86 (10) | 81.40% | 86.06% | −4.67 (4.20) |

What the 200 blocked legs were:

| Cell | Legs | Hits | Hit | Mean mid | Which test failed |
|---|---:|---:|---:|---:|---|
| NBA NO 95–99¢ | 49 | 49 | 100.0% | 95.7% | series override (46), mid under 0.94 (4) |
| NBA YES 90–95¢ | 26 | 24 | 92.3% | 91.4% | series override |
| NBA YES 95–99¢ | 6 | 6 | 100.0% | 95.5% | series override |
| NHL NO 95–99¢ | 94 | 89 | 94.7% | 95.3% | tracker cell (87.5% on 112 legs) |
| NFL, both sides | 25 | 25 | 100.0% | 93.2% | placed-leg cell has 3–5 dates (sparse) |

Leaving out the NFL sparse denials, which are a fail-closed policy and not a performance claim, the 175 performance blocks hit 96.0% against a 94.9% mid [C]. The NHL NO 95–99¢ block is the only one that was not wrong: its 94 legs landed 0.6 pp under their mid, 29 of 29 on tracker rungs and 60 of 65 on deeper rungs.

Equal volume, no cell veto: the 383 highest mids among the same 583 legs hit 95.30% (mean mid 94.69%). The gain over the gate's 93.47% is what the higher mid predicts; the cells contribute nothing on top and removed a third of the supply.

### 6.6 How close production cells sit to the line [C]

From the frozen table. "Margin" is cell hit rate minus tier. SE is binomial times √1.5. "Flip" is the chance a redraw with the same true rate lands on the other side of the tier.

| Tracker cell | Contracts | Dates | Hit | Margin | SE | Flip | Error vs production p | Passes 90% / 85% |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| NBA NO 85–90¢ | 1,738 | 16 | 86.0% | +1.0 | 1.0 | 17% | −0.7 | no / yes |
| NBA NO 90–95¢ | 1,825 | 16 | 91.3% | +1.3 | 0.8 | 6% | −0.2 | yes / yes |
| NBA NO 95–99¢ | 1,202 | 16 | 93.1% | +3.1 | 0.9 | 0% | **−2.8** | no / no |
| NBA YES 85–90¢ | 955 | 16 | 87.9% | +2.8 | 1.3 | 1% | +1.4 | no / yes |
| NBA YES 90–95¢ | 884 | 17 | 90.2% | **+0.2** | 1.2 | **45%** | −1.0 | yes / yes |
| NBA YES 95–99¢ | 226 | 17 | 92.9% | +2.9 | 2.1 | 8% | **−2.3** | yes / yes |
| NHL NO 85–90¢ | 471 | 14 | 86.2% | +1.2 | 1.9 | 27% | −1.6 | no / yes |
| NHL NO 90–95¢ | 510 | 14 | 91.2% | +1.2 | 1.5 | 22% | −0.9 | yes / yes |
| NHL NO 95–99¢ | 112 | 13 | 87.5% | −2.5 | 3.8 | 26% | −6.2 | no / no |

Six of nine cells are within 1.5 SE of the tier. Two more are decided by the −2.5 pp error line by 0.2–0.3 pp (NBA NO 95–99¢ fails at −2.8; NBA YES 95–99¢ passes at −2.3).

This is structural, not bad luck. A 90–95¢ band has a mean ask near 92¢ and a mean mid near 91¢. If the cell is perfectly priced its true hit rate is about one point above the 90% tier, and with a clustered SE of 1.2–1.5 pp it will read "below tier" on 20–25% of refreshes [C]. The same holds for the 85–90¢ band at the 85% tier. The point test is therefore a test of the latest few slates' luck in exactly the bands where most legs are.

### 6.7 Verdict on arm C

The evidence against the point test is now three samples (tracked walk-forward, Dec 26 tracker rungs, Dec 26 deeper rungs) and a mechanism. It is still one month, one emulation and one exposed date for the real table. Recommendation: do not extend sport cells to new sports or classes; log the variants of §12 beside the production decision from the next slate; and bring Bet Placer the §6.2 and §6.6 tables now, because they describe a defect of form (a hard line through the middle of the noise) that does not need more slates to see. No production change is made or proposed as final here.

## 7. Arm B: the NHL NO lead under stress

### 7.1 The tracked panel, date by date [M]

1,280 NHL points legs (1,275 NO), Dec 3–21, 80–98¢.

| Date | Legs | Games | Hit | Mid | Gap |
|---|---:|---:|---:|---:|---:|
| Dec 3 | 168 | 12 | 91.67% | 87.58% | +4.08 |
| Dec 4 | 60 | 4 | 85.00% | 87.60% | −2.60 |
| Dec 5 | 147 | 12 | 84.35% | 87.04% | −2.69 |
| Dec 6 | 82 | 6 | 89.02% | 87.77% | +1.26 |
| Dec 7 | 51 | 4 | 90.20% | 86.20% | +4.00 |
| Dec 8 | 130 | 10 | 85.38% | 86.91% | −1.53 |
| Dec 9 | 42 | 3 | 85.71% | 85.77% | −0.06 |
| Dec 10 | 161 | 11 | 90.68% | 87.44% | +3.24 |
| Dec 11 | 45 | 4 | 88.89% | 87.78% | +1.11 |
| Dec 12 | 179 | 13 | 90.50% | 86.90% | +3.60 |
| Dec 16 | 54 | 4 | 90.74% | 87.31% | +3.44 |
| Dec 17 | 116 | 8 | 95.69% | 86.47% | +9.22 |
| Dec 18 | 11 | 1 | 100.00% | 87.23% | +12.77 |
| Dec 21 | 34 | 4 | 82.35% | 86.87% | −4.51 |

- Positive on 9 of 14 dates. A two-sided sign test gives p = 0.42 [C].
- Date-level mean +2.24 pp with a date-to-date SD of 4.69 pp: t = 1.79 on 14 dates. On the 12 dates with 40+ legs: mean +1.92, SD 3.41, t = 1.95 [C].
- Leave one date out: the pooled gap ranges from +1.40 (without Dec 17) to +2.73 (without Dec 5). Dec 17 alone supplies a third of the effect.

### 7.2 Is it a stale-quote artefact? [M]

| Minutes from the last quote to the start | Legs | Dates | Hit | Mid | Gap (SE) |
|---|---:|---:|---:|---:|---|
| under 60 | 523 | 14 | 89.87% | 87.13% | +2.74 (1.62) |
| 60–180 | 499 | 14 | 89.18% | 86.73% | +2.45 (1.16) |
| 180–480 | 232 | 12 | 87.50% | 87.89% | −0.39 (1.98) |
| 480 or more | 26 | 7 | 92.31% | 87.10% | +5.21 (5.93) |

Against the first recorded mid instead of the last, the gap is +1.84 (SE 1.10). The premium does not come from late drift or from old quotes; it is present in the fresh ones. That removes one innocent explanation and leaves the lead standing as a lead.

### 7.3 Dec 26 on the registered flag [M]

CLA-173's flag is: NHL, series KXNHLPTS or KXNHLGOAL, side NO, booster band, width ≤ 4¢. Applied to both Dec 26 slices (no goal-scorer legs are in either):

| Cut | Legs | Games | Hit | Mid | Gap (SE by game) |
|---|---:|---:|---:|---:|---|
| Flag, union | 267 | 11 | 91.01% | 90.46% | +0.55 (2.82) |
| Tracker rungs | 179 | 11 | 91.06% | 88.35% | +2.71 (2.68) |
| Deeper rungs | 88 | 11 | 90.91% | 94.75% | −3.84 (3.30) |
| Ask 80–85¢ | 37 | 9 | 83.78% | 81.11% | +2.68 (8.25) |
| Ask 85–90¢ | 44 | 11 | 84.09% | 86.22% | −2.12 (5.64) |
| Ask 90–95¢ | 92 | 11 | 93.48% | 91.29% | +2.18 (2.94) |
| Ask 95–98¢ | 94 | 11 | 94.68% | 95.32% | −0.64 (2.27) |

By rung, NO side:

| Rung | Tracker legs: n, hit, mid | Deeper legs: n, hit, mid |
|---|---|---|
| 1+ points | 5, 80.0%, 79.4% | — |
| 2+ points | 138, 89.86%, 87.7% | 38, 86.84%, 94.0% |
| 3+ points | 36, 97.22%, 92.1% | 45, 93.33%, 95.3% |
| 4+ points | — | 5, 100.0%, 96.1% |

The tracker's 2+ legs are the players priced as likely to score (NO at 88¢). The legs it skips are low scorers (NO at 94¢), and five of those 38 lost. One night, 11 games, so this is a caution about what the tracked panel can show, not a finding about low scorers: **the +2.1 pp was measured on a tracker-chosen subset of the legs the flag will fire on.**

### 7.4 Updated evidence and the power of the registered test [C]

| Sample (no overlap) | Gap (SE) |
|---|---|
| Tracked, Dec 3–21, against the mid | +2.11 (1.08) |
| Placed, Oct 29–Dec 2, against the ask | +2.35 (2.09) |
| Dec 26, flag on both slices, against the mid | +0.55 (2.82) |
| Combined, inverse variance | **+1.99 (0.91), z = 2.19** |

CLA-173 had +2.22 (0.90), z = 2.46, using the tracker rungs alone for Dec 26. The selection caveat (NHL picked from three to five sports) applies as before. Placed NHL prop NO legs on Dec 26 went 21 for 21 at a 90.9% ask, but they are the same contracts on the same games as the slices above and add no independent evidence.

Arm B promotes at 26 new slates if the gap is at least +1.5 pp with z ≥ 2.5. With CLA-173's per-slate SD of 4.0 pp (measured here: 3.4–4.7) the SE at 26 slates is 0.78 pp, so the estimate must reach +1.96 pp.

| True premium | Chance arm B promotes at 26 slates | Chance it is stopped at 15 slates (gap ≤ 0) |
|---:|---:|---:|
| 0 | 0.6% | 50.0% |
| +0.5 pp (CLA-173's shrunken estimate) | 3.1% | 31.4% |
| +1.0 | 11.0% | 16.6% |
| +1.4 (leave-one-date-out low) | 23.7% | 8.8% |
| +2.0 | 52.0% | 2.6% |
| +2.2 (raw estimate) | 62.0% | 1.7% |
| +3.0 | 90.7% | 0.2% |

These are upper bounds: the rule also asks for a positive sign in both halves and in three of four ask bands, and on Dec 26 only two of four bands were positive. The test is safe against a false promotion and weak at finding a real +2 pp. That is acceptable for a shadow flag that costs nothing, and it means a "no promotion" result in February should be read as "not shown", not "refuted". The registered criteria are left as written. One addition is needed: log the rung and whether the tracker carried the leg (§12).

## 8. Protected floors: the key is class, not sport

### 8.1 Date by date [M]

Placed NBA player props, ask 80–98¢, gap to the ask.

| Date | `*PROT` YES: legs, hit, ask, gap | Standard YES: legs, gap | NO props: legs, gap |
|---|---|---|---|
| Nov 10 | 6, 66.7%, 82.8%, −16.2 | 8, +9.3 | — |
| Nov 27 | 4, 100%, 94.5%, +5.5 | 2, +11.5 | 56, +1.7 |
| Dec 21 | 243, 84.36%, 88.33%, −3.97 | 11, −5.3 | 98, +2.1 |
| Dec 22 | 18, 88.89%, 86.56%, +2.33 | 3, −24.0 | 28, −5.8 |
| Dec 23 | 166, 84.34%, 90.39%, −6.05 | 83, −6.5 | 367, +0.4 |
| Dec 25 | 55, 85.45%, 88.75%, −3.30 | 25, −7.1 | 54, +7.5 |
| **Dec 26 (new)** | 147, 85.71%, 90.44%, −4.72 (SE 2.15 by game) | 24, −3.3 | 64, −1.4 |

- All seven dates: 639 legs, 84.82% hit, 89.32% ask, gap −4.50 (SE 0.56).
- The four slates with 50+ protected legs: −3.97, −6.05, −3.30, −4.72. Four of four, with a spread of about 1.2 pp. CLA-173 called this a bad-date effect on the six dates it had. A fifth large-sample reading in the same place points to a level: protected YES asks overstate the hit rate by about 4–5 pp.
- NFL `*PROT` YES, four dates: 73 legs, 73.97% against 87.45% (gap −13.5, SE 3.6). Dec 26 added 34 legs at 76.5%.

### 8.2 Bucket table by ask [M]

Placed NBA `*PROT` YES, seven dates.

| Ask band | Legs | Dates | Hit | Mean ask | Gap (SE) |
|---|---:|---:|---:|---:|---|
| 80–85¢ | 128 | 6 | 75.78% | 82.41% | −6.63 |
| 85–90¢ | 180 | 7 | 85.00% | 87.02% | −2.02 |
| 90–95¢ | 242 | 6 | 85.12% | 92.08% | −6.96 (0.81) |
| 95–98¢ | 89 | 6 | 96.63% | 96.43% | +0.20 (1.74) |
| 90–98¢ | 331 | 6 | 88.22% | 93.25% | −5.03 (0.48) |

A protected floor bought at 90–95¢ has been an 85% leg. Only at 95¢ and above did the class deliver 90%+. CLA-178's ticket replay reports a 95¢ floor for `*PROT` legs from a different angle [V, not re-read here].

### 8.3 A class haircut, walk-forward [M]

One number per fold: the logit shift that makes earlier placed NBA `*PROT` YES legs calibrated, applied to the next date's asks. No sport term, no leg features.

| Test date | Training legs | Shift (logit) | Legs | Hit | Ask | Haircut p | Brier, ask | Brier, haircut |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 21 | 10 | −0.589 | 243 | 84.36% | 88.33% | 81.00% | 0.13288 | 0.13361 |
| Dec 22 | 253 | −0.357 | 18 | 88.89% | 86.56% | 81.97% | 0.10339 | 0.10989 |
| Dec 23 | 271 | −0.321 | 166 | 84.34% | 90.39% | 87.31% | 0.12934 | 0.12550 |
| Dec 25 | 437 | −0.413 | 55 | 85.45% | 88.75% | 84.09% | 0.12337 | 0.12296 |
| Dec 26 | 492 | −0.401 | 147 | 85.71% | 90.44% | 86.51% | 0.12007 | 0.11738 |
| **Dec 22–26 (200+ training legs)** | | | **386** | 85.23% | 90.00% | 86.30% | 0.12375 | **0.12132** |
| — of which ask 90–98¢ | | | 221 | 88.69% | 93.52% | 90.95% | 0.10021 | 0.09792 |

- Gap falls from −4.77 pp (ask) to −1.07 pp (haircut). Paired Brier difference −0.00243 (SE 0.00092). **That SE rests on four date clusters and should not be read as z = 2.6.**
- On the 239 of these legs dated through Dec 25, where CLA-173's shifts exist: ask 0.12601, pooled shift 0.12577, **sport shift 0.12613**, class haircut 0.12374. The sport shift is the worst of the four; the class haircut is the best.
- Shift fitted on all 639 legs, frozen for the next slate: **−0.4155**.
- A level shift is too crude across the band: it would call a 93¢ protected ask a 90% leg, and §8.2 says 90–95¢ asks hit 85%. For labelling a leg as a 90% floor the plain cut at 95¢ fits the data better than the shifted probability.

### 8.4 What the shortfall is not [M]

Tracked NBA candidates (standard series, all quotes the tracker logged), gap to the mid:

| Side | Dec 3–18 | Dec 21–25 |
|---|---|---|
| YES | +0.33 (SE 1.04), 1,869 legs | −0.74 (SE 0.72), 755 legs |
| NO | −0.17 (SE 0.77), 3,864 legs | −0.50 (SE 0.60), 1,530 legs |

YES candidates as a whole were priced correctly on the dates when placed protected YES legs ran 4–6 pp short. So the shortfall is not NBA, not December and not YES props at large. Three things separate a placed protected leg from a tracked candidate, and this brief cannot split them: the protected contract's price includes the value of the refund clause; protected books are wider and no bid was stored, so the comparison is to the ask (CLA-125 [V]); and the legs are the ones a builder chose. Placed standard YES legs on Dec 21–25 also ran 5–7 pp under their ask (122 legs), which says selection is part of it.

### 8.5 Verdict

`*PROT` stays mandatory on every YES player prop; nothing here argues otherwise. What changes in shadow is the label: a protected YES leg counts toward a 90% tier only at ask ≥ 0.95, and is otherwise carried at its haircut probability. If that removes a player's floor from a 90% ticket, the builder switches to a different player. Shadow arm E in §12 tests it. This is a calibrator fitted on placed legs, the kind that moved the wrong way out of sample in CLA-103 [V], and it has four test dates. It is a lead with a consistent sign, not a rule.

## 9. Tail-total boosters

### 9.1 NFL: is "NO favourite by k+" really better than its table? [M]

Legs the strictly prior table rates 90%+, by season, gap to the table in pp. Classes: SF = NO favourite by k+, SD = NO underdog by k+, TC = NO Over (close + k), TF = YES Over (close − k).

| Season | SF | SD | TC | TF |
|---|---:|---:|---:|---:|
| 2010 | −1.0 | −0.5 | +0.2 | 0.0 |
| 2011 | +0.3 | −0.5 | +2.0 | +1.8 |
| 2012 | −2.2 | 0.0 | −0.7 | +0.9 |
| 2013 | +0.9 | +0.7 | −0.4 | −1.0 |
| 2014 | −0.6 | −1.3 | +2.4 | −1.3 |
| 2015 | −0.1 | +0.9 | +1.0 | +0.5 |
| 2016 | +2.2 | +0.4 | +2.0 | −0.5 |
| 2017 | +1.0 | −0.2 | −1.2 | −2.7 |
| 2018 | +0.7 | 0.0 | +1.4 | −1.3 |
| 2019 | −0.1 | +0.4 | +1.3 | −0.1 |
| 2020 | +2.5 | −1.4 | +0.9 | +1.5 |
| 2021 | +0.1 | −0.9 | +1.6 | −0.4 |
| 2022 | +1.8 | +1.2 | −0.9 | −0.4 |
| 2023 | −0.7 | +0.4 | −0.4 | +2.6 |
| 2024 | −0.2 | +0.3 | 0.0 | +2.3 |
| 2025 | +1.0 | +1.5 | −0.9 | +1.2 |
| 2026 | +2.1 | −0.2 | 0.0 | +1.3 |
| All: legs, hit, table | 13,773, 96.36%, 95.92% | 16,655, 96.69%, 96.64% | 13,773, 95.36%, 94.88% | 9,182, 93.76%, 93.50% |

- SF over all 17 seasons: +0.44 pp, positive in 10 seasons, season-level mean +0.45 with SD 1.26, t = 1.48 [C]. 2010–2015 averaged −0.45; 2016–2026 averaged +0.95. CLA-173's eleven-season window began at the turn, which is where its z of 3.4 came from.
- One season's sign matched the next season's in 7 of 16 pairs [C]. There is nothing to carry forward.
- Watch item only: YES Over (close − k) has beaten its table four seasons running (+2.6, +2.3, +1.2, +1.3) while NO Over (close + k) has been at or under its table for five (−0.9, −0.4, 0.0, −0.9, 0.0). CLA-198 found Kalshi already prices the fatter over tail [V], so this is not a price edge; it is a reminder that a pooled all-seasons table lags the scoring environment by a point or two at the tails.

**Verdict: no mark-up for NFL NO favourite legs. The tables stay as they are.**

### 9.2 NHL: NO Over by month, and the season-to-date fix [M]

| Month | NO Over 9.5: games, hit, table, gap | NO Over 10.5: hit, table, gap |
|---|---|---|
| Oct 2025 | 94, 91.49%, 93.14%, −1.7 | 93.62%, 96.33%, −2.7 |
| Nov 2025 | 225, 95.11%, +2.0 | 96.44%, +0.1 |
| Dec 2025 | 226, 93.81%, +0.7 | 96.02%, −0.3 |
| Jan 2026 | 240, 91.25%, −1.9 | 94.58%, −1.7 |
| Feb 2026 | 74, 93.24%, +0.1 | 94.59%, −1.7 |
| Mar 2026 | 241, 92.53%, −0.6 | 95.85%, −0.5 |
| Apr 2026 | 125, 92.80%, −0.3 | 93.60%, −2.7 |
| Oct 2026 | 141, 94.33%, 93.06%, +1.3 | 95.74%, 95.80%, −0.1 |
| Nov 2026 | 209, 92.82%, −0.2 | 93.78%, −2.0 |
| Dec 2026 (to the 22nd) | 165, 90.30%, −2.8 | 92.73%, −3.1 |

NO Over 10.5 has been at or under its table in 9 of 10 months. December 2026 is the weakest month for both rungs: NO Over 9.5 at 90.3% is no longer a clear 90% leg on the unconditional table. BP-88's booster conditions on a low consensus total and confirmed goalies, which this table does not; the unconditional drift is still the base it starts from.

CLA-173's arm D proposed switching to a season-to-date rate at 600 games. Tested now, walk-forward within each season: the as-of season-to-date NO rate, shrunk to the prior-season base with a weight of 300 games.

| Rung, season | Games | NO hit | Base table | Season-to-date | Brier: base | Season-to-date | CLA-084 model | Second half: hit vs season-to-date |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Over 9.5, 2025-26 | 1,225 | 92.98% | 93.14% | 93.25% | 0.06528 | 0.06536 | 0.06524 | 92.66% vs 93.13% |
| Over 9.5, 2026-27 | 515 | 92.43% | 93.06% | 93.32% | 0.07003 | 0.07012 | 0.07049 | 91.09% vs 92.95% |
| Over 10.5, 2025-26 | 1,225 | 95.27% | 96.33% | 95.77% | 0.04522 | 0.04521 | 0.04500 | 95.11% vs 95.63% |
| Over 10.5, 2026-27 | 515 | 93.98% | 95.80% | 95.42% | 0.05690 | 0.05677 | 0.05699 | 93.02% vs 94.91% |

The season-to-date table moves too slowly to matter (Brier changes of 0.0001 or less) and at 9.5 it moved the wrong way after a quiet October. A fixed correction does more: taking the 2025-26 shortfall at 10.5 (−1.06 pp) off the 2026-27 table leaves a gap of −0.76 pp in place of −1.82 and lowers Brier by about 0.0003 [C]. The two-season shortfall is −1.28 pp [C].

**Verdict: in shadow, read the NO Over 10.5 table as "table minus 1.3 pp"; drop the season-to-date replacement. No change to the 9.5 table on two seasons that disagree in sign until December.**

## 10. Dec 26 post-mortem by sport and class

40 combo tickers in the ledger carry Dec 26 legs; 38 are graded complete; none won. They averaged 44 legs. The fewest misses on a ticket was one (three tickets). At the observed 85.2% per leg, 44 independent legs all hit 0.09% of the time [C]; leg count, not sport mix, decided these tickets.

### 10.1 By sport [M]

| Sport | Unique legs | Hit | Ticket-leg rows | Share of rows | Share of missed rows | Ratio | Priced in band: legs, hit, ask, gap |
|---|---:|---:|---:|---:|---:|---:|---|
| NBA | 328 | 87.2% | 1,425 | 82.5% | 76.0% | 0.92 | 245, 86.12%, 89.29%, −3.2 |
| NFL | 67 | 71.6% | 182 | 10.5% | 18.0% | 1.71 | 37, 72.97%, 88.03%, −15.1 |
| NHL | 57 | 89.5% | 102 | 5.9% | 5.2% | 0.88 | 42, 95.24%, 89.05%, +6.2 |
| NCAAF | 13 | 84.6% | 19 | 1.1% | 0.8% | 0.73 | 6, 83.33%, 84.67%, −1.3 |
| All | 465 | 85.2% | 1,728 | | | | 330, 85.76%, 89.03%, −3.28 (SE 1.92 by game) |

NFL's ratio of 1.71 is over CLA-173's alert line of 1.25, on 67 unique legs in two games, which is under its 300-leg floor for an alert. It is driven by one class (below).

### 10.2 By class [M]

| Sport | Class | Unique legs | Rows | Hit | Missed legs | Priced: n, mean ask, hit |
|---|---|---:|---:|---:|---:|---|
| NBA | `*PROT` YES floor | 175 | 841 | 88.0% | 21 | 165, 90.7%, 87.3% |
| NBA | NO prop ceiling | 103 | 412 | 86.4% | 14 | 85, 84.6%, 84.7% |
| NBA | Standard-series YES prop | 30 | 129 | 80.0% | 6 | 30, 84.7%, 80.0% |
| NBA | Game line | 20 | 43 | 95.0% | 1 | 12, 88.9%, 91.7% |
| NFL | `*PROT` YES floor | 50 | 158 | 76.0% | 12 | 38, 87.3%, 78.9% |
| NFL | Standard-series YES prop | 9 | 9 | 55.6% | 4 | none priced |
| NFL | Game line | 6 | 13 | 50.0% | 3 | 3 |
| NFL | NO prop ceiling | 2 | 2 | 100% | 0 | none priced |
| NHL | Game line | 36 | 81 | 83.3% | 6 | 30, 83.3%, 83.3% |
| NHL | NO prop ceiling | 21 | 21 | 100% | 0 | 21, 90.9%, 100% |
| NCAAF | Game line | 13 | 19 | 84.6% | 2 | 11, 77.6%, 81.8% |

In the band, across sports: YES player props 205 legs, 83.90% against 89.57% (gap −5.66, SE 2.46 by game); NO player props 85 legs, 89.41% against 88.21% (+1.20, SE 2.53). The split that explains Dec 26 is YES against NO, as on Dec 21–25.

**Audit observation.** 39 standard-series YES player-prop legs sat on Dec 26 tickets: NBA threes 14, rebounds 13, assists 3; NFL receiving yards 4, passing yards 2, rushing yards 2, touchdown 1. They hit 29 of 39. The standing rule is `*PROT` on every YES player prop. Whether a protected market was listed for each of these players and rungs was not checked here, so this is a count for the pre-bet audit to explain, not a finding of a breach.

## 11. Verdicts

| Item | Verdict | Basis |
|---|---|---|
| Sport-specific shift or slope | **Reject** (confirmed) | §5.2: +0.00007 (SE 0.00030) on 1,043 Dec 26 legs; CLA-173 §5 |
| Sport-adjusted top-16 ranking | **Reject** (not re-run) | CLA-173 §6.1 |
| Point test `hit ≥ tier` inside the sport cells | **Reject as a signal; shadow the replacement** | §6.2–6.6: flips at 89.8–91.0%; blocked legs +4.0 pp over mid; slope −0.33; six of nine cells within 1.5 SE |
| `error < −2.5 pp` test inside the sport cells | **No value shown** | §6.4: 36 blocked legs hit at their mid |
| Deep error cut (`< −4 pp`) | **Shadow** | §6.4: 24 legs, −2.5 pp (SE 1.5) |
| Sparse-cell denial (NFL, NCAAF) | **Policy, not tested** | §6.5: 25 NFL legs denied on Dec 26, all hit; two games |
| NHL prop NO premium | **Shadow, as registered; log rung** | §7: z 2.46 → 2.19; rung-dependent on Dec 26; ≤ 62% power |
| Sport correction for `*PROT` YES | **Reject** | §8.3: sport shift Brier 0.12613 against 0.12601 raw |
| Class haircut for `*PROT` YES; 95¢ line for the 90% tier | **Shadow (new arm E)** | §8: −4.50 pp (SE 0.56) on 7 dates; 90–95¢ hits 85.1%; four test dates |
| NFL NO favourite mark-up | **Reject** | §9.1: +0.44 pp over 17 seasons, t = 1.5 |
| NHL NO Over 10.5 | **Shadow mark-down of 1.3 pp**; season-to-date replacement **rejected** | §9.2 |
| Per-sport tail tables otherwise | **Keep** | CLA-173 §7.3; §9 |
| Dabble per-league shift | **Reject** (not re-run) | CLA-173 §7.4. Slips stay at exactly 16 legs |
| Promote to production | **Nothing** | |

## 12. Spec: shadow additions (all zero-dollar)

CLA-173's arms A, B and D keep their registered definitions and thresholds. The items below are additions. Counting starts with the first slate actually logged.

### 12.1 Definitions

| Name | Exact definition |
|---|---|
| `sport`, `mid`, `booster_eligible`, `tier` | As CLA-173 §9.1. `tier` is 0.90 at mid ≥ 0.90, 0.85 at 0.85 ≤ mid < 0.90 |
| `leg_class` | `prot_floor_yes`: series ends `PROT`, side yes. `game_line`: series contains TOTAL, SPREAD, WINMARGIN, GAME, FIRSTGOAL, 1H, 2H, 1Q, 1P. `prop_no_ceiling`: any other series, side no. `std_prop_yes`: the rest |
| `rung` | Integer after the last hyphen of a player-prop ticker |
| `in_tracker` | True when the forward tracker logged this ticker on this slate |
| `shift_prot_yes` | δ solving Σ[y − σ(logit(ask) + δ)] = 0 over placed `prot_floor_yes` legs of the same sport graded before the fit time, asks clipped to 0.005–0.995, eight Newton steps from 0. Valid at 200+ legs on 3+ dates; otherwise null. Frozen NBA value after Dec 26: −0.4155 |
| `p_class` | σ(logit(ask) + `shift_prot_yes`) for `prot_floor_yes` legs; the mid for every other class |
| `prot_tier90_ok` | `prot_floor_yes` and ask ≥ 0.95 and width ≤ 0.04 |
| `cell_point_fail` | Tracker or placed cell hit rate < tier (the test in production today) |
| `cell_sig_fail` | cell hit + 1.645 × √(1.5 × hit × (1 − hit) / n) < tier |
| `cell_deep_cal_fail` | `cal_error_vs_pcal` < −0.04 |
| `cell_flip_risk` | Φ(−|hit − tier| / √(1.5 × hit × (1 − hit) / n)) |
| `gate_table_sha` | SHA-256 of the gate table file consulted for the row |
| `nhl_over105_p_shadow` | Table probability for NO Over 10.5 minus 0.013 |

### 12.2 Pseudocode

```
on each slate, before the first start:
    L = booster-eligible legs in the six core sports           # NCAAB logged, never recommended on Kalshi
    T = current gate table; sha = sha256(T); keep a dated copy of T if sha is new
    H = placed prot_floor_yes legs with graded_at < now
    for s in sports: d_prot[s] = fit_shift(H[sport == s]) if n >= 200 and dates >= 3 else null
    for leg in L:
        leg.rung, leg.in_tracker = parse(leg.ticker), tracker_has(leg.ticker)
        leg.p_mid = leg.mid
        if leg.leg_class == "prot_floor_yes" and d_prot[leg.sport] is not null:
            leg.p_class = sigmoid(logit(leg.ask) + d_prot[leg.sport])
        else:
            leg.p_class = leg.mid
        leg.prot_tier90_ok = (leg.leg_class == "prot_floor_yes" and leg.ask >= 0.95 and leg.width <= 0.04)
        c = cell_for(leg, T)                                    # the cell production would consult
        leg.cell_gate          = production_decision(leg, T)    # read-only
        leg.cell_point_fail    = c.hit < leg.tier
        leg.cell_sig_fail      = c.hit + 1.645 * sqrt(1.5 * c.hit * (1 - c.hit) / c.n) < leg.tier
        leg.cell_deep_cal_fail = c.cal_error is not null and c.cal_error < -0.04
        leg.cell_flip_risk     = Phi(-abs(c.hit - leg.tier) / sqrt(1.5 * c.hit * (1 - c.hit) / c.n))
        leg.mid_rule           = "pass" if leg.width <= 0.04 and leg.mid >= leg.tier else "block"
        append leg with stake_usd = 0.00
after grading: fill y and graded_at; recompute the scorecards of 12.4
production selection is unchanged: rank by mid, width <= 4 cents, *PROT on every YES player prop,
Protected Picks on, switch player when a rung is at its exposure cap, Dabble slips exactly 16 legs.
```

### 12.3 Shadow-output schema

`research/shadow/by_class/by_class_legs_<YYYY-MM-DD>.jsonl`, one row per leg. It extends `cla173.by_sport_leg.v1`; the prices in the example are illustrative.

```json
{"schema": "cla205.by_class_leg.v1", "logged_at_utc": "2026-12-28T00:41:07Z", "slate_date": "2026-12-27",
 "ticker": "KXNBAREBPROT-26DEC27BOSNYK-NYKKTOWNS32-8", "side": "yes", "sport": "nba",
 "leg_class": "prot_floor_yes", "series": "KXNBAREBPROT", "game_key": "26DEC27BOSNYK", "rung": 8,
 "in_tracker": false, "ask": 0.93, "bid": 0.89, "mid": 0.91, "width": 0.04, "size": 25, "lead_min": 52,
 "tier": 0.90, "p_mid": 0.91, "p_class": 0.8976, "shift_prot_yes": -0.4155, "n_train_class": 639,
 "dates_train_class": 7, "prot_tier90_ok": false,
 "cell_gate": "pass", "cell_key": "nba|STD|yes|0.90-0.95", "cell_hit": 0.916, "cell_n": 560,
 "cell_point_fail": false, "cell_sig_fail": false, "cell_deep_cal_fail": false, "cell_flip_risk": 0.13,
 "mid_rule": "pass", "gate_table_sha": "<sha256>", "nhl_no_prop_flag": false,
 "stake_usd": 0.00, "y": null, "graded_at_utc": null}
```

### 12.4 Promotion criteria (registered here)

| Arm | Promote when all hold | Stop when |
|---|---|---|
| E. `*PROT` YES class haircut and the 95¢ line | 10+ new slates with 50+ NBA protected YES legs each and 1,000+ new legs; gap to the ask ≤ −2.5 pp with date-clustered z ≤ −3; haircut Brier below ask Brier with z ≤ −2.5 on 10+ date clusters; the 90–95¢ band hits under 90% with a one-sided 95% upper bound under 90%; the 95–98¢ band hits 93%+ on 150+ new legs. Promotion means a Bet Placer ticket to label protected YES legs as 90% floors only at ask ≥ 0.95. The legs stay `*PROT` | Gap ≥ −1.0 pp after 10 slates, or the 90–95¢ band hits ≥ 91% on 500+ new legs |
| C2. Point test against the significance test | 20+ slates and 500+ legs with `cell_point_fail` true and `cell_sig_fail` false. If they hit at or above passed legs of the same mid band, hand Bet Placer a ticket to drop the point test and rely on the Wilson and cluster lower bounds already in the rule, keeping sparse-cell denial as a separate, named policy. If they hit 2 pp or more under passed legs with z ≤ −2, keep the point test and close this arm | — |
| C3. Deep calibration cut | 150+ legs with `cell_deep_cal_fail` true on 10+ dates hitting 2 pp or more under their mid with z ≤ −2: keep that test at −4 pp. Otherwise no evidence for any calibration-error line | — |
| B (unchanged thresholds) | As CLA-173 §9.4, scored on all flagged legs and, separately, on `in_tracker` true and false. A promotion requires a positive gap in both | As CLA-173 |
| D′. NHL NO Over 10.5 | Log the table value and the value minus 1.3 pp. Adopt the marked-down value if, after 300 more games, it has the lower Brier and the raw table is still 1 pp or more high | The raw table is within 0.5 pp over 300 games |

Why these numbers [C]. The four large protected slates had gaps with a spread of 1.2 pp around −4.5, so ten slates put the SE near 0.4–0.6 pp and a true −4.5 passes the −2.5 pp, z ≤ −3 bar almost surely, while a true −1 fails it. For arm C2, Dec 26 gave 85 performance blocks on tracker rungs and 175 with deeper rungs; point-test blocks are a subset of those, so 500 such legs should arrive within two to three weeks and the 20-slate rule is likely the binding one.

Promotion always means a ticket for Bet Placer with the evidence attached. No arm changes a stake, a rung or a gate by itself, and every shadow row carries `stake_usd: 0.00`.

### 12.5 The shadow log does not exist yet

`research/shadow/` is absent, so no slate has been logged for CLA-173's arms. Arms A and B can be rebuilt afterwards from the forward tracker's quotes and results. Arm C cannot be rebuilt exactly if the gate table is regenerated in the meantime, because the decision depends on the table of the day. A copy of the table in force for Dec 26 and Dec 27 is saved as `CLA-205_scripts/gate_table_frozen_2026-12-25.json`. Whoever builds the log should store the table hash on every row (`gate_table_sha`) and keep each version.

## 13. Desk check of the CLA-173 prototype

`CLA-173_scripts/cla173_by_sport_shadow_proto.py` was read line by line against the `jq` programs. It could not be run: `python3 <file> --selftest` was refused again at 2:50 AM PT.

Consistent with the tested `jq`: `fit_shift` (eight Newton steps, the same clip and guard), `band_rows` (same band and width test), `walk_forward` (first test fold is the sixth date; 300-leg and 4-date fallback; shrink constant 2,000), `score` and `paired_brier` (same cluster formulas).

Defects to fix before first use:

| # | Where | Defect | Fix |
|---|---|---|---|
| 1 | `LINE_TOKENS`, `leg_class` | The token list omits GAME, FIRSTGOAL and 2H, which the report's own class regex includes. A moneyline NO or a first-goal NO is classed `prop_no_ceiling` | Use the token list of §12.1 |
| 2 | `shadow_leg_row`, `is_nhl_no_prop` | The NHL flag checks sport, series, side and width only. The spec requires the leg to be booster-eligible, so an NHL NO leg at a 60¢ ask would be flagged | Pass and test `booster_eligible` (ask band, width ≤ 5¢, size ≥ 5, not started) |
| 3 | `shadow_leg_row`, `slate_table` | Rows lack fields the spec's schema lists: `logged_at_utc`, `size`, `lead_min` on leg rows; `slate_date`, `n_cell_pass`, `n_mid_rule_pass`, `evidence_legs`, `evidence_grade` on slate rows | Add them or cut them from the schema |

Two smaller points: `slate_table` applies the 90¢+ clustering factors to every threshold (the 80¢+ factors are larger: NBA 1.32, NHL 1.63, NCAAB 2.16 per CLA-173 §3), and `walk_forward` orders by event date where the spec says to fit on grade time. No new Python file is shipped with this brief; the pseudocode of §12.2 and the executed `jq` programs in the scripts README are the reference.

## 14. Pre-bet and post-mortem audit additions

**Pre-bet (read-only report lines):**

1. For every `*PROT` YES leg labelled as a 90% floor: ask, width, `p_class`, and `prot_tier90_ok`. A ticket whose 90% tier contains protected legs under 95¢ gets a WARN with the count and their expected hit rate at the haircut.
2. For every leg a sport cell blocks: `cell_hit`, `cell_n`, the margin to the tier in standard errors and `cell_flip_risk`. A block with flip risk above 15% is printed as "threshold block", so a human can see when a 94¢ mid is refused over a 0.2 pp reading.
3. A count of standard-series YES player-prop legs on the ticket, with the reason each is not on a `*PROT` market (no protected market listed, or other). Dec 26 had 39.
4. For NHL prop NO legs: the rung and `in_tracker`.

**Post-mortem (weekly summary):**

1. CLA-173's sport table (§10.1 here) plus the class table inside each sport (§10.2). Alert on class before sport: YES props against NO props in the band, with a game-clustered SE.
2. The protected-floor table of §8.1 extended by one row per slate, and the §8.2 buckets refreshed.
3. For every blocked candidate the shadow log kept: the realized result by block reason (point, significance, deep calibration, sparse, mid floor, series override).
4. Ticket leg count beside the result. Dec 26 tickets averaged 44 legs.

## 15. Limits and traps

- **One exposed date.** Everything new on real quotes is Dec 26, a date CLA-173 had already looked at. The round-550 slice adds contracts on the same 19 NBA and NHL games, plus two NFL games. Game-clustered intervals are wide (8, 11 and 2 clusters).
- **No registered look has happened.** Zero slates are counted for any arm.
- **The residual slice has no quote timestamps.** Round 550 states the rows are valid pre-game rows; quote age could not be checked here.
- **NO prices in the residual slice are derived** as one minus the YES bid. That is the same order book on Kalshi, but it was not checked against a stored NO quote.
- **The gate analysis is an emulation** of one rule among many, validated only by matching CLA-173's count at the 90% tier. It is two legs off at the 85% tier.
- **The trailing-error regressor is error against production probability**, not against the mid, because that is what CLA-173's file stored.
- **The design effect of 1.5** in the flip-risk and significance formulas is a placeholder between CLA-173's measured game factors (1.2–1.7).
- **Protected-floor results are on placed legs, against the ask, on seven dates**, five of them in one week. Placed-leg calibrators have failed out of sample before (CLA-103). No bid is stored, so the refund-clause premium, the half-spread and selection cannot be separated.
- **Dec 26 placed-leg asks are `side_ask` from the ledger**; 70 of 465 legs have none and are left out of priced tables.
- **A `jq` trap found on the way:** `tonumber?` inside an object constructor drops the whole row when a field is blank. The first conversion of the round-550 file silently lost all 96 NFL legs. Use `(tonumber? // null)`.
- **NFL class codes** (SF, SD, TC, TF) were matched to CLA-173's families by legs per game, not from the CLA-086 build program.

## 16. Reproduction

Programs, in the order run, are in `research/claude_architect/reports/CLA-205_scripts/README.md`.

| File | Rows | What it is |
|---|---:|---|
| `dec26_resid.jsonl` | 791 | First, faulty conversion of the round-550 slice (NFL rows dropped). Kept as a record of the trap; do not use |
| `dec26_resid_legs.jsonl` | 1,774 | Round-550 slice, two priced sides per contract: `t, sp, mk, g, d, sd, a, b, y, mp, m, w` |
| `plc_dec26.jsonl` | 465 | Dec 26 placed unique legs: `t, sd, ser, sp, y, a, k` (tickets carrying the leg), `ys` |
| `gate_table_frozen_2026-12-25.json` | | Copy of the gate table in force on Dec 26–27 |
