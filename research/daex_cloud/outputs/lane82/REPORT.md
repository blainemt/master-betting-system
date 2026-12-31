# Lane 82 — Independent synthetic audit of Lane 80 side-first combo assembly

**All legs, tickets, and metrics in this audit are SYNTHETIC.** Research only. No real market data, network, database, or Lane 80 module is used or imported. No bet is placed. This audit cannot establish a real out-of-sample edge.

## Verdict

**REPRODUCED** — the independent rebuild holds the side-first and pre-bet rules and reproduces **52 synthetic cases: 14 PAPER_PASS / 38 PAPER_REJECT**.

Lane 80's reported claim was 24/24 tests and 14 PAPER_PASS / 38 PAPER_REJECT across 52 synthetic cases. This rebuild reclassifies the same-sized synthetic grid independently and does not rely on Lane 80 code being present.

## Rules rechecked independently

- Side-first only: lean OVER -> YES on a lower alt; lean UNDER -> NO on a higher alt. Every other direction is rejected with `against_lean`.
- Each leg requires synthetic `model_p` present, finite in [0, 1], >= 0.85, and `model_p >= side_ask`.
- Props require projected minutes >= 25 or starter equivalent, and Out, Doubtful, Questionable, GTD, DTD, or just-traded status is rejected.
- Every YES player prop requires the exact tag `*PROT`; Protected Picks must stay enabled on every ticket (`protected_picks_enabled = True`).
- Stakes must be positive finite numeric dollars; zero, negative, bool, missing, non-numeric, NaN, and infinite stakes reject.
- Dabble slips must be exactly 16 legs; 15-leg and 17-leg slips reject.
- A capped safer ceiling rung must switch to a different player at the same tier. Same-player selection, tighter-rung drops, tier changes, and missing players reject.
- Kalshi uses core-6 legs only and keeps sports separate. Mixed core-6 Kalshi combos live only in the separate `MIXED_CORE6` bucket. Soccer, tennis, and UFC reject.
- Synthetic dates are allowed only through 2026-12-26. Dates from 2026-12-27 onward reject, and the 2026-12-28 through 2027-02-25 holdout window additionally rejects with `prohibited_holdout_date`.

## Synthetic PAPER_PASS / PAPER_REJECT counts

| Scope | Total | PAPER_PASS | PAPER_REJECT | Pass rate |
|---|---:|---:|---:|---:|
| **Overall** | 52 | 14 | 38 | 26.9% |
| NBA | 8 | 2 | 6 | 25.0% |
| NFL | 8 | 2 | 6 | 25.0% |
| NHL | 8 | 2 | 6 | 25.0% |
| NCAAB | 8 | 2 | 6 | 25.0% |
| NCAAF | 8 | 2 | 6 | 25.0% |
| MLB | 8 | 2 | 6 | 25.0% |
| MIXED_CORE6 (separate mixed core-6 Kalshi bucket, not a sport) | 4 | 2 | 2 | 50.0% |

Sports are kept separate. The mixed core-6 Kalshi bucket is never pooled into a single sport's counts.

## Key behavior confirmations

- **Against-lean legs excluded: YES.** The rejected grid includes side-over, higher-alt-over, and lower-alt-under cases, plus a mixed-ticket against-lean leg.
- **Dabble 16-leg behavior: exactly 16 legs pass for every core sport; 15-leg and 17-leg Dabble slips reject with `dabble_legs_not_16`.**
- **Mixed core-6 Kalshi combos:** valid six-sport and three-sport mixed Kalshi tickets pass in the separate bucket; a tennis leg and an against-lean leg reject.
- **Live placement path: NONE.** This audit is paper-only (`PLACEMENT_MODE = "PAPER_ONLY"`, `LIVE_PLACEMENT_PATH = False`), has no order, network, database, or subprocess calls, and emits only PAPER_PASS or PAPER_REJECT.

## Synthetic accuracy progress toward the target (no edge claim)

- Synthetic outcome evaluations scored in this audit: **0**. This is an assembly-rule audit, not an outcome backtest.
- **Main-line accuracy target (75%+): 0 outcome evaluations, so progress is not yet measured here.** No hit rate is claimed from PAPER_PASS eligibility counts.
- **Alt-line accuracy target (near-perfect): 0 outcome evaluations, so progress is not yet measured here.** No near-perfect hit-rate claim is made.
- Measured audit progress is on the engineering gate: 52/52 synthetic cases independently classified and all specified rejection paths exercised. Any real out-of-sample edge needs separate labeled validation, and nothing goes live without Blaine's approval.

## Rejection reasons observed in the synthetic grid

| Reason code | Count |
|---|---:|
| against_lean | 7 |
| capped_rung_dropped_tighter | 1 |
| capped_rung_same_player | 1 |
| dabble_legs_not_16 | 2 |
| date_on_or_after_2026_12_27 | 2 |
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

`audit_lane80.py` rebuilds the guard checks and deterministic synthetic grid without importing or depending on Lane 80 files. It generates two valid controls (Kalshi and 16-leg Dabble) plus six rejection cases for each core sport, and two valid plus two rejection cases in the mixed core-6 Kalshi bucket. `combo_cases.csv` records every synthetic case with its status and rejection reasons. The shelved slow-price idea is skipped. All findings are synthetic; this audit cannot establish a real out-of-sample edge and nothing goes live without Blaine's approval.
