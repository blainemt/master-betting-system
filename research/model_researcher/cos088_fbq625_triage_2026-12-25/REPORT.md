# CoS-088 Independent Triage: FBQ-625 Cross-Sport Exact Deterministic-Containment SGP (`VERDICT: EDGE`)

**Date:** 2026-12-25 (PT)
**Scope:** Strict `CoS-064` + `CoS-087` real-Kalshi-RFQ bar, applied exactly as in `research/model_researcher/cos087_fbq587_fbq623_triage_2026-12-25/REPORT.md` (`fbe3affc2`). Paper only, 0 live wiring.
**Verification script:** `research/model_researcher/cos088_fbq625_triage_2026-12-25/audit_fbq625.py`
**Verified artifact:** `research/model_researcher/cos088_fbq625_triage_2026-12-25/results.json`

## Verdict (counterarguments first)

| Study | Original claim | CoS-088 verdict | Live wiring | Confidence |
|---|---|---|---|---|
| **FBQ-625** | `VERDICT: EDGE` (EDGE=True, DEPLOYABLE_FIX=False); primary F3 cell `same_pts_tpm_oo`; best F3 emp-RFQ ROI **+22.747%**; BH<=0.05 = 234/372; Holm=0 | **KILL as EDGE -> `NO EDGE`** (same failure mode as FBQ-587/622/623). Optional `SHADOW_RFQ_PROBE_ONLY`. | **0 (BLOCKED)** | **HIGH** |

**Bottom line (HIGH confidence):** FBQ-625 is the same synthetic-RFQ construction that CoS-087 killed in FBQ-587/622/623, re-run with a copula wrapper and extended to PRA/PR/PA/RA, NHL and NFL pairs.
1. Its headline **+22.747%** prices every one of the `n=1,172` F3 `same_pts_tpm_oo` pairs at `prod_ask * 1.0285`, where `1.0285` is the **nth-root smear** `median(raw_cut^(1/N))^2` of **56 multi-leg, multi-game parlays** (median **43.5** legs, min **18**, max 150; every row spans **>= 3 distinct games**). **0 of the 56 are 2-leg SGP quotes.**
2. The **+16.575%** "const" arm uses the same `SLQ-028` cross-game constant `1.0854`.
3. The F3 "Kalshi mid" baseline is the **independent product** `midA * midB`. On `PTS >= m AND 3PM >= k` that product is wrong by construction (`3*3PM <= PTS`), so beating it is a tautology. Against a 1-parameter OOS constant-correlation baseline `M_train * midA * midB` (`M_train = 1.4320` from 2023-26 historical real-vig pairs), FBQ-625's model gains **dBrier = -0.00102**, ET-date CI **[-0.00478, +0.00287]**, gid CI **[-0.00469, +0.00255]**: **not significant**.
4. If the RFQ priced the pair at the historical fair correlation `M_train = 1.4320`, F3 ROI is **-10.36%** (date CI [-17.4%, -3.2%]); at fair + 5% vig, **-14.36%** ([-21.1%, -7.5%]). The break-even cut is **M_breakeven = 1.2755** (gid CI [1.154, 1.398], date CI [1.171, 1.385]).
5. **Zero real 2-leg same-player containment RFQ quotes exist on disk** (checked `data/real_kalshi_combos.jsonl`, `data/real_kalshi_combos_backfill.jsonl`, `research/freebuff_runs/rfq_fills.csv`).

Reproduction check (HIGH): rebuilding FBQ-625's F3 panels from `quote_time_log` + `results.jsonl` with FBQ-625/FBQ-622's own loaders reproduces all 10 NBA F3 cells exactly (n, hit, mean mid, mean prod_ask, mean model, ROI at const and emp cuts all match to < 1e-6). Historical NBA pair panels also reproduce FBQ-625's per-season n / hit / B1.

## 1. The `n=56` contained-pair RFQ audit rows

Re-running FBQ-625's exact RFQ code path (`F622.audit_rfq()` with FBQ-625's `EXTRA_CONT_MAP`) reproduces: total rows 1,847 (was 1,841 at FBQ-625 run time; file has grown), parsed 274, pregame priced 183, **containment_all n=56**, median n_legs **43.5**, raw cut median 2.0873, **containment_YES_YES n=21, pair2 = 1.02850** (the "OO=1.029"), containment_NO_NO n=20, pair2 = 1.03875, constant 1.0854. The only direct 2-leg pregame priced combo is the Dec 3 NCAAB total+spread ticket (cut 0.9989, no containment).

Independent recount of the same 56 rows:
- n_legs: **min 18, median 43.5, max 150**; rows with n_legs == 2: **0**; <= 5 legs: **0**; <= 10 legs: **0**.
- distinct games per row: **min 3** (0 rows are single-game).
- legs loaded == n_legs for all 56 (no missing legs).
- All 56 cuts come from `price/prod_asks`.
- 43 of 56 contain an NBA `PTS + 3PT` same-player pair; 18 contain an NFL REC/RECYDS/TD pair; 1 contains NHL GOAL+PTS. 53 of 56 tickets are mixed YES/NO overall.
- The pair2 estimate is `median_rows(raw_cut^(1/N))^2`, i.e. it spreads the whole parlay's markup evenly across N legs and then assigns two legs' worth to the correlated pair. With N of 18-150 and several correlated pairs plus cross-game legs in each ticket, this cannot identify the price of an isolated 2-leg same-player SGP.

Other logs: `data/real_kalshi_combos.jsonl` has 4 two-leg combos with legs loaded (and 20 combos with 1-4 legs); **0** contain a same-player containment pair. `data/real_kalshi_combos_backfill.jsonl` (237 rows) has 2 combos with <= 4 legs, both 4-leg and neither containing a containment pair; 167 backfill rows have no legs recorded. `rfq_fills.csv` (165 rows) minimum n_legs = 2, and its only <= 4-leg rows are a 4-leg NFL ticket (Nov 26) and the 2-leg CBB ticket (Dec 3).

**Conclusion (HIGH): none of the n=56 rows is a genuine 2-leg SGP quote.** They are multi-leg cross-game combos, and `OO=1.029` is the invalid nth-root smear.

| jsonl idx | date | n_legs | distinct games | cont. pairs | cont. side | ticket mix | raw cut | per-leg cut | row (cut)^(2/N) |
|---:|---|---:|---:|---:|---|---|---:|---:|---:|
| 592 | n/a | 18 | 7 | 1 | NO_NO | MIXED | 1.8065 | 1.0334 | 1.0679 |
| 1484 | 2026-12-21 | 22 | 3 | 2 | YES_YES | MIXED | 1.8438 | 1.0282 | 1.0572 |
| 593 | n/a | 24 | 9 | 2 | YES_YES | MIXED | 5.0804 | 1.0701 | 1.1451 |
| 1486 | 2026-12-21 | 26 | 3 | 2 | NO_NO | MIXED | 2.2836 | 1.0323 | 1.0656 |
| 643 | 2026-12-03 | 27 | 10 | 1 | NO_NO | MIXED | 1.3315 | 1.0107 | 1.0214 |
| 1493 | 2026-12-23 | 28 | 10 | 2 | YES_YES | MIXED | 2.7037 | 1.0362 | 1.0736 |
| 1483 | 2026-12-21 | 30 | 3 | 2 | YES_YES | MIXED | 21.6214 | 1.1079 | 1.2274 |
| 780 | 2026-12-08 | 31 | 7 | 1 | YES_YES | MIXED | 1.0550 | 1.0017 | 1.0035 |
| 638 | 2026-12-03 | 32 | 9 | 2 | NO_NO | MIXED | 2.0043 | 1.0220 | 1.0444 |
| 644 | 2026-12-03 | 33 | 10 | 2 | NO_NO | MIXED | 1.3787 | 1.0098 | 1.0197 |
| 1494 | 2026-12-23 | 33 | 11 | 2 | YES_YES | MIXED | 1.7577 | 1.0172 | 1.0348 |
| 14 | 2026-10-29 | 34 | 11 | 2 | MIXED | MIXED | 3.2230 | 1.0350 | 1.0713 |
| 784 | 2026-12-08 | 34 | 6 | 4 | NO_NO | MIXED | 1.6345 | 1.0146 | 1.0293 |
| 1487 | 2026-12-21 | 35 | 3 | 2 | MIXED | MIXED | 2.6572 | 1.0283 | 1.0574 |
| 1818 | 2026-12-25 | 35 | 3 | 2 | NO_NO | MIXED | 1.3698 | 1.0090 | 1.0181 |
| 645 | 2026-12-03 | 36 | 15 | 1 | NO_NO | MIXED | 1.8748 | 1.0176 | 1.0355 |
| 783 | 2026-12-08 | 36 | 6 | 5 | NO_NO | MIXED | 2.6202 | 1.0271 | 1.0550 |
| 1498 | 2026-12-23 | 36 | 12 | 1 | MIXED | MIXED | 1.3586 | 1.0085 | 1.0172 |
| 1414 | 2026-12-21 | 37 | 11 | 1 | YES_YES | MIXED | 1.5421 | 1.0118 | 1.0237 |
| 1418 | 2026-12-21 | 37 | 10 | 1 | YES_YES | YES_YES | 1.6819 | 1.0142 | 1.0285 |
| 1489 | 2026-12-21 | 37 | 5 | 4 | NO_NO | MIXED | 2.1394 | 1.0208 | 1.0420 |
| 640 | 2026-12-03 | 39 | 15 | 2 | NO_NO | MIXED | 1.8332 | 1.0157 | 1.0316 |
| 1422 | 2026-12-21 | 39 | 10 | 1 | YES_YES | MIXED | 1.2341 | 1.0054 | 1.0108 |
| 1488 | 2026-12-21 | 39 | 3 | 5 | NO_NO | MIXED | 7.3024 | 1.0523 | 1.1073 |
| 590 | n/a | 40 | 11 | 1 | NO_NO | MIXED | 1.3973 | 1.0084 | 1.0169 |
| 1417 | 2026-12-21 | 41 | 10 | 1 | YES_YES | YES_YES | 1.2935 | 1.0063 | 1.0126 |
| 782 | 2026-12-08 | 42 | 6 | 1 | NO_NO | MIXED | 3.3303 | 1.0291 | 1.0590 |
| 1496 | 2026-12-23 | 42 | 16 | 2 | MIXED | MIXED | 4.0503 | 1.0339 | 1.0689 |
| 13 | 2026-10-29 | 45 | 14 | 4 | MIXED | MIXED | 17.1566 | 1.0652 | 1.1347 |
| 1485 | 2026-12-21 | 45 | 3 | 3 | YES_YES | MIXED | 1.2841 | 1.0056 | 1.0112 |
| 1817 | 2026-12-25 | 45 | 3 | 9 | NO_NO | MIXED | 1.7663 | 1.0127 | 1.0256 |
| 1416 | 2026-12-21 | 46 | 10 | 1 | YES_YES | MIXED | 1.0989 | 1.0021 | 1.0041 |
| 1499 | 2026-12-23 | 47 | 14 | 1 | MIXED | MIXED | 2.0903 | 1.0158 | 1.0319 |
| 1415 | 2026-12-21 | 48 | 12 | 3 | YES_YES | MIXED | 0.8937 | 0.9977 | 0.9953 |
| 1539 | 2026-12-22 | 48 | 3 | 5 | MIXED | MIXED | 1.5258 | 1.0088 | 1.0178 |
| 15 | 2026-10-29 | 49 | 14 | 2 | YES_YES | MIXED | 2.2580 | 1.0168 | 1.0338 |
| 1497 | 2026-12-23 | 49 | 8 | 3 | MIXED | MIXED | 1.2665 | 1.0048 | 1.0097 |
| 597 | n/a | 50 | 20 | 2 | NO_NO | MIXED | 1.1029 | 1.0020 | 1.0039 |
| 1816 | 2026-12-25 | 50 | 3 | 5 | MIXED | MIXED | 2.0844 | 1.0148 | 1.0298 |
| 600 | n/a | 51 | 12 | 4 | NO_NO | MIXED | 7.1666 | 1.0394 | 1.0803 |
| 1500 | 2026-12-23 | 52 | 14 | 2 | YES_YES | MIXED | 4.4548 | 1.0291 | 1.0591 |
| 1540 | 2026-12-22 | 55 | 3 | 6 | MIXED | MIXED | 1.9121 | 1.0119 | 1.0239 |
| 1423 | 2026-12-21 | 58 | 24 | 1 | YES_YES | MIXED | 2.1921 | 1.0136 | 1.0274 |
| 598 | n/a | 60 | 23 | 1 | NO_NO | MIXED | 1.6106 | 1.0080 | 1.0160 |
| 1491 | 2026-12-21 | 63 | 5 | 7 | MIXED | MIXED | 14.1924 | 1.0430 | 1.0879 |
| 1542 | 2026-12-22 | 67 | 3 | 9 | MIXED | MIXED | 3.9885 | 1.0209 | 1.0422 |
| 70 | 2026-11-27 | 68 | 11 | 3 | NO_NO | NO_NO | 111.6700 | 1.0718 | 1.1488 |
| 1490 | 2026-12-21 | 68 | 5 | 5 | NO_NO | MIXED | 11.6059 | 1.0367 | 1.0748 |
| 1425 | 2026-12-21 | 71 | 30 | 1 | YES_YES | MIXED | 2.4990 | 1.0130 | 1.0261 |
| 1492 | 2026-12-21 | 71 | 5 | 7 | MIXED | MIXED | 28.9362 | 1.0485 | 1.0994 |
| 1541 | 2026-12-22 | 72 | 3 | 9 | MIXED | MIXED | 5.1365 | 1.0230 | 1.0465 |
| 1428 | 2026-12-21 | 75 | 10 | 4 | YES_YES | MIXED | 1.9906 | 1.0092 | 1.0185 |
| 1424 | 2026-12-21 | 77 | 28 | 2 | YES_YES | MIXED | 3.9576 | 1.0180 | 1.0364 |
| 1429 | 2026-12-21 | 77 | 14 | 2 | YES_YES | MIXED | 3.8596 | 1.0177 | 1.0357 |
| 1426 | 2026-12-21 | 80 | 26 | 4 | YES_YES | MIXED | 3.7027 | 1.0165 | 1.0333 |
| 1430 | 2026-12-21 | 150 | 8 | 31 | MIXED | MIXED | 97.7918 | 1.0310 | 1.0630 |


## 2. Baseline audit

- Historical B1 (`data_audit.b1_historical`): "real-vig consensus_main NBA / book_contract NFL,NHL product fairA*fairB (**independent-product baseline**)".
- F3 B1 (`data_audit.b1_f3`): "Kalshi mid midA*midB and two-sided devig fair product". On the F3 panels mean mid product == mean devig product for every cell, and the two baselines give identical dBrier.
- Of 372 formal tests, 312 are vs `B1` (independent product), 20 vs `KALSHI_MID` (independent mid product), 20 vs `KALSHI_DEVIG_B1PROXY`, 20 ROI tests at synthetic cuts. **No formal test uses a correlation-aware or real combo-price baseline.**
- FBQ-625 never compares against an OOS constant-correlation baseline or a real combo price.

### Model vs correlation-aware baseline (F3, B=2000)

| F3 cell | Brier indep mid product | Brier const-corr (M_train) | Brier FBQ-625 model | dBrier model vs indep (date CI) | dBrier model vs const-corr (date CI) | dBrier model vs const-corr (gid CI) |
|---|---:|---:|---:|---|---|---|
| `same_pr_oo` | 0.14436 | 0.14433 | 0.14405 | -0.00031 [-0.00124, +0.00051] | -0.00028 [-0.00074, +0.00027] | -0.00028 [-0.00099, +0.00041] |
| `same_pr_uu` | 0.18942 | 0.19193 | 0.18820 | -0.00122 [-0.00279, +0.00064] | -0.00373 [-0.00636, -0.00155] | -0.00373 [-0.00603, -0.00145] |
| `same_pa_oo` | 0.11073 | 0.11059 | 0.11061 | -0.00013 [-0.00041, +0.00012] | +0.00001 [-0.00024, +0.00031] | +0.00001 [-0.00018, +0.00021] |
| `same_pa_uu` | 0.18481 | 0.18781 | 0.18491 | +0.00011 [-0.00058, +0.00066] | -0.00289 [-0.00405, -0.00129] | -0.00289 [-0.00467, -0.00115] |
| `same_ra_oo` | 0.11396 | 0.11407 | 0.11404 | +0.00008 [-0.00021, +0.00034] | -0.00003 [-0.00034, +0.00025] | -0.00003 [-0.00037, +0.00030] |
| `same_ra_uu` | 0.17898 | 0.18030 | 0.17839 | -0.00059 [-0.00165, +0.00074] | -0.00191 [-0.00587, +0.00127] | -0.00191 [-0.00502, +0.00088] |
| `same_pts_tpm_oo` | 0.16578 | 0.16019 | 0.15917 | -0.00661 [-0.00971, -0.00355] | -0.00102 [-0.00478, +0.00287] | -0.00102 [-0.00469, +0.00255] |
| `same_pts_tpm_uu` | 0.20456 | 0.22044 | 0.19882 | -0.00574 [-0.01074, -0.00129] | -0.02163 [-0.02798, -0.01481] | -0.02163 [-0.02804, -0.01539] |
| `same_pra_oo` | 0.06493 | 0.06544 | 0.06490 | -0.00003 [-0.00041, +0.00022] | -0.00054 [-0.00102, -0.00005] | -0.00054 [-0.00148, +0.00039] |
| `same_pra_uu` | 0.15537 | 0.16224 | 0.15389 | -0.00148 [-0.00315, +0.00054] | -0.00835 [-0.01213, -0.00504] | -0.00835 [-0.01268, -0.00426] |


- Primary `same_pts_tpm_oo`: beats the independent product (dBrier -0.00661, CI excludes 0) but **does not beat** `M_train * midA * midB` (dBrier -0.00102, both CIs include 0; dLL -0.01564, CI [-0.0420, +0.0050]).
- `same_pts_tpm_uu`, `same_pra_uu`, `same_pr_uu`, `same_pa_uu` beat the constant-correlation baseline, but that baseline is mis-set there: the historical UU lift did not carry into Dec-2026 (e.g. `same_pts_tpm_uu` M_train 1.5604 vs F3 realized hit/mid 1.2253; `same_pra_uu` 1.4696 vs 1.1911). Beating a stale multiplier is not a pricing edge, and every one of these cells is negative once priced at its own F3 realized fair lift (next table).

## 3. Break-even RFQ cut vs fair correlation (F3 Dec-2026, exact ceil taker fee, B=2000 gid & ET-date clustered; ROI CIs are ET-date clustered)

Combo cost = `clip(prod_ask * M) + ceil(7*ask*(1-ask))/100`; all-rows betting, as FBQ-625 does. `M_train` = sum(hit)/sum(fairA*fairB) over 2023-24..2025-26 real-vig historical pairs (strictly before F3). "F3 fair" = realized F3 hit / mean mid product (in-sample descriptive, shown for reference).

| F3 cell | n (games/dates) | emp pair2 cut | ROI @ emp cut | ROI @ 1.0854 | **M_breakeven** (gid CI / date CI) | M_train (hist) | M_fair F3 hit/mid (date CI) | M_fair model | ROI @ M_train | ROI @ 1.05*M_train | ROI @ F3 fair | ROI @ 1.05*F3 fair |
|---|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| `same_pr_oo` | 1333 (104/16) | 1.0285 | -3.82% [-11.6, +5.8] | -8.64% [-16.0, +0.5] | **0.9875** ([0.892, 1.086] / [0.905, 1.097]) | 1.0951 | 1.0939 [1.005, 1.215] | 1.0766 | -9.41% [-16.7, -0.4] | -13.52% [-20.5, -4.9] | -9.31% [-16.6, -0.3] | -13.43% [-20.4, -4.8] |
| `same_pr_uu` | 1332 (104/16) | 1.0387 | -0.93% [-7.4, +4.7] | -5.05% [-11.3, +0.4] | **1.0287** ([0.961, 1.098] / [0.962, 1.090]) | 1.2272 | 1.1131 [1.036, 1.176] | 1.1146 | -15.62% [-21.1, -10.8] | -19.45% [-24.7, -14.9] | -7.34% [-13.4, -2.0] | -11.57% [-17.3, -6.5] |
| `same_pa_oo` | 1185 (104/16) | 1.0285 | -8.33% [-15.0, -0.4] | -12.95% [-19.3, -5.4] | **0.9381** ([0.831, 1.046] / [0.865, 1.023]) | 1.0224 | 1.0552 [0.976, 1.148] | 1.0314 | -7.79% [-14.5, +0.2] | -12.03% [-18.4, -4.4] | -10.57% [-17.1, -2.9] | -14.62% [-20.8, -7.3] |
| `same_pa_uu` | 1158 (104/16) | 1.0387 | -9.98% [-13.4, -6.0] | -13.69% [-16.9, -9.9] | **0.9316** ([0.868, 0.996] / [0.897, 0.976]) | 1.1312 | 1.0050 [0.966, 1.050] | 1.0538 | -17.03% [-20.2, -13.4] | -20.78% [-23.8, -17.3] | -7.07% [-10.6, -2.9] | -11.34% [-14.7, -7.4] |
| `same_ra_oo` | 1179 (104/16) | 1.0285 | -10.93% [-18.1, -2.6] | -15.37% [-22.2, -7.5] | **0.9106** ([0.802, 1.022] / [0.832, 1.003]) | 1.0483 | 1.0255 [0.944, 1.126] | 1.0575 | -12.51% [-19.5, -4.4] | -16.47% [-23.2, -8.7] | -10.67% [-17.8, -2.4] | -14.72% [-21.5, -6.8] |
| `same_ra_uu` | 1152 (104/16) | 1.0387 | -5.40% [-12.5, +0.2] | -9.29% [-16.1, -4.0] | **0.9805** ([0.909, 1.054] / [0.907, 1.043]) | 1.1680 | 1.0565 [0.976, 1.117] | 1.0656 | -15.43% [-21.7, -10.5] | -19.25% [-25.3, -14.5] | -6.92% [-13.9, -1.4] | -11.18% [-17.8, -6.0] |
| `same_pts_tpm_oo` | 1172 (104/16) | 1.0285 | +22.75% [+13.2, +32.5] | +16.57% [+7.4, +25.9] | **1.2755** ([1.154, 1.398] / [1.171, 1.385]) | 1.4320 | 1.4038 [1.294, 1.516] | 1.3397 | -10.36% [-17.4, -3.2] | -14.36% [-21.1, -7.5] | -8.64% [-15.8, -1.3] | -12.72% [-19.6, -5.7] |
| `same_pts_tpm_uu` | 1171 (104/16) | 1.0387 | +9.15% [+3.4, +16.2] | +4.63% [-0.9, +11.4] | **1.1379** ([1.070, 1.207] / [1.071, 1.215]) | 1.5604 | 1.2253 [1.159, 1.302] | 1.2769 | -25.12% [-29.1, -20.2] | -27.95% [-31.8, -23.2] | -6.80% [-11.7, -0.8] | -11.01% [-15.7, -5.3] |
| `same_pra_oo` | 1179 (104/16) | 1.0285 | -11.85% [-22.1, +1.0] | -16.04% [-25.8, -3.8] | **0.8938** ([0.719, 1.079] / [0.774, 1.037]) | 1.2163 | 1.0905 [0.965, 1.246] | 1.1621 | -24.30% [-33.1, -13.2] | -27.60% [-36.0, -17.1] | -16.40% [-26.1, -4.2] | -20.01% [-29.3, -8.3] |
| `same_pra_uu` | 1152 (104/16) | 1.0387 | +3.13% [-5.6, +10.7] | -1.17% [-9.6, +6.1] | **1.0723** ([0.963, 1.182] / [0.979, 1.152]) | 1.4696 | 1.1911 [1.080, 1.274] | 1.2353 | -26.08% [-32.3, -20.6] | -29.45% [-35.4, -24.2] | -9.64% [-17.3, -3.0] | -13.75% [-21.1, -7.4] |


Reading (HIGH for the arithmetic, since every FBQ-625 number reproduces):
- **`same_pts_tpm_oo`**: positive only at the smeared 1.0285 (+22.75%) and cross-game 1.0854 (+16.57%). Break-even 1.2755. At M_train 1.4320: -10.36%; at 1.05*M_train: -14.36%; at F3 realized fair 1.4038: -8.64%; at fair+5%: -12.72%. Even at the model's own lift 1.3397 ROI is -4.57% [-12.1, +3.1]; at model+5% -8.81% [-16.0, -1.5].
- **`same_pts_tpm_uu`**: break-even 1.1379; at F3 realized fair 1.2253 ROI -6.80% [-11.7, -0.8]; at fair+5% -11.01%.
- **All other NBA cells** are negative even at the smeared cut, except `same_pra_uu` +3.13% [-5.6, +10.7] (CI includes 0).
- The M_breakeven values for `same_pts_tpm_oo` (1.2755) and `same_pts_tpm_uu` (1.1379) are identical to the CoS-087 table, confirming the same panel and the same conclusion.

### NFL / NHL containment pairs

FBQ-625 reports no NFL/NHL F3 real-ask cells (no Dec-2026 quote_time_log series) and makes no synthetic-ask ROI claim there, so there is no NFL/NHL ROI to break. Historical real-vig book_contract pairs (correlation lift hit / fairA*fairB):

| pair | n | lift all seasons (date CI) | by season | OOS const-corr (train 2023-24) dBrier vs indep (date CI) | hypothetical ROI at book-fair product x 1.0854 | x fair | x 1.05 fair |
|---|---:|---|---|---|---:|---:|---:|
| NHL `same_sog_pts_oo` | 3,041 | 1.0472 [0.982, 1.116] | 1.040 / 1.074 / 1.025 | -0.00009 [-0.00048, +0.00031] | -10.11% | -7.02% | -11.20% |
| NHL `same_sog_pts_uu` | 3,041 | 1.2413 [1.172, 1.307] | 1.308 / 1.158 / 1.280 | -0.00176 [-0.00510, +0.00140] | +6.68% [+1.1, +12.7] | -5.97% | -10.20% |
| NFL `same_rec_yds_oo` | 6,354 | 1.5922 [1.537, 1.648] | 1.692 / 1.553 / 1.548 | -0.01678 [-0.02211, -0.01075] | +36.51% | -4.84% | -9.17% |
| NFL `same_rec_yds_uu` | 6,354 | 1.6157 [1.561, 1.668] | 1.528 / 1.605 / 1.695 | -0.02638 [-0.03057, -0.02215] | +38.76% | -4.66% | -9.00% |

The NFL pairs do carry a large, stable correlation lift vs the independent product (LOW-to-MODERATE as a probability fact only). The hypothetical "+36%" at 1.0854 is exactly the same synthetic-cut artifact, computed on book fair products rather than Kalshi asks, and turns negative at fair correlation. No Kalshi NFL/NHL combo prices exist to test it (UNKNOWN execution price).

## 4. CoS-064 hygiene

- **Guardrail 1 (`translated_main_fair`): PASS.** 631,421 banned rows in `fs_parlay_legs.parquet`; loaders filter `consensus_main` (NBA) / `book_contract` (NFL, NHL); consensus_main fair==ask rate 0.0.
- **Guardrail 2 (UTC -> ET `slate_date`): PASS.** F3 loader converts `game_start_utc` to America/New_York; rebuilt panels span ET dates 2026-12-03..2026-12-23 (16 dates), Nov 28-29 excluded. Tau for F3 is fit on all historical seasons (before Dec 2026), so no F3 lookahead in the copula parameter.
- **Guardrail 3 (maker): PASS / not applicable.** No maker ROI claim; shadow diagnostic only.
- **Real-execution pricing gate: FAIL.** 0 real 2-leg containment RFQ quotes; ROI computed at smeared 1.0285/1.0387 and cross-game 1.0854.
- **Multiplicity:** BH<=0.05 = 234/372, Holm = 0. Holm=0 is **not informative by itself** here: with B=2000 the smallest attainable bootstrap p is 1/2001 = 0.0004998, above the Holm first-step threshold 0.05/372 = 0.0001344, so Holm could not pass any test regardless of effect. The decisive failures are the synthetic RFQ price and the independent-product baseline, not Holm.
- Frozen evaluator / blind recompute "PROMOTE_OK" only re-computes the ROI at the smeared cut; it does not validate the cut.

## 5. Disposition and children

- **FBQ-625: KILL as EDGE -> NO EDGE** (HIGH). `SHADOW_RFQ_PROBE_ONLY`: the only valid follow-up is a zero-fill, read-only log of real Kalshi 2-leg same-player `KXNBAPTS + KXNBA3PT` RFQ quotes vs `askA*askB` over >= 15 ET dates / >= 300 pairs; it would need `combo_ask/(askA*askB) < 1.2755` after fees.
- `MASTER_FINDINGS.md`: the FBQ-625 entry exists **only in the uncommitted working tree** (the whole file diff is other bots' uncommitted appends, +175/-0). I downgraded its header and verdict line in the working tree but **did not commit** `MASTER_FINDINGS.md`, because `git commit --only` would also commit those other bots' appends.
- Children (status at ~20:30 PT): **FBQ-649** running (launched 20:18 PT), **FBQ-650** and **FBQ-651** running (started ~20:25 PT), **FBQ-661** queued. All four are built on "FBQ-625 verified EDGE +22.747%" and price combos at the pair2 smear (1.0285/1.0387) and/or 1.0854. Recommend: do not scale `PTS_O + 3PM_O`; treat any child EDGE that relies on those cuts as NO EDGE; redirect children to the real-RFQ probe or to non-RFQ questions. I did not stop or edit any running job or queue file.
