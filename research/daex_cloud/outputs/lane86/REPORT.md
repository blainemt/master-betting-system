# Lane 86 — Independent synthetic audit of Lane 84 side-first audit

**All legs, tickets, and metrics in this audit are SYNTHETIC.** Research only. No real market data, network, database, Lane 84, or Lane 79 module is used or imported. No bet is placed. This audit cannot establish a real out-of-sample edge.

## Verdict

**REPRODUCED** — the independent rebuild holds the side-first and pre-bet rules and reproduces **183 synthetic cases: 18 PAPER_PASS / 165 PAPER_REJECT**.

Lane 84 reported REPRODUCED, 22/22 tests, 18 PAPER_PASS / 165 PAPER_REJECT across 183 synthetic cases, all 12 against-lean high-probability alts rejected, and no live placement path. This rebuild reclassifies a same-sized grid independently and does not rely on Lane 84 or Lane 79 code being present.

## Rules rechecked independently

- Side-first only: lean OVER -> YES on a lower alt; lean UNDER -> NO on a higher alt. Every other direction rejects with `against_lean`.
- Each leg requires synthetic `model_p` present, finite in [0, 1], >= 0.85, and `model_p >= side_ask`.
- Props require projected minutes >= 25 or starter equivalent, and Out, Doubtful, Questionable, GTD, DTD, or just-traded status rejects.
- Every YES player prop requires the exact tag `*PROT`; Protected Picks must stay enabled on every Kalshi or Dabble ticket.
- Stakes must be positive finite numeric dollars; zero, negative, bool, missing, non-numeric, NaN, and infinite stakes reject.
- Dabble slips must be exactly 16 legs; 15-leg and 17-leg slips reject.
- A capped safer ceiling rung must switch to a different player at the same tier; same-player, tighter-rung, changed-tier, and missing-player selections reject.
- Core 6 only: soccer, tennis, and UFC reject; every leg must match its ticket's sport.
- Synthetic dates are allowed only through 2026-12-26. Dates from 2026-12-27 onward reject, and the 2026-12-28 through 2027-02-25 holdout window additionally rejects with `prohibited_holdout_date`.

## Synthetic PAPER_PASS / PAPER_REJECT counts

| Scope | Total | PAPER_PASS | PAPER_REJECT | Pass rate |
|---|---:|---:|---:|---:|
| **Overall** | 183 | 18 | 165 | 9.8% |
| NBA | 30 | 3 | 27 | 10.0% |
| NFL | 30 | 3 | 27 | 10.0% |
| NHL | 30 | 3 | 27 | 10.0% |
| NCAAB | 31 | 3 | 28 | 9.7% |
| NCAAF | 31 | 3 | 28 | 9.7% |
| MLB | 31 | 3 | 28 | 9.7% |

Sports are kept separate; no mixed-sport bucket is pooled into any count. Per-sport counts total 183.

## Key behavior confirmations

- **All 12 against-lean high-probability alts rejected: YES.** Each case has `model_p` 0.97-0.98, side ask <= 0.85, valid prop/role/stake/PROT fields, and fails only `against_lean`.
- **Dabble 16-leg behavior: exactly 16 legs pass for every core sport; 15-leg and 17-leg Dabble slips reject with `dabble_legs_not_16`.**
- **Live placement path: NONE.** This audit is paper-only (`PLACEMENT_MODE = "PAPER_ONLY"`, `LIVE_PLACEMENT_PATH = False`), has no order, network, database, or subprocess calls, and emits only PAPER_PASS or PAPER_REJECT.

## Synthetic accuracy progress toward the target (no edge claim)

- Synthetic outcome evaluations scored in this audit: **0**. This is an eligibility-rule audit, not an outcome backtest.
- **Main-line accuracy target (75%+): 0 synthetic outcome evaluations, so progress is not yet measured here.** No hit rate is claimed from PAPER_PASS counts.
- **Alt-line accuracy target (near-perfect): 0 synthetic outcome evaluations, so progress is not yet measured here.** No near-perfect claim is made.
- Measured audit progress is on the engineering gate: 183/183 synthetic cases independently classified and every specified rejection path exercised. Any real out-of-sample edge needs separate labeled validation, and nothing goes live without Blaine's approval.

## Rejection reasons observed in the synthetic grid

| Reason code | Count |
|---|---:|
| against_lean | 12 |
| capped_rung_dropped_tighter | 4 |
| capped_rung_missing_player | 4 |
| capped_rung_same_player | 4 |
| capped_rung_tier_changed | 4 |
| dabble_legs_not_16 | 9 |
| date_on_or_after_2026_12_27 | 12 |
| model_p_below_0.85 | 5 |
| model_p_below_ask | 5 |
| model_p_invalid | 5 |
| model_p_missing | 5 |
| player_status_banned | 24 |
| prohibited_holdout_date | 8 |
| prop_minutes_below_25 | 5 |
| prop_minutes_invalid | 5 |
| prop_minutes_missing | 5 |
| prot_missing | 4 |
| prot_not_exact | 8 |
| protected_picks_disabled | 4 |
| sport_mismatch | 4 |
| stake_bool | 4 |
| stake_missing | 4 |
| stake_nan_inf | 4 |
| stake_non_numeric | 4 |
| stake_non_positive | 9 |
| unsupported_sport | 12 |

## Method and scope

`audit_lane84.py` rebuilds the guard checks and deterministic synthetic grid without importing or depending on Lane 84 or Lane 79 files. It generates three valid controls (over/yes/lower Kalshi, under/no/higher Kalshi, and 16-leg Dabble) for every core sport, two high-probability against-lean rejections per sport (12 total), and 27-28 rule rejection cases per sport. `side_first_cases.csv` records every synthetic case with status and rejection reasons. The shelved slow-price idea is skipped. All findings are synthetic; this audit cannot establish a real out-of-sample edge and nothing goes live without Blaine's approval.
