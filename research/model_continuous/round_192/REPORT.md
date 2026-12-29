The strongest counterargument is that both samples were scored after the games had already been exposed. The game-line candidate could not be fitted under its preregistered minimum, while the separately fitted player-prop shrinkage candidate lost to the recorded ask on both proper scores. Neither result establishes an out-of-sample edge. **Verdict: do not promote. Confidence: high in the independently checked arithmetic; low in generalization from the small, dependent, exposed samples.**

## NBA issued game-line forecasts

The assigned [game-line protocol](PREREG.md) fixes November 25–27 as earlier fit dates and November 28–30 as the later chronological evaluation. The source is the round-6 lane’s actual saved model probabilities and native YES and NO asks, joined by ticker to its native final grades. These are game lines, not player props; this is not the reconstructed game-line backfill. All are **exposed**: the games had started before this round froze its rule. A quote is not a demonstrated fill.

**Source-study embargo:** the original [round-6 report](../../codex_buckwild_2026-11-17/lanes/nba_gamelines/round_6/REPORT.md) says its separate discovery evaluator is locked until December 9 at noon PT. The explicit assignment for this round directed use of these already-settled grades now; this analysis therefore inspected that source before the original lane’s discovery date. Its discovery outcomes are exposed to this researcher and must not be represented as still blinded for this researcher. The original grader, evaluator, files and preregistration were not modified.

The source has 4,080 forecasts and 4,080 grades with no duplicate tickers or unmatched tickers. 1,224 sides were excluded because the forecast probability was missing under `native_semantics_or_terms_unverified`; this corresponds to 612 two-sided markets. Of the valid sides, the earlier split has 3,468 sides / 17 games / 2 PT dates; the later split has **3,468 exposed real-Kalshi sides / 17 games / 3 PT dates**. Both sides of each valid contract are included and repeated strikes share games. Game dates and outcomes are heavily dependent.

The earlier split has only 17 games, below the fixed 30-game minimum. Therefore the prescribed shrinkage weight was **not fitted or scored** for game lines. Changing that minimum after seeing the sample would invalidate the registered stop rule.

Later raw model Brier / log loss: **0.14821 / 0.45799**; ask: **0.14774 / 0.45337**. Raw minus ask is **+0.00047 Brier** (95% game-cluster interval [−0.02543, +0.02734]; date interval [−0.02132, +0.01391]) and **+0.00463 log loss** (game [−0.06021, +0.07220]; date [−0.03713, +0.03881]). Lower is better. Three dates make the date bootstrap particularly fragile; neither interval establishes a difference.

Later reliability by raw probability, with exact counts and same-side recorded asks:

| Raw probability | Sides | Games / dates | Mean p | Hits / sides | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 348 | 17 / 3 | 0.05863 | 16 / 348 | 0.04598 | 0.09172 |
| 10–30% | 739 | 17 / 3 | 0.19787 | 109 / 739 | 0.14750 | 0.21612 |
| 30–50% | 646 | 17 / 3 | 0.40021 | 244 / 646 | 0.37771 | 0.41641 |
| 50–70% | 648 | 17 / 3 | 0.59948 | 403 / 648 | 0.62191 | 0.59832 |
| 70–80% | 357 | 17 / 3 | 0.75028 | 288 / 357 | 0.80672 | 0.75129 |
| 80–90% | 382 | 17 / 3 | 0.85059 | 342 / 382 | 0.89529 | 0.84812 |
| 90–95% | 218 | 17 / 3 | 0.92548 | 205 / 218 | 0.94037 | 0.91546 |
| 95–100% | 130 | 16 / 3 | 0.96800 | 127 / 130 | 0.97692 | 0.94954 |
| 70–90% | 739 | 17 / 3 | 0.80213 | 630 / 739 | 0.85250 | 0.80134 |

The 70–90% and 95%+ game-line cells do not show aggregate overconfidence in this particular exposed sample; that says nothing reliable about player-prop floors. The aggregate 70–90% row overlaps the two preceding individual bands.

Later raw model minus ask by market, with 95% **game-cluster** intervals; all four markets span three PT dates. Date-cluster intervals and absolute scores are in [results.json](results.json).

| NBA market | Sides / games | Brier difference [95% CI] | Log-loss difference [95% CI] |
|---|---:|---:|---:|
| Moneyline | 68 / 17 | -0.03599 [-0.13974, 0.05884] | -0.08282 [-0.32040, 0.12936] |
| Spread | 1,122 / 17 | 0.00043 [-0.04375, 0.04379] | 0.00718 [-0.10748, 0.12228] |
| Total | 986 / 17 | -0.00297 [-0.03096, 0.02512] | -0.00545 [-0.07129, 0.05909] |
| Team total | 1,292 / 17 | 0.00504 [-0.01983, 0.03040] | 0.01471 [-0.04508, 0.07609] |

By market and raw-p tail, the later spread 70–90% band has 237 sides / 17 games / 196 hits, mean model 0.80021 and ask 0.79646; spread 95%+ has 40 / 12 / 37, 0.96974 / 0.95925. Game total 70–90% has 216 / 17 / 194, 0.80562 / 0.80491; 95%+ has 40 / 11 / 40, 0.96854 / 0.93625. Team total 70–90% has 286 / 17 / 240, 0.80108 / 0.80269; 95%+ has 50 / 16 / 50, 0.96619 / 0.95240. Each populated cell spans three dates. Moneyline has zero sides in either band. These tiny, dependent market cells are descriptive.

## Separate NBA player-prop slice

The separate [prop protocol](PROP_PREREG.md) was frozen before these prop outcomes were opened. It uses previously exposed paper-trial snapshots through November 27 and the round-26 selection rule: take the highest recorded p per date/ticker, then keep NBA props in [70%, 90%). This deliberately differs from round 26’s NBA 95%+ slice. The recorded asks are not fills; ticker-derived game IDs and paper dates are proxies, not independently authenticated game or custody records.

Training has **6,216 sides / 80 ticker-derived games / 11 dates**, with 4,903 hits. The later evaluation has **3,591 exposed real-Kalshi sides / 45 ticker-derived games / 6 dates**, with 2,848 hits, mean model **0.79420**, hit rate **0.79309**, mean ask **0.79955**. The fitted earlier-data weight in `0.5 + w × (p − 0.5)` was **0.96860**.

| Later raw p | Sides / ticker games / dates | Mean p | Hits / sides | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|
| 70–80% | 1,917 / 45 / 6 | 0.75136 | 1,452 / 1,917 | 0.75743 | 0.76574 |
| 80–90% | 1,674 / 45 / 6 | 0.84326 | 1,396 / 1,674 | 0.83393 | 0.83827 |

| Later forecast | Brier | Log loss |
|---|---:|---:|
| Raw model | 0.16219 | 0.50448 |
| Earlier-fitted shrinkage | 0.16223 | 0.50442 |
| Recorded ask | 0.15753 | 0.49132 |

Shrinkage minus raw was **+0.00004 Brier** (game CI [−0.00031, +0.00035]) and **−0.00006 log loss** (game CI [−0.00127, +0.00102]). Shrinkage minus ask was **+0.00469 Brier** (game CI [+0.00269, +0.00665]) and **+0.01310 log loss** (game CI [+0.00720, +0.01875]). Date-cluster intervals, with only six dates, are in [prop_results.json](prop_results.json). The candidate loses to the ask on these exposed data and is not a fix to deploy.

## Verification and next step

The [game-line cohort](cohort.json), [results](results.json), [analysis](analyze.py) and [verifier](verify.py) preserve the comparison. All retained rows have finalized native status, a saved settlement time and grade time after scheduled start, and quote receipt no later than forecast issuance; these checks do not prove schedule or receipt clocks were historically correct, source completeness, contract execution or fills. The verifier independently checked all 6,936 eligible sides, the fixed split, buckets, scores and bootstrap intervals.

The [prop cohort](prop_cohort.json), [results](prop_results.json), [analysis](props.py) and [verifier](verify_props.py) reconstruct all 9,807 selected sides from hash-matched source files and check the training objective gradient, scores, buckets and intervals. These historical paper records remain exposed and may have selection, grading and timing limitations. The two samples are not independent across games and their game counts must not be added.

The earlier printed Model % reliability report and frozen live-clock paper test already exist. CURRENT 4 remains blocked under the newer queue instruction; no November 29 live-ticket settlement was opened. There were **0 new held-out OOS comparisons**, **0 new timed live-ask comparisons**, and **0 models or policies promoted**. No production change, bet, order, RFQ, spending, Firecrawl use or live database write was made.

Next, retain CURRENT 6 as OPEN / WAITING under its no-new-grades stop rule; do not rerun these same grades. Any later calibration or promotion needs a separately frozen, genuinely prospective cohort, pre-start model and same-side native ask timestamps, final settlements and unchanged certification gates.

VERDICT_SUMMARY: DONE with 3,468 exposed NBA game-line sides across 17 games and 3 dates, 3,591 exposed NBA player-prop sides across 45 ticker-derived games and 6 dates, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
