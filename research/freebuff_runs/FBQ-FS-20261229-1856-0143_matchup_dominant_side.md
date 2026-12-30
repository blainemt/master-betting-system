# FBQ-FS-20261229-1856-0143 — matchup_dominant_side (focus sport: ALL)

**Verdict: NO DEPLOYABLE EDGE** (EDGE=False, DEPLOYABLE_FIX=False) · confidence: medium against a robust edge on the available 20-date Dec-2026 sample; one fragile mechanical pass is flagged but fails the binomial guard.

- Study: `FBQ-FS-20261229-1856-0143` · family: `matchup_dominant_side` · focus sport: `ALL` · generated UTC: `2026-12-30T03:44:12.141846+00:00`
- Data cutoff: ET `2026-12-03..2026-12-26` with all fits/labels dated **<= 2026-12-26**; fixed split fit <= 2026-12-12, late OOS >= 2026-12-13.
- Primary predeclared variant: `model_dom_ml_yes_all_all` — walk-forward Ridge model-dominant side moneyline YES (dominant team's own Kalshi ML ticker; real `yes_ask`; exact taker fee; flat $1 stake).
- Primary result: n=840, 20 ET dates, hit=66.79%, mean ask=0.6674, ROI post-fee **-3.54%** (fit -2.41%, late OOS -5.20%, n_late=341), date-cluster p=0.1914, global BH q=0.7142, Holm=1.0000.
- Calibration / blind gate: model Brier 0.20448 vs market ask/mid 0.18087 (Brier skill vs market **-0.13054**); blind_recompute result **REPRO_OK_NO_EDGE**, promotion_edge **FAIL**, reproduction_ok **True**.
- Multiple-testing ledger: **417 rows** total = **414 formal cells** (347 with a testable p-value; 3 post-game diagnostic rows marked formal=False). **0 certified** after the binomial guard; **2 mechanical passes**, both duplicate views of the same 64-row NCAAB 95–99c favorite ML subset, fail the guard.
- Official frozen log: rows_in_scope=79 (one retry), variants_tried=78, status_counts={'keep': 0, 'discard': 78, 'crash': 0}; no `keep` variant.

## 1. Data, coverage, and guardrails

- **F3 coverage gate** (`quote_time_log` pregame game markets <= 2026-12-26, ET dates): **24 ET dates** (2026-12-03 00:00:00..2026-12-26 00:00:00), **73,306 legs**, **37,022 tickers**, 1,094 games, 1,901,114 rows; gate 15+ dates / 23k+ legs = **True**. ET date came from `game_start_utc` converted to `America/New_York`; no raw UTC `[:10]` slice.
- `results.jsonl`: 35,508 rows, 35,508 settled, 35,508 unique tickers, 31,772 settled rows in Dec 2026 <= cutoff; settled date min/max 2026-12-03..2026-12-29 (Dec <= cutoff dates: 24).
- Entry panel (`research/freebuff_runs/fbq_fs_20261228_1733_0019_work/entry_panel.parquet`): 31,015 rows, 30,408 graded, 20 ET dates 2026-12-03..2026-12-26; by sport: {'NBA': 7475, 'NCAAB': 19947, 'NFL': 1680, 'NHL': 1913}. One T-60 snapshot per game (10 < minutes_to_tip <= 120, bid-ask width <= 5c); real Kalshi yes/no bid/ask.
- Study panel (`research/freebuff_runs/fbq_fs_20261229_1735_0119_work/panel.parquet`) + games (`research/freebuff_runs/fbq_fs_20261229_1735_0119_work/games.parquet`): 15,123 panel rows (14,865 graded), 955 game_keys, 20 ET dates 2026-12-03..2026-12-26; market types {'spread': 13388, 'moneyline': 1735}; two-team games 871, model_ok games 842. Extra one-team spread-only NCAAB games excluded: 84 games / 902 rows (797 graded).
- **Guardrails:** research only; no bets/orders/trading APIs; no live model edits (`game_model.py`, `picks.py`); no git commit/push; **no SQLite/DB opened** (`sqlite_opened=False`); real Kalshi entry asks only; `translated_main_fair` columns present = `[]`; **no synthetic-ask ROI claims**; taker-only (no maker claim, no maker simulator needed); all new files under `research/freebuff_runs/`.

## 2. Leakage checks

| Check | Result |
|---|---|
| Entry rows with ET slate-date conversion mismatch | 0 / 31015 |
| Entry/panel rows dated after 2026-12-26 | 0 / 0 |
| Games vs panel slate-date join mismatches | 0 / 871 |
| Bad ask rows / bad bid-ask rows | 0 / 0 |
| Max spot spread | 0.0500 |
| Synthetic ask used / translated columns present | False / [] |
| Model training date violations (model_train_max_date >= slate date) | 0 / 842 |
| Prior-feature date violations (h/a prev date or prev_date_fav >= slate date) | 0 / 2525 |
| Label agreement: favorite main spread rung vs final scores | 99.881% (840 matched; 1 disagree; 9 missing score) |
| Label agreement: all spread rows vs final scores | 99.984% (12163 matched; 169 missing score) |
| Label agreement: moneyline rows vs final scores | 99.464% (1680 matched; 16 missing score) |
| Team-games history max ET date | 2026-12-26 |
| Raw CBB file max ET date (converted UTC->ET); label lookups filtered <= cutoff | 2027-04-05 raw; 27,814 label rows used <= cutoff |

- Walk-forward model: per-sport Ridge margin model refit for each slate date on strictly prior games; target home margin; features include prior l5/l10 margin, win, total, rest, b2b, prior game count, neutral. Model-train and prior-feature date violation counts are 0. Source-derived `games.parquet` / `panel.parquet` from `fbq_fs_20261229_1735_0119_work` were used read-only and re-audited in `FBQ-FS-20261229-1856-0143`.
- Note: the raw CBB source file has games dated after 2026-12-26 (max 2027-04-05 after UTC->ET). All label-score lookups and inherited rolling/model features were checked against the 2026-12-26 cutoff (0 violations; `model_train_max_date < slate date` for all 842 model games); only <= cutoff label rows were used.

## 3. Methods

- **Walk-forward matchup dominant side:** per-sport Ridge margin model predicts home margin using strictly prior games; dominant team = predicted margin winner. Dominant-side ML YES = dominant team's own Kalshi moneyline ticker (real `yes_ask`). Dominant-side spread = on the favorite main spread rung: YES if model dominant team is the favorite, else NO (dog side); real selected-side ask. This fixes the object-dtype negation bug in the abandoned 0119 outline (`model_dom_is_fav` cast to bool before negation).
- **Cost model:** real Kalshi yes/no entry ask; taker fee exact `ceil(0.07 * C * P * (1-P) * 100)/100` with `C=1/ask` contracts for flat $1 stake; profit = `C*(hit-ask) - fee`; cost = `C*ask + fee`; ROI = sum(profit)/sum(cost). No maker fill assumption; no synthetic/zero-vig asks.
- **Inference:** ET-date cluster-robust t on per-row post-fee ROI (df = dates-1, two-sided); date-cluster and game-cluster bootstrap 95% CIs (B=1000 in analysis; B=2000 in frozen_evaluator); p_game also computed. Global BH q-values and Holm-adjusted p-values across all testable formal cells.
- **Promotion gate (predeclared):** formal ROI cell, n>=50, dates>=5, n_late>=20, full ROI>0, late ROI>0, global BH q<=0.05, Holm<=0.05; **plus binomial guard:** one-sided 95% Clopper-Pearson lower bound on hit rate must exceed the cost-weighted break-even hit rate. The guard prevents a zero-loss tiny sample from certifying on a degenerate date-cluster t statistic.
- **Variant battery:** 19 formal families, 414 formal cells: market favorite ML (ask bands, YES + inverse NO), favorite main spread (YES + inverse NO), near-miss ladder depth 1–2 and split depth 1/depth 2 (YES + inverse NO), favorite strength buckets, walk-forward model dominant ML (all/bands/edge thresholds), model dominant main spread (mixed side + inverse), model mismatch, model agree, model confidence, big predicted margin, prior l10 form dominant ML/spread (mixed + inverse), rest-advantage dominant ML (mixed + inverse), prior-game near-miss gap rules, plus fixed-split and date-by-date expanding walk-forward selectors. Every cell is in the multiple-testing ledger.

## 4. Primary variant and calibration

| Primary `model_dom_ml_yes_all_all` | Value |
|---|---|
| n / dates / games | 840 / 20 / 840 |
| Hit / mean ask / mean mid | 66.79% / 0.6674 / 0.6623 |
| ROI post-fee full / fit<=12-12 / late>=12-13 | -3.54% / -2.41% (n=499) / -5.20% (n=341) |
| Date-cluster 95% CI / game-cluster 95% CI | [-9.38%, 1.48%] / [-8.75%, 1.91%] |
| Date-cluster t / p / p_game | -1.355 / 0.1914 / 0.1913 |
| Global BH q / Holm | 0.7142 / 1.0000 |
| Frozen eval Brier / Brier market / skill | 0.20448 / 0.18087 / -0.13054 |
| Frozen eval log-loss / ECE10 / label sanity | 0.59199 / 0.01094 / OK |
| Frozen eval ROI pre-fee / post-fee / boot p(ROI<=0) | -0.767% / -3.538% / 0.9055 |

**Calibration of model-dominant probabilities vs market mid (ALL sports):**

| Model | Period | n | Hit | Mean model p | Bias | Model Brier | Market Brier | Brier skill | Model ECE10 | Market ECE10 | Model slope | Market slope |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Model dominant ML | full | 840 | 66.79% | 0.6719 | -0.40% | 0.20448 | 0.18093 | -0.1301 | 0.0109 | 0.0335 | 1.036 | 1.109 |
| Model dominant ML | test | 341 | 66.57% | 0.6680 | -0.24% | 0.20245 | 0.18059 | -0.1211 | 0.0358 | 0.0286 | 1.146 | 1.097 |
| Model dominant spread | full | 840 | 48.69% | 0.5068 | -1.99% | 0.27992 | 0.24785 | -0.1294 | 0.1372 | 0.0095 | 0.052 | 0.777 |
| Model dominant spread | test | 341 | 47.80% | 0.4972 | -1.91% | 0.27482 | 0.24462 | -0.1235 | 0.1416 | 0.0245 | 0.084 | 1.283 |

- Model dominant ML is reasonably calibrated in level (ECE10 0.0109, slope 1.036) but **worse than market mid** on Brier (0.20448 vs 0.18093, skill -0.1301); test-period skill -0.1211. It carries no incremental probability edge over the market.
- Model dominant spread probabilities are poorly calibrated (slope 0.052, ECE10 0.1372, Brier 0.27992 vs market 0.24785, skill -0.1294). Market mid calibration by ask band and all tags is in `calibration.csv`.

**Model dominant ML calibration by sport (full):**
| Sport | n | Hit | Model Brier | Market Brier | Brier skill | Model slope | Model ECE10 | Market ECE10 |
|---|---|---|---|---|---|---|---|---|
| ALL | 840 | 66.79% | 0.20448 | 0.18093 | -0.1301 | 1.036 | 0.0109 | 0.0335 |
| NBA | 117 | 58.12% | 0.23583 | 0.22283 | -0.0583 | 1.079 | 0.0458 | 0.0584 |
| NCAAB | 558 | 70.43% | 0.18965 | 0.15897 | -0.1930 | 1.046 | 0.0132 | 0.0520 |
| NFL | 36 | 63.89% | 0.21444 | 0.21034 | -0.0195 | 1.524 | 0.0260 | 0.1078 |
| NHL | 129 | 59.69% | 0.23738 | 0.22973 | -0.0333 | 1.612 | 0.0317 | 0.0412 |

## 5. Variant results (ALL-sport cells)

| Variant | Side | n | Dates | Hit | Mean ask | ROI full | ROI fit | ROI late | n_late | p date | q BH | Holm | Mech | Cert |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `model_dom_ml_no_inverse_all_all` | no | 840 | 20 | 33.2% | 0.343 | -18.28% | -19.86% | -15.96% | 341 | 1.99e-04 | 0.0167 | 0.0685 | - | - |
| `form_dom_ml_inverse_all_all` | mixed | 832 | 20 | 35.3% | 0.375 | -18.52% | -19.32% | -17.37% | 338 | 2.41e-04 | 0.0167 | 0.0826 | - | - |
| `rest_dom_ml_inverse_all_all` | mixed | 506 | 20 | 50.2% | 0.493 | -15.78% | -14.70% | -17.48% | 197 | 6.06e-04 | 0.0300 | 0.2065 | - | - |
| `fav_ml_no_inverse_all_all` | no | 859 | 20 | 29.3% | 0.296 | -15.58% | -16.44% | -14.32% | 348 | 0.0036 | 0.1030 | 1.0000 | - | - |
| `fav_spread_near1_yes_all_all` | yes | 1395 | 20 | 45.0% | 0.472 | -8.57% | -5.30% | -13.14% | 582 | 0.0036 | 0.1030 | 1.0000 | - | - |
| `fav_spread_near_yes_all_all` | yes | 2512 | 20 | 44.4% | 0.461 | -8.33% | -6.50% | -10.87% | 1054 | 0.0046 | 0.1060 | 1.0000 | - | - |
| `rest_dom_ml_all_all` | mixed | 506 | 20 | 49.8% | 0.518 | -16.06% | -13.89% | -19.46% | 197 | 0.0049 | 0.1060 | 1.0000 | - | - |
| `fav_spread_near2_yes_all_all` | yes | 1117 | 20 | 43.7% | 0.448 | -8.03% | -8.00% | -8.07% | 472 | 0.0206 | 0.2644 | 1.0000 | - | - |
| `fav_spread_main_yes_all_all` | yes | 851 | 20 | 47.7% | 0.486 | -5.30% | -1.94% | -10.21% | 346 | 0.0424 | 0.3522 | 1.0000 | - | - |
| `model_dom_spread_all_all` | mixed | 840 | 20 | 48.7% | 0.498 | -5.68% | -3.67% | -8.63% | 341 | 0.0677 | 0.4609 | 1.0000 | - | - |
| `fav_ml_yes_all_all` | yes | 859 | 20 | 70.7% | 0.715 | -4.00% | -3.37% | -4.92% | 348 | 0.0870 | 0.5589 | 1.0000 | - | - |
| `fav_spread_near2_no_inverse_all_all` | no | 1117 | 20 | 56.3% | 0.565 | -5.05% | -7.02% | -2.36% | 472 | 0.1053 | 0.6088 | 1.0000 | - | - |
| `model_edge_ml_all_tau0.08` | yes | 231 | 19 | 45.0% | 0.469 | -10.44% | -12.35% | -7.27% | 87 | 0.1310 | 0.6510 | 1.0000 | - | - |
| `wf_selector_fav_ml` | mixed | 98 | 9 | 59.2% | 0.638 | -9.98% | 5.05% | -9.98% | 98 | 0.1334 | 0.6510 | 1.0000 | - | - |
| `fav_spread_main_no_inverse_all_all` | no | 851 | 20 | 52.3% | 0.525 | -3.80% | -6.16% | -0.36% | 346 | 0.1351 | 0.6510 | 1.0000 | - | - |
| `wf_selector_fav_spread` | mixed | 42 | 7 | 28.6% | 0.369 | -24.86% | 22.75% | -24.86% | 42 | 0.1579 | 0.6601 | 1.0000 | - | - |
| `model_mismatch_fav_ml_yes_all_all` | yes | 180 | 19 | 58.9% | 0.610 | -6.97% | -7.30% | -6.44% | 69 | 0.1810 | 0.7142 | 1.0000 | - | - |
| `model_dom_ml_yes_all_all` | yes | 840 | 20 | 66.8% | 0.667 | -3.54% | -2.41% | -5.20% | 341 | 0.1914 | 0.7142 | 1.0000 | - | - |
| `fav_spread_near_no_inverse_all_all` | no | 2512 | 20 | 55.6% | 0.551 | -3.23% | -5.62% | 0.09% | 1054 | 0.1997 | 0.7142 | 1.0000 | - | - |
| `form_dom_spread_inverse_all_all` | mixed | 832 | 20 | 50.4% | 0.513 | -5.26% | -8.82% | -0.07% | 338 | 0.2470 | 0.7885 | 1.0000 | - | - |
| `model_dom_spread_inverse_all_all` | mixed | 840 | 20 | 51.3% | 0.513 | -3.50% | -4.56% | -1.94% | 341 | 0.2725 | 0.7885 | 1.0000 | - | - |
| `form_dom_ml_all_all` | mixed | 832 | 20 | 64.7% | 0.635 | -3.43% | -2.86% | -4.27% | 338 | 0.2921 | 0.7885 | 1.0000 | - | - |
| `prior_nearmiss_high_yes_all` | yes | 22 | 10 | 40.9% | 0.459 | -13.09% | -10.45% | -20.13% | 6 | 0.3034 | 0.7885 | 1.0000 | - | - |
| `model_edge_ml_all_tau0.05` | yes | 297 | 19 | 49.5% | 0.500 | -6.12% | -5.84% | -6.60% | 111 | 0.3243 | 0.7885 | 1.0000 | - | - |
| `prior_nearmiss_low_no_all` | no | 35 | 16 | 68.6% | 0.573 | 16.18% | 0.46% | 34.88% | 16 | 0.3419 | 0.7885 | 1.0000 | - | - |
| `form_dom_spread_all_all` | mixed | 832 | 20 | 49.6% | 0.498 | -3.83% | 0.76% | -10.54% | 338 | 0.3910 | 0.7920 | 1.0000 | - | - |
| `model_edge_ml_all_tau0.02` | yes | 376 | 19 | 53.2% | 0.531 | -4.90% | -3.58% | -7.03% | 144 | 0.4162 | 0.8195 | 1.0000 | - | - |
| `fav_spread_near1_no_inverse_all_all` | no | 1395 | 20 | 55.0% | 0.539 | -1.77% | -4.52% | 2.08% | 582 | 0.4505 | 0.8445 | 1.0000 | - | - |
| `wf_expanding_market` | mixed | 85 | 12 | 36.5% | 0.377 | -7.82% | 8.85% | -24.86% | 42 | 0.4828 | 0.8635 | 1.0000 | - | - |
| `model_mismatch_ml_yes_all_all` | yes | 180 | 19 | 41.1% | 0.402 | -5.49% | -4.55% | -7.00% | 69 | 0.4853 | 0.8635 | 1.0000 | - | - |
| `wf_expanding_model` | mixed | 93 | 14 | 45.2% | 0.418 | 5.93% | 12.47% | 0.05% | 49 | 0.5877 | 0.9231 | 1.0000 | - | - |

Notes: `ROI full` is the aggregate post-fee return over all rows in the cell; `ROI fit` is <= 2026-12-12; `ROI late` is >= 2026-12-13. `Mech` = passes the mechanical ROI/multiplicity gate before the binomial guard; `Cert` = passes both. The only `Mech=Y` cells are the fragile 64/64 sharp-favorite candidate described below; no cell passes `Cert`.

**Family summary (formal cells only; diagnostic family excluded):**
| Family | Cells | Non-empty | Total rows (with overlap) | Best ROI | Best p | Mech pass | Certified | Min q BH |
|---|---|---|---|---|---|---|---|---|
| fav_ml | 70 | 40 | 5148 | 92.31% | 0 | 2 | 0 | 0 |
| model_dom_ml | 35 | 35 | 5674 | 12.97% | 1.40e-04 | 0 | 0 | 0.0166 |
| form_dom_ml | 10 | 10 | 3328 | 6.69% | 2.40e-04 | 0 | 0 | 0.0167 |
| model_calib | 10 | 10 | 3360 | n/a | 5.40e-04 | 0 | 0 | 0.0300 |
| rest_dom_ml | 10 | 10 | 2024 | 5.88% | 6.10e-04 | 0 | 0 | 0.0300 |
| fav_spread_near1 | 20 | 20 | 8468 | 68.23% | 0.0036 | 0 | 0 | 0.1030 |
| fav_spread_near | 40 | 37 | 19794 | 68.23% | 0.0046 | 0 | 0 | 0.1060 |
| prior_nearmiss | 10 | 10 | 114 | 90.42% | 0.0133 | 0 | 0 | 0.2424 |
| fav_spread_near2 | 20 | 16 | 5674 | 10.54% | 0.0150 | 0 | 0 | 0.2584 |
| model_confidence | 20 | 19 | 2410 | 84.91% | 0.0166 | 0 | 0 | 0.2584 |
| fav_spread_main | 50 | 35 | 6804 | 27.60% | 0.0360 | 0 | 0 | 0.3313 |
| fav_strength | 45 | 39 | 5118 | 30.86% | 0.0331 | 0 | 0 | 0.3313 |
| model_dom_spread | 20 | 20 | 6538 | 2.09% | 0.0567 | 0 | 0 | 0.4188 |
| model_edge_ml | 15 | 15 | 1808 | 0.67% | 0.0953 | 0 | 0 | 0.5700 |
| model_big_margin | 10 | 8 | 1204 | 16.95% | 0.1174 | 0 | 0 | 0.6372 |
| walk_forward_selector | 4 | 4 | 318 | 5.93% | 0.1334 | 0 | 0 | 0.6510 |
| model_agree | 5 | 5 | 1320 | 1.45% | 0.1482 | 0 | 0 | 0.6570 |
| model_mismatch | 10 | 10 | 720 | 10.09% | 0.1810 | 0 | 0 | 0.7142 |
| form_dom_spread | 10 | 10 | 3328 | 1.67% | 0.2470 | 0 | 0 | 0.7885 |

The `Best ROI` column includes very small sub-cells; it is not evidence of an edge. Top positive cells with both full and late ROI positive (sorted by p) are shown next; most are tiny n<30 or fail multiplicity:

| Variant | Sport | n | Dates | Hit | Ask | ROI | ROI late | n_late | p | q BH | Holm | Cert |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `fav_ml_yes_all_95-99` | ALL | 64 | 15 | 100.0% | 0.970 | 2.07% | 1.88% | 26 | 4.42e-11 | 7.66e-09 | 1.53e-08 | - |
| `fav_ml_yes_ncaab_95-99` | NCAAB | 64 | 15 | 100.0% | 0.970 | 2.07% | 1.88% | 26 | 4.42e-11 | 7.66e-09 | 1.53e-08 | - |
| `prior_nearmiss_low_no_nba` | NBA | 2 | 2 | 100.0% | 0.505 | 90.42% | 90.42% | 2 | 0.0133 | 0.2424 | 1.0000 | - |
| `model_conf_ml_nfl_0.75` | NFL | 5 | 3 | 100.0% | 0.844 | 17.47% | 15.72% | 3 | 0.0166 | 0.2584 | 1.0000 | - |
| `fav_strength_spread_no_inverse_nfl_close_le3.5` | NFL | 14 | 4 | 71.4% | 0.527 | 30.86% | 27.68% | 10 | 0.0426 | 0.3522 | 1.0000 | - |
| `fav_ml_yes_nfl_90-95` | NFL | 2 | 2 | 100.0% | 0.925 | 7.04% | 6.46% | 1 | 0.0522 | 0.3938 | 1.0000 | - |
| `model_bigmargin_ml_nfl_10` | NFL | 4 | 2 | 100.0% | 0.850 | 16.95% | 13.79% | 2 | 0.1174 | 0.6372 | 1.0000 | - |
| `prior_nearmiss_low_no_ncaab` | NCAAB | 11 | 7 | 72.7% | 0.497 | 39.86% | 34.07% | 3 | 0.1519 | 0.6570 | 1.0000 | - |
| `fav_spread_near2_yes_ncaab_40-60` | NCAAB | 74 | 14 | 55.4% | 0.485 | 10.54% | 23.69% | 16 | 0.2002 | 0.7142 | 1.0000 | - |
| `fav_ml_no_inverse_nhl_50-60` | NHL | 7 | 6 | 71.4% | 0.500 | 37.36% | 92.31% | 3 | 0.2737 | 0.7885 | 1.0000 | - |
| `fav_strength_spread_no_inverse_nba_big_ge9.5` | NBA | 27 | 11 | 63.0% | 0.510 | 18.10% | 15.09% | 18 | 0.2805 | 0.7885 | 1.0000 | - |
| `fav_spread_near_yes_nhl_40-60` | NHL | 4 | 4 | 75.0% | 0.422 | 68.23% | 13.38% | 2 | 0.3098 | 0.7885 | 1.0000 | - |

**Fragile mechanical pass (not deployable):** `fav_ml_yes_all_95-99` and its NCAAB duplicate `fav_ml_yes_ncaab_95-99` are the same 64 rows (15 ET dates; 64/64 hits; mean ask 0.9702; ROI 2.07%; late ROI 1.88%; p=4.42e-11; q=7.66e-09; Holm=1.53e-08). All 64 were NCAAB moneyline favorites priced 95–99c. Because there were zero losses, the date-cluster t statistic is degenerate; the one-sided 95% Clopper-Pearson hit-rate lower bound is 95.43%, below the cost-weighted break-even hit rate 97.97%. It fails the binomial guard and stays a **watch-only fragile candidate**, not a certified edge.

## 6. Near-miss lines and inverse side

| Near-miss variant (ALL) | Side | n | Dates | Hit | Ask | ROI | ROI fit | ROI late | n_late | p | q BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `fav_spread_near_yes_all_all` | yes | 2512 | 20 | 44.4% | 0.461 | -8.33% | -6.50% | -10.87% | 1054 | 0.0046 | 0.1060 | 1.0000 |
| `fav_spread_near_no_inverse_all_all` | no | 2512 | 20 | 55.6% | 0.551 | -3.23% | -5.62% | 0.09% | 1054 | 0.1997 | 0.7142 | 1.0000 |
| `fav_spread_near1_yes_all_all` | yes | 1395 | 20 | 45.0% | 0.472 | -8.57% | -5.30% | -13.14% | 582 | 0.0036 | 0.1030 | 1.0000 |
| `fav_spread_near1_no_inverse_all_all` | no | 1395 | 20 | 55.0% | 0.539 | -1.77% | -4.52% | 2.08% | 582 | 0.4505 | 0.8445 | 1.0000 |
| `fav_spread_near2_yes_all_all` | yes | 1117 | 20 | 43.7% | 0.448 | -8.03% | -8.00% | -8.07% | 472 | 0.0206 | 0.2644 | 1.0000 |
| `fav_spread_near2_no_inverse_all_all` | no | 1117 | 20 | 56.3% | 0.565 | -5.05% | -7.02% | -2.36% | 472 | 0.1053 | 0.6088 | 1.0000 |
| `prior_nearmiss_low_no_all` | no | 35 | 16 | 68.6% | 0.573 | 16.18% | 0.46% | 34.88% | 16 | 0.3419 | 0.7885 | 1.0000 |
| `prior_nearmiss_high_yes_all` | yes | 22 | 10 | 40.9% | 0.459 | -13.09% | -10.45% | -20.13% | 6 | 0.3034 | 0.7885 | 1.0000 |

- **Market near-miss ladder:** favorite near rungs (depth 1–2 adjacent to the main line) are priced too high after the exact ceil taker fee: YES ROI -8.33% (p=0.0046, q=0.106; depth1 YES -8.57%, depth2 YES -8.03%). Their inverse NO sides are still negative overall (-3.23% near all; depth1 NO -1.77%, depth2 NO -5.05%), though depth1 NO is +2.08% late (p=0.45, not significant).
- **Prior-game near-miss gap rules (pregame observable, prior games only):** prior favorite margin = today's line - 0.5 -> today NO: n=35, ROI +16.18% (p=0.34, q=0.79; late +34.88%, n=16) — too small/insignificant. Prior margin = line + 0.5 -> today YES: n=22, ROI -13.09% (p=0.30). No reliable signal.
- **Post-game near-miss outcome diagnostic (formal=False, NOT tradable, excluded from multiplicity):** 89 / 840 (10.60%) graded favorite main-rung games landed exactly 0.5 from the main line; 40 missed by 0.5 and 49 covered by 0.5. Selecting the miss-by-0.5 subset *after* the game and buying NO shows hit 97.50% and post-fee ROI 64.08%; this is look-ahead selection for diagnostics only, not a strategy. Near-miss YES hit rate was 56.18%. By sport: NBA: 3/117 (2.56%); NCAAB: 41/558 (7.35%); NFL: 3/36 (8.33%); NHL: 42/129 (32.56%).

## 7. Walk-forward selectors

| Selector (ALL) | n | Dates | Games | Hit | Ask | ROI | ROI fit | ROI late | n_late | p | q BH | Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `wf_selector_fav_ml` | 98 | 9 | 98 | 59.2% | 0.638 | -9.98% | 5.05% | -9.98% | 98 | 0.1334 | 0.6510 | 1.0000 |
| `wf_selector_fav_spread` | 42 | 7 | 42 | 28.6% | 0.369 | -24.86% | 22.75% | -24.86% | 42 | 0.1579 | 0.6601 | 1.0000 |
| `wf_expanding_market` | 85 | 12 | 85 | 36.5% | 0.377 | -7.82% | 8.85% | -24.86% | 42 | 0.4828 | 0.8635 | 1.0000 |
| `wf_expanding_model` | 93 | 14 | 93 | 45.2% | 0.418 | 5.93% | 12.47% | 0.05% | 49 | 0.5877 | 0.9231 | 1.0000 |

- Fixed-split selectors choose the best fit-window cell (fit <= 2026-12-12, n>=25, positive fit ROI, at least one late row) and test it on late >= 2026-12-13; selected fav ML cell returns -9.98% late (n=98) and selected fav spread cell -24.86% (n=42).
- Date-by-date expanding selectors choose the best prior-dates-only cell (n_prior>=25, >=3 prior dates, prior ROI>0) for each test date after the first 5 ET dates. Market menu is -7.82% overall (late -24.86% over 42 rows from the final dates); model menu is +5.93% overall but only +0.05% in late >=12-13 (n=49), p=0.59, q=0.92, Holm=1.0. Full per-date selection logs are in `results.json` (`walkforward_expanding_selection_log`). None pass the gate.

## 8. Multiple testing, frozen evaluation, and blind recompute

- Our global ledger: 414 formal cells, 347 with finite p; 45 nominal p<=0.05, 7 q_BH<=0.05, 3 Holm<=0.05; 2 mechanical passes; **0 certified**. Min q_BH 7.66e-09 and min Holm 1.53e-08 belong to the fragile 64-row sharp-favorite pair; the significant inverse-edge cells are negative ROI (betting against them loses after fees). No positive cell passes both multiplicity and the binomial guard.
- Official `frozen_evaluator.py multiplicity --study-id FBQ-FS-20261229-1856-0143 --scope study`: rows_in_scope=79 (one retry of a label-sanity false positive), variants_tried=78, status_counts={'keep': 0, 'discard': 78, 'crash': 0}, bonferroni_threshold=6.41e-04, no `keep` variant.
- Frozen eval log: 78 ALL-sport cells attempted; 78 succeeded; label sanity {'OK': 72, 'SKIPPED': 6}; latest failed-count=0. The `model_dom_spread_all_35-65` first attempt failed `label_sanity` only because an optional `side` column in the canonical preview table made the checker test a small NO subgroup (n=160, corr -0.083) separately; rerunning with minimal canonical columns (date, outcome, p_market, p_model, game_id, split) gave label OK and is the latest row for that variant_id. `multiplicity` uses the latest row per variant_id.
- Primary blind recompute (`blind_recompute.py --claims-path metrics --tol 0.005 --min-n 50 --bootstrap 1000 --json`): result **REPRO_OK_NO_EDGE**, reproduction_ok=True, promotion_edge=FAIL, blocks=[], n_recomputed=840, brier_skill_vs_market=-0.13054, split={'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-26)']}. The claims JSON `fbq_fs_20261229_1856_0143_work/evals/primary_claims_metrics.json` copies all top-level metrics from `fbq_fs_20261229_1856_0143_work/evals/eval_model_dom_ml_yes_all_all.json`; nested `calibration_bins` and `label_check` diagnostic blocks were stripped because the blind walker treats their nested `n`/`brier` values as global claims. No top-level metric was changed.
- Official frozen primary metrics: n=840, hit=0.6679, Brier=0.20448, log-loss=0.59199, ECE10=0.01094, Brier market=0.18087, Brier skill=-0.13054, ROI pre-fee=-0.767%, ROI post-fee=-3.538%, fees_total=$24.13, pnl_post_fee=$-30.57, label=OK.

## 9. Limitations and interpretation

- **No deployable edge.** The primary walk-forward model-dominant ML variant is a coin-flip relative to market asks after fees (ROI -3.54%, late OOS -5.20%), is worse than the market on Brier (skill -0.1305), and fails every promotion test. Inverse sides of model/form/rest dominance are strongly negative after fees, not positive edges.
- **Fragile candidate only:** NCAAB ML favorites priced 95–99c went 64/64 (15 dates, 26 late), yielding +2.07% post-fee ROI (fee rounding to 1c is part of the math), but the exact 95% hit-rate lower bound (95.43%) is below break-even (97.97%). One more loss would eliminate the edge. This is a watch-only hypothesis requiring forward, prequential tracking on new dates, not a deployment.
- **Sample/window:** 20 ET dates Dec 3–26 2026 only; NCAAB is ~70% of rows; 1,735 moneyline rows and 13,388 spread rows; one T-60 snapshot with width<=5c; no multi-season Kalshi game-winner history locally.
- **Near-miss diagnostic is not tradable:** the +64% inverse return on final margins exactly 0.5 from the line is selected after outcomes; only the pregame-observable rules (prior-game near-miss gaps and near ladder rungs) are tradable, and neither is significant or positive after fees.
- **Label checks:** final-score re-derivation agrees with Kalshi labels on 99.88% of favorite main spread rows (1 disagreement of 840), 99.98% of all spread rows, and 99.46% of moneyline rows; 9/16/169 rows lacked a matching score in the local lookup.
- **Other:** one-team NCAAB spread-only games excluded; 1 model_ok game missing favorite/dog codes; maker fills not tested (taker-only claim); fee ceil rounding matters at high prices; no SQLite/DB opened.
- **What would change the verdict:** a predeclared forward test on >=15 new settled ET dates (not used for selection) of sharp-favorite ML 95–99c showing hit rate comfortably above ~98.0% with a prequential 95% lower bound above break-even; or a multi-season sample showing model-dominant Brier skill >0 vs market mid. Until then: **NO DEPLOYABLE EDGE**.

## 10. Artifacts

- Report: `research/freebuff_runs/FBQ-FS-20261229-1856-0143_matchup_dominant_side.md`
- Results JSON: `research/freebuff_runs/FBQ-FS-20261229-1856-0143_results.json`
- Multiple-testing ledger CSV: `research/freebuff_runs/FBQ-FS-20261229-1856-0143_multiple_testing_ledger.csv`
- Variant/family summary CSV: `research/freebuff_runs/FBQ-FS-20261229-1856-0143_variant_summary.csv`
- Primary frozen eval JSON: `research/freebuff_runs/FBQ-FS-20261229-1856-0143_eval_primary.json`
- Primary blind recompute JSON: `research/freebuff_runs/FBQ-FS-20261229-1856-0143_blind_recompute.json`
- Scripts: `fbq_fs_20261229_1856_0143_prep_audit.py`, `fbq_fs_20261229_1856_0143_analyze.py`, `fbq_fs_20261229_1856_0143_log_eval.py`, `fbq_fs_20261229_1856_0143_write_report.py` (all in `research/freebuff_runs/`).
- Compact work outputs (`research/freebuff_runs/fbq_fs_20261229_1856_0143_work`): `coverage_audit.json`, `panel_meta.json`, `leakage_check.json`, `calibration.csv`, `per_sport_summary.csv`, `frozen_eval_summary.csv`, `multiplicity_frozen.json`, `evals/eval_*.json` (78 ALL cells), `evals/primary_claims_metrics.json`.
- Disk hygiene: temporary prediction CSVs were deleted immediately after each eval; no raw prediction dumps remain. Existing git-tracked reports were not overwritten.

