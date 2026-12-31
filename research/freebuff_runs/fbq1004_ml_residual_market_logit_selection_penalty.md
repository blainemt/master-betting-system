# FBQ-1004: Residual-over-market-logit network with a penalty for large disagreements

Generated: 2026-12-31T05:42:49Z. Research only; no bets, no trading APIs, no live changes, no SQLite writes.

## Verdict and strongest counterargument

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: moderate-high for NO EDGE on the evaluated panels; B1_market_close is unavailable locally, so EDGE could not be fully certified even if every available check passed.
- **Strongest counterargument first:** Zero residual may remain optimal: the available pregame features and market microstructure may add nothing to the price, and exact taker fees plus spread exceed any remaining calibration gain.
- **Decision rule result:** fee-adjusted ROI/CI and/or calibration-vs-mid gate fails.
- **Global multiplicity ledger:** 892 cells; BH q<=0.05: 435; Holm<=0.05: 0; min BH q=0.0049; min Holm=1.0000.
- **EDGE gate status:** B1_market_close is unavailable in the local panels (parent FBQ-977/FBQ-984 audit); Kalshi mid is available on F3 and on kalshi_legs_85_95 via (bid+ask)/2. No EDGE claim is made.

## Data, coverage and guardrails

- **Historical real-vig panel** (`research/gb200_zero_miss/inputs/fs_parlay_legs.parquet`): 313982 rows, seasons ['2023-24', '2024-25', '2025-26'], 590 ET dates, 13662 games; `translated_main_fair` used=0; real-vig sources only ({'consensus_main': 147179, 'book_contract': 98543, 'book_game_contract': 68260}); filter ask>fair and abs(ask-fair)<=0.05; ask>fair share=1.0. By sport|season: {'NBA|2023-24': 49218, 'NBA|2024-25': 50293, 'NBA|2025-26': 47668, 'NCAAB|2024-25': 34316, 'NCAAB|2025-26': 33944, 'NFL|2023-24': 23473, 'NFL|2024-25': 26215, 'NFL|2025-26': 29029, 'NHL|2023-24': 7587, 'NHL|2024-25': 6057, 'NHL|2025-26': 6182}.
- **F3 Dec-2026 panel** (raw `quote_time_log/log/*.parquet` joined to `forward_tracker/results.jsonl`): raw rows=37485, raw dates=20, raw tickers=19101; analysis rows=37437, dates=20, tickers=19053, games=700, date range 2026-12-03..2026-12-27; sports={'NBA': 20217, 'NCAAB': 13368, 'NHL': 3852}; coverage gate (15+ dates, 23k+ legs)=True; ET dates via America/New_York (CoS-064 G2); spread max=0.05.
- **Kalshi high-ask panel** (`kalshi_legs_85_95.csv.gz`): raw rows=49139; analysis rows=43866; by period|sport={'2026-27|NBA': 13101, '2026-27|NCAAB': 13197, '2026-27|NCAAF': 8071, '2026-27|NFL': 5637, '2026-27|NHL': 2151, 'pre-2026-27|NCAAB': 1709}; bid/ask spread filter 0<spread<=0.05; excludes 2026-11-28/29; Kalshi mid=(bid+ask)/2.
- **Real selected-leg panel** (`real_distinct_legs.parquet`, non-holdout only): total rows=9223, holdout rows excluded=663 (never touched), non-holdout=7562, analysis rows=7082, pregame rows=6473, live rows=569; ET dates from start UTC converted to America/New_York; price is recorded side ask; spread not recorded (limitation).
- **PBP feature coverage:** matched F3 NBA rows=4992 on dates {'2026-12-21': 1581, '2026-12-22': 494, '2026-12-23': 1274, '2026-12-25': 250, '2026-12-26': 1393}; local PBP NBA box covers only 2026-12-20..26, so NBA PBP walk-forward tests have 4 usable dates.
- **Odds microstructure coverage:** prop_lines features matched rows={'odds_vig_mean': 147179, 'odds_n_books': 147179, 'odds_line_sd': 147179, 'odds_snapshot_hrs': 147179}.
- **Guardrails:** zero synthetic `translated_main_fair` rows used; exact ceil taker fee = ceil(0.07*p*(1-p)*100)/100; DNP/void excluded; spread<=0.05 enforced where spread exists; ET slate dates only; no Nov 28-29 fitting; no maker-ROI claim; no SGP product ROI claim; read-only SQLite not opened in this run (only derived parquet/CSV/JSONL); no live processes/recorders/:8787/forever2.sh touched; no git commit/push.

## Method

- **Preregistration:** `research/freebuff_runs/fbq1004_preregistration.json` written before scoring. Primary model: per-sport residual MLP over the market logit (`logit(p)=logit(market)+r`, output layer initialized at zero so initial residual is exactly 0; bounded `r=1.5*tanh(raw/1.5)`; hidden=8 tanh; L-BFGS-B maxiter=160). H1 compares `symL2` (0.05*r^2), `asymPos` (0.10*relu(r)^2 + 0.01*relu(-r)^2) and `sparseGate` (soft gate + L1 gate penalty; inference gate<0.5 gives exact r=0 market fallback).
- **Fixed split:** historical rich/common F1 (train 2023-24 -> test 2024-25; NBA/NFL/NHL) and F2 (train through 2024-25 -> test 2025-26; all four sports; NCAAB F1 unavailable). 2026-27 frozen transfer: per-sport historical training -> F3 Dec-2026 and kalshi_legs_85_95 2026-27. F3 Design B expanding folds as secondary. Real selected-leg diagnostic uses non-holdout expanding ET-date folds inside 2026-27.
- **Selection and ROI:** select legs with `p_model - (ask + exact fee) > 0`; profit per contract `y - ask - fee`; ROI = sum(profit)/sum(ask+fee); ET-date- and game-clustered 95% bootstrap CIs (B=1000); price+date(+sport/market)-matched placebo from unselected pool without replacement.
- **H2 distillation:** `gbdtDistill` adds a logit-gap feature from an earlier HistGradientBoostingClassifier trained only on chronological out-of-fold earlier dates (first block gap=0), never on the test period.
- **H3:** 5-seed asymPos ensemble; rank stability (pairwise Spearman residual rank, top-100 overlap, selected-set Jaccard) and abstention when selection agreement < 0.8.
- **Feature discovery:** 10 preregistered candidates (6 PBP NBA prior team features + 4 odds microstructure features) tested add-one in strict WF OOS; every candidate cell included in global BH/Holm.
- **Multiple testing:** global BH and Holm across all ledger cells including all model/fold/metric cells and all feature candidates.

## Primary 2026-27 test: frozen historical -> F3 Dec-2026 Kalshi panel

### Pooled across NBA/NCAAB/NHL (per-sport models)

| model | n | dates | Brier | log-loss | dBrier vs mid [date CI] | dLog-loss vs mid [date CI] | sel n | sel dates | ROI | ROI CI date | ROI CI game | placebo ROI | diff placebo [date CI] |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|---:|---|
| symL2 | 37437 | 20 | 0.1364 | 0.4356 | +0.0006 [+0.0003, +0.0009] | +0.0021 [+0.0012, +0.0033] | 3443 | 20 | -2.1663% | [-4.0361%, -0.7043%] | [-3.8785%, -0.5999%] | -3.6667% | +1.5004% [-1.5343%, +4.3982%] |
| asymPos | 37437 | 20 | 0.1363 | 0.4355 | +0.0006 [+0.0003, +0.0008] | +0.0020 [+0.0012, +0.0031] | 992 | 20 | -3.0153% | [-5.6456%, -0.6982%] | [-6.0794%, +0.0947%] | -1.5985% | -1.4168% [-4.4313%, +1.8077%] |
| sparseGate | 37437 | 20 | 0.1358 | 0.4334 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | 0 | NA | NA | NA | NA | NA NA |
| gbdtDistill | 37437 | 20 | 0.1363 | 0.4356 | +0.0005 [+0.0003, +0.0008] | +0.0021 [+0.0013, +0.0031] | 1856 | 20 | -3.2723% | [-5.6784%, -1.3380%] | [-5.5978%, -1.1188%] | -3.2463% | -0.0260% [-3.6564%, +2.8829%] |

### Per sport (asymPos primary variant)

| sport | n | dates | Brier | log-loss | dBrier vs mid [date CI] | dLog-loss vs mid [date CI] | sel n | sel dates | ROI | ROI CI date | ROI CI game |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|
| NBA | 20217 | 19 | 0.1365 | 0.4367 | +0.0002 [-0.0001, +0.0005] | +0.0007 [-0.0001, +0.0019] | 712 | 19 | -1.8762% | [-4.0135%, +0.1247%] | [-4.6779%, +1.0864%] |
| NCAAB | 13368 | 17 | 0.1353 | 0.4311 | +0.0002 [-0.0000, +0.0004] | +0.0013 [+0.0002, +0.0023] | 0 | 0 | NA | NA | NA |
| NHL | 3852 | 16 | 0.1389 | 0.4443 | +0.0037 [+0.0026, +0.0045] | +0.0115 [+0.0073, +0.0143] | 280 | 16 | -17.7736% | [-34.8582%, +15.9872%] | [-39.3833%, +7.3472%] |

## 2026-27 high-ask Kalshi panel: frozen historical -> kalshi_legs_85_95 2026-27

| model/panel | n | dates | Brier | log-loss | dBrier vs mid [date CI] | dLog-loss vs mid [date CI] | sel n | sel dates | ROI | ROI CI date | ROI CI game | placebo ROI |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|---:|
| POOLED:asymPos | 34086 | 71 | 0.0951 | 0.3377 | +0.0005 [+0.0003, +0.0007] | +0.0021 [+0.0013, +0.0029] | 1378 | 69 | -0.5642% | [-2.5386%, +1.6017%] | [-2.5743%, +1.4470%] | -2.6734% |
| POOLED:symL2 | 34086 | 71 | 0.0953 | 0.3383 | +0.0007 [+0.0005, +0.0009] | +0.0028 [+0.0018, +0.0037] | 2571 | 69 | -1.9191% | [-3.5718%, -0.1972%] | [-3.4580%, -0.3648%] | -2.3896% |
| POOLED:sparseGate | 34086 | 71 | 0.0946 | 0.3356 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | 0 | NA | NA | NA | NA |
| POOLED:gbdtDistill | 34086 | 71 | 0.0949 | 0.3369 | +0.0003 [+0.0001, +0.0004] | +0.0013 [+0.0006, +0.0020] | 2191 | 68 | -2.1633% | [-3.8948%, -0.3540%] | [-3.9922%, -0.4032%] | -1.9472% |
| NBA:asymPos | 13101 | 53 | 0.0958 | 0.3396 | +0.0001 [-0.0000, +0.0004] | +0.0009 [-0.0002, +0.0021] | 894 | 52 | -1.9118% | [-4.3024%, +0.5304%] | [-4.5168%, +0.5613%] | -2.5875% |
| NCAAB:asymPos | 13197 | 46 | 0.0969 | 0.3415 | +0.0001 [-0.0000, +0.0002] | +0.0005 [-0.0000, +0.0011] | 0 | 0 | NA | NA | NA | NA |
| NFL:asymPos | 5637 | 40 | 0.0867 | 0.3137 | -0.0000 [-0.0002, +0.0002] | -0.0000 [-0.0012, +0.0013] | 484 | 39 | +1.9271% | [-1.3682%, +5.0702%] | [-1.2342%, +4.9662%] | -2.8310% |
| NHL:asymPos | 2151 | 49 | 0.1029 | 0.3651 | +0.0072 [+0.0052, +0.0095] | +0.0250 [+0.0175, +0.0334] | 0 | 0 | NA | NA | NA | NA |

## Historical multi-season walk-forward (real-vig, per sport)

### Pooled OOS across folds, rich features (per sport)

| sport | model | n | dates | Brier | log-loss | dBrier vs fair [date CI] | dLog-loss vs fair [date CI] | sel n | sel dates | ROI | ROI CI date |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| NBA | symL2 | 97961 | 323 | 0.2457 | 0.6845 | +0.0005 [+0.0002, +0.0007] | +0.0009 [+0.0004, +0.0015] | 4466 | 305 | -5.8571% | [-8.5444%, -3.0196%] |
| NBA | asymPos | 97961 | 323 | 0.2460 | 0.6850 | +0.0007 [+0.0004, +0.0010] | +0.0014 [+0.0009, +0.0021] | 2962 | 275 | -9.5393% | [-12.5303%, -6.3579%] |
| NBA | sparseGate | 97961 | 323 | 0.2453 | 0.6836 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | 0 | NA | NA |
| NCAAB | symL2 | 33944 | 147 | 0.2257 | 0.6375 | -0.0010 [-0.0016, -0.0004] | -0.0021 [-0.0033, -0.0009] | 3304 | 146 | +3.7514% | [+0.0595%, +7.1623%] |
| NCAAB | asymPos | 33944 | 147 | 0.2255 | 0.6368 | -0.0013 [-0.0018, -0.0008] | -0.0027 [-0.0038, -0.0016] | 2191 | 142 | +9.5851% | [+5.8236%, +13.3891%] |
| NCAAB | sparseGate | 33944 | 147 | 0.2267 | 0.6396 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | 0 | NA | NA |
| NFL | symL2 | 55244 | 99 | 0.2412 | 0.6749 | -0.0047 [-0.0065, -0.0029] | -0.0097 [-0.0135, -0.0060] | 14480 | 99 | +4.9950% | [+2.4112%, +7.8366%] |
| NFL | asymPos | 55244 | 99 | 0.2404 | 0.6734 | -0.0054 [-0.0075, -0.0035] | -0.0112 [-0.0155, -0.0071] | 10908 | 99 | +9.7650% | [+6.5415%, +13.3266%] |
| NFL | sparseGate | 55244 | 99 | 0.2458 | 0.6846 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | 0 | NA | NA |
| NHL | symL2 | 12239 | 188 | 0.2504 | 0.6954 | +0.0077 [+0.0043, +0.0111] | +0.0171 [+0.0099, +0.0244] | 3318 | 188 | -7.1406% | [-11.2136%, -3.2643%] |
| NHL | asymPos | 12239 | 188 | 0.2513 | 0.6975 | +0.0086 [+0.0054, +0.0116] | +0.0191 [+0.0121, +0.0257] | 2682 | 187 | -5.4552% | [-9.1420%, -1.5760%] |
| NHL | sparseGate | 12239 | 188 | 0.2427 | 0.6783 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | 0 | NA | NA |

### Combined common features + H2 gbdtDistill (per sport)

| sport | model | n | dates | Brier | log-loss | dBrier vs fair [date CI] | dLog-loss vs fair [date CI] | sel n | ROI | ROI CI date |
|---|---|---:|---:|---:|---:|---|---|---:|---:|---|
| NBA | symL2 | 97961 | 323 | 0.2451 | 0.6831 | -0.0002 [-0.0003, -0.0000] | -0.0004 [-0.0007, -0.0001] | 0 | NA | NA |
| NBA | asymPos | 97961 | 323 | 0.2451 | 0.6832 | -0.0002 [-0.0003, -0.0000] | -0.0004 [-0.0007, -0.0001] | 0 | NA | NA |
| NBA | sparseGate | 97961 | 323 | 0.2453 | 0.6836 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | NA | NA |
| NBA | gbdtDistill | 97961 | 323 | 0.2451 | 0.6833 | -0.0001 [-0.0003, +0.0000] | -0.0003 [-0.0006, +0.0000] | 0 | NA | NA |
| NCAAB | symL2 | 33944 | 147 | 0.2267 | 0.6393 | -0.0000 [-0.0001, +0.0000] | -0.0002 [-0.0005, -0.0000] | 0 | NA | NA |
| NCAAB | asymPos | 33944 | 147 | 0.2267 | 0.6393 | -0.0000 [-0.0001, +0.0001] | -0.0003 [-0.0006, +0.0000] | 0 | NA | NA |
| NCAAB | sparseGate | 33944 | 147 | 0.2267 | 0.6396 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | NA | NA |
| NCAAB | gbdtDistill | 33944 | 147 | 0.2267 | 0.6394 | +0.0000 [-0.0001, +0.0001] | -0.0002 [-0.0005, +0.0001] | 0 | NA | NA |
| NFL | symL2 | 55244 | 99 | 0.2459 | 0.6848 | +0.0001 [-0.0002, +0.0004] | +0.0002 [-0.0004, +0.0007] | 1 | +55.6078% | NA |
| NFL | asymPos | 55244 | 99 | 0.2459 | 0.6848 | +0.0001 [-0.0002, +0.0004] | +0.0002 [-0.0003, +0.0008] | 2 | +57.6118% | [+55.6078%, +59.6681%] |
| NFL | sparseGate | 55244 | 99 | 0.2458 | 0.6846 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | NA | NA |
| NFL | gbdtDistill | 55244 | 99 | 0.2461 | 0.6851 | +0.0002 [-0.0001, +0.0006] | +0.0005 [-0.0001, +0.0012] | 25 | -18.3930% | [-48.3309%, +16.7405%] |
| NHL | symL2 | 12239 | 188 | 0.2424 | 0.6776 | -0.0003 [-0.0009, +0.0003] | -0.0007 [-0.0019, +0.0007] | 2 | -100.0000% | [-100.0000%, -100.0000%] |
| NHL | asymPos | 12239 | 188 | 0.2423 | 0.6776 | -0.0004 [-0.0010, +0.0003] | -0.0007 [-0.0021, +0.0007] | 1 | -100.0000% | NA |
| NHL | sparseGate | 12239 | 188 | 0.2427 | 0.6783 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | NA | NA |
| NHL | gbdtDistill | 12239 | 188 | 0.2427 | 0.6782 | -0.0000 [-0.0007, +0.0007] | -0.0001 [-0.0014, +0.0014] | 212 | +1.5357% | [-12.2843%, +16.5575%] |

Fold-level point direction (asymPos, rich features):

| sport | fold | n | Brier | log-loss |
|---|---|---:|---:|---:|
| NBA | F1_2024-25 | 50293 | 0.2462 | 0.6854 |
| NBA | F2_2025-26 | 47668 | 0.2458 | 0.6846 |
| NCAAB | F2_2025-26 | 33944 | 0.2255 | 0.6368 |
| NFL | F1_2024-25 | 26215 | 0.2399 | 0.6725 |
| NFL | F2_2025-26 | 29029 | 0.2409 | 0.6743 |
| NHL | F1_2024-25 | 6057 | 0.2580 | 0.7125 |
| NHL | F2_2025-26 | 6182 | 0.2447 | 0.6828 |

## H1 variant comparison (pooled 2026-27 transfer, dBrier / dLogloss vs mid)

| panel | symL2 | asymPos | sparseGate | gbdtDistill |
|---|---:|---:|---:|---:|
| F3_TRANSFER_POOLED | +0.0006 / +0.0021 | +0.0006 / +0.0020 | +0.0000 / +0.0000 | +0.0005 / +0.0021 |
| KALSHI_TRANSFER_POOLED | +0.0007 / +0.0028 | +0.0005 / +0.0021 | +0.0000 / +0.0000 | +0.0003 / +0.0013 |

## H2: OOF GBDT distillation

- `gbdtDistill` adds only chronological out-of-fold GBDT logit-gap features (earlier dates only; first block gap=0). See the common-feature historical and 2026-27 transfer tables above for its OOS Brier/log-loss and ROI. Its calibration deltas are included in the global BH/Holm ledger.

## H3: rank stability and abstention

| panel | Jaccard selected mean | top-100 overlap mean | Spearman residual seed0/1 | sel ensemble mean | sel abstain 0.8 |
|---|---:|---:|---:|---:|---:|
| NBA | 0.2488 | 0.0710 | 0.9773 | 157 | 105 |
| NCAAB | 0.6000 | 0.3570 | 0.9043 | 0 | 0 |
| NHL | 0.4819 | 0.7300 | 0.9313 | 251 | 206 |
| KALSHI_NBA | 0.2156 | 0.0670 | 0.7256 | 37 | 37 |
| KALSHI_NCAAB | 0.6000 | 0.1160 | -0.3517 | 0 | 0 |
| KALSHI_NFL | 0.4809 | 1.0000 | 0.8626 | 1208 | 1027 |
| KALSHI_NHL | 1.0000 | 0.4040 | 0.4754 | 0 | 0 |

Abstention cells (`ensemble_abstain_0.8`) are evaluated in the per-sport transfer cells and included in the global ledger; they reduce selection to legs with >=80% ensemble agreement.

## F3 Design B secondary execution check (expanding Dec-2026 folds, F3 features)

| model | n | dates | Brier | log-loss | dBrier vs mid [date CI] | dLog-loss vs mid [date CI] | sel n | sel dates | ROI | ROI CI date |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---|
| symL2 | 29926 | 16 | 0.1388 | 0.4424 | +0.0018 [+0.0011, +0.0026] | +0.0062 [+0.0035, +0.0092] | 4587 | 16 | -3.8422% | [-6.4350%, -1.5091%] |
| asymPos | 29926 | 16 | 0.1389 | 0.4426 | +0.0019 [+0.0013, +0.0027] | +0.0064 [+0.0039, +0.0092] | 2924 | 16 | -5.8504% | [-9.0314%, -3.2228%] |
| sparseGate | 29926 | 16 | 0.1370 | 0.4362 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | 0 | 0 | NA | NA |

## Real selected-leg diagnostic (non-holdout, pregame only)

| sport/panel | n | dates | Brier vs ask-proxy | log-loss | dBrier vs ask-proxy [date CI] | sel n | sel dates | ROI | ROI CI date |
|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| REAL_DIAG_POOLED | 5123 | 24 | 0.1220 | 0.4095 | +0.0148 [+0.0106, +0.0207] | 2024 | 24 | -1.1263% | [-3.1813%, +1.1745%] |
| REAL_DIAG_nba | 3989 | 21 | 0.1115 | 0.3814 | +0.0099 [+0.0068, +0.0142] | 1600 | 21 | -1.1932% | [-3.5376%, +1.0781%] |
| REAL_DIAG_nhl | 928 | 16 | 0.1615 | 0.5162 | +0.0400 [+0.0266, +0.0527] | 323 | 14 | +0.3815% | [-3.9920%, +5.9577%] |
| REAL_DIAG_cbb | 206 | 5 | 0.1467 | 0.4742 | -0.0027 [-0.0060, +0.0088] | 101 | 4 | -4.5929% | [-6.2247%, +16.5331%] |

Note: real selected legs have no recorded bid/spread/mid; price is the recorded side ask used as the market proxy. Spread<=0.05 cannot be verified there, so this panel is diagnostic only and cannot certify EDGE. NFL was not evaluated: only 185 pregame non-live rows over 6 ET dates, too few for the 3 expanding folds (min 120 training rows).

## Mandatory autonomous feature discovery

All ten candidates were invented from verified local PBP (`nba_player_box`, `nba_games`, prior-only) and the verified feature_mart copy of read-only `odds_hist.db` prop_lines; each was walk-forward tested add-one on top of the base asymPos residual network and every cell is in the global BH/Holm ledger.

| candidate | source | panel | n | dates | dBrier | p (date) | dLogloss | p (date) | BH q | Holm |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| odds_vig_mean | odds_hist_prop_lines | HIST_NBA_MATCHED | 97961 | 323 | +0.00001 | 0.4615 | +0.00003 | 0.3936 | 0.5813 | 1.0000 |
| odds_n_books | odds_hist_prop_lines | HIST_NBA_MATCHED | 97961 | 323 | +0.00000 | 0.9351 | +0.00001 | 0.8432 | 1.0000 | 1.0000 |
| odds_line_sd | odds_hist_prop_lines | HIST_NBA_MATCHED | 97961 | 323 | +0.00001 | 0.8052 | +0.00002 | 0.7952 | 1.0000 | 1.0000 |
| odds_snapshot_hrs | odds_hist_prop_lines | HIST_NBA_MATCHED | 97961 | 323 | +0.00003 | 0.0220 | +0.00007 | 0.0180 | 0.0377 | 1.0000 |
| pbp_nba_prior_q4_starter_share | pbp_nba | F3_NBA_MATCHED | 3411 | 4 | +0.00858 | 0.0939 | +0.02390 | 0.1299 | 0.1649 | 1.0000 |
| pbp_nba_prior_three_rate | pbp_nba | F3_NBA_MATCHED | 3411 | 4 | +0.00407 | 0.2238 | +0.00982 | 0.3896 | 0.3610 | 1.0000 |
| pbp_nba_prior_ast_per_fgm | pbp_nba | F3_NBA_MATCHED | 3411 | 4 | +0.00270 | 0.1039 | +0.00728 | 0.3157 | 0.1814 | 1.0000 |
| pbp_nba_prior_fg_pct | pbp_nba | F3_NBA_MATCHED | 3411 | 4 | +0.00356 | 0.0020 | +0.01005 | 0.0020 | 0.0049 | 1.0000 |
| pbp_nba_prior_turnover_rate | pbp_nba | F3_NBA_MATCHED | 3411 | 4 | +0.00282 | 0.0020 | +0.00895 | 0.0020 | 0.0049 | 1.0000 |
| pbp_nba_prior_games_last7 | pbp_nba | F3_NBA_MATCHED | 3411 | 4 | +0.00265 | 0.4196 | +0.00530 | 0.6014 | 0.6166 | 1.0000 |

## Positive point-estimate ROI cells (n>=50, >=15 ET dates)

| panel | fold | model | sel n | sel dates | ROI | ROI CI date | ROI CI game | placebo diff | dBrier vs mkt | dLogloss vs mkt | cal BH/Holm | ROI BH/Holm |
|---|---|---|---:|---:|---:|---|---|---:|---:|---:|---|---|
| HIST_RICH_NCAAB | F2_2025-26 | symL2 | 3304 | 146 | +3.7514% | [+0.0595%, +7.1623%] | [+0.7042%, +6.7654%] | +14.8868% | -0.0010 | -0.0021 | 0.0049 / 1.0000 | 0.0980 / 1.0000 |
| HIST_RICH_NCAAB | F2_2025-26 | asymPos | 2191 | 142 | +9.5851% | [+5.8236%, +13.3891%] | [+5.7032%, +13.3940%] | +24.8561% | -0.0013 | -0.0027 | 0.0049 / 1.0000 | 0.0049 / 1.0000 |
| HIST_RICH_NFL | F1_2024-25 | symL2 | 7484 | 51 | +2.5552% | [-1.1217%, +6.5691%] | [-1.1944%, +6.1863%] | +17.4618% | -0.0028 | -0.0058 | 0.0980 / 1.0000 | 0.2921 / 1.0000 |
| HIST_RICH_NFL | F1_2024-25 | asymPos | 5997 | 51 | +7.1252% | [+2.0285%, +12.3043%] | [+3.2119%, +11.2642%] | +20.6548% | -0.0037 | -0.0074 | 0.0492 / 1.0000 | 0.0093 / 1.0000 |
| HIST_RICH_NFL | F2_2025-26 | symL2 | 6996 | 48 | +7.5222% | [+3.6432%, +11.4836%] | [+3.4976%, +11.0576%] | +23.9154% | -0.0064 | -0.0132 | 0.0049 / 1.0000 | 0.0049 / 1.0000 |
| HIST_RICH_NFL | F2_2025-26 | asymPos | 4911 | 48 | +12.8843% | [+8.9192%, +17.1115%] | [+8.0609%, +17.0391%] | +30.2293% | -0.0070 | -0.0145 | 0.0049 / 1.0000 | 0.0049 / 1.0000 |
| HIST_COMMON_NHL | F1_2024-25 | gbdtDistill | 172 | 78 | +0.4641% | [-15.9197%, +16.7931%] | [-16.0311%, +16.0003%] | +6.0725% | +0.0003 | +0.0006 | 0.7646 / 1.0000 | 1.0000 / 1.0000 |
| HIST_RICH_NCAAB | POOLED | symL2 | 3304 | 146 | +3.7514% | [+0.0595%, +7.1623%] | [+0.7042%, +6.7654%] | +14.8868% | -0.0010 | -0.0021 | 0.0049 / 1.0000 | 0.0980 / 1.0000 |
| HIST_RICH_NCAAB | POOLED | asymPos | 2191 | 142 | +9.5851% | [+5.8236%, +13.3891%] | [+5.7032%, +13.3940%] | +24.8561% | -0.0013 | -0.0027 | 0.0049 / 1.0000 | 0.0049 / 1.0000 |
| HIST_RICH_NFL | POOLED | symL2 | 14480 | 99 | +4.9950% | [+2.4112%, +7.8366%] | [+2.3976%, +7.4792%] | +20.6316% | -0.0047 | -0.0097 | 0.0049 / 1.0000 | 0.0049 / 1.0000 |
| HIST_RICH_NFL | POOLED | asymPos | 10908 | 99 | +9.7650% | [+6.5415%, +13.3266%] | [+6.8729%, +12.6776%] | +25.0428% | -0.0054 | -0.0112 | 0.0049 / 1.0000 | 0.0049 / 1.0000 |
| HIST_COMMON_NHL | POOLED | gbdtDistill | 212 | 111 | +1.5357% | [-12.2843%, +16.5575%] | [-12.4243%, +15.6201%] | +10.7281% | -0.0000 | -0.0001 | 1.0000 / 1.0000 | 1.0000 / 1.0000 |
| KALSHI_TRANSFER_NFL | 2026-27_all_dates | symL2 | 358 | 37 | +3.9053% | [+0.3507%, +7.3826%] | [+0.5902%, +7.1978%] | +9.3645% | -0.0000 | -0.0001 | 1.0000 / 1.0000 | 0.0741 / 1.0000 |
| KALSHI_TRANSFER_NFL | 2026-27_all_dates | asymPos | 484 | 39 | +1.9271% | [-1.3682%, +5.0702%] | [-1.2342%, +4.9662%] | +4.7581% | -0.0000 | -0.0000 | 1.0000 / 1.0000 | 0.3415 / 1.0000 |
| KALSHI_TRANSFER_NFL | 2026-27_all_dates | gbdtDistill | 199 | 28 | +2.7319% | [-1.1940%, +6.6972%] | [-1.7560%, +7.0003%] | +7.5260% | +0.0000 | +0.0001 | 1.0000 / 1.0000 | 0.2698 / 1.0000 |
| KALSHI_TRANSFER_NFL | 2026-27_all_dates | ensemble_asymPos | 1208 | 40 | +0.1649% | [-2.3300%, +2.5261%] | [-2.2927%, +2.4560%] | +1.9572% | +0.0000 | +0.0003 | 0.9515 / 1.0000 | 1.0000 / 1.0000 |
| KALSHI_TRANSFER_NFL | 2026-27_all_dates | ensemble_abstain_0.8 | 1027 | 40 | +0.1437% | [-2.2170%, +2.5562%] | [-2.2817%, +2.6888%] | +3.2392% | +0.0000 | +0.0003 | 0.9515 / 1.0000 | 1.0000 / 1.0000 |

These positive point estimates do not satisfy the full gate: historical rich NCAAB/NFL fail global Holm correction (all cells), have no Kalshi mid or B1_market_close, and NCAAB has only one full-season fold; Kalshi NFL fails both clustered ROI CI lower bounds, BH/Holm, calibration-vs-mid significance, and B1_market_close. They are reported as diagnostics, not EDGE.

## H3 ensemble and abstention results (per-sport transfer cells)

| panel | model | n | sel n | sel dates | ROI | ROI CI date | dBrier vs mkt | dLogloss vs mkt |
|---|---|---:|---:|---:|---:|---|---:|---:|
| F3_TRANSFER_NBA | ensemble_asymPos | 20217 | 157 | 19 | -2.4171% | [-9.2263%, +3.6004%] | +0.0001 | +0.0005 |
| F3_TRANSFER_NBA | ensemble_abstain_0.8 | 20217 | 105 | 18 | -2.5974% | [-8.6166%, +3.7558%] | +0.0001 | +0.0005 |
| F3_TRANSFER_NCAAB | ensemble_asymPos | 13368 | 0 | 0 | NA | NA | +0.0003 | +0.0016 |
| F3_TRANSFER_NCAAB | ensemble_abstain_0.8 | 13368 | 0 | 0 | NA | NA | +0.0003 | +0.0016 |
| F3_TRANSFER_NHL | ensemble_asymPos | 3852 | 251 | 16 | -15.6627% | [-35.0422%, +25.3885%] | +0.0025 | +0.0083 |
| F3_TRANSFER_NHL | ensemble_abstain_0.8 | 3852 | 206 | 14 | -15.4079% | [-40.2991%, +35.2733%] | +0.0025 | +0.0083 |
| KALSHI_TRANSFER_NBA | ensemble_asymPos | 13101 | 37 | 13 | -2.5770% | [-13.7319%, +8.5271%] | +0.0001 | +0.0007 |
| KALSHI_TRANSFER_NBA | ensemble_abstain_0.8 | 13101 | 37 | 13 | -2.5770% | [-13.7319%, +8.5271%] | +0.0001 | +0.0007 |
| KALSHI_TRANSFER_NCAAB | ensemble_asymPos | 13197 | 0 | 0 | NA | NA | +0.0001 | +0.0006 |
| KALSHI_TRANSFER_NCAAB | ensemble_abstain_0.8 | 13197 | 0 | 0 | NA | NA | +0.0001 | +0.0006 |
| KALSHI_TRANSFER_NFL | ensemble_asymPos | 5637 | 1208 | 40 | +0.1649% | [-2.3300%, +2.5261%] | +0.0000 | +0.0003 |
| KALSHI_TRANSFER_NFL | ensemble_abstain_0.8 | 5637 | 1027 | 40 | +0.1437% | [-2.2170%, +2.5562%] | +0.0000 | +0.0003 |
| KALSHI_TRANSFER_NHL | ensemble_asymPos | 2151 | 0 | 0 | NA | NA | +0.0038 | +0.0140 |
| KALSHI_TRANSFER_NHL | ensemble_abstain_0.8 | 2151 | 0 | 0 | NA | NA | +0.0038 | +0.0140 |

## Pass/fail gate and decision

- **Verdict:** **NO EDGE**. EDGE requires positive fee-adjusted ROI, both date- and game-clustered 95% ROI CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 over >=15 ET dates, consistent fold direction, beats both B1_market_close and Kalshi mid on Brier and log-loss, and a price-matched placebo. B1_market_close is unavailable in the local panels, so EDGE cannot be certified even if all available checks pass. Primary F3 pooled asymPos failed checks: ['roi_positive', 'ci_roi_date_lo_positive', 'ci_roi_game_lo_positive', 'placebo_roi_diff_positive', 'bh_q_le_0.05', 'holm_le_0.05', 'beats_mid_brier', 'beats_mid_logloss'].

| gate cell | ROI | ROI CI date | ROI CI game | n sel | dates sel | dBrier vs mid | dLogloss vs mid | available checks all pass | B1 unavailable |
|---|---:|---|---|---:|---:|---:|---:|---|---|
| F3_TRANSFER_POOLED_asymPos | -3.0153% | [-5.6456%, -0.6982%] | [-6.0794%, +0.0947%] | 992 | 20 | +0.0006 | +0.0020 | False | True |
| KALSHI_TRANSFER_POOLED_asymPos | -0.5642% | [-2.5386%, +1.6017%] | [-2.5743%, +1.4470%] | 1378 | 69 | +0.0005 | +0.0021 | False | True |
| F3_TRANSFER_NBA_asymPos | -1.8762% | [-4.0135%, +0.1247%] | [-4.6779%, +1.0864%] | 712 | 19 | +0.0002 | +0.0007 | False | True |
| F3_TRANSFER_NCAAB_asymPos | NA | NA | NA | 0 | 0 | +0.0002 | +0.0013 | False | True |
| F3_TRANSFER_NHL_asymPos | -17.7736% | [-34.8582%, +15.9872%] | [-39.3833%, +7.3472%] | 280 | 16 | +0.0037 | +0.0115 | False | True |
| KALSHI_TRANSFER_NBA_asymPos | -1.9118% | [-4.3024%, +0.5304%] | [-4.5168%, +0.5613%] | 894 | 52 | +0.0001 | +0.0009 | False | True |
| KALSHI_TRANSFER_NCAAB_asymPos | NA | NA | NA | 0 | 0 | +0.0001 | +0.0005 | False | True |
| KALSHI_TRANSFER_NFL_asymPos | +1.9271% | [-1.3682%, +5.0702%] | [-1.2342%, +4.9662%] | 484 | 39 | -0.0000 | -0.0000 | False | True |
| KALSHI_TRANSFER_NHL_asymPos | NA | NA | NA | 0 | 0 | +0.0072 | +0.0250 | False | True |
| F3_DESIGNB_POOLED_asymPos | -5.8504% | [-9.0314%, -3.2228%] | [-9.2233%, -2.8528%] | 2924 | 16 | +0.0019 | +0.0064 | False | True |

### Why no edge / next branches

- **Why:** F3_TRANSFER_POOLED_asymPos: failed roi_positive, ci_roi_date_lo_positive, ci_roi_game_lo_positive, placebo_roi_diff_positive, bh_q_le_0.05, holm_le_0.05, beats_mid_brier, beats_mid_logloss; KALSHI_TRANSFER_POOLED_asymPos: failed roi_positive, ci_roi_date_lo_positive, ci_roi_game_lo_positive, bh_q_le_0.05, holm_le_0.05, beats_mid_brier, beats_mid_logloss; F3_TRANSFER_NBA_asymPos: failed roi_positive, ci_roi_date_lo_positive, ci_roi_game_lo_positive, placebo_roi_diff_positive, bh_q_le_0.05, holm_le_0.05, beats_mid_brier, beats_mid_logloss; F3_TRANSFER_NCAAB_asymPos: failed roi_positive, ci_roi_date_lo_positive, ci_roi_game_lo_positive, n_selected_ge_50, dates_selected_ge_15, placebo_roi_diff_positive, bh_q_le_0.05, holm_le_0.05, beats_mid_brier, beats_mid_logloss; F3_TRANSFER_NHL_asymPos: failed roi_positive, ci_roi_date_lo_positive, ci_roi_game_lo_positive, placebo_roi_diff_positive, bh_q_le_0.05, holm_le_0.05, beats_mid_brier, beats_mid_logloss; KALSHI_TRANSFER_NBA_asymPos: failed roi_positive, ci_roi_date_lo_positive, ci_roi_game_lo_positive, bh_q_le_0.05, holm_le_0.05, beats_mid_brier, beats_mid_logloss. On the primary 2026-27 transfer panels the exact-market mid has lower Brier and log-loss than the residual networks; historical rich NCAAB/NFL show a calibration gain but fail global Holm correction and have no Kalshi mid or B1_market_close. Exact taker fees plus spread consume the small transferable calibration gain.
- **Next branches (2):** (1) add a real B1 multi-book close feed and recorded bid/spread on selected real legs so the EDGE gate can be certified without proxy gaps; (2) test the asymmetric residual penalty on a broader, less selection-biased multi-season real-ask Kalshi panel with a joint price/uncertainty model, and require a pre-registered calibration gain before selection.

## Artifacts

- Script: `research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty.py` (prereg/prep/run/finalize modes)
- Preregistration: `research/freebuff_runs/fbq1004_preregistration.json`
- Metrics JSON: `research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty.json`
- OOS predictions CSV: not written/deleted per disk hygiene (NOT EDGE and NOT DEPLOYABLE FIX)

## Verified summary (5 lines, for findings owner)

1. OOS metric (F3 transfer pooled asymPos): dBrier vs Kalshi mid=+0.0006 [+0.0003, +0.0008]; dLogloss=+0.0020 [+0.0012, +0.0031].
2. Primary ROI (F3 transfer pooled asymPos, edge>0 at real ask+fee): ROI=-3.0153%; n=992; dates=20.
3. Kalshi 85-95 2026-27 transfer pooled asymPos: ROI=-0.5642%; n=1378; dates=69; dBrier vs mid=+0.0005.
4. Verdict: NO EDGE; global ledger cells=892, BH<=0.05=435, Holm<=0.05=0; B1_market_close unavailable.
5. Artifacts: research/freebuff_runs/fbq1004_ml_residual_market_logit_selection_penalty.{md,json,py}; preregistration research/freebuff_runs/fbq1004_preregistration.json; preds CSV kept only if EDGE/DEPLOYABLE.
