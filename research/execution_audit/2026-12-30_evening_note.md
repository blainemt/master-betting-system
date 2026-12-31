# Execution audit note, Dec 30 2026 evening pass (7:58 PM PT)

Re-ran research/execution_audit/execution_audit.py --date 2026-12-30 (read-only). 4 new fills since the 2:54 PM PT pass (D30_PM_LADDER wave, research/live_snipe/fast_parlay_placer.py, $2.50 each, 100% of size filled, fees match 0.07*C*P*(1-P), no slippage vs chosen quote). 3 AM tickets settled (all lost).

| tag | time PT | legs | posted x | all-in x | fill/fair(a) | quote age s | requote |
|---|---|---|---|---|---|---|---|
| D30_PM_LADDER_100X | 15:37 | 17 | 6.95 | 5.23 | 0.752 | 58.4 | - |
| D30_PM_LADDER_250X | 15:38 | 14 | 4.55 | 3.79 | 0.832 | 75.9 | - |
| D30_PM_LADDER_R2_50X | 15:40 | 27 | 32.22 | 21.80 | 0.676 | 30.5 | 3 rounds, improved, stop max_rounds |
| D30_PM_LADDER_R2_1000X | 15:40 | 26 | 35.43 | 21.80 | 0.615 | 71.6 | 3 rounds, not improved, stop max_rounds |

Slate totals: 21 fills, median fill/fair(a) 0.832 (iid 95% CI 0.77-0.845), 6/21 at or above 0.85. Staked $52.47; settled 3, won 0, P&L -$7.49. EV given up vs posted: $10.54.

## Findings (blunt)
1. R2_50X and R2_1000X are near-duplicates: 22 shared legs (27 vs 26 legs), different orders/RFQs, and both filled at exactly 0.043 x 54.46 contracts = 21.80x all-in. The "1000X" rung bought nothing over the "50X" rung; it doubled exposure to the same 22 legs. Not a duplicate fill row (distinct order_ids, balance dropped by both stakes).
2. All-in 21.8-23.4x appeared on 4 of today's big-rung fills (GB214_LIVE_1000X, TRUEMAX_1000X, R2_50X, R2_1000X) posting 31-49x. Not a global cap (Dec 21-26 fills reached 85-2,336x all-in), but on this slate's leg pool makers would not pay more than ~23x no matter how many legs were added.
3. Rung labels still disconnected from tickets: 250X rung posted 4.55x on 14 legs; 100X rung posted 6.95x.
4. Loss analysis, D30_AM_50X/100X/250X (all lost, 8 hit / 2 miss / 7 unfinalized each). All three died on the SAME two legs:
   - KXNCAAFTEAMTOTAL-26DEC30LOUAUB-AUB46 / AUB49 NO (model_p 0.955 / 0.971): Auburn scored at least 51 (Kalshi expiration value). Alt team-total NO tail leg broke on a blowout.
   - KXNCAAMBSPREAD-26DEC30GBOAK-OAK15 NO (model_p 0.934): Kalshi result yes (expiration value 15).
   Why it cost 3 tickets instead of 1: the three rungs shared their legs, so one wave = one bet. Rule that would have limited it: H33 shared-leg wave cap (prereg 2026-12-27) - no leg in more than N tickets of a wave. Proposed fix to test OOS: (a) enforce the H33 cap at build time; (b) for alt team-total NO and big-spread NO legs, require the devigged book alt-line price (odds_hist, read-only) to agree with model_p within 3 pp before inclusion; log both. Score on the next 3 slates' leg grades vs legs that failed the check.

## Recommendations (fill-everything rule respected)
- Bet Placer: before posting a higher rung, if its leg set overlaps the previous rung by >=80% and the best quote's all-in is within 10% of that rung's, swap in different legs or post the shorter ticket and take its best quote. Always fill.
- Bet Placer / Strategy Lab: apply the H33 shared-leg cap across rungs of a wave.
- Model Researcher: AUB46/49 NO at 0.955-0.971 and OAK15 NO at 0.934 missed on one day; add these to the NCAAF team-total / NCAAB big-spread tail calibration check.
