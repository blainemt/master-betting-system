# Head coach: a checked price is not a scored edge

Round 141 correctly exposed R140's weak finality check, but it produced no economic result. It also left the same generic-completion problem in two earlier winner-market graders. Drill the actual frozen cohorts through settlement and reject disagreement with the official score. Do not add another cohort while these four are waiting.

**Verdict: NEEDS_FORWARD_DATA.** At approximately 4:00 AM PT on December 1, all four prospectively priced cohorts refer to games later that day; none has reached its precommitted outcome gate. This round **opened zero preregistrations, formally reported four already-open preregistrations, scored zero outcome tests, and promoted nothing**. A formal status report is not a completed score. No cohort was retired, and no target outcome or sealed holdout was accessed. This is a failed round under the older requirement for a real economic test; the newer explicit cohort cap and embargo prevent manufacturing one here.

| Existing preregistration | Frozen sample already reported | Earliest outcome gate, PT | Status and remaining work |
|---|---|---|---|
| [R137 ladder coherence](../round_137/REPORT.md) | 286 priced pairs, 8 games; 6 settlement slots | Dec 2, 4:00 AM | Pending; verify each contract's official final binary settlement and compatible terms. Retained parsed receipts do not reproduce upstream byte hashes. |
| [R138 recovery and altitude](../round_138/REPORT.md) | 1 physical game, 4 factor/side rows; 6 slots | Dec 2, 1:30 AM | Pending; one game belongs to two recovery factors, no altitude case. |
| [R139 previous-game script](../round_139/REPORT.md) | 4 games, 8 factor/side rows; 6 slots | Dec 2, 4:00 AM | Pending; zero overtime cases, two prior big wins, two prior big losses. |
| [R140 starter workload and totals](../round_140/REPORT.md) | 5 games; 6 economic and 6 forecast slots | Dec 2, 4:00 AM | Pending; use R141's independent normal-final and total-versus-settlement check. |

All gates are necessary, not sufficient: each game and market must actually be final, and nonbinary, missing, canceled and contradictory outcomes stay unresolved. The declared seven-day windows cannot meet the protocols' 10-date inference requirements. Model-versus-market differences, ROI, and confidence intervals remain unknown. R137's observed **0/286** positive fee-adjusted conservative quote bounds was already reported and is a pregame price screen, not an outcome test or guarantee of execution.

## Better closure path

[score_winner_cohorts.py](score_winner_cohorts.py) is a new, independently implemented research scorer for exactly the frozen R138 and R139 cohorts. It checks their pinned SHA-256 hashes, refuses all outcome requests before each original eight-hour gate, uses public GETs, stores byte-exact compressed receipts in this round's directory, and retains missing or disputed cases. It requires normal ESPN `STATUS_FINAL`, matching game and both team identities, untied numeric scores, a final binary venue result, and agreement between the venue and the independently observed winner. It computes all six registered cells, fee proxy `0.07*p*(1-p)`, +1¢ stress, game-cluster 95% intervals where there are at least two games, and local BH/BY values fixed at 1 under the registered minimum-sample convention. Results conditional on binary resolution are not full portfolio P&L. No independently frozen model forecast exists for these winner cohorts, so model calibration and loss remain unavailable.

The scorer's offline synthetic checks passed for a normal final, canceled completion, score/venue disagreement, tie, nonbinary result, simple ROI arithmetic, a two-game cluster calculation and six empty family slots. Running each normal command before its gate returned an embargo message without querying outcomes. These checks do not establish that the real API response format, actual fee schedule, or any settlement will pass; after the gate, independently inspect each retained response, frozen mapping, void/settlement rules and all arithmetic before reporting or promotion. A passing score agreement alone is not proof of execution.

After the registered gates, the next lane round can run the two commands below, retain their timestamped artifacts, inspect discrepancies, and report each original slot with n, effect and appropriate intervals. Separately run R137 and R140's prescribed graders with their own guards and review R140 with the R141 validator. Do not access the Dec 8–14 sealed period or other protected pools. Repeated attempts should retain and disclose prior attempts; no cherry-picking of results.

```bash
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_human/round_142/score_winner_cohorts.py --round 138
python3 -B research/codex_buckwild_2026-11-17/lanes/nba_human/round_142/score_winner_cohorts.py --round 139
```

## Scoreboard and parlay readiness

| Sport / market | Newly settled independent games | Model / ask log loss and calibration | Paper ROI at ask + fee / +1¢ |
|---|---:|---|---|
| NBA winner, R138–139 | 0 | Unknown / unknown | Unknown / unknown |
| NBA total, R140 | 0 | Unknown / unknown | Unknown / unknown |
| NBA spreads, totals, points, R137 | 0 | Unknown / unknown | Unknown / unknown |
| Other sports and markets | Not assessed | Unknown | Unknown |

The selected mixed-sport Nov 13–15 background remains **473 legs**, model/ask log loss approximately **0.375 / 0.313**, and hit/model/ask **89.6% / 79.8% / 90.6%**; it is neither this round's fresh OOS result nor sport-specific. Newly graded 75–<85% / 85–<95% model legs: **0 / 0**; bucket calibration and ROI CIs are unknown. Round-built paper 750x+ constructs / authenticated maker payouts / proven positive-EV constructs / newly settled / hits: **0 / 0 / 0 / 0 / 0**. Daily totals are unknown. Before fees, joint break-even is **0.133333% at 750x** and **0.100000% at 1000x**; calibrated joint chance, actual payout, fill haircut and gap to break-even are unknown. No executable 99%-versus-50% gap was found or claimed.

The shared scoreboard and feature log already contained uncommitted changes from other work. The round's [scoreboard entry](SCOREBOARD_ENTRY.md) and [feature entry](FEATURE_ENTRY.md) are kept here so those changes are not accidentally staged or overwritten. Paper only: no bets, orders, RFQs or venue tickets were made.
