# Lane 50 — Synthetic paper-only placement-path tests, core 6 sports

**ALL RESULTS ARE SYNTHETIC.** Research only. This report describes a paper-only simulator that never submits an order, never calls a network, and never touches a live database. No real out-of-sample edge is claimed. Nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane50/` was written. All synthetic dates are on or before 2026-12-26 and strictly clear of the Dec 28 2026–Feb 25 2027 holdout window.

## Summary

| Sport | PAPER_PASS | PAPER_REJECT | Total |
|---|---:|---:|---:|
| NBA | 3 | 6 | 9 |
| NFL | 3 | 6 | 9 |
| NHL | 3 | 6 | 9 |
| NCAAB | 3 | 6 | 9 |
| NCAAF | 3 | 6 | 9 |
| MLB | 3 | 6 | 9 |
| **Total** | **18** | **36** | **54** |

- **Tests:** 24 deterministic `unittest` tests, **24 passed**.
- **Cases:** every case recorded in `cases.csv`; 54/54 matched expected decisions and reason codes; all `live_placement=False`.
- **Per-sport coverage:** each core sport has valid Kalshi and 16-leg Dabble passes, plus rejected stake, side, fill/fair, wrong Dabble leg count, capped-player no-alternative, and over-16 Kalshi route cases.

## Placement path behavior

`placement_path.py` implements `simulate_placement(case_id, candidate)` and always returns a `PaperDecision` with `paper_decision` in `{PAPER_PASS, PAPER_REJECT}`, a `reason_code`, and fixed `live_placement=False`, `synthetic=True`.

Checks run in this order:

1. Core-six sport check (NBA, NFL, NHL, NCAAB, NCAAF, MLB); soccer, tennis, UFC, and other sports are rejected with `REJECT_UNSUPPORTED_SPORT`.
2. Synthetic date check: dates on or before 2026-12-26 pass; holdout-window dates are rejected with `REJECT_HOLDOUT_DATE`; later dates are rejected with `REJECT_DATE_OUTSIDE_SYNTHETIC_RANGE`.
3. **Stakes first across all legs, before any later check:** NaN, ±inf, zero, negative, bool, and non-numeric stakes (including numeric strings `"25"` and currency strings `"$25"`) are rejected before side, fill/fair, leg-count, route, or ladder checks.
4. Product/ticket constraints: Dabble slips must be exactly 16 legs; Kalshi routes over 16 legs are rejected in the Dabble-16 context.
5. Exact side rule: YES player props require the exact string `YES *PROT`; lowercase, missing, mixed, whitespace-only/whitespace-padded, bare `YES`, and lowercase-suffix variants are rejected with `REJECT_INVALID_SIDE`, never treated as unprotected YES. Plain `NO` is allowed.
6. Fill/fair rule: missing fill or fair is rejected; values below `.60` are rejected; `.60` inclusive passes.
7. Capped-player rule: if the requested player's safer ceiling rung is at its exposure cap, the path replaces them with a different player's uncapped safer ceiling rung at the same ladder tier. It never uses the current player's tighter rung or a tighter tier. If no same-tier alternative exists it returns `PAPER_REJECT` with `REJECT_NO_SAME_TIER_ALTERNATIVE`.
8. A successful run returns `PAPER_PASS` with `PASS_OK`, or `PASS_SAME_TIER_PLAYER_SWAP` when a same-tier player replacement was applied. Stakes remain plain numeric dollars only.

## Case generation

For each of the six sports, nine synthetic candidates are dated on or before 2026-12-26:

- `valid_kalshi_<sport>` — 2-leg valid Kalshi combo (`PAPER_PASS`).
- `valid_dabble_<sport>` — valid 16-leg Dabble slip (`PAPER_PASS`).
- `reject_stake_<sport>` — one distinct invalid stake per sport (NaN, +inf, zero, negative, bool, numeric string), all rejected before later checks.
- `reject_side_<sport>` — one distinct invalid side per sport (lowercase, missing, mixed, trailing whitespace, `"YES "`, lowercase suffix), all `REJECT_INVALID_SIDE`.
- `reject_fill_fair_<sport>` — missing fill/fair or below `.60`, rejected.
- `reject_dabble_legs_<sport>` — 15-leg or 17-leg Dabble slip, rejected.
- `capped_swap_<sport>` — capped safer ceiling rung; swapped to a different player at the same tier despite an uncapped tighter-rung trap (`PAPER_PASS` with swap reason).
- `capped_no_alt_<sport>` — capped safer ceiling with no same-tier alternative and tighter-rung/tighter-tier traps; rejected rather than dropping (`REJECT_NO_SAME_TIER_ALTERNATIVE`).
- `kalshi_over16_<sport>` — 17-leg Kalshi route in Dabble-16 context, rejected.

All candidates use synthetic player labels such as `NBA Synthetic Player 01` and synthetic dollar stakes; no real players, games, odds, or fill data are used.

## Verified vs hypothesized

- **Verified (synthetic):** the simulator encodes all listed guards, enforces stake-first ordering, records only paper decisions with `live_placement=False`, produces 18 PASS / 36 REJECT across the 54 recorded cases (3 PASS / 6 REJECT per core sport), and passes all 24 deterministic unit tests including `cases.csv` consistency.
- **Hypothesized / untested:** behavior on real market data, real order placement, or any real expected-value edge. This is a paper-only guardrail simulation and provides no evidence of profitability.

## Assumptions

1. All candidate legs are player props; `NO` does not require `*PROT`, while every YES leg must be exact `YES *PROT`.
2. Stakes must be plain finite positive numbers representing dollars; numeric/currency strings are rejected rather than parsed. No unit conversion is performed.
3. Fill/fair are probabilities in `[0.60, 1.0]` with `.60` inclusive; values above `1` are treated as malformed.
4. A capped-player replacement changes only the player at the same ladder tier and safer ceiling rung; if none is available the candidate is rejected.
5. Synthetic dates after 2026-12-26 are rejected, and holdout-window dates are explicitly rejected.

## Recommended next step / preregistered test

Freeze this paper-only implementation before generating a new **strictly out-of-sample synthetic** holdout set with dates on or before 2026-12-26 that was not used to build these cases. Preregister the endpoint: 100% correct `PAPER_PASS`/`PAPER_REJECT` and reason-code match on at least 20 valid and 40 rejected cases covering all six sports and all guard categories, including stake-priority cross-checks; any live-placement flag, any network/order call, or any capped-player fallback to a tighter rung is an automatic failure. This remains synthetic validation only, not evidence of a real edge, and requires Blaine's approval before any non-paper use.

## Deliverables

- `outputs/lane50/placement_path.py`
- `outputs/lane50/test_placement_path.py` — 24 deterministic tests, all passing
- `outputs/lane50/cases.csv` — 54 synthetic cases
- `outputs/lane50/REPORT.md`
