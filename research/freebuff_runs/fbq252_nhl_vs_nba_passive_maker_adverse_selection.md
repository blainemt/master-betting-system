# FBQ-252 — NHL vs NBA passive-maker adverse-selection regime split

**Verdict: NO EDGE** (gate not certifiable: see Gate). Generated 2026-12-23T08:00:24+00:00.

Research only. `data/odds_hist.db` opened read-only (`?mode=ro`); no writes, no bets, no RFQs, no secrets. All artifacts in `research/freebuff_runs/`.

## Bottom line

- Pre-specified regime (NHL+NFL, p0 in [0.40,0.75], bottom-50% predicted toxicity, non-late window T1-T3), F2 2025-26: n_fill(1c)=1,136 on 7,220 matched quotes; maker ROI -12.10% (CI [-18.14%, -5.42%]), taker ROI on same fills -15.23%. Maker beats taker by +3.13pp, but that gap is mechanical (1c limit + fee gap on identical fills).
- Adverse-selection markout (spec net = fee savings + conditional markout) for the same NHL+NFL band, non-late quotes: fee savings +1.00c + cond markout -1.35c = net -0.35c (date CI [-0.43, -0.28]). Net is negative: NO EDGE condition in the spec is met.
- Sport split: NHL net is closest to zero (-0.04c to -0.22c across bands with n>=100) but still negative in every band. NBA and NFL are clearly negative.
- Replication: this pipeline reproduces FBQ-217 early->late markouts exactly (NBA 5,061 pairs / -2.20c; NHL 2,786 / -1.19c; NFL 7,186 / -1.48c).

## Replication of FBQ-217 (early->late, p0 in [0.45,0.80], raw implied, off 1c)

| sport | pairs (this) | pairs (FBQ-217) | fill (this) | fill (FBQ-217) | cond markout c (this) | cond markout c (FBQ-217) |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 5,061 | 5,061 | 0.3233 | 0.3233 | -2.202 | -2.202 |
| NHL | 2,786 | 2,786 | 0.1371 | 0.1371 | -1.188 | -1.188 |
| NFL | 7,186 | 7,186 | 0.1980 | 0.1980 | -1.485 | -1.485 |

## Data and split

- Early->late pairs: **21,842** (both sides, per line); matched to settled outcomes: **19,202**. Pair construction and definitions are identical to FBQ-217 (raw implied, mean across books per snapshot, early = latest snapshot >360 min, mid = 60-360 min, late = latest pre-tip snapshot <60 min).
- Outcomes: `fs_parlay_legs.parquet` (read-only), matched on ET date + normalized player + market + line; YES = over, verified (0 mismatches vs actual>line). Nov 28-29 excluded.
- Season counts (pairs by season):

| sport | season | pairs |
|---|---|---:|
| NBA | 2024-25 | 1,970 |
| NBA | 2025-26 | 4,660 |
| NFL | 2024-25 | 266 |
| NFL | 2025-26 | 11,560 |
| NHL | 2024-25 | 676 |
| NHL | 2025-26 | 1,168 |
| NHL | 2026-27 | 1,542 |

**Deviation from the spec's fold design.** The constructed panel has zero early->late pairs for 2023-24 (odds_hist has zero multi-snapshot NHL events that season and only 12 NBA / 25 NFL multi-snapshot events). F1 (train 2023-24 -> test 2024-25) therefore has **zero training pairs** and the toxicity predictor is **not estimable** for F1. 2024-25 is reported descriptively (zero-refit, unfiltered). F2 (train 2024-25 -> test 2025-26) is the only estimable predictor fold. 2026-27 has NHL quotes but no outcomes (fs_parlay_legs ends 2026-04-16), so it is markout-only.

## Adverse selection by sport x band (all quotes, off 1c)

| sport | p0 band | n pairs | tox rate | fill | cond markout c [date CI] | fee savings c | net c (spec) | P(net<=0) |
|---|---|---:|---:|---:|---|---:|---:|---:|
| NBA | [0.35,0.50) | 1,508 | 0.130 | 0.248 | -1.78 [-2.02, -1.55] | +1.00 | -0.78 | 1.000 |
| NBA | [0.50,0.65) | 4,131 | 0.197 | 0.340 | -2.15 [-2.32, -1.97] | +1.00 | -1.15 | 1.000 |
| NBA | [0.65,0.80) | 728 | 0.170 | 0.313 | -2.87 [-3.84, -2.01] | +1.00 | -1.87 | 1.000 |
| NBA | [0.80,0.95) | 11 | 0.273 | — | insufficient (n<20) | — | — | — |
| NHL | [0.35,0.50) | 1,216 | 0.038 | 0.111 | -1.08 [-1.20, -0.94] | +1.00 | -0.08 | 0.860 |
| NHL | [0.50,0.65) | 1,916 | 0.048 | 0.140 | -1.22 [-1.41, -1.05] | +1.00 | -0.22 | 0.997 |
| NHL | [0.65,0.80) | 253 | 0.024 | 0.103 | -1.04 [-1.44, -0.68] | +1.00 | -0.04 | 0.606 |
| NHL | [0.80,0.95) | 1 | 0.000 | — | insufficient (n<20) | — | — | — |
| NFL | [0.35,0.50) | 1,679 | 0.084 | 0.205 | -1.34 [-1.57, -1.14] | +1.00 | -0.34 | 1.000 |
| NFL | [0.50,0.65) | 9,721 | 0.069 | 0.180 | -1.33 [-1.41, -1.26] | +1.00 | -0.33 | 1.000 |
| NFL | [0.65,0.80) | 377 | 0.191 | 0.355 | -2.35 [-3.07, -1.68] | +1.00 | -1.35 | 1.000 |
| NFL | [0.80,0.95) | 6 | 0.667 | — | insufficient (n<20) | — | — | — |

Adverse selection by sport x time-to-tip bucket (entry snapshot, off 1c):

| sport | tip bucket | n pairs | fill | cond markout c | net c |
|---|---|---:|---:|---:|---:|
| NBA | T1_120-360 | 672 | 0.289 | -2.32 | -1.32 |
| NBA | T2_360-720 | 5,548 | 0.307 | -2.06 | -1.07 |
| NBA | T3_720+ | 410 | 0.361 | -2.73 | -1.73 |
| NHL | T2_360-720 | 3,374 | 0.126 | -1.14 | -0.14 |
| NHL | T3_720+ | 12 | 0.250 | -4.22 | -3.22 |
| NFL | T1_120-360 | 4,116 | 0.174 | -1.23 | -0.24 |
| NFL | T2_360-720 | 4,034 | 0.174 | -1.45 | -0.45 |
| NFL | T3_720+ | 3,676 | 0.221 | -1.51 | -0.51 |

Net = fee savings + conditional markout (spec formula). Fee savings = taker fee at p0 minus maker fee at p0-1c (exact Kalshi schedule). Mid-prob 1c fee gap is 1c at all bands 0.35-0.80 (see FBQ-217 fee table).

## Season-split realized outcomes (zero-refit, unfiltered; matched quotes)

| season | sport | band | n matched | fill | maker ROI (fills) [date CI] | taker ROI same fills | taker ROI all matched (unselected) | cond markout c |
|---|---|---|---:|---:|---|---:|---:|---:|
| 2024-25 | NBA | all_bands | 1,916 | 0.296 | -12.58% [-20.90%, -3.59%] | -15.62% | -9.83% | -1.84 |
| 2024-25 | NBA | p0.40-0.75 | 1,861 | 0.300 | -12.80% [-21.31%, -3.71%] | -15.85% | -9.41% | -1.86 |
| 2024-25 | NHL | all_bands | 666 | 0.057 | -3.65% [-31.63%, +24.22%] | -7.06% | -9.66% | -1.21 |
| 2024-25 | NHL | p0.40-0.75 | 658 | 0.058 | -3.65% [-31.63%, +24.22%] | -7.06% | -9.39% | -1.21 |
| 2024-25 | NFL | all_bands | 260 | 0.238 | -12.23% [-34.07%, -6.00%] | -15.28% | -9.73% | -1.82 |
| 2024-25 | NFL | p0.40-0.75 | 245 | 0.245 | -12.31% [-45.22%, -2.98%] | -15.38% | -9.39% | -1.77 |
| 2025-26 | NBA | all_bands | 4,462 | 0.313 | -17.35% [-22.23%, -12.65%] | -20.25% | -9.83% | -2.25 |
| 2025-26 | NBA | p0.40-0.75 | 3,927 | 0.321 | -16.99% [-21.90%, -12.29%] | -19.81% | -9.11% | -2.36 |
| 2025-26 | NHL | all_bands | 1,134 | 0.090 | +1.12% [-15.65%, +19.13%] | -2.54% | -9.74% | -1.29 |
| 2025-26 | NHL | p0.40-0.75 | 1,131 | 0.089 | +0.01% [-16.91%, +17.32%] | -3.59% | -9.88% | -1.29 |
| 2025-26 | NFL | all_bands | 10,764 | 0.189 | -11.74% [-18.25%, -5.19%] | -14.88% | -9.67% | -1.39 |
| 2025-26 | NFL | p0.40-0.75 | 10,571 | 0.188 | -11.71% [-18.04%, -5.48%] | -14.84% | -9.68% | -1.38 |

Taker ROI on the full matched set is about -9.7%: raw implied p0 carries the vig, so the taker baseline is negative. Taker ROI on the maker's fills is worse than on all quotes, which is realized adverse selection. NHL fills are too few (about 40-100 per season) for tight CIs.

## Toxicity predictor (FBQ-218-style, logistic regression, trained per sport on training seasons only)

Label: close-minus-open no-vig prob < -0.02. Features: entry-snapshot p0, no-vig p0, cross-book n, std, range, sharp-vs-soft gap (BetOnline/Bovada vs DK/FD/BetMGM), prior line velocity (NaN if no earlier snapshot), mtt, line, market dummies. Deciles use training-score cut-points (zero-refit).

| sport | fold | estimable | n train | train pos | n test | test AUC | note |
|---|---|---|---:|---:|---:|---:|---|
| NBA | F1 | False | 0 | 0 | 1,970 | NA | no training pairs in 2023-24 |
| NBA | F2 | True | 1,970 | 309 | 4,660 | +0.569 | ok |
| NHL | F1 | False | 0 | 0 | 676 | NA | no training pairs in 2023-24 |
| NHL | F2 | True | 676 | 14 | 1,168 | +0.534 | ok |
| NFL | F1 | False | 0 | 0 | 266 | NA | no training pairs in 2023-24 |
| NFL | F2 | True | 266 | 29 | 11,560 | +0.590 | ok |

AUCs are near 0.5-0.6 and training positives are few (NHL 14, NFL 29): the predictor has little signal in this sample.

## Cancel-top-x% filter (F2 only; train-threshold cut; maker off 1c; matched fills)

| sports | cancel top | n base fills | n kept | maker ROI base | maker ROI kept | delta ROI [date CI] | markout base c | markout kept c |
|---|---:|---:|---:|---:|---:|---|---:|---:|
| NBA | 30% | 1,397 | 768 | -17.35% | -21.49% | -4.15pp [-8.13, +0.07] | -2.25 | -1.96 |
| NBA | 50% | 1,397 | 533 | -17.35% | -24.06% | -6.71pp [-12.70, -0.73] | -2.25 | -1.86 |
| NBA | 70% | 1,397 | 348 | -17.35% | -20.27% | -2.92pp [-13.28, +6.46] | -2.25 | -1.78 |
| NHL | 30% | 102 | 71 | +1.12% | +4.57% | +3.45pp [-7.41, +15.90] | -1.29 | -1.19 |
| NHL | 50% | 102 | 49 | +1.12% | -10.81% | -11.93pp [-30.35, +8.05] | -1.29 | -1.23 |
| NHL | 70% | 102 | 36 | +1.12% | -16.87% | -17.98pp [-37.41, +4.19] | -1.29 | -1.27 |
| NFL | 30% | 2,033 | 1,503 | -11.74% | -10.80% | +0.94pp [-1.53, +3.81] | -1.39 | -1.22 |
| NFL | 50% | 2,033 | 1,095 | -11.74% | -11.98% | -0.24pp [-3.56, +3.30] | -1.39 | -1.16 |
| NFL | 70% | 2,033 | 758 | -11.74% | -14.38% | -2.63pp [-8.31, +3.31] | -1.39 | -1.14 |
| NHL+NFL | 30% | 2,135 | 1,574 | -11.14% | -10.10% | +1.04pp [-1.23, +3.82] | -1.39 | -1.22 |
| NHL+NFL | 50% | 2,135 | 1,144 | -11.14% | -11.93% | -0.79pp [-3.89, +2.64] | -1.39 | -1.16 |
| NHL+NFL | 70% | 2,135 | 794 | -11.14% | -14.49% | -3.35pp [-9.14, +2.17] | -1.39 | -1.15 |

Filtering improves markout for NBA and NHL but does not reliably improve realized maker ROI (every delta CI includes zero except NBA cancel-50%, which is negative). F1 filter results are absent because F1 is not estimable.

## Cell-level gate candidates (sport x band x tox decile, off 1c and 2c, F2)

- Eligible F2 cells (n_fill>=20, offsets 1c and 2c): 55. Cells with positive maker ROI, maker-minus-taker CI>0 (date & game), BH q<=0.05: **3**.
  - NFL [0.35,0.50) decile 7 off 1c: n_fill=112, maker ROI +2.33%, diff CI date [+3.40%, +5.48%], BH q=0.0010
  - NFL [0.35,0.50) decile 6 off 1c: n_fill=39, maker ROI +2.23%, diff CI date [+3.12%, +5.57%], BH q=0.0010
  - NFL [0.35,0.50) decile 9 off 2c: n_fill=28, maker ROI +2.00%, diff CI date [+3.89%, +8.75%], BH q=0.0010
- Three NFL cells pass in F2 with maker ROI about +2% (see list). They are the strongest candidates but are post-hoc picks from the only estimable fold (F2), selected among 148 total cell records (148 in F2). They have no F1 replication and are not a deployable rule.
- Maker-minus-taker CI > 0 is largely mechanical: 1c limit + fee gap apply to identical fills, so the test does not isolate adverse selection.

## Forward checks

- Dec 2026 real-ask legs, taker only, zero-refit, NBA: n=6,743 (2026-12-01..2026-12-16), taker ROI -2.89% CI [-4.22%, -1.34%]. Maker not evaluated (no early/late quotes).
- Dec 2026 real-ask legs, taker only, zero-refit, NHL: n=958 (2026-10-28..2026-12-11), taker ROI -0.96% CI [-4.60%, +1.82%]. Maker not evaluated (no early/late quotes).
- 2026-27 NHL quotes: 1,542 pairs, markout only (no outcomes available).

## Gate and verdict

- **EDGE** requires a sport x band x decile cell with positive OOS maker ROI and a maker-vs-taker CI >0 (date and game), BH q<=0.05, in both F1 and F2. F1 is not estimable, so no cell can pass the two-fold gate. Result: **not met**.
- **DEPLOYABLE FIX** requires a verified sport-by-sport table showing maker-viable vs taker-only regimes. The table above is delivered. No sport x band has a positive net advantage with a CI above zero.
- **NO EDGE** condition (low-tox NHL/NFL mid-prob maker quotes net negative on markout + fee gap): met. The pre-specified regime net is negative, and the maker ROI level is negative (-12.1%).
- Verdict: **NO EDGE**. Caveat: NHL is the only sport whose net is near zero, with very few fills (fill rate 6-14%, about 40-100 fills per season).

## Limitations

- Early->late pairs exist only for 2024-25 and later seasons; the spec's F1 training season 2023-24 yields zero pairs, so F1 toxicity predictor is not estimable.
- Pairs require a quote >360 min (or 60-360 min) before tip and a pre-tip quote; ~1,180 of 1,298 NBA events are single-snapshot, so the panel covers a minority of games.
- NHL outcome join covers ~53% of pairs (2026-27 has no outcomes); NBA ~96%, NFL ~93%.
- Fill is a proxy (fill iff closing raw prob <= limit); no order-book queue or fill-time model.
- Reference price p0 is the raw implied probability (includes vig) per FBQ-217; taker cost is therefore a lower bound on true ask cost.
- Toxicity features omit total/spread regime (not joined to prop quotes); prior line velocity is NaN for entries with no earlier snapshot.
- Late-scratch / injury steam is not modeled (no injury timestamps joined); tip-bucket T0 (60-120 min) is the only late-window proxy.
- NCAAB has no prop or early/late quotes in odds_hist.db prop_lines; it is excluded from the markout decomposition.
- Multi-snapshot coverage in odds_hist.db: about 9% of NBA events (119 of 1,298) and about 26% of NHL events (100 of 389).
- Entry p0 is raw implied (includes vig). The maker and taker reference prices are approximations, not executable asks.
- Filter AUCs are low. The F2 cell-level candidates are selected post hoc and carry selection bias.

## Artifacts

- `fbq252_build_panel.py` (pair construction, read-only SQLite, outcome join)
- `fbq252_analysis.py` (markout decomposition, toxicity models, cancel filters, cell gate, regime, season split)
- `fbq252_report.py` (renders this file and the 5-line summary from the JSON)
- `fbq252_nhl_vs_nba_passive_maker_adverse_selection.json` (all metrics, CIs, cells, multiplicity)
- `fbq252_work/pairs_all.parquet` (~1.3 MB pair panel; no large prediction dumps were written)
- Bootstrap B=1000, seed 20261222; date and gid cluster bootstraps; BH and Holm across cell tests.

