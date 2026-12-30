# Lane 78 — Synthetic side-first alt-line direction check

**Result: 18 PAPER_PASS / 165 PAPER_REJECT overall (183 synthetic cases). All 12 against-lean high-probability alts were rejected. No live placement path exists. Tests: 24 deterministic tests passed.** All metrics are **SYNTHETIC** research output; this is a paper-only prototype, not real-market evidence. No real data, bets, databases/recorder/port 8787 were used, and no real out-of-sample edge is claimed. Nothing goes live without Blaine's approval.

## Side-first rule encoded

1. Determine the secure side of the synthetic near-50/50 main line from the synthetic `model_lean`: `OVER` or `UNDER`.
2. Accept an alt only in that lean direction:
   - `OVER` -> side `YES` and `alt_line < main_line`
   - `UNDER` -> side `NO` and `alt_line > main_line`
3. Reject high-probability alts against the model lean (`against_lean_direction`), even when their own hit probability is high.
4. Usable only if synthetic `model_p` is present, `model_p >= 0.85`, and `model_p >= ask`. Missing/invalid `model_p`, `model_p < 0.85`, and `model_p < ask` reject.
5. Player props need a secure role: `projected_minutes >= 25` or starter equivalent, no minutes restriction, low blowout-bench risk. Reject `Out`, `Doubtful`, `Questionable`, `GTD`, `DTD`, and just-traded players.
6. Every valid `YES` player prop ticker must end with the exact tag `*PROT`.
7. Stakes must be positive finite numeric dollars; reject NaN, ±inf, zero, negative, bool, missing, and non-numeric values.
8. Reject `SOCCER`, `TENNIS`, `UFC`, dates on or after **2026-12-27** (including **2026-12-28..2027-02-25** holdout), malformed dates, and non-`SYNTHETIC` labels.

## Counts (synthetic)

| Scope / sport | Total | PAPER_PASS | PAPER_REJECT |
|---|---:|---:|---:|
| **Overall** | **183** | **18** | **165** |
| NBA | 30 | 3 | 27 |
| NFL | 30 | 3 | 27 |
| NHL | 30 | 3 | 27 |
| NCAAB | 30 | 3 | 27 |
| NCAAF | 30 | 3 | 27 |
| MLB | 30 | 3 | 27 |
| SOCCER (rejected submission) | 1 | 0 | 1 |
| TENNIS (rejected submission) | 1 | 0 | 1 |
| UFC (rejected submission) | 1 | 0 | 1 |

Each core sport includes three passing controls—an OVER/YES lower-line boundary case dated 2026-12-26 at `model_p = ask = 0.85`, an UNDER/NO higher-line starter-equivalent case, and a standard OVER/YES case—plus 27 rejects spanning both against-lean directions, model probability failures, role/minutes/injury statuses, just-traded, invalid `*PROT` tags, invalid stakes, cutoff/holdout dates, and non-synthetic labels.

**Against-lean alts:** 12 synthetic cases across the six sports, all **rejected** with `against_lean_direction` (and no other reason).

## Live placement confirmation

`placement_capability()` returns `placement_mode = PAPER_ONLY`, `live_placement_path_exists = False`, and `paper_only_validation = True`; `LIVE_PLACEMENT_PATH` is `False`. Every row is labeled `PAPER_ONLY`, and the script has no network, brokerage, order-submission, or live execution path.

## What this does not prove

This prototype shows the side-first direction and safety gates work on deterministic synthetic cases. It does not prove real main-line accuracy, real alt-line hit rates, or any real edge; no real data or live path was used.

## Tests

`test_side_first_alt_direction.py` contains **24 deterministic tests**, all passing (`python3 -B -m unittest discover -s outputs/lane78 -p 'test_*.py' -v`, 24 tests OK). Coverage includes direction checks for both leans, boundary `model_p`/ask/Dec26 cases, missing/low/invalid model probability, role and injury statuses, just-traded players, exact `*PROT` tags, all invalid stake classes, sport/date/holdout gates, generated counts, rejection of every against-lean alt, no live placement path, summary consistency, and deterministic rebuild.
