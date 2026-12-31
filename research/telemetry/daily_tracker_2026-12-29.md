# Daily Telemetry Tracker - 2026-12-29

Generated: 2026-12-30T23:53:27-08:00 PT | Total indexed events: 797,644

## 1. Funnel (Candidates -> Passed Gate -> Placed -> Filled -> Hit)

Taken and skipped hit rates below use verified pregame legs in the inclusive 0.85–0.95 ask band.

| Scope | Candidates | Passed Gate | Placed Legs | Tickets Placed | Fills | Stake ($) | Taken Hit Rate | Skipped Hit Rate |
|---|---:|---:|---:|---:|---:|---:|---|---|
| Slate 2026-12-29 | 1750 | 1465 | 805 | 51 | 51 | $154.93 | 530/587 (90.3%) | 137/158 (86.7%) |
| All-Time | 18732 | 12955 | 8376 | 609 | 591 | $1416.68 | 2579/2855 (90.3%) | 908/988 (91.9%) |

## Ask-Band Comparison (Slate 2026-12-29)

Only verified pregame snapshots are included. Each ticker and side counts once. Legs from the same game are correlated; game counts are shown in the JSON report.

| Pregame ask | Group | Taken | Skipped | Taken mean ask | Skipped mean ask |
|---|---|---|---|---|---|
| 0.85–0.95 | Main comparison | 530/587 (90.3%, pred 90.5%) | 137/158 (86.7%, pred 84.3%) | 0.909 | 0.891 |
| Below 0.85 | Outside current band | 49/73 (67.1%) | 94/111 (84.7%, pred 80.0%) | 0.739 | 0.819 |
| Above 0.95 | Above price cap | 64/65 (98.5%, pred 95.7%) | 97/104 (93.3%, pred 95.9%) | 0.976 | 0.976 |
| No ask | No recorded price | 0 | 7/9 (77.8%) | n/a | n/a |

Excluded from pregame comparisons:
- post_tip: taken 74, skipped 552

## 2. Hit Rate & Calibration (Slate 2026-12-29) — pregame ask 0.85–0.95

- **Taken:** 530/587 (90.3%, pred 90.5%) | Brier: 0.08184
- **Skipped:** 137/158 (86.7%, pred 84.3%) | Brier: 0.05831
- **Overall ECE:** 0.0457

### By Probability Band

| Band | Taken | Skipped |
|---|---|---|
| 0.80-0.85 | 0 | 14/15 (93.3%, pred 82.0%) |
| 0.85-0.90 | 37/43 (86.1%, pred 87.6%) | 12/13 (92.3%, pred 87.1%) |
| 0.90-0.95 | 43/45 (95.6%, pred 92.0%) | 6/6 (100.0%, pred 91.2%) |
| 0.95+ | 9/10 (90.0%, pred 96.3%) | 3/3 (100.0%, pred 96.3%) |
| <0.80 | 0 | 9/9 (100.0%, pred 75.2%) |
| unscored | 441/489 (90.2%) | 93/112 (83.0%) |

### By Probability Source (0.85–0.95)

| Source | Taken | Skipped |
|---|---|---|
| market | 64/78 (82.0%) | 0 |
| model | 87/96 (90.6%, pred 90.4%) | 44/46 (95.7%, pred 84.3%) |
| none | 377/411 (91.7%) | 93/112 (83.0%) |
| unknown | 2/2 (100.0%, pred 94.6%) | 0 |

### Post-game Conditions (0.85–0.95)

Box-score coverage: {"with_box_score": 756}. These conditions describe what happened; they are not pregame features.

| Condition | Taken | Skipped |
|---|---|---|
| blowout | 162/183 (88.5%, pred 90.1%) | 33/43 (76.7%, pred 86.9%) |
| not_blowout | 368/404 (91.1%, pred 90.6%) | 104/115 (90.4%, pred 83.4%) |
| overtime | 5/8 (62.5%) | 1/1 (100.0%) |
| player_5plus_fouls | 14/16 (87.5%, pred 90.3%) | 12/18 (66.7%, pred 81.5%) |
| player_dnp | 0 | 1 (0 graded) |
| regulation | 525/579 (90.7%, pred 90.5%) | 136/157 (86.6%, pred 84.3%) |

### By Sport

| Sport | Taken | Skipped |
|---|---|---|
| NBA | 246/277 (88.8%, pred 90.5%) | 121/137 (88.3%, pred 84.0%) |
| NCAAB | 233/257 (90.7%) | 2/2 (100.0%, pred 89.0%) |
| NCAAF | 2/2 (100.0%) | 7/11 (63.6%) |
| NHL | 49/51 (96.1%) | 7/8 (87.5%) |

### By Market

| Market | Taken | Skipped |
|---|---|---|
| 1H_game_total | 3/3 (100.0%) | 0 |
| 1H_spread | 2/3 (66.7%) | 0 |
| 1P_spread | 4/4 (100.0%) | 0 |
| 1Q_game_total | 3/3 (100.0%) | 0 |
| 1Q_spread | 2/3 (66.7%) | 0 |
| game_total | 141/154 (91.6%) | 2/2 (100.0%) |
| moneyline | 11/12 (91.7%) | 0 |
| player_prop | 129/142 (90.8%, pred 90.5%) | 110/126 (87.3%, pred 84.0%) |
| spread | 160/179 (89.4%) | 10/13 (76.9%, pred 89.0%) |
| team_total | 75/84 (89.3%) | 15/17 (88.2%) |

## Ask-Band Comparison (All-Time)

Only verified pregame snapshots are included. Each ticker and side counts once. Legs from the same game are correlated; game counts are shown in the JSON report.

| Pregame ask | Group | Taken | Skipped | Taken mean ask | Skipped mean ask |
|---|---|---|---|---|---|
| 0.85–0.95 | Main comparison | 2579/2855 (90.3%, pred 88.4%) | 908/988 (91.9%, pred 85.4%) | 0.903 | 0.899 |
| Below 0.85 | Outside current band | 499/668 (74.7%, pred 79.0%) | 316/392 (80.6%, pred 78.4%) | 0.778 | 0.819 |
| Above 0.95 | Above price cap | 317/322 (98.5%, pred 95.2%) | 508/530 (95.9%, pred 94.2%) | 0.975 | 0.978 |
| No ask | No recorded price | 235/282 (83.3%, pred 73.2%) | 74/97 (76.3%) | n/a | n/a |

Excluded from pregame comparisons:
- post_tip: taken 866, skipped 3167
- unknown_time: taken 649, skipped 0
- unknown_tip: taken 542, skipped 0

## 2. Hit Rate & Calibration (All-Time) — pregame ask 0.85–0.95

- **Taken:** 2579/2855 (90.3%, pred 88.4%) | Brier: 0.08671
- **Skipped:** 908/988 (91.9%, pred 85.4%) | Brier: 0.07201
- **Overall ECE:** 0.04008

### By Probability Band

| Band | Taken | Skipped |
|---|---|---|
| 0.80-0.85 | 215/248 (86.7%, pred 82.7%) | 118/134 (88.1%, pred 82.8%) |
| 0.85-0.90 | 517/570 (90.7%, pred 87.6%) | 150/157 (95.5%, pred 87.6%) |
| 0.90-0.95 | 449/486 (92.4%, pred 92.1%) | 123/126 (97.6%, pred 92.1%) |
| 0.95+ | 74/80 (92.5%, pred 96.3%) | 27/29 (93.1%, pred 96.2%) |
| <0.80 | 38/46 (82.6%, pred 76.2%) | 103/114 (90.3%, pred 75.0%) |
| unscored | 1286/1425 (90.2%) | 387/428 (90.4%) |

### By Probability Source (0.85–0.95)

| Source | Taken | Skipped |
|---|---|---|
| market | 105/120 (87.5%) | 0 |
| model | 520/576 (90.3%, pred 88.1%) | 521/560 (93.0%, pred 85.4%) |
| none | 1181/1305 (90.5%) | 387/428 (90.4%) |
| unknown | 773/854 (90.5%, pred 88.6%) | 0 |

### Post-game Conditions (0.85–0.95)

Box-score coverage: {"with_box_score": 3889}. These conditions describe what happened; they are not pregame features.

| Condition | Taken | Skipped |
|---|---|---|
| blowout | 623/704 (88.5%, pred 88.3%) | 119/147 (81.0%, pred 84.7%) |
| not_blowout | 1956/2151 (90.9%, pred 88.4%) | 789/841 (93.8%, pred 85.5%) |
| overtime | 48/53 (90.6%, pred 91.0%) | 27/30 (90.0%, pred 86.6%) |
| player_5plus_fouls | 112/122 (91.8%, pred 88.8%) | 22/29 (75.9%, pred 82.6%) |
| player_dnp | 4 (0 graded) | 3 (0 graded) |
| regulation | 2409/2666 (90.4%, pred 88.3%) | 881/958 (92.0%, pred 85.3%) |

### By Sport

| Sport | Taken | Skipped |
|---|---|---|
| NBA | 1789/1976 (90.5%, pred 88.4%) | 504/539 (93.5%, pred 83.1%) |
| NCAAB | 339/372 (91.1%, pred 89.7%) | 272/292 (93.2%, pred 87.7%) |
| NCAAF | 9/12 (75.0%, pred 94.5%) | 29/37 (78.4%, pred 79.2%) |
| NFL | 177/209 (84.7%, pred 86.2%) | 73/84 (86.9%, pred 85.2%) |
| NHL | 265/286 (92.7%, pred 91.1%) | 30/36 (83.3%) |

### By Market

| Market | Taken | Skipped |
|---|---|---|
| 1H_game_total | 3/3 (100.0%) | 1 (0 graded) |
| 1H_moneyline | 0 | 1/1 (100.0%) |
| 1H_spread | 15/16 (93.8%, pred 88.6%) | 74/78 (94.9%, pred 86.6%) |
| 1P_spread | 4/4 (100.0%) | 0 |
| 1Q_game_total | 3/3 (100.0%) | 0 |
| 1Q_spread | 4/5 (80.0%, pred 89.3%) | 28/31 (90.3%, pred 85.4%) |
| 3P_other | 86 (0 graded) | 0 |
| game_total | 247/264 (93.6%, pred 88.5%) | 104/110 (94.5%, pred 90.4%) |
| moneyline | 14/17 (82.3%, pred 87.6%) | 4/4 (100.0%, pred 83.6%) |
| other | 185 (0 graded) | 0 |
| player_prop | 724/826 (87.6%, pred 87.4%) | 352/393 (89.6%, pred 83.5%) |
| player_prop_unprotected | 1095/1196 (91.6%, pred 89.2%) | 0 |
| spread | 303/339 (89.4%, pred 89.3%) | 230/246 (93.5%, pred 85.6%) |
| team_total | 167/182 (91.8%, pred 90.1%) | 115/125 (92.0%, pred 86.2%) |

## 3. Skipped Winners & Taken Misses (2026-12-29)

- **Skipped winners (25 shown):**
  - KXNBAREBPROT-26DEC29PHISAC-PHIJEMBIID21-4 (yes, NBA player_prop) pred=0.9704 ask=0.94 gate=passed_gate reason=None
  - KXNBAREBPROT-26DEC29ORLCHA-CHAMDIABATE14-4 (yes, NBA player_prop) pred=0.962 ask=0.95 gate=passed_gate reason=None
  - KXNBAPTSPROT-26DEC29SASMEM-SASVWEMBANYAMA1-20 (yes, NBA player_prop) pred=0.9563 ask=0.89 gate=passed_gate reason=None
  - KXNBA3PTPROT-26DEC29MILOKC-MILTHERRO11-1 (yes, NBA player_prop) pred=None ask=0.95 gate=passed_gate reason=None
  - KXNBAREBPROT-26DEC29ORLCHA-CHANREID0-4 (yes, NBA player_prop) pred=None ask=0.95 gate=passed_gate reason=None
  - KXNBAREBPROT-26DEC29ORLCHA-ORLJSUGGS4-2 (yes, NBA player_prop) pred=None ask=0.95 gate=passed_gate reason=None
  - KXNBATEAMTOTAL-26DEC29CHIATL-CHI133 (no, NBA team_total) pred=None ask=0.95 gate=dedupe reason=dedupe
  - KXNBATEAMTOTAL-26DEC29CHIATL-CHI97 (yes, NBA team_total) pred=None ask=0.95 gate=dedupe reason=max 1 team-total YES per game (26DEC29CHIATL)
  - KXNBATEAMTOTAL-26DEC29MILOKC-MIL89 (yes, NBA team_total) pred=None ask=0.95 gate=dedupe reason=same team team-total YES/NO conflict
  - KXNBATEAMTOTAL-26DEC29MILOKC-OKC102 (yes, NBA team_total) pred=None ask=0.95 gate=dedupe reason=same team team-total YES/NO conflict
- **Taken misses (25 shown):**
  - KXNBAPTSPROT-26DEC29MIADAL-DALSALDAMA34-20 (no, NBA player_prop) pred=0.9509 ask=0.94 ticket=D29_NBANHL_1000X
  - KXNCAAMBSPREAD-26DEC29COPPUMBC-COPP12 (no, NCAAB spread) pred=None ask=0.95 ticket=D29_RINSER_CBB_90FLOOR
  - KXNCAAMBSPREAD-26DEC29UICMURR-MURR30 (no, NCAAB spread) pred=None ask=0.94 ticket=D29_PM_1000X
  - KXNBATEAMTOTAL-26DEC29MIADAL-MIA100 (yes, NBA team_total) pred=None ask=0.93 ticket=D28_EVE_90A_250X
  - KXNCAAMBSPREAD-26DEC29HARVBRY-HARV16 (no, NCAAB spread) pred=None ask=0.93 ticket=D29_RINSER_CBB_90FLOOR
  - KXNCAAMBSPREAD-26DEC29MVSUBAY-BAY55 (no, NCAAB spread) pred=None ask=0.93 ticket=D29_PM_1000X
  - KXNCAAMBTOTAL-26DEC29PVTXAM-185 (no, NCAAB game_total) pred=None ask=0.93 ticket=D29_RETRY_500X
  - KXNBA1HSPREAD-26DEC29MIADAL-DAL15 (no, NBA 1H_spread) pred=None ask=0.92 ticket=D29_NBANHL_1000X
  - KXNBASTLPROT-26DEC29MIADAL-DALZRISACHER10-3 (no, NBA player_prop) pred=None ask=0.92 ticket=D29_NBANHL_1000X
  - KXNBATEAMTOTAL-26DEC29MIADAL-MIA102 (yes, NBA team_total) pred=None ask=0.92 ticket=D29_NBANHL_100X

## 4. Compute Lanes & Idle Status

| Lane | Status | Idle (min) | Tracked Runs | Total Cost ($) | Last Event (PT) |
|---|---|---:|---:|---:|---|
| agent37 | active | 0.0 | 20 | 0.02 | 2026-12-30T23:44:17-08:00 |
| claude | tracked | - | 171 | 901.46 | 2026-12-30T15:37:53-08:00 |
| claude_architect | idle | 431.0 | 2 | 0.00 | 2026-12-30T23:23:25-08:00 |
| daex | tracked | - | 9 | 0.00 | 2026-12-30T23:44:31-08:00 |
| failover_freebuff | tracked | - | 16 | 0.00 | 2026-12-30T19:00:36-08:00 |
| freebuff | active | 0.0 | 17 | 0.00 | 2026-12-30T23:23:25-08:00 |
| opencode | active | 0.0 | 2 | 0.00 | 2026-12-30T23:23:25-08:00 |
| runpod | checked | - | 2 | 0.00 | 2026-12-30T23:23:25-08:00 |

## 5. Agent Activity (2026-12-29)

- Total actions logged: **105** | By type: {"commit": 92, "routine_run": 13}
- Top agents: {"Grok Bot": 92, "failover_freebuff": 8, "freebuff": 5}

## Audit, Reviews & Attribution

- Ticket events: 923; fill events: 826; unique placed tickets: 609; unique fills: 591 (all time).
- Candidate events: 32,805; unique ticker/side legs: 18,732.
- Review verdicts on 2026-12-29: {}

| Agent | Attribution basis | Taken legs | Skipped legs | Graded hits | Settled ticket P&L ($) |
|---|---|---:|---:|---:|---:|
| Bet Placer | inferred | 725 | 0 | 639/719 | -145.82 |
| unattributed | unattributed | 0 | 393 | 335/382 | -3.21 |
| Bet Placer | explicit | 6 | 0 | 4/6 | 0.00 |

Full credited results: research/telemetry/credited_results.jsonl.

## 6. Open Fix Queue

- Open items: **13** / 16 total
  - **RT-20261230-04** [open] (Issues): DAEX lanes 1-3 accept queue files but finish in 2-3 minutes and then back off 1800s, and their outputs are not harvested back to a local path a later cycle can 
  - **N-20261230-01** [open] (Model Researcher): Clear main-line accuracy gap and implausible team projections.
  - **N-20261230-02** [open] (Model Researcher; Bet Placer): Logged leg probability and mandatory-gate probability disagree.
  - **N-20261230-03** [open] (Model Researcher; Slate Planner): Too few modeled markets qualify for larger ladder multipliers.
  - **N-20261230-04** [open] (Bet Placer; Slate Planner): Afternoon ladders were discarded when one leg failed the final fee check.
  - **N-20261230-05** [open] (Risk & Bankroll; Bet Placer): Nine tickets were placed despite BLOCK prebet audits, concentrating exposure.
  - **N-20261230-06** [open] (Data Guardian): Injury and feature feeds can appear healthy while empty or behind.
  - **N-20261230-07** [open] (Data Guardian; Issues): Process heartbeats hide stale work and idle research lanes.
  - **N-20261230-08** [open] (Bet Placer; Risk & Bankroll): Twelve preplacement gate tests fail.
  - **N-20261230-09** [open] (Analysis Manager (The Auditor)): Most analyses finished today had no manager review.
  - **N-20261230-10** [open] (Strategy Lab; Agent37): Sent-back research and shadow conclusions remain unresolved.
  - **N-20261230-11** [open] (Results & Grading; Bet Placer): Cash-out and probability reports need consistent final accounting.
  - **N-20261230-12** [open] (Results & Grading): The restored autopsy loader still covers only loss-oriented grading records.
