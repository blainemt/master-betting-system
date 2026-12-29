# Wave I paper payout math

Equal per-leg break-even assumes independent legs. Gross returns include stake. The displayed complete slip schedule overrides historical tables.

| Dabble mode | Picks | Equal-leg break-even |
|---|---:|---:|
| all_in | 2 | 57.7350% |
| all_in | 3 | 55.0321% |
| all_in | 4 | 56.2341% |
| all_in | 5 | 54.9280% |
| all_in | 6 | 54.0742% |
| all_in | 7 | 53.4724% |
| all_in | 8 | 53.4550% |
| all_in | 9 | 53.5751% |
| all_in | 10 | 53.7159% |
| all_in | 11 | 53.3670% |
| all_in | 12 | 54.3658% |
| all_in | 13 | unknown |
| all_in | 14 | unknown |
| all_in | 15 | unknown |
| all_in | 16 | unknown |
| hedge | 2 | unknown |
| hedge | 3 | 57.4281% |
| hedge | 4 | 56.8902% |
| hedge | 5 | 55.8287% |
| hedge | 6 | 54.9239% |
| hedge | 7 | 55.3578% |
| hedge | 8 | 55.6631% |
| hedge | 9 | 56.1520% |
| hedge | 10 | 56.0581% |
| hedge | 11 | 56.5163% |
| hedge | 12 | 56.0698% |
| hedge | 13 | 52.7617% |
| hedge | 14 | 53.3838% |
| hedge | 15 | 53.1039% |
| hedge | 16 | 52.9160% |

Owner-supplied 16-pick Hedge ladder: **54.5722%** per leg. Cached 16-pick table is different; do not mix them.

A safer/boosted leg has no universal break-even: hold the other probabilities fixed and solve A+Bp=1 using the complete adjusted payout schedule. Swap break-even instead sets A+Bp equal to the old slip EV. More and Less use their respective win probability at the exact offered strike.

| Two-pick All-In variant | Final gross return | Variant p with standard break-even partner |
|---|---:|---:|
| 0.9x | 2.7x | 64.1500% |
| 0.7x | 2.1x | 82.4786% |
| 0.6x | 2.1x | 82.4786% |
| 1.1x | 3.3x | 52.4864% |
| 1.2x | 3.6x | 48.1125% |

These two-pick shield thresholds use saved observed payouts (0.7x and 0.6x both returned2.1x); simple division by the named multiplier is wrong. Hedge adjusted schedules are unknown. A probability over100% means unattainable, returned as None rather than clipped to100%.

DK example: a 50¢ ticket needs 45.4545% joint hit with a 20% profit boost, or 41.6667% with a total-return boost. At 8 equal independent legs: 90.6144% or 89.6342%. These are alternative conventions, not verified offer terms. Fees increase break-even.

PrizePicks Power references (minimum guarantees from research/library/PARLAY_MATH_DEEP.md):2=3x,3=6x,4=10x,5=20x,6=37.5x. Standard Flex minimum-guarantee references (hits descending) are 2:2/.5, 3:3/1, 4:6/1.5, 5:10/2/.4, 6:25/2/.4; omitted tiers zero. Goblin/Demon adjusted schedules remain unknown until supplied. No leaderboard return is treated as a guaranteed payout.

API: `parlay_lab.payout_math.gross_ev`, `symmetric_break_even`, `conditional_break_even`, `swap_break_even`, `qualify_leg`; `dabble_payouts.exact_leg_qualification` delegates to exact schedule math. Legacy Hedge approximations remain backward-compatible and are not the qualification API. Proposed paper display hook is I_SHARED_HOOK.diff.

| PrizePicks standard reference | Picks | Equal-leg break-even |
|---|---:|---:|
| power | 2 | 57.7350% |
| power | 3 | 55.0321% |
| power | 4 | 56.2341% |
| power | 5 | 54.9280% |
| power | 6 | 54.6590% |
| flex | 2 | 61.8034% |
| flex | 3 | 57.7350% |
| flex | 4 | 55.0321% |
| flex | 5 | 54.2525% |
| flex | 6 | 54.2060% |
