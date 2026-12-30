# Lane 57 — Synthetic placement-path guard regression

**All cases and every metric in this report are SYNTHETIC.** Research only. No bets, no live database access, and no real out-of-sample edge is claimed. This synthetic guard regression cannot establish a real out-of-sample edge. Nothing goes live without Blaine's approval.

## Live placement path check

**No live placement path exists.** `placement_guard_regression.py` is paper-only (`PLACEMENT_MODE = "PAPER_ONLY"`, `LIVE_PLACEMENT_PATH = False`), has no network, database, subprocess, or order-placement calls, and returns only PAPER_PASS or PAPER_REJECT labels. No stake is sent anywhere.

## Guards enforced

- Stakes are positive finite numeric dollars only. NaN, inf, zero, negative, bool, missing, and non-numeric stakes are rejected.
- Side must be exactly uppercase `YES` or `NO`. Lowercase, missing, mixed-case, whitespace-padded, and invalid sides are rejected. Every valid YES player prop requires the exact tag `*PROT`.
- Fill/fair must be present, valid, finite, and at least 0.60; 0.60 inclusive passes and anything below 0.60 is rejected.
- Dabble slips must be exactly 16 legs. Kalshi routes over 16 legs are rejected when evaluated in the Dabble-16 context. Kalshi routes require Protected Picks enabled.
- If a safer ceiling rung is at its exposure cap, the candidate must switch to a different player at the same ladder tier. Same-player selection and dropping to a tighter rung (`TIER_1` -> `TIER_2`/`TIER_3`) are rejected.
- Core six sports only, analyzed separately with no pooling: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Soccer, tennis, and UFC are rejected. Synthetic dates stay on/before 2026-12-26 and outside the 2026-12-28..2027-02-25 holdout window.
- The shelved slow-price idea is skipped. No Kalshi combo tickets or Dabble slips are actually constructed or submitted; *PROT marking, Protected Picks, 16-leg Dabble slips, dollar stakes, and ceiling-rung switching are checked as synthetic guard logic only.

## Counts overall and by sport (synthetic)

| Scope | Total cases | PAPER_PASS | PAPER_REJECT | Pass rate |
|---|---:|---:|---:|---:|
| **Overall** | 48 | 24 | 24 | 50.0% |
| NBA | 8 | 4 | 4 | 50.0% |
| NFL | 8 | 4 | 4 | 50.0% |
| NHL | 8 | 4 | 4 | 50.0% |
| NCAAB | 8 | 4 | 4 | 50.0% |
| NCAAF | 8 | 4 | 4 | 50.0% |
| MLB | 8 | 4 | 4 | 50.0% |

Every sport includes valid controls: Kalshi YES player prop with exact `*PROT` at the 0.60 inclusive boundary, Kalshi NO prop without `*PROT`, a valid 16-leg Dabble slip, and a capped safer-rung switch to a different player at the same ladder tier.

## Rejection reasons observed in the synthetic grid

| Reason code | Count |
|---|---:|
| capped_safer_rung_same_player | 1 |
| capped_safer_rung_tier_changed | 1 |
| dabble_legs_not_16 | 2 |
| dropped_to_tighter_rung | 1 |
| fill_fair_below_0.60 | 1 |
| fill_fair_invalid | 1 |
| fill_fair_missing | 1 |
| kalshi_over_16_legs_in_dabble16_context | 1 |
| prot_missing | 1 |
| prot_not_exact | 2 |
| protected_picks_disabled | 1 |
| side_lowercase | 1 |
| side_missing | 1 |
| side_mixed | 1 |
| side_whitespace | 1 |
| stake_bool | 1 |
| stake_nan_inf | 2 |
| stake_non_numeric | 2 |
| stake_non_positive | 2 |

## Method and scope

`guard_cases.csv` records every synthetic case with its inputs, row status, and rejection reasons. `placement_guard_regression.py` never places a bet or calls a network or database. This is a spreadsheet-style synthetic regression of guard logic only; it cannot establish a real out-of-sample edge and requires Blaine's approval before any live change.
