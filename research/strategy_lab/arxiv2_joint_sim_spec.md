# Preregistered Specification: NBA Joint Game Simulator v1 (arXiv 2611.10152)

- **Experiment ID:** `arxiv2_joint_sim` (Strategy Lab v1 — arXiv 2611.10152 Gaussian Copula Joint Box-Score Simulator)
- **Date Preregistered:** 2026-12-30 PT
- **Mode:** Offline paper-money research only. Zero live wiring, zero Kalshi orders/RFQs, zero DB writes.
- **Holdout Guardrail:** **Strictly NO game on or after `2026-12-28` ET.** The Dec 28, 2026 – Feb 25, 2027 holdout is completely untouched.
- **NCAAB Scope Check:** `data/cbb/summaries/` has only 379 summary JSONs and Kalshi `quote_time_log` / `results.jsonl` contain zero NCAAB player-prop markets (`KXNCAAMB*` is ML/Spread/Total only with 0 settled rows in `results.jsonl`). Therefore v1 is **NBA-only**.

## 1. Prior Work & What Is New
- **Exp 47 (Nov 2026):** Post-hoc 1-factor binary leg Gaussian copula (`rho=0.0325`). Reduced miss-count dispersion (1.987 → 1.051) and beat B1-independent, but did NOT beat raw ask-independent.
- **FBQ-402 / SLQ-040 (Dec 2026):** NHL low-total Points-NO/SOG-NO copula; retracted by SLQ-040 due to a `q/cut` sign-inversion bug.
- **FBQ-611 / CoS-085C (Dec 2026):** Same-game co-bust tail audit + ticket-level correlation filter; `NO EDGE` (0/76 BH pass on F1/F2/F3 joint Brier & ticket wipeout).
- **What is new here (arXiv 2611.10152):** A **unified generative NBA box-score simulator** that jointly draws game pace, regulation + OT team scores, quarter splits, blowout-adjusted player minutes, and correlated discrete player box stats (`PTS, REB, AST, 3PM` + `STL, BLK, TOV` coverage) via a **hierarchically-shrunk Gaussian copula** (`player -> position -> sport`). All 7 Kalshi NBA market families (`KXNBAGAME`, `KXNBASPREAD`, `KXNBATOTAL`, `KXNBAPTS`, `KXNBAREB`, `KXNBAAST`, `KXNBA3PT`) plus Team Totals and 1Q/1H period lines are derived from the **same Monte Carlo draws** (`S = 5,000` draws/game), guaranteeing 100% cross-rung monotonicity and enabling cross-family joint pricing (`prop x game_line`, `same_player_cross_stat`, `teammates`, `opponents`).

## 2. Data Sources (Strictly Read-Only)
1. **Historical Multi-Season NBA Box & Team Data (2023-24, 2024-25, 2025-26):**
   - `data/nba_factors/team_games.pkl` (7,390 team-games, 3,695 games: `poss`, `pace`, `pts`, `opp_pts`, `margin`, `margin_q3`, `periods`, `blowout_game`)
   - `data/nba_factors/player_features.pkl` (79,146 player-games: `min`, `pts`, `reb`, `ast`, `tpm`, `stl`, `blk`, `tov`, `starter`, `dnp`, `posg`)
   - `research/freebuff_runs/fs_parlay_legs.parquet` (NBA subset: 779,307 legs across 1,297 games, 2023-24 through 2025-26; `B1_market_close` = `fair`, `price_source` in `{consensus_main, translated_main_fair}`; **probability/calibration/Brier/log-loss ONLY — zero synthetic-ask ROI claims**; Nov 28–29 excluded).
2. **2026-27 Real Kalshi Panel (Dec 3–27, 2026 ET, strictly `<= 2026-12-27`):**
   - `research/creative/work/nba_box.parquet` (filtered strictly `game_date <= '2026-12-27'`, 478 games, 156 in Dec 3–27; ET game dates verified 100% aligned with `data/raw/nba_box/*.json` and `quote_time_log` `game_id`).
   - `research/model_continuous/quote_time_log/log/snap_*.parquet` (strictly `snap <= snap_20261228T0500Z.parquet` and `game_date_et <= '2026-12-27'`, pregame liquid quotes `ask_valid == True`, `0.01 <= mid <= 0.99`, `spread <= 0.05`, latest pregame snapshot per ticker with `minutes_to_tip >= 5`).
   - `research/forward_tracker/results.jsonl` for binary prop settlements (`yes`/`no` only; all `scalar`/`void_scalar` DNP settlements explicitly dropped and counted). Game-line markets (`KXNBAGAME`, `KXNBASPREAD`, `KXNBATOTAL`) settled directly from final box scores in `nba_box.parquet`.

## 3. Generative Simulator Structure (`S = 5,000` Draws / Game)
For each game `g` (deterministic RNG seed from `gid`):
1. **Team Scores & Pace (anchored to pregame closing spread `mu_M` and total `mu_T`):**
   - Draw pace shock `Z_pace ~ N(0, 1)`.
   - Regulation total `T_reg = mu_T + beta_pace * sigma_pace * Z_pace + sigma_T_perp * eps_T`; regulation margin `M_reg = mu_M + sigma_M * eps_M` with empirical correlation `rho_TM` fitted on training seasons.
   - Overtime state: if `|M_reg| < 0.5`, add OT scoring increment `dT_ot ~ N(mu_ot, sigma_ot^2)` and tie-breaking margin `dM_ot` (`!= 0`), setting `OT_s = 1`.
   - Team scores `Y_H = (T_g + M_g) / 2`, `Y_A = (T_g - M_g) / 2`.
   - Quarter splits: allocate `Y_H_reg, Y_A_reg` across Q1–Q4 via fitted quarter-share covariance preserving `sum(Q1..Q4) = Y_reg` (used for 1Q/1H period coverage & coherence).
2. **Blowout-Adjusted Player Minutes:**
   - For active rotation players `i` on team `t` with causal prior minutes `(mu_min_i, sigma_min_i)` and role `r_i in {starter, bench}`:
     - `m_{i,s} = clip(mu_min_i + gamma_blow[r_i] * (|M_g,s| - E|M_g|) + gamma_ot[r_i] * OT_s + sigma_min_i * U_min_{i,s}, 1.0, 48 + 5 * OT_s)`
     - Within-team `U_min` uses negative teammate correlation (`rho_min_tm`, fitted on training seasons) to reflect the 240-minute team budget.
3. **Correlated Discrete Box Stats (arXiv 2611.10152 Hierarchical Gaussian Copula):**
   - Per-draw conditional mean for stat `k in {pts, reb, ast, tpm}`:
     - `lambda_{i,k,s} = mu_{i,k} * (m_{i,s} / mu_min_i)^{alpha_k} * (Y_{t,s} / mu_{Y_t})^{delta_k}`
     - Elasticities `(alpha_k, delta_k)` fitted by OLS on log-ratios in training seasons.
   - Residual Gaussian copula correlation matrix `Sigma_hat_i` (4×4 across `pts, reb, ast, tpm`):
     - Empirical Bayes shrinkage: `Sigma_hat_i = w_i * Sigma_player_i + (1 - w_i) * (0.5 * Sigma_pos[pos_i] + 0.5 * Sigma_sport)`, where `w_i = n_i / (n_i + 30)` (computed strictly on prior games).
     - Weak teammate usage-competition factor `rho_tm[k]` fitted on training seasons.
   - Discrete inversion: `u_{i,k,s} = Phi(Z_{i,k,s})` inverted through a Negative Binomial CDF with mean `lambda_{i,k,s}` and overdispersion `phi_k` (fitted on training seasons; Poisson limit if `phi_k <= 1.01`).
4. **Two Marginal Anchoring Modes:**
   - `SIM_CAUSAL`: `mu_{i,k}` from strictly causal expanding player box averages prior to game date `g`.
   - `SIM_MARKET_ANCHORED`: `mu_{i,k}` solved by 1D bisection per player-stat so the simulated probability at the single pregame main line (closest to 0.50 market fair/mid) matches market fair/mid; evaluated **strictly on non-anchor alt rungs** and **same-game pairs** to isolate the value of the joint structure without any handicap claim.

## 4. Walk-Forward Schedule
- **Fold F1 (2024-25 OOS):** Fit structural parameters on `2023-24` only; evaluate on `2024-25`.
- **Fold F2 (2025-26 OOS):** Fit structural parameters on `2023-24 + 2024-25`; evaluate on `2025-26`.
- **Fold F3 (Dec 3–27, 2026 Real Kalshi OOS):** Fit structural parameters on `2023-24 + 2024-25 + 2025-26`; player priors strictly expanding prior to each 2026-27 game date `<= 2026-12-27`.

## 5. Formal Preregistered Hypothesis Cells (`N_cells = 36`)
All cells test one-sided improvement (`delta = metric_sim - metric_baseline < 0`) with **both** ET-date-clustered and game-clustered 95% bootstrap CIs (`B = 2,000`), plus **BH** and **Holm** adjusted q-values across all `N_cells = 36`.

### Family A: Historical OOS (F1 & F2) vs `B1_market_close` & Independence (12 cells)
1–4. `F1_causal_all_brier`, `F1_causal_all_ll`, `F2_causal_all_brier`, `F2_causal_all_ll`: `SIM_CAUSAL` vs `B1_market_close` on all NBA legs.
5–8. `F1_anchored_alt_brier`, `F1_anchored_alt_ll`, `F2_anchored_alt_brier`, `F2_anchored_alt_ll`: `SIM_MARKET_ANCHORED` vs `B1_market_close` on non-anchor alt rungs.
9–12. `F1_pair_joint_brier`, `F1_pair_joint_ll`, `F2_pair_joint_brier`, `F2_pair_joint_ll`: `SIM_MARKET_ANCHORED` same-game pair joint probability vs Independence product of `B1_market_close` marginals (sampled up to 200 pairs/game deterministically across same-player cross-stat, teammate, and opponent pairs).

### Family B: Dec 3–27, 2026 Real Kalshi (F3) Marginal Calibration vs Kalshi Mid (12 cells)
13–18. Game lines derived from unified sim (anchored to pregame Kalshi main spread & total):
  - `F3_game_ml_brier`, `F3_game_ml_ll` (`KXNBAGAME`)
  - `F3_game_spread_brier`, `F3_game_spread_ll` (`KXNBASPREAD` all liquid rungs)
  - `F3_game_total_brier`, `F3_game_total_ll` (`KXNBATOTAL` all liquid rungs)
19–24. Player props (`KXNBAPTS, KXNBAREB, KXNBAAST, KXNBA3PT`):
  - `F3_prop_causal_all_brier`, `F3_prop_causal_all_ll`: `SIM_CAUSAL` vs Kalshi mid (all liquid settled props)
  - `F3_prop_anchored_alt_brier`, `F3_prop_anchored_alt_ll`: `SIM_MARKET_ANCHORED` vs Kalshi mid (non-anchor alt rungs only)
  - `F3_prop_anchored_85_95_brier`, `F3_prop_anchored_85_95_ll`: `SIM_MARKET_ANCHORED` vs Kalshi mid on `0.85 <= ask <= 0.95` ladder band (non-anchor rungs)

### Family C: Dec 3–27, 2026 Real Kalshi (F3) Same-Game Pair Joint-Hit Calibration vs Independence (12 cells)
Paired Brier and Log-loss deltas of `SIM_MARKET_ANCHORED` joint hit probability `P_sim(A & B)` vs Independence `mid(A) * mid(B)` (using each leg's Kalshi mid as marginal reference; 1 representative liquid rung per player-stat/game-line per side to avoid alt-rung duplication):
25–26. `F3_pair_same_player_cross_stat_brier`, `F3_pair_same_player_cross_stat_ll`
27–28. `F3_pair_same_player_pts_3pm_brier`, `F3_pair_same_player_pts_3pm_ll`
29–30. `F3_pair_teammates_brier`, `F3_pair_teammates_ll`
31–32. `F3_pair_opponents_brier`, `F3_pair_opponents_ll`
33–34. `F3_pair_prop_x_gameline_brier`, `F3_pair_prop_x_gameline_ll`
35–36. `F3_pair_85_95_band_brier`, `F3_pair_85_95_band_ll`

## 6. Success / Verdict Criteria
- **Coverage Gate:** `n_days >= 14` on F3 (if `< 14`, flag `TOO SHORT`).
- **`SHADOW_LEAD`:** At least 1 F3 marginal cell beats Kalshi mid at BH `q <= 0.05` (both date- and game-clustered 95% CI strictly `< 0`) OR at least 2 F3 joint-pair taxonomies beat independence at BH `q <= 0.05` (both CIs `< 0`) AND replicated directionally in F1/F2 historical OOS.
- **`TOOL_ONLY`:** Coherent multi-market coverage expansion and/or localized joint-calibration lift (e.g., `same_player_pts_3pm` or `same_player_cross_stat`) without beating Kalshi mid on standalone marginal Brier/log-loss.
- **`NO_EDGE`:** Neither marginal pricing nor same-game pair joint calibration beats baselines after BH correction.
