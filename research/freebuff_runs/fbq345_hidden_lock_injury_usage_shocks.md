# FBQ-345: Hidden Lock Detector #2 -- Injury/Inactive/Scratch -> Role, Minutes & Usage Redistribution Shocks in 35-65c Legs

- **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)
- **Generated:** 2026-12-23 13:53:02
- **Scope:** Research only. Read-only inputs. No bets, trading APIs, database writes, live models, or secrets. All outputs under `research/freebuff_runs/`.

## 1. Data, coverage and hard-guardrail audit

- Historical panels: NBA box=79105 lines=73943; NFL box=54476 lines=41038; NHL box=161297 lines=14298.
- Shock beneficiary player-games: NBA=42583 (shock=9687), NFL=8013 (shock=1772), NHL=51468 (shock=4326).
- 35-65c shock line rows (historical): NBA=10650, NFL=5273, NHL=526.
- **Verified OUT timestamps:** official NBA / ESPN injury events exist only from 2026-12-08. Historical OUT trigger is an **absence proxy**: a team top-2 prior-usage recent starter (NBA min>=22, NFL touches>=4.5, NHL TOI>=12) absent from the full box/active panel. This is not an official injury label and can include rest, suspension, or panel gaps.
- **Ask proxy:** historical legs use closing no-vig consensus over probability (sportsbook proxy, not executable Kalshi ask). **DNP exclusion:** lines are joined to full box/active panels; absent/DNP players are excluded.
- **NCAAB:** excluded. No historical NCAAB player-prop lines (only game total/spread/moneyline in ncaab_legs.parquet); all ESPN NCAAB injury snapshots are empty; no structured NCAAB injury timestamps. Excluded.
- **Dec-2026 E3 real-ask ladder audit:** {"ladder_rows_read": 369962, "news_out_status_rows": 5108, "trigger_groups": 583, "trigger_groups_verified_high_usage": 68, "legs_matched_beneficiary": 4400, "legs_excluded_dnp_or_missing": 3421, "quotes_rows": 118533, "legs_with_pre_quote": 1440, "legs_with_post_quote": 4400, "legs_with_close_quote": 4400, "pre_rows_band_spread05": 321, "post_rows_band_spread05": 970, "close_rows_band_spread05": 1091, "pre_rows_band_spread06": 332, "post_rows_band_spread06": 999, "close_rows_band_spread06": 1095, "paired_pre_post_spread05": 310}
- **Dec-2026 forward real-ask audit:** {"raw_legs": 59814, "after_band_yes": 112, "after_dnp_exclusion": 34, "verified_out_events": 50, "trigger_groups": 19, "trigger_groups_verified_high_usage": 0, "legs_matched_beneficiary": 0, "legs_excluded_dnp_or_missing": 1}
- **CoS-058 guardrails:** spread<=0.05 primary / <=0.06 sensitivity enforced on E3 real Kalshi quotes; DNP scalar settlements excluded via box scores; no DraftKings retail triggers (triggers are verified OUT news/absence only). `real_kalshi_combos` Dec legs had 0 asks in 35-65c.

## 2. Fixed chronological walk-forward folds

| Fold | Train seasons | Test seasons | Train rows | Test rows | gid overlap | Chronology | Test dates |
|---|---|---|---:|---:|---:|---|---|
| F1 | {"nba": ["2023-24"], "nfl": ["2023"], "nhl": ["2023-24"]} | {"nba": ["2024-25"], "nfl": ["2024"], "nhl": ["2024-25"]} | 26127 | 27117 | 0 | True | ['2024-09-29', '2025-04-17'] |
| F2 | {"nba": ["2023-24", "2024-25"], "nfl": ["2023", "2024"], "nhl": ["2023-24", "2024-25"]} | {"nba": ["2025-26"], "nfl": ["2025"], "nhl": ["2025-26"]} | 53244 | 27885 | 0 | True | ['2025-09-28', '2026-04-16'] |
| F3 | {"nhl": ["2023-24", "2024-25", "2025-26"]} | {"nhl": ["2026-27"]} | 4333 | 1546 | 0 | True | ['2026-10-07', '2026-10-20'] |

All folds exclude Nov 28-29 and have zero gid overlap. F3 is NHL 2026-27 YTD (only NHL has 2026-27 historical prop lines through 2026-10-20); NBA/NFL 2026-27 are covered by the zero-refit Dec-2026 real-ask checks.

## 3. Historical OOS results (side-by-side calibration + ROI)

`ask` is the market/ask proxy; `model_p` is LightGBM + Venn-Abers; ROI uses exact taker fee ceil(0.07*p*(1-p)*100)/100. CIs are 95% percentile bootstrap (B=1000) clustered by game (gid) and date. `r-a`=realized-ask, `r-m`=realized-model_p, `dBrier`=model-market, `dLL`=model-market.

| Fold | Sport | Variant | n | mean ask | mean model_p | realized hit | realized-ask | realized-model_p | ROI taker [date CI] | ROI maker | dBrier [date CI] | dLL | q(BH) min |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---:|
| F1 | nba | all_beneficiary | 3914 | 0.495 | 0.472 | 0.483 | -0.012 | +0.011 | -0.062 [-0.095,-0.028] | -0.043 | +0.0020 [+0.0006,+0.0034] | +0.0040 | 0.00674 |
| F1 | nba | jump_selected | 119 | 0.490 | 0.483 | 0.462 | -0.028 | -0.021 | -0.093 [-0.288,+0.123] | -0.075 | -0.0025 [-0.0169,+0.0254] | -0.0024 | 0.609 |
| F1 | nba | model_selected | 573 | 0.485 | 0.531 | 0.450 | -0.034 | -0.081 | -0.108 [-0.202,-0.009] | -0.090 | +0.0070 [+0.0013,+0.0127] | +0.0151 | 0.00674 |
| F1 | nfl | all_beneficiary | 2017 | 0.501 | 0.476 | 0.503 | +0.002 | +0.027 | -0.035 [-0.116,+0.047] | -0.016 | +0.0083 [+0.0006,+0.0167] | +0.0185 | 0.082 |
| F1 | nfl | model_selected | 558 | 0.498 | 0.579 | 0.525 | +0.027 | -0.054 | +0.013 [-0.122,+0.135] | +0.033 | +0.0040 [-0.0077,+0.0176] | +0.0103 | 0.219 |
| F1 | nhl | all_beneficiary | 141 | 0.504 | 0.450 | 0.482 | -0.022 | +0.032 | -0.080 [-0.223,+0.058] | -0.062 | +0.0020 [-0.0072,+0.0102] | +0.0043 | 0.52 |
| F1 | nhl | model_selected | 2 | 0.410 | 0.439 | 1.000 | +0.590 | +0.561 | +1.325 [+1.325,+1.325] | +1.381 | -0.0334 [-0.0334,-0.0334] | -0.0691 | 0.00674 |
| F1 | POOLED | all_beneficiary | 6072 | 0.497 | 0.473 | 0.490 | -0.008 | +0.016 | -0.053 [-0.087,-0.021] | -0.035 | +0.0041 [+0.0010,+0.0070] | +0.0089 | 0.00674 |
| F1 | POOLED | jump_selected | 119 | 0.490 | 0.483 | 0.462 | -0.028 | -0.021 | -0.093 [-0.288,+0.123] | -0.075 | -0.0025 [-0.0169,+0.0254] | -0.0024 | 0.609 |
| F1 | POOLED | model_selected | 1133 | 0.491 | 0.555 | 0.488 | -0.003 | -0.067 | -0.045 [-0.124,+0.037] | -0.026 | +0.0055 [-0.0011,+0.0122] | +0.0126 | 0.0115 |
| F2 | nba | all_beneficiary | 3277 | 0.495 | 0.477 | 0.457 | -0.038 | -0.020 | -0.112 [-0.147,-0.076] | -0.095 | -0.0003 [-0.0018,+0.0011] | -0.0006 | 0.00674 |
| F2 | nba | jump_selected | 28 | 0.480 | 0.459 | 0.179 | -0.301 | -0.281 | -0.643 [-0.795,-0.517] | -0.635 | -0.0240 [-0.0488,-0.0090] | -0.0483 | 0.00674 |
| F2 | nba | model_selected | 348 | 0.514 | 0.554 | 0.454 | -0.059 | -0.100 | -0.149 [-0.249,-0.052] | -0.133 | +0.0073 [+0.0025,+0.0119] | +0.0151 | 0.00674 |
| F2 | nfl | all_beneficiary | 2029 | 0.499 | 0.508 | 0.473 | -0.027 | -0.035 | -0.090 [-0.161,-0.028] | -0.072 | +0.0082 [+0.0002,+0.0153] | +0.0177 | 0.0208 |
| F2 | nfl | jump_selected | 8 | 0.483 | 0.609 | 1.000 | +0.517 | +0.391 | +0.987 [+0.987,+0.987] | +1.027 | -0.1125 [-0.1125,-0.1125] | -0.2293 | 0.00674 |
| F2 | nfl | model_selected | 856 | 0.501 | 0.591 | 0.456 | -0.045 | -0.135 | -0.125 [-0.230,-0.015] | -0.108 | +0.0184 [+0.0046,+0.0330] | +0.0388 | 0.00674 |
| F2 | nhl | all_beneficiary | 133 | 0.510 | 0.487 | 0.541 | +0.031 | +0.055 | +0.021 [-0.165,+0.207] | +0.041 | +0.0022 [-0.0067,+0.0111] | +0.0041 | 0.548 |
| F2 | nhl | jump_selected | 5 | 0.495 | 0.457 | 0.600 | +0.105 | +0.143 | +0.166 [+0.166,+0.166] | +0.189 | +0.0101 [+0.0101,+0.0101] | +0.0196 | 0.00674 |
| F2 | nhl | model_selected | 13 | 0.547 | 0.581 | 0.538 | -0.009 | -0.042 | -0.051 [-0.541,+0.347] | -0.034 | -0.0012 [-0.0162,+0.0184] | -0.0031 | 0.863 |
| F2 | POOLED | all_beneficiary | 5439 | 0.497 | 0.489 | 0.465 | -0.032 | -0.024 | -0.101 [-0.138,-0.066] | -0.083 | +0.0029 [-0.0003,+0.0061] | +0.0063 | 0.00674 |
| F2 | POOLED | jump_selected | 41 | 0.482 | 0.488 | 0.390 | -0.092 | -0.098 | -0.223 [-0.677,+0.330] | -0.207 | -0.0371 [-0.0745,-0.0083] | -0.0753 | 0.00674 |
| F2 | POOLED | model_selected | 1217 | 0.505 | 0.580 | 0.456 | -0.049 | -0.124 | -0.131 [-0.215,-0.045] | -0.114 | +0.0150 [+0.0033,+0.0260] | +0.0316 | 0.00674 |
| F3 | nhl | all_beneficiary | 159 | 0.494 | 0.445 | 0.553 | +0.059 | +0.108 | +0.077 [-0.139,+0.301] | +0.098 | +0.0186 [+0.0025,+0.0358] | +0.0389 | 0.0115 |
| F3 | nhl | model_selected | 27 | 0.410 | 0.465 | 0.370 | -0.040 | -0.094 | -0.139 [-0.584,+0.074] | -0.119 | +0.0109 [-0.0029,+0.0393] | +0.0246 | 0.171 |
| F3 | POOLED | all_beneficiary | 159 | 0.494 | 0.445 | 0.553 | +0.059 | +0.108 | +0.077 [-0.139,+0.301] | +0.098 | +0.0186 [+0.0025,+0.0358] | +0.0389 | 0.0115 |
| F3 | POOLED | model_selected | 27 | 0.410 | 0.465 | 0.370 | -0.040 | -0.094 | -0.139 [-0.584,+0.074] | -0.119 | +0.0109 [-0.0029,+0.0393] | +0.0246 | 0.171 |

## 4. Dec-2026 real-ask pre-reprice vs post-reprice timing split (E3 Kalshi ladder)

Pre-reprice = last quote in the 6h window before the news OUT timestamp; post-reprice = first quote after the news OUT timestamp (before tip); closing = last quote before tip. Only legs with yes_ask in [0.35,0.65] and bid-ask spread <=0.05 are scored. Paired pre/post summary: `{"n": 310, "n_games": 29, "mean_ask_pre": 0.4952903225806452, "mean_ask_post": 0.497, "mean_ask_delta": 0.0017096774193548373, "realized_hit_rate": 0.4870967741935484, "realized_minus_ask_pre": -0.008193548387096766, "realized_minus_ask_post": -0.00990322580645161, "share_ask_increased": 0.14838709677419354, "ask_delta_ci_date": [-0.001343456766798917, 0.006077276439362999], "ask_delta_ci_gid": [-0.0011309095452273871, 0.005715116279069765]}`.

| Panel | Sport | Variant | n | mean ask | mean model_p | realized hit | realized-ask | realized-model_p | ROI taker [date CI] | dBrier | dLL |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| DEC_E3_PRE | nba | all_beneficiary | 304 | 0.495 | 0.475 | 0.470 | -0.024 | -0.005 | -0.086 [-0.229,+0.054] | +0.0004 | +0.0008 |
| DEC_E3_PRE | nba | model_selected | 25 | 0.477 | 0.516 | 0.600 | +0.123 | +0.084 | +0.208 [-0.237,+0.656] | -0.0080 | -0.0169 |
| DEC_E3_PRE | nhl | all_beneficiary | 17 | 0.525 | 0.487 | 0.706 | +0.181 | +0.219 | +0.296 [+0.019,+0.548] | +0.0162 | +0.0331 |
| DEC_E3_PRE | POOLED | all_beneficiary | 321 | 0.496 | 0.476 | 0.483 | -0.014 | +0.007 | -0.065 [-0.205,+0.061] | +0.0012 | +0.0026 |
| DEC_E3_PRE | POOLED | model_selected | 25 | 0.477 | 0.516 | 0.600 | +0.123 | +0.084 | +0.208 [-0.237,+0.656] | -0.0080 | -0.0169 |
| DEC_E3_POST | nba | all_beneficiary | 553 | 0.498 | 0.477 | 0.474 | -0.024 | -0.003 | -0.085 [-0.217,+0.050] | +0.0015 | +0.0041 |
| DEC_E3_POST | nba | model_selected | 38 | 0.473 | 0.521 | 0.526 | +0.053 | +0.006 | +0.067 [-0.233,+0.339] | +0.0021 | +0.0126 |
| DEC_E3_POST | nfl | all_beneficiary | 400 | 0.495 | 0.476 | 0.515 | +0.020 | +0.039 | +0.001 [-0.212,+0.241] | +0.0034 | +0.0077 |
| DEC_E3_POST | nfl | model_selected | 83 | 0.494 | 0.576 | 0.602 | +0.109 | +0.027 | +0.173 [-0.096,+0.483] | -0.0153 | -0.0393 |
| DEC_E3_POST | nhl | all_beneficiary | 17 | 0.522 | 0.487 | 0.706 | +0.184 | +0.219 | +0.303 [+0.026,+0.554] | +0.0171 | +0.0348 |
| DEC_E3_POST | POOLED | all_beneficiary | 970 | 0.497 | 0.477 | 0.495 | -0.002 | +0.018 | -0.043 [-0.162,+0.085] | +0.0026 | +0.0061 |
| DEC_E3_POST | POOLED | model_selected | 121 | 0.487 | 0.558 | 0.579 | +0.091 | +0.020 | +0.140 [-0.076,+0.343] | -0.0099 | -0.0230 |
| DEC_E3_CLOSE | nba | all_beneficiary | 638 | 0.500 | 0.478 | 0.480 | -0.020 | +0.002 | -0.077 [-0.199,+0.048] | +0.0028 | +0.0070 |
| DEC_E3_CLOSE | nba | model_selected | 40 | 0.490 | 0.539 | 0.450 | -0.040 | -0.089 | -0.118 [-0.500,+0.303] | +0.0210 | +0.0555 |
| DEC_E3_CLOSE | nfl | all_beneficiary | 436 | 0.497 | 0.480 | 0.516 | +0.019 | +0.036 | -0.003 [-0.230,+0.233] | +0.0064 | +0.0150 |
| DEC_E3_CLOSE | nfl | model_selected | 106 | 0.501 | 0.572 | 0.547 | +0.046 | -0.025 | +0.051 [-0.258,+0.309] | -0.0061 | -0.0159 |
| DEC_E3_CLOSE | nhl | all_beneficiary | 17 | 0.519 | 0.476 | 0.706 | +0.186 | +0.230 | +0.309 [+0.024,+0.571] | +0.0187 | +0.0384 |
| DEC_E3_CLOSE | POOLED | all_beneficiary | 1091 | 0.499 | 0.478 | 0.498 | -0.002 | +0.019 | -0.041 [-0.156,+0.081] | +0.0045 | +0.0107 |
| DEC_E3_CLOSE | POOLED | model_selected | 146 | 0.498 | 0.563 | 0.521 | +0.023 | -0.042 | +0.005 [-0.233,+0.228] | +0.0013 | +0.0037 |

## 5. Dec-2026 real-ask forward check (fs_parlay_forward_legs + verified injury events)

| Panel | Sport | Variant | n | mean ask | mean model_p | realized hit | realized-ask | realized-model_p | ROI taker [date CI] | dBrier | dLL |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|
| DEC_FORWARD | -- | -- | 0 | -- | -- | -- | -- | -- | -- | -- | -- |

No Dec-2026 forward legs survived the verified high-usage OUT + beneficiary + 35-65c filter; audit in Section 1.

## 6. Multiplicity, pass/fail gate and verdict

- Family tests (historical + Dec, all metrics x game/date clusters): 540; BH q<=0.05: 118; Holm p<=0.05: 0; min BH q=0.006743256743256744; min Holm p=0.5394605394605395.
- EDGE cells passing F1+F2 replicated positive date-CI ROI + BH q<=0.05 + non-negative Dec real asks: 0.
- DEPLOYABLE FIX cells (dBrier<0 and dLL<0 with both clustered CIs <0 in both F1 and F2): 0.
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

## 7. Limitations and counterarguments

- Historical OUT trigger is an absence proxy, not an official injury event (official/ESPN events only exist from 2026-12-08).
- Historical ask proxy is closing no-vig sportsbook consensus, not executable Kalshi ask; historical ROI is a proxy ROI.
- Strict spread<=0.05 filter is only measurable on E3 Kalshi ladder quotes (Oct21-Dec8); fs_parlay_forward_legs stores ask==fair and no spread.
- E3 news timestamps are snapshot detection times (up to ~30 min lag); pre/post windows use a 6h pre window and first post quote before tip.
- NCAAB excluded: no historical player-prop line panel and no structured NCAAB injury timestamps (all ESPN NCAAB snapshots empty).
- NBA early-season Dec panel prior usage blends 2025-26 with 2026-27 games; team changes and offseason roster turnover are imperfectly observed.
- NFL weekly panel can omit zero-participation active players, so absence/DNP classification is noisier for NFL.
- Venn-Abers calibrator uses a 256-point score-grid interpolation approximation.

## 8. Artifacts and compliance

- Artifacts: `research/freebuff_runs/fbq345_hidden_lock_injury_usage_shocks.py`, `.json`, `.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Inputs read-only: fs_nba_base.parquet, fs_nfl_dataset.parquet, fs_nhl_dataset.parquet, fs_ncaab_features.parquet, injury_espn_events.csv, injury_official_events.csv, data/nba_factors/player_features.pkl, data/nba_factors/athletes/*.json, data/raw/nba_v2/box/*.json, data/raw/nba_box/*.json, data/raw/nhl_box/*.json, data/raw/nfl_games.csv, data/real_kalshi_combos.jsonl (inventory only, 0 legs in band), research/line_movement/kalshi_lag/cache/ladder_*.parquet + news_event.parquet, fs_parlay_forward_legs.parquet. `data/odds_hist.db` was NOT opened (no SQLite access needed).
- No bets, RFQs, trading APIs, credential files, secrets, recorders, live daemons, or database writes. No raw prediction dumps retained. No git commit/push.
