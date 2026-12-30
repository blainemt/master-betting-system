# Lane 53 — Independent synthetic audit of the Lane 50 placement-path tests

**Verdict: REPRODUCED** — all Lane 50 guard-rule claims held on an independently reimplemented paper-only path and a fresh synthetic case grid.

**SYNTHETIC ONLY.** Research only; no real out-of-sample edge is claimed. No orders were submitted, no network or live database was touched, and nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane53/` was written. All synthetic dates are on or before 2026-12-26 and outside the Dec 28 2026–Feb 25 2027 holdout window.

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

- **Tests:** 24 deterministic `unittest` tests, **24/24 passed**.
- **Audit cases:** 54 fresh synthetic cases, 54/54 matched expected paper decision and reason code.
- **Paper-only:** all 54 decisions are `PAPER_PASS` or `PAPER_REJECT`; every `live_placement` value is `False`.
- **Lane 50 comparison:** Lane 50 reported 18 PASS / 36 REJECT over 54 cases (3 PASS / 6 REJECT per sport) and 24/24 tests. This independent audit produced the same 18/36/54 shape and per-sport 3/6 split on new synthetic tickets, and its fresh suite also has 24/24 passing tests. No claim is disputed.

## Method

- Reimplemented the placement path independently in `audit_lane50.py` using new fixture dates, synthetic player labels, stake values, ladder field names, and fresh case IDs. No Lane 50 files were modified or required at runtime.
- `audit_ticket(case_id, ticket)` returns an `AuditDecision` whose `paper_decision` is only `PAPER_PASS` or `PAPER_REJECT`, with a reason code and `live_placement` fixed to `False`.
- Validation order: all leg stakes first, then core-six sport and synthetic date, then product and leg/route counts, then exact sides, then fill/fair, then capped-player ladder resolution.
- All generated candidates are dated 2026-11-02 through 2026-12-24, strictly on or before 2026-12-26.

## Guard-rule verification

| Rule | Fresh synthetic audit evidence | Status |
|---|---|---|
| Reject NaN, inf, zero, negative, bool, non-numeric stakes before later checks | NBA NaN, NFL -inf, NHL zero, NCAAB negative, NCAAF bool False, MLB numeric string `"12.50"`; unit tests cover all types and cross-leg stake-first priority over bad side/fill/leg-count/route | Verified |
| Exact `*PROT` on every YES player prop | Fresh rejects cover lowercase `"yes *prot"`, missing `None`, mixed `"Yes *PROT"`, trailing whitespace `"YES *PROT "`, `"YES "`, and lowercase suffix `"YES *prot"`, all `REJECT_INVALID_SIDE`; tests also reject bare `"YES"` and accept exact `"YES *PROT"` / `"NO"` | Verified |
| Missing fill/fair and below `.60` rejected; `.60` inclusive passes | Fresh rejects cover missing fill, missing fair, `.599` fill, `.599` fair, `0.0`, `.55`; tests confirm `.60` inclusive passes and `.599` fails | Verified |
| Dabble slips exactly 16 legs | Fresh rejects use 15 legs for NBA/NFL/NHL and 17 for NCAAB/NCAAF/MLB; tests confirm 16 passes and 15/17 reject | Verified |
| Kalshi routes over 16 legs rejected in Dabble-16 context | Fresh 17-leg Kalshi route per sport rejected with `REJECT_KALSHI_ROUTE_OVER_16_IN_DABBLE16`; tests confirm 16-leg route at limit passes | Verified |
| Capped safer ceiling rung switches to different player same tier, never tighter rung | Fresh capped swap per sport passes with `PASS_SAME_TIER_SWAP` and replaces the capped player with `Audit <SPORT> Alt` at tier `T2` despite an uncapped tighter-rung trap; capped-no-alternative cases reject with `REJECT_NO_SAME_TIER_ALT` despite tighter-rung and tighter-tier traps; tests cover uncapped player kept | Verified |
| Paper decisions only, never live placement | All 54 rows have `PAPER_PASS`/`PAPER_REJECT` and `live_placement=False`; `AuditDecision.live_placement` is a read-only property returning `False` | Verified |

## Case grid

For each of the six core sports, nine fresh synthetic tickets are recorded in `audit_cases.csv`:

- `audit_valid_kalshi_<sport>` — valid 2-leg Kalshi combo (`PAPER_PASS`, `PASS_OK`).
- `audit_valid_dabble_<sport>` — valid 16-leg Dabble slip (`PAPER_PASS`, `PASS_OK`).
- `audit_reject_stake_<sport>` — one distinct invalid stake per sport (`PAPER_REJECT`).
- `audit_reject_side_<sport>` — one distinct invalid side per sport (`PAPER_REJECT`, `REJECT_INVALID_SIDE`).
- `audit_reject_fill_fair_<sport>` — missing or below-floor fill/fair (`PAPER_REJECT`).
- `audit_reject_dabble_legs_<sport>` — 15- or 17-leg Dabble slip (`PAPER_REJECT`, `REJECT_DABBLE_LEG_COUNT`).
- `audit_capped_swap_<sport>` — capped ceiling player swapped to different same-tier player (`PAPER_PASS`, `PASS_SAME_TIER_SWAP`).
- `audit_capped_no_alt_<sport>` — capped ceiling player with no same-tier alternative rejected, never tighter (`PAPER_REJECT`, `REJECT_NO_SAME_TIER_ALT`).
- `audit_kalshi_over16_<sport>` — 17-leg Kalshi route in Dabble-16 context (`PAPER_REJECT`, `REJECT_KALSHI_ROUTE_OVER_16_IN_DABBLE16`).

## Verified vs hypothesized

- **Verified (synthetic):** independent implementation enforces each specified guard, rejects all invalid fresh examples, passes all valid examples, handles capped-player swaps without ever using a tighter rung, writes only paper decisions with `live_placement=False`, and produces 18 PASS / 36 REJECT (3/6 per core sport) across 54 fresh cases. All 24 deterministic tests pass.
- **Not tested / hypothesized:** real market data, live order placement, profitability, or real out-of-sample edge. This is a synthetic guard-path audit only and provides no evidence of real-world performance.

## Recommended next step

Freeze this independent audit grid and preregister a new strictly out-of-sample synthetic check with fresh dates on or before 2026-12-26, scoring 100% correct paper decision and reason code on at least 20 valid and 40 rejected cases across all six sports, with automatic failure for any live-placement flag, network call, or capped-player fallback to a tighter rung. This remains synthetic validation only and requires Blaine's approval before any non-paper use.

## Deliverables

- `outputs/lane53/audit_lane50.py`
- `outputs/lane53/test_audit_lane50.py` — 24 deterministic tests, all passing
- `outputs/lane53/audit_cases.csv` — 54 fresh synthetic cases
- `outputs/lane53/REPORT.md`
