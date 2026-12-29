# CoS-065 Track 2A Handoff — Tail-Bust / Ceiling-Hazard & Floor-Hazard Features (For Model Researcher Track 2B)

- **Generated:** 2026-12-23 18:12 PST (0 live wiring; strictly offline research parquets)
- **Directory:** `research/matchup_features/cos065_tail_hazard/` (parquets gitignored via `research/matchup_features/.gitignore`)
- **Zero-Leakage Guarantee:** Every single feature is strictly causal (`.shift(1)`, `game_date < target_date` / `week < target_week`) and verified with an end-to-end causality mutation test perturbing all outcomes on the final date/week to `999.0` -> **`mutation_test_max_diff == 0.0`** across all 3 sports.
- **CoS-064 Guardrails Verified:**
  1. **Zero synthetic-ask ROI claims:** Real-ask ROI is evaluated exclusively on genuine offered/finalized Kalshi asks (`fbq015_legs.parquet` + `data/real_kalshi_combos.jsonl`) with exact Kalshi ceil fee `ceil(0.07 * P * (1-P) * 100) / 100`, strictly separated from probability/Brier calibration.
  2. **ET `slate_date` joins:** All 3 parquets carry `slate_date` in `America/New_York` (`YYYY-MM-DD`, verified 100.0% match against `fs_nba_base.parquet` `date_et`).
  3. **Zero maker/fill-rate claims:** Taker/real-ask evaluation only.

---

## 1. Parquet Inventory & Causality Proofs

| Sport | File | Shape (rows x cols) | `th_*` Feature Cols | Join Key | ET Date Range | Max Null Rate | Causality Mutation Proof |
|---|---|---:|---:|---|---|---:|---|
| **NBA** | `nba_tail_hazard.parquet` | `79,105 x 137` | `130` (`th_nba_*`) | `(gid, pid)` + `slate_date` | `2023-10-24 .. 2026-04-12` | `0.000000` | `2026-04-12` (15 games, 310 rows) -> **`0.0`** |
| **NHL** | `nhl_tail_hazard.parquet` | `147,005 x 99` | `92` (`th_nhl_*`) | `(gid, pid)` + `slate_date` | `2023-10-10 .. 2026-10-20` | `0.000000` | `2026-10-20` (8 games, 288 rows) -> **`0.0`** |
| **NFL** | `nfl_tail_hazard.parquet` | `8,134 x 133` | `125` (`th_nfl_*`) | `(gid, pid)` + `slate_date` | `2023-09-07 .. 2026-01-04` | `0.000000` | `2025 wk 18` (12 games, 129 rows) -> **`0.0`** |

All 3 parquets join 1-to-many cleanly onto `fs_nba_base.parquet` (`73,943/73,943 = 100.0%`), `fs_nhl_contracts_features.parquet` (`14,298/14,298 = 100.0%`), and `fs_nfl_contracts_features.parquet` (`41,038/41,038 = 100.0%`).

---

## 2. Feature Architecture by Sport (All 3 CoS-065 Pillars + Track 1A/1B Specialist Specs)

### A. NBA (`nba_tail_hazard.parquet`, `130 th_nba_*` cols, incorporates NBA Specialist `3a394186c`)
- **Pillar 1 — Empirical Right- & Left-Tail Distribution Stats (5 stats: `pts, reb, ast, tpm, pra`, 18 cols/stat = 90 cols):**
  - `th_nba_{st}_{mean20, std20, max10, p90_20, p95_exp, skew20, fano20, spike15_20, spike20_20, last_spike, min10, p10_20, p05_exp, dud50_20, zero_rate20, cv20, downside_sd20, per36_prior}`
  - Plus minutes/foul-out tails: `th_nba_min_mean20`, `th_nba_foul_out_rate20` (`pf>=5`), `th_nba_low_min_tail_rate20` (`min <= 0.65 * mean20`), `th_nba_low_sample_flag` (`n_prior_p < 10`).
- **Pillar 2 — Teammate-Out Elasticity & Role-Flip Volatility (15 cols):**
  - Deduplicated prior-game missing rotation minutes/usage/ast/reb proxy (strictly `.shift(1)`): `th_nba_vac_{min,usg,ast,reb}_prevg`
  - Shrunk player historical elasticity on high-vacated prior team games (`vac_min >= 30`): `th_nba_vac_elast_{min,usg,ast,pts}`
  - Role-flip volatility: `th_nba_prior_start_rate`, `th_nba_starter_flip_rate10`, `th_nba_starter_promo_prevg` (for 2023-26 historical; live Dec 16+ forward logs pair `prior_start_rate < 0.50` with pre-tip confirmed `is_starter`), `th_nba_min_surge_l5`, `th_nba_min_range10`, `th_nba_min_p90_m_p10`, `th_nba_role_promo_spike_risk`.
- **Pillar 3 — Pregame Game-Script Tail Proxies & Interactions (21 cols):**
  - `th_nba_team_spread`, `th_nba_abs_spread`, `th_nba_pregame_total`, `th_nba_blowout_prob_proxy` (`sigma=14.2`), `th_nba_blowout_min_sens`, `th_nba_bench_garbage_spike_rate`, `th_nba_tight_spread_flag` (`|spread|<=3.5`), `th_nba_ot_risk_proxy`, `th_nba_close_min_share`, `th_nba_team_pace_prior15`, `th_nba_opp_pace_prior15`, `th_nba_pace_env`, plus 9 `th_nba_ix_*` interactions.

### B. NHL (`nhl_tail_hazard.parquet`, `92 th_nhl_*` cols, incorporates NHL Specialist `a74e4360f` F1–F9 + NegBin `r, p`)
- **Pillar 1 — Empirical Tail Stats (3 stats: `pts, sog, pp_pts`, 20 cols/stat = 60 cols):**
  - `th_nhl_{st}_{mean10, mean20, std20, max10, p90_20, p95_exp, skew20, fano20, nb_r, nb_p, spike15_20, spike20_20, last_spike, min10, p10_20, p05_exp, dud50_20, zero_rate20, cv20, downside_sd20}`
- **Pillar 2 & NHL Specialist F2–F9 (20 cols):**
  - **F2:** `th_nhl_pp_toi_prior5`, `th_nhl_pp_toi_last1`
  - **F3:** `th_nhl_pts_prior10`
  - **F4:** `th_nhl_sec_assist_share_prior10` (2026 PBP `assist2PlayerId` share, fallback to `nhl_games.pkl` `a/pts`)
  - **F5 & F6:** `th_nhl_opp_backup_confirmed`, `th_nhl_team_backup_confirmed`, `th_nhl_dog_backup_for_fav_plus15` (confirmed starter goalie flags from `team_goalie_flags.pkl`)
  - **F7:** `th_nhl_trail_pull_exposure` (prior-10 team trailing-entering-P3 rate x player TOI share)
  - **F8:** `th_nhl_ot_skill_exposure` (prior share of team 3v3 OT goals/assists from PBP)
  - **F9:** `th_nhl_pp1_promotion_flag` (strictly causal prior-game PP TOI >= 2.5 while prior-5 before that < 2.0; pair with `research/nhl/near_tip/` live)
  - Plus TOI/role volatility & teammate-out elasticity: `th_nhl_toi_mean20`, `th_nhl_low_toi_tail_rate20`, `th_nhl_pp1_flip_rate10`, `th_nhl_toi_range10`, `th_nhl_toi_p90_m_p10`, `th_nhl_role_promo_spike_risk`, `th_nhl_vac_toi_prevg`, `th_nhl_vac_pp_prevg`, `th_nhl_vac_elast_{toi,pts,sog}`.
- **Pillar 3 — Pregame ML/Total/OT Proxies & Interactions (11 cols):**
  - `th_nhl_close_p_ml`, `th_nhl_pregame_total`, `th_nhl_fav_mag`, `th_nhl_tight_ml_flag` (`0.45..0.55`), `th_nhl_ot_risk_proxy`, plus 6 `th_nhl_ix_*` interactions. (F1 `pts_no_line` / `line == 0.5` is applied at contract join.)

### C. NFL (`nfl_tail_hazard.parquet`, `125 th_nfl_*` cols, incorporates NFL Specialist `8b1bcd5d6`)
- **Pillar 1 — Empirical Tail Stats (5 stats: `pass_yds, rush_yds, rec_yds, rec, td`, 17 cols/stat = 85 cols):**
  - `th_nfl_{st}_{mean12, std12, max10, p90_12, p95_exp, skew12, fano12, spike15_12, spike20_12, last_spike, min10, p10_12, p05_exp, dud50_12, zero_rate12, cv12, downside_sd12}`
- **Pillar 2 & NFL Specialist Priority Lagged Features (22 cols):**
  - `th_nfl_rb_snap_share_prior3`, `th_nfl_l3_snap_min`, `th_nfl_snap_mean10`, `th_nfl_low_snap_tail_rate10`, `th_nfl_role_flip_rate10`, `th_nfl_snap_range10`, `th_nfl_snap_p90_m_p10`, `th_nfl_role_promo_spike_risk`
  - `th_nfl_lagged_adot`, `th_nfl_lagged_deep_tgt_rate` (`air_yards>=15`), `th_nfl_lagged_targets_pg`, `th_nfl_lagged_carries_pg`, `th_nfl_lagged_max_play_yds`, `th_nfl_lagged_rec25_rate`
  - Strictly causal CoS-058 prior-week teammate-out & depth-chart flags: `th_nfl_vac_{tgt,car}_prevg`, `th_nfl_{wr1,rb1}_out_prevg`, `th_nfl_dc_is_rb2`, `th_nfl_dc_promo_to_1`, `th_nfl_vac_elast_{rec_yds,rush_yds}`.
- **Pillar 3 — Pregame Spread/Blowout/OT/Pace & Interactions (18 cols):**
  - `th_nfl_team_spread`, `th_nfl_abs_spread`, `th_nfl_fav_ge10_flag` (blowout benching risk), `th_nfl_pregame_total`, `th_nfl_blowout_prob_proxy` (`sigma=13.5`), `th_nfl_tight_spread_flag` (`|spread|<=3.0`), `th_nfl_ot_risk_proxy`, `th_nfl_team_pace_prior6`, `th_nfl_opp_pace_prior6`, `th_nfl_pace_env`, plus 8 `th_nfl_ix_*` interactions.

---

## 3. Contract-Level Discrete Boundary Mass & Tail Formulas (For Track 2B)

Per Results & Grading Track 1A (`1b70152f4`, **49.4% of NO threshold busts landed exactly on `N`**), compute these exact contract-level features when joining any parquet onto a contract `(gid, pid, market, line)` with threshold `N = ceil(line)` (implemented in `eval_cos065_tail_hazard.py`):

1. **Exact Discrete NegBin Boundary Mass `P_NB(X = N)` & Right-Tail `P_NB(X >= N)`:**
   - `mu = max(th_<sp>_<st>_mean, 0.01)`, `fano = max(th_<sp>_<st>_fano, 1.001)`
   - `r = clip(mu / (fano - 1), 0.05, 500)`, `p = clip(1 / fano, 1e-4, 0.9999)`
   - `th_c_nb_pmf_at_N = exp(gammaln(N + r) - gammaln(r) - gammaln(N + 1) + r*log(p) + N*log(1 - p))`
   - `th_c_nb_tail_ge_N = 1 - sum_{j=0}^{N-1} pmf(j)`
2. **Empirical Prior Exact-`N` & Breach Rates (strictly `date < slate_date`):**
   - `th_c_emp_exact_N_L30 = mean_{L30}(stat == N)`
   - `th_c_emp_ge_L15 = mean_{L15}(stat >= N)`, `th_c_emp_ge_L30 = mean_{L30}(stat >= N)`
3. **Quantile & Cushion Margins:**
   - `th_c_z_to_p90 = (line - p90) / max(std, 0.5)`, `th_c_z_to_p10 = (p10 - line) / max(std, 0.5)`
   - `th_c_cushion_no = (line - mean) / max(mean, 0.1)` (NFL Specialist)
   - `th_c_line_eq_05 = 1[line == 0.5]` (NHL Specialist F1)

---

## 4. Top OOS Bust-Driver Features Ready for Track 2B

- **NBA YES floor-bust:** `th_c_line_eq_05`, `th_c_nb_pmf_at_N`, `th_nba_pra_mean20`, `th_nba_pra_p95_exp`, `th_nba_reb_p05_exp`, `th_c_cushion_no`
- **NBA NO ceiling-bust:** `th_c_line_eq_05`, `th_c_nb_pmf_at_N`, `th_nba_pra_mean20`, `th_nba_reb_mean20`, `th_c_cushion_no`, `th_c_nb_tail_ge_N`
- **NHL YES floor-bust:** `th_c_line_eq_05`, `th_c_nb_pmf_at_N`, `th_c_nb_tail_ge_N`, `th_c_z_to_p10`, `th_c_cushion_no`, `th_c_emp_exact_N_L30`
- **NHL NO ceiling-bust:** `th_c_line_eq_05`, `th_c_nb_pmf_at_N`, `th_nhl_pp_toi_prior5`, `th_c_emp_exact_N_L30`, `th_nhl_pts_fano20`, `th_nhl_sog_skew20`
- **NFL YES floor-bust:** `th_nfl_lagged_targets_pg`, `th_nfl_rec_mean12`, `th_nfl_rec_yds_p90_12`, `th_nfl_rec_std12`, `th_c_z_to_p90`, `th_nfl_ix_ot_x_rec_yds_p90`
- **NFL NO ceiling-bust:** `th_c_nb_pmf_at_N`, `th_nfl_rec_p95_exp`, `th_nfl_lagged_max_play_yds`, `th_c_z_to_p10`, `th_c_z_to_p90`, `th_nfl_rec_mean12`
