# Round 27901 — first-half scoring form: aborted before scoring

## Head-coach review

R27900 completed the requested NFL clock and possession comparison; its unpriced historical score did not establish a market edge. Too many earlier rounds reused outcomes or produced activity without a reliable economic result. This round's first failure was mine: I fixed the Austrian source's schedule size without first verifying its historical competition structure. The [preregistration](PREREG.md) lists five drills and selects recent first-half scoring form. Individual substantive reviews of every earlier round remain unfinished.

## Result

**No prediction or performance score was produced.** The fixed protocol required exactly 192 fixture records for each source season. The first source file, 2021–22, contained **195** records. The scorer stopped at that check before parsing individual fixture results, generating forecasts, or loading the other three seasons. The 192 assumption was part of the committed protocol; I did not change it, retry, substitute a sample, or infer which records should be excluded. This is a source-coverage failure, not evidence for or against the equation. A future study would need a separately registered, source-supported schedule rule, an eligible family and sample, and the usual prior-art checks. A subsequent metadata-only count found 192 records labeled Matchday 1–32 and three labeled Semifinals or Final. This supports investigating a predeclared regular-season filter in a future eligible study; it does not validate another season or authorize rerunning this one.

The 60,497-byte [source artifact](at_2021-22.json) has SHA-256 `a54cdb3978789df2bf9e3e24d75c2dbfc3ef33c11169935f09f708ced501e0bb`. It contains historical outcomes, but none were parsed for model scoring. The [abort ledger record](../../codex_manager/look_ledger/SOCCER_R27901_FIRST_HALF_FORM_ABORT.jsonl) records zero scored looks. No Brier, log loss, confidence interval, Holm p-value, calibration result, or conclusion about the hypothesis is available.

## Custody and checks

The [protocol](PREREG.md) and [planned registration](../../codex_manager/look_ledger/SOCCER_R27901_FIRST_HALF_FORM_LOOK.jsonl) were committed as `3768723d2` before source outcome access. The [scorer](study.py) and [synthetic tests](test_study.py) were committed as `dbed80d2f` before the one attempt. Four tests passed for same-date isolation, missing prior history, score arithmetic, and coverage rejection:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/round_27901 -p test_study.py -v
```

The already-open as-of A1/A3/A4 coefficient protocol remains unfit and unscored under its unchanged 30-slate, coverage and 150-observation gates. This report does not waive or retire it. No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code, protected process, bet, order or RFQ was accessed. Broad regrading was not performed.

## Scoreboard and economics

There is no new model-versus-market score, probability calibration, paper ROI, 750x+ ticket, fill or ticket hit. A fair gross 750x/1000x ticket requires joint hit probability of 0.1333%/0.1000% before costs; no priced joint estimate was established. The shared scoreboard has unrelated staged changes, so [this round's entry](SCOREBOARD_ENTRY.md) preserves its status without including those changes.

The latest disk check showed approximately 4.2 GiB free, below the 25 GB threshold. This round generated no bulky derived files of its own to compress; it did not delete or alter other work. This is a capacity concern, not a reason to remove another process's data.
