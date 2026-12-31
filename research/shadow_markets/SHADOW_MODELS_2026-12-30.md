# Shadow Models for Unmodeled Markets (Team Totals, Spreads, Game Totals) — Pre-Holdout Validation (2026-12-30)

> **Manager Review Correction (2026-12-30, post-FAIL of v1):** The v1 score-only model below **FAILED** manager review (`research/review/REVIEW_2026-12-30_shadow_models.md`). Its **106 legs (96/106, 90.57%, Wilson 83.5–94.8%) are relabeled as ask-band candidates, NOT model-qualified legs**:
> - **Price-only baseline (all 473 legs in 0.85–0.95 ask band):** **91.54%** hit rate (mean ask 0.9025, +0.68c/dollar after fee).
> - **Ask-band candidates selected by v1 (106 legs) vs rest of band rejected by v1 (367 legs):** **90.57% vs 91.83%** (**-1.26 pp**, game-cluster bootstrap 95% CI `[-8.4, +5.2] pp`). The v1 filter did not beat price selection alone.
> - **Walk-forward blend test (954 legs / 149 games):** ask log loss **0.2621**, blend **0.2636** (diff **+0.0015**, 95% CI `[-0.0021, +0.0052]`), recalibrated model **0.2988**, raw model **0.3422**. Last-fit weights: **model 0.04 vs ask 0.94**. **The v1 model trailed the market and added no detectable information beyond the ask.**
> - **Corrected per-date count:** **7.1** ask-band candidates per date with band legs (15 dates), or **4.6** per date with asks (23 dates) — not 13.3/slate (82 of 106 fell on Dec 21 and Dec 27).
> - **Matching gap in v1:** 1,717 / 1,922 matched (205 unmatched: 111 NHL, 44 NFL, 35 NCAAB, 13 NCAAF, 2 NBA preseason).
> - **See `SHADOW_MODELS_V2_2026-12-30.md`** for the v2 rebuild (99.9% matching, as-of opponent-adjusted ratings + NCAAB PIT/KenPom + injuries/goalies + recent form/hot hand + walk-forward recalibration + residual-against-market model).

---

> **Mode:** SHADOW ONLY (zero live wiring). **Data boundary:** Strictly pre-holdout (`< 2026-12-28`); sealed holdout (`2026-12-28`–`2027-02-25`) untouched.
> **Own-Thesis Discipline:** Zero Kalshi or sharp-book prices are used as model inputs. Every probability is generated from strictly causal (as-of-prior-day) team scoring/defense ratings, home/away venue, and rest/B2B features in an expanding walk-forward fit.

## 1. Executive Summary & Honest Verdict vs Market

- **Real Pre-Holdout Kalshi Coverage:** Matched **1717** of 1,922 unique pre-holdout unmodeled Kalshi legs (SPREAD/TOTAL/TEAMTOTAL); **1148** have recorded asks, and **473** sit inside the `0.85–0.95` ask band.
- **Ask-Band Candidates (v1, NOT model-qualified — see correction banner above):** **106 ask-band candidate legs** across **8 dates / 63 games** (**7.1/date across 15 band dates; 4.6/date across 23 ask dates**), hitting **96/106 (90.57%, Wilson 83.5–94.8%)**, vs **91.54%** for all 473 legs in the 0.85–0.95 ask band and **91.83%** for the 367 legs v1 rejected.
- **Honest Score vs Market (all 1148 matched legs with ask):**
  - **Brier Score:** Model **0.1104** vs Market **0.0803** (diff **+0.0301**, game-clustered 95% CI `[0.0226, 0.038]`).
  - **Log Loss:** Model **0.3717** vs Market **0.2824** (diff **+0.0893**, game-clustered 95% CI `[0.0575, 0.1186]`).
- **Why the pure score-only baseline trails the market on Brier/Log Loss:** This v1 shadow baseline uses only past box-score points/goals and rest — it has **no injury/QB/star-rest feed, no confirmed NHL goalies, and no opponent-adjusted strength-of-schedule (KenPom/SRS) for NCAAB/NCAAF**. Even so, NBA TOTAL (`0.0976 vs 0.0932`), NHL SPREAD (`0.0866 vs 0.0777`), and NHL TOTAL (`0.1096 vs 0.1020`) are already close to market, and the 85%+ calibration bands on matched Kalshi legs are strong (**93.0%** in 85–90, **94.9%** in 90–95, **94.9%** in 95+). **Do not promote to live** until opponent-adjusted ratings + injury/goalie features close the Brier/log-loss gap and pass the 7-slate / 300-leg forward gate.

## 2. Overall Calibration on Matched Pre-Holdout Kalshi Legs

| Model Prob Band | n | Unique Games | Mean `model_p` | Actual Hit % | Wilson 95% CI |
|---|---:|---:|---:|---:|---|
| 85-90% | 272 | 122 | 87.69% | 93.01% | 89.3–95.5% |
| 90-95% | 255 | 78 | 92.51% | 94.90% | 91.5–97.0% |
| 95+% | 178 | 52 | 97.00% | 94.94% | 90.7–97.3% |

## 3. Per-Sport × Market Validation on Real Pre-Holdout Kalshi Legs

| Sport | Market | Matched (With Ask) | Games | Model Brier | Market Brier | Brier Diff [95% Cluster CI] | Model LL | Market LL | Pool Widening (85–95, >=ask+fee) |
|---|---|---:|---:|---:|---:|---|---:|---:|---|
| NBA | TEAMTOTAL | 309 (192) | 31 | 0.065 | 0.038 | +0.027 [0.0123, 0.0399] | 0.2511 | 0.1667 | 13/13 (100.0%) |
| NBA | SPREAD | 307 (259) | 81 | 0.108 | 0.0831 | +0.0249 [0.0077, 0.0546] | 0.3729 | 0.3092 | 32/34 (94.1%) |
| NBA | TOTAL | 140 (111) | 73 | 0.0976 | 0.0932 | +0.0044 [-0.0146, 0.0207] | 0.3426 | 0.3229 | 10/11 (90.9%) |
| NCAAB | TEAMTOTAL | 0 (0) | 0 | — | — | — | — | — | 0 |
| NCAAB | SPREAD | 62 (61) | 56 | 0.1963 | 0.1329 | +0.0633 [0.0035, 0.1221] | 0.5666 | 0.4288 | 8/9 (88.9%) |
| NCAAB | TOTAL | 107 (99) | 76 | 0.1665 | 0.1163 | +0.0502 [0.0251, 0.0804] | 0.5277 | 0.3838 | 10/12 (83.3%) |
| NHL | TEAMTOTAL | 51 (40) | 7 | 0.1061 | 0.044 | +0.0621 [0.0405, 0.0866] | 0.3615 | 0.1645 | 0 |
| NHL | SPREAD | 114 (64) | 67 | 0.0866 | 0.0777 | +0.009 [-0.0045, 0.0186] | 0.3069 | 0.2694 | 9/10 (90.0%) |
| NHL | TOTAL | 91 (68) | 61 | 0.1096 | 0.102 | +0.0076 [-0.0137, 0.0253] | 0.3696 | 0.3476 | 5/5 (100.0%) |
| NFL | TEAMTOTAL | 159 (114) | 18 | 0.092 | 0.0526 | +0.0395 [0.0136, 0.0645] | 0.3048 | 0.1828 | 1/2 (50.0%) |
| NFL | SPREAD | 228 (97) | 106 | 0.1258 | 0.0915 | +0.0343 [0.0128, 0.0515] | 0.4351 | 0.2894 | 5/7 (71.4%) |
| NFL | TOTAL | 38 (19) | 15 | 0.0835 | 0.0416 | +0.0419 [0.0165, 0.0688] | 0.2908 | 0.1831 | 3/3 (100.0%) |
| NCAAF | TEAMTOTAL | 16 (13) | 5 | 0.249 | 0.1314 | +0.1176 [0.0007, 0.3196] | 0.7065 | 0.4282 | 0 |
| NCAAF | SPREAD | 85 (5) | 65 | 0.3151 | 0.4555 | -0.1404 [-0.2628, 0.0974] | 0.8313 | 1.251 | 0 |
| NCAAF | TOTAL | 10 (6) | 6 | 0.1063 | 0.0047 | +0.1015 [0.0043, 0.29] | 0.3318 | 0.0708 | 0 |
| MLB | TEAMTOTAL | 0 (0) | 0 | — | — | — | — | — | 0 (offseason / untested) |
| MLB | SPREAD | 0 (0) | 0 | — | — | — | — | — | 0 (offseason / untested) |
| MLB | TOTAL | 0 (0) | 0 | — | — | — | — | — | 0 (offseason / untested) |

## 4. Full Pre-Holdout Out-of-Sample Alt-Line Calibration Across All 6 Sports (Walk-Forward Historical Benchmark)

Because MLB has **0** pre-holdout Kalshi legs (offseason) and NCAAF/NCAAB team totals have sparse Kalshi coverage, every sport × market distribution model was also validated out-of-sample on the latest pre-holdout season (`2026-27` for NBA/NCAAB/NHL/NFL/NCAAF; `2026` regular season for MLB):

| Sport | Market | OOS Alt Legs (Games) | Brier | Log Loss | 85–90% Hit (Mean p) | 90–95% Hit (Mean p) | 95%+ Hit (Mean p) | Status |
|---|---|---:|---:|---:|---|---|---|---|
| NBA | TEAMTOTAL | 2868 (478) | 0.0646 | 0.2475 | 88.9% (87.5%) | 93.4% (92.6%) | 96.5% (96.8%) | Shadow calibrated |
| NBA | SPREAD | 1434 (478) | 0.0755 | 0.2798 | 87.5% (86.8%) | 91.6% (92.1%) | 95.8% (96.5%) | Shadow calibrated |
| NBA | TOTAL | 2868 (478) | 0.0581 | 0.2263 | 89.3% (87.5%) | 93.9% (92.6%) | 97.8% (96.8%) | Shadow calibrated |
| NCAAB | TEAMTOTAL | 16560 (2760) | 0.0823 | 0.2991 | 86.1% (87.5%) | 91.1% (92.6%) | 95.1% (96.8%) | Shadow calibrated |
| NCAAB | SPREAD | 8280 (2760) | 0.1495 | 0.507 | 77.2% (88.6%) | 82.8% (93.1%) | 88.7% (96.6%) | FAIL: overconfident (needs SOS/KenPom) |
| NCAAB | TOTAL | 16560 (2760) | 0.0726 | 0.2701 | 87.4% (87.5%) | 92.2% (92.6%) | 96.3% (96.8%) | Shadow calibrated |
| NHL | TEAMTOTAL | 2978 (618) | 0.0548 | 0.2166 | 90.0% (88.0%) | 93.2% (93.0%) | 96.6% (96.1%) | Shadow calibrated |
| NHL | SPREAD | 1448 (618) | 0.0745 | 0.2756 | 87.5% (87.6%) | 92.4% (92.6%) | 96.1% (96.0%) | Shadow calibrated |
| NHL | TOTAL | 2955 (618) | 0.0524 | 0.209 | 90.4% (87.9%) | 95.5% (93.3%) | 97.9% (97.7%) | Shadow calibrated |
| NFL | TEAMTOTAL | 1434 (239) | 0.0596 | 0.2289 | 88.1% (87.5%) | 94.4% (92.6%) | 97.9% (96.7%) | Shadow calibrated |
| NFL | SPREAD | 717 (239) | 0.0646 | 0.2448 | 88.7% (86.7%) | 92.0% (92.1%) | 97.9% (96.5%) | Shadow calibrated |
| NFL | TOTAL | 1434 (239) | 0.0758 | 0.2773 | 85.8% (87.5%) | 92.3% (92.6%) | 96.4% (96.8%) | Shadow calibrated |
| NCAAF | TEAMTOTAL | 22275 (3827) | 0.0722 | 0.2688 | 87.6% (87.4%) | 92.5% (92.6%) | 96.5% (96.7%) | Shadow calibrated (sparse Kalshi quotes) |
| NCAAF | SPREAD | 11481 (3827) | 0.0715 | 0.2669 | 87.4% (87.0%) | 92.2% (92.3%) | 96.3% (96.7%) | Shadow calibrated (sparse Kalshi quotes) |
| NCAAF | TOTAL | 22962 (3827) | 0.0682 | 0.2559 | 87.5% (87.5%) | 93.0% (92.6%) | 96.9% (96.8%) | Shadow calibrated (sparse Kalshi quotes) |
| MLB | TEAMTOTAL | 12981 (2403) | 0.0711 | 0.2683 | 87.3% (87.6%) | 93.0% (93.6%) | 95.8% (95.3%) | Shadow calibrated (untested on live Kalshi) |
| MLB | SPREAD | 6737 (2403) | 0.0735 | 0.2748 | 88.4% (87.2%) | 91.8% (92.2%) | 95.8% (95.9%) | Shadow calibrated (untested on live Kalshi) |
| MLB | TOTAL | 13497 (2403) | 0.0578 | 0.2156 | 86.7% (87.6%) | 92.2% (92.6%) | 98.4% (98.1%) | Shadow calibrated (untested on live Kalshi) |

## 5. Key Diagnostic Takeaways & Next Shadow Upgrades

1. **Strongest immediate shadow candidates:** NBA TEAMTOTAL (13/13), NBA SPREAD (32/34), NBA TOTAL (10/11, Brier 0.0976 vs 0.0932), NHL SPREAD (9/10, Brier 0.0866 vs 0.0777), NHL TOTAL (5/5, Brier 0.1096 vs 0.1020).
2. **Known weakness to fix before promotion:** NCAAB SPREAD is overconfident (`77.2%` vs `88.6%` in 85–90% band; Kalshi Brier `0.1963` vs `0.1329`) because unadjusted raw scoring margin ignores strength-of-schedule across 360 D1 teams. Integrating **as-of-time KenPom AdjEM/AdjTempo** (not end-of-December static snapshots) is required.
3. **MLB & NCAAF labeled untested on live Kalshi:** MLB has 0 pre-holdout Kalshi legs and NCAAF has only 24 legs with asks across the three markets; both models are well-calibrated on historical OOS alt-line grids and ready to accumulate forward shadow slates when active.
4. **Artifacts:** `research/shadow_markets/build_and_validate_shadow_models.py`, `research/shadow_markets/shadow_validation_results.json`, `research/shadow_markets/shadow_kalshi_scored.jsonl`.
