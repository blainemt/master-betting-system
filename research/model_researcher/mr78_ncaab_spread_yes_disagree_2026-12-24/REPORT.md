# MR-78 REPORT — NCAAB alt-spread YES at ask 0.75–0.90, and when the served model is far below the ask

Written Dec 24 2026 ~1:26 AM PT. Paper/research only. No bets, no live wiring, no live DB or daemon touched, nothing pushed.
Prereg: `PREREG.md`, commit f0d48c384 (before any date-split, CI, or replication scoring).
Script: `mr78_score.py`. Numbers: `results.json`, `run.log`.

## Verdict: TESTED NULL — not promoted (moderate confidence)

The pooled positive (+2.75 pp hit vs ask, taker ROI +1.46%) does not survive the chronological holdout, and the model-disagreement subset shrinks to about zero on the holdout and on the replication panel's holdout. Point estimates on the late slice are small and every late CI includes zero.

Caveats first:
- **Prior look.** The pooled quote-log band and the model_p <= 0.60 split were printed during the overnight calibration sweep before this prereg (disclosed in PREREG.md). Only the date split and the replication panel are honest tests, and even those reuse games that exist in the pooled view.
- **Small holdout.** Late slice is 6 PT dates (Dec 16–22/23). Disagreement cell late n=37 (quote log) and n=30 (replication). Wide CIs; a real edge of a few pp cannot be excluded, nor confirmed.
- **Selection.** Quote-time log keeps both sides at a near-tip snapshot; it is not the placed-leg population.
- Early slice (dates <= Dec 13) is where the effect lives. That is the pattern of a sample-dependent result, not a stable mispricing.

## Results (taker fee = ceil(0.07*ask*(1-ask)*100)/100 per contract; CIs game- and date-clustered bootstrap, B=2000, seed 20261224)

Split: early = PT dates <= 2026-12-13; late = PT dates >= 2026-12-16.

### Primary panel — quote-time log, KXNCAAMBSPREAD YES, ask [0.75, 0.90)

| cell | n | games | dates | hit | ask | model | hit−ask | game CI | date CI | taker ROI | ROI game CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| band, all | 391 | 296 | 17 | 0.8440 | 0.8165 | 0.7261 | +2.75 pp | [−1.12, +6.83] | [−1.13, +6.94] | +1.46% | [−3.18, +6.35] |
| band, early | 211 | 166 | 11 | 0.8720 | 0.8126 | 0.7224 | +5.95 pp | [+1.06, +10.23] | [+0.35, +11.87] | +5.26% | [−0.59, +10.39] |
| band, late | 180 | 130 | 6 | 0.8111 | 0.8211 | 0.7322 | −1.00 pp | [−7.95, +5.66] | [−6.43, +2.58] | −2.95% | [−11.21, +5.01] |
| ask−model ≥ 0.15, all | 98 | 69 | 16 | 0.9082 | 0.8124 | 0.5289 | +9.57 pp | [+2.87, +15.24] | [+2.03, +15.47] | +9.62% | [+1.54, +16.43] |
| ask−model ≥ 0.15, early | 61 | 43 | 10 | 0.9344 | 0.8113 | 0.5238 | +12.31 pp | [+5.38, +17.61] | [+5.22, +18.49] | +12.92% | [+4.51, +19.33] |
| ask−model ≥ 0.15, late | 37 | 26 | 6 | 0.8649 | 0.8143 | 0.5374 | +5.05 pp | [−9.97, +16.18] | [−11.52, +16.20] | +4.20% | [−13.77, +17.57] |
| ask−model < 0.15 (model present), all | 207 | 162 | 17 | 0.8116 | 0.8169 | 0.8195 | −0.53 pp | [−6.72, +5.35] | [−7.61, +6.81] | −2.48% | [−9.92, +4.60] |
| ask−model < 0.15, late | 79 | 58 | 6 | 0.7595 | 0.8234 | 0.8234 | −6.39 pp | [−18.36, +4.32] | [−15.74, +8.44] | −9.35% | [−23.81, +3.51] |
| model missing, all | 86 | 68 | 13 | 0.8488 | 0.8202 | — | +2.86 pp | [−5.98, +10.52] | [−10.17, +9.68] | +1.69% | [−8.94, +10.89] |
| band, tight book (yes ask + no ask ≤ 1.10), all | 381 | 293 | 17 | 0.8399 | 0.8160 | 0.7277 | +2.39 pp | [−1.76, +6.33] | [−1.68, +6.66] | +1.02% | [−3.98, +5.75] |
| ask−model ≥ 0.15, tight book, all | 95 | 68 | 15 | 0.9053 | 0.8125 | 0.5325 | +9.27 pp | [+2.52, +14.96] | [+1.65, +15.38] | +9.26% | [+1.11, +16.07] |

Sub-bands (all dates, descriptive): [0.75,0.80) n=140 hit 0.8071 ask 0.7673 (+3.99 pp, ROI +2.52%); [0.80,0.85) n=127 hit 0.8189 ask 0.8220 (−0.31 pp, ROI −2.21%); [0.85,0.90) n=124 hit 0.9113 ask 0.8665 (+4.48 pp, ROI +3.98%). No sub-band CI excludes zero.

### Replication panel — `research/ncaab/ask_gap_diagnosis/contracts.parquet`, last pre-tip capture, official frozen forecast

| cell | n | games | dates | hit | ask | model | hit−ask | game CI | date CI | taker ROI | ROI game CI |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| band, all | 480 | 354 | 20 | 0.8458 | 0.8183 | 0.7769 | +2.75 pp | [−1.08, +6.37] | [−0.61, +6.39] | +1.46% | [−3.13, +5.82] |
| band, early | 284 | 208 | 13 | 0.8592 | 0.8175 | 0.7779 | +4.17 pp | [−0.28, +8.46] | [+0.27, +8.63] | +3.13% | [−2.20, +8.26] |
| band, late | 191 | 142 | 6 | 0.8325 | 0.8194 | 0.7744 | +1.30 pp | [−5.34, +7.14] | [−4.84, +6.23] | −0.22% | [−8.20, +6.78] |
| ask−model ≥ 0.15, all | 88 | 65 | 20 | 0.8977 | 0.8153 | 0.5443 | +8.24 pp | [−0.15, +14.68] | [+1.06, +13.80] | +8.01% | [−2.19, +15.75] |
| ask−model ≥ 0.15, early | 57 | 44 | 13 | 0.9298 | 0.8132 | 0.5927 | +11.67 pp | [+3.76, +17.47] | [+5.37, +16.78] | +12.10% | [+2.54, +19.12] |
| ask−model ≥ 0.15, late | 30 | 20 | 6 | 0.8333 | 0.8180 | 0.4477 | +1.53 pp | [−17.88, +15.39] | [−18.68, +12.89] | +0.04% | [−23.39, +16.73] |

Band overlap between panels: 348 tickers.

### Holm (late-slice tests; conservative p = max of game- and date-clustered ROI p)

- Primary band, late: p 0.516, Holm 1.0
- Secondary disagreement, late: p 0.623, Holm 1.0
- Replication band, late: p 0.989, Holm 1.0
- Replication disagreement, late: p 0.988, Holm 1.0

## Decision against the prereg rule

Promotion required late-holdout taker ROI > 0 with both clustered CI lower bounds > 0, >= 3 slates, Holm q <= 0.05, and replication agreeing with CI lower > 0. Late primary ROI is −2.95% (quote log) and −0.22% (replication). Late disagreement ROI is +4.20% and +0.04%, both CIs crossing zero, Holm 1.0. **Not promoted.**

Forward-tracker cross-check (already known before prereg): the tracker only logs legs with max(model_p, cal_p) >= 0.70, and on that subset NCAAB spread YES [0.75, 0.90) was n=289, hit 0.8131 vs ask 0.8239 (−1.08 pp), ROI −3.05%. The pooled quote-log gain sat mostly in legs the tracker excluded, where the model was far below the ask; that subset does not hold up after Dec 13.

Status: tested null. Do not re-mine this band on the same December dates. A future test needs new, unseen slates (prospective), not another split of Dec 1–23.
