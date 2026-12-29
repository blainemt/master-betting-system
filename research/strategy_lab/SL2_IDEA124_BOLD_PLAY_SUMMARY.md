# Exp 91 — IDEA-124 bold-play simulation (2026-12-01 ~18:30 PT)

Simulation only, paper, no builder change, no new prereg. **This creates no edge.** If a real edge appeared, the answer would be Kelly (Kelly is $0 on EV<1). Nov 28-29 were not used to pick a shape.

## Bankroll
Verified from `research/risk/RISK_REPORT.md` live re-pull 6:05:57 PM PT Dec 1: cash **<redacted>** (below the $3 floor), true bankroll cash+mark **$6.9663** (primary start). The $6.34 in the idea writeup is stale cash, not the current figure.

## Translation
p = (1/M)·h^n. Pool h = 0.9841 [0.9792, 0.9890] from Exp 87 (Nov 6-27, 21 days, 311 games). CHALK (ask 0.93): 6 / 32 / 54 / 63 / 76 / 86 legs for 1.5x / 10x / 50x / 100x / 250x / 500x. 200,000 paths, seed 124, 3,650-slate horizon.

## Result (primary start, pool CI, CHALK)
| shape | n | EV/ticket | P(reach $100) lo / hat / hi | P($1,000) hat | median slates to floor |
|---|---:|---:|---|---:|---:|
| (a) 3×1.5x | 6 | −0.092 | 0 / 0 / 0 (0/200k) | 0 | 8 |
| (b) 1×10x | 32 | −0.401 | 0 / 0.00002 / 0.00015 | 0 | 3 |
| (c) 1×50x | 54 | −0.579 | 0.00135 / 0.00292 / 0.00599 | 0 | 3 |
| (c) 1×100x | 63 | −0.635 | 0.00778 / **0.01077** / 0.01466 | 0 | 3 |
| (d) 1×250x | 76 | −0.704 | 0.00229 / 0.00335 / 0.00513 | 0 | 3 |
| (d) 1×500x | 86 | −0.748 | 0.00092 / 0.00140 / 0.00224 | 0.00006 | 3 |

100x is the peak vs the current 3×1.5x pattern on the *pool* CI (>=2x; 3×1.5x never reached $100). **But the ranking flips at the PTS/REB CI uppers** (h slightly > 1; 3×1.5x P100 0.24 / 0.17 vs 100x 0.037 / 0.034). Verdict: **inconclusive** for a standing-order change. Fair-game (h=1) check: 3×1.5x and 100x are both ~2.9% to $100. Cash now cannot bet (P=0). Scout shrink is low confidence and was not used to pick.

## Ledger (Exp 88 add)
H50/H100/H250b are a separate `high_payout` group. T1a/T2a/T3a sums are unchanged and not mixed. Neither group is scoreable yet.
