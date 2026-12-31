# FBQ-994: College pace and margin correlation beyond nested spread lines

## Verdict
**NO EDGE** for the primary NCAAB hypothesis in the available priced panels (F1 2024-25, F2 2025-26, F3 2026-27). **NCAAF multi-season is INCONCLUSIVE** because 2025-26 real pricing is missing and F3 Kalshi is a single-season, partially joined panel; the NCAAF F1 closing-consensus panel is reported separately. The KenPom PIT tempo branch is **INCONCLUSIVE** because only four snapshots (2026-12-26..30) exist and have no overlap with the priced leg panels.

**Confidence:** high for NO EDGE in the tested NCAAB priced panels; low-to-moderate for NCAAF multi-season; no ROI conclusion from KenPom PIT.

### Strongest counterargument first
Kick-or-foul and comeback scoring dynamics can reverse the hypothesized positive dependence between favorite spread covers and game unders, and market prices may already reflect known tempo mismatches. The data support this counterargument: extreme-mismatch NCAAB under legs had only +0.23pp hit-minus-ask before fees and **-3.41% post-fee ROI** in the frozen evaluator (cluster 95% CI [-6.85%, +0.07%], n=2,596); the extreme-minus-nonextreme dependence difference was **-0.09pp** (95% CI [-1.16pp, +1.03pp], p=0.55); and the bivariate skewed-t copula model did **not** beat the independent closing-price baseline on Brier or log-loss. There is no deployable calibration or process fix replicated here either.

## Data audit and guardrails
- **Preregistration:** `research/freebuff_runs/fbq994_preregistration.json`, written before scoring.
- **NCAAB schedule/team_box/closing:** 37,258 schedule rows; 3,388 holdout games (`is_holdout=1`, dates from 2026-12-28) excluded everywhere. `team_box` pace components complete for seasons 2015-2027; lagged possessions pace = `FGA + 0.44*FTA - ORB + TOV` (shrinkage to previous-season mean/69).
- **fs_parlay_legs.parquet:** NCAAB 11,463 paired games joined; 100% schedule score join; price_source only `book_game_contract` (real vig; `fair < ask` on 100% of NCAAB rows). The provided `hit` field is unusable (exactly 0.500 in every market and only ~61-69% agreement with schedule scores), so all outcomes were recomputed from schedule scores after game_id join. Translated_main_fair synthetic asks were not used.
- **Kalshi 85-95:** NCAAB matched rows 10,058/1,879 games (season 2026-27 tight spread/total panel plus 2025-26 ML); recomputed score outcome agreement **99.99%** after normalizing boolean side labels and spread line `num - 0.5`. NCAAF matched 5,621 rows/577 games, score agreement **100%**.
- **F3 quote_time_log NCAAB:** full Dec-2026 pull: 24 dates/30,275 unique tickers all; pre-holdout (<=2026-12-27) **20 dates / 24,655 unique tickers**, all matched `results.jsonl`; meets the 15+ dates and 23k+ legs requirement. Quote settlement labels are from `results.jsonl`; score-recomputed validation agreed **87.9%** on matched total/spread rows (remaining mismatch is mainly team-abbreviation aliases such as CSN vs CSUN and IND vs IU). NCAAF quote_time_log F3 has 0 rows.
- **ET/UTC:** NCAAF `start_date` UTC was converted with `timezone('America/New_York', ...)` to ET slate date before joins. NCAAB schedule `game_date` is already the ET slate date and matched fs dates 11,511/11,511.
- **NCAAF pricing:** closing lines used single-book canonical pregame **ESPN BET provider_id=58** (2,919 season 2023-2024 games with sane odds); live-odds provider 59 and extreme odds were excluded. Closing devig uses American odds normalized per market; raw implied probabilities are the real-vig consensus ask. 2025-26 closing pricing is absent; F3 has only Kalshi 2026-27.
- **real_kalshi_combos.jsonl:** inspected read-only; NCAAB/NCAAF inline legs are mostly `leg_grades` rows with no executable stake/pnl. No executable recorded combo ROI claim is made.
- **Maker rules (CoS-064 G3):** `research/freebuff_runs/fbq404_work/shadow_sim.parquet` is absent. **No maker-ROI or maker adverse-selection claim is made.**
- **Fees and filters:** exact taker fee `ceil(0.07*p*(1-p)*100)/100`; Kalshi/quote panels restricted to ask-bid <= 0.05 and real asks; DNP/void rows excluded via missing outcomes. No DB writes; no live processes/trading APIs touched; no git commit/push; no MASTER_FINDINGS.md append (no HARNESS_CONTRACT.md authorization found).

## Model and fixed split
NCAAB primary H1 fits a bivariate skewed-t regression for margin and total, with a Gaussian copula whose dependence `rho_i = tanh(c0 + c1*tempo_mismatch_i)` is fitted by pseudo-likelihood; features are standardized on train only. Fixed splits:
- **F1:** train seasons <=2024-25 (5,443 games) -> test 2024-25 (5,761 games).
- **F2:** train <=2025-26 (11,204) -> test 2025-26 (5,703).
- **F3:** train <=2026-27 (16,907) -> test 2026-27 non-holdout (2,125).
Zero game overlap asserted; 2026-11-28/29 excluded from train and test; holdout untouched.
NCAAF F1: train <=2023-24 (1,392 closing games) -> test 2024-25 (1,527); F2 missing real pricing; F3 Kalshi 2026-27 descriptive dependence only (no model anchor/closing lines).

## Results

### H1 NCAAB (primary): tempo-mismatch dependence and ROI
Extreme = test-fold lagged tempo mismatch >= train-fold 75th percentile (q75 ~4.06/3.94/3.88 across folds).

| Cell (NCAAB) | n | Hit | Mean ask | Hit-ask | Post-fee ROI (script / frozen) | Game CI95 (script) | Frozen cluster CI95 | p |
|---|---:|---:|---:|---:|---:|---|---|---:|
| Under extreme (F1+F2, real-vig book) | 2,596 | 0.5258 | 0.5235 | +0.0023 | -3.24% / -3.41% | [-6.70%, +0.44%] | [-6.85%, +0.07%] | 0.972 |
| Under nonextreme placebo | 8,867 | 0.4961 | 0.5232 | -0.0271 | -8.65% / -8.81% | [-10.49%, -6.70%] | [-10.69%, -6.91%] | 1.0 |
| Favorite spread extreme | 2,596 | 0.4942 | 0.5232 | -0.0290 | -9.04% / -9.19% | [-12.29%, -5.67%] | [-12.59%, -5.59%] | 1.0 |
| Favorite spread nonextreme | 8,867 | 0.4882 | 0.5234 | -0.0352 | -10.11% | [-12.11%, -8.10%] | - | 1.0 |
| Over extreme | 2,596 | 0.4742 | 0.5239 | -0.0497 | -12.81% | [-16.44%, -9.33%] | - | 1.0 |
| Model-filtered all legs | 831 | 0.4838 | 0.5160 | -0.0323 | -9.74% / -9.85% | [-16.02%, -3.42%] | [-16.41%, -3.52%] | 0.997 |

Dependence test (favorite cover & under): delta_extreme = +0.0094, delta_nonextreme = +0.0103, **diff = -0.0009**, game CI95 [-0.0116, +0.0103], game p=0.5497; ET-date CI95 [-0.0123, +0.0103], p_date=0.5582. No evidence that extreme tempo mismatch increases positive dependence. Fold direction is inconsistent for ROI (F1 -4.09%, F2 -2.40%) and both fail positive edge.

**Calibration vs B1_market_close (F1+F2, n=11,463):**
- Under book: model Brier 0.2504 vs close 0.2499; model log-loss 0.6939 vs close 0.6930.
- Favorite spread book: Brier 0.2502 vs 0.2499; log-loss 0.6935 vs 0.6930.
- Joint pair: model Brier 0.1908 vs independent close product 0.1907; model log-loss 0.5697 vs 0.5693; joint hit rate 0.2563 vs mean independent close 0.2496.
The model is slightly worse than the market-close baseline on both proper scores.

### F3 NCAAB (2026-27 Kalshi 85-95 + quote_time_log)
- F3 dependence (under leg + favorite spread leg): delta_extreme +0.0003 vs nonextreme +0.0046, diff **-0.0043**, game CI95 [-0.0291, +0.0198], p=0.6442 (n_ext 1,572, n_non 4,037).
- Under extreme combined panel: n=2,277 over 45 ET dates/324 games, hit 0.5753, mean ask 0.6009, script ROI -13.46%, frozen ROI **-12.22%** (cluster CI95 [-24.18%, +1.81%], p=0.958), frozen Brier 0.1197 vs market 0.1201, log-loss 0.3942 vs 0.3966. Quote-only subset n=1,572 ROI -16.09%; Kalshi-85-95-only subset n=705 ROI -3.34%.
- Favorite spread extreme: n=2,209, script ROI -14.96%, frozen **-12.77%** (CI95 [-19.92%, -4.51%]), Brier 0.1145 vs market 0.1142.
- Model-filtered threshold (p_model >= ask + fee): n=3,693, script ROI -3.40%, frozen **-2.66%** (CI95 [-8.27%, +3.79%]), Brier 0.1304 vs market 0.1205, log-loss 0.4794 vs 0.3953. No OOS edge; model calibration degrades.

### H2 NCAAB: evenly matched high-tempo OT-prone overs
Both-team overs dependence: OT-prone delta +0.0355 vs non +0.0652, **diff -0.0297** (game CI95 [-0.0606, +0.0016], p=0.969; n_ot=338, n_non=907; both-over rates 0.2870 vs 0.3065). The high-tempo close OT-prone over leg cell (n=338, 162 dates) had hit 0.5178, ask 0.5241, script ROI -4.80%, frozen **-4.97%** (CI95 [-14.74%, +4.37%]). H2 fails.

### H3 NCAAB: isolated vs compatible partnered spread legs
Kalshi tight spread panel: 3,066 valid spread legs across 53 ET dates; 101 isolated (62 games, 17 dates) vs 2,965 partnered (1,100 games, 47 dates). Isolated leg ROI -1.01% (frozen CI95 [-8.62%, +5.06%], p=0.596), partnered ROI -2.23% (CI95 [-3.64%, -0.88%], p=0.999). Isolated minus partnered edge = **+1.12pp** (CI95 [-2.29pp, +0.14pp], two-sided p=0.090). The prior GB200-020-R3 isolated-leg deficit is not reproduced here; no market-vs-selection explanation earns ROI edge.

### NCAAF (separate sport)
- F1 2024-25 closing-consensus (provider 58): under extreme n=387, hit 0.5065, ask 0.5292, script ROI -7.76%, frozen **-7.95%** (CI95 [-16.65%, +1.61%], p=0.952). Under nonextreme n=1,140, script ROI -9.96%, frozen -10.14%. Favorite spread extreme n=386, hit 0.4741, ask 0.5282, script ROI -13.46%, frozen -13.63%.
- F1 dependence diff = +0.0150 (CI95 [-0.0132, +0.0430], p=0.1489; n_ext=386, n_non=1,129). No significant reversal or amplification.
- F3 Kalshi 2026-27 diagnostic only: 170 under+spread pairs, diff +0.0018 (CI95 [-0.0122, +0.0135], p=0.353); no model probabilities/closing lines for 2026-27, and 2025-26 real pricing is missing -> **NCAAF multi-season INCONCLUSIVE**.

### Autonomous feature discovery and multiplicity
All 37 test/candidate entries were included in BH/Holm correction. Tested NCAAB candidates (edge high minus low, two-sided cluster p): neutral site +2.27pp (p=0.097), conference game +0.99pp (p=0.285), prior eFG diff -1.31pp (p=0.157), prior TOV rate diff +0.89pp (p=0.345), prior ORB rate diff +0.17pp (p=0.914), prior FTR diff +0.20pp (p=0.820), prior close-rate avg -1.55pp (p=0.087), prior strength diff -0.29pp (p=0.776). Rest-days difference had zero-inflated split / no low group (not testable as median split). NCAAF candidates: prior PPG mismatch -0.47pp (p=0.836), neutral site -0.55pp (p=0.902), conference game -0.59pp (p=0.792). KenPom PIT tempo mismatch had n=0 (four snapshots 2026-12-26..30, no overlap with priced panels) -> INCONCLUSIVE. **After BH and Holm: 0 cells q<=0.05, 0 Holm<=0.05** (n_tests=37).

## Pass/fail gate
- Fee-adjusted OOS ROI at real prices > 0: **FAIL** (primary -3.41% frozen).
- Game and ET-date clustered 95% CI lower bounds > 0: **FAIL** (both negative/spanning zero).
- BH q <= 0.05 and Holm <= 0.05: **FAIL** (none).
- n >= 50 bets over >= 15 ET dates: **PASS** (2,596 bets over 281 ET dates in primary; 2,277 over 45 in F3).
- Consistent direction across full-season folds: **FAIL** (both F1 and F2 negative ROI; dependence sign negative).
- Model beats B1_market_close and Kalshi mid on Brier and log-loss vs price-matched placebo: **FAIL** for B1 close (worse on under/favspread/joint); F3 favspread is only marginally better than Kalshi mid on score (Brier 0.1145 vs 0.1142 worse in combined; under 0.1197 vs 0.1201 marginally better) with no ROI edge and model-filtered calibration much worse.
- Price-matched placebo comparison: extreme under ROI -3.24% vs nonextreme -8.65%, difference not significant, no positive edge.

## Why no edge and next branches
The hypothesized dependence is economically tiny (~0.1pp covariance in either regime), the bivariate model adds no proper-score skill over independent closing prices, and taker fees plus vig consume the small pre-fee extreme-under edge. Next branches:
1. **Separate market-regime test with true alternate spread/under quote pairs and two-way executable asks:** current same-game pair cells are dominated by main-line under legs and alt favorite spreads; build an event-time Kalshi/consensus panel for same-game favorite alt-spread + under combos with real two-sided quotes and test whether the negative dependence regime (if any) survives fees and maker fill-conditional simulation once `shadow_sim.parquet` is restored.
2. **NCAAF multi-season closing + Kalshi coverage:** obtain 2025-26 real closing consensus and 2026-27 closing lines (or broader schedule join coverage for Kalshi teams) and rerun the NCAAF F1/F2/F3 walk-forward with lagged scoring pace and pace-of-play proxies; also extend KenPom PIT snapshots over a full season to test tempo mismatch with point-in-time ratings.

## Artifacts and disk hygiene
- Report: `research/freebuff_runs/fbq994_corr_ncaab_ncaaf_nonnested_game_pace.md`
- Metrics JSON: `research/freebuff_runs/fbq994_corr_ncaab_ncaaf_nonnested_game_pace.json`
- Script: `research/freebuff_runs/fbq994_corr_ncaab_ncaaf_nonnested_game_pace.py`
- Preregistration: `research/freebuff_runs/fbq994_preregistration.json`
- Compact work outputs/eval metrics: `research/freebuff_runs/fbq994_work/` (including `eval_metrics/*.json`, `eval_experiments.jsonl`, `ncaab_results_part1.json`)
- **Disk hygiene:** after frozen_evaluator finished, the OOS prediction CSV at `research/freebuff_runs/fbq994_corr_ncaab_ncaaf_nonnested_game_pace_preds.csv` and all variant CSVs under `research/freebuff_runs/fbq994_work/eval_variants/` were deleted because the verdict is NO EDGE. Only compact eval JSONs, logs, script, preregistration, report and metrics JSON remain. No shared input parquets or other studies' files were deleted.

## 5-line verified summary (for findings owner; not appended to MASTER_FINDINGS.md)
OOS metric: NCAAB H1 extreme-mismatch under legs post-fee ROI -3.41% (frozen evaluator; F1+F2, real-vig book asks; hit 52.58% vs mean ask 52.35%); extreme-vs-nonextreme dependence diff -0.09pp (p=0.55), model fails to beat closing Brier/log-loss.
95% CI: post-fee ROI game-cluster 95% CI [-6.85%, +0.07%] (script game CI [-6.70%, +0.44%], ET-date CI [-6.96%, +0.54%]); dependence diff CI [-1.16pp, +1.03pp].
n: 2,596 primary bets (2,596 games, 281 ET dates); 2,277 F3 under-extreme legs over 45 ET dates; 37 total tests in BH/Holm (0 significant).
Verdict: NO EDGE for primary NCAAB; NCAAF multi-season INCONCLUSIVE; KenPom PIT tempo branch INCONCLUSIVE; H2/H3 NO EDGE.
Artifacts: research/freebuff_runs/fbq994_corr_ncaab_ncaaf_nonnested_game_pace.md; ...json; ...py; fbq994_preregistration.json; fbq994_work/ (compact eval metrics; raw preds deleted per NO EDGE disk hygiene).
