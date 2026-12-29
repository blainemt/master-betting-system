# Dabble 16-leg builder overhaul (v2.1) — Dec 26, 2026

Research only. No Dabble bet placed. Every slip stays exactly 16 legs. Sports: NBA + NHL only on Dabble (NFL props off under CoS-028); soccer/tennis/UFC and any non-core sport are rejected by the gates.

## Root causes of the post-November slide

1. **Leg probability collapsed.** Nov 10-27 final slips: unique-leg hit rate 82.0%, avg market probability ~0.79, avg 12.94/16. Nov 28-Dec 11: 63.6% / ~0.63 / 10.16. Dec 16-25: 69.1% / 0.556 / 11.17. At 55-65% per leg a 16-leg slip expects ~9-11 hits.
2. **The high-probability rare-event Less pool left the slips.** NBA double-double Less (83% on slips), NHL goals Less (97%, excluded Nov 25), NFL sacks Less (97%, NFL props off), NHL assists Less (80%, 0.5 line not offered in app from Dec 3). Zero rare-event Less legs and zero legs with market >= 80% on final slips from Nov 27 on.
3. **Payout-first ranking.** Dec 10 ranked p x payout; Dec 16/25/26 preferred 0.8x-1.0x legs. Recorded 0.8x legs hit 66.7%; 0.5x/0.6x hit 83-85%.
4. **v2.0 (5:50 PM) still failed on the Dec 26 3:05 PM snapshot (avg market 0.635).** Three specific bugs found:
   - The 7 pp disagreement cap dropped legs where the model was ABOVE a high market: 7 NBA double-double Less legs at 77-88% market were dropped (e.g. Nic Claxton market 86.8%, model 96.0%). The autopsy rule was disagreement only when market < 75%.
   - p_est = min(cal_blend_v1, ...) let the non-live calibrator pull legs below both model and market (Ausar Thompson DD Less: market 81.7%, model 77.1%, p_est 66.7%), so probability-first ranking passed over them.
   - The payout repair climbed to 25x by swapping 0.5x-0.6x legs for 0.7x-0.9x legs regardless of probability. Probability-first payout on that snapshot was 1.02x; after repair avg market was 0.635.
   - Structural: side cap <= 10 and <= 2 NBA Less per game block the all-Less DD slips that went 14/16-16/16 (Nov 18 was 16 DD Less; Nov 20/21/23 had 3 DD Less in one game).

## Changes in build_dabble16_v2.py (v2.1)

- Ranking probability is the market anchor (sharp-consensus devig from The Odds API when matched, else Dabble no-vig). cal_blend_v1 no longer lowers it.
- Disagreement cap 7 pp applies only when market_fair_p < 0.75. New: drop when model is > 10 pp BELOW the market. New: drop when sharp consensus and Dabble no-vig differ by > 8 pp.
- Probability floor 0.70; when fewer than 16 players clear it, fill from >= 65% first, and only then from lower legs, always flagged BELOW_PROB_FLOOR.
- Payout repair target 20x (autopsy rule 3). It may only swap out a <= 0.65x shield, and the replacement must clear 0.70 or be at least as likely as the leg it replaces. If 20x cannot be reached, the higher-probability legs stay and PAYOUT_BELOW_FLOOR is flagged.
- Side cap <= 10 lifted only when every leg on the majority side is >= 75% market. NBA DD/TD Less counted separately from the <= 2 NBA Less per game rule, capped at 3 per game. New exposure cap: <= 4 legs per game.
- Anchor = market >= 80% only (v2.0 also counted any 0.5x-0.6x leg).
- Core-sport gate: non-core sports rejected.
- Diagnostic block in JSON and MD: expected legs hit, avg/min leg probability, P(16/16), P(15/16), P(14/16), P(>=15), P(>=14), P(>=13), payout multiple (estimate and shield high bracket), multipliers, supply counts.
- Leak-market gates, injury/minutes/participation gates, app_not_offered exclusions, NHL goals Less exclusion, 1 leg per player, 1 leg per team per stat unchanged.

## Dry run: Dec 26 3:05 PM snapshot, as-of 3:10 PM PT (held, not placed)

| Selector | Legs | Avg leg market prob | Legs >= 80% | DD/TD Less | Expected hits | P(>=15) | P(>=14) | All-16 est |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| v2.0 | 16 | 0.635 | 3 | 3 | 10.16 | 0.47% | ~1.9% | 27.3x |
| v2.1 | 16 | 0.718 | 6 | 6 | 11.49 | 3.28% | 12.14% | 0.61x (shield high bracket 23.3x) |

Partial grade of finished games as of ~6:50 PM PT: v2.0 6 wins / 6 losses (4 pending); v2.1 10 wins / 4 losses (2 pending).

Payout caveat: the v2.1 slip is shield-heavy. The multiplicative estimate (0.61x) treats shields as fully multiplicative; the estimator high bracket, which floors shields at 0.7x, is 23.3x. The real app betslip multiplier controls. The board had no >= 70% legs at 0.8x or better, so 20x on the multiplicative estimate was unreachable without adding ~58% legs.

Late board (5:28 PM, 4 unstarted games): no valid 16 under the constraints (best partial 13), same as v2.0 (best partial 12). No-slip reason recorded.

## Backtest on saved historical boards (NBA + NHL candidates; DD model_p missing in saved boards, stood in by market no-vig)

| Slate | Actual slip | Actual avg mkt | v2.0 | v2.0 avg mkt | v2.1 | v2.1 avg mkt | v2.1 DD legs |
|---|---|---:|---|---:|---|---:|---:|
| 2026-11-18 | 14/16 | 0.877 | no valid 16 | - | 14/16 | 0.881 | 16 |
| 2026-11-19 | 15/16 | 0.832 | 6/16 | 0.642 | 11/16 | 0.701 | 5 |
| 2026-11-22 | 16/16 | 0.883 | no valid 16 | - | no valid 16 | - | - |
| 2026-12-02 | 12/16 | 0.681 | no valid 16 | - | 15/16 | 0.883 | 16 |
| 2026-12-03 | 8/16 | 0.655 | 9/16 | 0.641 | 13/16 | 0.729 | 7 |
| 2026-12-04 | 6/16 | 0.618 | no valid 16 | - | 10/16 | 0.691 | 5 |
| 2026-12-07 | 13/16; 10/16 | 0.619 | no valid 16 | - | no valid 16 | - | - |
| 2026-12-08 | 12/16; 12/16 | 0.643 | no valid 16 | - | 8/16 | 0.675 | 4 |
| 2026-12-10 | 12/16 | 0.657 | no valid 16 | - | 16/16 | 0.872 | 16 |
| 2026-12-11 | 7/16 | 0.574 | no valid 16 | - | no valid 16 | - | - |
| 2026-12-16 | 10/16 | 0.568 | no valid 16 | - | 15/16 | 0.878 | 16 |

Summary: v2.1 built a valid 16 on 8 of 11 boards, averaging **12.75/16** with avg leg market probability **0.789**. v2.0 built a valid 16 on only 2 of 11 boards (side cap 10 blocked all-Less DD slips), averaging 7.5/16 at avg market 0.642. Actual saved slips on these slates averaged 11.31/16.

v2.1 all-DD slips (Nov 18 14/16, Dec 2 15/16, Dec 10 16/16, Dec 16 15/16) carry a multiplicative payout estimate of 0.11x and a shield high bracket of 23.3x. Whether an all-shield 16 pays more than the stake must be read off the Dabble betslip before any entry.

Limits: saved boards have no sharp-book snapshot, so the backtest anchors on Dabble no-vig. Backtest ignores the live injury/participation filters beyond the injury field stored on each candidate. Independence assumed in the probability diagnostics.

Files: `backtest_gb151/grade_lib.py` (ESPN box grader, 942/942 agreement with grade ledgers), `backtest_gb151/backtest.py`.
