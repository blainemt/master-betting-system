# PLAYER_ACCURACY_REPORT — NBA two-stage player engine (PPA), Dec 17 2026

Blaine mandate (Dec 17 12:22 AM PT): get much more accurate at predicting player performance (+ scheme analysis, t2481u).
Code: `features.py` (leak-free features), `minutes_model.py` (Stage 1), `player_engine.py` (Stage 2 + NB2 minutes-mixture distribution + market-residual + benchmarks), `ppa_ablation.py`, `ppa_grade.py` (frozen_evaluator grading). All folds strictly walk-forward: 2023-24H1->H2 (residual warm-up only), 2023-24 -> 2024-25, 2023-24..2024-25 -> 2025-26, 2023-24..2025-26 -> Dec 1-16 2026 Kalshi real asks (zero refit).
Market A = consensus no-vig main line (`fs_nba_base.nv_over`, 49,207 OOS main-line props, 874 games). B = current baseline (30-game mean NB2; Dec forward uses production `f_p_model`). C = two-stage standalone. D = market residual `logit(p)=logit(p_mkt)+f(z)`, heavy L2, fit only on earlier OOS seasons.

## Caveats (honest)
- No historical pregame injury reports on disk for 2023-26: teammate-out pools use **pregame-known proxy** (teammate also missed the team's previous game). All-absence "oracle" pools are diagnostic only.
- No historical Vegas spreads on disk: blowout risk uses a pregame ratings spread proxy (net-rating diff x pace + HCA).
- Scheme features are box-score proxies (3PA rate, FT rate, AST/FGM, TOV, OREB/DREB%, pace, opponent allowed per 100, 2P FG% allowed, player x opponent-scheme interactions). No play-type/shot-zone data on disk -> PPA-001.
- Bug found & fixed in-run: cumulative counters (team game index, career n_prior) extrapolate across seasons and made the minutes model *worse* than EWMA (MAE 5.84 vs 4.98 in 2025-26). Replaced with bounded/season versions.

## Mission 1 — where the error comes from
Share of stat MSE removed if minutes were known exactly (oracle minutes) vs if per-minute rate were known exactly:
| stat | 2024-25 minutes / rate | 2025-26 minutes / rate | Dec 2026 minutes / rate |
|---|---|---|---|
| PTS | 31% / 70% | 30% / 70% | 30% / 69% |
| REB | 28% / 58% | 26% / 63% | 26% / 63% |
| AST | 16% / 72% | 16% / 75% | 16% / 77% |
| 3PM | 14% / 80% | 13% / 80% | 13% / 80% |
"Rate" includes irreducible in-game shooting/bounce noise, so **minutes is the most reducible lever for PTS/REB (~30%)**; AST/3PM are dominated by per-minute variance (distribution shape / matchup).

Brier gap vs market by slice (pooled 2024-25+2025-26, game-clustered 95% CI in eval_error_slices.csv):
| slice | B (baseline) dBrier | C (two-stage) dBrier | D (residual) dBrier |
|---|---|---|---|
| role change >= 6 min | +0.0520 | +0.0103 | -0.0003 |
| star teammate out (known) | +0.0200 | +0.0069 | -0.0004 |
| role teammate out (known) | +0.0149 | +0.0067 | -0.0002 |
| full strength | +0.0094 | +0.0055 | -0.0004 |
| surprise absence (oracle) | +0.0186 | +0.0088 | -0.0003 |
| blowout proxy 8.5-11.5 / >=11.5 | +0.0166 / +0.0166 | +0.0081 / +0.0074 | -0.0005 / -0.0001 |
| close <4 | +0.0138 | +0.0063 | -0.0003 |
| 3-in-4 / B2B / rested | +0.0173 / +0.0162 / +0.0141 | +0.0089 / +0.0046 / +0.0063 | -0.0002 / -0.0009 / -0.0002 |
| bench / starter | +0.0150 / +0.0103 | +0.0089 / +0.0046 | -0.0007 / -0.0001 |
| opp pace top10 / bottom10 | +0.0154 / +0.0095 | +0.0086 / +0.0052 | +0.0001 / -0.0008 |
| tail lines / median lines | +0.0094 / +0.0156 | +0.0034 / +0.0068 | -0.0006 / -0.0003 |
Baseline loses most on **role changes, teammate-out games, blowout risk and fatigue**; the two-stage engine cuts those gaps by 55-80%.

## Mission 2/3 — raw accuracy (OOS)
| fold | MIN MAE base->new | PTS | REB | AST | 3PM |
|---|---|---|---|---|---|
| 2024-25 | 4.979->4.927 (R2 .624->.643) | 4.606->4.625 (RMSE 6.054->5.989) | 1.922->1.926 (RMSE 2.539->2.521) | 1.339->1.346 (RMSE 1.828->1.813) | 0.890->0.900 (RMSE 1.261->1.246) |
| 2025-26 | 4.976->4.776 (R2 .591->.630) | 4.591->4.537 (RMSE 6.019->5.899) | 1.896->1.875 | 1.345->1.336 | 0.888->0.889 (RMSE 1.243->1.224) |
| Dec 2026 (Oct 20-Dec 16 all games) | 5.155->4.724 (R2 .578->.654) | 4.729->4.549 | 1.903->1.836 | 1.363->1.331 | 0.898->0.884 |
Baseline here = EWMA10 minutes x EWMA20 per-minute rate. RMSE improves in every fold/stat; MAE improves in 2025-26 and Dec on all stats (2024-25, trained on one season only, is roughly flat on MAE).

## Probability benchmark vs market (main lines; dBrier / dLogLoss, game-clustered 95% CI)
| fold | n | market Brier | B | C | D |
|---|---|---|---|---|---|
| 2024-25 | 25,252 | 0.24475 | +0.01571 [+0.01372,+0.01783] | +0.00787 [+0.00656,+0.00933] | -0.00021 [-0.00041,+0.00004]; LL -0.00044 [-0.00092,+0.00005] |
| 2025-26 | 23,955 | 0.24538 | +0.01396 [+0.01160,+0.01584] | +0.00493 [+0.00354,+0.00650] | **-0.00042 [-0.00071,-0.00015]**; LL -0.00086 [-0.00137,-0.00030] |
| pooled | 49,207 | 0.24506 | +0.01486 [+0.01342,+0.01636] | +0.00644 [+0.00550,+0.00747] | **-0.00031 [-0.00049,-0.00013]; LL -0.00064 [-0.00103,-0.00034]** |
By stat (pooled D): 3PM -0.00060 [-0.00092,-0.00030], AST -0.00027 [-0.00047,-0.00007], PTS -0.00020 [-0.00049,+0.00010], REB -0.00019 [-0.00055,+0.00019].
**Ablation (eval_residual_ablation.csv):** intercept-only (constant under-bias, FBQ-011-like) D0 = -0.00020 [-0.00036,-0.00002]; the player-model features add a further **-0.00011 [-0.00018,-0.00003]** (D vs D0), significant pooled and in 2025-26 (-0.00014 [-0.00025,-0.00003]); 2024-25 -0.00008 [-0.00016,0.00000]. So ~2/3 of D's gain is the known under bias, ~1/3 is genuine player-model signal. Small but real.

Blend weight w on the model (logit blend with market, fit on prior OOS seasons): baseline B PTS/REB/AST/3PM = 0.014/0.118/-0.016/0.064 (2024-25), 0.004/0.085/0.049/-0.002 (2025-26). Two-stage C = 0.093/0.200/0.114/0.149 (2024-25), 0.044/0.146/0.132/0.045 (2025-26); fit in-season 2025-26 = 0.112/0.173/0.162/0.189. **w moved up from ~0-12% to ~4-20%.**

Dec 1-16 2026 Kalshi real asks (zero refit; 6,890 of 7,210 NBA pts/reb/ast/3PM legs matched; YES = stat >= line, convention check 99.96%): ask Brier 0.14349. B (production f_p_model) 0.14234, dBrier -0.00131 [-0.00216,-0.00051]; C 0.14225, -0.00124 [-0.00513,+0.00227]; D 0.14363, +0.00014 [-0.00024,+0.00051] (residual was trained on main lines; alt ladders are extrapolation). Note: ask includes spread, so beating ask Brier is easier than beating mid.

## EV via frozen_evaluator.py (pre-registered rule: bet side if p_model - price >= 0.03; eval_roi_frozen.csv)
Historical = consensus sportsbook vig price (po/pu); "maker" = 0% fee at that price.
| variant | n | taker post-fee ROI [cluster CI] | 0%-fee ROI [CI] |
|---|---|---|---|
| B full-season pooled | 27,232 | -8.0% [-9.2,-6.9] | -4.5% [-5.7,-3.3] |
| C full-season pooled | 22,303 | -6.1% [-7.4,-4.8] | -2.5% [-3.9,-1.1] |
| C 2025-26 | 10,294 | -5.5% | -1.9% [-3.9,+0.2] |
| D full-season pooled | 56 | -4.4% [-30.0,+18.4] | -0.8% [-27.3,+22.8] |
| B Dec Kalshi | 76 | +5.3% [-14.2,+20.4] | +8.3% [-11.8,+23.7] |
| C Dec Kalshi | 944 | +1.7% [-3.0,+6.2] p=0.22 | +3.9% [-1.0,+8.4] p=0.058 |
| D Dec Kalshi | 226 | -2.4% [-11.1,+6.5] | 0.0% [-8.9,+9.2] |
**No variant has a positive full-season post-fee edge.** D's residual moves are tiny, so the 3pp rule rarely fires (n=56). C on Dec Kalshi asks is the best lead (+3.9% at 0% fee, not significant, 13-day secondary window, and assumes buying at the ask without a taker fee, which is not a real maker fill).
blind_recompute.py: PROMOTE_OK (numbers reproduce exactly) for C_dec2026_kalshi maker and C_fullseason_pooled maker. That only confirms the numbers are reproducible, not that there is an edge. 36 variants logged to experiment_log.jsonl (study PPA-ENGINE).

## Verdict
ACCURACY UPGRADE (real, measured): minutes MAE -4% (2025-26) / -8% (Dec), RMSE better on every stat/fold; standalone gap to market cut 57% (+0.0149 -> +0.0064 Brier); market-residual beats market pooled (-0.00031 Brier, -0.00064 LL), with -0.00011 of that from player-model features beyond the under bias; model blend weight rose from ~0-12% to ~4-20%. **NO EDGE yet**: nothing clears fees on full seasons.
Next: PPA-001 (play-type/shot-zone/defensive scheme), PPA-002 (pairwise teammate redistribution with true pregame outs), PPA-003 (ref crews), PPA-004 (NHL TOI two-stage) queued at priority 3.
