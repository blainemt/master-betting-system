# Lane 80 — Synthetic side-first combo assembly across the core 6 sports

**All legs, paper tickets, and every metric in this report are SYNTHETIC.** Research only. No real market data is used, no bets are placed, and no live database or network is accessed. This synthetic prototype cannot establish a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Live placement path check

**No live placement path exists.** `side_first_combo_assembly.py` is paper-only (`PLACEMENT_MODE = "PAPER_ONLY"`, `LIVE_PLACEMENT_PATH = False`), has no network, database, subprocess, or order-placement calls, and returns only PAPER_PASS or PAPER_REJECT.

## Rules enforced

- Side-first direction only: lean OVER -> YES on a lower alt; lean UNDER -> NO on a higher alt. Against-lean alts cannot enter a combo.
- Each leg needs synthetic `model_p` present, `model_p >= 0.85`, and `model_p >= side_ask`.
- Props need projected minutes >= 25 or starter equivalent; Out, Doubtful, Questionable, GTD, DTD, and just-traded statuses are rejected.
- Every YES player prop requires the exact tag `*PROT`; Protected Picks must stay enabled on every paper ticket.
- Stakes are positive finite numeric dollars only; NaN, inf, zero, negative, bool, missing, and non-numeric stakes are rejected.
- Kalshi combos use core-6 legs only. Mixed core-6 Kalshi combos are kept in a separate `MIXED_CORE6` bucket and are not mixed into any single sport's counts. Pure-sport tickets require every leg to match that ticket's sport. Dabble slips must be exactly 16 legs; any other Dabble leg count rejects.
- If a safer ceiling rung is capped, the ticket must switch to a different player at the same ladder tier; same-player selection and dropping to a tighter rung are rejected.
- Soccer, tennis, and UFC are rejected. Synthetic dates stay on/before 2026-12-26; dates on/after 2026-12-27 are rejected, including the Dec 28 2026 through Feb 25 2027 holdout window.
- The shelved slow-price idea is skipped. No actual Kalshi combo or Dabble slip is placed or submitted; stakes are dollar-only synthetic fields. Reported progress is against the synthetic assembly target only.

## PAPER_PASS / PAPER_REJECT counts (synthetic)

| Scope | Total | PAPER_PASS | PAPER_REJECT | Pass rate |
|---|---:|---:|---:|---:|
| **Overall** | 52 | 14 | 38 | 26.9% |
| NBA | 8 | 2 | 6 | 25.0% |
| NFL | 8 | 2 | 6 | 25.0% |
| NHL | 8 | 2 | 6 | 25.0% |
| NCAAB | 8 | 2 | 6 | 25.0% |
| NCAAF | 8 | 2 | 6 | 25.0% |
| MLB | 8 | 2 | 6 | 25.0% |
| MIXED_CORE6 (mixed core-6 Kalshi bucket, not a sport) | 4 | 2 | 2 | 50.0% |

Core-6 sport counts are isolated per sport. The mixed core-6 Kalshi bucket is reported separately and never added to another sport's counts.

## Key behavior checks

- **Against-lean legs excluded: YES.** Any leg not matching OVER->YES lower-alt or UNDER->NO higher-alt is rejected with `against_lean`.
- **Dabble 16-leg behavior: exactly 16 legs pass; any other Dabble leg count rejects with `dabble_legs_not_16`.** Valid 16-leg Dabble controls exist for every core sport.
- **Mixed core-6 Kalshi combos:** valid mixed core-6 Kalshi combos pass in the separate mixed bucket; non-core legs and against-lean legs reject.

## Synthetic accuracy progress (assembly-only, no edge claim)

- **Main-line accuracy target (75%+): not measured here (0 synthetic outcome evaluations).** This assembly-only prototype generates no win/loss outcome labels and evaluates no predictive model, so measured progress toward 75%+ main-line accuracy is not demonstrated. PAPER_PASS counts are eligibility gates, not hit-rate accuracy.
- **Alt-line accuracy target (near-perfect): not measured here (0 synthetic outcome evaluations).** No synthetic alt-line hit rate is computed, so no near-perfect alt-line claim is made.
- These are limitations, not a real out-of-sample edge. Measuring main-line or alt-line accuracy requires separate labeled validation, and any live change requires Blaine's approval.

## Rejection reasons observed in the synthetic grid

| Reason code | Count |
|---|---:|
| against_lean | 7 |
| capped_safer_rung_same_player | 1 |
| dabble_legs_not_16 | 2 |
| date_on_or_after_2026_12_27 | 2 |
| dropped_to_tighter_rung | 1 |
| model_p_below_0.85 | 1 |
| model_p_below_ask | 1 |
| model_p_invalid | 1 |
| model_p_missing | 1 |
| player_status_banned | 6 |
| prohibited_holdout_date | 1 |
| prop_minutes_below_25 | 1 |
| prop_minutes_missing | 1 |
| prot_missing | 1 |
| prot_not_exact | 2 |
| protected_picks_disabled | 1 |
| sport_mismatch | 1 |
| stake_bool | 1 |
| stake_missing | 1 |
| stake_nan_inf | 1 |
| stake_non_numeric | 1 |
| stake_non_positive | 2 |
| unsupported_sport | 2 |

## Method and scope

`side_first_combo_assembly.py` deterministically generates synthetic candidate legs and assembled paper tickets for each core sport separately plus mixed core-6 Kalshi combos. `combo_cases.csv` records every paper ticket with leg summaries, row status, and rejection reasons. This is a synthetic engineering prototype only; it cannot establish a real out-of-sample edge, and any live change requires Blaine's approval.
