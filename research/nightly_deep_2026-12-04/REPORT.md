# Nightly deep pass — December 4, 2026 Pacific

No promotion or rollback. Negative model-minus-ask loss differences are better. Probabilities are clipped to [.001,.999] for log loss. Historical, reconstructed, selected, and one-date measurements are explicitly distinguished from a qualifying prospective test.

## Grading (Dec 3)

The 30 final-settled Dec 3 tickets cost **$31.4636**, paid **$0.00**, and returned **$-31.4636** net, for **-100.00%** realized ROI. The $31.4636 includes fees. Correction rows are not new tickets. [Ticket calculations](ticket_results.json); [final-leg regrade](../strategy_lab/exp180_partB_misses_results.json), corroborated by the Dec 3 11:35 PM ledger correction. Exp 180 found 0 of 25 tickets with 20–39 legs lost by exactly one leg, with mean 5.36 misses; the early miss lists were incomplete. Two scalar voids across the Dec 1–3 receipt set are excluded from leg scores. All Dec 3 CBB, NBA, NHL and NFL games in the checked populations were independently checked final; see [verification](verification.json).

On 389 distinct finalized Dec 3 ticker-sides, retain the earliest located receipt per side; repeated ticket legs are not independent. The NBA/NHL values below replay current `cal_prob(serve_p_or_none(raw), ask, ...)`, so they are not independently authenticated issued-at-fill probabilities. CBB uses its separate saved calibration only for raw inputs passing the serve cap; there is no CBB `cal_prob` cell. Each row's hit and ask refer to the same sides with a comparable model value. The CBB title/market identity is inherited from receipts. Game-cluster percentile 95% intervals are descriptive on one date; asks are not leg fills.

| Sport / market | Sides / games | Hit | Model | Ask | Model − ask Brier [game CI] | Model − ask log loss [game CI] |
|---|---:|---:|---:|---:|---:|---:|
| cbb / KXNCAAMBML | 6 / 6 | 50.00% | 78.00% | 72.33% | -0.02056 [-0.11126, +0.07883] | -0.09428 [-0.38860, +0.17833] |
| cbb / KXNCAAMBSPREAD | 45 / 21 | 77.78% | 82.00% | 84.87% | -0.00426 [-0.02815, +0.02078] | -0.02516 [-0.11378, +0.05929] |
| cbb / KXNCAAMBTOTAL | 64 / 24 | 93.75% | 83.45% | 81.91% | -0.00551 [-0.01373, +0.00292] | -0.00957 [-0.03491, +0.01867] |
| nba / KXNBA3PT | 33 / 3 | 90.91% | 86.69% | 86.61% | +0.00016 [-0.00060, +0.00048] | +0.00073 [-0.00208, +0.00283] |
| nba / KXNBAAST | 22 / 3 | 77.27% | 84.86% | 84.95% | -0.00047 [-0.00100, +0.00092] | -0.00164 [-0.00530, +0.00226] |
| nba / KXNBAPTS | 35 / 3 | 82.86% | 85.55% | 85.60% | -0.00022 [-0.00084, +0.00055] | -0.00122 [-0.00416, +0.00207] |
| nba / KXNBAREB | 33 / 3 | 72.73% | 85.45% | 85.33% | +0.00048 [-0.00139, +0.00216] | +0.00097 [-0.00466, +0.00523] |
| nhl / KXNHLPTS | 144 / 12 | 85.42% | 83.51% | 82.24% | -0.00102 [-0.00440, +0.00255] | -0.00342 [-0.01315, +0.00724] |

Grid check uses recorded floor **tags** and leg occurrences, so reused legs count again and nominal target tags do not establish target fills. These are not randomized floor groups. Hit-rate bands use saved calibrated `cal_p`, not a Kalshi-price floor. Tags 80% × 500x and 80% × 1000x have no corresponding Dec 3 ticket; several other attempts were under target. [All ticket records and target tags](ticket_results.json).

The 5×4 grid below shows tickets reaching the *nominal* filled multiple / tickets carrying that floor-and-target tag. 7 of 20 cells have at least one nominal target-reaching ticket; this alone does not certify floor eligibility. All recorded `cal_p` values met the ticket tags, but eight tickets contain at least one raw probability treated as missing by `serve_p_or_none`, and nine have at least one leg below the tag when replaying the current production mapping against its saved ask. The replay is a sensitivity, not proof of the mapping originally issued at placement; QDa was the two-leg mistaken 250x-tagged ticket. Exact ticket-level floor, saturation and payout data are in the JSON.

| Target | 70% | 75% | 80% | 85% |
|---:|---:|---:|---:|---:|
| 50x | 1 / 1 | 1 / 1 | 1 / 2 | 0 / 1 |
| 100x | 1 / 1 | 1 / 1 | 0 / 1 | 0 / 1 |
| 250x | 0 / 1 | 1 / 1 | 0 / 1 | 0 / 2 |
| 500x | 1 / 1 | 0 / 1 | — | 0 / 1 |
| 1000x | 0 / 1 | 0 / 11 | — | 0 / 1 |

| Floor tag | Final leg occurrences | Hit | Mean saved calibrated p | Mean selected-side ask |
|---:|---:|---:|---:|---:|
| 0.7 | 121 | 78.51% | 77.57% | 78.11% |
| 0.75 | 385 | 73.77% | 80.89% | 79.50% |
| 0.8 | 102 | 87.25% | 84.09% | 87.53% |
| 0.85 | 234 | 94.44% | 87.47% | 89.35% |

| Saved calibrated p band | Unique final sides | Hit | Mean calibrated p | Mean ask |
|---|---:|---:|---:|---:|
| .70-.75 | 52 | 71.15% | 72.91% | 71.92% |
| .75-.80 | 82 | 75.61% | 78.11% | 79.90% |
| .80-.85 | 147 | 87.76% | 82.82% | 85.59% |
| >=.85 | 108 | 92.59% | 88.27% | 89.23% |

**CLV:** 823 placed ticket-leg occurrences (390 unique ticker-sides) have a matching logger run that started after the combo fill and completed before tip: mean recorded placement ask 83.061¢, latest available later ask 83.249¢, later minus placement **+0.188¢**. Using each unique side’s earliest placement yields +0.233¢ on 390 sides. These are quoted leg prices, not individually filled prices; the logger timestamps the whole run rather than each market request, and the later snapshot is not necessarily the closing quote. [Pairs and timing](snapshot_results.json).

The pre-tip forward tracker supplies 1152 binary sides from 1157 Dec 3 candidate sides; the independent quote-time logger supplies 3650 graded sides from 3666 selected valid snapshots, chosen nearest T−30 within T−240 to T−5 before applying the serve cap. CBB tracker p is its own reliability mapping; the quote logger scores raw served model p. They are selected, one-date populations, with repeated strikes/sides; all sport/market results and game intervals are in [snapshot results](snapshot_results.json). The morning `daily_grading_2026-12-03/frozen_grade.log` reported 0 graded legs; its aggregate `clv.log` is a different historical population and is not the placed-ticket CLV above.

| Dec 3 source / sport / market | Sides / games | Hit | Model p | Ask | Model − ask Brier [game CI] | Model − ask LL [game CI] |
|---|---:|---:|---:|---:|---:|---:|
| tracker / nba / player_assists | 86 / 3 | 81.40% | 84.04% | 84.65% | -0.00189 [-0.00771, +0.00103] | -0.00783 [-0.03001, +0.00326] |
| tracker / nba / player_points | 119 / 3 | 82.35% | 80.72% | 81.13% | +0.00022 [-0.00133, +0.00129] | +0.00143 [-0.00215, +0.00384] |
| tracker / nba / player_rebounds | 125 / 3 | 77.60% | 82.15% | 82.64% | -0.00143 [-0.00539, +0.00201] | -0.00725 [-0.02392, +0.00439] |
| tracker / nba / player_threes | 116 / 3 | 82.76% | 82.09% | 82.23% | +0.00117 [+0.00048, +0.00170] | +0.00343 [+0.00233, +0.00468] |
| tracker / ncaab / moneyline | 11 / 11 | 63.64% | 77.24% | 74.27% | -0.01026 [-0.05926, +0.03805] | -0.04855 [-0.20278, +0.09506] |
| tracker / ncaab / spread | 188 / 24 | 88.30% | 86.38% | 86.78% | -0.00658 [-0.02890, +0.01533] | -0.01323 [-0.07310, +0.04606] |
| tracker / ncaab / total | 244 / 24 | 91.80% | 85.26% | 86.09% | -0.00141 [-0.00743, +0.00386] | -0.00127 [-0.02342, +0.01706] |
| tracker / nhl / player_points | 263 / 12 | 82.89% | 84.24% | 83.50% | +0.00093 [-0.00062, +0.00281] | +0.00117 [-0.00478, +0.00802] |
| quote_logger / nba / prop_assists | 259 / 3 | 47.88% | 47.96% | 49.18% | +0.00121 [-0.00129, +0.00518] | +0.00149 [-0.01320, +0.01465] |
| quote_logger / nba / prop_points | 314 / 3 | 50.00% | 50.00% | 50.92% | +0.00635 [+0.00377, +0.01108] | +0.01855 [+0.01224, +0.03006] |
| quote_logger / nba / prop_rebounds | 325 / 3 | 49.85% | 49.87% | 51.04% | +0.01056 [-0.00224, +0.02354] | +0.02006 [-0.01398, +0.04878] |
| quote_logger / nba / prop_threes | 370 / 3 | 47.57% | 47.40% | 48.59% | +0.00891 [+0.00463, +0.01559] | +0.02533 [+0.01112, +0.04788] |
| quote_logger / ncaab / moneyline | 84 / 22 | 47.62% | 47.76% | 48.19% | -0.00378 [-0.03794, +0.03227] | -0.01092 [-0.10280, +0.08703] |
| quote_logger / ncaab / spread | 523 / 22 | 45.89% | 46.27% | 47.10% | +0.00688 [-0.01336, +0.03025] | +0.01352 [-0.03684, +0.07181] |
| quote_logger / ncaab / total | 720 / 22 | 50.00% | 50.00% | 50.95% | -0.00721 [-0.01552, +0.00108] | -0.01595 [-0.03653, +0.00371] |
| quote_logger / nhl / prop_points | 1055 / 12 | 49.86% | 49.89% | 50.94% | +0.00315 [-0.00261, +0.00983] | +0.00884 [-0.00710, +0.02724] |

Recorder T−60 final-score-derived outcomes cover 684 sides / 342 complementary pairs. Production game-line weights are zero, so production − ask is zero by construction; the reconstruction itself is retrospective. [Recorder scores](recorder_results.json).

| Recorder sport / market | Sides / games | Reconstructed − ask Brier [game CI] | Reconstructed − ask log loss [game CI] |
|---|---:|---:|---:|
| nba / SPREAD | 198 / 3 | -0.00807 [-0.02122, +0.00600] | -0.01035 [-0.03691, +0.01748] |
| nba / TOTAL | 174 / 3 | -0.01705 [-0.05037, +0.01986] | -0.03939 [-0.11005, +0.03946] |
| nhl / SPREAD | 96 / 12 | -0.01111 [-0.02669, +0.00192] | -0.02568 [-0.06625, +0.00796] |
| nhl / TOTAL | 216 / 12 | +0.00283 [-0.00249, +0.00803] | +0.00790 [-0.00441, +0.01953] |

## Prereg scoring

The seven earlier calibration sets keep their own frozen families and across-set corrections: Nov 29 v1/v2 and Nov 30 v1/v2 each 12 endpoints with set multipliers 1–4, Dec 1 and Dec 2 each 24 with multipliers 5 and 6, Dec 3 eight with multiplier 7; unavailable tests count p=1. Every cell requires 100 games and 30 PT dates, qualifying pregame issuance and both corrected loss improvements. Source: [candidate audit](prereg_results.json), [Dec 3 CBB input increment](cbb_prereg_results.json), and each original preregistration. No candidate q issued before tip with the complete required custody was located in the checked new sources. Zero located is a scoped finding, not proof none exists elsewhere. Thus the following are **matched-input sensitivities, not qualifying issued predictions**; no date-level significance is claimed on one date.

| Dec 3 freeze: Dec 3 retrospective recorder input / cell | Sides / games / dates | Candidate − production Brier [game CI] | Candidate − production log loss [game CI] |
|---|---:|---:|---:|
| nba / SPREAD | 198 / 3 / 1 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| nba / TOTAL | 174 / 3 / 1 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| nhl / SPREAD | 96 / 12 / 1 | -0.00039 [-0.00087, +0.00003] | -0.00093 [-0.00224, +0.00018] |
| nhl / TOTAL | 216 / 12 / 1 | +0.00215 [-0.00221, +0.00643] | +0.00571 [-0.00446, +0.01539] |

Production equals ask for these four game-line cells, so candidate-minus-ask is identical. The NBA candidates are ask-identical. The input counts are not qualifying forward counts. No NBA/NHL/NFL primary candidate issuance was located in the checked post-freeze tracker/quote and recorder sources; 0 qualifying new dates/games is the located count, not a claim that no record exists outside those sources.

Quote quality materially limits the CBB input sensitivities and the one-day refit: the earliest selected spread quotes were a median 26.65 hours before tip; 88 of 283 had zero or missing YES bid and 266 had zero or missing volume. Those asks may be stale or wide, and do not establish an executable edge. Winner inputs were a median 47.15 hours before tip. [Quote-quality audit](cbb_quote_quality.json).

The original Nov 29 paper high-prop scoring remains: NBA 39 sides / 8 games / Nov 29; NFL 85 / 4 / Nov 29, for each v1/v2. Earlier report treatment treats these as authenticated paper inputs; an independently issued candidate forecast has not been established. Nov 30 v1/v2 have no qualifying unselected primary paper sides located. Candidate-minus-production and candidate-minus-ask are equal in these samples because production is ask-identical:

| Nov 29 set / cell | Sides / games / dates | Candidate − production Brier [game CI] | Candidate − production log loss [game CI] |
|---|---:|---:|---:|
| v1 / nba|high_prop | 39 / 8 / 1 | -0.00024 [-0.00698, +0.00209] | -0.00054 [-0.02555, +0.00986] |
| v1 / nfl|high_prop | 85 / 4 / 1 | +0.00094 [-0.00255, +0.00339] | +0.00441 [-0.00686, +0.01230] |
| v2 / nba|high_prop | 39 / 8 / 1 | +0.00049 [-0.00507, +0.00396] | +0.00127 [-0.01832, +0.01094] |
| v2 / nfl|high_prop | 85 / 4 / 1 | +0.00094 [-0.00255, +0.00339] | +0.00441 [-0.00686, +0.01230] |

For CBB, the earlier Dec 1–2 shadow input matching was already exposed and is not rescored; its saved results are retained. The fresh Dec 3 increment is shown separately below. Combining only **coverage counts**, without reopening the closed earlier score:
- 2026-12-01 freeze: spread 1816 sides, total 2235, winner 249; each covers 133 distinct games across 3 dates (2026-12-01, 2026-12-02, 2026-12-03). These are upper bounds before identity/custody exclusions; candidate forecasts located before tip: 0.
- 2026-12-02 freeze: spread 1056 sides, total 1339, winner 155; each covers 82 distinct games across 2 dates (2026-12-02, 2026-12-03). These are upper bounds before identity/custody exclusions; candidate forecasts located before tip: 0.

| Freeze / Dec 3 CBB increment | Sides / games | Candidate − ask Brier [game CI] | Candidate − ask log loss [game CI] |
|---|---:|---:|---:|
| 2026-12-01 / spread | 283 / 22 | -0.00550 [-0.00907, -0.00277] | -0.03135 [-0.05859, -0.01029] |
| 2026-12-01 / total | 361 / 22 | -0.02072 [-0.04042, -0.00472] | -0.18224 [-0.38380, -0.03030] |
| 2026-12-01 / winner | 43 / 22 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| 2026-12-02 / spread | 283 / 22 | -0.00550 [-0.00893, -0.00271] | -0.03135 [-0.05675, -0.00984] |
| 2026-12-02 / total | 361 / 22 | -0.02072 [-0.04067, -0.00478] | -0.18224 [-0.38962, -0.03090] |
| 2026-12-02 / winner | 43 / 22 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |

No independently issued post-freeze feature-plus-candidate records were located in the checked archives for the Nov 29 road-trip, Nov 30 goalie-rebound, Dec 1 CBB crew, Dec 2 CBB tempo or Dec 3 CBB sigma preregistrations; their located qualifying n is 0, and their date/game gates and Holm tests are not met. The Dec 3 sigma coefficients are retained in the prior `frozen_sigma.json`; matching a shadow input after the fact does not establish its issuance. The sealed round 450 CBB form-residual capture was not opened or scored.

## Health/Rollbacks

Latest and prior windows use seven observed dates each. Paper p replays the current mapping on earlier frozen selected rows; game-line p is a retrospective reconstruction. These are exposed diagnostics, not fresh issued forecasts. Intervals resample dates and monitoring is unadjusted. [Health calculations](analysis_results.json), [earlier-only paper blends](walkforward_results.json).

| Scope / sport / market | Latest sides; PT date range | Model − ask Brier [date CI] | Model − ask log loss [date CI] | Prior Brier / LL |
|---|---:|---:|---:|---:|
| paper / nba / prop | 11476; 2026-11-22–2026-11-29 | -0.00017 [-0.00042, +0.00004] | -0.00048 [-0.00112, +0.00005] | 0.00020 / 0.00049 |
| paper / nfl / game | 604; 2026-11-19–2026-11-29 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] | 0.00000 / 0.00000 |
| paper / nfl / prop | 2345; 2026-11-19–2026-11-29 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] | 0.00000 / 0.00000 |
| paper / nhl / prop | 2063; 2026-11-22–2026-11-29 | -0.00052 [-0.00123, +0.00005] | -0.00173 [-0.00359, -0.00022] | 0.00006 / 0.00007 |
| reconstructed / nba / SPREAD | 3618; 2026-11-27–2026-12-03 | +0.00413 [-0.00831, +0.01682] | +0.01210 [-0.01961, +0.04781] | 0.02389 / 0.05816 |
| reconstructed / nba / TOTAL | 3190; 2026-11-27–2026-12-03 | +0.01668 [+0.00752, +0.02343] | +0.04551 [+0.01964, +0.06981] | 0.01802 / 0.04862 |
| reconstructed / nhl / SPREAD | 480; 2026-11-27–2026-12-03 | +0.00234 [-0.00541, +0.01179] | +0.00607 [-0.01323, +0.02935] | 0.00707 / 0.02001 |
| reconstructed / nhl / TOTAL | 1080; 2026-11-27–2026-12-03 | -0.00063 [-0.00364, +0.00349] | -0.00277 [-0.00965, +0.00517] | 0.00087 / 0.00315 |

**Flag:** reconstructed NBA totals are worse than ask in the latest seven dates: 3190 sides, Brier +0.01668 [+0.00752, +0.02343] and log loss +0.04551 [+0.01964, +0.06981]. This is not a promoted live model and is not a rollback trigger. The Dec 3 quote-time logger also has NBA points and threes above ask on both game intervals, but only three games / one date; tracker results are different selected populations. NHL reconstructed spread's latest seven-date intervals now span zero. The Dec 3 tracker selected NBA points, rebounds and 3PT do not show both loss intervals above zero except the three-game 3PT estimate; the earlier CBB-total tracker flag does not replicate in its Dec 3 selected cohort.

The production-mapping check also uses the tracker’s actual logged calibrated p, restricted to the whole NBA/NHL prop mapping families rather than choosing a market after seeing the outcome. These are pre-tip logged pairs on games settling after the Nov 28 promotion, but filtered to the tracker population, with config-hash custody not independently established. One date cannot supply a date CI. [Live mapping check](tracker_live_mapping.json).

| Promoted mapping / Dec 3 tracker | Sides / games | Model − ask Brier [game CI] | Model − ask LL [game CI] |
|---|---:|---:|---:|
| nba / prop | 446 / 3 | -0.00040 [-0.00172, +0.00146] | -0.00227 [-0.00678, +0.00376] |
| nhl / prop | 263 / 12 | +0.00093 [-0.00061, +0.00287] | +0.00117 [-0.00476, +0.00818] |

The last available college replay remains stale through Nov 27: CBB spread/total/winner and CFB spread/winner had both intervals above ask in [the Dec 2 replay](../nightly_deep_2026-12-02/REPORT.md), not a new deterioration. The earlier NFL fitted prop blend warning (+0.00235 Brier and +0.00583 log loss, 1,098 sides / 3 dates) is not production. Dec 3 quote logger supplies one NFL game, insufficient for a date CI. Paper NFL game/prop zeros are ask fallback, not predictive skill. No identified independently issued post-promotion cohort proves a live calibrator degraded after its actual promotion, so no rollback.

Model availability: NBA, NHL and NFL prop models and NBA/NHL/NFL game-line models exist. CBB has a research/shadow game-line model, not a live `cal_prob` cell. CFB has a research prop model and college game-line replay; fresh timed CFB market pairs were not located, and the research prop README reports no posted historical CFB prop-line source. A current certified CBB/CFB game-line production mapping and a located CBB player-prop model were not established. Paper NFL/CFB coverage ends before Dec 3; absence of fresh evidence does not establish stability.

## Calibration refits/preregs

Four game-line fits through Dec 3 are frozen in `7f8714c54`, before Dec 4 games; no same-data promotion. NBA/NFL prop populations are unchanged from the Dec 2 freeze (229 / 48 and 492 / 18 sides / games), and no authenticated new CFB replay was located, so those are not refrozen. After the game-line freeze, a separate, deliberately exploratory CBB refit used the newly available Dec 3 shadow inputs; its one-date sample and unaudited identity/custody make it especially fragile. Exact weights and source hashes: [freeze](frozen_refits.json), [protocol](CALIBRATION_PREREG.md).

| Cell | Frozen weight | Training sides / games |
|---|---:|---:|
| nba / SPREAD | 0.00 | 17713 / 270 |
| nba / TOTAL | 0.00 | 15655 / 270 |
| nhl / SPREAD | 0.11 | 2096 / 262 |
| nhl / TOTAL | 0.76 | 4716 / 262 |

The separate CBB set was frozen in `6528ecf02`, clarified in `7eaa83b6b` and `940288258`, before Dec 4 play. The latter fixes a positive bid, maximum 10¢ width and minimum one-contract ask-size requirement for the future cohort after the exposed quote-quality audit. It uses only Dec 3 matched shadow inputs, not the closed earlier sample. [CBB freeze](frozen_cbb_refits.json), [CBB protocol](CALIBRATION_CBB_PREREG.md). It has zero post-freeze games as of this report, three cells × two endpoints, Holm within six and a nine-set multiplier; its own forward gate is 100 games / 30 dates. These are weak exploratory one-day candidates, not live recommendations.

| One-date CBB cell | Frozen weight | Training sides / games / dates |
|---|---:|---:|
| cbb / spread | 1.00 | 283 / 22 / 1 |
| cbb / total | 1.00 | 361 / 22 / 1 |
| cbb / winner | 0.27 | 43 / 22 / 1 |

These are exposed training reliabilities grouped by the before probability, not forward performance. The current game-line cells use ask as before; unchanged prop/college rows retain the prior freeze. n and means refer to the same sides within each row. [Current reliability](reliability.json); [unchanged Dec 2 reliability](../nightly_deep_2026-12-02/reliability.json).

| Cell | Before bucket | n | Before mean | Refit mean | Observed hit |
|---|---:|---:|---:|---:|---:|
| nba / SPREAD | 0.00–0.50 | 8723 | 0.2250 | 0.2250 | 0.2206 |
| nba / SPREAD | 0.50–0.75 | 3796 | 0.6216 | 0.6216 | 0.6172 |
| nba / SPREAD | 0.75–0.90 | 2115 | 0.8252 | 0.8252 | 0.8118 |
| nba / SPREAD | 0.90–1.00 | 3079 | 0.9546 | 0.9546 | 0.9331 |
| nba / TOTAL | 0.00–0.50 | 7704 | 0.2334 | 0.2334 | 0.2230 |
| nba / TOTAL | 0.50–0.75 | 3144 | 0.6268 | 0.6268 | 0.6304 |
| nba / TOTAL | 0.75–0.90 | 2587 | 0.8260 | 0.8260 | 0.8094 |
| nba / TOTAL | 0.90–1.00 | 2220 | 0.9341 | 0.9341 | 0.9167 |
| nhl / SPREAD | 0.00–0.50 | 1044 | 0.2495 | 0.2497 | 0.2347 |
| nhl / SPREAD | 0.50–0.75 | 416 | 0.6637 | 0.6621 | 0.6587 |
| nhl / SPREAD | 0.75–0.90 | 569 | 0.8141 | 0.8126 | 0.8243 |
| nhl / SPREAD | 0.90–1.00 | 67 | 0.9216 | 0.9188 | 0.8955 |
| nhl / TOTAL | 0.00–0.50 | 2284 | 0.2012 | 0.1962 | 0.1926 |
| nhl / TOTAL | 0.50–0.75 | 737 | 0.5958 | 0.5883 | 0.5780 |
| nhl / TOTAL | 0.75–0.90 | 846 | 0.8220 | 0.8134 | 0.8085 |
| nhl / TOTAL | 0.90–1.00 | 849 | 0.9629 | 0.9561 | 0.9517 |
| cbb / spread (one-date) | 0.00–0.50 | 201 | 0.2465 | 0.1905 | 0.1194 |
| cbb / spread (one-date) | 0.50–0.75 | 51 | 0.5610 | 0.4779 | 0.3137 |
| cbb / spread (one-date) | 0.75–0.90 | 9 | 0.8067 | 0.6375 | 0.4444 |
| cbb / spread (one-date) | 0.90–1.00 | 22 | 0.9650 | 0.5708 | 0.5000 |
| cbb / total (one-date) | 0.00–0.50 | 115 | 0.2931 | 0.2159 | 0.1826 |
| cbb / total (one-date) | 0.50–0.75 | 69 | 0.5799 | 0.5209 | 0.6957 |
| cbb / total (one-date) | 0.75–0.90 | 43 | 0.8286 | 0.7122 | 0.9535 |
| cbb / total (one-date) | 0.90–1.00 | 134 | 0.9735 | 0.7396 | 0.7388 |
| cbb / winner (one-date) | 0.00–0.50 | 17 | 0.3259 | 0.3082 | 0.4706 |
| cbb / winner (one-date) | 0.50–0.75 | 21 | 0.5924 | 0.5920 | 0.4762 |
| cbb / winner (one-date) | 0.75–0.90 | 4 | 0.8450 | 0.8325 | 0.5000 |
| cbb / winner (one-date) | 0.90–1.00 | 1 | 0.9900 | 0.9900 | 1.0000 |
| cbb / spread (prior freeze) | 0.00–0.50 | 10439 | 0.2031 | 0.2034 | 0.1824 |
| cbb / spread (prior freeze) | 0.50–0.75 | 2124 | 0.6039 | 0.5983 | 0.5654 |
| cbb / spread (prior freeze) | 0.75–0.90 | 741 | 0.8178 | 0.8081 | 0.7908 |
| cbb / spread (prior freeze) | 0.90–1.00 | 934 | 0.9542 | 0.9448 | 0.9304 |
| cbb / total (prior freeze) | 0.00–0.50 | 9413 | 0.2608 | 0.2614 | 0.2388 |
| cbb / total (prior freeze) | 0.50–0.75 | 4318 | 0.6160 | 0.6093 | 0.5994 |
| cbb / total (prior freeze) | 0.75–0.90 | 2550 | 0.8221 | 0.8123 | 0.7937 |
| cbb / total (prior freeze) | 0.90–1.00 | 2727 | 0.9415 | 0.9302 | 0.9094 |
| cbb / winner (prior freeze) | 0.00–0.50 | 970 | 0.2418 | 0.2418 | 0.2619 |
| cbb / winner (prior freeze) | 0.50–0.75 | 508 | 0.6024 | 0.6024 | 0.5512 |
| cbb / winner (prior freeze) | 0.75–0.90 | 213 | 0.8204 | 0.8204 | 0.7465 |
| cbb / winner (prior freeze) | 0.90–1.00 | 325 | 0.9600 | 0.9600 | 0.9785 |
| cfb / spread (prior freeze) | 0.00–0.50 | 11063 | 0.2323 | 0.2323 | 0.2302 |
| cfb / spread (prior freeze) | 0.50–0.75 | 2516 | 0.6096 | 0.6096 | 0.5910 |
| cfb / spread (prior freeze) | 0.75–0.90 | 818 | 0.8094 | 0.8094 | 0.8117 |
| cfb / spread (prior freeze) | 0.90–1.00 | 131 | 0.9189 | 0.9189 | 0.8855 |
| cfb / total (prior freeze) | 0.00–0.50 | 5331 | 0.2875 | 0.2875 | 0.2782 |
| cfb / total (prior freeze) | 0.50–0.75 | 2468 | 0.6015 | 0.6015 | 0.5823 |
| cfb / total (prior freeze) | 0.75–0.90 | 1420 | 0.8259 | 0.8259 | 0.8007 |
| cfb / total (prior freeze) | 0.90–1.00 | 678 | 0.9250 | 0.9250 | 0.9115 |
| cfb / winner (prior freeze) | 0.00–0.50 | 490 | 0.2671 | 0.2671 | 0.2694 |
| cfb / winner (prior freeze) | 0.50–0.75 | 283 | 0.6194 | 0.6194 | 0.6078 |
| cfb / winner (prior freeze) | 0.75–0.90 | 158 | 0.8168 | 0.8168 | 0.8418 |
| cfb / winner (prior freeze) | 0.90–1.00 | 105 | 0.9477 | 0.9477 | 0.9238 |
| nba / high_prop (prior freeze) | 0.00–0.50 | 81 | 0.2907 | 0.2993 | 0.3086 |
| nba / high_prop (prior freeze) | 0.50–0.75 | 51 | 0.6165 | 0.5993 | 0.6078 |
| nba / high_prop (prior freeze) | 0.75–0.90 | 79 | 0.8410 | 0.8154 | 0.7848 |
| nba / high_prop (prior freeze) | 0.90–1.00 | 18 | 0.9000 | 0.8768 | 0.9444 |
| nfl / high_prop (prior freeze) | 0.00–0.50 | 31 | 0.3906 | 0.4016 | 0.4516 |
| nfl / high_prop (prior freeze) | 0.50–0.75 | 192 | 0.6476 | 0.6431 | 0.6562 |
| nfl / high_prop (prior freeze) | 0.75–0.90 | 241 | 0.8300 | 0.8182 | 0.7967 |
| nfl / high_prop (prior freeze) | 0.90–1.00 | 28 | 0.9000 | 0.8883 | 0.9286 |

**IDEA-235:** all located `graded_complete` correction tickets since Nov 28 are the 54 Dec 1–3 tickets; older tickets have no such correction and are not silently treated as complete. Reproducing Exp 180 on 808 unique ticker-sides / 84 games / 3 dates gives 82.302% hits versus 79.693% `cal_cap` and 81.202% earliest recorded side ask. Here `cal_cap=min(cal_use, side ask)` and `cal` is the saved `cal_p`/`p_adj`, not a new served calibration. Hit minus cap is +2.609 percentage points with a three-date percentile interval [+2.133, +4.082]; only three dates make that interval unstable. On Dec 3 alone, 389 sides / 39 games have hit minus cap +2.876 points, game CI [-1.994, +8.551]; the required late CI does not exclude zero. No refit recommendation or promotion follows. [Complete family × band date-cluster results](ticket_results.json).

| IDEA-235 family | Sides / dates | Hit − cal_cap [date CI] | Hit − saved cal [date CI] | Hit − ask [date CI] |
|---|---:|---:|---:|---:|
| None / KXNBA3PT | 10 / 1 | +0.0592 — | +0.0578 — | +0.0560 — |
| None / KXNBAAST | 5 / 1 | +0.2545 — | +0.2526 — | +0.2500 — |
| None / KXNBAPTS | 4 / 1 | -0.5118 — | -0.5167 — | -0.5150 — |
| None / KXNBAREB | 17 / 1 | +0.0982 — | +0.0976 — | +0.0959 — |
| None / KXNHLPTS | 13 / 1 | +0.0395 — | +0.0384 — | +0.0231 — |
| cbb / KXNCAAMBML | 15 / 2 | -0.0330 [-0.20188, +0.07965] | -0.0974 [-0.27995, +0.02428] | -0.0453 [-0.22333, +0.07333] |
| cbb / KXNCAAMBSPREAD | 70 / 2 | +0.0264 [-0.01548, +0.13882] | -0.0010 [-0.03373, +0.08674] | -0.0006 [-0.05098, +0.13474] |
| cbb / KXNCAAMBTOTAL | 121 / 2 | +0.0147 [-0.11597, +0.12726] | -0.0079 [-0.13497, +0.10160] | -0.0001 [-0.13661, +0.11754] |
| nba / KXNBA3PT | 97 / 2 | +0.0700 [+0.06112, +0.07457] | +0.0668 [+0.05489, +0.08991] | +0.0597 [+0.04303, +0.06828] |
| nba / KXNBAAST | 102 / 2 | +0.0554 [-0.05827, +0.08670] | +0.0532 [-0.02745, +0.07543] | +0.0466 [-0.07682, +0.08050] |
| nba / KXNBAPTS | 95 / 2 | +0.0062 [-0.01078, +0.01617] | -0.0054 [-0.01891, +0.01770] | -0.0037 [-0.02743, +0.01017] |
| nba / KXNBAREB | 89 / 2 | -0.0715 [-0.10669, -0.05072] | -0.0778 [-0.08906, -0.07121] | -0.0853 [-0.12606, -0.06125] |
| nhl / KXNHLPTS | 170 / 2 | +0.0546 [+0.04592, +0.05611] | +0.0360 [+0.01592, +0.03964] | +0.0314 [+0.02923, +0.03181] |

| IDEA-235 saved-cal band | Sides / dates | Hit − cal_cap [date CI] | Hit − saved cal [date CI] | Hit − ask [date CI] |
|---|---:|---:|---:|---:|
| .70-.75 | 86 / 2 | +0.0097 [+0.00861, +0.01143] | -0.0197 [-0.02299, -0.01753] | -0.0005 [-0.00769, +0.01059] |
| .75-.80 | 119 / 2 | +0.0016 [-0.01516, +0.03878] | -0.0158 [-0.02503, +0.00478] | -0.0176 [-0.04293, +0.03838] |
| .80-.85 | 187 / 2 | +0.0503 [+0.03694, +0.09935] | +0.0547 [+0.04934, +0.07450] | +0.0348 [+0.02163, +0.08300] |
| <.70 | 101 / 2 | +0.0477 [+0.03168, +0.08385] | +0.0347 [+0.01371, +0.08225] | +0.0422 [+0.02800, +0.07419] |
| >=.85 | 315 / 3 | +0.0185 [-0.03328, +0.06068] | -0.0004 [-0.03427, +0.04322] | +0.0009 [-0.03444, +0.03361] |

For clarity, raw saved `cal_p` and the builder’s `cal_use` differ: overall hit minus `cal_use` is +1.516 percentage points. The complete family-by-band table and all date intervals remain in the JSON.

Isotonic was fit on Dec 1–2 (419 sides) and checked on Dec 3 (389). For saved calibrated p, late Brier 0.12741 → 0.12752, log loss 0.41721 → 0.41605; this is an exposed one-date check. The ask-only late Brier is 0.12811 → 0.12824 and log loss 0.41809 → 0.42900. [Exact isotonic results](ticket_results.json).

| Dec 3 saved-cal bucket | n | Before mean | Isotonic mean | Hit |
|---|---:|---:|---:|---:|
| 0.70–0.75 | 52 | 0.7291 | 0.7221 | 0.7115 |
| 0.75–0.80 | 82 | 0.7811 | 0.7661 | 0.7561 |
| 0.80–0.85 | 147 | 0.8282 | 0.8609 | 0.8776 |
| 0.85–0.90 | 79 | 0.8642 | 0.8848 | 0.9241 |
| 0.90–1.00 | 29 | 0.9331 | 0.9358 | 0.9310 |

## Experiment

The goalie-out regime study was preregistered in `d32c1147e` and its outcome-only pricing specification in `c519971de`, before factor scoring. Training uses 2023–24/2024–25; 2025–26 is chronological validation, 2026–27 the final historical check. All Kalshi comparisons are already exposed. Situation-code intervals are carried at most 30 seconds and score-aware opportunities are based on observed PBP events. The study estimates team history, not a coach causal effect; coach identities were not authenticated; delayed penalties and sparse event timing can resemble deliberate pulls. Historical games were fetched from the official NHL API one worker at ≥0.65 seconds, and the feature histories exclude the target and all same-date or later games. [Protocol](EXPERIMENT_PREREG.md), [addendum](EXPERIMENT_PREREG_ADDENDUM.md), [coverage and results](experiment_results.json).

Coverage: 4395 parsed final regular-season games; seasons {'2023': 1312, '2024': 1312, '2025': 1312, '2026': 459}; usable prior-history feature games {'2023': 1146, '2024': 1302, '2025': 1302, '2026': 459}; 0 parse errors and 6 invalid late-event states. Missing/incomplete event intervals limit the opportunity denominator.

| Market | Training games | Validation games | Final-year priced sides / games / dates | Model − ask Brier [date CI] | Model − ask LL [date CI] | Fee-inclusive selected ROI (n) |
|---|---:|---:|---:|---:|---:|---:|
| spread | 2448 | 1302 | 262 / 262 / 36 | +0.00154 [-0.00716, +0.01082] | +0.00420 [-0.01487, +0.02508] | 29.66% (34) |
| total | 2448 | 1302 | 262 / 262 / 36 | +0.00107 [-0.00619, +0.00864] | +0.00257 [-0.01207, +0.01798] | 0.63% (62) |

| Outcome-only model − no-factor baseline | Sides / games / dates | Brier [date CI] | Log loss [date CI] |
|---|---:|---:|---:|
| spread / 2025–26 fixed line | 1302 / 1302 / 167 | +0.00149 [-0.00181, +0.00484] | +0.00252 [-0.00486, +0.01007] |
| spread / 2026–27 fixed line | 459 / 459 / 64 | -0.00855 [-0.01405, -0.00305] | -0.01894 [-0.03131, -0.00656] |
| spread / 2026–27 nearest-mid priced | 262 / 262 / 36 | -0.01239 [-0.01939, -0.00507] | -0.02764 [-0.04349, -0.01073] |
| total / 2025–26 fixed line | 1302 / 1302 / 167 | -0.00011 [-0.00130, +0.00104] | -0.00022 [-0.00272, +0.00217] |
| total / 2026–27 fixed line | 459 / 459 / 64 | -0.00215 [-0.00418, -0.00014] | -0.00447 [-0.00871, -0.00028] |
| total / 2026–27 nearest-mid priced | 262 / 262 / 36 | -0.00176 [-0.00443, +0.00097] | -0.00365 [-0.00918, +0.00201] |

The fixed-line validation and final-year results are on all feature-eligible games, while the nearest-midpoint price comparison is a different selected subset. Baseline-comparison intervals are descriptive and were not part of the 12-test Holm family. Neither model beat the ask with an interval excluding zero. Both price-comparison Brier tests have Holm-adjusted p=1. The fixed hypothetical trades have these date-cluster 95% ROI intervals:

- spread: 34 trades / 20 dates, 16 wins, ROI 29.66%, date CI [-24.13%, 79.70%].
- total: 62 trades / 27 dates, 35 wins, ROI 0.63%, date CI [-20.50%, 19.17%].

The price comparisons use the outcome-only model, not an offset-to-ask fit; no suitable 2023–25 priced training set was located for the latter. Predictions and precise quote times are in [priced cases](nhl_predictions.json). Bootstrap intervals condition on the fitted coefficients. The predeclared 12-test Holm family and exact raw and adjusted p-values are in the results; coefficient uncertainty uses a 10,000-draw one-step date/game cluster bootstrap rather than the specified full refit bootstrap, so corrected coefficient significance is exploratory. Fee ROI assumes a hypothetical YES trade when q ≥ ask + 0.04; recorded asks do not establish execution. No historical result can be promoted.

| Outcome coefficient | Train log-odds / training SD [date CI] | 2025–26 descriptive log-odds / training SD [date CI] |
|---|---:|---:|
| spread / pull_time | +0.2006 [-0.02339, +0.42411] | -0.1625 [-0.46383, +0.12827] |
| spread / pull_two | +0.0635 [-0.01740, +0.14144] | +0.1598 [+0.02707, +0.29063] |
| spread / own_EN_against | +0.0502 [-0.01809, +0.11899] | -0.1785 [-0.30815, -0.05000] |
| spread / opp_EN_for | -0.1456 [-0.87489, +0.57711] | -0.2140 [-1.14231, +0.68705] |
| spread / pull_time_x_opp_EN_for | -0.0823 [-0.84026, +0.68218] | +0.0636 [-0.86494, +1.02186] |
| total / pull_time | +0.0362 [-0.22028, +0.30104] | -0.4562 [-0.83707, -0.09626] |
| total / pull_two | +0.0574 [-0.02076, +0.13824] | -0.0684 [-0.18927, +0.05562] |
| total / own_EN_against | -0.0128 [-0.08114, +0.05499] | -0.1180 [-0.25401, +0.02094] |
| total / opp_EN_for | +0.2976 [-0.51830, +1.13284] | -1.1001 [-2.27597, +0.01908] |
| total / pull_time_x_opp_EN_for | -0.3538 [-1.25064, +0.52191] | +1.2325 [+0.06098, +2.45470] |

Conditional on a one-goal lead at 17:00 in training: 338 of 792 leaders eventually won by at least two (42.68%). This conditions on future game state and is not a pregame selection; descriptive factor coefficients and intervals are in the result JSON.

Conditional on a one-goal lead at 17:00 in validation: 191 of 455 leaders eventually won by at least two (41.98%). This conditions on future game state and is not a pregame selection; descriptive factor coefficients and intervals are in the result JSON.

Conditional on a one-goal lead at 17:00 in final_2026: 65 of 165 leaders eventually won by at least two (39.39%). This conditions on future game state and is not a pregame selection; descriptive factor coefficients and intervals are in the result JSON.

| Conditional leader-at-17:00 coefficient | Training estimate [date CI] | 2025–26 descriptive estimate [date CI] |
|---|---:|---:|
| pull_time | +0.0197 [-0.20243, +0.24675] | -0.0620 [-0.31030, +0.19178] |
| pull_two | +0.0804 [-0.07719, +0.23436] | +0.1446 [-0.08749, +0.37411] |
| own_EN_against | +0.0522 [-0.09171, +0.19511] | +0.0825 [-0.14718, +0.29924] |
| opp_EN_for | +0.0783 [-0.55445, +0.73416] | +0.1027 [-0.42824, +0.62129] |
| pull_time_x_opp_EN_for | -0.2061 [-0.88422, +0.45181] | -0.1980 [-0.75887, +0.39388] |

A first unscored Dec 4 paper capture covers one upcoming game, 12 sized YES quotes (4 spread and 8 total). The frozen forecast was created 2026-12-04 01:57:38 AM PT and the quotes were obtained afterward, 2026-12-04 01:58:16 AM PT–2026-12-04 01:58:26 AM PT; the game starts 2026-12-04 04:00:00 PM PT. Local hashes and chronology passed [verification](forward_verification.json); prior-source completeness and receipt/settlement custody remain to be independently audited. There are 0 settled forward games / 0 dates so far. Later pre-tip snapshots can be appended for the preregistered T−60 rule; no result was read.

No daemon, order, RFQ, or live config change was made. The training-only coefficients were frozen in `b5b5ef2c7` at 01:55:48 PT, before Dec 4 play; the capture script was subsequently corrected for ticker aliases and repeat snapshots in `517523289` and `228446cc8`. [Capture instructions](FORWARD_CAPTURE.md) describe how to retain hashes and sized asks. They require additional pregame data-custody validation; qualifying forward forecasts must be issued before observing the quote, have sized exact-side quotes and final native settlements, and satisfy the preregistered 100-game / 30-date and corrected loss gates.

The shared scoreboard and look ledger had another bot’s uncommitted modifications, so the proposed [scoreboard paragraph](scoreboard_append.txt) and [look-ledger entries](look_append.txt) are isolated here rather than committed over those changes. The [idea backlog](../codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md) and [negative-results registry](../NEGATIVE_RESULTS.md) were appended in `bb2593abb` and `378267b17`. Tests: `tests/test_alt_ladder.py`, `tests/test_serve_cap.py`, and three NHL parser, capture and bootstrap tests: 18 passed. No bets, RFQs, spend, Firecrawl, pushes, daemon changes or database writes.

COMMITS: d32c1147e, 7f8714c54, c519971de, c7f923fc5, 6528ecf02, 7eaa83b6b, c98ad6369, 940288258, b5b5ef2c7, 517523289, 378267b17, bb2593abb, 228446cc8, 4bd9546a0

NIGHTLY_SUMMARY: promoted=none; rolled_back=none; flagged=NBA reconstructed totals, one-date NBA points and 3PT quote logger, stale CBB and CFB replay, NFL fitted prop blend; key_learning=Dec 3 tickets lost $31.4636 across 30 final settlements while 389 unique graded sides hit 84.32%; confidence=moderate
