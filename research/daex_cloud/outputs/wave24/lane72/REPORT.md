# Lane 72 — Synthetic dollar-stake and side validation across core-6 sports

**Result: 18 PAPER_PASS / 117 PAPER_REJECT overall (135 synthetic cases). No live placement path exists. Tests: 21 deterministic tests passed.** All data and metrics are **SYNTHETIC** research output. Paper validation only: no real market data, no bets, no databases/recorder/port 8787, and no real out-of-sample edge claimed. Nothing goes live without Blaine's approval.

## Rules validated

- **Stake:** must be a positive finite numeric dollar amount. Rejected: NaN, ±inf, zero, negative, bool, missing (`None`/blank), and non-numeric values (`"25"`, lists, complex numbers, etc.).
- **Side:** must be exactly uppercase `YES` or `NO`; lowercase, whitespace-padded, missing, or other text is rejected.
- **Protection tag:** every `YES` player prop must have a ticker ending in the exact tag `*PROT`. Missing, lowercase `*prot`, or non-exact-ending tags are rejected. `NO` player props do not require `*PROT`.
- **Sports:** core 6 only (**NBA, NFL, NHL, NCAAB, NCAAF, MLB**); **SOCCER, TENNIS, UFC** are rejected.
- **Dates:** synthetic dates through **2026-12-26** are allowed; dates on or after **2026-12-27**, including the **2026-12-28 through 2027-02-25** holdout window, are rejected.
- **Synthetic label:** only exactly `SYNTHETIC` is accepted; non-synthetic labels are rejected.
- Outcomes are labeled exactly **`PAPER_PASS`** or **`PAPER_REJECT`**. No network, brokerage, order-submission, or live execution code exists in the script.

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

Each core sport includes three passing controls: a `$10` YES player prop with `*PROT`, a `$2.50` YES player prop dated **2026-12-26** with `*PROT`, and a `$5` NO player prop without the tag. Each core sport also includes 19 deterministic reject cases covering every invalid stake, side, tag, cutoff/holdout date, and non-synthetic label boundary. Per-row outcomes and reason codes are in `validation_cases.csv`.

## Live-placement confirmation

`placement_capability()` returns `placement_mode = PAPER_ONLY`, `live_placement_path = False`, and `paper_only_validation = True`; module constant `LIVE_PLACEMENT_PATH` is `False`. Every row is labeled `placement_mode = PAPER_ONLY`, and no order-placing or execution function exists.

## Tests

`test_dollar_stake_side_validation.py` contains **21 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane72 -p 'test_*.py' -v`, 21 tests OK). Coverage includes every invalid stake class, exact side casing, exact `*PROT` behavior for YES player props and NO/game exemptions, sport/date/holdout/label gates, generated pass/reject counts, no live placement path, and deterministic rebuild.
