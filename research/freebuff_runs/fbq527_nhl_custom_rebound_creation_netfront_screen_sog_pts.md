# FBQ-527 — NHL Custom Stat: High-Danger Rebound-Creation, Net-Front Screen & PP1 Shot-Assist Index -> 35-65c SOG/PTS YES Hidden Locks

- Study: **FBQ-527**; generated: 2026-12-25 04:01:49.898345-05:00; seed: 5272026; bootstrap B: 2000.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 1. Data & coverage

- `fs_nhl_base.parquet` is absent in this workspace and raw `data/raw/nhl_pbp` is archived/offloaded. Canonical panel used: `fs_nhl_dataset.parquet` (161,297 rows; derived per-player PBP Corsi/Fenwick/on-ice Corsi and PP/TOI usage) + `fs_nhl_contracts_features.parquet` + `data/raw/nhl_box/*.json` (482 files).
- `data/odds_hist.db` opened strictly read-only (`?mode=ro`) for auditing only: `{"path": "data/odds_hist.db", "opened_mode": "ro", "writes": 0, "available": true, "nhl_prop_rows": 64828, "nhl_books": 12, "nhl_min_commence_utc": "2023-10-10T21:38:00Z", "nhl_max_commence_utc": "2026-10-21T01:10:00Z", "nhl_markets": {"player_shots_on_goal": 41796, "player_points": 23032}}`.
- Historical F1/F2 real-vig consensus YES contracts (2023-24..2025-26): **9,444** rows after filters; bands: {'35_65': 7971, 'other': 1473}; by season/stat/band: `{"2023-24|points": {"n": 2184, "35_65": 1404, "other": 780}, "2023-24|sog": {"n": 1644, "35_65": 1520, "other": 124}, "2024-25|points": {"n": 1416, "35_65": 1239, "other": 177}, "2024-25|sog": {"n": 1329, "35_65": 1257, "other": 72}, "2025-26|points": {"n": 1470, "35_65": 1262, "other": 208}, "2025-26|sog": {"n": 1401, "35_65": 1289, "other": 112}}`.
- Historical filters: Nov 28-29 excluded=100, books<2 excluded=600, ask/vig/fair excluded=5; `translated_main_fair` rows used = **0**; ask is real-vig book decimal odds (1/over_decimal), fair is de-vigged `market_p`.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): global joined Dec rows=1,303,903, ticker-sides=60,459, ET dates=19 (2026-12-03..2026-12-23); results Dec rows=30,434, Dec tickers=30,434, Dec ET dates=22. **Global F3 coverage gate (15+ dates, 23k+ ticker-sides) = True**.
- **KXNHLSOG has zero quote/results in the Dec-2026 F3 store** (series audit `{"KXNHLPTS": {"rows": 65236, "tickers": 2123}}`); F3 SOG is structurally unavailable and F3 is **KXNHLPTS-only**.
- F3 KXNHLPTS YES legs: paired tickers=2120, box-matched=2060, DNP/unmatched excluded=60, box-vs-result agreement=0.9995, legs after ask/spread=2,060 over **14 ET dates**; bands={'other': 1921, '35_65': 139}. KXNHLPTS has **14 ET dates (<15)**; per-cell EDGE gate requires >=15 dates.
- F3 DNP/unmatched excluded: 60; spread<=0.05 both sides; exact ceil taker fee applied to ROI. `fbq404_work/shadow_sim.parquet` used for maker sim (raw `shadow_quotes.db` offloaded).

## 2. Pre-tip causal custom features (t2735u creative candidates)

- Rolling prior-game outcomes (strictly shifted before window, zero same-game leakage): Corsi/Fenwick volume `icf60_5/10/20`, `iff60_5/10/20`, `oncf60_10`, `onca60_10`, shot rate `sog60_5/10/20`; PP/TOI priors `pp_share_prior`, `pp_toi_prior`, `pp_unit_prior`, `pp_unit_seconds_prior`, `toi_prior`.
- **High-danger shot-attempt share proxy**: `hd_sa_share_W = cf_share_W * iff_share_W` (on-ice Corsi-for share x unblocked-attempt share, W=5/10/20), `hd_share_mom_5_20`, `hd_quality_proxy_10 = iff_share_10 * iff60_10`.
- **Net-front screen / traffic index**: `netfront_screen_index_W = blocked_att60_W = 60*(icf-iff)/toi_W` (blocked shot attempts per 60 = net-front traffic/screen proxy), `netfront_screen_mom_5_20`.
- **Rebound-generation rate**: `reb_gen_rate_W = iff60_W * (1 - sh_recent_W)` (unblocked attempt volume x non-goal/rebound likelihood; W=5/10/20), `rebound_momentum_5_20`, `miss_goal_proxy_10 = iff60_10 - goals60_10`, `shot_volume_x_reb`, `screen_x_reb`, `reb_x_cold`.
- **PP1 shot-assist efficiency**: `pp1_assist_rate_10 = pp_share_prior * assist_rate60_prior`, `pp1_assist_rate_3`, `pp1_shot_assist_index_10 = pp_share_prior*(assist_rate60_prior + 0.5*sog_rate60_prior)`, `pp1_x_sog`, `pp1_x_reb`, `pp1_x_hd`, `pp1_x_netfront`, `toi_x_hd`, `miss_goal_x_pp`.
- **Opponent goalie/team rebound-allowance rate**: `opp_ca10` (box 2026-27 CA proxy scaled from league CA/SOG ratio), `opp_sog_a10`, `opp_sv10`, `opp_pen10`, `opp_reb_allow_rate_10 = (opp_ca10 - opp_sog_a10)/opp_ca10`, `opp_reb_allow_x_sog`, `opp_reb_allow_x_hd`, `opp_reb_allow_x_reb`, `opp_ca_x_hd`, `pp1_x_opp_ca`.
- 20 t2735u creative candidate variables: `hd_sa_share_10, hd_sa_share_5, hd_sa_share_20, netfront_screen_index_10, netfront_screen_mom_5_20, hd_share_mom_5_20, reb_gen_rate_10, reb_gen_rate_5, reb_gen_rate_20, rebound_momentum_5_20, miss_goal_proxy_10, pp1_assist_rate_10, pp1_assist_rate_3, pp1_shot_assist_index_10, pp1_x_sog, pp1_x_reb, opp_reb_allow_rate_10, opp_reb_allow_x_sog, opp_reb_allow_x_hd, screen_x_reb`.
- Feature finite coverage — hist: `{"hd_sa_share_10": 0.9935, "netfront_screen_index_10": 0.9935, "reb_gen_rate_10": 0.9935, "pp1_shot_assist_index_10": 1.0, "pp1_assist_rate_10": 1.0, "opp_reb_allow_rate_10": 1.0, "sog60_10": 0.9935, "iff60_10": 0.9935, "pp_share_prior": 1.0}`; F3: `{"hd_sa_share_10": 0.0325, "netfront_screen_index_10": 0.033, "reb_gen_rate_10": 0.033, "pp1_shot_assist_index_10": 1.0, "pp1_assist_rate_10": 1.0, "opp_reb_allow_rate_10": 1.0, "sog60_10": 1.0, "iff60_10": 0.033, "pp_share_prior": 1.0}`.
- Note: raw PBP event files are archived, so high-danger/rebound/net-front indices use derived PBP Corsi/Fenwick/on-ice Corsi and box fields. 2026-27 derived Corsi fields stop at 2026-10-20; F3 Dec games use box-updated SOG/points/TOI/PP/usage priors (disclosed).

## 3. F1/F2 OOS probability results (real-vig consensus, vs B1_market_close)

B1_market_close = de-vigged closing fair `market_p`. dBrier / dLogLoss > 0 means model beats B1. All formal cells n>=20; band 35-65c YES.

### F1

| Stat | Band | Model | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) | q_bh dBrier |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|
| ALL | 35_65 | M_CORE | 2,496 | 0.4752 | 0.4833 | 0.5276 | -0.00537 | [-0.00846, -0.00240] | -0.01115 | [-0.01776, -0.00477] | 1.000 |
| ALL | 35_65 | M_REB | 2,496 | 0.4752 | 0.4833 | 0.5281 | -0.00556 | [-0.00877, -0.00255] | -0.01156 | [-0.01817, -0.00544] | 1.000 |
| ALL | 35_65 | M_HD | 2,496 | 0.4752 | 0.4833 | 0.5261 | -0.00576 | [-0.00898, -0.00277] | -0.01196 | [-0.01842, -0.00595] | 1.000 |
| ALL | 35_65 | M_PP1 | 2,496 | 0.4752 | 0.4833 | 0.5287 | -0.00582 | [-0.00919, -0.00282] | -0.01214 | [-0.01875, -0.00546] | 1.000 |
| ALL | 35_65 | M_OPP | 2,496 | 0.4752 | 0.4833 | 0.5369 | -0.00735 | [-0.01105, -0.00369] | -0.01550 | [-0.02338, -0.00817] | 1.000 |
| ALL | 35_65 | M_FULL | 2,496 | 0.4752 | 0.4833 | 0.5358 | -0.00827 | [-0.01209, -0.00458] | -0.01749 | [-0.02585, -0.00979] | 1.000 |
| ALL | 35_65 | M_CREATIVE | 2,496 | 0.4752 | 0.4833 | 0.5267 | -0.00580 | [-0.00905, -0.00282] | -0.01208 | [-0.01849, -0.00528] | 1.000 |
| ALL | 35_65 | M_ALL | 2,496 | 0.4752 | 0.4833 | 0.5341 | -0.00804 | [-0.01197, -0.00452] | -0.01701 | [-0.02494, -0.00924] | 1.000 |
| points | 35_65 | M_CORE | 1,239 | 0.4738 | 0.4664 | 0.5388 | -0.00879 | [-0.01490, -0.00283] | -0.01864 | [-0.03239, -0.00647] | 1.000 |
| points | 35_65 | M_REB | 1,239 | 0.4738 | 0.4664 | 0.5392 | -0.00891 | [-0.01533, -0.00286] | -0.01887 | [-0.03197, -0.00685] | 1.000 |
| points | 35_65 | M_HD | 1,239 | 0.4738 | 0.4664 | 0.5395 | -0.00983 | [-0.01672, -0.00353] | -0.02093 | [-0.03451, -0.00833] | 1.000 |
| points | 35_65 | M_PP1 | 1,239 | 0.4738 | 0.4664 | 0.5365 | -0.00796 | [-0.01408, -0.00212] | -0.01687 | [-0.03004, -0.00437] | 1.000 |
| points | 35_65 | M_OPP | 1,239 | 0.4738 | 0.4664 | 0.5550 | -0.01310 | [-0.02182, -0.00517] | -0.02909 | [-0.04926, -0.01181] | 1.000 |
| points | 35_65 | M_FULL | 1,239 | 0.4738 | 0.4664 | 0.5539 | -0.01341 | [-0.02202, -0.00560] | -0.02979 | [-0.04905, -0.01260] | 1.000 |
| points | 35_65 | M_CREATIVE | 1,239 | 0.4738 | 0.4664 | 0.5322 | -0.00774 | [-0.01346, -0.00226] | -0.01629 | [-0.02759, -0.00519] | 1.000 |
| points | 35_65 | M_ALL | 1,239 | 0.4738 | 0.4664 | 0.5529 | -0.01367 | [-0.02291, -0.00555] | -0.03050 | [-0.05018, -0.01225] | 1.000 |
| sog | 35_65 | M_CORE | 1,257 | 0.4765 | 0.5000 | 0.5175 | -0.00399 | [-0.00658, -0.00138] | -0.00817 | [-0.01357, -0.00247] | 1.000 |
| sog | 35_65 | M_REB | 1,257 | 0.4765 | 0.5000 | 0.5182 | -0.00405 | [-0.00680, -0.00131] | -0.00832 | [-0.01424, -0.00321] | 1.000 |
| sog | 35_65 | M_HD | 1,257 | 0.4765 | 0.5000 | 0.5147 | -0.00403 | [-0.00665, -0.00131] | -0.00823 | [-0.01389, -0.00263] | 1.000 |
| sog | 35_65 | M_PP1 | 1,257 | 0.4765 | 0.5000 | 0.5223 | -0.00516 | [-0.00824, -0.00224] | -0.01057 | [-0.01658, -0.00454] | 1.000 |
| sog | 35_65 | M_OPP | 1,257 | 0.4765 | 0.5000 | 0.5154 | -0.00566 | [-0.00907, -0.00239] | -0.01179 | [-0.01885, -0.00475] | 1.000 |
| sog | 35_65 | M_FULL | 1,257 | 0.4765 | 0.5000 | 0.5152 | -0.00700 | [-0.01069, -0.00365] | -0.01456 | [-0.02181, -0.00760] | 1.000 |
| sog | 35_65 | M_CREATIVE | 1,257 | 0.4765 | 0.5000 | 0.5247 | -0.00495 | [-0.00824, -0.00158] | -0.01016 | [-0.01705, -0.00357] | 1.000 |
| sog | 35_65 | M_ALL | 1,257 | 0.4765 | 0.5000 | 0.5146 | -0.00682 | [-0.01052, -0.00313] | -0.01419 | [-0.02162, -0.00676] | 1.000 |

### F2

| Stat | Band | Model | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) | q_bh dBrier |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|
| ALL | 35_65 | M_CORE | 2,551 | 0.4457 | 0.4791 | 0.4752 | -0.00102 | [-0.00277, 0.00069] | -0.00213 | [-0.00593, 0.00126] | 1.000 |
| ALL | 35_65 | M_REB | 2,551 | 0.4457 | 0.4791 | 0.4758 | -0.00116 | [-0.00285, 0.00057] | -0.00242 | [-0.00612, 0.00101] | 1.000 |
| ALL | 35_65 | M_HD | 2,551 | 0.4457 | 0.4791 | 0.4754 | -0.00108 | [-0.00277, 0.00061] | -0.00226 | [-0.00574, 0.00093] | 1.000 |
| ALL | 35_65 | M_PP1 | 2,551 | 0.4457 | 0.4791 | 0.4747 | -0.00090 | [-0.00274, 0.00090] | -0.00190 | [-0.00577, 0.00176] | 1.000 |
| ALL | 35_65 | M_OPP | 2,551 | 0.4457 | 0.4791 | 0.4699 | -0.00073 | [-0.00270, 0.00131] | -0.00153 | [-0.00593, 0.00253] | 1.000 |
| ALL | 35_65 | M_FULL | 2,551 | 0.4457 | 0.4791 | 0.4703 | -0.00064 | [-0.00279, 0.00136] | -0.00134 | [-0.00534, 0.00277] | 1.000 |
| ALL | 35_65 | M_CREATIVE | 2,551 | 0.4457 | 0.4791 | 0.4853 | -0.00164 | [-0.00327, 0.00001] | -0.00343 | [-0.00678, -0.00008] | 1.000 |
| ALL | 35_65 | M_ALL | 2,551 | 0.4457 | 0.4791 | 0.4707 | -0.00079 | [-0.00304, 0.00142] | -0.00163 | [-0.00618, 0.00288] | 1.000 |
| points | 35_65 | M_CORE | 1,262 | 0.4128 | 0.4617 | 0.4742 | -0.00242 | [-0.00516, 0.00041] | -0.00487 | [-0.01038, 0.00055] | 1.000 |
| points | 35_65 | M_REB | 1,262 | 0.4128 | 0.4617 | 0.4750 | -0.00246 | [-0.00518, 0.00038] | -0.00496 | [-0.01073, 0.00087] | 1.000 |
| points | 35_65 | M_HD | 1,262 | 0.4128 | 0.4617 | 0.4747 | -0.00235 | [-0.00512, 0.00050] | -0.00476 | [-0.01067, 0.00110] | 1.000 |
| points | 35_65 | M_PP1 | 1,262 | 0.4128 | 0.4617 | 0.4759 | -0.00358 | [-0.00681, -0.00041] | -0.00736 | [-0.01456, -0.00070] | 1.000 |
| points | 35_65 | M_OPP | 1,262 | 0.4128 | 0.4617 | 0.4771 | -0.00388 | [-0.00734, -0.00031] | -0.00785 | [-0.01529, -0.00086] | 1.000 |
| points | 35_65 | M_FULL | 1,262 | 0.4128 | 0.4617 | 0.4793 | -0.00462 | [-0.00835, -0.00087] | -0.00950 | [-0.01737, -0.00167] | 1.000 |
| points | 35_65 | M_CREATIVE | 1,262 | 0.4128 | 0.4617 | 0.4838 | -0.00434 | [-0.00733, -0.00112] | -0.00894 | [-0.01503, -0.00310] | 1.000 |
| points | 35_65 | M_ALL | 1,262 | 0.4128 | 0.4617 | 0.4796 | -0.00507 | [-0.00903, -0.00090] | -0.01041 | [-0.01869, -0.00188] | 1.000 |
| sog | 35_65 | M_CORE | 1,289 | 0.4779 | 0.4962 | 0.4717 | -0.00182 | [-0.00399, 0.00028] | -0.00375 | [-0.00826, 0.00045] | 1.000 |
| sog | 35_65 | M_REB | 1,289 | 0.4779 | 0.4962 | 0.4716 | -0.00202 | [-0.00427, 0.00004] | -0.00417 | [-0.00869, 0.00049] | 1.000 |
| sog | 35_65 | M_HD | 1,289 | 0.4779 | 0.4962 | 0.4716 | -0.00195 | [-0.00419, 0.00032] | -0.00404 | [-0.00865, 0.00078] | 1.000 |
| sog | 35_65 | M_PP1 | 1,289 | 0.4779 | 0.4962 | 0.4680 | -0.00154 | [-0.00387, 0.00074] | -0.00319 | [-0.00802, 0.00149] | 1.000 |
| sog | 35_65 | M_OPP | 1,289 | 0.4779 | 0.4962 | 0.4571 | -0.00178 | [-0.00456, 0.00113] | -0.00373 | [-0.00961, 0.00201] | 1.000 |
| sog | 35_65 | M_FULL | 1,289 | 0.4779 | 0.4962 | 0.4542 | -0.00199 | [-0.00483, 0.00115] | -0.00418 | [-0.01019, 0.00204] | 1.000 |
| sog | 35_65 | M_CREATIVE | 1,289 | 0.4779 | 0.4962 | 0.4805 | -0.00050 | [-0.00224, 0.00115] | -0.00101 | [-0.00452, 0.00259] | 1.000 |
| sog | 35_65 | M_ALL | 1,289 | 0.4779 | 0.4962 | 0.4546 | -0.00174 | [-0.00473, 0.00127] | -0.00358 | [-0.00939, 0.00291] | 1.000 |

### Historical mechanism tests (OOS residual y - fair, high minus low train-median feature split)

| Fold | Feature | n_hi | n_lo | resid_hi | resid_lo | diff | CI(gid) | q_bh |
|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | reb_gen_rate_10 | 1147 | 1347 | -0.0348 | 0.0145 | -0.0493 | [-0.0870, -0.0116] | 1.000 |
| F1 | hd_sa_share_10 | 1259 | 1235 | -0.0086 | -0.0077 | -0.0009 | [-0.0479, 0.0494] | 1.000 |
| F1 | pp1_shot_assist_index_10 | 1161 | 1335 | -0.0125 | -0.0044 | -0.0081 | [-0.0463, 0.0304] | 1.000 |
| F2 | reb_gen_rate_10 | 1171 | 1380 | -0.0345 | -0.0325 | -0.0020 | [-0.0422, 0.0360] | 1.000 |
| F2 | hd_sa_share_10 | 1338 | 1213 | -0.0286 | -0.0387 | 0.0101 | [-0.0360, 0.0516] | 1.000 |
| F2 | pp1_shot_assist_index_10 | 1114 | 1437 | -0.0596 | -0.0131 | -0.0466 | [-0.0852, -0.0060] | 1.000 |

## 4. F3 Dec-2026 real Kalshi KXNHLPTS YES results (exact ceil taker fees, spread<=0.05, 35-65c)

- F3 band counts: `{"35_65": {"n_all_yes": 139, "n_dates": 14}}`; rule thresholds: `{"reb_gen_rate_10": 10.9685, "med_reb_gen_rate_10": 9.2335, "hd_sa_share_10": 0.4147, "med_hd_sa_share_10": 0.3807, "netfront_screen_index_10": 4.4399, "med_netfront_screen_index_10": 3.4444, "pp1_shot_assist_index_10": 2.6974, "med_pp1_shot_assist_index_10": 2.1236, "opp_reb_allow_rate_10": 0.5208, "med_opp_reb_allow_rate_10": 0.5102, "sog60_10": 8.4523, "med_sog60_10": 7.0952}`.
- KXNHLSOG has zero F3 quotes/results; F3 is KXNHLPTS-only, 14 ET dates (<15 per-cell EDGE date gate).

### Model M_CORE

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.3658 | 0.0361 | [-0.1490, 0.2403] | [-0.2169, 0.2899] | -0.00139 | 1.000 |
| 35_65 | POS_EDGE | 48 | 12 | 0.4375 | 0.3865 | 0.3784 | 0.4525 | 0.0764 | [-0.3082, 0.4235] | [-0.5662, 0.5519] | 0.00378 | 1.000 |
| 35_65 | TOP_EDGE_20 | 28 | 11 | 0.4286 | 0.3825 | 0.3755 | 0.4681 | 0.0648 | [-0.3876, 0.5136] | [-0.6016, 0.4943] | -0.00106 | 1.000 |
| 35_65 | TOP_EDGE_10 | 14 | 9 | 0.4286 | 0.3821 | 0.3736 | 0.4877 | 0.0657 | [-0.5927, 0.6327] | [-1.0000, 0.7163] | -0.00647 | - |

### Model M_REB

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.3541 | 0.0361 | [-0.1540, 0.2329] | [-0.2157, 0.2751] | -0.00512 | 1.000 |
| 35_65 | POS_EDGE | 40 | 12 | 0.4000 | 0.3847 | 0.3774 | 0.4364 | -0.0117 | [-0.3880, 0.3708] | [-0.5716, 0.4262] | -0.00468 | 1.000 |
| 35_65 | TOP_EDGE_20 | 28 | 11 | 0.3571 | 0.3864 | 0.3787 | 0.4491 | -0.1213 | [-0.5552, 0.3112] | [-0.6354, 0.2958] | -0.01008 | 1.000 |
| 35_65 | TOP_EDGE_10 | 14 | 8 | 0.3571 | 0.3864 | 0.3789 | 0.4685 | -0.1213 | [-0.6795, 0.5124] | [-0.7424, 0.6153] | -0.01811 | - |

### Model M_HD

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.3707 | 0.0361 | [-0.1523, 0.2418] | [-0.2124, 0.2825] | 0.00013 | 1.000 |
| 35_65 | POS_EDGE | 49 | 12 | 0.4490 | 0.3861 | 0.3781 | 0.4601 | 0.1055 | [-0.2721, 0.4775] | [-0.5547, 0.5968] | 0.00592 | 1.000 |
| 35_65 | TOP_EDGE_20 | 28 | 11 | 0.4643 | 0.3832 | 0.3757 | 0.4812 | 0.1515 | [-0.3392, 0.5790] | [-0.5210, 0.5366] | 0.00372 | 1.000 |
| 35_65 | TOP_EDGE_10 | 14 | 10 | 0.4286 | 0.3879 | 0.3800 | 0.5060 | 0.0508 | [-0.6000, 0.6129] | [-1.0000, 0.6410] | -0.00808 | - |

### Model M_PP1

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.3624 | 0.0361 | [-0.1606, 0.2348] | [-0.2069, 0.2768] | -0.00179 | 1.000 |
| 35_65 | POS_EDGE | 52 | 13 | 0.4423 | 0.3867 | 0.3790 | 0.4549 | 0.0875 | [-0.2887, 0.4173] | [-0.5541, 0.6139] | 0.00378 | 1.000 |
| 35_65 | TOP_EDGE_20 | 28 | 11 | 0.4643 | 0.3825 | 0.3752 | 0.4780 | 0.1535 | [-0.3178, 0.6116] | [-0.5147, 0.5873] | 0.00258 | 1.000 |
| 35_65 | TOP_EDGE_10 | 14 | 10 | 0.4286 | 0.3850 | 0.3768 | 0.5046 | 0.0582 | [-0.6001, 0.6462] | [-1.0000, 0.6568] | -0.00662 | - |

### Model M_OPP

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.3491 | 0.0361 | [-0.1693, 0.2167] | [-0.2201, 0.2828] | -0.00162 | 1.000 |
| 35_65 | POS_EDGE | 40 | 12 | 0.4750 | 0.3862 | 0.3787 | 0.4416 | 0.1692 | [-0.2349, 0.5571] | [-0.5296, 0.5962] | 0.00812 | 1.000 |
| 35_65 | TOP_EDGE_20 | 28 | 10 | 0.5000 | 0.3843 | 0.3766 | 0.4514 | 0.2367 | [-0.2572, 0.6776] | [-0.5924, 0.7165] | 0.01068 | 1.000 |
| 35_65 | TOP_EDGE_10 | 14 | 8 | 0.5000 | 0.3807 | 0.3721 | 0.4686 | 0.2478 | [-0.3989, 0.8149] | [-0.7783, 0.8742] | 0.01095 | - |

### Model M_FULL

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.3359 | 0.0361 | [-0.1583, 0.2366] | [-0.2232, 0.2789] | -0.00556 | 1.000 |
| 35_65 | POS_EDGE | 28 | 11 | 0.3929 | 0.3850 | 0.3777 | 0.4433 | -0.0300 | [-0.5332, 0.4086] | [-0.6856, 0.4354] | -0.00031 | 1.000 |
| 35_65 | TOP_EDGE_20 | 28 | 11 | 0.3929 | 0.3850 | 0.3777 | 0.4433 | -0.0300 | [-0.5585, 0.4160] | [-0.7051, 0.4493] | -0.00031 | 1.000 |
| 35_65 | TOP_EDGE_10 | 14 | 9 | 0.3571 | 0.3857 | 0.3779 | 0.4707 | -0.1197 | [-0.6599, 0.4635] | [-0.7416, 0.3414] | -0.00591 | - |

### Model M_CREATIVE

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.3341 | 0.0361 | [-0.1562, 0.2304] | [-0.2288, 0.2824] | -0.00787 | 1.000 |
| 35_65 | POS_EDGE | 5 | 5 | 0.4000 | 0.3680 | 0.3600 | 0.3974 | 0.0309 | [-1.0000, 1.1277] | [-1.0000, 1.1390] | 0.01286 | - |
| 35_65 | TOP_EDGE_20 | 28 | 12 | 0.3214 | 0.3839 | 0.3761 | 0.3895 | -0.2042 | [-0.6221, 0.2490] | [-0.7633, 0.2559] | 0.00339 | 1.000 |
| 35_65 | TOP_EDGE_10 | 14 | 9 | 0.4286 | 0.3771 | 0.3693 | 0.3950 | 0.0791 | [-0.5276, 0.7613] | [-0.5074, 0.6634] | 0.00709 | - |

### Model M_ALL

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_65 | ALL_YES | 139 | 14 | 0.4173 | 0.3827 | 0.3751 | 0.3240 | 0.0361 | [-0.1578, 0.2255] | [-0.2051, 0.2736] | -0.01202 | 1.000 |
| 35_65 | POS_EDGE | 22 | 11 | 0.2273 | 0.3827 | 0.3755 | 0.4434 | -0.4357 | [-0.7990, 0.0766] | [-0.8621, 0.0101] | -0.01573 | 1.000 |
| 35_65 | TOP_EDGE_20 | 28 | 13 | 0.3571 | 0.3811 | 0.3736 | 0.4315 | -0.1095 | [-0.5396, 0.3462] | [-0.5652, 0.3987] | -0.00862 | 1.000 |
| 35_65 | TOP_EDGE_10 | 14 | 9 | 0.2857 | 0.3771 | 0.3707 | 0.4516 | -0.2806 | [-0.8258, 0.3629] | [-0.7976, 0.3130] | -0.01131 | - |

## 5. Fill-conditional maker simulation (shadow_sim.parquet — diagnostic)

- Source `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded/absent; read-only cache used): NHL KXNHLPTS YES rows=282, tickers=282, gids=33, ET dates=6 (2026-12-08, 2026-12-09, 2026-12-11, 2026-12-16, 2026-12-17, 2026-12-21); too_short_15d=**True**.
- Fill rule: strict `min_side_ask_pretip <= L`; maker fee `ceil(0.0175*p*(1-p)*100)/100`; `E[y | fill]` and adverse selection priced.

| Band | Posting | Arm | n | n_fill | fill rate | y_all | y_fill | AS vs all (y_fill-y_all) | AS CI(gid) | maker ROI fill ceil | ROI CI(gid) | CI dates |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| 35_65 | bid | ALL_YES | 33 | 4 | 0.121 | 0.4545 | 0.0000 | -0.4545 | [-0.6061, -0.3030] | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| 35_65 | bid1c | ALL_YES | 33 | 11 | 0.333 | 0.4545 | 0.2727 | -0.1818 | [-0.4050, 0.0806] | -0.3007 | [-1.0000, 0.5453] | [-0.7183, 0.3453] |

## 6. Multiplicity, gates & verdict

- Formal tests=172, BH q<=0.05 (gid)=0, BH q<=0.05 (date)=0, Holm<=0.05 (gid)=0, Holm<=0.05 (date)=0; B=2000 gid/ET-date clustered.
- **EDGE gate -> FAIL**: needs F1 & F2 OOS beat B1_market_close (Brier+log-loss, clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET dates Dec-2026 F3; edge_hits=0; global F3 coverage gate=True.
- **DEPLOYABLE FIX gate -> FAIL**: strictly beats B1_market_close on F1 & F2 OOS Brier/log-loss (or fill-conditional AS reduction) with BH q<=0.05; deployable_hits=0, maker_as_hits=0.
- **Verdict: NO EDGE**.

## 7. Frozen evaluator + blind recompute

- Primary row variant: `FBQ527_PRIMARY_F3_OOS_35_65` (139 rows, 14 dates).
- frozen_evaluator: `{"n": 139, "n_priced": 139, "hit_rate": 0.417266, "roi_pre_fee": 0.099717, "roi_post_fee": 0.048355, "p_value_roi_post_fee_le0": 0.323338, "brier_model": 0.258673, "brier_market": 0.24597, "brier_skill_vs_market": -0.051646, "log_loss": 0.715451}`
- blind_recompute: `{"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 139, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-21)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 139, "claimed": 139.0, "units": "count", "recomputed": 139, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.417266, "claimed": 0.417266, "units": "fraction", "recomputed": 0.417266, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": 0.048355, "claimed": 0.048355, "units": "fraction", "recomputed": 0.048355, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": `

## 8. Guardrail audit

- `translated_main_fair` / synthetic-ask rows used: **0**; historical asks are real-vig sportsbook decimal odds, fair is de-vigged consensus; F3 asks are real Kalshi asks.
- ET `slate_date` joins everywhere (UTC -> America/New_York); Nov 28-29 excluded; full multi-date Dec-2026 F3 audited from quote_time_log + results.jsonl; KXNHLSOG absent from F3 store (disclosed); KXNHLPTS 14 ET dates (<15) so per-cell EDGE date gate fails.
- Maker simulation runs `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with strict min ask<=L fill rule and B=2000 gid/date clustered bootstrap; shadow cache covers 6 ET dates (<15), diagnostic only; no maker ROI/EDGE claim without it.
- Read-only inputs: `data/odds_hist.db` opened `?mode=ro` audit only (zero writes); master.db/pm.db/snapshots.db/WAL/SHM untouched; shadow_quotes.db untouched; no live wiring/API/secrets/bets/git push; temp prediction dumps deleted after frozen evaluator.

## 9. Artifacts & limitations

- Script: `research/freebuff_runs/fbq527_nhl_custom_rebound_creation_netfront_screen_sog_pts.py`
- Metrics: `research/freebuff_runs/fbq527_nhl_custom_rebound_creation_netfront_screen_sog_pts.json`
- Report: `research/freebuff_runs/fbq527_nhl_custom_rebound_creation_netfront_screen_sog_pts.md`
- Limitations: (1) raw PBP event files archived, so high-danger/rebound/net-front indices are derived Corsi/Fenwick/box proxies, not event-level verified HD/rebound coordinates; (2) local 2026-27 derived Corsi fields stop at 2026-10-20, so F3 Corsi coverage is low/imputed; (3) KXNHLSOG has no F3 series/quotes/results, so SOG is tested only in F1/F2; (4) KXNHLPTS has 14 ET dates (<15); (5) maker shadow cache covers 6 ET dates only.
