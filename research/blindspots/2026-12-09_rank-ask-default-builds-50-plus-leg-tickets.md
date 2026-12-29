# RANK_ASK=1 default makes build5 build 49-76 leg tickets for 10-50x targets

Written 1:26 AM PT, Dec 9 2026 (Blindspots pass 91).

## Claim
Commit 26eb79af6 (01:20 AM PT, Bet Placer Dec 9 wave) made RANK_ASK=1 the default in research/live_snipe/dec08_hp/build5.py, following MR-42 (a1af0fab3). Under the default SORT=gate path (line 173), the ladder is now sorted by highest ask first. Selection stops only when the product of 1/ask reaches POSTED or when len(sel) reaches NMAX, which defaults to 70 (line 26). Highest-ask-first makes the leg count as large as possible for a given multiple. That directly contradicts Blaine's Dec 8 7:19 PM order (10x-50x, about 12-20 legs; CHECKLIST.md line 12). It also rebuilds the 40+ leg regime that went 0 for 28.

## Evidence (re-derived on Dec 8 pools, read-only)
I used the same break rule as build5: the cumulative product of 1/ask reaching the target.

| pool | target | ask desc (new default) | ask asc within the >=.825 band (fewest legs) |
|---|---|---|---|
| fw_pool.json (106 legs) | 10x | 49 legs | 15 |
| | 20x | 57 | 20 |
| | 50x | 68 | 29 |
| fw_pool_m.json (105 legs) | 10x | 54 | 17 |
| | 20x | 65 | 24 |
| | 50x | 76 (NMAX 70 cap hit) | 34 |

No guard in guards.py, pp3.py, pp4.py or the CHECKLIST enforces a 20-leg maximum. NMAX is only an env default of 70.

MR-42's actual recommendation was narrower: stop using model_p - ask as the within-band ranking score. It did not say to stack the highest-ask legs. Ask AUC .535 within band is a ranking of which legs hit, not a reason to reach the target with the most legs possible.

## Money at stake
MR-42 measured a pooled fee-adjusted per-leg return of about -1.3% to -1.9%. Compounded, that gives 0.984^15 ≈ 0.79 per $1 at 15 legs and 0.984^55 ≈ 0.41 at 55 legs, before the RFQ payout haircut (pass 2026-12-08_rfq-payout-half-fair-long-parlays: long parlays are paid about half of fair). Moving from about 15 to about 55 legs roughly halves the EV of every ticket in the next wave. The whole wave is at risk once cash is redeposited (currently <redacted>, so nothing is exposed today).

## Confidence
High on the mechanism (code read plus simulation on real pools). Moderate on the exact leg counts for Dec 9, because the Dec 9 pool is not built yet.

## Reproduction
Load research/live_snipe/dec08_hp/fw_pool.json, sort the asks descending, and multiply 1/ask until the product reaches T. Do the same ascending within ask>=.825.

## Concrete test / fix (Bet Placer; Codex Manager for code)
1. Hard-assert NMAX<=20 (env-overridable only with a logged reason), and exit 5 if posted >= target needs more than 20 legs.
2. Keep RANK_ASK for the rung choice (highest-ask rung per group is the safe-side alt). For assembly, use a fewest-legs order: ascending ask within the >=.825 band, or a knapsack toward the target.
3. Before any Dec 9 RFQ, run build5 --dry at TARGET=10/20/50 and record n_legs. The pass condition is n_legs <= 20 at every target.
