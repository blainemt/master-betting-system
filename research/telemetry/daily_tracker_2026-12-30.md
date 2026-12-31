# Daily Telemetry Tracker - 2026-12-30

Generated: 2026-12-30T23:53:20-08:00 PT | Total indexed events: 797,644

## 1. Funnel (Candidates -> Passed Gate -> Placed -> Filled -> Hit)

Taken and skipped hit rates below use verified pregame legs in the inclusive 0.85–0.95 ask band.

| Scope | Candidates | Passed Gate | Placed Legs | Tickets Placed | Fills | Stake ($) | Taken Hit Rate | Skipped Hit Rate |
|---|---:|---:|---:|---:|---:|---:|---|---|
| Slate 2026-12-30 | 2220 | 1608 | 114 | 23 | 23 | $57.47 | 103/108 (95.4%) | 586/618 (94.8%) |
| All-Time | 18732 | 12955 | 8376 | 609 | 591 | $1416.68 | 2579/2855 (90.3%) | 908/988 (91.9%) |

## Ask-Band Comparison (Slate 2026-12-30)

Only verified pregame snapshots are included. Each ticker and side counts once. Legs from the same game are correlated; game counts are shown in the JSON report.

| Pregame ask | Group | Taken | Skipped | Taken mean ask | Skipped mean ask |
|---|---|---|---|---|---|
| 0.85–0.95 | Main comparison | 103/108 (95.4%, pred 91.7%) | 586/618 (94.8%, pred 86.3%) | 0.892 | 0.903 |
| Below 0.85 | Outside current band | 2/4 (50.0%) | 57/71 (80.3%, pred 77.8%) | 0.677 | 0.819 |
| Above 0.95 | Above price cap | 1/1 (100.0%) | 233/240 (97.1%, pred 94.5%) | 0.970 | 0.979 |
| No ask | No recorded price | 0 | 26/31 (83.9%) | n/a | n/a |

Excluded from pregame comparisons:
- post_tip: taken 0, skipped 1134

## 2. Hit Rate & Calibration (Slate 2026-12-30) — pregame ask 0.85–0.95

- **Taken:** 103/108 (95.4%, pred 91.7%) | Brier: 0.06961
- **Skipped:** 586/618 (94.8%, pred 86.3%) | Brier: 0.05973
- **Overall ECE:** 0.08236

### By Probability Band

| Band | Taken | Skipped |
|---|---|---|
| 0.80-0.85 | 0 | 78/88 (88.6%, pred 82.9%) |
| 0.85-0.90 | 15/16 (93.8%, pred 87.2%) | 108/112 (96.4%, pred 87.7%) |
| 0.90-0.95 | 30/31 (96.8%, pred 92.5%) | 103/105 (98.1%, pred 92.2%) |
| 0.95+ | 7/9 (77.8%, pred 96.8%) | 22/23 (95.7%, pred 96.2%) |
| <0.80 | 0 | 57/61 (93.4%, pred 74.7%) |
| unscored | 51/52 (98.1%) | 218/229 (95.2%) |

### By Probability Source (0.85–0.95)

| Source | Taken | Skipped |
|---|---|---|
| market | 41/42 (97.6%) | 0 |
| model | 52/56 (92.9%, pred 91.7%) | 368/389 (94.6%, pred 86.3%) |
| none | 10/10 (100.0%) | 218/229 (95.2%) |

### Post-game Conditions (0.85–0.95)

Box-score coverage: {"with_box_score": 733}. These conditions describe what happened; they are not pregame features.

| Condition | Taken | Skipped |
|---|---|---|
| blowout | 8/10 (80.0%, pred 95.3%) | 38/46 (82.6%, pred 85.2%) |
| not_blowout | 95/98 (96.9%, pred 91.0%) | 548/572 (95.8%, pred 86.4%) |
| overtime | 3/3 (100.0%) | 11/13 (84.6%, pred 86.5%) |
| player_5plus_fouls | 1/1 (100.0%, pred 85.9%) | 3/3 (100.0%, pred 89.5%) |
| player_dnp | 0 | 2 (0 graded) |
| regulation | 100/105 (95.2%, pred 91.7%) | 575/605 (95.0%, pred 86.3%) |

### By Sport

| Sport | Taken | Skipped |
|---|---|---|
| NBA | 57/58 (98.3%, pred 88.9%) | 286/293 (97.6%, pred 84.0%) |
| NCAAB | 27/28 (96.4%, pred 92.8%) | 270/290 (93.1%, pred 87.7%) |
| NCAAF | 7/10 (70.0%, pred 94.5%) | 16/20 (80.0%, pred 79.2%) |
| NHL | 12/12 (100.0%) | 14/15 (93.3%) |

### By Market

| Market | Taken | Skipped |
|---|---|---|
| 1H_moneyline | 0 | 1/1 (100.0%) |
| 1H_spread | 13/13 (100.0%, pred 88.6%) | 74/78 (94.9%, pred 86.6%) |
| 1Q_spread | 2/2 (100.0%, pred 89.3%) | 28/31 (90.3%, pred 85.4%) |
| game_total | 25/25 (100.0%, pred 92.8%) | 94/100 (94.0%, pred 90.4%) |
| moneyline | 0 | 4/4 (100.0%, pred 83.6%) |
| player_prop | 5/6 (83.3%, pred 89.1%) | 110/114 (96.5%, pred 84.0%) |
| spread | 25/27 (92.6%, pred 93.4%) | 193/205 (94.2%, pred 85.5%) |
| team_total | 33/35 (94.3%, pred 95.6%) | 82/85 (96.5%, pred 86.2%) |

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

## 3. Skipped Winners & Taken Misses (2026-12-30)

- **Skipped winners (25 shown):**
  - KXNBAREBPROT-26DEC30NOPDET-NOPDQUEEN22-2 (yes, NBA player_prop) pred=0.9874 ask=0.95 gate=passed_gate reason=None
  - KXNCAAMBSPREAD-26DEC30GBOAK-OAK20 (no, NCAAB spread) pred=0.9712 ask=0.95 gate=passed_gate reason=None
  - KXNCAAMBSPREAD-26DEC30RMUPFW-RMU16 (no, NCAAB spread) pred=0.9709 ask=0.94 gate=passed_gate reason=None
  - KXNCAAMBTOTAL-26DEC30NHCNEB-166 (no, NCAAB game_total) pred=0.9682 ask=0.93 gate=passed_gate reason=None
  - KXNCAAMBTOTAL-26DEC30OREOSU-187 (no, NCAAB game_total) pred=0.968 ask=0.94 gate=passed_gate reason=None
  - KXNCAAMBTOTAL-26DEC30BULMD-171 (no, NCAAB game_total) pred=0.9679 ask=0.91 gate=passed_gate reason=None
  - KXNBAREBPROT-26DEC30BOSCHI-BOSNQUETA88-4 (yes, NBA player_prop) pred=0.9673 ask=0.92 gate=passed_gate reason=None
  - KXNCAAMBTOTAL-26DEC30CALUNC-182 (no, NCAAB game_total) pred=0.9651 ask=0.94 gate=passed_gate reason=None
  - KXNCAAMBTOTAL-26DEC30OREOSU-186 (no, NCAAB game_total) pred=0.9634 ask=0.93 gate=passed_gate reason=None
  - KXNCAAMBTOTAL-26DEC30CALUNC-181 (no, NCAAB game_total) pred=0.9601 ask=0.93 gate=passed_gate reason=None
- **Taken misses (5 shown):**
  - KXNCAAFTEAMTOTAL-26DEC30LOUAUB-AUB49 (no, NCAAF team_total) pred=0.9708 ask=0.92 ticket=D30_AM_100X
  - KXNCAAFTEAMTOTAL-26DEC30LOUAUB-AUB46 (no, NCAAF team_total) pred=0.9545 ask=0.89 ticket=D30_AM_50X
  - KXNCAAMBSPREAD-26DEC30GBOAK-OAK15 (no, NCAAB spread) pred=0.9344 ask=0.88 ticket=D30_AM_100X
  - KXNBA3PTPROT-26DEC30NYKUTA-NYKLSHAMET44-1 (yes, NBA player_prop) pred=0.861 ask=0.87 ticket=D30_PM_LADDER_100X
  - KXNCAAFSPREAD-26DEC30MIAUTAH-UTAH11 (no, NCAAF spread) pred=0.85 ask=0.85 ticket=BOWL20_SPREAD80

## 4. Compute Lanes & Idle Status

| Lane | Status | Idle (min) | Tracked Runs | Total Cost ($) | Last Event (PT) |
|---|---|---:|---:|---:|---|
| agent37 | active | 0.0 | 20 | 0.02 | 2026-12-30T23:44:17-08:00 |
| claude | tracked | - | 171 | 901.46 | 2026-12-30T15:37:53-08:00 |
| claude_architect | idle | 430.9 | 2 | 0.00 | 2026-12-30T23:23:25-08:00 |
| daex | tracked | - | 9 | 0.00 | 2026-12-30T23:44:31-08:00 |
| failover_freebuff | tracked | - | 16 | 0.00 | 2026-12-30T19:00:36-08:00 |
| freebuff | active | 0.0 | 17 | 0.00 | 2026-12-30T23:23:25-08:00 |
| opencode | active | 0.0 | 2 | 0.00 | 2026-12-30T23:23:25-08:00 |
| runpod | checked | - | 2 | 0.00 | 2026-12-30T23:23:25-08:00 |

## 5. Agent Activity (2026-12-30)

- Total actions logged: **224** | By type: {"null": 1, "commit": 205, "fix_queue": 5, "routine_run": 13}
- Top agents: {"Grok Bot": 205, "failover_freebuff": 5, "freebuff": 5, "claude": 3, "Bet Placer": 1, "Bet Placer; Correlation Analyst": 1, "Bet Placer; Kalshi Market Scout": 1, "Issues": 1, "grok-bot-executor": 1, "pessimist": 1}

## Audit, Reviews & Attribution

- Ticket events: 923; fill events: 826; unique placed tickets: 609; unique fills: 591 (all time).
- Candidate events: 32,805; unique ticker/side legs: 18,732.
- Review verdicts on 2026-12-30: {"manager:PASS WITH FIXES": 1, "manager:FAIL": 3}

| Agent | Attribution basis | Taken legs | Skipped legs | Graded hits | Settled ticket P&L ($) |
|---|---|---:|---:|---:|---:|
| unattributed | unattributed | 0 | 972 | 902/960 | 0.00 |
| Bet Placer | inferred | 108 | 0 | 103/107 | -12.50 |
| Bet Placer | explicit | 6 | 0 | 3/6 | 0.00 |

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
