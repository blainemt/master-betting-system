# Lane 69 — Synthetic Protected Picks and *PROT eligibility check

**ALL RESULTS ARE SYNTHETIC / PAPER ONLY.** Research only; no real market data, no real out-of-sample edge, no orders placed, no network or database access, and nothing goes live without Blaine's approval. The shelved slow-price idea was skipped. Only `outputs/lane69/` was written. Synthetic dates run 2026-10-05 through 2026-12-26 for core cases, with explicit rejected probes on 2026-12-27 and 2026-12-28; all clear of the holdout period.

## Outcome counts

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

- **Tests:** 21 deterministic `unittest` tests, **21/21 passed**.
- **Live placement path exists?** **No.** `LIVE_PLACEMENT_PATH_EXISTS = False`, `PAPER_ONLY = True`; every case outcome is strictly `PAPER_PASS` or `PAPER_REJECT`, every row has `live_placement=False`, and the module contains no order-submission, network, or database path.

## Rules verified

- **Kalshi Protected Picks:** Kalshi combo routes pass only with `protected_picks_enabled is True`; disabled/missing/non-boolean values reject with `REJECT_PROTECTED_PICKS_DISABLED`.
- **Exact `*PROT` tag:** every YES player prop requires exact tag `*PROT`; missing `None` rejects `REJECT_MISSING_PROT_TAG`; lowercase `*prot`, partial `*PRO`/`PROT`, trailing/leading space, extra character `*PROTX`/`*PROT!`, empty string reject `REJECT_INVALID_PROT_TAG`.
- **Exemptions:** NO sides and non-player (team) markets do not require `*PROT` and pass regardless of tag value.
- **Dabble size:** Dabble slips pass only at exactly 16 legs; other counts reject `REJECT_DABBLE_LEG_COUNT`.
- **Stakes:** positive finite numeric dollars only; NaN, ±inf, zero, negative, bool, numeric/currency strings and missing stakes reject before later eligibility checks.
- **Core sports/dates:** soccer, tennis, UFC (and lowercase/other sports) reject `REJECT_UNSUPPORTED_SPORT`; synthetic dates on or after 2026-12-27 reject `REJECT_DATE_ON_OR_AFTER_2026_12_27`; 2026-12-26 accepted.
- **Capped player:** capped safer ceiling rung switches to a different player at the same tier (`L2`) via `OK_SAME_TIER_SWAP` despite an uncapped tighter-rung trap; no same-tier alternative rejects `REJECT_NO_SAME_TIER_ALTERNATIVE` rather than using a tighter rung or tier.
- **Sides/markets:** exact `YES`/`NO` and known market type required; malformed side/market rejects.

## Case grid

For each core sport, nine deterministic synthetic paper cases:
1. Kalshi YES player prop with exact `*PROT` — `PAPER_PASS`.
2. Kalshi NO side without tag — `PAPER_PASS`.
3. Kalshi YES non-player team market without tag — `PAPER_PASS`.
4. Valid 16-leg Dabble slip — `PAPER_PASS`.
5. Capped-player same-tier swap — `PAPER_PASS`.
6. Kalshi with Protected Picks disabled — `PAPER_REJECT`.
7. Kalshi YES player prop with one invalid tag variant per sport (missing, lowercase, partial, extra character, missing asterisk, trailing space) — `PAPER_REJECT`.
8. 15-leg Dabble slip — `PAPER_REJECT`.
9. One invalid stake variant per sport (NaN, +inf, zero, negative, bool, numeric string) — `PAPER_REJECT`.

Six global guard cases are also recorded: 2026-12-27 date reject, 2026-12-28 holdout date reject, soccer/tennis/UFC rejects, and capped-no-same-tier-alternative reject. Every case is in `eligibility_cases.csv` (60 rows).

## Assumptions and limitations

1. All cases and labels are synthetic illustration; no real markets, users, or orders are involved.
2. `*PROT` exactness is case-, whitespace-, and character-sensitive; no normalization is performed.
3. Non-player markets are represented synthetically as `team_market`; NO sides and team markets ignore the tag field.
4. Capped-player ladder transitions are synthetic; no exposure is real.
5. This is an eligibility/checklist audit only; it makes no claim about real-world market behavior or profitability.

## Verified vs hypothesized

- **Verified (synthetic):** all listed eligibility guards, exact tag behavior, exemptions, Dabble count, stake/date/sport rejects, capped same-tier swap, paper-only outcomes, and 30/30 overall counts across 60 deterministic cases; 21/21 tests pass and CSV matches generated rows.
- **Hypothesized / not tested:** real venue tag formatting, live eligibility APIs, real fills, or profitability. No real out-of-sample edge is claimed.

## Recommended next step

Freeze this eligibility check and preregister a later strictly out-of-sample synthetic check on fresh dates on or before 2026-12-26, scoring 100% agreement on `PAPER_PASS`/`PAPER_REJECT`, reason codes, and CSV rows, with any live placement/network/database path scored as automatic failure. Any real-data use requires separate authorization, holdout isolation, and Blaine's approval before non-paper use.

## Deliverables

- `outputs/lane69/prot_eligibility.py`
- `outputs/lane69/test_prot_eligibility.py` — 21 deterministic tests, all passing
- `outputs/lane69/eligibility_cases.csv` — 60 synthetic rows
- `outputs/lane69/REPORT.md`
