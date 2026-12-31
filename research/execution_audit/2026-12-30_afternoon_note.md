# Execution audit note, Dec 30 2026 afternoon pass (2:54 PM PT)

Re-ran research/execution_audit/execution_audit.py --date 2026-12-30 (read-only). 4 new fills since the 9:50 AM PT pass, all from research/live_snipe/fast_parlay_placer.py, all $2.50 stake, all 100% of quoted size filled, zero slippage vs the chosen quote, fees match the 0.07*C*P*(1-P) formula. All unsettled.

| tag | time PT | legs | posted x | all-in x | fill/fair(a) | quote age s |
|---|---|---|---|---|---|---|
| D30_GB214_LIVE_500X | 10:17 | 22 | 13.17 | 9.31 | 0.707 | 55.5 |
| D30_GB214_LIVE_1000X | 10:17 | 26 | 31.31 | 21.80 | 0.696 | 83.5 |
| D30_GB214_LIVE_RETRY_250X | 10:19 | 18 | 12.89 | 10.80 | 0.838 | 25.9 |
| D30_TRUEMAX_1000X | 10:42 | 31 | 48.76 | 23.43 | 0.480 | 36.9 |

Slate totals now: 17 fills, median fill/fair(a) 0.838 (iid 95% CI 0.803-0.855), 6/17 at or above the 0.85 target, $42.47 staked, $7.73 expected value given up vs posted (legs priced fair at ask).

## Findings (blunt)
1. TRUEMAX was the worst fill of the slate: adding 5 legs (26 -> 31) moved posted from 31.3x to 48.8x but the all-in payout only went 21.8x -> 23.4x. The maker kept ~52% of the posted price. Those extra legs bought almost no payout and added 5 more ways to lose.
2. Fill/fair falls with posted multiple on every fill we have graded (371 credible fills, Dec 2026): median 0.98 under 3x, 0.90-0.96 at 3-10x, 0.855 at 10-15x, 0.84 at 15-20x, 0.74-0.75 at 20-60x, 0.53 above 60x. Since Dec 26: 0.85 at 10-15x (n 9), 0.82 at 15-20x (n 6), 0.53 above 60x (n 100). Not a hard cap (we have filled up to 4,673x all-in), it is a steeply growing maker cut.
3. Rung labels still far from posted: the 500X/1000X tags posted 13-49x. Already labeled "below target" by the placer; the issue is leg supply at the 85% floor, not execution.
4. D30_MAX_1000X still shows a duplicate fill row (negative quote age, 200% of size); same issue flagged this morning, not fixed yet.

## Recommendations (all consistent with the fill-everything rule)
- Bet Placer: when a requote loop on a big rung stays under 0.85, compare all-in payout against the ticket with the last few legs dropped; if dropping legs loses less than ~10% of all-in payout (TRUEMAX: 31 legs for 23.4x vs 26 legs for 21.8x), post the shorter ticket and take its best quote. Always fill.
- Bet Placer: log all-in payout per requote attempt with leg count so the "payout per added leg" curve can be fit.
- Issues: dedupe the D30_MAX_1000X fill row (fill_attribution should not count the same fill_id under two orders).
- Prereg next (H35, to be written before outcomes): for posted >= 20x, the marginal all-in payout per added leg beyond the median leg count is < 1.05x per leg, scored on the next 3 slates' requote logs.
