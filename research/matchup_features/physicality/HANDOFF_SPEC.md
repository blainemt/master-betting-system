# Physicality Matchup Features — Handoff Spec (CoS-050)

**Owner:** Matchup Engineer  
**Generated:** 2026-12-22 21:54 PST  
**For:** Ideas (`FBQ-240`, `FBQ-241`), Strategy Lab, Model Researcher (`dca3a397-cf1d-43a2-8605-f3c0103e656d`), Chief of Staff (CoS-050), Assistant Coach  
**Queue references:** Plugs directly into existing P1 briefs `FBQ-240` (NBA & NCAAB physicality matchups) and `FBQ-241` (NHL & NFL physicality matchups) in `research/freebuff_runs/queue/` — do NOT duplicate queue entries.

---

## 1. Executive Verdict (Honest OOS Readout)

- **All 4 sport feature pipelines built, verified leak-free (0.0 causality mutation diff), and tested OOS across multi-season expanding walk-forward folds + real offered asks + live Kalshi combo asks.**
- **Result vs closing no-vig market baseline (B1):** **0 features PASS** the promotion gate as linear/L2-logistic residuals on top of closing main-line market prices across NBA, NHL, NFL, or NCAAB.
  - **Only 1 PROMISING LEAD:** NBA `nba_phys_oreb_x_opp_weak_dreb` (`n=49,231`, 874 games, `dBrier = -0.000035 [-0.000081, +0.000010]`, `dLL = -0.000072`, **2/2 folds passing**, `p_raw=0.062`, `p_holm=0.434`).
  - **All other static/lagged physicality interactions:** `NO EDGE` against closing no-vig consensus (CIs cross zero; bundles slightly hurt B1 by `+0.000093` to `+0.000427` Brier).
- **Real Offered-Ask Check (`fbq015_legs.parquet`, OOS 2024-25..2025-26):** Betting `p_phys > ask` is **unprofitable** in NBA (`-4.37% [-7.68%, -1.41%]`, `n=4,011`) and NFL (`-27.00% [-39.42%, -13.78%]`, `n=288`), and **statistically indistinguishable from zero** in NHL (`+3.42% [-5.18%, +12.11%]`, `n=995`). Apparent negative `dBrier_vs_ask` (`-0.0008` to `-0.0014`) comes solely from vig removal in B1, not physicality lift.
- **Live Kalshi Combos Real-Ask Benchmark (`data/real_kalshi_combos.jsonl`, finalized legs with real `side_ask`):**
  - **NBA** (`n=3,015`, 206 games): hit `86.17%` vs mean ask `85.22%`, `Brier(ask)=0.110415`, `ROI_all=+1.37% [-0.44%, +3.34%]`. Existing served model (`n=2,466`) trails real Kalshi ask by `dBrier=+0.006527 [+0.004118, +0.009305]`, `dLL=+0.025686`, `ROI(edge>0)=-1.00% [-4.61%, +2.31%]`.
  - **NHL** (`n=1,065`, 154 games): hit `84.23%` vs mean ask `83.94%`, `Brier(ask)=0.123072`, `ROI_all=+0.14% [-2.90%, +3.88%]`. Existing served model (`n=877`) trails real Kalshi ask by `dBrier=+0.001519 [-0.000790, +0.004065]`, `dLL=+0.005321`, `ROI(edge>0)=+1.59% [-3.12%, +6.27%]`.
  - **NFL** (`n=595`, 62 games): hit `78.32%` vs mean ask `79.36%`, `Brier(ask)=0.152236`, `ROI_all=-0.52% [-6.23%, +5.74%]`. Existing served model (`n=367`) trails real Kalshi ask by `dBrier=+0.012387 [+0.005219, +0.021268]`, `dLL=+0.045084`, `ROI(edge>0)=+1.61% [-16.72%, +19.04%]`.
- **Strategic takeaway for `FBQ-240` / `FBQ-241`:** Static season-average physicality is already priced into closing main-line consensus. Real non-commodity edge requires (a) **injury-shock physicality mismatches** (e.g., NBA starting C OUT + weak `ot_blk_rate`, NFL CB1/LT OUT), (b) **non-linear GBDT/ZINB alt-line tail pricing** against thinner Kalshi alt-line asks (including `KXNBABLK`), and (c) **NHL O-zone forecheck hits** (`zoneCode == 'O'`) backfilled multi-season.

---

## 2. Reproducible Artifacts & Load Commands

All scripts live under `research/matchup_features/physicality/`. Feature parquets are gitignored (`research/matchup_features/.gitignore`) and rebuilt deterministically in <15 seconds each:

```bash
# Rebuild all 4 leak-free physicality feature tables (each runs automated causality mutation assertions)
python3 research/matchup_features/physicality/build_nba_physicality.py
python3 research/matchup_features/physicality/build_nhl_physicality.py
python3 research/matchup_features/physicality/build_nfl_physicality.py
python3 research/matchup_features/physicality/build_ncaab_physicality.py

# Re-run full multi-season walk-forward + Real Kalshi Ask Check -> results.json
python3 research/matchup_features/physicality/eval_physicality_wf.py
```

| Sport | Built Table (local path) | Key | Rows | Seasons | Features | Bio / Special Coverage | Leakage Mutation Diff |
|---|---|---|---:|---|---:|---|---:|
| **NBA** | `research/matchup_features/physicality/nba_physicality.parquet` | `(gid, pid)` | 79,105 | 2023-24 .. 2025-26 | 26 | 100.0% all features (ESPN PBP zones + 826 athlete bios) | `0.0` |
| **NHL** | `research/matchup_features/physicality/nhl_physicality.parquet` | `(gid, pid)` | 147,005 | 2023-24 .. 2026-27 | 27 | 84.38% roster bio (784 skaters), 15,372 2026 box rows | `0.0` |
| **NFL** | `research/matchup_features/physicality/nfl_physicality.parquet` | `(game_id, pid)` | 23,588 | 2023 .. 2026 | 28 | 99.66% bio (`players.csv` + ACT rosters), 94.01% FTN light-box | `0.0` |
| **NCAAB** | `research/matchup_features/physicality/ncaab_physicality.parquet` | `game_id` | 27,704 | 2023 .. 2027 | 25 | 100% paint/foul/glass/blocks; 71.17% 2025-26 frontcourt size | `2.27e-13` |

---

## 3. Feature Dictionary (Strictly Prior-Only, `shift(1)`, Bayesian Shrunk)

### NBA (`build_nba_physicality.py` — plugs into `FBQ-240`)
- **Static Bio & Position Size:** `nba_player_ht_z`, `nba_player_wt_z`, `nba_player_bmi_z` (within `G/F/C`), `nba_weight_delta_pos` (`player_wt - opp_pos_wt_prior5`), `nba_team_fc_weight_delta` (`team_fc_wt_prior5 - opp_fc_wt_prior5`). *Note per NBA Specialist: do NOT use `opp_vacated_min` from `player_features.pkl` (it is CLOSE_KNOWN).*
- **Player Prior Physical Style (`shift(1)`, rolling 15g, shrunk):** `nba_p_rim_share_prior` (ESPN PBP rim FGA share, 2PA fallback), `nba_p_ftr_prior` (`FTA/FGA`), `nba_p_fta36_prior`, `nba_p_oreb36_prior`, `nba_p_pf36_prior`, `nba_p_contact_idx_prior`.
- **Opponent Prior Interior Defense (`shift(1)`, rolling 15g/5g):** `nba_opp_fc_wt_prior`, `nba_opp_fc_ht_prior`, `nba_opp_team_wt_prior`, `nba_opp_foul_rate_prior`, `nba_opp_fta_allow_rate_prior`, `nba_opp_dreb_pct_prior`, `nba_opp_blk_rate_prior`, `nba_opp_rim_fg_allow_prior`, `nba_opp_rim_freq_allow_prior`.
- **Mismatch Interactions:**
  - `nba_phys_size_vs_opp_fc`: `(0.6*wt_z + 0.4*ht_z) - opp_fc_wt_z`
  - `nba_phys_rim_x_soft_rim`: `p_rim_share_prior * (opp_rim_fg_allow_z - opp_blk_rate_z)`
  - `nba_phys_foul_draw_x_opp_fouls`: `p_ftr_prior * opp_foul_rate_z`
  - `nba_phys_oreb_x_opp_weak_dreb`: `p_oreb36_prior * (-opp_dreb_pct_z)` *(2/2-fold lead)*
  - `nba_phys_contact_x_soft_interior`: `p_contact_idx_prior * (opp_foul_z + opp_rim_fg_z - opp_fc_wt_z) / 3`
  - `nba_phys_foul_trouble_risk`: `p_pf36_prior * opp_team_ftr_drawn_z`

### NHL (`build_nhl_physicality.py` — plugs into `FBQ-241`, incorporates NHL Specialist CoS-050 specs)
- **Static Bio & Size:** `nhl_player_ht_in`, `nhl_player_wt_lb`, `nhl_player_bmi`, `nhl_player_wt_z` (within F/D), `nhl_is_small_skill_fwd` (`F & wt <= 190`), `nhl_is_power_fwd` (`F & wt >= 212`).
- **Team / D-Corps Size & Checking Priors (`shift(1)`):** `nhl_team_avg_wt_prior`, `nhl_opp_avg_wt_prior`, `nhl_opp_dcorps_wt_prior`, `nhl_opp_dcorps_ht_prior`, `nhl_size_diff_vs_opp_d`, `nhl_opp_hits_z`, `nhl_team_hits_z`, `nhl_opp_block_rate_z`, `nhl_p_hits60_prior`, `nhl_p_pim60_prior`, `nhl_p_blk60_prior` (2026 box-score prior-only, shrunk).
- **Mismatch Interactions (incl. NHL Specialist CoS-050 specs):**
  - `nhl_phys_small_skill_vs_heavy_check`: `(-player_wt_z) * (opp_hits_z + opp_d_wt_z) / 2` *(algebraic negative of `power_fwd_vs_soft_d`)*
  - `nhl_phys_power_fwd_vs_soft_d`: `player_wt_z * (-opp_d_wt_z - opp_hits_z) / 2`
  - `nhl_phys_sog_vs_shot_blockers`: `opp_blk_z * (1 - 0.3*pos_D)`
  - `nhl_phys_pp_x_opp_undisciplined`: `p_pp_share_prior * (opp_hits_z - opp_pens_z)` *(caution: pens_drawn stability = 0.07)*
  - `nhl_phys_heavy_game_index`: `(team_hits_z + opp_hits_z + opp_blk_z) / 3`
  - `nhl_phys_forecheck_x_opp_fatigue`, `nhl_phys_opp_forecheck_x_own_fatigue`: `hits_z * (b2b + 0.5*three_in_four)`
  - `nhl_phys_heavy_forecheck_x_small_d`: `team_hits_z * (-opp_d_wt_z)`
  - `nhl_phys_f_wt_vs_opp_d_wt`: `(player_wt - opp_dcorps_wt_prior) * (1 - pos_D)`

### NFL (`build_nfl_physicality.py` — plugs into `FBQ-241`, incorporates NFL Specialist CoS-050 specs)
- **Static Bio & Player Physical Usage (`shift(1)`):** `nfl_player_ht_in`, `nfl_player_wt_lb`, `nfl_player_bmi`, `nfl_player_ht_z`, `nfl_player_wt_z`, `nfl_p_yac_per_rec_prior`, `nfl_p_ypc_prior`, `nfl_p_carry_vol_prior`.
- **Trench, FTN Box & ACT-Filtered Room Priors (`shift(1)` / lagged week-1 ACT):** `nfl_off_sack_rate_prior`, `nfl_off_rush_ypc_prior`, `nfl_opp_dl_pressure_rate_prior`, `nfl_opp_dl_tfl_rate_prior`, `nfl_opp_def_impact_rate_prior`, `nfl_opp_def_pd_rate_prior`, `nfl_opp_penalty_rate_prior`, `nfl_opp_light_box_rate_prior` (FTN `n_defense_box <= 6`), `nfl_opp_blitz_rate_prior` (FTN `n_pass_rushers >= 5`), `nfl_off_iol_wt_prior`, `nfl_opp_idl_wt_prior`, `nfl_iol_vs_idl_wt_delta`, `nfl_opp_cb_ht_prior`, `nfl_opp_cb_wt_prior`.
- **Mismatch Interactions:**
  - `nfl_phys_trench_pass_mismatch`: `dl_press_z + off_sack_z`
  - `nfl_phys_trench_run_mismatch`: `off_ypc_z - dl_tfl_z`
  - `nfl_phys_rb_power_x_light_box`: `player_wt_z * (light_box_z - dl_tfl_z) / 2`
  - `nfl_phys_wr_size_vs_opp_cb`: `(0.5*ht_z + 0.5*wt_z) - opp_cb_size_z`
  - `nfl_phys_yac_x_opp_soft_tackling`: `(yac_per_rec_prior - 4.8) * (-def_imp_z)`
  - `nfl_phys_wr_vs_grabby_secondary`: `ht_z * (opp_pen_z - def_pd_z)`

### NCAAB (`build_ncaab_physicality.py` — plugs into `FBQ-240`)
- **Prior Team Physicality (`shift(1)`, 12g, shrunk):** `home/away_ftr_prior`, `home/away_fouls_pg_prior`, `home/away_paint_share_prior`, `home/away_paint_allow_prior`, `home/away_oreb_pct_prior`, `home/away_dreb_pct_prior`, `home/away_blk_rate_prior`, plus 2025-27 minutes-weighted frontcourt/team size diffs (`cbb_fc_ht_diff`, `cbb_fc_wt_diff`, `cbb_team_ht_diff`, `cbb_team_wt_diff`).
- **Mismatch Interactions:** `cbb_phys_size_adv`, `cbb_phys_foul_mismatch_net`, `cbb_phys_foul_total_pressure`, `cbb_phys_paint_mismatch_net`, `cbb_phys_glass_mismatch_net`, `cbb_phys_rim_deterrence_diff`, `cbb_phys_composite_edge`.

---

## 4. Multi-Season Walk-Forward & Real-Ask Results Summary

Full JSON in `research/matchup_features/physicality/results.json`.

| Sport | Top / Bundle Feature | OOS n (Games) | Folds | dBrier vs B1 [95% CI] | dLL vs B1 | p_holm | Verdict |
|---|---|---:|---:|---|---:|---:|---|
| NBA | `nba_oreb_x_opp_weak_dreb` | 49,231 (874) | 2/2 | `-0.000035 [-0.000081, +0.000010]` | `-0.000072` | 0.434 | **PROMISING LEAD** |
| NBA | `nba_all_bundle` (8 feats) | 49,231 (874) | 0/2 | `+0.000093 [-0.000024, +0.000220]` | `+0.000192` | 1.000 | NO EDGE |
| NHL | `nhl_small_skill_vs_heavy_check` | 10,275 (284) | 2/3 | `-0.000030 [-0.000167, +0.000158]` | `-0.000072` | 1.000 | NO EDGE |
| NHL | `nhl_all_bundle` (10 feats) | 10,275 (284) | 1/3 | `+0.000427 [-0.000256, +0.001126]` | `+0.000861` | 1.000 | NO EDGE |
| NFL | `nfl_trench_run_mismatch` | 28,371 (388) | 1/2 | `-0.000050 [-0.000213, +0.000131]` | `-0.000096` | 1.000 | NO EDGE |
| NFL | `nfl_all_bundle` (7 feats) | 28,371 (388) | 1/2 | `+0.000138 [-0.000136, +0.000397]` | `+0.000288` | 1.000 | NO EDGE |
| NCAAB Side | `cbb_glass_mismatch` | 11,238 (5,739) | 1/1 | `-0.000092 [-0.000255, +0.000060]` | `-0.000222` | 0.816 | NO EDGE |
| NCAAB Tot | `cbb_foul_total_pressure` | 5,734 (5,734) | 0/1 | `+0.000045 [-0.000103, +0.000202]` | `+0.000091` | 1.000 | NO EDGE |

### Real-Ask Checks (CoS-050)

**A. Multi-Season Offered-Ask Panel (`fbq015_legs.parquet`, OOS 2024-25..2025-26, bundle vs real offered `ask`):**
- **NBA:** `n=98,457` (874g), `ROI_all = -6.59% [-6.70%, -6.48%]`, `ROI(edge>0) = -4.37% [-7.68%, -1.41%]` (`n=4,011`), `ROI(edge>=1%) = -6.36% [-12.59%, +0.85%]` (`n=801`).
- **NHL:** `n=11,000` (188g), `ROI_all = -5.93% [-6.35%, -5.49%]`, `ROI(edge>0) = +3.42% [-5.18%, +12.11%]` (`n=995`), `ROI(edge>=1%) = +3.65% [-9.72%, +14.46%]` (`n=544`).
- **NFL:** `n=23,111` (388g), `ROI_all = -6.43% [-6.59%, -6.24%]`, `ROI(edge>0) = -27.00% [-39.42%, -13.78%]` (`n=288`), `ROI(edge>=1%) = -29.69% [-58.54%, +3.50%]` (`n=61`).

**B. Live Kalshi Combos Real-Ask Benchmark (`data/real_kalshi_combos.jsonl`, finalized legs with real `side_ask`):**
- **NBA:** `n=3,015` (206g), `ROI_all = +1.37% [-0.44%, +3.34%]`, `Brier(ask)=0.110415`. Existing served model (`n=2,466`) `dBrier vs ask = +0.006527 [+0.004118, +0.009305]`, `ROI(edge>0) = -1.00% [-4.61%, +2.31%]`.
- **NHL:** `n=1,065` (154g), `ROI_all = +0.14% [-2.90%, +3.88%]`, `Brier(ask)=0.123072`. Existing served model (`n=877`) `dBrier vs ask = +0.001519 [-0.000790, +0.004065]`, `ROI(edge>0) = +1.59% [-3.12%, +6.27%]`.
- **NFL:** `n=595` (62g), `ROI_all = -0.52% [-6.23%, +5.74%]`, `Brier(ask)=0.152236`. Existing served model (`n=367`) `dBrier vs ask = +0.012387 [+0.005219, +0.021268]`, `ROI(edge>0) = +1.61% [-16.72%, +19.04%]`.

---

## 5. Prioritized Next-Step Test Menu & Data Gaps

1. **For `FBQ-240` (NBA & NCAAB) / Model Researcher:**
   - Test `nba_phys_oreb_x_opp_weak_dreb` and `nba_weight_delta_pos` inside **non-linear GBDT/ZINB player-distribution models** (not linear market residual), specifically on **alt-line tails** (`KXNBAREB`, `KXNBAPTS`, `KXNBABLK`).
   - Build the **NBA Rim-Protector Absence Shock** test (NBA Specialist's highest-signal target): join `nba_opp_blk_rate_prior` + `nba_p_rim_share_prior` with **pregame opponent starting C OUT** from `data/raw/nba_v2/injuries/` and `research/nba_specialist/forward_logger/logs/<date>/injuries.jsonl`. Note `player_features.pkl` stops at `2026-10-20`.
2. **For `FBQ-241` (NHL & NFL) / Strategy Lab:**
   - **NHL:** Backfill 2023–25 NHL PBP from free `api-web.nhle.com/v1/gamecenter/<id>/play-by-play` (do NOT use `api.nhle.com/stats/rest`) to test **opponent O-zone forecheck hits** (`zoneCode == 'O'`, already pulled for 2026-27 in `research/nhl/cos050_cos051_2026-12-22/phys_team_game_2026.pkl`, `r = -0.086` vs team SOG) across multi-season folds. Skip noisy `pens_drawn` / `takeaways` / `giveaways`.
   - **NFL:** Pair our ACT-filtered `nfl_phys_wr_size_vs_opp_cb` and `nfl_iol_vs_idl_wt_delta` with **pregame CB1/LT OUT injury shocks** (`/workspace/nfl_cos050_051/raw/injuries_2025..2026.csv`) and FTN `is_contested_ball` on WR alt-line receiving yards. (Historical 2023 weekly rosters are the only minor gap; 2024–2026 ACT rosters + 99.66% `players.csv` bios are already on disk.)
3. **Data gaps summary:**
   - NBA: 2026-27 `player_features.pkl` stops at `2026-10-20` (live season uses `data/raw/nba_v2/`).
   - NHL: 2023–25 player-level hits/O-zone hits not yet cached on disk (only team-level hits in `fs_nhl_contracts_features` + 2026-27 box/PBP).
   - NFL: 2023 weekly ACT roster CSV absent (2024–2026 present in `/workspace/nfl_cos050_051/raw/`).
   - NCAAB: 2023–2024 roster height/weight parquets absent (2025–2027 present, 71.17% 2025–26 coverage).
