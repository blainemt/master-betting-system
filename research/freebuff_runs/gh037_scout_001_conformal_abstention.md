# GH-037 — Distribution-free conformal lower bounds for 80–95% prop legs under date/slate shift

**Verdict: NO EDGE** · Research only · Strict chronological walk-forward OOS · No bets, no trading APIs, no SQLite used, no live production changes.

**EDGE=False, DEPLOYABLE_FIX=False.** Distribution-free conformal/CQR lower bounds did not produce a non-negative fee-adjusted OOS edge. The gate mostly abstained on 100% of NBA/NCAAB 90%+ legs, or admitted one date-shifted block at a loss. Raw 90%+ NCAAB/NBA overconfidence is real but negative-edge.

## Hypothesis

A conformal/CQR-calibrated lower confidence bound on `P(leg hits)` that must exceed `ask + fee` before admitting a leg will reduce overconfident NCAAB and NBA 90%+ selections and yield non-negative fee-adjusted OOS edge, even though point-calibrated maps fail.

## Data and guardrails

| Panel | Role | Rows / coverage |
|---|---|---:|
| `kalshi_85_95.parquet` (from real Kalshi extract `kalshi_legs_85_95.csv.gz`) | **Primary executable test** | 50,022 raw / 234 dates; Nov 28–29 excluded → 49,100 rows / 230 dates; OOS test B1–B5 **46,210 rows / 83 dates** |
| `panel_entries.parquet` (quote_time_log + results.jsonl via GH-036) | F3 Dec-2026 real-quote test | h=60: 53,839 entries/legs, 18 ET dates (`2026-12-03..2026-12-25`); 80–95 band **15,019**; F3 gate **PASS** (≥15 dates, ≥23k legs); test B1–B3 **10,659** |
| `real_distinct_legs.parquet` | Secondary real-ticket features | 80–95 band **6,661 rows / 42 ET dates** after Nov 28–29 exclusion; test B1–B3 **5,200**; 645 rows use `placed_date` fallback because `start` is missing |
| `hist_legs.parquet` (from `prior_legs.parquet`) | Historical multi-season base models | 315,288 rows after Nov 28–29 exclusion / 584 dates; real-vig `consensus_main` 146,292, `book_contract` 101,664, `book_game_contract` 67,332; **0 `translated_main_fair` rows**; **non-executable** book/fair prices |
| `nhl_dataset.parquet` (from `fs_nhl_dataset.parquet`) | Count-CQR coverage | 161,297 rows; 145,821 non-missing feature rows for `y_points`/`y_sog` |

- **Named fs datasets:** `fs_nba_dataset.parquet`, `fs_nfl_dataset.parquet`, and `fs_ncaab_dataset.parquet` were not present locally. The historical arm therefore used the verified real-vig `prior_legs` panel as the multi-season substitute; only `fs_nhl_dataset.parquet` was available and used for count-CQR coverage.
- **No SQLite opened** (`odds_hist.db` not touched); market-implied probabilities came from the verified panel fair prices and real Kalshi/F3 quote extracts.
- **Fees:** exact taker `ceil(0.07 * p * (1−p) * 100) / 100`, which is 1.00c across the 85–95 band. **No `translated_main_fair`**, **no maker ROI claim**.
- **ETH/slate dates:** F3 `slate_et` used directly; UTC `start` timestamps converted to America/New_York ET before date-block assignment. Nov 28–29 excluded everywhere.
- **Multiplicity / CIs:** 1,000-replicate date-clustered and game-clustered percentile bootstrap CIs; BH and Holm over each arm's primary test family.

## Walk-forward design

- **Kalshi 85–95:** chronological date blocks. B0 (2025-11-03..2026-09-30, 2,890 rows) fit/cal; test B1 (2026-10-01..10-20, 5,294), B2 (10-21..10-31, 3,846), B3 (11-01..11-15, 11,199), B4 (11-16..11-30, 9,079), B5 (12-01..12-31, 16,792). Within each fold, all earlier blocks are split 70/30 by date into fit/cal, then frozen before the test block.
- **F3 panel:** 80–95 blocks B0 12-01..12-08, B1 12-09..12-12, B2 12-13..12-18, B3 12-19..12-31; test B1–B3.
- **Real distinct:** 80–95 blocks B0 2026-01-01..11-30, B1 12-01..12-15, B2 12-16..12-26, B3 12-27..12-31; test B1–B3.
- **Historical:** NBA F1 2023-24→2024-25, F2 2023-24+2024-25→2025-26; NCAAB F2 2024-25→2025-26; NFL F1 2023-24→2024-25, F2 2023-24+2024-25→2025-26; NHL F1 2023-24→2024-25.
- **Methods:** split conformal signed score `p−y` (alpha 0.05/0.10/0.20); recency-weighted conformal (tau=30d historical, 7d F3, 14d real); Mondrian binomial Clopper-Pearson 90% lower bounds by sport×band and sport×leg_type/market; LightGBM offset-over-market-logit with split/weighted conformal; CQR count bounds using LightGBM 0.10/0.90 quantiles for NBA/NFL/NHL and `fs_nhl` `y_points`/`y_sog`.

## Results — primary real Kalshi 85–95 OOS

Test n=46,210 / 83 ET dates. `edge = hit − ask − fee`. q_BH is over 78 method×scope tests; min q_BH across the family is **0.795**, and 0 tests pass BH/Holm at 0.05.

| Method | Selected | Hit | Ask | Edge | 95% date CI | ROI | q_BH |
|---|---:|---:|---:|---:|---|---:|---:|
| Raw ask | 46,210 | 0.8873 | 0.9037 | **−0.0264** | [−0.0312, −0.0215] | −0.0289 | 1.000 |
| Point isotonic | 1,847 | 0.8852 | 0.9100 | −0.0348 | [−0.0497, −0.0179] | −0.0378 | 1.000 |
| Split conformal ask α=0.05 | 0 | — | — | — | — | — | — |
| Split conformal ask α=0.10 | 5,294 | 0.8810 | 0.9014 | −0.0304 | [−0.0404, −0.0201] | −0.0333 | 1.000 |
| Weighted conformal ask α=0.10 | 5,294 | 0.8810 | 0.9014 | −0.0304 | [−0.0404, −0.0201] | −0.0333 | 1.000 |
| Split conformal ask α=0.20 | 46,210 | 0.8873 | 0.9037 | −0.0264 | [−0.0312, −0.0215] | −0.0289 | 1.000 |
| Split conformal isotonic α=0.10 | 4,485 | 0.8867 | 0.9097 | −0.0330 | [−0.0454, −0.0204] | −0.0359 | 1.000 |
| Weighted conformal isotonic α=0.10 | 4,485 | 0.8867 | 0.9097 | −0.0330 | [−0.0454, −0.0204] | −0.0359 | 1.000 |
| Mondrian sport×band NB 90% | 2,360 | 0.8470 | 0.8668 | −0.0298 | [−0.0498, −0.0084] | −0.0340 | 1.000 |
| Mondrian sport×leg_type NB 90% | 8,422 | 0.8510 | 0.8619 | −0.0209 | [−0.0280, −0.0132] | −0.0240 | 1.000 |
| LGBM point | 9,915 | 0.8950 | 0.9100 | −0.0250 | [−0.0330, −0.0163] | −0.0272 | 1.000 |
| LGBM + split conformal α=0.10 | 3,920 | 0.8939 | 0.9077 | −0.0239 | [−0.0397, −0.0140] | −0.0260 | 1.000 |
| LGBM + weighted conformal α=0.10 | 3,954 | 0.8935 | 0.9076 | −0.0241 | [−0.0396, −0.0143] | −0.0263 | 1.000 |

**The only positive method×sport cells are small and non-significant:** point_iso NHL +4.15pp (26 selected), Mondrian sport×band NFL +2.32pp (197), Mondrian sport×band NHL +0.70pp (220), Mondrian sport×leg_type NHL +0.64pp (486); all have q_BH ≥ 0.795.

### Why the conformal gate produced no edge

Split/weighted conformal ask α=0.10 admitted exactly the B1 block (5,294/5,294 rows). In B1, the earlier B0 calibration had miss rate **9.17% (<10%)**, so the 90th percentile of `ask−hit` was negative (≈ −0.05) and `L = ask − q` cleared ask+fee for every B1 row. Realized B1 edge was **−3.04pp**. For B2–B5, calibration miss rates were >10%, the 90th percentile jumped to ≈ +0.86, and the gate admitted **0** rows. This is the date/slate-shift failure mode: a 90% conformal threshold flips from accepting everything to accepting nothing when the calibration miss rate crosses 10%.

### NCAAB/NBA 90%+ overconfidence and abstention

Raw 90%+ overconfidence is confirmed in the real Kalshi extract (test, post-Nov-28-29):

| Sport | All n | All hit / ask / edge | ≥0.90 n | ≥0.90 hit / ask / edge |
|---|---:|---|---:|---|
| NBA | 13,334 | 0.8918 / 0.9035 / −0.0217 | 7,937 | 0.9109 / 0.9258 / −0.0249 |
| NCAAB | 15,311 | 0.8873 / 0.9062 / −0.0289 | 9,593 | 0.9073 / 0.9272 / −0.0299 |
| NCAAF | 10,159 | 0.8723 / 0.9005 / −0.0382 | 5,552 | 0.8970 / 0.9251 / −0.0382 |
| NFL | 5,249 | 0.9026 / 0.9058 / −0.0132 | 3,258 | 0.9220 / 0.9272 / −0.0151 |
| NHL | 2,157 | 0.8924 / 0.8962 / −0.0137 | 1,097 | 0.9098 / 0.9220 / −0.0223 |

| Gate on NBA/NCAAB 90%+ | NCAAB abstention / selected edge | NBA abstention / selected edge |
|---|---:|---:|
| Point isotonic | 95.66% / −0.0330 (n=416) | 96.91% / −0.0465 (n=245) |
| Split ask α=0.10 | 100% / n=0 | 100% / n=0 |
| Weighted ask α=0.10 | 100% / n=0 | 100% / n=0 |
| Mondrian sport×band NB | 100% / n=0 | 100% / n=0 |
| LGBM + split/weighted conformal | 100% / n=0 | 100% / n=0 |

The conformal gates do abstain on the overconfident 90%+ legs — but so completely that they leave no tradable positive-edge subset, and the few rows they admit still lose after fee.

## Results — F3 Dec-2026 panel (secondary, short window)

Test B1–B3 n=10,659; raw edge **−0.0205** (95% CI [−0.0262, −0.0147], ROI −0.0229). By sport raw: NBA −0.0212 (n=6,198), NCAAB −0.0244 (n=3,761), NHL +0.0067 (n=700).

| Method | Selected | Edge | 95% CI | ROI |
|---|---:|---:|---|---:|
| Raw ask | 10,659 | −0.0205 | [−0.0262, −0.0147] | −0.0229 |
| Point isotonic | 780 | −0.0264 | [−0.0532, −0.0058] | −0.0310 |
| Split/weighted ask α=0.10 | 0 | — | — | — |
| Split/weighted model_p α=0.10 | 0 | — | — | — |
| Mondrian sport×band NB | 186 | −0.0214 | [−0.0913, +0.0958] | −0.0255 |
| LGBM point | 5,052 | −0.0208 | [−0.0263, −0.0165] | −0.0234 |
| LGBM + split/weighted conformal | 0 | — | — | — |

All 40 primary tests have q_BH=1.000; the largest positive cell is NHL Mondrian +3.67pp on 87 selected rows (p=0.191, q=1.0).

## Results — Real distinct legs (secondary)

80–95 band n=6,661 / 42 dates; test n=5,200. Raw edge **−0.0204** (CI [−0.0290, −0.0114], ROI −0.0227). Point isotonic selected 2,197, edge −0.0202 (CI [−0.0327, −0.0070]); LGBM point selected 2,701, edge −0.0150 (CI [−0.0283, −0.0032]). All split/weighted and LGBM split/weighted conformal gates selected **0** rows.

## Results — Historical multi-season panel (non-executable real-vig/book prices)

High band `ask ≥ 0.80`: test n=2,895. Note the full historical panel includes both sides of each market, so overall hit is 0.500 and raw edge is ≈ −vig/fee; the high-band subset is the relevant slice.

| Method | Selected | Edge | 95% CI | ROI |
|---|---:|---:|---|---:|
| Raw ask | 2,895 | −0.0513 | [−0.0686, −0.0336] | −0.0574 |
| Point isotonic | 198 | −0.0250 | [−0.0693, +0.0108] | −0.0264 |
| Split/weighted conformal | 0 | — | — | — |
| Mondrian market×band NB | 581 | −0.0289 | [−0.0615, +0.0018] | −0.0333 |
| LGBM point | 330 | −0.0464 | [−0.0890, −0.0029] | −0.0533 |
| Normal distribution point (NBA) | 42 | −0.0372 | [−0.1561, +0.0763] | −0.0439 |

High-band raw edge by sport: NBA −0.0403 (165 rows), NCAAB −0.0263 (1,967), NFL −0.1180 (751), NHL −0.1270 (12). No conformal gate selected rows; no positive high-band result.

## Results — CQR count lower/upper bounds

| Fold | n test | Lower cov | Upper cov | Interval cov | Admissions / edge |
|---|---:|---:|---:|---:|---|
| NBA F1 | 50,032 | 0.8985 | 0.9054 | 0.8040 | 0 / — |
| NBA F2 | 47,096 | 0.9156 | 0.8984 | 0.8140 | 0 / — |
| NFL F1 | 27,136 | 0.8997 | 0.8987 | 0.7984 | 36 / **−0.1012** (CI [−0.2914, +0.1774], ROI −0.1421); high-band 12 / −0.1662 |
| NHL F1 | 6,016 | 0.9265 | 0.9202 | 0.8467 | 0 / — |
| `fs_nhl` y_points F1/F2 | 46,685 / 46,295 | 0.9953 / 1.0000 | 0.9032 / 0.9073 | 0.8985 / 0.9073 | coverage only |
| `fs_nhl` y_sog F1/F2 | 46,685 / 46,295 | 0.9304 / 0.9388 | 0.9074 / 0.9053 | 0.8378 / 0.8441 | coverage only |

One-sided CQR coverage is near the 90% target (joint interval coverage ~80–91% as expected for two 90% one-sided bounds). Count coverage is valid; it does not translate to a profitable admission rule. In this arm, clearing the count line was mapped to a coarse 0.90 probability lower bound, so admission is structurally limited for asks near 90–95%; the conclusion is that CQR coverage is verified, not that CQR yields edge.

## Verdict rationale

**NO EDGE.** The hypothesis is not supported. The real Kalshi 80–95 universe has negative fee-adjusted edge in every chronological test block (B1 −3.04pp through B5 negative), and all conformal/point/LGBM methods produce negative overall edges with 95% CIs below zero. Conformal abstention does eliminate overconfident 90%+ NBA/NCAAB legs, but it either abstains on all of them or admits a small residual subset that still loses; the only positive cells are small, low-n, and fail BH/Holm. The 90%-coverage threshold's behavior is dominated by whether the calibration miss rate is just under or over 10%, which is fragile under date/slate shift. The CQR arm confirms count-coverage validity but only 36 NFL admissions at −10.12pp edge. No DEPLOYABLE FIX qualifies.

Caveats for any revisit: (1) the named `fs_*` sport datasets were missing, so historical base models used the real-vig book panel (non-executable); (2) the CQR admission used a coarse 0.90 probability lower bound rather than a finely calibrated CDF; (3) 645 real-distinct high-band rows rely on `placed_date` fallback when `start` is missing; (4) F3 Dec-2026 has only 18 dates / 10,659 OOS band rows, so it is short-window evidence; (5) the primary real Kalshi 85–95 extract has no features beyond price/spread/quote timing and leg type, so feature-poor base models are expected.

## Artifacts

- Worker script: `research/freebuff_runs/gh037_work/gh037_conformal_worker.py` (Agent37 batch `1df8d17df9eb423daacc85e676be7ad0`, succeeded; reduced inputs in `gh037_work/inputs/`; results in `gh037_work/agent37_final/000/output/gh037_results.json`)
- Metrics JSON: `research/freebuff_runs/gh037_scout_001_conformal_abstention.json`
- This report: `research/freebuff_runs/gh037_scout_001_conformal_abstention.md`
- `preds_csv_kept=False`; no tracked report overwritten; no bets/RFQs/APIs/secrets/live processes; no git push.
