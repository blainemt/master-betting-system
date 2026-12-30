# Leg policy v2 went live on D29 with cal_p below ask on 243 of 247 leg slots: its own probabilities price the wave at about 36 cents per dollar

Pass 184, Dec 29 2026, 9:26 AM PT. Responsible: Bet Placer and Bugs (b76c9e5f-0263-4eee-abb5-fe63d2530c27) for the placer gate. Strategy Lab (author of leg_policy_v2) and Model Researcher for the edge-source design. Risk & Bankroll FYI.

## Claim
The 5 D29_OPEN rungs (fast_parlay_placer, 7:28-7:29 AM PT, $24.8451) ran with `--leg-policy v2` (prob_floor_note "v2 calibrated floor 0.90/0.85", cal_version leg_policy_v2). v2 writes a calibrated probability into model_p and cal_p. On these tickets that probability is below the side ask on 243 of 247 slots (2 of 176 unique legs above ask). Under the placer's own cal_p with independence, the wave's expected return is **$9.05 on $24.85 (0.36 per dollar)**. The ask-product basis says $18.64. Nothing in the placer or in `leg_policy_v2.build()` gates on prod(cal_p) x fill.

This is structural, not a bad morning. v2 anchors every leg on a midpoint: the twin mid for *PROT props, the own mid for team legs, a 40% book blend for moneylines. The in-house model enters at weight 0.14, capped at +/-1 pp. So cal_p is about ask minus half the spread on nearly every leg. On D29 unique legs, mean ask-cal was 1.33 pp and mean spread 2.43 pp (half of that is 1.22 pp). A mid-anchored leg can almost never price above the ask. Stacking N such legs compounds to about prod(mid/ask) before any RFQ haircut. `build()` maximizes sum log(model_p) subject to ask-product >= target. It picks the least-bad legs for a payout, not legs with edge. 21 of 90 D29 prop legs had raw_model_p above ask, and the 0.14 weight with a 1 pp cap erased all of them.

Side effect: the pre-bet audit went from BLOCK on 30/30 (Dec 27) and 33/33 (Dec 28) receipts, driven by `calibrated_model_p` (2,160 leg checks on Dec 28), to UNVERIFIED with 0 blocks on all 6 D29 receipts. Every D29 leg now "carries a calibrated probability" (`prebet_audit.py` lines 1134-1159). The gate is satisfied by the presence of cal_p, not by its value. A wave the audit now passes is one its own probabilities call -64% EV.

## Evidence (re-derived from data/real_kalshi_combos.jsonl rows 2473-2477)
| rung | legs | stake | posted | fill | 1/ask-prod | 1/cal-prod | EV @ask | EV @cal_p | EV/$ @cal |
|---|---|---|---|---|---|---|---|---|---|
| D29_OPEN_50X | 53 | 4.9901 | 41.92 | 33.33 | 41.9 | 91.6 | 3.967 | 1.815 | 0.364 |
| D29_OPEN_100X | 35 | 4.9837 | 71.34 | 55.56 | 71.3 | 99.8 | 3.882 | 2.773 | 0.557 |
| D29_OPEN_250X | 44 | 4.9698 | 177.75 | 126.58 | 177.7 | 321.7 | 3.539 | 1.955 | 0.393 |
| D29_OPEN_500X | 57 | 4.9152 | 412.88 | 294.12 | 412.9 | 1100.6 | 3.501 | 1.313 | 0.267 |
| D29_OPEN_1000X | 58 | 4.9863 | 192.87 | 144.93 | 192.9 | 606.0 | 3.747 | 1.192 | 0.239 |

- cal minus ask by bucket (slot level): PROT YES 0.85: -1.53 pp (n43); 0.90: -1.67 (n80); 0.95: -2.37 (n27). Non-PROT NO 0.85: -0.70 (n34), 0.90: -0.85 (n29). Non-PROT YES 0.85: -1.02 (n24).
- cal_source: 150 slots `v2:twin_mid+model`, 97 slots `v2:mid+derived_check`.
- Secondary: the "1000X" rung posted 192.87x (fill 144.93x), below the 500X rung (412.88x). The rung label does not describe the ticket. The 50X rung used 53 legs to post 41.9x.
- The twin-mid anchor itself looks sound. Strategy Lab's plan (research/slate_plans/2026-12-29_plan.md line 145) reports 645 matched *PROT legs: ask 89.0%, twin mid 85.7%, hit 85.1% (-0.6 pp vs twin, CI -4.0 to 2.8). I am not disputing the calibration. The point is what that calibration implies: honest probabilities say these legs carry no edge, so stacking them is a fee-and-spread drain by construction.

## Reproduction
`python3 research/blindspots/2026-12-29_p184_d29_ev.py` (EV table), `2026-12-29_p184_calp_vs_ask.py` (cal-ask by bucket), `2026-12-29_p184_receipt_tally.py` (receipt verdicts Dec 27-29). All read the jsonl and preflight receipts read-only.

## Money at stake
- D29 alone: $24.85 staked, -$15.80 expected at cal_p (-$6.21 at ask basis).
- At Dec 28 volume ($150/day), the same construction is about -$95/day expected by the system's own numbers. Lifetime, the -64% EV compounds directly against the bankroll-growth goal.

## Confidence
- High on the arithmetic and on 243/247 legs priced below ask.
- Moderate on the -64% magnitude. It assumes independence, and same-game positive dependence among overs would raise the joint probability somewhat, though not 2.8x.
- High that no EV gate exists in `build()` or the requote path. requote_loop.py states there is no rejection floor, and `build()` scores only sum log(model_p) given ask-product >= target.

## Concrete test (Bugs / Bet Placer)
1. Add a fail-closed gate in fast_parlay_placer when `--leg-policy v2` is on: refuse a rung when prod(cal_p) x fill_multiple < 1.0 (or a stated floor such as 0.85, written into the receipt).
2. Replay D29_OPEN through it. Expected result: 0 of 5 rungs pass.
3. Persist `ev_cal = prod(cal_p) x fill` on every combo_fill row.

## Concrete test (Strategy Lab / Model Researcher)
- On the 645-leg matched set, count legs with v2 cal_p > ask at quote time. If it is under 5%, v2 cannot find edge by design.
- Then test whether raw_model_p > ask + spread/2 legs (21/90 today) hit above their twin mid out-of-sample (legs after the Dec 26 fit_cutoff, day-clustered CI). If they do, the 0.14 weight and 1 pp cap are throwing away the only edge signal. If they don't, the honest conclusion is that this leg universe has no edge at the ask, and the placer should not fire.
