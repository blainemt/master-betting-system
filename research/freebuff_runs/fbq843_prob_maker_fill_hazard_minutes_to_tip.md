# FBQ-843 — Passive-Fill Hazard vs Minutes-to-Tip and Spread, and Fill-Conditional Hit

**Verdict:** **INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False).  
**Confidence:** medium.  
**Strongest counterargument first:** fill time is unobservable. At the ~30-minute snapshot cadence only 24 of 9989 entries (0.24%) have an observed crossing, and only 23 of 1260 fills (1.8%) have an observed fill snapshot. So the proposed time-varying hazard vs minutes-to-tip cannot be identified. The fixed test window has 5 ET dates (gate requires >=15), and maker ROI is proxy-only because `research/strategy_lab/shadow_quotes.db` is 0 bytes.

## 1. Data and fixed split
- `shadow_sim.parquet`: 9,989 rows, dates ['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']; train 2026-12-08..2026-12-12 (4,809 rows, 5 dates), test 2026-12-13..2026-12-21 (5,180 rows, 5 dates). No Nov 28-29 rows (0).
- Sports: {'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}. Fill rate at bid L: 0.1261; at raw bid+1c: 0.6693; base hit rate 0.5057.
- `kalshi_pregame_snapshots.parquet`: 3,028,906 rows. `shadow_quotes.db`: 0 bytes (proxy-only maker results).
- Guardrails: real Kalshi bids/asks only (no translated_main_fair synthetic zero-vig rows); ET slate_date from shadow_sim; all maker ROI is proxy-only; no F3 full-coverage claim (shadow_sim has 10 ET dates, below the 15-date F3 gate).

## 2. Snapshot cadence and fill-time identifiability
- Distinct snapshot ids: 523, range 20261203T0610Z..20261226T1700Z. Intervals (min): p25=30.0, median=30.0, p75=37.5; share 20-40 min = 95.0%.
- Entries with >=1 post-entry pre-tip snapshot: 311/9989; fill rows with a post snapshot: 67/1260.
- Observed crossings (first snapshot after entry with ask <= L): 24 entries (train 11, test 13); observed fills: 23 (train 11, test 12).
- Observed-crossing subset: 23 fills, hit rate among fills 0.391; fill proxy minutes-to-tip median 36.67. Too few events to fit a time-varying hazard; no hazard-vs-minutes-to-tip claim is made.

## 3. Hazard model (single interval entry->tip; fill time unobservable)
Because fill time is unobserved, the estimated model is a discrete cumulative-hazard (logistic) model for P(fill by tip). It cannot separate early vs late fills. Two new local box-score candidate variables were built strictly before slate_date (feature discovery):
- `player_rest_days` (days since player's prior box game): coverage 55.6%.
- `player_form_delta` (trailing-5 prior-game stat mean minus prior season mean): coverage 55.1%.

| Model | Test AUC | Test Brier | Test log-loss |
|---|---:|---:|---:|
| M0_base | 0.7009 | 0.10615 | 0.35821 |
| M1_plus_edge_mid | 0.7019 | 0.10598 | 0.35774 |
| M2_plus_box_features | 0.6999 | 0.10617 | 0.35851 |
| M3_full | 0.7007 | 0.10600 | 0.35801 |

- M1_plus_edge_mid vs M0: delta Brier -0.00017 CI [-0.0004874730367831551, 0.00014243653915168062], delta log-loss -0.00047 CI [-0.0014985792879497477, 0.0006454874238894409] (game-clustered).
- M2_plus_box_features vs M0: delta Brier +0.00002 CI [-0.00019131378364129736, 0.00024490061494373606], delta log-loss +0.00030 CI [-0.0007642147642488885, 0.0013480291190508464] (game-clustered).
- M3_full vs M0: delta Brier -0.00015 CI [-0.000558784659777015, 0.0002479385766063703], delta log-loss -0.00020 CI [-0.0017963013759668442, 0.0014505004368162106] (game-clustered).

## 4. E[hit | fill] by time bucket (proxy: entry minutes_to_tip; fill time unobserved)
| Split | Entry mtp bucket | n | n_fill | fill_rate | hit_fill | hit_all | adverse | ROI maker fill |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Test | 0-20 | 1212 | 140 | 0.116 | 0.457 | 0.501 | -0.044 | -0.1549 |
| Test | 20-25 | 2408 | 339 | 0.141 | 0.566 | 0.504 | +0.062 | +0.0364 |
| Test | 25-30 | 1313 | 131 | 0.100 | 0.527 | 0.500 | +0.027 | +0.0392 |
| Test | 45-90 | 218 | 44 | 0.202 | 0.523 | 0.532 | -0.009 | -0.0589 |
| Test | 90+ | 29 | 7 | 0.241 | 0.286 | 0.483 | -0.197 | -0.4048 |
| All | 0-20 | 3282 | 353 | 0.108 | 0.504 | 0.506 | -0.002 | -0.0913 |
| All | 20-25 | 4161 | 568 | 0.137 | 0.549 | 0.503 | +0.046 | +0.0483 |
| All | 25-30 | 2177 | 264 | 0.121 | 0.519 | 0.502 | +0.017 | +0.0115 |
| All | 45-90 | 298 | 55 | 0.185 | 0.527 | 0.544 | -0.016 | -0.0906 |
| All | 90+ | 71 | 20 | 0.282 | 0.400 | 0.577 | -0.177 | -0.1753 |

| Split | Spread bucket | n | n_fill | fill_rate | hit_fill | hit_all | adverse | ROI maker fill |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Test | 1c | 2553 | 510 | 0.200 | 0.529 | 0.505 | +0.025 | +0.0066 |
| Test | 2c | 1616 | 108 | 0.067 | 0.611 | 0.505 | +0.106 | +0.0152 |
| Test | 3c | 633 | 31 | 0.049 | 0.323 | 0.504 | -0.181 | -0.3399 |
| Test | 4-5c | 378 | 12 | 0.032 | 0.333 | 0.487 | -0.153 | -0.4126 |
| All | 1c | 5320 | 1025 | 0.193 | 0.531 | 0.504 | +0.027 | +0.0129 |
| All | 2c | 2865 | 176 | 0.061 | 0.568 | 0.507 | +0.061 | -0.0270 |
| All | 3c | 1187 | 38 | 0.032 | 0.368 | 0.514 | -0.145 | -0.2616 |
| All | 4-5c | 617 | 21 | 0.034 | 0.286 | 0.498 | -0.212 | -0.4881 |

## 5. OOS time-gated rule cells (test Dec 13-21) with price-matched placebo and BH/Holm
ROI is dollar-weighted fee-adjusted ROI = sum(hit - cost)/sum(cost) with exact Kalshi maker ceil fee (0.0175 rate) at passive bid L; taker fee sensitivity and fee-0 sensitivity are in the JSON.
| Cell | n | dates | hit | ROI maker | CI gid | CI date | BH q gid | Holm gid | Placebo ROI | Diff vs placebo |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|
| static_bid_L | 661 | 5 | 0.530 | -0.0146 | [-0.0807, +0.0501] | [-0.0823, +0.0647] | +0.8074 | +1.0000 | -0.0131 | -0.0015 |
| static_bid_plus1c_raw | 3321 | 5 | 0.499 | -0.0137 | [-0.0297, +0.0010] | [-0.0235, -0.0029] | +0.9655 | +1.0000 | -0.0233 | +0.0095 |
| time_gate_mtp_ge25_bidL | 182 | 5 | 0.516 | -0.0021 | [-0.1268, +0.1459] | [-0.0980, +0.2515] | +0.7659 | +1.0000 | -0.0153 | +0.0132 |
| time_gate_mtp_ge30_bidL | 51 | 5 | 0.490 | -0.1007 | [-0.2398, +0.0809] | [-0.2000, -0.0291] | +0.9529 | +1.0000 | +0.0006 | -0.1013 |
| time_gate_mtp_ge60_bidL | 10 | 3 | 0.400 | -0.1379 | [-0.8028, +0.6018] | [-1.0000, +0.1152] | +0.8074 | +1.0000 | +0.2313 | -0.3692 |
| spread_gate_le2c_bidL | 618 | 5 | 0.544 | +0.0083 | [-0.0611, +0.0729] | [-0.0656, +0.0818] | +0.7659 | +1.0000 | -0.0190 | +0.0273 |
| spread_gate_le1c_bidL | 510 | 5 | 0.529 | +0.0066 | [-0.0784, +0.0822] | [-0.0906, +0.0939] | +0.7659 | +1.0000 | -0.0235 | +0.0302 |
| hazard_gate_p75_bidL | 300 | 5 | 0.577 | +0.0438 | [-0.0520, +0.1332] | [-0.0532, +0.1360] | +0.7659 | +1.0000 | -0.0191 | +0.0629 |
| newvar_gate_edge_mid_pos_bidL | 250 | 5 | 0.536 | +0.0344 | [-0.0799, +0.1487] | [-0.0585, +0.1358] | +0.7659 | +1.0000 | -0.0247 | +0.0591 |
| newvar_gate_edge_pos_tight_bidL | 194 | 5 | 0.557 | +0.0698 | [-0.0591, +0.1929] | [-0.0615, +0.2105] | +0.7659 | +1.0000 | -0.0213 | +0.0911 |
| newvar_gate_rest_le1_bidL | 31 | 3 | 0.548 | +0.0180 | [-0.1041, +0.1494] | [-0.0323, +0.4085] | +0.7659 | +1.0000 | +0.0320 | -0.0140 |
| newvar_gate_rest_ge3_bidL | 187 | 5 | 0.545 | +0.0009 | [-0.1059, +0.0893] | [-0.0494, +0.0597] | +0.7659 | +1.0000 | -0.0265 | +0.0273 |
| newvar_gate_form_pos_bidL | 191 | 5 | 0.555 | -0.0046 | [-0.1174, +0.0893] | [-0.1940, +0.1148] | +0.7659 | +1.0000 | -0.0165 | +0.0119 |

Time-gated cells vs static bid L (paired cluster bootstrap on the test fill pool):
| Cell | ROI gated | ROI static | Diff | CI gid | CI date |
|---|---:|---:|---:|---|---|
| time_gate_mtp_ge25_bidL | -0.0021 | -0.0146 | +0.0125 | [-0.0914, +0.1293] | [-0.0215, +0.1694] |
| time_gate_mtp_ge30_bidL | -0.1007 | -0.0146 | -0.0861 | [-0.2221, +0.0851] | [-0.1660, -0.0418] |
| time_gate_mtp_ge60_bidL | -0.1379 | -0.0146 | -0.1233 | [-0.9688, +0.7292] | [-1.0156, +0.0914] |

Train context (not used for OOS claims):
| Cell | n | dates | hit | ROI maker | CI gid | CI date |
|---|---:|---:|---:|---:|---|---|
| static_bid_L | 599 | 5 | 0.524 | -0.0042 | [-0.0826, +0.0719] | [-0.0205, +0.0173] |
| time_gate_mtp_ge30_bidL | 24 | 5 | 0.500 | -0.1298 | [-0.3736, +0.1451] | [-0.2832, +0.0230] |
| spread_gate_le2c_bidL | 583 | 5 | 0.528 | +0.0045 | [-0.0768, +0.0858] | [-0.0144, +0.0273] |
| newvar_gate_edge_mid_pos_bidL | 247 | 5 | 0.555 | -0.0000 | [-0.1082, +0.1160] | [-0.0581, +0.0640] |

## 6. Required FBQ-400 maker_fill_simulator.py run (proxy only)
Run on `xres042_work/inputs/shadow_sim.parquet` via `fbq732_work/maker_fill_simulator.py` (`standardize_shadow_cache` + `cell_stats`, B=1000, seed=843). The nominal `research/freebuff_runs/maker_fill_simulator.py` and `fbq404_work/shadow_sim.parquet` paths do not exist in this workspace; the reusable FBQ-400 simulator copy and the current shadow_sim input were used. Proxy-only because `shadow_quotes.db` is 0 bytes; no maker-ROI claim.
| Variant | n_fill | fill_rate | E[y|fill] | E[y] | adverse | ROI fill maker ceil | CI gid | CI date |
|---|---:|---:|---:|---:|---:|---:|---|---|
| bid | 1260 | 0.1261 | 0.5270 | 0.5057 | +0.0213 | -0.0097 | [-0.0609, +0.0401] | [-0.0475, +0.0314] |
| bid1c_passive_cap | 2508 | 0.2511 | 0.5104 | 0.5057 | +0.0047 | -0.0178 | [-0.0523, +0.0159] | [-0.0454, +0.0122] |
| mid_passive_cap | 2613 | 0.2616 | 0.5086 | 0.5057 | +0.0030 | -0.0224 | [-0.0551, +0.0094] | [-0.0498, +0.0060] |

## 7. Model vs market calibration (OOS test, rows with model_p)
n = 4852.
| Probability | Brier | Log-loss |
|---|---:|---:|
| model_p | 0.15962 | 0.49632 |
| kalshi_mid | 0.14722 | 0.45826 |
| kalshi_ask | 0.14733 | 0.45868 |
| kalshi_bid | 0.14731 | 0.45866 |

- model_p - kalshi_mid Brier: +0.01240 CI [0.005616174308306743, 0.02013710311035526] (negative would favour model).
- model_p - kalshi_mid log-loss: +0.03806 CI [0.017267800983696454, 0.060917265931751154].
- B1_market_close: not_available_for_shadow_universe (shadow_sim is 61.1% NBA/NHL player props (no book close in batch19 book files) and 38.9% NCAAB game/spread/total (no Kalshi->book team-code mapping in local batch19 data).).

## 8. Gate, verdict and limits
- EDGE gate: n_test_dates=5 (<15 required); any OOS cell passes full ROI/CI/BH/Holm gate: False; model beats Kalshi mid on Brier: False; B1_market_close available: False; maker results proxy-only: True.
- Best OOS cell with n>=50: newvar_gate_edge_pos_tight_bidL ROI +0.0698, CI gid [-0.0591, +0.1929], CI date [-0.0615, +0.2105].
- **Identifiability limits:** (1) snapshots are ~30-min cadence and only 24/9,989 entries have an observed crossing, so fill time and time-varying hazard are unidentifiable; (2) test window is 5 ET dates; (3) maker ROI is proxy-only (shadow_quotes.db is 0 bytes); (4) `model_p` does not beat Kalshi mid/ask on Brier/log-loss and B1_market_close is unavailable for the shadow universe.
- **Verdict:** **INCONCLUSIVE** for the time-varying fill-hazard / time-gated maker hypothesis; no EDGE and no DEPLOYABLE FIX claim.

