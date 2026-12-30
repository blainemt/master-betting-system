# Lane 79 — Independent synthetic audit of Lane 78 side-first alt-line direction

**Verdict: REPRODUCED.** All side-first eligibility rules held on an independently rebuilt paper-only checker, and the reported counts reproduced exactly: 18 `PAPER_PASS` / 165 `PAPER_REJECT` across 183 synthetic cases, all 12 high-probability against-lean alts rejected, and no live placement path.

**ALL RESULTS ARE SYNTHETIC / PAPER ONLY.** Research only; no real market data, no real out-of-sample edge, no orders placed, no network or database access, and nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane79/` was written. Core synthetic dates run 2026-09-25 through 2026-12-18, all on or before 2026-12-26; rejected date probes use 2026-12-27 (and tests cover 2026-12-28/2027 dates).

## Counts

| Sport | PAPER_PASS | PAPER_REJECT | Total |
|---|---:|---:|---:|
| NBA | 3 | 27 | 30 |
| NFL | 3 | 27 | 30 |
| NHL | 3 | 27 | 30 |
| NCAAB | 3 | 27 | 30 |
| NCAAF | 3 | 27 | 30 |
| MLB | 3 | 27 | 30 |
| **Core sport subtotal** | **18** | **162** | **180** |
| Global guard rejects (soccer/tennis/UFC) | 0 | 3 | 3 |
| **Overall** | **18** | **165** | **183** |

- **Against-lean high-probability alts:** **12/12 rejected** with `REJECT_AGAINST_LEAN` (two per sport: OVER lean with high-prob NO/higher alt and UNDER lean with high-prob YES/lower alt).
- **Live placement path exists?** **No.** `LIVE_PLACEMENT_PATH_EXISTS = False`, `PAPER_ONLY = True`; every outcome is strictly `PAPER_PASS` or `PAPER_REJECT`, every row has `live_placement=False`, and no order-submission, network, or database path exists.
- **Tests:** 24 deterministic `unittest` tests, **24/24 passed** (matching Lane 78's reported 24/24 on a fresh independent suite).

## Rules rechecked

- **Side-first direction:** lean OVER requires YES on a lower alt line; lean UNDER requires NO on a higher alt line. Same-side wrong line relation rejects `REJECT_ALT_LINE_DIRECTION`; wrong side against lean rejects `REJECT_AGAINST_LEAN`.
- **Model probability:** missing `model_p` rejects `REJECT_MISSING_MODEL_P`; non-numeric/bool rejects `REJECT_INVALID_MODEL_P`; below `0.85` rejects `REJECT_MODEL_P_BELOW_0_85`; below `side_ask` rejects `REJECT_MODEL_P_BELOW_SIDE_ASK`.
- **Secure role (player props):** projected minutes <25 without starter equivalent rejects `REJECT_MINUTES_BELOW_25`; starter equivalent with 22 minutes passes; minutes restriction rejects `REJECT_MINUTES_RESTRICTED`; high blowout-bench risk rejects `REJECT_BLOWOUT_BENCH_RISK`; statuses Out/Doubtful/Questionable/GTD/DTD reject `REJECT_PLAYER_STATUS_*`; just-traded rejects `REJECT_JUST_TRADED`.
- **Exact `*PROT`:** every valid YES player prop requires exact `*PROT`; missing, lowercase, partial, spaced, and extra-character tags reject. NO player props and non-player (`team_market`) markets are exempt from tag and role checks.
- **Stakes:** positive finite numeric dollars only; NaN, ±inf, zero, negative, bool, numeric/currency strings, and missing stakes reject before side-first checks.
- **Other hard guards:** Kalshi requires `protected_picks_enabled=True`; Dabble must be exactly 16 legs; capped safer ceiling switches to a different player at the same tier and never uses a tighter rung; soccer/tennis/UFC reject; dates on or after 2026-12-27 reject.

## Method

- Independent reimplementation with fresh dates, synthetic lines/prices, status cases, stake variants, ladder field names, and case IDs; no Lane 78 imports or runtime dependency.
- For each core sport: 3 PAPER_PASS cases (valid OVER→YES lower prop, valid UNDER→NO higher prop with starter-equivalent role, valid non-player YES alt) and 27 PAPER_REJECT cases covering against-lean alts, line direction, model_p guards, role/status guards, exact tag guards, stake guards, Protected Picks disabled, 15/17-leg Dabble, and 2026-12-27 date; plus 3 global non-core rejects.
- Static inspection and tests confirm there is no live placement path; all rows have `live_placement=False`.

## Verified vs hypothesized

- **Verified (synthetic):** all side-first direction, model_p, secure-role, tag, stake, sport/date, Protected Picks, Dabble, and capped-rule behaviors; 12/12 against-lean high-prob alts rejected; 18/165/183 counts; no live path; 24/24 tests pass and CSV matches generated rows.
- **Hypothesized / not tested:** real market model probabilities, real player availability feeds, real alt lines, fills, or profitability. No real out-of-sample edge is claimed.

## Recommended next step

Freeze this independent checklist before a later strictly out-of-sample synthetic check using fresh dates on or before 2026-12-26, scoring 100% agreement on outcomes/reason codes and CSV rows, with any live order/network/database path scored automatic failure. Real-data use requires separate authorization, holdout isolation, and Blaine's approval before non-paper use.

## Deliverables

- `outputs/lane79/audit_lane78.py`
- `outputs/lane79/test_audit_lane78.py` — 24 deterministic tests, all passing
- `outputs/lane79/side_first_cases.csv` — 183 synthetic rows
- `outputs/lane79/REPORT.md`
