# Round 27902 — first-half scoring form: aborted on source labels

## Head-coach review

R27901 failed because its fixture-count assumption ignored playoff records. This round corrected that known issue, but I still did not establish the source's labeling for every season before fixing the new rule. That left another preventable data-contract failure. R27900's successful clock study was unpriced and did not establish a betting edge. The [preregistration](PREREG.md) records five proposed drills and selects the backlog's B-FORM-01 equation; individual substantive critiques of all earlier rounds remain incomplete.

## Result

**No forecast, Brier score, log loss, confidence interval, Holm-adjusted result or model conclusion was produced.** The fixed protocol required six records for each exact label `Matchday 1` through `Matchday 32`. The first three seasons passed that coverage check, but the 2024–25 source had only exact labels for matchdays 1–22. The program stopped before parsing that season's outcomes or calling the forecast and score functions. Earlier season outcomes had been parsed during validation, but no forecast was generated. No parameter, sample, rule or source was changed after the failure, and the study was not rerun. This is a source-coverage abort, not evidence for or against the equation.

A subsequent **label-only** inspection found three `Championship, Matchday N` and three `Relegation, Matchday N` records for each N=23–32; the source also has three European playoff records. Those labels may support a future protocol but do not authorize changing this attempt. Any later study must check source contracts across all intended years before committing its rules, register independently, respect family and sample caps, and disclose that prior historical outcomes were parsed.

## Custody and verification

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/SOCCER_R27902_FIRST_HALF_FORM_LOOK.jsonl) were committed as `4d9822e56` before the attempt; the [scorer](study.py) and synthetic tests were committed as `dff00dbc0`. Five tests passed for same-date isolation, missing history, scoring identity, exact numbered-label selection, and malformed/insufficient coverage. The first test run caught an invalid synthetic fixture date; fixing the fixture produced the passing run before code commit and before source scoring. Reproduce the tests, not the aborted analysis:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_27902 -p test_study.py -v
```

The [abort ledger record](../../codex_manager/look_ledger/SOCCER_R27902_FIRST_HALF_FORM_ABORT.jsonl) records zero scored looks and hashes. The first source is the unchanged [R27901 artifact](../round_27901/at_2021-22.json); the [2022–23](at_2022-23.json), [2023–24](at_2023-24.json), and [2024–25](at_2024-25.json) source files contain historical outcomes and are retained for audit. There was no matched native Kalshi price, fee, verified fill or paper ROI. The already-open as-of A1/A3/A4 coefficient protocol remains unfit and unscored under its original 30-slate, coverage and 150-observation gates; this round does not waive or retire it. No fwd_dec3 gate, sealed cohort, live database, real-bet file, placement code or protected process was accessed; no bet, order or RFQ was placed.

The shared scoreboard has substantial unrelated changes; this round's [separate scoreboard entry](SCOREBOARD_ENTRY.md) preserves its record without committing those changes. No 750x+ paper ticket, fill-adjusted EV or hit was established. The filesystem had 19 GiB free, below the 25 GB threshold; the three source files total under 200 KiB, and this round produced no bulky derived files to compress or archive. No files were deleted.
