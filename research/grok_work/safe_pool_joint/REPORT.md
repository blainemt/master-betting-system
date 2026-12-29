# Safe-pool 8-leg stacks: joint calibration (Grok Bot, 2026-11-11 ~02:00 PT, descriptive)
Pool: panel legs with model side ≥70% and model−market gap <0.10. 4,000 random 8-leg tickets/date (≤1 leg/player, ≤2/game). Nov 5 infeasible (2 games).
| date | pool | predicted (model product) | predicted (market product) | realized all-hit |
|---|---|---|---|---|
| Nov 6 | 1,035 | 24.9% | 23.7% | 28.5% |
| Nov 7 | 814 | 25.3% | 23.4% | 36.6% |
| Nov 10 | 780 | 27.0% | 24.7% | 36.9% |
Realized beats both predictions on 3/3 dates. This follows from the leg-level result (agreement legs hit 86.9% vs 84.4% model / 83.7% no-vig market;
0.869^8 ≈ 32.5% vs 0.844^8 ≈ 25.7%), so independence is not the problem for these stacks. Caveats: tickets overlap heavily within a date (effective
sample ~ the 3 dates / 22 games), retro, and Kalshi combo fills sit above the no-vig mid (RFQ/maker discount), which may eat the gap.
Hypothesis (favorite–longshot style): high-probability agreement legs are slightly under-priced. Next: Nov 11 prospective, priced at the ASK (not mid)
and, where available, at the RFQ combo fill; success = realized leg hit > mean ask with game-cluster CI > 0.

## Priced at the ASK (ask.py, ~02:07 PT) — hypothesis REJECTED retro
Agreement legs (n 2,906 / 24 g): hit 86.9% vs mean ask 87.8% → edge −0.93 pts (CI −2.46..+0.45); by date −3.0/−2.4/+0.2/+0.6.
Pure market favorites: mid ≥0.80 hit 91.1% vs ask 92.1% (−1.0, CI −2.2..+0.1); mid ≥0.90 96.7% vs 96.8%.
The "under-pricing" vs no-vig mid is exactly the spread: at the price you actually pay, these legs are fair to slightly −EV, and stacks compound it
(0.869^8 ≈ 32.5% vs 0.878^8 ≈ 35.3% priced). No fav–longshot edge. Safe-pool stacks are a reasonable way to maximize hit chance at a target
payout, not a source of +EV. Nov 11 prospective check stays registered but is now expected null.
