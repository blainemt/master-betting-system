# Lane 76 — Independent synthetic audit of Lane 73 Protected Picks audit

**Verdict: REPRODUCED.** All eligibility rules held on an independently rebuilt paper-only checklist, and the counts matched Lane 73 exactly: 30 `PAPER_PASS` / 30 `PAPER_REJECT` across 60 synthetic cases, with no live placement path.

**ALL RESULTS ARE SYNTHETIC / PAPER ONLY.** Research only; no real market data, no real out-of-sample edge, no orders placed, no network or database access, and nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane76/` was written. Core synthetic dates span 2026-10-01 through 2026-12-22, all on or before 2026-12-26; rejected date probes are 2026-12-27 and 2026-12-28.

## Counts

| Sport | PAPER_PASS | PAPER_REJECT | Total |
|---|---:|---:|---:|
| NBA | 5 | 4 | 9 |
| NFL | 5 | 4 | 9 |
| NHL | 5 | 4 | 9 |
| NCAAB | 5 | 4 | 9 |
| NCAAF | 5 | 4 | 9 |
| MLB | 5 | 4 | 9 |
| **Core sport subtotal** | **30** | **24** | **54** |
| Global guard rejects (date/non-core/capped no-alt) | 0 | 6 | 6 |
| **Overall** | **30** | **30** | **60** |

- **Tests:** 21 deterministic `unittest` tests, **21/21 passed**.
- **Live placement path exists?** **No.** `LIVE_PLACEMENT_PATH_EXISTS = False`, `PAPER_ONLY = True`; every outcome is `PAPER_PASS` or `PAPER_REJECT`, every row has `live_placement=False`, and no order-submission, network, or database path exists.

## Rules rechecked

- **Kalshi Protected Picks:** only `protected_picks_enabled is True` passes; false, missing, integer 1, and string `"True"` reject `REJECT_PROTECTED_PICKS_DISABLED`.
- **Exact `*PROT`:** every YES player prop requires exact `*PROT`; missing `None` rejects `REJECT_MISSING_PROT_TAG`; lowercase, partial, spaced (leading/trailing/internal), and extra-character tags reject `REJECT_INVALID_PROT_TAG`.
- **Exemptions:** NO player props and non-player (`team_market`) markets pass regardless of tag value, including missing or malformed tags.
- **Dabble slips:** exactly 16 legs passes; counts 1, 15, 17, 20 reject `REJECT_DABBLE_LEG_COUNT`; Dabble does not require the Kalshi protected-picks flag.
- **Stakes:** positive finite numeric dollars only; NaN, ±inf, zero, negative, bool, numeric/currency strings, and missing stakes reject before later checks.
- **Sports/dates:** soccer, tennis, UFC, and lowercase `nba` reject `REJECT_UNSUPPORTED_SPORT`; dates on or after 2026-12-27 reject `REJECT_DATE_ON_OR_AFTER_2026_12_27`; 2026-12-26 accepted.
- **Sides/markets:** exact `YES`/`NO` and known market type required.
- **Capped safer ceiling:** capped rung switches to a different player at the same tier (`T6`) via `OK_SAME_TIER_SWAP` despite an uncapped tighter-rung trap; no same-tier alternative rejects `REJECT_NO_SAME_TIER_ALTERNATIVE`; uncapped player kept.

## Method

- Independent reimplementation with fresh dates, stake values, tag variants, ladder field names, and case IDs; no Lane 73 imports or runtime dependency.
- Nine core cases per sport (five PASS / four REJECT) plus six global guard rejects. All 60 rows are recorded in `eligibility_cases.csv`; tests verify CSV equals generated results and repeated runs are identical.

## Verified vs hypothesized

- **Verified (synthetic):** all listed eligibility guards, exact tag behavior and exemptions, Dabble count, stake/date/sport rejects, capped same-tier swap, paper-only outcomes, and 30/30 counts across 60 deterministic cases; 21/21 tests pass; no live path exists.
- **Hypothesized / not tested:** real venue tag semantics, live eligibility APIs, fills, or profitability. No real out-of-sample edge is claimed.

## Recommended next step

Freeze this independent synthetic checklist before a later strictly out-of-sample synthetic check on fresh dates on or before 2026-12-26. Score 100% agreement on outcomes, reason codes, and CSV rows; any live order/network/database path is an automatic failure. Real-data use requires separate authorization, holdout isolation, and Blaine's approval before non-paper use.

## Deliverables

- `outputs/lane76/audit_lane73.py`
- `outputs/lane76/test_audit_lane73.py` — 21 deterministic tests, all passing
- `outputs/lane76/eligibility_cases.csv` — 60 synthetic rows
- `outputs/lane76/REPORT.md`
