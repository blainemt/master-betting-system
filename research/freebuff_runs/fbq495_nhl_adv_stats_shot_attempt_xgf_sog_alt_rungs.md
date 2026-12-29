# FBQ-495 — NHL Advanced Stats: High-Volume Shot-Attempt (Corsi/Fenwick) & xGF/60 vs Cold-SH% Regression -> 35-70c & 75-89c SOG/PTS YES

- Study: **FBQ-495**; generated: 2026-12-24 23:12:57.046405-05:00; seed: 4952026; bootstrap B: 2000.
- Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 1. Data & coverage

- `fs_nhl_base.parquet` is absent in this workspace; canonical panel used: `fs_nhl_dataset.parquet` (161,297 rows) + `fs_nhl_contracts_features.parquet` + `data/raw/nhl_box/*.json` (482 files).
- Historical F1/F2 real-vig consensus YES contracts (2023-24..2025-26): **9,444** rows after filters; bands: {'35_70': 8680, 'other': 737, '75_89': 27}; by season/stat/band: `{"2023-24|points": {"n": 2184, "35_70": 1550, "75_89": 27, "other": 607}, "2023-24|sog": {"n": 1644, "35_70": 1642, "75_89": 0, "other": 2}, "2024-25|points": {"n": 1416, "35_70": 1360, "75_89": 0, "other": 56}, "2024-25|sog": {"n": 1329, "35_70": 1329, "75_89": 0, "other": 0}, "2025-26|points": {"n": 1470, "35_70": 1398, "75_89": 0, "other": 72}, "2025-26|sog": {"n": 1401, "35_70": 1401, "75_89": 0, "other": 0}}`.
- Historical filters: Nov 28-29 excluded=100, books<2 excluded=600, ask/vig/fair excluded=5; `translated_main_fair` rows used = **0**; ask is real-vig book decimal odds (1/over_decimal), fair is de-vigged `market_p`.
- F3 Dec-2026 real Kalshi (`quote_time_log` + `results.jsonl`): global joined Dec rows=1,303,903, ticker-sides=60,459, ET dates=19 (2026-12-03..2026-12-23); results Dec rows=30,434, Dec tickers=30,434, Dec ET dates=22. **F3 coverage gate (15+ dates, 23k+ ticker-sides) = True**.
- **KXNHLSOG has zero quote/results in the Dec-2026 F3 store** (series audit `{"KXNHLPTS": {"rows": 65236, "tickers": 2123}}`); F3 SOG is structurally unavailable and F3 is **KXNHLPTS-only**.
- F3 KXNHLPTS YES legs: paired tickers=2120, box-matched=2060, DNP/unmatched excluded=60, box-vs-result agreement=0.9995, legs after ask/spread=2,060 over **14 ET dates**; bands={'other': 1898, '35_70': 141, '75_89': 21}. KXNHLPTS has **14 ET dates (<15)**; EDGE gate requires >=15 dates.
- F3 DNP/unmatched excluded: 60; spread<=0.05 both sides; exact ceil taker fee applied to ROI. No SQLite opened; `shadow_sim.parquet` used for maker sim.

## 2. Pre-tip causal features (t2735u creative candidates)

- Rolling prior-game outcomes (strictly shifted before window): Corsi/Fenwick volume `icf60_10`, `iff60_10`, `oncf60_10`, `onca60_10`, `cf_share_10`, `iff_share_10`, shot rate `sog60_5/10/20`; PP usage prior `pp_share_prior`, `pp_toi_prior`, `pp_unit_prior`, `toi_prior`.
- xGF/60 proxy: `xg60_10 = iff60_10 * league goals-per-Fenwick` (league constant from 2023-24 only); finishing residual `xgf_minus_gf60_10 = xg60_10 - goals60_10`, `finish_resid_20`; positive = cold/underperforming shot volume.
- Empirical-Bayes cold-SH% regression: `sh_base` from career goal/SOG rates, `sh_recent_5/10/20` shrunk to league SH (`K=15`), `cold_sh_gap_10 = sh_base - sh_recent_10`, `cold_sh_x_vol_10` interaction, `points_underperform_10`.
- Opponent weak-suppression: prior-10 shrunk `opp_sog_a10`, `opp_ca10` (box 2026-27 CA proxy scaled from league CA/SOG ratio), `opp_sv10`, `opp_pen10`, plus interactions `opp_sv10_x_vol`, `opp_ca_x_pp`, `opp_sog_a_x_sog`.
- 20 t2735u creative candidate variables: `cold_sh_gap_10, cold_sh_gap_5, cold_sh_gap_20, cold_sh_x_vol_10, xgf_minus_gf60_10, finish_resid_20, iff_momentum_5_20, sog_momentum_5_20, oncf_minus_onca60_10, hd_quality_proxy_10, opp_sv10_x_vol, opp_ca_x_pp, opp_sog_a_x_sog, cold_sh_gap_x_pp, xgf_minus_gf_x_pp, cold_sh_gap_x_opp_sog, vol_x_cold_sh_opp, cf_share_10, iff_share_10, points_underperform_10`.
- Feature finite coverage — hist: `{"icf60_10": 0.9935, "iff60_10": 0.9935, "sog60_10": 0.9935, "cold_sh_gap_10": 0.9935, "xg60_10": 0.9935, "xgf_minus_gf60_10": 0.9935, "opp_sog_a10": 1.0, "pp_share_prior": 1.0}`; F3: `{"icf60_10": 0.033, "iff60_10": 0.033, "sog60_10": 1.0, "cold_sh_gap_10": 1.0, "xg60_10": 0.033, "xgf_minus_gf60_10": 0.033, "opp_sog_a10": 1.0, "pp_share_prior": 1.0}`.
- Note: local 2026-27 raw PBP/Corsi fields stop at 2026-10-20; F3 Dec games use box-updated SOG/points/TOI/shooting features plus carried-forward PP/TOI priors. Corsi/Fenwick fields are largely imputed on F3 (disclosed).

## 3. F1/F2 OOS probability results (real-vig consensus, vs B1_market_close)

B1_market_close = de-vigged closing fair `market_p`. dBrier / dLogLoss > 0 means model beats B1. All formal cells n>=20; 75-89c historical n is tiny and reported descriptively.

### F1

| Stat | Band | Model | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) | q_bh dBrier |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|
| ALL | 35_70 | M_CORE | 2,689 | 0.4820 | 0.4935 | 0.5385 | -0.00494 | [-0.00791, -0.00207] | -0.01044 | [-0.01690, -0.00438] | 1.000 |
| ALL | 35_70 | M_COLD | 2,689 | 0.4820 | 0.4935 | 0.5403 | -0.00599 | [-0.00938, -0.00295] | -0.01266 | [-0.01919, -0.00599] | 1.000 |
| ALL | 35_70 | M_OPP | 2,689 | 0.4820 | 0.4935 | 0.5453 | -0.00646 | [-0.01001, -0.00308] | -0.01381 | [-0.02085, -0.00696] | 1.000 |
| ALL | 35_70 | M_FULL | 2,689 | 0.4820 | 0.4935 | 0.5469 | -0.00750 | [-0.01139, -0.00399] | -0.01600 | [-0.02373, -0.00866] | 1.000 |
| ALL | 35_70 | M_CREATIVE | 2,689 | 0.4820 | 0.4935 | 0.5460 | -0.00746 | [-0.01092, -0.00409] | -0.01571 | [-0.02330, -0.00846] | 1.000 |
| ALL | 35_70 | M_ALL | 2,689 | 0.4820 | 0.4935 | 0.5497 | -0.00871 | [-0.01248, -0.00500] | -0.01866 | [-0.02711, -0.01090] | 1.000 |
| points | 35_70 | M_CORE | 1,360 | 0.4816 | 0.4810 | 0.5527 | -0.00904 | [-0.01539, -0.00350] | -0.01965 | [-0.03309, -0.00718] | 1.000 |
| points | 35_70 | M_COLD | 1,360 | 0.4816 | 0.4810 | 0.5550 | -0.01057 | [-0.01676, -0.00438] | -0.02301 | [-0.03733, -0.01033] | 1.000 |
| points | 35_70 | M_OPP | 1,360 | 0.4816 | 0.4810 | 0.5651 | -0.01238 | [-0.02071, -0.00507] | -0.02796 | [-0.04559, -0.01173] | 1.000 |
| points | 35_70 | M_FULL | 1,360 | 0.4816 | 0.4810 | 0.5675 | -0.01401 | [-0.02245, -0.00628] | -0.03173 | [-0.05122, -0.01516] | 1.000 |
| points | 35_70 | M_CREATIVE | 1,360 | 0.4816 | 0.4810 | 0.5512 | -0.00890 | [-0.01481, -0.00330] | -0.01923 | [-0.03201, -0.00732] | 1.000 |
| points | 35_70 | M_ALL | 1,360 | 0.4816 | 0.4810 | 0.5697 | -0.01512 | [-0.02337, -0.00756] | -0.03452 | [-0.05422, -0.01691] | 1.000 |
| sog | 35_70 | M_CORE | 1,329 | 0.4823 | 0.5063 | 0.5256 | -0.00392 | [-0.00630, -0.00154] | -0.00807 | [-0.01321, -0.00309] | 1.000 |
| sog | 35_70 | M_COLD | 1,329 | 0.4823 | 0.5063 | 0.5273 | -0.00446 | [-0.00730, -0.00191] | -0.00914 | [-0.01472, -0.00357] | 1.000 |
| sog | 35_70 | M_OPP | 1,329 | 0.4823 | 0.5063 | 0.5207 | -0.00505 | [-0.00813, -0.00203] | -0.01056 | [-0.01709, -0.00441] | 1.000 |
| sog | 35_70 | M_FULL | 1,329 | 0.4823 | 0.5063 | 0.5223 | -0.00548 | [-0.00875, -0.00230] | -0.01141 | [-0.01830, -0.00485] | 1.000 |
| sog | 35_70 | M_CREATIVE | 1,329 | 0.4823 | 0.5063 | 0.5417 | -0.00686 | [-0.00994, -0.00372] | -0.01419 | [-0.02087, -0.00757] | 1.000 |
| sog | 35_70 | M_ALL | 1,329 | 0.4823 | 0.5063 | 0.5266 | -0.00685 | [-0.01055, -0.00337] | -0.01441 | [-0.02208, -0.00684] | 1.000 |

### F2

| Stat | Band | Model | n | hit | mean B1 | mean model | dBrier | dBrier CI(gid) | dLogLoss | dLL CI(gid) | q_bh dBrier |
|---|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|
| ALL | 35_70 | M_CORE | 2,799 | 0.4580 | 0.4921 | 0.4876 | -0.00112 | [-0.00281, 0.00053] | -0.00235 | [-0.00592, 0.00103] | 1.000 |
| ALL | 35_70 | M_COLD | 2,799 | 0.4580 | 0.4921 | 0.4871 | -0.00114 | [-0.00290, 0.00067] | -0.00235 | [-0.00614, 0.00133] | 1.000 |
| ALL | 35_70 | M_OPP | 2,799 | 0.4580 | 0.4921 | 0.4817 | -0.00069 | [-0.00279, 0.00125] | -0.00143 | [-0.00538, 0.00249] | 1.000 |
| ALL | 35_70 | M_FULL | 2,799 | 0.4580 | 0.4921 | 0.4813 | -0.00070 | [-0.00270, 0.00138] | -0.00141 | [-0.00574, 0.00277] | 1.000 |
| ALL | 35_70 | M_CREATIVE | 2,799 | 0.4580 | 0.4921 | 0.4955 | -0.00052 | [-0.00177, 0.00072] | -0.00109 | [-0.00368, 0.00142] | 1.000 |
| ALL | 35_70 | M_ALL | 2,799 | 0.4580 | 0.4921 | 0.4805 | -0.00090 | [-0.00316, 0.00114] | -0.00182 | [-0.00607, 0.00254] | 1.000 |
| points | 35_70 | M_CORE | 1,398 | 0.4285 | 0.4782 | 0.4892 | -0.00339 | [-0.00579, -0.00085] | -0.00695 | [-0.01238, -0.00126] | 1.000 |
| points | 35_70 | M_COLD | 1,398 | 0.4285 | 0.4782 | 0.4890 | -0.00364 | [-0.00620, -0.00077] | -0.00742 | [-0.01346, -0.00175] | 1.000 |
| points | 35_70 | M_OPP | 1,398 | 0.4285 | 0.4782 | 0.4925 | -0.00466 | [-0.00805, -0.00150] | -0.00958 | [-0.01636, -0.00282] | 1.000 |
| points | 35_70 | M_FULL | 1,398 | 0.4285 | 0.4782 | 0.4926 | -0.00491 | [-0.00806, -0.00162] | -0.01005 | [-0.01758, -0.00287] | 1.000 |
| points | 35_70 | M_CREATIVE | 1,398 | 0.4285 | 0.4782 | 0.4947 | -0.00231 | [-0.00450, -0.00006] | -0.00478 | [-0.00955, -0.00024] | 1.000 |
| points | 35_70 | M_ALL | 1,398 | 0.4285 | 0.4782 | 0.4922 | -0.00466 | [-0.00825, -0.00150] | -0.00955 | [-0.01672, -0.00234] | 1.000 |
| sog | 35_70 | M_CORE | 1,401 | 0.4875 | 0.5060 | 0.4818 | -0.00068 | [-0.00275, 0.00141] | -0.00139 | [-0.00593, 0.00301] | 1.000 |
| sog | 35_70 | M_COLD | 1,401 | 0.4875 | 0.5060 | 0.4819 | -0.00078 | [-0.00310, 0.00138] | -0.00154 | [-0.00589, 0.00309] | 1.000 |
| sog | 35_70 | M_OPP | 1,401 | 0.4875 | 0.5060 | 0.4664 | -0.00073 | [-0.00349, 0.00206] | -0.00147 | [-0.00712, 0.00414] | 1.000 |
| sog | 35_70 | M_FULL | 1,401 | 0.4875 | 0.5060 | 0.4664 | -0.00081 | [-0.00357, 0.00198] | -0.00158 | [-0.00740, 0.00442] | 1.000 |
| sog | 35_70 | M_CREATIVE | 1,401 | 0.4875 | 0.5060 | 0.4913 | -0.00055 | [-0.00231, 0.00122] | -0.00107 | [-0.00467, 0.00247] | 1.000 |
| sog | 35_70 | M_ALL | 1,401 | 0.4875 | 0.5060 | 0.4652 | -0.00175 | [-0.00491, 0.00151] | -0.00359 | [-0.00988, 0.00317] | 1.000 |

### Historical mechanism tests (OOS residual y - fair, high minus low train-median feature split)

| Fold | Feature | n_hi | n_lo | resid_hi | resid_lo | diff | CI(gid) | q_bh |
|---|---|---:|---:|---:|---:|---:|---|---:|
| F1 | cold_sh_gap_10 | 1387 | 1300 | -0.0138 | -0.0093 | -0.0044 | [-0.0461, 0.0379] | 1.000 |
| F1 | xgf_minus_gf60_10 | 1262 | 1425 | -0.0173 | -0.0066 | -0.0106 | [-0.0491, 0.0277] | 1.000 |
| F1 | cold_sh_x_vol_10 | 1394 | 1293 | -0.0125 | -0.0107 | -0.0017 | [-0.0436, 0.0408] | 1.000 |
| F2 | cold_sh_gap_10 | 1441 | 1358 | -0.0312 | -0.0371 | 0.0059 | [-0.0321, 0.0432] | 1.000 |
| F2 | xgf_minus_gf60_10 | 1342 | 1457 | -0.0301 | -0.0377 | 0.0076 | [-0.0328, 0.0480] | 1.000 |
| F2 | cold_sh_x_vol_10 | 1447 | 1352 | -0.0310 | -0.0374 | 0.0063 | [-0.0310, 0.0453] | 1.000 |

## 4. F3 Dec-2026 real Kalshi KXNHLPTS YES results (exact ceil taker fees, spread<=0.05)

- F3 band counts: `{"35_70": {"n_all_yes": 141, "n_dates": 14}, "75_89": {"n_all_yes": 21, "n_dates": 10}}`; rule thresholds: `{"cold_sh_gap_10": 0.0174, "med_cold_sh_gap_10": -0.001, "sog60_10": 8.4523, "med_sog60_10": 7.0952, "opp_sog_a10": 30.2954, "med_opp_sog_a10": 29.4287}`.
- 75-89c F3 YES has 21 matched legs (at the n=20 formal minimum for ALL_YES; sub-arms with n<20 are descriptive only). 35-70c F3 YES has 141 matched legs.

### Model M_CORE

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_70 | ALL_YES | 141 | 14 | 0.4184 | 0.3869 | 0.3793 | 0.3685 | 0.0284 | [-0.1652, 0.2242] | [-0.2243, 0.2564] | -0.00073 | 1.000 |
| 35_70 | POS_EDGE | 48 | 12 | 0.4583 | 0.3854 | 0.3776 | 0.4484 | 0.1305 | [-0.2558, 0.4862] | [-0.5363, 0.5868] | 0.00444 | 1.000 |
| 35_70 | TOP_EDGE_20 | 29 | 11 | 0.4828 | 0.3848 | 0.3772 | 0.4660 | 0.1925 | [-0.2661, 0.6295] | [-0.4494, 0.5650] | 0.00500 | 1.000 |
| 35_70 | TOP_EDGE_10 | 15 | 10 | 0.3333 | 0.3800 | 0.3730 | 0.4802 | -0.1667 | [-0.6810, 0.4494] | [-0.8085, 0.4107] | -0.02079 | - |
| 35_70 | RULE_COLD_VOL | 6 | 5 | 0.5000 | 0.3833 | 0.3758 | 0.3971 | 0.2397 | [-0.5968, 1.0920] | [-0.6865, 1.4752] | 0.01057 | - |
| 35_70 | RULE_WEAK_OPP | 7 | 6 | 0.4286 | 0.3771 | 0.3693 | 0.2952 | 0.0791 | [-1.0000, 0.9943] | [-1.0000, 0.9943] | -0.05551 | - |
| 75_89 | ALL_YES | 21 | 10 | 0.8571 | 0.7790 | 0.7719 | 0.7073 | 0.0740 | [-0.1357, 0.2493] | [-0.0979, 0.2306] | -0.03139 | 1.000 |
| 75_89 | POS_EDGE | 2 | 2 | 1.0000 | 0.7500 | 0.7450 | 0.7840 | 0.2987 | [0.2987, 0.2987] | [0.2987, 0.2987] | 0.01828 | - |
| 75_89 | TOP_EDGE_20 | 5 | 4 | 0.6000 | 0.7620 | 0.7570 | 0.7829 | -0.2327 | [-0.7481, 0.2920] | [-0.6753, 0.2987] | 0.00125 | - |
| 75_89 | TOP_EDGE_10 | 3 | 3 | 1.0000 | 0.7567 | 0.7517 | 0.7859 | 0.2876 | [0.2658, 0.2987] | [0.2658, 0.2987] | 0.01586 | - |
| 75_89 | RULE_COLD_VOL | 2 | 2 | 1.0000 | 0.7600 | 0.7500 | 0.6642 | 0.2821 | [0.2658, 0.2987] | [0.2658, 0.2987] | -0.05022 | - |
| 75_89 | RULE_WEAK_OPP | 3 | 3 | 0.6667 | 0.7667 | 0.7600 | 0.7235 | -0.1525 | [-1.0000, 0.2987] | [-1.0000, 0.2987] | -0.02557 | - |

### Model M_COLD

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_70 | ALL_YES | 141 | 14 | 0.4184 | 0.3869 | 0.3793 | 0.3618 | 0.0284 | [-0.1654, 0.2141] | [-0.2189, 0.2663] | -0.00257 | 1.000 |
| 35_70 | POS_EDGE | 45 | 12 | 0.4444 | 0.3853 | 0.3776 | 0.4494 | 0.0965 | [-0.2936, 0.4427] | [-0.5637, 0.5595] | 0.00524 | 1.000 |
| 35_70 | TOP_EDGE_20 | 29 | 11 | 0.4828 | 0.3848 | 0.3772 | 0.4624 | 0.1925 | [-0.2462, 0.6508] | [-0.5031, 0.5758] | 0.00835 | 1.000 |
| 35_70 | TOP_EDGE_10 | 15 | 8 | 0.4667 | 0.3893 | 0.3823 | 0.4838 | 0.1401 | [-0.4527, 0.7301] | [-0.4624, 0.6158] | 0.00253 | - |
| 35_70 | RULE_COLD_VOL | 6 | 5 | 0.5000 | 0.3833 | 0.3758 | 0.3903 | 0.2397 | [-0.5951, 1.1097] | [-0.6865, 1.4752] | 0.00657 | - |
| 35_70 | RULE_WEAK_OPP | 7 | 6 | 0.4286 | 0.3771 | 0.3693 | 0.2631 | 0.0791 | [-1.0000, 0.9943] | [-1.0000, 0.9943] | -0.06114 | - |
| 75_89 | ALL_YES | 21 | 10 | 0.8571 | 0.7790 | 0.7719 | 0.6940 | 0.0740 | [-0.1561, 0.2473] | [-0.0959, 0.2384] | -0.03555 | 1.000 |
| 75_89 | POS_EDGE | 1 | 1 | 1.0000 | 0.7700 | 0.7650 | 0.8120 | 0.2658 | - | - | 0.01987 | - |
| 75_89 | TOP_EDGE_20 | 5 | 4 | 0.8000 | 0.7620 | 0.7570 | 0.7660 | 0.0230 | [-0.4987, 0.2987] | [-0.2819, 0.2987] | 0.00401 | - |
| 75_89 | TOP_EDGE_10 | 3 | 3 | 1.0000 | 0.7567 | 0.7517 | 0.7754 | 0.2876 | [0.2658, 0.2987] | [0.2658, 0.2987] | 0.01056 | - |
| 75_89 | RULE_COLD_VOL | 2 | 2 | 1.0000 | 0.7600 | 0.7500 | 0.6745 | 0.2821 | [0.2658, 0.2987] | [0.2658, 0.2987] | -0.04336 | - |
| 75_89 | RULE_WEAK_OPP | 3 | 3 | 0.6667 | 0.7667 | 0.7600 | 0.6926 | -0.1525 | [-1.0000, 0.2987] | [-1.0000, 0.2987] | -0.01893 | - |

### Model M_OPP

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_70 | ALL_YES | 141 | 14 | 0.4184 | 0.3869 | 0.3793 | 0.3530 | 0.0284 | [-0.1564, 0.2254] | [-0.2226, 0.2635] | -0.00022 | 1.000 |
| 35_70 | POS_EDGE | 37 | 12 | 0.4595 | 0.3822 | 0.3747 | 0.4390 | 0.1425 | [-0.2554, 0.5490] | [-0.5204, 0.5810] | 0.00690 | 1.000 |
| 35_70 | TOP_EDGE_20 | 29 | 11 | 0.4828 | 0.3838 | 0.3760 | 0.4480 | 0.1956 | [-0.2550, 0.6315] | [-0.5164, 0.6200] | 0.00962 | 1.000 |
| 35_70 | TOP_EDGE_10 | 15 | 6 | 0.4667 | 0.3753 | 0.3670 | 0.4559 | 0.1804 | [-0.4556, 0.8154] | [-0.7159, 0.5588] | 0.00827 | - |
| 35_70 | RULE_COLD_VOL | 6 | 5 | 0.5000 | 0.3833 | 0.3758 | 0.3723 | 0.2397 | [-0.5984, 1.0920] | [-0.6865, 1.4631] | 0.00729 | - |
| 35_70 | RULE_WEAK_OPP | 7 | 6 | 0.4286 | 0.3771 | 0.3693 | 0.3055 | 0.0791 | [-1.0000, 0.9902] | [-1.0000, 0.9943] | -0.05520 | - |
| 75_89 | ALL_YES | 21 | 10 | 0.8571 | 0.7790 | 0.7719 | 0.6900 | 0.0740 | [-0.1559, 0.2460] | [-0.1040, 0.2382] | -0.04261 | 1.000 |
| 75_89 | POS_EDGE | 1 | 1 | 1.0000 | 0.7500 | 0.7450 | 0.7814 | 0.2987 | - | - | 0.01725 | - |
| 75_89 | TOP_EDGE_20 | 5 | 4 | 0.6000 | 0.7620 | 0.7570 | 0.7790 | -0.2327 | [-0.7481, 0.2920] | [-0.6753, 0.2987] | -0.00575 | - |
| 75_89 | TOP_EDGE_10 | 3 | 3 | 0.6667 | 0.7633 | 0.7583 | 0.7860 | -0.1489 | [-1.0000, 0.2987] | [-1.0000, 0.2987] | -0.00231 | - |
| 75_89 | RULE_COLD_VOL | 2 | 2 | 1.0000 | 0.7600 | 0.7500 | 0.6213 | 0.2821 | [0.2658, 0.2987] | [0.2658, 0.2987] | -0.08177 | - |
| 75_89 | RULE_WEAK_OPP | 3 | 3 | 0.6667 | 0.7667 | 0.7600 | 0.7275 | -0.1525 | [-1.0000, 0.2987] | [-1.0000, 0.2987] | -0.02824 | - |

### Model M_FULL

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_70 | ALL_YES | 141 | 14 | 0.4184 | 0.3869 | 0.3793 | 0.3469 | 0.0284 | [-0.1608, 0.2258] | [-0.2104, 0.2839] | -0.00181 | 1.000 |
| 35_70 | POS_EDGE | 42 | 12 | 0.4286 | 0.3833 | 0.3755 | 0.4340 | 0.0626 | [-0.3431, 0.4594] | [-0.6221, 0.5534] | 0.00715 | 1.000 |
| 35_70 | TOP_EDGE_20 | 29 | 10 | 0.4828 | 0.3810 | 0.3736 | 0.4424 | 0.2038 | [-0.2977, 0.6468] | [-0.6089, 0.6469] | 0.01249 | 1.000 |
| 35_70 | TOP_EDGE_10 | 15 | 6 | 0.5333 | 0.3707 | 0.3623 | 0.4488 | 0.3652 | [-0.3092, 1.0185] | [-0.7159, 0.8931] | 0.02166 | - |
| 35_70 | RULE_COLD_VOL | 6 | 5 | 0.5000 | 0.3833 | 0.3758 | 0.3650 | 0.2397 | [-0.5935, 1.0920] | [-0.6875, 1.4752] | 0.00269 | - |
| 35_70 | RULE_WEAK_OPP | 7 | 6 | 0.4286 | 0.3771 | 0.3693 | 0.2742 | 0.0791 | [-1.0000, 0.9900] | [-1.0000, 0.9943] | -0.05967 | - |
| 75_89 | ALL_YES | 21 | 10 | 0.8571 | 0.7790 | 0.7719 | 0.6772 | 0.0740 | [-0.1464, 0.2473] | [-0.1029, 0.2308] | -0.04668 | 1.000 |
| 75_89 | POS_EDGE | 1 | 1 | 1.0000 | 0.7700 | 0.7650 | 0.7956 | 0.2658 | - | - | 0.01345 | - |
| 75_89 | TOP_EDGE_20 | 5 | 4 | 0.6000 | 0.7620 | 0.7570 | 0.7625 | -0.2327 | [-0.7481, 0.2920] | [-0.6753, 0.2987] | 0.00718 | - |
| 75_89 | TOP_EDGE_10 | 3 | 2 | 0.6667 | 0.7700 | 0.7650 | 0.7805 | -0.1561 | [-1.0000, 0.2987] | [-0.3750, 0.2987] | 0.00436 | - |
| 75_89 | RULE_COLD_VOL | 2 | 2 | 1.0000 | 0.7600 | 0.7500 | 0.6319 | 0.2821 | [0.2658, 0.2987] | [0.2658, 0.2987] | -0.07384 | - |
| 75_89 | RULE_WEAK_OPP | 3 | 3 | 0.6667 | 0.7667 | 0.7600 | 0.6988 | -0.1525 | [-1.0000, 0.2987] | [-1.0000, 0.2987] | -0.02206 | - |

### Model M_CREATIVE

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_70 | ALL_YES | 141 | 14 | 0.4184 | 0.3869 | 0.3793 | 0.3308 | 0.0284 | [-0.1730, 0.2141] | [-0.2212, 0.2712] | -0.00929 | 1.000 |
| 35_70 | POS_EDGE | 8 | 7 | 0.2500 | 0.3825 | 0.3750 | 0.4176 | -0.3789 | [-1.0000, 0.2987] | [-1.0000, 0.5038] | -0.00309 | - |
| 35_70 | TOP_EDGE_20 | 29 | 13 | 0.3793 | 0.3910 | 0.3834 | 0.4015 | -0.0772 | [-0.5011, 0.3334] | [-0.4792, 0.3107] | -0.00348 | 1.000 |
| 35_70 | TOP_EDGE_10 | 15 | 9 | 0.2000 | 0.3800 | 0.3723 | 0.4041 | -0.5000 | [-1.0000, 0.0734] | [-1.0000, 0.2821] | -0.00697 | - |
| 35_70 | RULE_COLD_VOL | 6 | 5 | 0.5000 | 0.3833 | 0.3758 | 0.3590 | 0.2397 | [-0.5935, 1.1008] | [-0.6865, 1.4752] | -0.01622 | - |
| 35_70 | RULE_WEAK_OPP | 7 | 6 | 0.4286 | 0.3771 | 0.3693 | 0.2649 | 0.0791 | [-1.0000, 0.9943] | [-1.0000, 0.9943] | -0.04876 | - |
| 75_89 | ALL_YES | 21 | 10 | 0.8571 | 0.7790 | 0.7719 | 0.7474 | 0.0740 | [-0.1442, 0.2470] | [-0.0959, 0.2115] | -0.00604 | 1.000 |
| 75_89 | TOP_EDGE_20 | 5 | 4 | 1.0000 | 0.7820 | 0.7760 | 0.7740 | 0.2500 | [0.2259, 0.2862] | [0.2259, 0.2862] | -0.00075 | - |
| 75_89 | TOP_EDGE_10 | 3 | 3 | 1.0000 | 0.7867 | 0.7817 | 0.7812 | 0.2448 | [0.1905, 0.2987] | [0.1905, 0.2987] | 0.00011 | - |
| 75_89 | RULE_COLD_VOL | 2 | 2 | 1.0000 | 0.7600 | 0.7500 | 0.7337 | 0.2821 | [0.2658, 0.2987] | [0.2658, 0.2987] | -0.00859 | - |
| 75_89 | RULE_WEAK_OPP | 3 | 3 | 0.6667 | 0.7667 | 0.7600 | 0.7275 | -0.1525 | [-1.0000, 0.2987] | [-1.0000, 0.2987] | -0.00163 | - |

### Model M_ALL

| Band | Arm | n | dates | hit | mean ask | mean fair | mean model | taker ROI ceil | ROI CI(gid) | ROI CI(date) | dBrier | q_bh ROI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|
| 35_70 | ALL_YES | 141 | 14 | 0.4184 | 0.3869 | 0.3793 | 0.3290 | 0.0284 | [-0.1702, 0.2204] | [-0.2207, 0.2807] | -0.01009 | 1.000 |
| 35_70 | POS_EDGE | 18 | 10 | 0.2222 | 0.3794 | 0.3722 | 0.4264 | -0.4437 | [-0.8667, 0.0527] | [-0.8198, -0.1304] | -0.00869 | - |
| 35_70 | TOP_EDGE_20 | 29 | 13 | 0.3448 | 0.3766 | 0.3693 | 0.4104 | -0.1304 | [-0.5876, 0.3687] | [-0.6564, 0.3457] | -0.00338 | 1.000 |
| 35_70 | TOP_EDGE_10 | 15 | 9 | 0.2667 | 0.3793 | 0.3723 | 0.4306 | -0.3322 | [-0.8428, 0.2659] | [-0.7922, 0.1789] | -0.00522 | - |
| 35_70 | RULE_COLD_VOL | 6 | 5 | 0.5000 | 0.3833 | 0.3758 | 0.3493 | 0.2397 | [-0.5918, 1.1008] | [-0.6845, 1.4752] | -0.02268 | - |
| 35_70 | RULE_WEAK_OPP | 7 | 6 | 0.4286 | 0.3771 | 0.3693 | 0.2604 | 0.0791 | [-1.0000, 0.9663] | [-1.0000, 0.9663] | -0.08555 | - |
| 75_89 | ALL_YES | 21 | 10 | 0.8571 | 0.7790 | 0.7719 | 0.6780 | 0.0740 | [-0.1407, 0.2481] | [-0.0894, 0.2392] | -0.04770 | 1.000 |
| 75_89 | POS_EDGE | 1 | 1 | 1.0000 | 0.7700 | 0.7650 | 0.8024 | 0.2658 | - | - | 0.01618 | - |
| 75_89 | TOP_EDGE_20 | 5 | 4 | 0.6000 | 0.7640 | 0.7550 | 0.7692 | -0.2347 | [-0.7487, 0.2853] | [-0.6764, 0.2903] | -0.00197 | - |
| 75_89 | TOP_EDGE_10 | 3 | 2 | 0.3333 | 0.7700 | 0.7650 | 0.7845 | -0.5781 | [-1.0000, 0.2658] | [-1.0000, -0.3750] | -0.00543 | - |
| 75_89 | RULE_COLD_VOL | 2 | 2 | 1.0000 | 0.7600 | 0.7500 | 0.6546 | 0.2821 | [0.2658, 0.2987] | [0.2658, 0.2987] | -0.05851 | - |
| 75_89 | RULE_WEAK_OPP | 3 | 3 | 0.6667 | 0.7667 | 0.7600 | 0.6897 | -0.1525 | [-1.0000, 0.2987] | [-1.0000, 0.2987] | -0.04752 | - |

## 5. Fill-conditional maker simulation (shadow_sim.parquet — diagnostic)

- Source `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded/absent; read-only cache used): NHL KXNHLPTS YES rows=282, tickers=282, gids=33, ET dates=6 (2026-12-08, 2026-12-09, 2026-12-11, 2026-12-16, 2026-12-17, 2026-12-21); too_short_15d=**True**.
- Fill rule: strict `min_side_ask_pretip <= L`; maker fee `ceil(0.0175*p*(1-p)*100)/100`; `E[y | fill]` and adverse selection priced.

| Band | Posting | Arm | n | n_fill | fill rate | y_all | y_fill | AS vs all (y_fill-y_all) | AS CI(gid) | maker ROI fill ceil | ROI CI(gid) | CI dates |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---|
| 35_70 | bid | ALL_YES | 34 | 4 | 0.118 | 0.4412 | 0.0000 | -0.4412 | [-0.6000, -0.2857] | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| 35_70 | bid | RULE_COLD_VOL | 3 | 0 | 0.000 | 0.6667 | - | - | - | - | - | - |
| 35_70 | bid | RULE_WEAK_OPP | 1 | 0 | 0.000 | 0.0000 | - | - | - | - | - | - |
| 35_70 | bid1c | ALL_YES | 34 | 11 | 0.324 | 0.4412 | 0.2727 | -0.1684 | [-0.3873, 0.0833] | -0.3007 | [-1.0000, 0.5152] | [-0.6845, 0.3333] |
| 35_70 | bid1c | RULE_COLD_VOL | 3 | 1 | 0.333 | 0.6667 | 0.0000 | -0.6667 | [-0.6667, 0.0000] | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] |
| 35_70 | bid1c | RULE_WEAK_OPP | 1 | 0 | 0.000 | 0.0000 | - | - | - | - | - | - |
| 75_89 | bid | ALL_YES | 8 | 1 | 0.125 | 0.8750 | 1.0000 | 0.1250 | [0.0000, 0.4286] | 0.3158 | [0.3158, 0.3158] | [0.3158, 0.3158] |
| 75_89 | bid | RULE_COLD_VOL | 1 | 0 | 0.000 | 1.0000 | - | - | - | - | - | - |
| 75_89 | bid | RULE_WEAK_OPP | 1 | 0 | 0.000 | 0.0000 | - | - | - | - | - | - |
| 75_89 | bid1c | ALL_YES | 8 | 2 | 0.250 | 0.8750 | 1.0000 | 0.1250 | [0.0000, 0.3911] | 0.2821 | [0.2500, 0.3158] | [0.2500, 0.3158] |
| 75_89 | bid1c | RULE_COLD_VOL | 1 | 0 | 0.000 | 1.0000 | - | - | - | - | - | - |
| 75_89 | bid1c | RULE_WEAK_OPP | 1 | 0 | 0.000 | 0.0000 | - | - | - | - | - | - |

## 6. Multiplicity, gates & verdict

- Formal tests=145, BH q<=0.05 (gid)=0, BH q<=0.05 (date)=0, Holm<=0.05 (gid)=0, Holm<=0.05 (date)=0; B=2000 gid/ET-date clustered.
- **EDGE gate -> FAIL**: needs F1 & F2 OOS beat B1_market_close (Brier+log-loss, clustered CI, BH q<=0.05) AND positive net-of-fee real-ask taker or fill-conditional maker ROI on 15+ ET dates Dec-2026 F3; edge_hits=0; F3 coverage gate=True.
- **DEPLOYABLE FIX gate -> FAIL**: strictly beats B1_market_close on F1 & F2 OOS Brier/log-loss (or fill-conditional AS reduction) with BH q<=0.05; deployable_hits=0, maker_as_hits=0.
- **Verdict: NO EDGE**.

## 7. Frozen evaluator + blind recompute

- Primary row variant: `FBQ495_PRIMARY_F3_OOS` (141 rows, 14 dates).
- frozen_evaluator: `{"n": 141, "n_priced": 141, "hit_rate": 0.41844, "roi_pre_fee": 0.094704, "roi_post_fee": 0.043844, "p_value_roi_post_fee_le0": 0.318841, "brier_model": 0.248996, "brier_market": 0.246533, "brier_skill_vs_market": -0.00999, "log_loss": 0.693875}`
- blind_recompute: `{"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 141, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-21)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 141, "claimed": 141.0, "units": "count", "recomputed": 141, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.41844, "claimed": 0.41844, "units": "fraction", "recomputed": 0.41844, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": 0.043844, "claimed": 0.043844, "units": "fraction", "recomputed": 0.043844, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "br`

## 8. Guardrail audit

- `translated_main_fair` / synthetic-ask rows used: **0**; historical asks are real-vig sportsbook decimal odds, fair is de-vigged consensus; F3 asks are real Kalshi asks.
- ET `slate_date` joins everywhere (UTC -> America/New_York); Nov 28-29 excluded; full multi-date Dec-2026 F3 audited from quote_time_log + results.jsonl; KXNHLSOG absent from F3 store (disclosed); KXNHLPTS 14 ET dates (<15) so EDGE date gate fails.
- Maker simulation runs `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with strict min ask<=L fill rule and B=2000 gid/date clustered bootstrap; shadow cache covers 6 ET dates (<15), diagnostic only; no maker ROI/EDGE claim without it.
- Read-only derived parquet/pkl/json only; no SQLite opened (odds_hist.db / shadow_quotes.db not opened; master.db/pm.db/snapshots.db/WAL/SHM untouched); no live wiring/API/secrets/bets/git push; temp prediction CSV deleted after frozen evaluator.

## 9. Artifacts & limitations

- Script: `research/freebuff_runs/fbq495_nhl_adv_stats_shot_attempt_xgf_sog_alt_rungs.py`
- Metrics: `research/freebuff_runs/fbq495_nhl_adv_stats_shot_attempt_xgf_sog_alt_rungs.json`
- Report: `research/freebuff_runs/fbq495_nhl_adv_stats_shot_attempt_xgf_sog_alt_rungs.md`
- Limitations: (1) local advanced PBP/Corsi fields for 2026-27 stop at 2026-10-20, so F3 Corsi/Fenwick coverage is low/imputed; (2) KXNHLSOG has no F3 series/quotes/results, so SOG is tested only in F1/F2; (3) historical 75-89c YES contracts are very sparse (n<20 per fold/stat), so 75-89c formal power exists only on F3 (n=21 YES legs for ALL_YES; sub-arms n<20); (4) `fs_nhl_base.parquet` absent; canonical `fs_nhl_dataset.parquet` + `fs_nhl_contracts_features.parquet` used; (5) maker shadow cache covers 6 ET dates only.
