# FBQ-958: Correlated Skellam and bivariate count models for NHL and NFL margins, overtime and alt-spread cushions

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

**Confidence:** high against an executable ROI edge on the available multi-season real-price panel; medium overall because the canonical Dec-2026 Kalshi F3 execution check is INCONCLUSIVE (`results.jsonl` has zero NFL/NHL game-market tickers).

## Strongest counterargument first (and what the data show)

The market likely already prices team scoring dispersion, sport key numbers and any shared-pace effect, and fees plus real spread can exceed any remaining probability gap. The data agree. The preregistered primary model (`biv_cop_key`, correlated bivariate count with signed-dispersion marginals and key-number joint weights) does **not** beat the real-vig consensus close (B1 close proxy) on Brier or log-loss on any of the four panels: all point deltas are positive, and on NFL cushions/totals the clustered confidence bounds sit above zero (e.g. NFL total Brier delta `+0.00166`, ET-date CI `[+0.00040, +0.00292]`). The favored-team plus-handicap cushion family has fee-adjusted OOS ROI of `-3.05%` to `-4.29%` in five of six primary cells; the lone positive point estimate (NFL `k=3.5`, `+4.90%`, `n=98`) has confidence intervals spanning zero and inconsistent fold signs. The primary signal also loses to a price-matched placebo (`-3.67%` vs `-3.59%`, `p=0.541`). Finally, the shared-pace mechanism itself is rejected in every fold: residual home/away score correlation is negative (NFL `-0.004` to `-0.020`; NHL `-0.082` to `-0.091`), so the positive shared-pace parameter is estimated at zero (`lambda_shared=0`) and the shared-pace Poisson model collapses to independent Skellam.

## 1. Data, fixed split, and guardrails

**Odds and panels (read-only parquet/pickle inputs; no SQLite opened):**

- Source: `research/runpod_gpu/batch19_build/data/sharp_event_odds.parquet` (`close`/`close_alts`, `alternate_spreads`/`alternate_totals`, 8 bookmakers). All `commence_time` values were converted from UTC to `America/New_York` ET `et_date` before joining to game tables.
- **NFL:** 799 raw odds events; 789 matched to `nfl_games.parquet`; 10 events excluded because they fall on the Nov 28-29, 2026 holdout dates (and were not fitted or scored). Seasons `[2024, 2025, 2026]`. Spread pair rows `213,544`, cushion panel rows `3,061`; total pair rows `230,045`, total panel rows `30,838`.
- **NHL:** 3,320 raw odds events; 3,139 matched; 181 unmatched (15 holdout-date games plus 166 playoff/no-regular-season-game rows not present in the regular-season game tables). Seasons `[2024, 2025, 2026]`. Spread pair rows `72,812`, cushion panel rows `5,379`; total pair rows `103,906`, total panel rows `21,531`.
- **NHL final scores:** 2023-25 seasons use `research/nhl_factors/games_analysis.pkl` finals (`gf_h_fin`/`ga_h_fin`, OT/SO winner goal included) and regulation scores (`reg_h`/`reg_a`); 2026-27 through 2026-12-26 uses `nhl_games.parquet` `box_2026` final scores (verified 492/492 against `nhl_box_player_games.parquet` on overlap). This fixes the earlier draft's use of tied OT/SO scores in 2023-25.
- **Fixed split:** expanding season walk-forward, train seasons `< test season`: test 2024 (train 2023), test 2025 (train 2023-24), test 2026 (train 2023-25). Zero game overlap. All dates `<= 2026-12-26`; Nov 28-29, 2026 excluded from all training, feature-state updates, and scoring (NFL 10 games, NHL 15 games).
- **Pricing guardrails:** real-vig multi-book consensus fair requires `n_books>=2` and `1.02 < overround <= 1.10`; execution uses the best real decimal close price across books. Exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100` with `p=1/decimal`; per-contract profit `y - p - fee`, ROI `sum(profit)/sum(p)`. Half-point lines only (no pushes); missing outcomes excluded. `translated_main_fair` used = 0; synthetic rows used = 0.
- **Spread note:** the historical sportsbook consensus table has no bid/ask quote. Its two-way overround proxy is ~1.063 at the median (~6.3c), so a Kalshi `spread<=0.05` filter cannot be meaningfully applied to these sportsbook rows. The Kalshi spread audit is reported in F3 (4,888 NFL/NHL game tickers pass `<=0.05`) but F3 is INCONCLUSIVE for lack of settled game tickers in `results.jsonl`.
- **No maker claim:** `research/strategy_lab/shadow_quotes.db` is 0 bytes; no maker ROI/EDGE claim is made. No bets, trading APIs, live processes, recorders, or git commit/push were touched. Target report/metrics/script are untracked; no git-tracked study report was overwritten.

## 2. Models and fold parameters

All models are anchored to the same event's main spread and main total real-vig consensus close probabilities and derive margin, spread and total probabilities from one coherent joint score distribution. NHL models the regulation joint distribution, then moves tied regulation scores to a one-goal OT/SO result using the training-period home OT win share. Key-number weights multiply the final joint pmf on key margins (`|x-y|`) and key totals (`x+y`), then renormalize.

Models tested:

- `indep`: independent Skellam (Poisson home/away).
- `biv_shared`, `biv_shared_key`: classical shared-pace bivariate Poisson (positive shared component), with/without key weights.
- `nb`, `nb_key`: independent NB2 marginals (positive dispersion only), with/without key weights.
- `disp`, `disp_key`: independent signed-dispersion marginals (NB2 when dispersion > 0, underdispersed binomial when dispersion < 0), with/without key weights.
- `biv_cop`, `biv_cop_key`: Gaussian-copula correlated bivariate count with signed-dispersion marginals and signed residual correlation, with/without key weights.
- `biv_cop_key` is the **preregistered primary** model (see `fbq958_preregistration.json`).
- Game-log feature variants: `biv_cop_key_feat_pace` (`roll_pace_5`), `_feat_rest` (`rest_diff`), `_feat_rmargin` (`roll_margin_diff`).

| Fold | Train seasons | alpha_home | alpha_away | rho_resid | lambda_shared | key margins | key totals | p_home_OT |
|---|---|---:|---:|---:|---:|---|---|---:|
| NFL 2024 | 2023 | 0.1529 | 0.1669 | -0.0037 | 0.0 | 3:1.78, 7:1.29 | 41:1.52 | - |
| NFL 2025 | 2023-24 | 0.1444 | 0.1527 | -0.0205 | 0.0 | 3:1.74, 7:1.24 | 41:1.24, 44:1.07, 47:1.11 | - |
| NFL 2026 | 2023-25 | 0.1380 | 0.1557 | -0.0204 | 0.0 | 3:1.79, 7:1.29 | 41:1.17, 44:1.14, 47:1.16 | - |
| NHL 2024 | 2023 | -0.0081 | 0.0167 | -0.0855 | 0.0 | none | none | 0.551 |
| NHL 2025 | 2023-24 | -0.0075 | 0.0146 | -0.0824 | 0.0 | none | none | 0.545 |
| NHL 2026 | 2023-25 | -0.0071 | 0.0027 | -0.0910 | 0.0 | none | none | 0.525 |

Findings: NFL scores are overdispersed relative to Poisson (`alpha ~0.14-0.17`), so NB2 captures most of the improvement over Skellam. NHL home scores are slightly underdispersed (`alpha_home ~ -0.007`) and away scores are near Poisson/slightly overdispersed; signed dispersion plus negative correlation narrows the market gap. Positive shared pace is rejected in every fold (`lambda_shared=0`; residual correlation negative). NFL key-number weights activate at margins 3 and 7 and totals 41/44/47; NHL key weights did not exceed the 2% training-ratio threshold.

## 3. Multi-season WF calibration vs B1 consensus close

`B1_market_close` baseline is the real-vig multi-book consensus close fair probability at the same alt line. Delta = model loss minus market loss (positive = model worse). CIs are 95% cluster-bootstrap by ET date; `q_BH` is across the 180-test family.

| Panel | Model | Brier delta (ET-date CI) | LogLoss delta (ET-date CI) | Brier p | q_BH |
|---|---|---:|---:|---:|---:|
| **NFL spread cushion** (n=3,061) | indep | +0.00773 [+0.00108, +0.01468] | +0.03844 [+0.01411, +0.06431] | 0.986 | 1.00 |
| | biv_shared_key | +0.00686 [+0.00046, +0.01353] | +0.03464 [+0.01130, +0.05929] | 0.978 | 1.00 |
| | nb_key | +0.00138 [-0.00008, +0.00294] | +0.00370 [-0.00001, +0.00768] | 0.966 | 1.00 |
| | biv_cop_key (primary) | +0.00150 [+0.00001, +0.00307] | +0.00406 [+0.00024, +0.00822] | 0.974 | 1.00 |
| | feat_rmargin | -0.00017 [-0.00396, +0.00376] | -0.00195 [-0.01198, +0.00941] | 0.465 | 1.00 |
| **NFL total over** (n=30,838) | indep | +0.01189 [+0.00898, +0.01525] | +0.10173 [+0.08184, +0.12346] | 1.000 | 1.00 |
| | biv_shared_key | +0.01233 [+0.00941, +0.01574] | +0.10425 [+0.08420, +0.12613] | 1.000 | 1.00 |
| | nb_key | +0.00171 [+0.00045, +0.00298] | +0.00374 [+0.00052, +0.00696] | 0.994 | 1.00 |
| | biv_cop_key (primary) | +0.00166 [+0.00040, +0.00292] | +0.00360 [+0.00033, +0.00685] | 0.992 | 1.00 |
| | feat_rmargin | +0.00227 [+0.00055, +0.00406] | +0.00493 [+0.00091, +0.00924] | 0.994 | 1.00 |
| **NHL spread cushion** (n=5,379) | indep | +0.00251 [+0.00053, +0.00450] | +0.01181 [+0.00376, +0.01967] | 0.995 | 1.00 |
| | biv_shared_key | +0.00251 [+0.00053, +0.00450] | +0.01181 [+0.00376, +0.01967] | 0.995 | 1.00 |
| | nb_key | +0.00221 [+0.00028, +0.00411] | +0.01030 [+0.00263, +0.01780] | 0.991 | 1.00 |
| | biv_cop_key (primary) | +0.00117 [-0.00046, +0.00274] | +0.00542 [-0.00092, +0.01150] | 0.932 | 1.00 |
| | feat_rmargin | +0.00180 [-0.00001, +0.00359] | +0.00941 [+0.00152, +0.01723] | 0.978 | 1.00 |
| **NHL total over** (n=21,531) | indep | +0.00045 [-0.00022, +0.00116] | +0.00077 [-0.00116, +0.00277] | 0.901 | 1.00 |
| | biv_shared_key | +0.00045 [-0.00022, +0.00116] | +0.00077 [-0.00116, +0.00277] | 0.901 | 1.00 |
| | nb_key | +0.00050 [-0.00017, +0.00121] | +0.00094 [-0.00096, +0.00291] | 0.927 | 1.00 |
| | biv_cop_key (primary) | +0.00038 [-0.00034, +0.00112] | +0.00060 [-0.00156, +0.00287] | 0.851 | 1.00 |
| | feat_rmargin | +0.00038 [-0.00033, +0.00113] | +0.00062 [-0.00153, +0.00286] | 0.851 | 1.00 |

Summary: **no model beats the B1 consensus close on either Brier or log-loss with clustered CI upper bounds below zero**. The correlated bivariate copula model does improve over independent Skellam on NHL spread cushions (`Brier delta +0.00251 -> +0.00117`), but its point estimate is still worse than market and its CI spans zero. NFL NB2/copula models cut most of the Poisson gap but remain slightly worse than market. All 96 calibration Brier/log-loss tests have BH/Holm `q=1.0`.

## 4. Preregistered betting family: favored-team plus-handicap cushions

Signal: `p_model(biv_cop_key) - de-vig consensus fair >= 0.02`; buy the favored team's plus-handicap cushion at the best real close price, exact ceil fee. Multiplicity: 180 tests = 72 betting cells + 96 calibration Brier/log-loss tests + 12 PBP feature calibration tests. All primary cells have BH `q=1.0`, Holm `q=1.0`.

| Sport | Cushion k | n | ET dates | Hit | Mean model p | Mean fair | Mean edge | Gross ROI | Fee ROI | 95% CI event | 95% CI ET date | Fold ROIs (2024/2025/2026) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---|
| NFL | 1.5 | 193 | 85 | 0.606 | 0.614 | 0.583 | +0.031 | +0.43% | **-3.05%** | [-14.40%, +8.35%] | [-13.27%, +7.50%] | -0.46% / -0.88% / -10.57% |
| NFL | 2.5 | 226 | 94 | 0.628 | 0.644 | 0.610 | +0.035 | -0.31% | **-3.84%** | [-13.58%, +6.66%] | [-12.92%, +5.19%] | -2.04% / -3.30% / -7.34% |
| NFL | 3.5 | 98 | 59 | 0.765 | 0.716 | 0.684 | +0.032 | +10.76% | **+4.90%** | [-7.26%, +16.04%] | [-5.90%, +14.93%] | +2.36% / -1.28% / +16.94% |
| NFL | 6.5 | 99 | 60 | 0.778 | 0.793 | 0.760 | +0.033 | -2.05% | **-4.29%** | [-14.82%, +5.86%] | [-14.83%, +6.14%] | -12.01% / -7.84% / +10.35% |
| NHL | 1.5 | 2,271 | 418 | 0.793 | 0.831 | 0.774 | +0.057 | -2.61% | **-4.14%** | [-6.21%, -2.17%] | [-6.35%, -1.92%] | -5.66% / -3.56% / -1.01% |
| NHL | 2.5 | 3,108 | 427 | 0.850 | 0.892 | 0.829 | +0.063 | -2.40% | **-3.57%** | [-5.07%, -2.15%] | [-5.02%, -2.09%] | -4.31% / -3.37% / -2.43% |

- No primary cell passes the EDGE gate: all fail ROI/CI and/or fold-direction and Brier/log-loss gates; all fail multiplicity; F3 Kalshi-mid comparison is unavailable. No cell passes `hist_gate_pass_without_kalshi`.
- **Price-matched placebo (primary model, all cushion rows):** signal `n=5,995`, 454 ET dates, signal ROI `-3.67%`; placebo mean `-3.59%`, 95% CI `[-4.69%, -2.46%]`, `p_placebo_ge_signal=0.541`. The signal is not better than random price-matched bets.
- **Secondary near-miss (not primary):** `biv_cop_key_feat_rmargin` NFL `k=3.5`: `n=421`, 116 ET dates, fee ROI `+5.23%`, event CI `[+0.68%, +9.45%]`, date CI `[+1.81%, +8.86%]`, folds `+5.3% / +7.0% / +2.7%`, raw `p_cons=0.0083`. However it is a feature variant, its BH `q=1.0` and Holm `q=1.0` after 180 tests, its calibration does not beat market on Brier/log-loss (CI spans zero, and other panels are worse), and F3 is unavailable. It cannot pass the preregistered gate and is consistent with multiple-testing noise across 72 betting cells; 13 of 72 cells have positive point ROI.

## 5. Feature discovery

### Multi-season game-log candidates (strict chronological WF; in BH/Holm)

`roll_pace_5` (both teams' prior-5-game average total), `rest_diff` (prior rest days difference) and `roll_margin_diff` (home minus away prior-5-game average margin) were applied as primary-model variants and included in calibration and betting cells. None beats market on Brier or log-loss with clustered CI upper bounds below zero, and all BH/Holm `q=1.0`. The best point result is NFL spread cushion `biv_cop_key_feat_rmargin`: Brier delta `-0.00017` (ET-date CI `[-0.00396, +0.00376]`, `p=0.465`), log-loss delta `-0.00195` (CI `[-0.01198, +0.00941]`), but NFL total and both NHL panels are worse, and the betting cell fails multiplicity.

### Local PBP candidates: NFL 2026 intra-season rolling-origin WF (in BH/Holm)

`research/feature_mart/pbp/` NFL PBP covers only 2026 (220 matched games, 51 dates, 2026-09-09..2026-12-26). Three candidates were built from strictly prior games (`shift(1).rolling(4)` by team, excluding Nov 28-29): `pbp_pass_oe` (home minus away rolling `team_pass_oe`), `pbp_pace` (sum of rolling `team_plays`), `pbp_rz_td` (home minus away rolling red-zone TD rate from `nfl_plays`). Intra-2026 WF folds: train before 2026-10-01 -> test Oct; train before 2026-11-01 -> test Nov; train before 2026-12-01 -> test Dec. Each test date is OOS once; no fit on Nov 28-29.

| Candidate | Panel | n | Brier delta (ET-date CI) | LogLoss delta (ET-date CI) | p (Brier / LL) | q_BH |
|---|---|---:|---:|---:|---:|---:|
| pbp_pass_oe | NFL spread cushion | 683 | +0.00259 [-0.00583, +0.01011] | +0.00883 [-0.01457, +0.03158] | 0.783 / 0.817 | 1.00 |
| pbp_pass_oe | NFL total over | 7,845 | +0.00881 [-0.00042, +0.01830] | +0.02318 [-0.00216, +0.05070] | 0.989 / 0.984 | 1.00 |
| pbp_pace | NFL spread cushion | 683 | +0.00229 [-0.00531, +0.00894] | +0.00647 [-0.01289, +0.02310] | 0.781 / 0.809 | 1.00 |
| pbp_pace | NFL total over | 7,845 | +0.00193 [+0.00003, +0.00355] | +0.00364 [-0.00153, +0.00835] | 0.975 / 0.905 | 1.00 |
| pbp_rz_td | NFL spread cushion | 683 | +0.00318 [-0.00125, +0.00754] | +0.00859 [-0.00312, +0.02095] | 0.956 / 0.956 | 1.00 |
| pbp_rz_td | NFL total over | 7,845 | +0.00166 [-0.00016, +0.00335] | +0.00293 [-0.00164, +0.00722] | 0.969 / 0.894 | 1.00 |

All PBP candidates are worse than market on both panels; all fail BH/Holm (`q=1.0`). **NHL PBP limitation:** local `nhl_games.parquet`/`nhl_plays.parquet` cover only 21 games and 2 dates (2026-03-28/29; 6,777 plays), so no NHL PBP candidate is WF-testable on the 2024-2026 splits. It is reported as a data limitation, not a feature claim.

## 6. Dec-2026 F3 canonical execution check

Canonical FBQ-911 Design B folds were loaded from `fbq911_canonical_dec2026_split.json` (train 12-03..06 -> test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27).

- `quote_time_log` files: 614. Audit window 2026-12-03..2026-12-27 (ET): 3,228,848 rows, 72,108 tickers, 25 ET dates, 4,499 NFL/NHL game-market tickers. Overall quote_time_log: 3,581,780 rows, 80,941 tickers, 28 ET dates.
- NFL/NHL game markets exist in quote_time_log: NFL moneyline 98 tickers / 14 dates, spread 1,253 / 14, total 931 / 14; NHL moneyline 348 / 24, spread 696 / 24, total 1,566 / 24. 4,888 NFL/NHL game tickers pass the `spread<=0.05` paired-quote audit.
- `results.jsonl`: 35,508 tickers; overall overlap with quote_time_log tickers = 35,303. **NFL/NHL game-market tickers with a result = 0.** `results.jsonl` contains KXNBA/KXNHL player props and KXNCAAMBGAME/SPREAD/TOTAL, but no `KXNFLGAME`/`KXNHLGAME` tickers.
- **F3 status: INCONCLUSIVE.** Canonical F3 cannot be joined to `results.jsonl`, so the Kalshi-mid Brier/log-loss comparison and Kalshi real-ask ROI execution check cannot be scored. Because Kalshi-mid is unavailable, the EDGE gate cannot pass regardless of historical results.

## 7. Why no edge and next branches

1. **Fees and real spread consume the signal:** favored-cushion fee-adjusted ROI is negative in five of six primary cells; the only positive cell (`NFL k=3.5`) has CIs spanning zero and inconsistent fold signs. The signal ROI is no better than a price-matched placebo.
2. **The market already prices the count shape:** independent Skellam is badly miscalibrated against alt lines (NFL cushion Brier delta `+0.00773`, log-loss `+0.03844`). NB2/correlated-copula dispersion removes most of that gap, but the best models still do not beat the real-vig consensus close. Positive shared pace is rejected by negative residual correlation; the useful part is team-specific over/under-dispersion, not shared pace.
3. **F3 execution check is missing required settled game results:** no Kalshi mid comparison is possible for NFL/NHL game margins.
4. **No replication of a DEPLOYABLE FIX:** no model beats B1 close on Brier and log-loss with both clustered CI upper bounds below zero and BH/Holm `q<=0.05`; all calibration `q=1.0`.

**Next branches:**

1. Obtain settled Dec-2026 Kalshi NFL/NHL game-market results (`KXNFLGAME`/`KXNHLGAME` tickers) and rerun the canonical FBQ-911 Design B F3 check with Kalshi mid baseline, real asks, and `spread<=0.05`.
2. Source multi-season shift/play-level NHL and NFL PBP panels (currently NHL PBP has only 2 dates and NFL PBP only 2026) to test pace, red-zone and goaltender/empty-net candidates in strict multi-season WF on an independent real-ask panel, including team-specific underdispersed/bivariate count shapes.

## 8. Artifacts and compliance

- Report: `research/freebuff_runs/fbq958_stat_skellam_correlated_scores_alt_spreads.md`
- Metrics: `research/freebuff_runs/fbq958_stat_skellam_correlated_scores_alt_spreads.json`
- Script: `research/freebuff_runs/fbq958_stat_skellam_correlated_scores_alt_spreads.py`
- Preregistration: `research/freebuff_runs/fbq958_preregistration.json`
- OOS predictions CSV: omitted (verdict NO EDGE); no raw prediction dumps kept.
- Compliance: real-vig multi-book consensus and best real close prices only; `translated_main_fair=0`; synthetic rows=0; ET slate-date joins; Nov 28-29 excluded; no maker-ROI claim; no SQLite opened/written; no bets/trading APIs/secrets/live edits; no git commit/push; no git-tracked study report overwritten.
