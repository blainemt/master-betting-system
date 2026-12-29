# CLA-210 — Follow-through on CLA-179: walk-forward validation of GB-145 section 4, "Blueprint: all-sport booster engine"

Claude Architect, Worker 2. Written Dec 27 2026, 2:48–3:20 AM PT.
Reference input: `research/claude_architect/reports/cla-179_walk_forward_validation_4_blueprint_all_sport_booster_engine.md`.
Research only. No database, network, order, RFQ or production file was touched. Stakes are in dollars; every rule here stays in shadow at $0.00.

## 0. Verdict

CLA-179 rejected the blueprint as written and sent three narrower rules to shadow. This follow-through re-tested those three rules with new variants, the legs CLA-179 could not classify, and the Dec 26 forward data. **Two of the three do not survive, and the third needs a different form. Nothing is promoted to live.**

| CLA-179 shadow rule | What the follow-through found | Verdict |
|---|---|---|
| 1. Track-record gate (a class × sport cell is "vetted" after 60 graded legs on 4 slates with bias of −1.5 points or better) | All of its lift is two class identities: NCAAB and `*PROT` YES. With those removed, vetted legs beat held-back legs by +0.5 points (z 0.5); three redesigns of the gate score +0.1, +0.1 and −0.2. A cell's past bias does not predict its next slate (slope −0.72, SE 0.57, where 1.0 is full persistence). The gate also held back 507 rule-compliant legs that hit 93.7%. | **Reject as an admission rule.** Keep the cell record as a post-mortem monitor. |
| 2. NBA role lock on NO ceilings, and the "no role lock at 95c+" veto | CLA-179 could not classify 606 legs on Dec 22, 23 and 25 because the role table is missing those games. Classified now, and with Dec 26 added, the last four slates run the wrong way: role-locked 91.7% against 94.1% for the rest. On quotes 5c wide or less over all 18 slates the role lock is worth −0.4 points (z −0.5). At 95c+ on tight quotes both groups hit 94.8%. | **Reject.** Log the tag only. |
| 3. Price `*PROT` YES floors off the standard twin's mid | The twin mid is no better than a flat 3c haircut (Brier 0.1116 against 0.1113; the raw ask scores 0.1140), and it still overstates the hit rate by 3.1 points. Inside the 90–95c ask band, legs whose twin mid was 0.90 or higher hit 81 of 93 (87.1%). The clean split is the ask band itself: 90–95c hit 244 of 286 (85.3%); 96c+ hit 88 of 88. | **Replace** with a band rule: a `*PROT` YES leg fills a 90%+ slot only at an ask of 96c or higher. |

Two new shadow items came out of the work:

- **NBA NO ceilings at 98–99c are the worst booster in the book.** On tight quotes they hit 291 of 305 (95.4%) against a 98.3c ask (−2.9 points, SE 0.9). Each adds 1.7% of payout for 4.6% of miss risk.
- **Copies, not calibration, drove the Dec 26 ticket misses in prop NO.** Unique prop NO legs missed 13 times against 15.0 priced. On tickets they missed 69 times against 53.7 priced, because five missed legs sat on 8 to 11 tickets each.

Dollar reading, $5.00 on a six-leg ticket paid at the posted product of asks:

| Six legs drawn from | Expected return |
|---|---|
| Placed legs outside NCAAB and outside `*PROT` YES | $5.06 |
| Legs the CLA-179 gate admitted | $5.13 |
| Rule-compliant legs the gate held back | $5.17 |
| NBA NO ceilings at 90–91c (tracked, tight quotes) | $5.26 |
| NBA NO ceilings at 98–99c (tracked, tight quotes) | $4.17 |
| `*PROT` YES at 90–95c | $3.11 |
| NCAAB totals | $3.02 |

## 1. What was tested

### 1.1 Questions

CLA-179 left five things open. Each became a test here.

| Open item in CLA-179 | Test in this report | Section |
|---|---|---|
| "The gate works by exclusion" | Seven admission rules on the same placed panel, a persistence regression, and a count of what the gate holds back | 2.1 |
| Role classes were only forward on Dec 26, with 25 placed legs | Classify the unclassified Dec 22–25 legs; score 200 tracked Dec 26 legs | 2.2 |
| Twin pricing rested on a split, not a calibration test | Five pricing rules scored by Brier on 241 legs with a twin quote | 2.4 |
| Exposure-cap rule listed but not measured | Safe rung against the next tighter rung; hit rate by number of tickets holding a leg | 2.6 |
| Prototype never executed | A `jq` copy of its classifier run against 10,216 reference labels | 2.9 |

The Dabble result and the team-tail sample were re-checked as well (2.5, 2.8).

### 1.2 Data

All inputs are JSONL extracts from earlier briefs plus one pass over the ticket ledger. No parquet or database was read.

| Panel | Source | Rows used | Dates |
|---|---|---|---|
| Placed, unique settled contracts at ask 0.90–0.99 | `CLA-179_scripts/wf_plc.jsonl` | 3,179 | Oct 21 – Dec 26, 41 slates |
| Tracked NBA NO legs at ask 0.90+, last quote before tip | `CLA-179_scripts/trk_nba_role.jsonl`, `CLA-173_scripts/dec26.jsonl` | 3,410 (3,183 through Dec 25, 227 on Dec 26) | Dec 3 – 26, 18 slates |
| Role table | `CLA-074_scripts/nba_pg.jsonl` | 3,965 player-games | to Dec 25; no Dec 22 or Dec 23 games, and two games on Dec 25 |
| `*PROT` YES legs with twin quotes | `CLA-171_scripts/plc_cls.jsonl`, `dec26_legs.jsonl`, `trk_dec26_yes.jsonl`; `CLA-090_scripts/legs_fl.jsonl` | 374, of which 241 have a twin | Nov 27, Dec 21 – 26 |
| Tickets | `CLA-101_scripts/tickets.jsonl`; `data/real_kalshi_combos.jsonl` for Dec 26 | 7,670 unique priced legs on fully graded tickets; 26 Dec 26 tickets | to Dec 26 |
| Dabble | `CLA-111_scripts/wf_legs.jsonl` | 962 graded legs | Oct 21 – Dec 25, 39 slates |

Terms used below:

- **`*PROT`**: a Kalshi protected-pick player-prop series. Standing rules require it on every YES player prop.
- **Cell**: a leg class (for example prop NO, total YES) crossed with a sport.
- **Tight quote**: ask minus bid of 5c or less on the leg's own side.
- **Hit − ask**: realized hit rate minus mean ask, in points. Zero means the leg is priced at its hit rate.

### 1.3 Protocol

- Every prediction for a date uses only rows from earlier dates. Cell records are updated after the whole date is scored.
- Standard errors are clustered on slate date. A "z" is a clustered contrast of (hit − ask) between two groups.
- Thresholds for the new gate variants reuse CLA-179's values (60 legs, 4 slates, −1.5 points) and were fixed before the first run. The 21-day window was also fixed in advance.
- One rule below is hindsight by construction (the static exclusion of NCAAB and `*PROT` YES). It is shown as a decomposition, not as a test.

### 1.4 What could not be tested

- **Legs dated Dec 27 or later.** None are graded. CLA-179's promotion counters therefore all stand at zero; Dec 26 remains the only forward slate.
- **The ledger has not moved.** It still holds 40 Dec 26 tickets and 465 graded Dec 26 legs, last graded 10:25 PM PT, the same as when CLA-179 ran. The new Dec 26 evidence here is the tracked panel, which CLA-179 did not use for that date.
- **Team tails on real asks** are still 204 placed legs. The tracker carries no NBA, NHL or NFL totals or spreads.
- **MLB and NCAAF** have no usable priced sample (as in CLA-179). Soccer, tennis, UFC and other sports are out of scope and were not evaluated; women's college basketball legs in the ticket ledger were dropped.
- Python and DuckDB are refused in this runner. Every number comes from an inline `jq` program saved in `CLA-210_scripts/README.md`. The Python in section 3.4 has not been executed.

## 2. Results

### 2.1 The track-record gate

**Seven admission rules on the 3,179 placed legs.** "Diff" is admitted minus rest, in points of (hit − ask).

| Rule | Admitted | Hit / ask | Rest | Rest hit | Diff | SE | z | Diff with `*PROT` YES and NCAAB removed |
|---|---|---|---|---|---|---|---|---|
| CLA-179 gate | 1,359 | 93.30% / 92.91c | 1,820 | 91.76% | +1.67 | 1.01 | 1.65 | +0.47 (z 0.51) |
| Gate, backing off to the class pooled over sports when the cell is thin | 1,571 | 93.19% / 92.99c | 1,608 | 91.67% | +1.52 | 1.13 | 1.35 | +0.08 (z 0.07) |
| Gate on the last 21 days only | 1,246 | 93.18% / 92.96c | 1,933 | 91.93% | +1.29 | 0.96 | 1.34 | +0.09 (z 0.10) |
| Seasoned cell (60 legs, 4 slates), no bias test, any class | 2,094 | 92.88% / 92.93c | 1,085 | 91.52% | +1.52 | 1.15 | 1.32 | −0.23 (z −0.21) |
| Block only proven-bad cells, blueprint classes | 2,105 | 92.78% / 93.02c | 1,074 | 91.71% | +0.95 | 1.04 | 0.92 | +1.05 (z 0.87) |
| Block only proven-bad cells, any class, no NCAAB | 2,777 | 92.65% / 92.98c | 402 | 90.80% | +1.87 | 0.75 | 2.50 | rest is empty |
| Static: not NCAAB and not `*PROT` YES (hindsight) | 2,529 | 93.12% / 92.95c | 650 | 89.69% | +3.60 | 0.95 | 3.80 | rest is empty |

Reading:

- **Every rule's lift disappears once `*PROT` YES and NCAAB legs are taken out of the comparison.** The last column never reaches z 1.
- **The static two-class exclusion separates better than any record-based rule** (+3.6 points against +1.7) and keeps 80% of the legs instead of 43%. It was written after seeing the data, so its z is not a test. It shows where the gate's effect comes from.
- **The walk-forward version of that exclusion is the sixth row.** It blocks a cell only once its record is bad. It blocked NCAAB (by standing rule) and `*PROT` YES in the NBA from Dec 25, and nothing else. Its z of 2.5 is the honest out-of-sample number for "these two groups are mispriced".
- **Backing off to a pooled class does not bring team tails in sooner.** It added 212 legs (196 hits, 92.5% at 93.5c), mostly NFL and NHL prop NO. No total-NO or spread-NO cell passed: the pooled total-NO class had 43 graded legs before Dec 26.
- **A shorter memory does not help.** The 21-day gate dropped 113 legs that the full-history gate admitted; those hit 107 times (94.7% at 92.4c).

Dec 26 fold: the CLA-179 gate admitted 50 legs (49 hit); the proven-bad block admitted 82 (80 hit); all 181 legs hit 170 times.

**Does a cell's record predict its next slate?** Regression of each leg's (hit − ask) on its cell's bias over earlier dates, legs in seasoned cells only. A slope of 1.0 would mean past bias carries over in full.

| Sample | n | Slates | Slope | SE |
|---|---|---|---|---|
| All classes | 2,094 | 30 | 0.35 | 0.24 |
| Blueprint classes | 1,485 | 19 | 0.44 | 0.22 |
| `*PROT` YES and NCAAB removed | 1,941 | 29 | −0.72 | 0.57 |
| All classes, 21-day record | 1,954 | 30 | 0.09 | 0.22 |

Outside the two known groups the slope is negative. The four cells with at least 30 legs on each side of Dec 15 changed rank:

| Cell | Before Dec 15 (n, bias) | From Dec 15 (n, bias) |
|---|---|---|
| Prop NO, NBA | 474, +0.7 | 615, −0.4 |
| Standard YES prop, NBA | 490, −0.2 | 157, −1.7 |
| Prop NO, NFL | 136, −0.3 | 53, +1.9 |
| Prop NO, NHL | 226, 0.0 | 149, +3.0 |

**What the gate costs.** Among legs the standing rules allow (not NCAAB, not a standard YES prop) and excluding `*PROT` YES:

| Group | n | Hit | Mean ask | Hit − ask |
|---|---|---|---|---|
| Admitted by the gate | 1,359 | 93.30% | 92.91c | +0.39 |
| Held back by the gate | 507 | 93.69% | 93.17c | +0.52 |

The held-back legs are prop NO in the NFL (129 of 137), NBA (86 of 92) and NHL (66 of 70) before those cells reached 60 legs, and team tails (186 of 199 across twelve small cells).

**Class table, placed at 90c+ outside NCAAB:**

| Class | n | Hits | Hit | Mean ask |
|---|---|---|---|---|
| Prop NO | 1,653 | 1,544 | 93.4% | 93.1c |
| Standard YES prop (not allowed by standing rule) | 663 | 612 | 92.3% | 92.8c |
| `*PROT` YES, 96c+ | 88 | 88 | 100.0% | 97.5c |
| `*PROT` YES, 90–95c | 286 | 244 | 85.3% | 92.4c |
| Total YES | 107 | 99 | 92.5% | 92.6c |
| Total NO | 53 | 52 | 98.1% | 92.5c |
| Spread NO | 44 | 40 | 90.9% | 92.0c |
| NCAAB totals (for reference) | 133 | 113 | 85.0% | 92.4c |
| NCAAB other (for reference) | 143 | 138 | 96.5% | 92.7c |

### 2.2 NBA role lock on NO ceilings

**A data gap in CLA-179.** Its "U" class was described as players with fewer than 8 prior games or a name mismatch. Of its 702 "U" legs at 90c+, 606 sit on Dec 22 (77), Dec 23 (435) and Dec 25 (94). The role table has no rows for Dec 22 or Dec 23 games and only two of the Dec 25 games, so the join by game id found nothing. Every leg on Dec 22 and Dec 23 landed in "U", and "U" was counted with the non-locked group.

I re-derived the class for those legs from each player's latest earlier game in the role table. 589 legs gained a class; 113 stay unknown. Dec 26 legs were classified the same way.

**Role-locked (classes A and B) against no role lock (class C), tracked NBA NO legs at ask 0.90+:**

| Cut | Locked n | Locked hit / ask | Not locked n | Not locked hit / ask | Diff | SE | z |
|---|---|---|---|---|---|---|---|
| All 18 slates | 1,598 | 93.62% / 94.47c | 1,672 | 91.33% / 93.20c | +1.03 | 1.26 | 0.81 |
| All 18 slates, tight quotes | 1,556 | 93.77% / 94.42c | 1,580 | 92.85% / 93.10c | −0.41 | 0.89 | −0.46 |
| Dec 3–21 (14 slates; CLA-179's effective sample) | 1,187 | 94.27% / 94.50c | 1,232 | 90.34% / 93.14c | +2.57 | 1.43 | 1.79 |
| Dec 3–21, tight quotes | 1,162 | 94.23% / 94.46c | 1,168 | 91.87% / 93.05c | +0.95 | 0.89 | 1.07 |
| Dec 22, 23, 25 (newly classified) | 318 | 91.82% / 94.35c | 333 | 92.79% / 93.42c | −1.89 | 1.99 | −0.95 |
| Dec 22, 23, 25, tight quotes | 305 | 92.13% / 94.29c | 307 | 94.79% / 93.26c | −3.69 | 1.26 | −2.91 |
| Dec 26 (forward) | 93 | 91.40% (85) / 94.46c | 107 | 98.13% (105) / 93.24c | −7.95 | one slate | |
| Dec 26, tight quotes | 89 | 93.26% (83) / 94.40c | 105 | 98.10% (103) / 93.18c | −6.06 | one slate | |
| Dec 22–26 (4 slates) | 411 | 91.73% / 94.37c | 440 | 94.09% / 93.38c | −3.36 | 2.42 | −1.39 |
| Dec 22–26, tight quotes | 394 | 92.39% / 94.31c | 412 | 95.63% / 93.24c | −4.32 | 1.24 | −3.47 |

At ask 0.95+, where CLA-179 proposed the veto:

| Cut | Locked | Not locked |
|---|---|---|
| All quotes, 18 slates | 94.60% / 96.68c (n 797) | 91.31% / 96.49c (n 495) |
| Tight quotes, 18 slates | 94.78% / 96.66c (726 of 766) | 94.80% / 96.42c (419 of 442) |
| Tight quotes, Dec 22–26 | 92.86% (169 of 182) | 95.12% (117 of 123) |

Reading:

- The role-lock advantage is confined to Dec 3–21 and to wide quotes. On the four newest slates it reverses, and on Dec 26, the only slate after the role rules were written, non-locked legs hit 105 of 107.
- CLA-179's 95c+ finding (non-locked legs missing 8.7%) was the wide-quote trap. On tight quotes the two groups are identical at 94.8%.
- By market on Dec 22–26 the sign is negative in all four: assists −2.5, points −1.9, rebounds −0.9, threes −7.3.
- Standard errors on three or four slates are unreliable, so the z of −3.5 should not be read as proof that role-locked legs are worse. The supportable statement is that the role lock has no positive effect out of period.

### 2.3 NO-ceiling calibration through Dec 26

Tracked NBA NO legs at ask 0.90+ on tight quotes, 18 slates, all role classes. λ is the payout added per unit of miss risk: mean ln(1/ask) ÷ −ln(hit rate). Above 1 means the leg adds more multiple than it costs in survival. The last column is the expected return on $5.00 across six such legs.

| Ask | n | Hits | Hit | Mean ask | Hit − ask (SE) | Brier (ask) | λ | $5.00, six legs |
|---|---|---|---|---|---|---|---|---|
| 90–91c | 812 | 741 | 91.26% | 90.50c | +0.76 (0.91) | 0.0799 | 1.09 | $5.26 |
| 92–93c | 791 | 728 | 92.04% | 92.50c | −0.47 (0.87) | 0.0733 | 0.94 | $4.85 |
| 94–95c | 710 | 665 | 93.66% | 94.43c | −0.77 (1.03) | 0.0596 | 0.88 | $4.76 |
| 96–97c | 646 | 618 | 95.67% | 96.49c | −0.83 (0.92) | 0.0414 | 0.81 | $4.75 |
| 98–99c | 305 | 291 | 95.41% | 98.32c | −2.91 (0.88) | 0.0444 | 0.36 | $4.17 |
| All | 3,264 | 3,043 | 93.23% | 93.76c | −0.53 (0.47) | 0.0630 | | |

- Against the mid (92.81c) the whole set runs +0.42 points (SE 0.47). Brier is 0.06297 for the ask and 0.06294 for the mid.
- **Payout efficiency falls with every step up in ask, and collapses at 98–99c.** Those legs missed 4.6% of the time against 1.7% priced. CLA-100 (overconfidence above 97%) and CLA-176 (98c+ legs least efficient) point the same way from other panels, and CLA-206 measured 783 quoted legs at 98.5c+ across sports at 97.6% against a 99.0c ask.
- The four newest slates alone (844 legs) hit 93.84% against 93.77c. Their 98–99c bucket hit 78 of 82 (95.1%).
- Quotes wider than 5c: 107 of 146 (73.3%) at a 95.3c ask. The width filter stays.
- By market on tight quotes: points −1.2 (SE 0.6, n 814), assists −0.7 (0.6), rebounds −0.4 (0.7), threes +0.1 (1.0).

### 2.4 `*PROT` YES floors

374 placed legs at ask 0.90–0.99 on six dates: Nov 27 (3), Dec 21 (111), Dec 22 (5), Dec 23 (108), Dec 25 (37), Dec 26 (110). The tracker holds a standard-series twin quote for 241 of them. "First twin mid" is the twin's first logged pregame mid, which precedes placement; CLA-171 used the last pregame mid, which may not.

**Five ways to price the 241 legs that have a twin:**

| Probability used | Mean | Brier | Hit − probability (SE, five dates) |
|---|---|---|---|
| `*PROT` ask | 93.11c | 0.11398 | −5.97 (0.87) |
| First twin mid | 90.21c | 0.11161 | −3.07 (1.07) |
| Last twin mid | 90.35c | 0.11132 | |
| Ask − 3c, fixed | 90.11c | 0.11129 | −2.97 (0.87) |
| Ask − premium measured on earlier dates | | 0.11144 | |

Realized hit rate: 210 of 241 (87.1%). The premium (ask minus first twin mid) was 2.4c on Dec 21, 3.1c on Dec 23, 2.3c on Dec 25 and 3.4c on Dec 26.

- All four alternatives beat the ask by about 0.0025 of Brier and are indistinguishable from each other. The twin quote adds nothing over subtracting 3c.
- None is calibrated on these dates: each is still about 3 points high. The shortfall therefore has two parts of similar size: a protection premium of about 3c in the `*PROT` ask, and a further 3 points by which the chosen legs fell short of their own standard-series price.
- The second part looks like selection, not a cold slate. CLA-173 found placed standard YES props also ran 5.7 points under their price on these dates, while CLA-205 found tracked, unselected NBA YES quotes within 1 point of their mid on the same dates. Five dates cannot settle it.
- On the 133 legs with no twin quote, ask − 3c was close: hit 91.7% against 91.4c.

**Does the twin sort legs?** Yes, weakly, and not enough to make a 90% leg:

| First twin mid | n | Hits | Hit | Mean twin mid | Mean `*PROT` ask |
|---|---|---|---|---|---|
| Below 87c | 20 | 15 | 75.0% | 84.1c | 91.6c |
| 87–90c | 89 | 75 | 84.3% | 88.5c | 91.4c |
| 90–92c | 63 | 56 | 88.9% | 90.8c | 93.1c |
| 92–95c | 55 | 50 | 90.9% | 93.0c | 95.2c |
| 95c+ | 14 | 14 | 100.0% | 96.0c | 98.2c |

Twin mid of 0.90 or higher against lower: 120 of 132 (90.9%) against 90 of 109 (82.6%), a gap of 8.3 points (SE 5.1, z 1.6). The gap was the same size in both halves: Dec 21–23, 67 of 74 against 58 of 70; Dec 25–26, 53 of 58 against 32 of 39.

**The ask band does the real sorting:**

| `*PROT` ask | Twin mid ≥ 0.90 | Twin mid < 0.90 | No twin quote | All |
|---|---|---|---|---|
| 90–95c | 81 of 93 (87.1%) | 88 of 107 (82.2%) | 75 of 86 (87.2%) | 244 of 286 (85.3%) |
| 96–99c | 39 of 39 | 2 of 2 | 47 of 47 | 88 of 88 |

- Inside the 90–95c band no subgroup reaches 90%. A twin mid of 0.90+ lifts the hit rate by 4.9 points over a lower twin (about one standard error).
- At 96c and above the legs hit 88 of 88 against a 97.5c mean ask. The 95% lower bound on that rate is 95.8%, so the data cannot tell 96% from 100%.
- The 96c line was drawn on the full sample. The forward evidence for a cut in this region is CLA-178's: a 95c threshold chosen on Dec 21–23 held at 61 of 64 (95.3%) on Dec 24–26.
- Dec 26 alone, all `*PROT` YES legs: 101 of 110 at 90c+ (91.8% against 94.3c) and 70 of 90 below 90c (77.8% against 84.5c). The premium problem runs below 90c too.

CLA-179's promotion test for twin pricing asked for 184 hits in 200 legs with a twin mid of 0.90+. At the 90.9% observed here that test passes 35% of the time. The rule as written is unlikely to promote and should be replaced (section 3).

Two sibling briefs finished during this run and agree on the band split from differently built panels. CLA-205 (NBA `*PROT` YES, seven dates): 90–95c hit 85.1% (n 242), 95–98c hit 96.6% (n 89). CLA-206 (ticket-leg table through Dec 26): 90–95c 222 of 259, 95c+ 114 of 117. CLA-205 also fitted a class haircut in log-odds (−0.4155) on earlier protected legs, which cut the gap against the ask from −4.8 to −1.1 points on 386 walk-forward legs. That haircut equals 3.2c at a 93c ask and 1.5c at 97c, so it agrees with the flat 3c in the 90–95c band and is gentler above it. It was not scored on this panel.

### 2.5 Team tails and tail-total boosters

No new priced data beyond what CLA-179 scored. For the record:

| Sample | n | Hits | Hit | Mean ask |
|---|---|---|---|---|
| All team tails at 90c+ outside NCAAB, to Dec 26 | 204 | 191 | 93.6% | 92.4c |
| NBA | 117 | 111 | 94.9% | |
| NHL | 46 | 43 | 93.5% | |
| NCAAF | 30 | 26 | 86.7% | |
| NFL | 11 | 11 | 100.0% | |
| Dec 26 fold only | 17 | 17 | 100.0% | 92.1c |

- Seventeen of seventeen has a 95% lower bound of 81.6%. It is consistent with the 93.6% pooled rate and adds little.
- Supply is the binding constraint. Team tails appeared on 20 of 41 slates, about 10 legs per slate over the last ten of those. CLA-179's 150-leg test needs roughly 15 slates, and its 40-leg NHL minimum roughly 17.
- No gate variant in 2.1 admitted a total-NO or spread-NO cell. Under a record-based gate these legs would stay locked out through January.
- `research/live_snipe/tail_total_boosters.py` is unchanged since CLA-179 read it (1,281 lines at 3:07 AM PT). The NFL margin is still 12.0 (line 55), which CLA-179 measured as an 84.6% rung; the NBA overtime-trap veto is still on (line 53).

### 2.6 Exposure cap, rungs and duplicated legs

**Safe rung against the next tighter rung of the same player.** Tracked NBA NO legs, tight quotes, Dec 3–25: 1,130 player-market-dates where a rung at 90c+ sits directly above a rung priced below 90c.

| Rung | Hit | Mean ask | Misses |
|---|---|---|---|
| Safe rung (90c+) | 93.3% | 95.4c | 76 |
| Next tighter rung, same player | 80.3% | 83.6c | 223 |

| Market | Safe rung hit | Tighter rung hit | n |
|---|---|---|---|
| Assists | 95.9% | 80.0% | 170 |
| Points | 93.1% | 79.2% | 231 |
| Rebounds | 92.0% | 79.2% | 250 |
| Threes | 93.1% | 81.4% | 479 |

- Dropping to the tighter rung costs 13 points of leg hit probability.
- Every one of the 76 safe-rung misses is also a tighter-rung miss, by construction. A book already at its cap on the safe rung that adds the tighter rung doubles its loss on the same event.
- This supports the standing rule: at the cap, switch to a different player. Different-player prop NO legs miss independently (CLA-179 measured 0.91 of the independent rate across games).

**Does a leg placed on many tickets hit less often?** Unique priced legs on fully graded tickets through Dec 25, six core sports, all asks.

| Tickets holding the leg | Unique legs | Ticket-legs | Hit | Mean ask | Hit − ask (SE) |
|---|---|---|---|---|---|
| 1 | 4,885 | 4,885 | 84.7% | 84.8c | −0.1 (0.5) |
| 2–3 | 2,124 | 4,874 | 85.5% | 86.1c | −0.6 (0.9) |
| 4–7 | 612 | 2,892 | 86.1% | 87.5c | −1.4 (1.4) |
| 8–15 | 49 | 488 | 73.5% | 84.2c | −10.8 (2.7) |

Prop NO and team tails only: +0.4 (n 2,794), +0.4 (1,240), −1.1 (SE 2.0, n 329), −4.3 (SE 3.9, n 22).

Ticket-leg misses against priced misses, with each leg counted at most K times:

| Cap K | All groups: actual / priced | Ratio | Prop NO + team tails: ratio |
|---|---|---|---|
| None | 1,986 / 1,859.6 | 1.068 | 1.000 |
| 8 | 1,955 / 1,842.2 | 1.061 | 1.000 |
| 4 | 1,845 / 1,755.6 | 1.051 | 1.000 |
| 2 | 1,558 / 1,500.3 | 1.038 | |
| 1 (unique legs) | 1,153 / 1,121.3 | 1.028 | 0.983 |

- Across all groups, repeating legs turns a 2.8% excess of misses into 6.8%. The heavily copied legs that underperform are `*PROT` YES and NCAAB legs.
- Within prop NO and team tails, copies carry no bias at any cap. There a cap controls variance, not hit rate.
- The most-copied tenth of legs (767) carries 28% of ticket-legs and 29% of ticket-leg misses.

### 2.7 Dec 26 ticket fold

Twenty-six of the 40 Dec 26 tickets have every leg priced and graded (mean 32.3 legs).

| Measure | Priced | Realized |
|---|---|---|
| Misses per ticket | 4.24 | 5.27 |
| Tickets with every leg hitting | 0.7 (2.7%) | 0 |
| Tickets with at most one miss | 2.9 (11.2%) | 1 |

| Leg group | Unique legs | Unique misses: priced / actual | Ticket-legs | Ticket-leg misses: priced / actual |
|---|---|---|---|---|
| Prop NO | 106 | 15.0 / 13 | 413 | 53.7 / 69 |
| `*PROT` YES | 95 | 13.1 / 17 | 184 | 24.1 / 36 |
| Team tails | 44 | 6.2 / 7 | 108 | 13.8 / 16 |
| Other | 33 | 5.2 / 7 | 136 | 18.6 / 16 |

- **Prop NO legs were fine as legs and bad as a book.** They missed fewer times than priced (13 against 15.0), yet produced 15 more ticket-leg misses than priced. Missed prop NO legs sat on 5.3 tickets on average; those that hit sat on 3.7. Five missed legs were on 11, 10, 10, 10 and 8 tickets: 49 of the 69.
- `*PROT` YES legs missed more than priced at both levels, as on earlier slates.
- CLA-179's counterfactual (keep only prop NO and team tails) does not repeat its earlier clean result on this slate: 25 tickets, 20.8 legs, 2.70 misses priced against 3.40 realized, 2 all-hit tickets against 2.2 predicted. The gap is the duplication above. One slate with repeated legs is attribution, not a test.

### 2.8 Dabble 16-leg slips

CLA-179 reported structural unders (NHL goals or assists "less", NBA double-double or triple-double "less") at 81–89% against 59–63% for other legs. Two checks.

**Structural legs and other legs rarely share a slate.** Of 39 slates, 12 are entirely structural, 20 have none and 7 are mixed. The large gap is mostly a comparison between different weeks.

| Slate type | Legs | Hit | Engine `p` | Brier |
|---|---|---|---|---|
| All structural (12 slates) | 174 | 85.6% | 82.5% | 0.122 |
| No structural (20 slates) | 649 | 61.3% | 59.5% | 0.238 |
| Mixed (7 slates): structural | 38 | 81.6% (31) | 75.3% | 0.158 |
| Mixed (7 slates): other | 101 | 58.4% (59) | 62.2% | 0.247 |

- Inside the seven mixed slates the gap is still 23 points, so the effect is real, on a small sample.
- **No structural leg has been placed since Dec 3.** The nine slates from Dec 4 to Dec 25 hold 312 graded legs and none is structural. The files do not show whether Dabble stopped offering them or the builder stopped choosing them.

**Does the engine's own probability already rank them?** Mostly. At the same engine `p`, structural legs still hit more often:

| Engine `p` | Structural | Other |
|---|---|---|
| 55–65% | 9 of 9 | 61.7% (n 520) |
| 65–75% | 24 of 29 (82.8%) | 61.5% (n 117) |
| 75–85% | 78.4% (n 102) | none |
| 85%+ | 93.1% (n 72) | none |

**Ranking a slate by engine `p`.** On the 13 slates with at least 24 graded legs, the 16 highest-`p` legs hit 148 of 208 (71.2%) against 58.6% for the rest. Hits per 16-leg slip: 12, 7, 8, 14, 13, 11, 15, 13, 10, 10, 10, 11, 14. Mean 11.4; none reached 16.

All-hit probability for exactly 16 legs: 0.03% at 60% per leg, 0.4% at 71%, 3.9% at 82%, 8.3% at 86%, 31% at 93%. Ranking by engine `p` moves a slip from the first figure to the second. Only a slate of structural-grade legs reaches the third and fourth.

### 2.9 Prototype audit

`CLA-179_scripts/cla179_booster_engine_shadow.py` still cannot be run here. I copied its `classify()` into `jq` and compared it with the reference class on 10,216 placed contracts.

| Check | Result |
|---|---|
| Class agreement | 10,213 of 10,216 |
| Mismatches | 3, all series `KXNFLPASSCOMP` (pass completions fall through to "moneyline") |
| Mismatches at ask 0.90+ | 0, so its replay would use the same classes as the 3,179-leg reference |

Defects found by reading the file:

1. `_market_of()` sends every NBA prop series that does not end in AST, REB or 3PT to the points thresholds. A combined points-rebounds-assists, steals or blocks series would be role-classed as points.
2. `classify()` has no hint for completions, attempts or baseball markets (`COMP`, `ATT`, `HR`, `HIT`, `KS`), so those props become "moneyline".
3. `nba_role_class()` uses the raw rung; the reference uses the rung rounded up. They agree on whole-number rungs only.
4. `assemble_shadow_ticket()` treats a missing game key as one game, so it keeps only the first leg without one.
5. For `*PROT` YES legs `score_leg()` prices off the twin mid, which section 2.4 shows adds nothing over subtracting 3c and needs a second quote.
6. The role-lock veto and the `vetted` admission test implement rules this report rejects.

Nothing from CLA-179 has reached production. The strings `cell_not_vetted`, `prot_premium_only` and `no_role_lock_95` do not occur in `research/live_snipe/preplacement_gate.py` (4,060 lines, unchanged) or `tail_total_boosters.py`, and `research/claude_architect/shadow/` does not exist. The changes below can therefore replace CLA-179's section 3 before anything is built.

## 3. Revised shadow specification

This replaces sections 3.1–3.6 of CLA-179. Features not listed are unchanged from that report.

### 3.1 Feature definitions

All features use information available before the earliest tip on the ticket.

| Feature | Definition | Status |
|---|---|---|
| `cls`, `cell` | As CLA-179: A `*PROT` YES prop, B standard YES prop, C prop NO, D / E total YES / NO, F / G spread YES / NO, H moneyline or period winner; `cell` = `cls` + sport | kept |
| `width` | ask − bid on the leg's own side at build time | kept |
| `ask_bucket` | "90-91", "92-93", "94-95", "96-97", "98-99" from the ask | new |
| `prot_band` | For class A: "ge96" when ask ≥ 0.96, else "lt96" | new |
| `p_leg` | Class A: ask − 0.03. Every other class: the leg's own mid | changed (was twin mid) |
| `twin_mid_first` | For class A: first logged pregame mid of the same player, rung and date on the standard series. Logged for evaluation; not used in `p_leg` or admission | changed to log-only |
| `copies_today` | Number of tickets already built today that hold this exact leg (ticker and side) | new |
| `held_rungs` | Rungs of the same player and market already held on any ticket today | new |
| `tail_margin`, `tail_p0` | As CLA-179: rung minus closing line, and the walk-forward pooled hit rate of that sport, family and margin | kept |
| `cell_n`, `cell_dates`, `cell_bias` | Graded legs, slates and mean (hit − ask) of the cell at 90c+ on earlier dates | kept, monitor only |
| `role_class` | CLA-074 class A / B / C / U from the previous 20 games. When the role table has no row for today's game, use the player's latest earlier row | kept, log only |
| `vetted`, `role_lock` as admission inputs | | removed |

### 3.2 Thresholds

| Rule | Threshold | Evidence |
|---|---|---|
| Classes that can fill a booster slot | A, C, D, E, G (spread YES and moneylines stay out, as in CLA-179) | 9 placed legs at 90c+ in the other classes; no evidence to add them |
| Ask band, classes C, D, E, G | 0.90–0.96 | CLA-179; 96–97c runs −0.8 to −3.8 points in two panels |
| NO ceiling at 98–99c | never a booster; pre-bet warning on live tickets | 2.3: 291 of 305 at 98.3c |
| `*PROT` YES in a 90%+ slot | ask ≥ 0.96 | 2.4: 88 of 88; below it 244 of 286 |
| `*PROT` YES below 96c | allowed on a ticket, counted as a sub-90 leg at `p_leg` = ask − 0.03 | 2.4 |
| Quote width | ≤ 0.05 | 2.3: wide quotes 107 of 146 |
| Team tail | `tail_p0` ≥ 0.93; NFL total margin ≥ 21; NBA total margin ≥ 25; NHL NO Over 10.5 or higher | CLA-179 section 2.3, unchanged |
| Copies of one leg per slate | ≤ 4 tickets (proposed, not fitted) | 2.6, 2.7: variance control |
| At the copy cap on a ceiling rung | take a different player; never a tighter rung of the same player | standing rule; 2.6: −13 points |
| Rungs of one player and market across the day's tickets | one | 2.6; CLA-179 same-player miss pairs 3.7 times the independent rate |
| NCAAB | never on a Kalshi parlay | standing rule; 2.1 |
| Standard YES prop | never; `*PROT` is mandatory on every YES player prop | standing rule |
| Protected Picks | enabled on every Kalshi parlay | standing rule |
| Dabble | exactly 16 legs; rank by engine `p`; break ties toward structural unders | standing rule; 2.8 |

The record gate (60 legs, 4 slates, −1.5 points) and the role-lock veto at 95c+ are withdrawn as admission rules.

### 3.3 Pseudocode

```
for leg in candidate_legs(today):
    leg.cls, leg.cell = classify(leg.series, leg.side, leg.sport)
    leg.p_leg = leg.ask - 0.03 if leg.cls == "A" else mid(leg)

    reasons = []
    if leg.sport == "ncaab":                         reasons += ["ncaab_on_kalshi"]
    if leg.cls == "B":                               reasons += ["yes_prop_needs_prot"]
    if leg.cls not in "ABCDEG":                      reasons += ["class_not_listed"]
    if leg.bid is None or leg.ask - leg.bid > 0.05:  reasons += ["wide_quote"]
    if leg.cls == "A":
        if leg.ask < 0.96:                           reasons += ["prot_below_96"]
    elif not 0.90 <= leg.ask <= 0.96:                reasons += ["ask_band"]
    if leg.cls in "DEG" and leg.tail_p0 < 0.93:      reasons += ["tail_base_rate"]
    if copies_today(leg) >= 4:                       reasons += ["exposure_cap_switch_player"]
    if leg.cls == "C" and other_rung_held(leg):      reasons += ["same_player_ladder"]
    leg.shadow_admit = (reasons == [])

    monitors = []                                    # logged, never block
    if leg.cls == "C" and leg.ask >= 0.98:           monitors += ["no_ceiling_98"]
    if cell_n(leg) < 60 or cell_dates(leg) < 4:      monitors += ["cell_unseasoned"]
    elif cell_bias(leg) < -0.015:                    monitors += ["cell_bias_alert"]
    write_shadow_row(leg, reasons, monitors)

# Ticket assembly (shadow): Protected Picks on; *PROT on every YES player prop; no NCAAB;
# one booster per game; one rung per player and market per day; a leg on at most 4 tickets.
# When a ceiling rung is at its cap, move to the next player, not to a tighter rung.
# After grading: update the cell record, then score.
```

### 3.4 Prototype (not executed)

Replacement for the admission part of `score_leg()` in the CLA-179 prototype. This runner refuses Python, so the function below has not been run. Its reference values are the tables in section 2.

```python
ASK_MIN, ASK_MAX = 0.90, 0.96
PROT_YES_MIN = 0.96
PROT_HAIRCUT = 0.03
MAX_WIDTH = 0.05
MAX_COPIES = 4
TAIL_MIN_P0 = 0.93
NCAAB = {"ncaab", "cbb", "ncaam"}
EPS = 1e-9


def p_leg(cls, ask, bid):
    if cls == "A":
        return ask - PROT_HAIRCUT
    return (ask + bid) / 2 if bid is not None else ask


def admit_v1(leg, copies_today, held_rungs, cell):
    """leg: cls, sport, ask, bid, rung, tail_p0. copies_today: tickets already holding
    this leg today. held_rungs: rungs of this player and market held today.
    cell: dict with cell_n, cell_dates, cell_bias from earlier dates."""
    cls, ask, bid = leg["cls"], leg["ask"], leg.get("bid")
    reasons, monitors = [], []
    if leg["sport"].lower() in NCAAB:
        reasons.append("ncaab_on_kalshi")
    if cls == "B":
        reasons.append("yes_prop_needs_prot")
    if cls not in ("A", "B", "C", "D", "E", "G"):
        reasons.append("class_not_listed")
    if bid is None or ask - bid > MAX_WIDTH + EPS:
        reasons.append("wide_quote")
    if cls == "A":
        if ask < PROT_YES_MIN - EPS:
            reasons.append("prot_below_96")
    elif not (ASK_MIN - EPS <= ask <= ASK_MAX + EPS):
        reasons.append("ask_band")
    if cls in ("D", "E", "G") and (leg.get("tail_p0") is None or leg["tail_p0"] < TAIL_MIN_P0):
        reasons.append("tail_base_rate")
    if copies_today >= MAX_COPIES:
        reasons.append("exposure_cap_switch_player")
    if cls == "C" and any(r != leg.get("rung") for r in held_rungs):
        reasons.append("same_player_ladder")

    if cls == "C" and ask >= 0.98 - EPS:
        monitors.append("no_ceiling_98")
    if cell["cell_n"] < 60 or cell["cell_dates"] < 4:
        monitors.append("cell_unseasoned")
    elif cell["cell_bias"] is not None and cell["cell_bias"] < -0.015:
        monitors.append("cell_bias_alert")
    return {"shadow_admit": not reasons, "reasons": reasons, "monitors": monitors,
            "p_leg": p_leg(cls, ask, bid)}
```

Fixes the rest of the prototype needs before a first run: add `COMP|ATT|HR|HIT|KS` to the prop hint; make `_market_of()` return `None` (no role class) for any series that is not points, rebounds, assists or threes; round the rung up before role classing; key a leg with no game on its ticker.

### 3.5 Shadow output schema

One JSON object per candidate leg per build, appended to `research/claude_architect/shadow/booster_engine_v1.jsonl` (new file; nothing reads it yet). Changes from CLA-179's schema are marked.

| Field | Type | Meaning |
|---|---|---|
| `build_ts` | string, ISO with PT offset | When the candidate list was scored |
| `slate_date` | string | Tip date, PT |
| `ticker`, `side`, `sport`, `series` | string | Leg identity |
| `game`, `player`, `rung` | string or null, string or null, number or null | Independence keys |
| `ask`, `bid`, `width` | number | Quote on the leg's side at `build_ts` |
| `ask_bucket` | string | **New.** Section 3.1 |
| `cls`, `cell` | string | Class and class + sport |
| `p_leg` | number | Probability used |
| `p_leg_rule` | "ask_minus_3c" or "mid" | **New.** Which rule produced `p_leg` |
| `p_leg_alt_logit` | number or null | **New.** Class A only: CLA-205's log-odds haircut, 1 / (1 + ((1 − ask) / ask) × e^0.4155). Logged so the two haircuts can be compared on forward legs; not used |
| `prot_band` | "ge96", "lt96" or null | **New.** Class A only |
| `twin_ticker`, `twin_mid_first` | string or null, number or null | **Changed.** Logged for evaluation only |
| `copies_today`, `held_rungs` | integer, array of numbers | **New.** Exposure state before this leg is added |
| `tail_margin`, `tail_p0` | number or null | Team tails only |
| `cell_n`, `cell_dates`, `cell_bias` | number | Monitor inputs |
| `role_class` | "A", "B", "C", "U" or null | **Changed.** NBA NO legs; logged only |
| `shadow_admit` | boolean | All blocking checks passed |
| `reasons` | array of strings | Failed blocking checks |
| `monitors` | array of strings | **New.** Non-blocking flags |
| `placed_live`, `live_copies` | boolean, integer | **`live_copies` new.** Whether production placed the leg, and on how many tickets |
| `result`, `graded_ts` | "hit" / "miss" / "void" / null, string or null | Filled by the grader |

Removed: `vetted`, `role_lock`, `twin_mid` as an input to `p_leg`.

### 3.6 Promotion criteria

Counted on legs dated Dec 27 or later, placed or tracked, quote width ≤ 5c where a bid is logged, six core sports. All counters stand at zero today. Pass probabilities are exact binomial.

| Rule | Sample | Pass mark | Passes if the true rate is… | Extra condition | Slates needed at recent supply |
|---|---|---|---|---|---|
| `*PROT` YES fills a 90%+ slot at 96c+ | 150 such legs | ≥ 141 hits (94.0%) | 90%: 6%. 93%: 39%. 95%: 78%. 97%: 98% | `*PROT` YES at 90–95c hits at least 4 points lower on the same slates | about 9 (18 legs per slate) |
| Lift the 96c line (treat 90–95c `*PROT` YES as 90%+ legs again) | 200 legs at 90–95c | ≥ 184 hits (92.0%) | 85.3% (observed): 0.3%. 90%: 21%. 92%: 57%. 94%: 91% | none | about 4 |
| Keep NO ceilings at 98–99c out of booster slots | 300 such legs | Stays out unless ≥ 291 hit (97.0%) | 95.4% (observed): 11%. 97%: 59%. 98.3% (the ask): 97% | none | about 18 |
| Team tails | 150 legs passing section 3.2 | ≥ 141 hits (94.0%) | 90%: 6%. 93.6% (observed): 51%. 95%: 78%. 96%: 92% | at least 40 legs in each of NBA and NHL | about 15; NHL minimum about 17 |
| Dabble: rank by engine `p`, ties to structural unders | 150 structural legs | ≥ 123 hits (82.0%) | 75%: 3%. 80%: 31%. 81.6% (mixed-slate rate): 50%. 85%: 87% | top-16 legs beat the rest by 8 points or more over at least 10 slates | none placed since Dec 3 |
| Copy cap of 4 | 20 slates of shadow rows | Ticket-leg miss ratio (actual ÷ priced) under the cap is at or below the uncapped ratio | not a hit-rate test | report both ratios per slate | 20 |

Re-opening a rejected rule needs new evidence on at least 12 slates dated Dec 27 or later:

- **Record gate:** vetted minus held-back (hit − ask) of +1.0 point or more at clustered z ≥ 2.0, with `*PROT` YES and NCAAB legs removed from both sides.
- **Role lock:** locked minus not locked of +1.0 point or more at z ≥ 2.0 on quotes 5c wide or less.

Demotion: any promoted rule whose next 150 legs fall more than 2 clustered standard errors below their `p_leg` returns to shadow.

Dollars: shadow costs $0.00. Promotion changes which legs fill a ticket, not the stake per ticket. No result here is a reason to raise stakes.

## 4. Pre-bet and post-mortem audit hooks

**Pre-bet (shadow warnings, not blocks):**

- `prot_below_96`: a `*PROT` YES leg under 96c counted toward a ticket's 90%+ legs. On Dec 26 this would have flagged the 90–95c `*PROT` YES legs, which over six dates hit 85.3%.
- `no_ceiling_98`: a NO ceiling at 98c or 99c.
- `wide_quote`: width above 5c.
- `exposure_cap_switch_player`: the leg is already on 4 tickets today. On Dec 26 five missed prop NO legs were on 8 to 11 tickets.
- `same_player_ladder`: a second rung of a player and market already held today.
- `ncaab_on_kalshi`: any NCAAB leg.

Withdrawn from CLA-179's list: `cell_not_vetted`, `prot_premium_only`, `no_role_lock_95`.

**Post-mortem:**

- Report misses at two levels per slate and per leg group: unique legs (priced against actual) and ticket-legs (priced against actual). A gap between the two is duplication, not calibration. Dec 26 prop NO is the template: 13 against 15.0, then 69 against 53.7.
- List every missed leg held on more than 4 tickets, with its copy count.
- Keep the cell record (`cell_n`, `cell_dates`, `cell_bias`) as a table in the post-mortem. Raise `cell_bias_alert` when a seasoned cell is below −1.5 points. Treat it as a prompt to look for a pricing cause, as with `*PROT`. It is not a predictor of the next slate (2.1).
- Report `*PROT` YES by ask band (90–95c, 96c+) every slate.

None of these hooks exists in `research/live_snipe/preplacement_gate.py`. This brief proposes them and edits nothing.

## 5. Caveats

- **Dec 26 is one slate.** The role-lock reversal on that date is 200 legs. The four-slate result includes three dates that were on disk when the role rules were written, although CLA-179 never scored them.
- **Role classes on Dec 22–26 use stale rows.** The role table lacks Dec 22 and Dec 23 games and most of Dec 25, so those classes come from each player's latest earlier game and can be up to three games old. Fourteen Dec 26 NO legs at 90c+ had a name key shared by two players and were resolved on team code; 27 more had no match and are excluded.
- **Clustered errors on three to six slates are unreliable.** This applies to the newest role-lock rows and to every `*PROT` row.
- **`*PROT` YES has six slates.** The 85.3% in the 90–95c band may improve; the 96c line was drawn on the full sample. CLA-205's log-odds haircut could not be scored on this panel (the runner refused that one program), so the choice between it and the flat 3c is left to the shadow log.
- **The static exclusion in 2.1 is hindsight.** Its z of 3.8 is a decomposition. The walk-forward figure is 2.5.
- **Placed legs are selected legs.** The placed panel reflects the builder's choices. The tracked panel is unselected but covers only NBA props for the tests here.
- **The copy cap of 4 is a proposal, not a fitted value.** The evidence shows duplication adds variance; it does not identify the best cap.
- **Dabble structural legs** come from 19 slates between Nov 3 and Dec 3; whether the board still lists them was not checked.
- **Not re-run:** the cushion scanner, the RFQ haircut map and the line-relative tail tables. CLA-179's findings on those stand as written.

## 6. Reproducibility

- Programs and golden values: `research/claude_architect/reports/CLA-210_scripts/README.md`.
- Extracts written by this brief, all in `CLA-210_scripts/`: `wf_plc2.jsonl` (placed legs with 21-day and pooled-class records), `trk_role_full.jsonl` (tracked NBA legs with the role gap filled), `trk_dec26_role.jsonl` (Dec 26 tracked legs with role class), `prot_twin.jsonl` (`*PROT` YES legs with twin mids).
- Production line numbers refer to `research/live_snipe/tail_total_boosters.py` (1,281 lines) and `preplacement_gate.py` (4,060 lines) as read at 3:07 AM PT on Dec 27. Other agents edit that folder; re-check before relying on them.
