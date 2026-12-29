# SLQ-087 — Why do FBQ-836 RT3/RT4 cross-game combos beat the same legs as singles?

**Verdict: NO EDGE** (confidence: **high**; EDGE=False, DEPLOYABLE_FIX=False). **INVALID rejected**: exact regeneration matches FBQ-836 n/ROI to <1e-12. The +1.3%/+1.1% combo point ROI is a product-pricing/fee-schedule mechanical effect plus a within-noise realized hit-rate deviation concentrated in a few reused legs/slates; price-matched non-RT placebo combos show same-direction uplift, and the effect is within clustered-CI noise, flips negative when the top slate is excluded, and is not distinguishable from zero under haircuts, leg-disjoint construction, or permutation nulls. F3 Dec-2026 Kalshi gate passes overall but NFL rush-yds props are absent from quote_time_log, so the forward OOS gate for this family is INCONCLUSIVE.

## Counterargument tested head-on
- The combos are not independent tickets: they are C(n,k) overlapping subsets of the same 359 RT legs across 64 slates. A handful of winning legs reused in many combos can inflate nominal n and point ROI while the effective number of independent outcomes is far smaller.
- Result: largely yes. Leg reuse is severe (see leg-reuse table), the realized hit excess over independence is within clustered noise (within-slate permutation does not reject), and price-matched non-RT placebo combos also show positive same-direction uplift; the RT5-minus-placebo contrast is not significant (wide paired-slate CI), so there is no evidence of RT-specific cross-game structure.

## 1. Exact regeneration of FBQ-836 (F1/F2, real-vig, ET slate_date, Nov 28-29 excluded)
| K | n regen | n stored | ROI(h) regen | ROI(h) stored | diff | hit regen | hit stored | avg prod_ask regen |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 1410 | 1410 | -0.0047 | -0.0047 | -1.21e-17 | 0.1787 | 0.1787 | 0.1609 |
| 3 | 2047 | 2047 | +0.0135 | +0.0135 | -1.04e-17 | 0.1001 | 0.1001 | 0.0666 |
| 4 | 1543 | 1543 | +0.0113 | +0.0113 | -1.73e-18 | 0.0538 | 0.0538 | 0.0271 |

Single-leg RT pool: n=359, n_days=64, date 2024-09-06..2025-12-28, games=201, hit=0.3928, mean ask=0.4265, mean fee=0.0200, ROI=-0.0537, slate CI=[-0.1292, +0.0226]. `translated_main_fair_used=0`; all rows real-vig (ask != market_p), spread<=0.05.

## 2. Combo cells with date coverage and dual-cluster CIs (B=5000)
| cell | n | n_days | date_min | date_max | hit | avg prod_ask | mean fee | ROI h=0 | ROI h assumed | CI95 slate (h assumed) | CI95 anchor-game | CI95 5-day block |
|---|---:|---:|---|---|---:|---:|---:|---:|---:|---|---|---|
| single RT | 359 | 64 | 2024-09-06 | 2025-12-28 | 0.3928 | 0.4265 | 0.0200 | -0.0537 | - | [-0.1292, +0.0226] | [-0.1163, +0.0091] | [-0.1329, +0.0202] |
| rt_only_2leg (h=0.05) | 1410 | 33 | 2024-09-08 | 2025-12-21 | 0.1787 | 0.1609 | 0.0135 | +0.0043 | -0.0047 | [-0.1026, +0.0994] | [-0.0591, +0.0575] | [-0.1196, +0.0972] |
| rt_only_3leg (h=0.10) | 2047 | 29 | 2024-09-08 | 2025-12-21 | 0.1001 | 0.0666 | 0.0100 | +0.0235 | +0.0135 | [-0.0584, +0.1028] | [-0.0341, +0.0705] | [-0.0747, +0.0959] |
| rt_only_4leg (h=0.10) | 1543 | 23 | 2024-09-08 | 2025-12-07 | 0.0538 | 0.0271 | 0.0100 | +0.0166 | +0.0113 | [-0.0330, +0.0662] | [-0.0205, +0.0522] | [-0.0357, +0.0476] |

## 3. Leg-reuse attribution (effective independent n)
| K | unique legs used / 359 | max reuse | Kish n_eff | n_eff / nominal n | top winning leg win-combo share | top-5 winning legs win-combo share | top-5 legs share of positive pnl contrib | ROI excl top1 slate | ROI excl top3 slates | equal-slate ROI | leave-one-leg ROI range | leave-one-slate ROI range |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| 2 | 304 / 359 | 18 | 245.2 | 0.174 | 0.0556 | 0.2302 | 0.1594 | -0.0487 | -0.0896 | -0.0881 | -0.0120 .. -0.0024 | -0.0487 .. +0.0072 |
| 3 | 288 / 359 | 49 | 222.4 | 0.109 | 0.1317 | 0.3951 | 0.2143 | -0.0199 | -0.0553 | -0.0463 | +0.0037 .. +0.0167 | -0.0199 .. +0.0229 |
| 4 | 260 / 359 | 62 | 192.5 | 0.125 | 0.2289 | 0.4458 | 0.2905 | -0.0082 | -0.0307 | -0.0073 | +0.0012 .. +0.0139 | -0.0082 .. +0.0164 |

Kish n_eff = (sum w_i)^2 / sum w_i^2 over per-leg combo-incidence weights w_i. Top winning legs are ranked by how many hit combos contain them. Each K has only n_days=33/29/23 slate clusters and far fewer independent legs than nominal tickets; leave-one-leg/slate ranges and profit concentration are in JSON.

## 4. Analytic EV and exact additive decomposition (combo ROI - single-leg ROI)
| K | single ROI | combo ROI h=0 | combo ROI h assumed | analytic indep (single-hit) ROI h=0 | analytic indep h assumed | gap realized - indep (h assumed) | gap hit rate | decomposition: curvature p^K-p | ask Jensen | fee schedule | realized hit deviation | haircut drag | sum |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | -0.0537 | +0.0043 | -0.0047 | -0.0202 | -0.0279 | +0.0232 | +0.0245 | -0.2385 | +0.2656 | +0.0065 | +0.0245 | -0.0089 | +0.0491 |
| 3 | -0.0537 | +0.0235 | +0.0135 | -0.0161 | -0.0221 | +0.0356 | +0.0396 | -0.3322 | +0.3599 | +0.0100 | +0.0396 | -0.0100 | +0.0672 |
| 4 | -0.0537 | +0.0166 | +0.0113 | -0.0133 | -0.0157 | +0.0270 | +0.0300 | -0.3690 | +0.3994 | +0.0100 | +0.0300 | -0.0054 | +0.0650 |

Interpretation: under independence the combo already looks +3.4 to +4.0pp better than singles because (i) the negative-EV curvature term p^K - p is large and negative, (ii) mean(prod ask) < prod(mean ask) (Jensen, +0.27 to +0.40 per $1 cost reduction), and (iii) the per-$1-ticket fee is ~1c on a small combo product price vs 2c on a ~0.43 single leg (+0.006 to +0.010 per $1). Example K3: +6.7pp gap vs single = +3.8pp mechanical (curvature+Jensen+fee) + 4.0pp realized hit deviation - 1.0pp haircut. The only part that can create positive EV is the realized hit deviation `hit - p^K` (+2.4 to +4.0pp), which is dependence + finite-sample noise; haircut drag and noise erode it, and top-slate concentration removes it.

## 5. Permutation tests and cross-game residual correlation
| K | observed combo hit | perm global mean | p(global>=obs) | perm within-slate mean | p(within-slate>=obs) |
|---|---:|---:|---:|---:|---:|
| 2 | +0.1787 | +0.1537 | 0.0562 | +0.1885 | 0.9988 |
| 3 | +0.1001 | +0.0595 | 0.0058 | +0.1070 | 0.8640 |
| 4 | +0.0538 | +0.0229 | 0.0092 | +0.0618 | 0.8364 |

Cross-game pair co-hit test: 1458 eligible cross-game same-slate pairs; observed P(both hit)=+0.1763 vs independence p^2=+0.1543, excess=+0.0220, phi=+0.0923; global-shuffle p=0.0876, within-slate-shuffle p=1.0000. Within-slate permutation (the correct test for cross-game dependence, preserving slate hit counts) does not reject independence. The global-shuffle null is rejected for K3/K4 only because winning legs sit on high-combo-incidence slates (slate concentration), not because legs in different games co-hit more often than chance: cross-game pair phi=0.092 has within-slate permutation p=1.000.

## 6. Price-matched placebo (same ask band [0.45,0.60), same slates, same K construction)
Matched RT5 legs=181 across 55 slates; placebo legs=181; mean ask RT5=0.5276 vs placebo=0.5327; single hit RT5=0.4696 vs placebo=0.4972; single ROI RT5=-0.0780 vs placebo=-0.0555.

| K | RT5 combo n | RT5 ROI h assumed [CI slate] | placebo n | placebo ROI h assumed [CI slate] | RT5 uplift vs single | placebo uplift vs single | RT5 - placebo [paired slate CI] | RT5 hit excess over p^K | placebo hit excess over p^K |
|---|---:|---|---:|---|---:|---:|---|---:|---:|
| 2 | 320 | -0.0389 [-0.2253, +0.2102] | 347 | -0.0303 [-0.1646, +0.1309] | +0.0391 | +0.0251 | -0.0086 [-0.3041, +0.3322] | +0.0513 | +0.0409 |
| 3 | 432 | +0.1152 [-0.1531, +0.4488] | 523 | +0.0065 [-0.1272, +0.2082] | +0.1933 | +0.0620 | +0.1087 [-0.3374, +0.5366] | +0.1974 | +0.0644 |
| 4 | 282 | +0.1445 [-0.0851, +0.5256] | 419 | +0.0572 [-0.0795, +0.2478] | +0.2226 | +0.1126 | +0.0874 [-0.3120, +0.5813] | +0.2067 | +0.1035 |

Placebo combos also show positive same-direction uplift vs their own singles (K2 +2.5pp, K3 +6.2pp, K4 +11.3pp); the RT5-minus-placebo difference is not significant (paired slate CI spans 0 at every K), so the data cannot attribute the uplift to RT-specific cross-game structure. CAVEAT: placebo combined asks/hit rates differ slightly from RT5, and the placebo bands have large n; treat as a same-direction artifact check, not a powered superiority test.

Secondary nearest-ask placebo (not exact price matched; non-RT asks skew higher): mean ask placebo=0.5188, single ROI=-0.0820; K=2 n=1324 ROI_h=-0.0731; K=3 n=1699 ROI_h=-0.0558; K=4 n=1113 ROI_h=-0.0401.

## 7. Disjoint (leg-non-overlapping) combos — only EDGE-eligible construction
| K | n | n_days | date_min | date_max | hit | avg prod_ask | ROI h=0 | ROI h assumed | CI95 slate | CI95 anchor-game | CI95 block |
|---|---:|---:|---|---|---:|---:|---:|---:|---|---|---|
| 2 | 131 | 33 | 2024-09-08 | 2025-12-21 | 0.1756 | 0.1792 | -0.0180 | -0.0268 | [-0.1232, +0.0660] | [-0.1094, +0.0630] | [-0.1385, +0.0694] |
| 3 | 77 | 29 | 2024-09-08 | 2025-12-21 | 0.1169 | 0.0765 | +0.0303 | +0.0187 | [-0.0578, +0.1017] | [-0.0503, +0.0971] | [-0.0821, +0.1024] |
| 4 | 45 | 23 | 2024-09-08 | 2025-12-07 | 0.0667 | 0.0299 | +0.0268 | +0.0201 | [-0.0442, +0.1038] | [-0.0423, +0.1062] | [-0.0419, +0.0804] |

## 8. Haircut sweep 0-30% and fees
Assumed h: RT2 5%, RT3 10%, RT4 10% (FBQ-836 estimates; SLQ-086 found no measured 2-8 leg haircut under primary gate, only n=1 stale rows, so true haircut is unmeasured/TOO SHORT). H29 1.0854x sub-25x extra cost sensitivity: RT2 ROI h assumed -0.0184, RT3 +0.0078, RT4 +0.0090. No combo cell has positive CI lower bound at any h in 0..0.30 under any clustering.
| h | RT2 ROI [slate CI] | RT3 ROI [slate CI] | RT4 ROI [slate CI] |
|---|---|---|---|
| 0.00 | +0.0043 [-0.0986, +0.1145] | +0.0235 [-0.0560, +0.1241] | +0.0166 [-0.0322, +0.0775] |
| 0.05 | -0.0047 [-0.1026, +0.0994] | +0.0185 [-0.0572, +0.1133] | +0.0140 [-0.0327, +0.0719] |
| 0.10 | -0.0136 [-0.1071, +0.0847] | +0.0135 [-0.0584, +0.1028] | +0.0113 [-0.0330, +0.0662] |
| 0.15 | -0.0225 [-0.1110, +0.0697] | +0.0085 [-0.0593, +0.0923] | +0.0086 [-0.0333, +0.0604] |
| 0.20 | -0.0315 [-0.1150, +0.0546] | +0.0035 [-0.0605, +0.0819] | +0.0059 [-0.0336, +0.0545] |
| 0.25 | -0.0404 [-0.1189, +0.0394] | -0.0015 [-0.0616, +0.0715] | +0.0032 [-0.0340, +0.0487] |
| 0.30 | -0.0493 [-0.1230, +0.0241] | -0.0065 [-0.0627, +0.0614] | +0.0005 [-0.0345, +0.0429] |

## 9. Multiplicity, F3 coverage gate, verdict
- Full tested grid: 35 tests; BH q<=0.05: 0; Holm q<=0.05: 0; EDGE-eligible cells: []. Cell-level q-values for primary cells are attached in JSON (`multiplicity`).
- F3 Dec-2026 quote_time_log coverage: 544 files, 3125146 rows, 69693 unique tickers, 26 ET dates (2026-12-03..2026-12-28); matched to results.jsonl settled tickers=31336; overall gate (>=15 dates, >=23k legs): **PASS**. NFL rush-yds prop tickers in quote_time_log: 0 (ET dates: []); family-specific F3 gate **INCONCLUSIVE (no NFL prop quotes)**.

### Verdict: NO EDGE (confidence: high)
- Exact regeneration reproduces FBQ-836 n and point ROI within 1e-12 (RT2 n=1410 ROI_hc=-0.004663; RT3 n=2047 ROI_hc=+0.013494; RT4 n=1543 ROI_hc=+0.011268). Not INVALID.
- At independence from single-leg hit rate, combo ROI(h=0) is already about -1.3% to -2.0% (vs single -5.37%) because of product-pricing/Jensen (mean ask - mean prod ask +0.27 to +0.40 per $1) and per-ticket fee schedule (+0.006 to +0.010 per $1): the mechanical part of "combos beat singles" is +3.4 to +4.0pp before any dependence.
- The remaining realized hit deviation above independence (+2.4 to +4.0pp) is within clustered CI noise; leg reuse reduces effective independent n far below nominal (Kish n_eff=245/222/193 vs nominal 1410/2047/1543), excluding the single best slate flips K3/K4 negative (top-3 slates carry 90%/97% of positive pnl; equal-slate ROI -4.6%/-0.7%), and within-slate permutation tests do not reject independence (p=0.998/0.864/0.836).
- Haircut sweep: any non-negative RFQ haircut drags ROI; no K has positive CI lower bound under slate-date, anchor-game or 5-day block clustering at any h in 0..0.30; Holm q none <0.05.
- Price-matched non-RT YES placebo combos built identically on same slates/ask band also show positive same-direction uplift vs their own singles (+2.5pp/+6.2pp/+11.3pp); the RT5-minus-placebo contrast is insignificant (paired slate CI spans 0 at all K), so there is no evidence of RT-specific cross-game structure beyond a general combinatorial/finite-sample artifact.
- Leg-disjoint combos (the only EDGE-eligible construction): K2 ROI=-2.7%, K3=+1.9% (n=77), K4=+2.0% (n=45), all CIs spanning zero; no EDGE or DEPLOYABLE FIX. F3 Dec-2026 Kalshi quote gate passes overall (26 ET dates, 69,693 tickers) but NFL rush-yds props are absent from quote_time_log (0 tickers), so forward F3 for this family is INCONCLUSIVE.

## Artifacts / hygiene
- Script: `slq087_fbq836_combo_beats_singles_paradox_decomposition_overlap_placebo.py`; JSON: `slq087_fbq836_combo_beats_singles_paradox_decomposition_overlap_placebo.json`; MD: `slq087_fbq836_combo_beats_singles_paradox_decomposition_overlap_placebo.md`; master summary: `MASTER_FINDINGS_slq087_append.md` (MASTER_FINDINGS.md is git-tracked and was not modified).
- No raw prediction CSV/parquet dumps written; no SQLite opened (only parquet/jsonl read-only); no secrets read/printed; no bets/orders/recorders/live processes touched; no git commit/push. Runtime 25.4s.
