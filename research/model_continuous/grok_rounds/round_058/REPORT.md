# Round 058 report (paper only)
Prereg 71b0ffa34, committed after the read-only inventory and before any round 058 build or scoring. NHL, NBA and NFL player-prop families were not re-sliced. No messages, no live quote, preview or order, no capture or process started or restarted. Nothing on Dec 15 or later was scored, and no frozen rule was scored.

VERDICT_SUMMARY: Nothing is SUPPORTED.
- Exposed team-total history exists: NCAAB team totals, Dec 1–13, with last pre-tip asks and results. So one test was run, and no frozen-rule proposal was needed.
- NCAAB team-total NO parlays (.80–.97, one per team, ≤ 2 per game) build only on 3 dates (Dec 1, 5, 12). After markup (FIT): 10x 0.87 [0.04, 1.44], 20x 0.46 [0.00, 0.93], 50x 0.21 on 1 date. 100x–1000x never build. Pass 158 at 10x leaves 0.04. INCONCLUSIVE at 10x (CI includes 1, 3 dates), not an edge; 20x and 50x below 1.
- The legs themselves are slightly better than the ask (+1.06 pp, 148 legs), but the parlay result rests on Dec 1 and collapses on Dec 12.

## 1. Inventory
See INVENTORY.md.
- Exposed (before Dec 15): NCAAB team totals Dec 1–13 (settled_last_pretip.parquet); quant_eq_r2 Dec 11–14 snapshots, joined Dec 12–13.
- Forward (Dec 15 onward, not scored): quant_eq_r2 data Dec 15–16 and ongoing; joined Dec 15.

## 2. T1 — NCAAB team-total NO parlays
Pool: 148 legs, 77 games, 11 dates after filters (NO ask .80–.97, one rung per team closest to .90). Legs: NO hit 91.22% vs ask 90.16% (+1.06 pp). By date: Dec 1 0.950 vs 0.898, Dec 5 0.964 vs 0.906, Dec 12 0.889 vs 0.906.
Only Dec 1 (20 games), Dec 5 (14) and Dec 12 (18) have enough legs to build 10x. The other 8 dates have 1–10 games.

| markup | band | build | dates | median legs | hit rate | mean 1/pay | R before markup | R_adj [CI] | top date | without top 2 (pass 158) | seeds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| FIT | 10x | 27% | 3 | 24 | 0.103 | 0.118 | 1.23 | 0.87 [0.04, 1.44] | Dec 1 55% | 0.04 | 0.82–0.94 |
| FIT | 20x | 18% | 2 | 31 | 0.028 | 0.059 | 0.68 | 0.46 [0.00, 0.93] | Dec 1 100% | — | 0.38–0.85 |
| FIT | 50x | 9% | 1 | 38 | 0.005 | 0.024 | 0.32 | 0.21 | Dec 1 100% | — | 0.00–0.21 |
| FIT | 100x–1000x | 0% | 0 | — | — | — | — | no builds | — | — | — |
| ADV | 10x | 27% | 3 | 26 | 0.065 | 0.118 | 0.90 | 0.55 [0.04, 1.05] | Dec 1 64% | 0.04 | 0.53–0.73 |
| ADV | 20x | 18% | 2 | 33 | 0.020 | 0.059 | 0.58 | 0.34 [0.00, 0.68] | Dec 1 100% | — | 0.25–0.59 |
| ADV | 50x | 9% | 1 | 40 | 0.000 | 0.024 | 0.00 | 0.00 | — | — | 0.00 |
| NONE | 10x | 27% | 3 | 21 | 0.150 | 0.118 | 1.27 | 1.27 [0.17, 1.87] | Dec 1 49% | 0.17 | 1.27–1.48 |
| NONE | 20x | 27% | 3 | 28 | 0.027 | 0.060 | 0.44 | 0.44 [0.00, 1.36] | Dec 1 100% | 0.00 | 0.44–0.83 |
| NONE | 50x | 9% | 1 | 35 | 0.020 | 0.024 | 0.85 | 0.85 | Dec 1 100% | — | 0.00–1.48 |
| NONE | 100x–1000x | 0% | 0 | — | — | — | — | no builds | — | — | — |

Per date at 10x FIT, hit rate vs mean 1/pay: Dec 1 0.17 / 0.12, Dec 5 0.14 / 0.12, Dec 12 0.01 / 0.12. Halves: 1.29 / 0.04.
Battery: after markup every CI includes values below 1 and the point estimates are below 1. Without markup 10x is 1.27 but the interval is [0.17, 1.87], and pass 158 drops it to 0.17. Only 3 dates build, so date bootstraps and halves are very thin. Seeds agree within about 0.12 at 10x.

Who missed (FIT, losing tickets):
- 10x: Dec 5 CIN over 91.5 NO .92 (173), Dec 12 OSU over 84.5 NO .84 (147), Dec 12 ND over 85.5 NO .90 (134), Dec 12 USU over 117.5 NO .96 (131), Dec 12 SMU over 84.5 NO .91 (125).
- 20x: Dec 12 OSU over 84.5 NO .84 (183), Dec 12 SMU over 84.5 NO .91 (176), Dec 12 ND over 85.5 NO .90 (176).
- 50x: Dec 1 WAKE over 79.5 NO .90 (194), Dec 1 HOF over 68.5 NO .91 (188).
No pregame signal separates these legs.

Secondary pool (quant_eq_r2 joined, Dec 12–13, descriptive only): 94 team-total NO legs .80–.97, one per team. NO hit vs ask: NBA Dec 12 0.846 vs 0.902 (13 legs), NBA Dec 13 0.917 vs 0.905 (12), NFL Dec 13 0.875 vs 0.909 (24), NHL Dec 12 1.000 vs 0.896 (12), NHL Dec 13 1.000 vs 0.857 (7), NCAAB Dec 12 0.542 vs 0.919 (24). Two dates only, and the joined asks disagree with the NCAAB capture on overlapping contracts (see INVENTORY.md), so these are not scored as parlays.

Call: INCONCLUSIVE at 10x, below 1 at 20x–50x, not buildable at 100x+. Not SUPPORTED.

## 3. Frozen-rule proposal
Not needed: exposed history with results existed, so the test was run.

## Ledger changes
- New L33: team-total alt NO parlays (NCAAB), INCONCLUSIVE at 10x, below 1 at 20x–50x, not buildable at 100x+.
- NHL parking note unchanged.

## Next
Round instruction: do not start another round after this one. Untested and not a re-slice: NBA/NFL/NHL team-total NO parlays, which have only Dec 12–13 exposed in joined files and an ask-quality caveat; and forward scoring of team totals once enough Dec 15+ slates settle, which needs an operator decision on scoring forward data.
