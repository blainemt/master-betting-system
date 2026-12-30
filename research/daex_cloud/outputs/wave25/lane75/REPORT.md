# Lane 75 — Independent synthetic audit of Lane 72 dollar-stake and side validation

**Verdict: REPRODUCED. 18 PAPER_PASS / 117 PAPER_REJECT overall (135 synthetic cases). No live placement path exists. Tests: 22 deterministic tests passed.** All data and metrics are **SYNTHETIC** research output. Paper validation only: no real market data, no bets, no databases/recorder/port 8787, and no real out-of-sample edge claimed. Nothing goes live without Blaine's approval.

## Rules independently validated

- **Stake:** positive finite numeric dollars only. Rejected: NaN, ±inf, zero, negative, bool, missing (`None`), and non-numeric values (`"25"`, lists, complex numbers).
- **Side:** exactly uppercase `YES` or `NO`; lowercase, whitespace-padded, missing, or other text is rejected.
- **Protection tag:** every `YES` player prop ticker must end with the exact tag `*PROT`. Missing, lowercase `*prot`, or non-exact-ending tags are rejected; `NO` player props do not require the tag.
- **Sports:** core 6 only (**NBA, NFL, NHL, NCAAB, NCAAF, MLB**); **SOCCER, TENNIS, UFC** are rejected.
- **Dates:** synthetic dates through **2026-12-26** are allowed; dates on or after **2026-12-27**, including the **2026-12-28 through 2027-02-25** holdout window, are rejected.
- **Synthetic label:** must be exactly `SYNTHETIC`; non-synthetic labels are rejected.
- Outcomes are labeled exactly **`PAPER_PASS`** or **`PAPER_REJECT`**. Placement mode is `PAPER_ONLY`.

## Counts (synthetic)

| Scope / sport | Total | PAPER_PASS | PAPER_REJECT |
|---|---:|---:|---:|
| **Overall** | **135** | **18** | **117** |
| NBA | 22 | 3 | 19 |
| NFL | 22 | 3 | 19 |
| NHL | 22 | 3 | 19 |
| NCAAB | 22 | 3 | 19 |
| NCAAF | 22 | 3 | 19 |
| MLB | 22 | 3 | 19 |
| SOCCER (rejected submission) | 1 | 0 | 1 |
| TENNIS (rejected submission) | 1 | 0 | 1 |
| UFC (rejected submission) | 1 | 0 | 1 |

These counts match Lane 72's reported **18 PAPER_PASS / 117 PAPER_REJECT across 135 cases**, with every core sport at 3 pass / 19 reject / 22 total. All stake and side rules held in the independent generator; every passing case satisfies them and every invalid case is rejected with a reason code. Per-row outcomes and reason codes are in `validation_cases.csv`.

## Live-placement confirmation

`placement_capability()` returns `placement_mode = PAPER_ONLY`, `live_trading_available = False`, `live_placement_path_exists = False`, and `paper_only_validation = True`. Module constant `LIVE_TRADING_AVAILABLE` is `False`; every row is labeled `PAPER_ONLY`, and no network/brokerage/order-execution function or path exists.

## Tests

`test_audit_lane72.py` contains **22 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane75 -p 'test_*.py' -v`, 22 tests OK). Coverage includes every invalid stake class, exact side casing, exact `*PROT` behavior, core-sport acceptance and soccer/tennis/UFC rejection, date/holdout boundaries, synthetic-label rejection, pass/reject counts, no live placement path, Lane 72 verdict reproduction, and deterministic rebuild.
