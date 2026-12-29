# Round 1467 — older NBA game-winner replication

## Head-coach review
R1464 closed its three-look sample without a Holm-significant gain. Its lack of closing prices and authenticated as-of injuries means a descriptive advantage over Elo cannot establish a betting edge. R1465–R1466 contain no completed reports. Stop recycling the closed sample: R1467 instead challenges the R1462 model on older games with a fixed date-walk-forward protocol. This is exposed development, not a promotion trial.

## Result
After the disclosed source correction below, **5,224** nonneutral games from Dec 27, 2018 through Apr 9, 2023 were scored. The first 500 eligible nonneutral games served as warmup. For each later date, fitting and standardization use strictly earlier dates; Elo and form update only after all predictions on that date. Lower loss is better.

| Metric | Model | Elo | Model minus Elo, simultaneous 95% CI | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.635951 | 0.636714 | −0.000763 [−0.005439, +0.003853] | 1.000 |
| Brier | 0.222536 | 0.222926 | −0.000389 [−0.002321, +0.001636] | 1.000 |

Holm covers four planned tests, including two unavailable closing-price tests assigned p=1. Intervals are Bonferroni simultaneous paired game-bootstrap intervals, 10,000 resamples, seed 1467; they do not account for team or date dependence or uncertainty from overlapping fitted models. Neither comparison supplies evidence the model improves on Elo. Both-side model calibration: 70–80% band mean 74.55%, 799/1,116 wins (71.59%); 80–90% mean 83.87%, 424/535 wins (79.25%). These descriptive bins are not independent tests or prospective proof.

The fixed candidate uses earlier Elo, trailing ten-game margin, rest, back-to-back, and estimated straight-line prior-city-to-next-city distance. Neutral games update ratings but are not scored; their venues are marked unknown. Toronto's Tampa home in 2020–21 is accounted for. City distance is not actual travel, and the source's venue assignments and historical schedule integrity have not been independently verified. A date-isolation test passed. Historical team form, labels and fitting never incorporate outcomes from the closed 2023–26 sample; nonetheless, this older historical record may have been exposed in prior research.

**Data correction after first score:** the source labelled 13 play-in games as regular season; one was neutral and twelve had been scored. We excluded them from both fitting and rating updates using official calendar boundaries and reran the unchanged model. [Correction](CORRECTION.md) links the official NBA sources and the original output remains in `uncorrected_results.json` and `uncorrected_predictions.csv`. This post-score correction limits interpretation; the result remains exploratory. The input archive reports 5,842 labelled regular-season games; 5,829 remain after the correction, including 96 neutral games, and its retained source SHA-256 is in [results.json](results.json).

## Market and parlay readiness
`data/odds_hist.db` was read in SQLite read-only mode and its NBA `prop_lines` inventory contains only player points, rebounds, assists and threes. It does not contain NBA game moneyline closes, so the requested same-game, same-book de-vigged closing-line comparison is unavailable. No authenticated historical pre-tip injury reports were joined; the injury feature is incomplete. No native Kalshi ask, fee, executable fill, or fixed ticket was matched: paper ROI, fair joint chance at an actual fill, and 750x/1000x EV are unavailable. New independent forward legs / paper 750x+ tickets / authenticated payouts / hits: **0 / 0 / 0 / 0**. No bets, orders, RFQs, or model promotion.

The one look was registered before evaluation in `research/codex_manager/look_ledger/NBA_R1467_20261204_LOOK.jsonl`; it is distinct from the closed R1462–R1464 sample. NHL v1 still includes four games not yet played, NHL v2 is gated to Dec 6 noon PT, CBB requires its sample minimum and release of overlapping seals, and the Dec 3 forward looks are sealed until Dec 4 noon PT. No forward cohort or seal was opened. Verification: `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m pytest -q research/codex_buckwild_2026-11-17/round_1467/test_date_isolation.py` (1 passed). About 11 GB disk was free at the start; this round created only small artifacts, and no other person's files were compressed or deleted.
