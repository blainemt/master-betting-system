# Lane 73 — Independent synthetic audit of Lane 69 Protected Picks and *PROT eligibility

**Verdict: REPRODUCED.** All eligibility rules held on an independently rebuilt synthetic paper-only checklist, and the reported counts reproduced exactly: 30 `PAPER_PASS` / 30 `PAPER_REJECT` across 60 cases, with no live placement path.

**ALL RESULTS ARE SYNTHETIC / PAPER ONLY.** Research only; no real market data, no real out-of-sample edge, no orders placed, no network or database access, and nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane73/` was written. Core synthetic dates run 2026-09-22 through 2026-12-24, all on or before 2026-12-26; rejected date probes use 2026-12-27 and 2026-12-28.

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
| Global guard rejects (dates/non-core/capped no-alt) | 0 | 6 | 6 |
| **Overall** | **30** | **30** | **60** |

- **Lane 69 comparison:** Lane 69 reported 21/21 tests and 30 PASS / 30 REJECT over 60 synthetic cases with no live path. This independent audit reproduced the same counts and rules; its fresh suite also has **21/21 deterministic tests passing**.
- **Live placement path exists?** **No.** `LIVE_PLACEMENT_PATH_EXISTS = False`, `PAPER_ONLY = True`; all outcomes are strictly `PAPER_PASS` or `PAPER_REJECT`, every row has `live_placement=False`, and no order-submission, network, or database function exists.

## Rules verified

- **Kalshi Protected Picks:** Kalshi combo routes pass only with `protected_picks_enabled is True`; disabled/missing/non-boolean values reject with `REJECT_PROTECTED_PICKS_DISABLED`.
- **Exact `*PROT`: ** every YES player prop requires exact `*PROT`; missing `None` rejects `REJECT_MISSING_PROT_TAG`; lowercase, partial (`*PRO`, `*P`, `PROT`, empty), extra-character, or whitespace-padded tags reject `REJECT_INVALID_PROT_TAG`.
- **Exemptions:** NO sides and non-player (`team_market`) markets do not require `*PROT` and pass regardless of tag value.
- **Dabble size:** Dabble slips pass only at exactly 16 legs; other counts (1, 15, 17, 20) reject `REJECT_DABBLE_LEG_COUNT`; Dabble does not require the Kalshi protected-picks flag.
- **Stakes:** positive finite numeric dollars only; NaN, ±inf, zero, negative, bool, numeric/currency strings and missing stakes reject before later eligibility checks.
- **Sports/dates:** soccer, tennis, UFC and lowercase `nba` reject `REJECT_UNSUPPORTED_SPORT`; dates on or after 2026-12-27 reject `REJECT_DATE_ON_OR_AFTER_2026_12_27`; 2026-12-26 accepted.
- **Sides/markets:** exact `YES`/`NO` and known market type required.
- **Capped safer ceiling:** capped player switches to a different player at the same tier (`T4`) via `OK_SAME_TIER_SWAP` despite an uncapped tighter-rung trap; no same-tier alternative rejects `REJECT_NO_SAME_TIER_ALTERNATIVE`; uncapped player kept.

## Method

- Independent reimplementation from the Lane 73 specification with fresh dates, stake values, tag variants, ladder field names, and case IDs; no Lane 69 imports or runtime dependency.
- For each core sport, nine synthetic core paper cases: four PASS cases (`*PROT` YES player prop, NO side without tag, non-player YES market ignoring tag, valid 16-leg Dabble) plus capped swap PASS; four REJECT cases (Protected Picks disabled, one invalid tag variant, 15-leg Dabble, one invalid stake variant). Six global reject cases cover 2026-12-27, 2026-12-28, soccer, tennis, UFC, and capped no-same-tier-alternative.
- All 60 rows are recorded in `eligibility_cases.csv`; the CSV matches generated results in tests.

## Assumptions and limitations

1. All cases and labels are synthetic illustrations; no real markets, users, or orders are involved.
2. `*PROT` matching is exact and case/whitespace/character-sensitive; no normalization is applied.
3. Non-player markets are represented synthetically as `team_market`; NO sides and team markets ignore tag values.
4. Ladder exposures are synthetic; no real exposure exists.
5. This is an eligibility checklist audit only and makes no claim about real-world markets or profitability.

## Verified vs hypothesized

- **Verified (synthetic):** all listed eligibility guards, exact tag behavior, exemptions, Dabble count, stake/date/sport rejects, capped same-tier swap, paper-only outcomes, and 30/30 counts over 60 deterministic cases; 21/21 tests pass; no live path exists.
- **Hypothesized / not tested:** real venue tag conventions, live eligibility APIs, real fills, or profitability. No real out-of-sample edge is claimed.

## Recommended next step

Freeze this independent eligibility check before a later strictly out-of-sample synthetic check on fresh dates on or before 2026-12-26, scoring 100% agreement on outcome, reason codes, and CSV rows, with any live placement/network/database path scored as automatic failure. Any real-data use requires separate authorization, holdout isolation, and Blaine's approval before non-paper use.

## Deliverables

- `outputs/lane73/audit_lane69.py`
- `outputs/lane73/test_audit_lane69.py` — 21 deterministic tests, all passing
- `outputs/lane73/eligibility_cases.csv` — 60 synthetic rows
- `outputs/lane73/REPORT.md`
