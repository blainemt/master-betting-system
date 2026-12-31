# GH-038 — Posterior credible bounds and correlation-sensitivity stress test for 3-5 leg same-game stacks

**Verdict: NO EDGE** (`EDGE=false`, `DEPLOYABLE_FIX=false`)
**Date:** 2026-12-30 · **Study:** GH-038 Scout 002 · **Research only** — no bets, no API calls, no live model changes, no `git push`.

## Hypothesis

A posterior lower credible bound (CLB) on joint leg-hit probability — using a game-bootstrap correlation posterior plus marginal uncertainty — will avoid fragile same-game 3-5 leg stacks that point-estimate copula selection over-bets. If successful, CLB selection should produce a fee/RFQ-adjusted out-of-sample edge and near-nominal credible-interval coverage. The test also compares point-probability selection, posterior-mean selection, and an independence baseline.

## Verdict summary

**NO EDGE.** The CLB gate reduced the number of bet tickets and drawdown versus point-probability selection, but it did not produce a multiplicity-robust, RFQ-positive, coverage-valid edge.

- **Historical OOS, k=3-5 (29,231 tickets / 378 ET dates / 1,433 games):**
  - `point_posEV`: 6,535 tickets, edge **+0.03pp** (95% date CI [-0.74, +0.84]pp), RFQ edge **-1.06pp**.
  - `postmean_posEV`: 5,316 tickets, **+0.43pp** ([-0.45, +1.30]pp), RFQ **-0.68pp**.
  - `clb_posEV`: 3,864 tickets, **+0.92pp** ([-0.23, +1.92]pp), RFQ **-0.14pp**.
  - `ind_posEV`: 41 tickets, **-10.35pp** ([-13.60, -4.89]pp), RFQ **-11.41pp**.
  - Nominal best `clb_top1`: 2,563 tickets, **+1.38pp** ([+0.04, +2.57]pp), RFQ **+0.32pp**, p=0.0200, **BH q=0.174 (0/9 BH pass)**.
  - `point_top1`: 3,337 tickets, **+1.02pp** ([-0.12, +2.23]pp), RFQ **-0.05pp**, p=0.0519, q=0.174.
- **Dec-2026 F3 real-Kalshi OOS, k=3-5 (3,668 tickets / 16 ET dates / 187 games):**
  - `point_posEV`: 919 tickets, edge **+0.01pp** ([-2.56, +2.46]pp), RFQ **-2.27pp**.
  - `postmean_posEV`: 926 tickets, **-0.50pp** ([-3.79, +2.50]pp), RFQ **-2.77pp**.
  - `clb_posEV`: 572 tickets, **-1.34pp** ([-5.20, +2.09]pp), RFQ **-3.84pp**.
  - `point_top1`: 475 tickets, **+0.71pp** ([-3.61, +4.99]pp), RFQ **-1.77pp**.
  - `clb_top1`: 383 tickets, **+0.24pp** ([-4.82, +4.65]pp), RFQ **-2.23pp**.
  - All 9 tests fail BH (min q=0.960).
- **Coverage failure (central finding):** 90% posterior intervals for selected-ticket date-group hit rates covered only 2.3-11.3% of date groups in historical k=3-5 and 3.4-13.8% in F3; overall realized hit was outside the 90% interval for every primary strategy (0 overall coverage). The posterior is **overconfident**, not protective.
- **Correlation posterior:** strong same-player same-side correlations (NBA ~+0.26, NFL ~+0.52 to +0.59, NHL ~+0.17 to +0.20 posterior mean), with same-team/opponent and different-player correlations near zero. Posterior uncertainty shrinks point estimates, especially NFL and NHL same-player.
- **Sensitivity:** ~42-43% of historical point-positive k=3-5 tickets flip negative at -5bp or -10bp correlation stress; median all-ticket break-even correlation shift is +3.2pp. F3 shows wider fragility (q10 -11.2pp, q50 +3.7pp, q90 +18.8pp).

## Data and guardrails

| Item | Detail |
|---|---|
| Historical main-line panel | `research/freebuff_runs/gh038_work/inputs/legs_main.parquet` from `research/freebuff_runs/fs_parlay_legs.parquet` (`alt_dist==0`, NBA/NFL/NHL): 196,476 legs before exclusion; 1,940 Nov 28-29 legs excluded; **194,536 legs / 97,268 paired contracts** (NBA 73,146; NFL 16,299; NHL 7,823). Seasons 2023-24, 2024-25, 2025-26. |
| Historical price source | NBA fair = real-vig `consensus_main`; historical NFL/NHL = `book_contract` (non-executable book prices). **Zero `translated_main_fair` rows used.** |
| Team/opponent join | `research/freebuff_runs/fs_nba_base.parquet` (73,943 rows); verified 100% team and 100% ET date match. |
| F3 real-Kalshi test | `research/freebuff_runs/gh038_work/inputs/f3_panel.parquet` from `f3_audit.parquet`: 53,206 raw rows / 18 ET dates (gate PASS); NBA+NHL subset 27,363 rows / 16 ET dates / **13,657 paired contracts**; real YES/NO Kalshi asks. Uses raw F3 `model_p` (YES+NO=1) as marginal point probability with fixed residual uncertainty 0.12/0.08. |
| `odds_hist.db` audit | Read-only URI `mode=ro` audit only: 689,912 `prop_lines` rows (NBA 480,392; NFL 144,692; NHL 64,828), 13 books, pregame `snapshot_ts <= commence_time`: NBA 475,249; NFL 144,630; NHL 64,828. Not used for fitting or ROI. No other DB opened. |
| Real-ticket context | `data/real_kalshi_combos.jsonl`: 2,857 lines, only 24 records with 2-5 legs (insufficient; 2 flagged in-game; mostly legacy/other). `gh036_work/inputs/dabble_hedge_legs.csv`: 711 legs, slips of 14-20 legs only. Context only; not pooled into primary evidence. |
| Fee / RFQ / maker rules | Taker fee `ceil(0.07*p*(1-p)*100)/100`; RFQ cuts from FBQ-404 SLQ-028 buckets. No maker ROI claim; `fbq404_work/shadow_sim.parquet` absent. |
| Code constraints | No APIs, no bets, no secrets, no live changes. Compute offloaded to Agent37 because local RAM <512 MB; local only reads/writes summaries. |
| F3 coverage consistency | All timestamps converted to `America/New_York` ET dates before joins/splits. |

## Design

- **Folds:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 train 2023-24..2025-26 -> test Dec-2026 real Kalshi asks.
- **Primary scope:** k=3-5 same-game stacks. k=2 is secondary only.
- **Marginals:** Empirical-Bayes Beta-Binomial shrink of each leg family's hit rate toward a blended market logit (`p_mkt`), with per-family residual variance prior; all 9 sport x market fits converged `OK` and produced blend probabilities for F1/F2/F3. Market alone was competitive; marginal blend was modest.
- **Joint model:** Gaussian copula over per-leg latent z-scores, with correlation families indexed by same-player / same-team / opponent / different-player and same-side / mixed-side. For each game/fold/sport/k, empirical tetrachoric correlations are estimated from OOS/training game residuals; a 5% lower credible bound uses game-bootstrap correlation draws (N=400) combined with marginal posterior draws. Symmetric PSD projection enforces valid correlation matrices.
- **Selection rules:** Require positive expected value after exact taker fee:
  - `point_posEV`: `p_point - allin_base > 0`
  - `postmean_posEV`: `p_postmean - allin_base > 0`
  - `clb_posEV`: `p_clb05 - allin_base > 0`
  - `ind_posEV`: independence product `prod(p_i) - allin_base > 0`
  - `*_top1`: among positive-EV tickets, best ticket per fold/sport/date/game/k.
  - `*_topdecile`: top 10% per fold/sport/date among positive-EV tickets.
- **Inference:** Date-clustered bootstrap 95% CIs (2,000 draws) for edge/ROI; one-sided p-values against zero edge; Benjamini-Hochberg and Holm across 9 strategy tests per scope. Coverage checks 5-95% posterior interval for selected-ticket date-group mean hit and overall mean hit.

## Posterior correlation estimates

Posterior means are from the marginal-uncertainty + game-bootstrap correlation prior; `rho_hat` is the empirical training correlation. Side-consistent same-player estimates dominate; same-team/opponent and different-player are near zero.

| Fold / sport | Pair family (YY same-side) | `rho_hat` | Posterior mean ± sd |
|---|---|---:|---:|
| F1 NBA | same_player | +0.2686 | +0.2633 ± 0.0097 |
| F1 NBA | same_team | -0.0062 | -0.0060 ± 0.0038 |
| F1 NBA | opponent | -0.0026 | -0.0028 ± 0.0038 |
| F1 NFL | same_player | +0.6282 | +0.5194 ± 0.0289 |
| F1 NFL | diff_player | -0.0059 | -0.0103 ± 0.0081 |
| F1 NHL | same_player | +0.2841 | +0.1692 ± 0.0440 |
| F1 NHL | diff_player | +0.0046 | +0.0001 ± 0.0132 |
| F2 NBA | same_player | +0.2571 | +0.2543 ± 0.0073 |
| F2 NFL | same_player | +0.6225 | +0.5743 ± 0.0193 |
| F2 NHL | same_player | +0.2221 | +0.1831 ± 0.0290 |
| F3 NBA | same_player | +0.2592 | +0.2569 ± 0.0066 |
| F3 NFL | same_player | +0.6260 | +0.5930 ± 0.0159 |
| F3 NHL | same_player | +0.2356 | +0.2021 ± 0.0261 |

Full parameter vectors, including mixed-side and cross-family terms, are in `gh038_scout_002_posterior_joint_fragility.json` under `posterior_params`.

## Historical OOS results — primary k=3-5

29,231 tickets / 378 ET dates / 1,433 games. Edge is mean profit per ticket (`hit - allin_base`); CI is 95% date-clustered; ROI is standard cost-weighted `sum(profit)/sum(allin)` (not the per-ticket average return); RFQ edge is mean profit per ticket after RFQ cut. Coverage is the fraction of selected date groups where realized mean hit lies in the 90% posterior interval.

| Strategy | n | Hit | Edge (pp) | 95% CI (pp) | RFQ edge (pp) | Std ROI | p | BH q | Date cov |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| `point_posEV` | 6,535 | 11.83% | +0.03 | [-0.74, +0.84] | -1.06 | +0.23% | 0.479 | 0.616 | 11.3% |
| `postmean_posEV` | 5,316 | 12.72% | +0.43 | [-0.45, +1.30] | -0.68 | +3.49% | 0.176 | 0.316 | 6.7% |
| `clb_posEV` | 3,864 | 12.63% | +0.92 | [-0.23, +1.92] | -0.14 | +7.85% | 0.058 | 0.174 | 3.2% |
| `ind_posEV` | 41 | 2.44% | -10.35 | [-13.60, -4.89] | -11.41 | -80.93% | 1.000 | 1.000 | 0.0% |
| `point_top1` | 3,337 | 12.50% | +1.02 | [-0.12, +2.23] | -0.05 | +8.90% | 0.052 | 0.174 | 3.3% |
| `clb_top1` | 2,563 | 12.95% | +1.38 | [+0.04, +2.57] | +0.32 | +11.95% | 0.020 | 0.174 | 2.3% |
| `ind_top1` | 38 | 2.63% | -10.36 | [-13.80, -4.64] | -11.43 | -79.74% | 1.000 | 1.000 | 0.0% |
| `point_topdecile` | 914 | 14.55% | +1.04 | [-1.05, +3.25] | -0.13 | — | 0.172 | 0.316 | 1.0% |
| `clb_topdecile` | 656 | 13.41% | +1.01 | [-1.49, +3.74] | -0.06 | — | 0.244 | 0.365 | 0.0% |

- **BH/Holm:** 0/9 pass BH (min q=0.1737) and 0/9 pass Holm.
- **Overall credible-interval coverage:** **0** for every strategy above; the realized hit rate is below the posterior lower bound for each primary positive-EV selection.
- **F1/F2 instability:** `clb_top1` edge is +1.99pp in F1 (RFQ +0.91pp) but +0.87pp in F2 (RFQ -0.18pp). `clb_posEV` is +1.81pp in F1 (RFQ +0.73pp) but +0.24pp in F2 (RFQ -0.80pp). `postmean_posEV` is +0.99pp in F1 and -0.01pp in F2.
- **Sport split (k=3-5):** `clb_top1` NBA n=1,806 edge +1.67pp / RFQ +0.62pp; NFL n=521 +1.97pp / RFQ +0.80pp; NHL n=236 **-2.14pp / RFQ -3.09pp**. The nominal pooled result is carried by NBA/NFL and fails in NHL.
- **k=2 secondary:** including k=2 worsens broad selection (`point_posEV` n=9,096 edge -1.36pp; `postmean_posEV` -1.16pp; `clb_posEV` -0.57pp); k=2 is not a rescue path.

## Dec-2026 F3 real-Kalshi results — primary k=3-5

3,668 tickets / 16 ET dates / 187 games. These use real Kalshi YES/NO asks and the F3 marginal model probabilities.

| Strategy | n | Hit | Edge (pp) | 95% CI (pp) | RFQ edge (pp) | Std ROI | p | BH q | Date cov |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| `point_posEV` | 919 | 25.90% | +0.01 | [-2.56, +2.46] | -2.27 | +0.02% | 0.489 | 0.960 | 10.3% |
| `postmean_posEV` | 926 | 25.38% | -0.50 | [-3.79, +2.50] | -2.77 | -1.92% | 0.621 | 0.960 | 13.8% |
| `clb_posEV` | 572 | 27.62% | -1.34 | [-5.20, +2.09] | -3.84 | -4.61% | 0.776 | 0.960 | 13.8% |
| `ind_posEV` | 678 | 27.58% | -1.42 | [-5.00, +1.78] | -3.92 | -4.90% | 0.800 | 0.960 | 3.4% |
| `point_top1` | 475 | 29.47% | +0.71 | [-3.61, +4.99] | -1.77 | +2.45% | 0.389 | 0.960 | 6.9% |
| `clb_top1` | 383 | 28.72% | +0.24 | [-4.82, +4.65] | -2.23 | +0.83% | 0.481 | 0.960 | 10.3% |
| `ind_top1` | 398 | 29.90% | -0.94 | [-5.46, +3.05] | -3.56 | -3.04% | 0.701 | 0.960 | 3.4% |
| `point_topdecile` | 108 | 26.85% | -3.39 | [-9.15, +2.23] | -5.91 | -17.66% | 0.872 | 0.960 | 6.9% |
| `clb_topdecile` | 71 | 23.94% | -7.28 | [-16.44, +0.84] | -9.89 | -37.55% | 0.960 | 0.960 | 0.0% |

- **BH/Holm:** 0/9 pass BH (min q=0.960) and 0/9 pass Holm.
- **Coverage:** 0 overall coverage for every strategy; date-group coverage only 3.4-13.8% for positive-EV selections. For example, `clb_top1` overall 90% interval [35.52%, 39.00%] vs realized hit 28.72%; `point_posEV` [30.03%, 32.89%] vs 25.90%.
- F3 mean all-in costs are much higher (~0.26-0.29 vs ~0.12 historical), so RFQ edge is negative for every positive-EV rule.

## Coverage failure and sensitivity stress

**Coverage failure.** For each selected strategy, the worker forms each date group's posterior predictive mean draw across selected tickets, takes the 5th-95th percentiles, and checks whether realized grouped hit rate lies inside. Historical k=3-5 results:

| Strategy | Date groups covered | Overall interval | Realized hit | Overall covered? |
|---|---:|---|---:|---|
| `point_posEV` | 11.3% | [14.61%, 16.20%] | 11.83% | No |
| `postmean_posEV` | 6.7% | [16.72%, 17.69%] | 12.72% | No |
| `clb_posEV` | 3.2% | [17.26%, 18.06%] | 12.63% | No |
| `point_top1` | 3.3% | [15.75%, 17.10%] | 12.50% | No |
| `clb_top1` | 2.3% | [17.65%, 18.43%] | 12.95% | No |

This is severe undercoverage: the posterior intervals are centered above realized selected-ticket hit rates and are far too narrow relative to date-group variation. The result suggests the game-bootstrap correlation posterior plus marginal posterior draws understate selection/temporal/model risk, so a "lower credible bound" is not a reliable safety gate.

**Sensitivity stress.** `delta` is added to the estimated correlation vector before PSD projection; positive delta strengthens same-side positive correlations. `flip_neg005/010` is the share of point-positive tickets whose base EV is positive at delta=0 but turns negative at delta=-0.05/-0.10.

| Scope | Point-positive tickets | Flip at -5bp | Flip at -10bp | Break-even Δρ q10 / q50 / q90 |
|---|---:|---:|---:|---|
| Historical k=3-5 | 6,535 | 42.97% | 42.14% | -1.53pp / +3.22pp / +6.73pp |
| Historical all k=2-5 | 9,096 | 31.1% | 30.7% | -1.59pp / +3.22pp / +7.07pp |
| F3 k=3-5 | 919 | 40.26% | 43.53% | -11.25pp / +3.71pp / +18.81pp |

The historical median ticket needs roughly +3.2pp more same-side correlation just to break even; roughly 42% of point-positive k=3-5 tickets are negative after a 5bp correlation reduction. F3 is even more fragile to correlation assumptions, consistent with its higher all-in costs and wider CIs.

## Conclusion

**NO EDGE.** The posterior CLB mechanism behaves as a selectivity/drawdown filter: it cuts ticket count substantially versus point selection (historical k=3-5: 6,535 -> 3,864 `clb_posEV`; 3,337 -> 2,563 `clb_top1`) and reduces drawdown, with `clb_top1` nominally positive at +1.38pp and RFQ +0.32pp. But that nominal result does not survive the study's own standards:

1. **No multiplicity-robust significance:** 0/9 BH, min q=0.174; F3 min q=0.960.
2. **No F3 confirmation:** F3 `clb_top1` +0.24pp with CI spanning [-4.82, +4.65]pp and RFQ -2.23pp.
3. **Instability across folds and sports:** F2 RFQ edge negative, NHL materially negative, only NBA/NFL carry the historical nominal positive.
4. **Severe credible-interval undercoverage:** selected-ticket posterior intervals cover 2.3-11.3% of historical date groups and 3.4-13.8% in F3, with 0 overall coverage for every primary selection. The uncertainty model is overconfident and does not justify treating the 5% lower bound as protective.
5. **Correlation sensitivity:** a large share of positive tickets is fragile to small correlation stress; the median ticket needs materially higher correlation to break even.

No deployable fix is established. This is a clean negative result: correlation shrinkage and lower-credible-bound gating reduce exposure but do not convert same-game 3-5 leg stacks into a verified taker edge after exact fees and RFQ costs.

## Artifacts

- Full results JSON: `research/freebuff_runs/gh038_scout_002_posterior_joint_fragility.json`
- Worker: `research/freebuff_runs/gh038_work/gh038_worker.py`
- Agent37 batch: `220597ada9c344e0abb9dcbe10c74dcf` (69.5s worker / 90.5s batch; estimated cost $0.00401096)
- Raw Agent37 outputs: `research/freebuff_runs/gh038_work/out/agent37/000/output/gh038_results.json`, `selected_tickets.parquet`
- Inputs: `research/freebuff_runs/gh038_work/inputs/legs_main.parquet`, `f3_panel.parquet`
- Master findings summary appended: `research/freebuff_runs/MASTER_FINDINGS.md`

## Guardrail compliance

- `translated_main_fair` rows used: **0**.
- SQLite: only `data/odds_hist.db` opened read-only via `mode=ro` for coverage audit; **no other DB opened**; not used for fitting or ROI.
- No bets, no API calls, no live model/production changes, no secrets printed, no `git push`.
- All timestamps normalized to ET dates; Nov 28-29 excluded; exact taker fee and RFQ cuts applied.
- No maker-fill/ROI claim; maker ROI requires `shadow_sim.parquet` and is out of scope.
- New report/JSON paths were untracked before writing; `MASTER_FINDINGS.md` was append-only.
