# Round 27816 — relief-pitcher strikeout recency

## Head-coach review

R27815 found a log-loss improvement over an independence model on exposed data, but had no matched market prices and did not prove its fixed dependence coefficient. The larger sequence has repeatedly mistaken another exposed replay or a weak comparator for progress toward an executable edge. This test isolates a single backlog equation and measures its failure; it does not establish a market opportunity. A substantive individual critique of every prior round remains unfinished. The [preregistration](PREREG.md) considers six ideas and selects the recent-form weighting equation in B-FORM-01.

## Result

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/MLB_R27816_RELIEF_RECENCY_LOOK.jsonl) were committed as `9c5c4583f` before this study read its historical outcomes. Both models use the same negative-binomial distribution, with variance μ + 0.15μ², on each relief pitcher's preceding ten appearances, minimum five, strictly before the target date. The baseline takes an equal mean; the candidate uses exponential weights with a fixed four-appearance half-life, most recent highest. No other half-lives or thresholds were tried.

| Strikeouts | Metric | Equal weight | Recency weight | Recency − equal | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.226683 | 0.229466 | +0.002783 | [+0.002271, +0.003308] | 0.000800 |
| 1+ | Log loss | 0.646178 | 0.652406 | +0.006228 | [+0.005097, +0.007391] | 0.000800 |
| 2+ | Brier | 0.208541 | 0.209723 | +0.001181 | [+0.000702, +0.001641] | 0.000800 |
| 2+ | Log loss | 0.612488 | 0.617164 | +0.004677 | [+0.003358, +0.005999] | 0.000800 |

Lower scores are better. **Recency weighting worsened all four scores**, surviving Holm correction across the four declared comparisons. Intervals are unadjusted percentile intervals from 5,000 whole-game resamples; the centered-bootstrap p-values have finite resolution. Game clustering does not separately capture repeated pitchers, shared date shocks or the broader adaptive research search.

The evaluation has **30,113 appearances in 4,847 games, involving 714 pitchers**: 15,008 appearances in 2024 and 15,105 in 2025. The 2022–23 seasons initialize history, and preceding appearances within evaluation seasons may inform later forecasts. These seasons and this exact sample were previously exposed in R27812; chronology holds each observation out of its own inputs, but the seasons are **not an independently blinded holdout**. This is the second scored look on that sample, and the first recorded look on this feature family.

For 1+, the candidate averaged 60.85% versus 67.84% observed; its 70–90% band contained 7,738 appearances averaging 76.36% versus 73.52% observed. For 2+, it averaged 29.01% versus 29.49% observed; its 70–90% band had 202 appearances averaging 77.55% versus 65.84% observed. These selected, dependent slices are descriptive and do not validate a haircut.

Inclusion depends on actual recorded relief appearances, not an authenticated pregame selection rule. Historical receipt and correction times, settlement and void terms, and player availability are unverified. There are no matched Kalshi asks, fees, depth or fills; market log loss, paper ROI and executable edge are unavailable. **No promotion or live wiring.**

## Custody and checks

[Study code](study.py), [results and source hashes](results.json), and the [scored look](../../codex_manager/look_ledger/MLB_R27816_RELIEF_RECENCY_SCORED.jsonl) preserve the comparison. Inputs matched their hashes before and after scoring. The runner refuses a second score. Three synthetic tests passed for recency weighting, strictly prior history, same-date duplicates, finite scores and Holm outputs. One synthetic test caught the leading missing value from shifting being included in early rolling windows; the code was corrected **before** scoring any historical outcomes. A separate test fixture date/season mismatch was corrected too. Run tests with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q research/codex_buckwild_2026-11-17/round_27816/test_study.py`.

The as-of A1/A3/A4 coefficient preregistration remains formally unfit and unscored under its existing 30-slate and coverage gates; this report does not modify it. No fwd_dec3 gate check, sealed outcomes, live databases, real-bet data, protected processes or placement code were accessed. [Scoreboard entry](SCOREBOARD_ENTRY.md) records the result. No priced 750x+ paper ticket or paper hit was produced; fill-adjusted joint EV and paper ROI remain unknown. Gross fair break-even chance is 0.1333% at 750x and 0.1000% at 1000x before costs. Broad regrading of all settled legs and individual critiques of all earlier rounds remain unfinished.

Free disk fluctuated from approximately 5 to 22 GiB, below the 25 GB threshold. This round produced no bulky derived file to compress and deleted nothing. The shared scoreboard already had unrelated working-tree edits; the new entry is appended there and preserved separately, without staging those unrelated changes.
