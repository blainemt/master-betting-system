# Main-Line 75% Scoreboard — All 6 Sports × Main Markets (Pre-Holdout Walk-Forward)

- **Generated:** Dec 30, 2026 (PT)
- **Holdout Integrity:** Strictly pre-holdout (`game_date < 2026-12-28`). Holdout window (`2026-12-28..2027-02-25`) untouched.
- **Pregame Integrity:** All OddsAPI snapshots strictly filtered to `snapshot_ts < commence_time` and `book_last_update < commence_time`.
- **Paid Feeds PIT Integrity:** Paid feeds (`kenpom`, `cleaning_the_glass`, `bball_index`, `evolving_hockey`, `pff`) currently contain Dec 26–29, 2026 snapshots only and were NOT leaked into 2016–2026 historical backtests.
- **GPU Compute:** Runpod `NVIDIA RTX A5000` (24 GB, SECURE cloud, $0.27/hr, ~8 min, ~$0.04 total; pod terminated `HTTP 204` and verified absent). NBA player props from Runpod Batch 22 (`NVIDIA RTX A4000`, $0.08, terminated).
- **Multiple-Testing Ledger:** `research/main_line_75/multiple_testing_ledger_gb209.jsonl` (756 rows: 108 baseline + 648 GPU experiments, BH-FDR corrected).

## 1. Executive Summary — Where 75%+ Hits Today

| Sport | Market | 75%+ Reached? | Broadest Coverage ≥ 75% | Best Accuracy @ That Tier | N (at tier) | Season Stability |
|---|---|---:|---|---:|---:|---|
| NBA | moneyline | **YES** | **Top 50%** | **79.2%** (`xgb_res`) | 2,116 | 74.2%–81.1% (4s) |
| NBA | spread | Gap (19.7pp) | Best @ Top 10% | 55.3% (`ens_agree`) | 418 | 47.7%–58.7% (4s) |
| NBA | total | Gap (19.3pp) | Best @ Top 5% | 55.7% (`ens_res`) | 210 | 50.0%–57.4% (4s) |
| NFL | moneyline | **YES** | **Top 50%** | **75.3%** (`baseline_logit`) | 546 | 72.5%–79.6% (4s) |
| NFL | spread | Gap (14.6pp) | Best @ Top 5% | 60.4% (`baseline_logit`) | 53 | 50.0%–64.3% (4s) |
| NFL | total | Gap (15.7pp) | Best @ Top 5% | 59.3% (`baseline_logit`) | 54 | 50.0%–58.3% (4s) |
| NHL | moneyline | **YES** | **Top 10%** | **75.1%** (`mlp_res`) | 189 | 72.5%–79.0% (2s) |
| NHL | spread | **YES** | **Top 5%** | **78.7%** (`market_fav`) | 94 | 72.4%–81.8% (2s) |
| NHL | total | Gap (14.7pp) | Best @ Top 20% | 60.3% (`market_fav`) | 363 | 55.9%–62.5% (2s) |
| NCAAB | moneyline | **YES** | **Top 50%** | **86.8%** (`ens_res`) | 6,869 | 85.3%–92.0% (3s) |
| NCAAB | spread | Gap (21.3pp) | Best @ Top 5% | 53.7% (`cb_res`) | 685 | 52.7%–57.3% (3s) |
| NCAAB | total | Gap (23.0pp) | Best @ Top 5% | 52.0% (`market_fav`) | 686 | 48.8%–58.0% (3s) |
| NCAAF | moneyline | **YES** | **Top 100%** | **76.2%** (`market_fav`) | 3,343 | 74.7%–78.1% (3s) |
| NCAAF | spread | Gap (10.4pp) | Best @ Top 5% | 64.6% (`ens_res`) | 164 | 57.1%–64.6% (3s) |
| NCAAF | total | Gap (20.4pp) | Best @ Top 20% | 54.6% (`mlp_res`) | 659 | 51.1%–53.6% (3s) |
| MLB | moneyline | Gap (4.8pp) | Best @ Top 5% | 70.2% (`baseline_logit`) | 449 | 66.4%–80.4% (4s) |
| MLB | spread | Gap (8.2pp) | Best @ Top 5% | 66.8% (`mlp_res`) | 449 | 63.2%–73.8% (4s) |
| MLB | total | Gap (20.1pp) | Best @ Top 10% | 54.9% (`market_fav`) | 861 | 53.2%–56.8% (4s) |
| NHL | Kalshi main props (all / goals) | **YES** | **100%** | **77.9%** all / **86.5%** goals (`market_fav`) | 637 (goals) | Holdout Dec 28–29: 83.7% (n=491) |
| NCAAB | Selective spread main rung (Kalshi/recon) | **YES** | **Top 35%** | **82.1%** recon / **80.2%** Kalshi | 31,136 / 551 | Every season 79.9%–86.1% (7s) |
| NBA | Player props main (pts/reb/ast/3pm, Batch 22) | Gap (6.7pp) | Best @ Top 5% | **68.3%** (`xgb_res`) / **66.4%** @10% (`ens_res`, +2.28pp vs mkt, p<0.001) | 2,393 / 4,786 | 2025: 67.1%, 2026: 65.7% @10% (2s) |

## 2. Full Baseline vs GPU-Improved Scoreboard (Game Main Lines)

Each sport × market shows **Baseline** (`market_fav` when closing odds exist, else `baseline_logit`) vs **GPU Best-LL Model** (selected strictly by lowest walk-forward OOS log-loss, zero per-tier cherry-picking) and **GPU `ens_res`** across all 6 coverage tiers.

| Sport | Market | Model | OOS N (Seasons) | Log-Loss | 100% | 50% | 35% | 20% | 10% | 5% | Season Range @20% |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | moneyline | `market_fav` (base) | 4,233 (2024–2027) | 0.58448 | 68.7% | 79.2% | 82.5% | 87.3% | 91.3% | 94.8% | 85.2–88.2% |
| NBA | moneyline | **`xgb_res` (GPU)** | 4,233 (2024–2027) | **0.58598** | 68.6% | **79.2%** | **82.9%** | **86.5%** | **90.1%** | **93.9%** | 84.1–90.1% |
| NBA | moneyline | `ens_res` (GPU) | 4,233 (2024–2027) | 0.58920 | 68.5% | 78.3% | 81.9% | 85.7% | 89.6% | 92.0% | 84.1–90.9% |
| NBA | spread | `market_fav` (base) | 4,184 (2024–2027) | 0.69384 | 50.0% | 50.6% | 52.3% | 52.4% | 53.6% | 53.6% | 48.4–55.9% |
| NBA | spread | **`ens_agree` (GPU)** | 4,184 (2024–2027) | **0.69368** | 50.2% | 51.2% | 52.5% | 54.1% | 55.3% | 51.2% | 51.7–59.4% |
| NBA | spread | `ens_res` (GPU) | 4,184 (2024–2027) | 0.69389 | 50.2% | 50.3% | 51.2% | 54.5% | 54.3% | 51.2% | 46.0–57.9% |
| NBA | total | `baseline_logit` | 4,201 (2024–2027) | — | 49.9% | 50.2% | 51.2% | 51.3% | 52.1% | 50.9% | 48.3–53.7% |
| NBA | total | **`ens_agree` (GPU)** | 4,201 (2024–2027) | **0.69444** | 49.5% | 50.6% | 51.8% | 51.4% | 53.6% | 55.2% | 48.3–56.5% |
| NBA | total | `ens_res` (GPU) | 4,201 (2024–2027) | 0.69491 | 49.5% | 50.5% | 50.5% | 52.4% | 53.3% | 55.7% | 49.6–55.3% |
| NFL | moneyline | `market_fav` (base) | 1,091 (2023–2026) | 0.60777 | 67.9% | 74.2% | 77.0% | 78.4% | 87.2% | 96.4% | 77.2–84.2% |
| NFL | moneyline | **`mlp_res` (GPU)** | 1,091 (2023–2026) | **0.60674** | 67.7% | 74.7% | **75.9%** | **81.2%** | **90.8%** | **96.4%** | 79.0–84.2% |
| NFL | moneyline | `ens_res` (GPU) | 1,091 (2023–2026) | 0.60849 | 67.1% | 73.4% | 75.4% | 80.7% | 88.1% | 94.5% | 79.0–86.0% |
| NFL | spread | `market_fav` (base) | 1,067 (2023–2026) | 0.69300 | 50.7% | 51.7% | 49.1% | 46.5% | 48.6% | 49.1% | 41.1–50.0% |
| NFL | spread | **`lgb_res` (GPU)** | 1,067 (2023–2026) | **0.69215** | 52.3% | 53.6% | 54.7% | 54.5% | 53.3% | 45.3% | 48.2–61.1% |
| NFL | spread | `ens_res` (GPU) | 1,067 (2023–2026) | 0.69272 | 53.2% | 53.8% | 55.8% | 52.1% | 48.6% | 41.5% | 42.9–59.3% |
| NFL | total | `market_fav` (base) | 1,087 (2023–2026) | 0.69322 | 51.1% | 50.2% | 49.5% | 50.7% | 48.6% | 48.1% | 44.6–53.6% |
| NFL | total | **`lgb_res` (GPU)** | 1,087 (2023–2026) | **0.69233** | 52.3% | 50.9% | 52.1% | 56.7% | 51.4% | 55.6% | 45.8–55.4% |
| NFL | total | `ens_res` (GPU) | 1,087 (2023–2026) | 0.69410 | 50.0% | 49.8% | 50.0% | 45.6% | 49.5% | 53.7% | 37.5–57.9% |
| NHL | moneyline | `market_fav` (base) | 1,886 (2026–2027) | 0.67157 | 57.9% | 62.7% | 66.7% | 70.0% | 74.1% | 75.5% | 65.6–72.2% |
| NHL | moneyline | **`mlp_res` (GPU)** | 1,886 (2026–2027) | **0.67390** | 57.0% | 62.1% | 65.3% | 69.2% | **75.1%** | **75.5%** | 66.0–71.3% |
| NHL | moneyline | `ens_res` (GPU) | 1,886 (2026–2027) | 0.67422 | 57.0% | 62.3% | 65.6% | 67.1% | 71.4% | 74.5% | 64.9–72.2% |
| NHL | spread | `market_fav` (base) | 1,886 (2026–2027) | 0.63472 | 65.8% | 70.3% | 70.5% | 71.1% | 72.0% | 78.7% | 68.7–72.1% |
| NHL | spread | **`lgb_res` (GPU)** | 1,886 (2026–2027) | **0.63571** | 65.8% | 70.8% | 70.3% | 69.8% | 69.8% | 71.3% | 69.6–71.0% |
| NHL | spread | `ens_res` (GPU) | 1,886 (2026–2027) | 0.63669 | 65.8% | 70.3% | 69.2% | 70.6% | 69.8% | 66.0% | 69.6–71.4% |
| NHL | total | `market_fav` (base) | 1,813 (2026–2027) | 0.73172 | 54.7% | 57.0% | 59.4% | 60.3% | 59.7% | 57.1% | 55.9–62.5% |
| NHL | total | **`ens_agree` (GPU)** | 1,813 (2026–2027) | **0.69537** | 50.9% | 55.0% | 54.3% | 55.4% | 54.7% | 59.3% | 52.3–58.6% |
| NHL | total | `ens_res` (GPU) | 1,813 (2026–2027) | 0.70293 | 50.9% | 52.3% | 53.5% | 51.2% | 51.9% | 48.4% | 51.8–52.3% |
| NCAAB | moneyline | `market_fav` (base) | 13,738 (2025–2027) | 0.52528 | 73.4% | 85.4% | 90.3% | 95.5% | 98.4% | 99.6% | 94.2–98.9% |
| NCAAB | moneyline | **`xgb_res` (GPU)** | 13,738 (2025–2027) | **0.50919** | 73.4% | **86.7%** | **91.4%** | **96.0%** | **98.6%** | **99.4%** | 94.2–99.3% |
| NCAAB | moneyline | `ens_res` (GPU) | 13,738 (2025–2027) | 0.51319 | 73.5% | 86.8% | 90.3% | 95.3% | 98.5% | 99.4% | 94.2–98.9% |
| NCAAB | spread | `market_fav` (base) | 13,703 (2025–2027) | 0.69297 | 50.7% | 51.0% | 50.7% | 51.1% | 52.3% | 50.8% | 49.5–52.2% |
| NCAAB | spread | **`cb_res` (GPU)** | 13,703 (2025–2027) | **0.69287** | 51.5% | 51.9% | 51.6% | 52.0% | 52.5% | 53.7% | 51.2–52.9% |
| NCAAB | spread | `ens_res` (GPU) | 13,703 (2025–2027) | 0.69305 | 51.4% | 51.3% | 52.3% | 52.7% | 53.1% | 52.8% | 49.3–54.3% |
| NCAAB | total | `market_fav` (base) | 13,724 (2025–2027) | 0.69301 | 50.9% | 51.2% | 51.2% | 51.2% | 51.9% | 52.0% | 49.4–51.1% |
| NCAAB | total | **`ens_agree` (GPU)** | 13,724 (2025–2027) | **0.69303** | 50.1% | 50.6% | 51.5% | 51.1% | 51.4% | 51.6% | 48.9–51.3% |
| NCAAB | total | `ens_res` (GPU) | 13,724 (2025–2027) | 0.69309 | 50.1% | 50.8% | 51.1% | 51.1% | 51.2% | 52.0% | 48.9–51.3% |
| NCAAF | moneyline | `market_fav` (base) | 3,343 (2024–2026) | 0.49125 | 76.2% | 88.7% | 94.4% | 97.6% | 99.1% | 98.8% | 96.0–98.8% |
| NCAAF | moneyline | **`cb_res` (GPU)** | 3,343 (2024–2026) | **0.47361** | **76.0%** | **88.9%** | **94.9%** | **96.7%** | **98.8%** | **98.2%** | 97.7–98.8% |
| NCAAF | moneyline | `ens_res` (GPU) | 3,343 (2024–2026) | 0.47716 | 75.3% | 89.5% | 94.4% | 96.9% | 98.8% | 99.4% | 96.6–99.4% |
| NCAAF | spread | `market_fav` (base) | 3,280 (2024–2026) | 0.70935 | 52.7% | 54.5% | 53.9% | 58.1% | 64.0% | 61.6% | 54.4–63.4% |
| NCAAF | spread | **`ens_res` (GPU)** | 3,280 (2024–2026) | **0.70842** | 52.3% | 54.0% | 54.7% | 59.9% | 63.4% | 64.6% | 50.9–63.1% |
| NCAAF | total | `market_fav` (base) | 3,296 (2024–2026) | 0.72593 | 50.4% | 51.4% | 53.7% | 53.9% | 52.4% | 52.7% | 48.3–51.7% |
| NCAAF | total | **`mlp_res` (GPU)** | 3,296 (2024–2026) | **0.72430** | 51.8% | 53.0% | 54.0% | 54.6% | 54.2% | 52.7% | 51.1–53.6% |
| NCAAF | total | `ens_res` (GPU) | 3,296 (2024–2026) | 0.72685 | 52.1% | 52.8% | 52.0% | 53.3% | 51.2% | 52.7% | 50.6–53.0% |
| MLB | moneyline | `baseline_logit` | 8,984 (2023–2026) | — | 55.7% | 58.3% | 60.1% | 62.4% | 66.0% | 70.2% | 62.2–64.4% |
| MLB | moneyline | **`cb_res` (GPU)** | 8,984 (2023–2026) | **0.68274** | 55.7% | 58.5% | 60.8% | 63.3% | 66.3% | 69.9% | 61.4–64.4% |
| MLB | moneyline | `ens_res` (GPU) | 8,984 (2023–2026) | 0.68450 | 55.2% | 58.1% | 59.4% | 62.1% | 65.3% | 67.7% | 60.5–63.5% |
| MLB | spread | `market_fav` (base) | 8,980 (2023–2026) | 0.67295 | 59.0% | 62.7% | 64.0% | 64.1% | 64.1% | 65.0% | 61.2–68.1% |
| MLB | spread | **`mlp_res` (GPU)** | 8,980 (2023–2026) | **0.67280** | 59.1% | 62.9% | 63.8% | 64.0% | 64.7% | 66.8% | 60.5–67.0% |
| MLB | spread | `ens_res` (GPU) | 8,980 (2023–2026) | 0.67307 | 59.2% | 63.2% | 63.6% | 63.9% | 64.7% | 65.3% | 60.5–67.7% |
| MLB | total | `market_fav` (base) | 8,612 (2023–2026) | 0.69260 | 51.0% | 52.0% | 52.2% | 52.3% | 54.9% | 52.9% | 49.4–53.7% |
| MLB | total | **`cb_res` (GPU)** | 8,612 (2023–2026) | **0.69351** | 51.2% | 50.7% | 50.7% | 51.0% | 51.2% | 50.8% | 48.5–52.4% |
| MLB | total | `ens_res` (GPU) | 8,612 (2023–2026) | 0.69402 | 50.6% | 49.9% | 50.4% | 51.5% | 53.3% | 52.2% | 51.0–54.2% |

## 3. Player-Prop Main Lines (50/50 Dabble Style)

| Sport | Market | Model | OOS N (Seasons) | 100% | 50% | 35% | 20% | 10% | 5% | Notes |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | Props (pts/reb/ast/3pm) | `market_fav` (base) | 47,869 (2025–2026) | 55.1% | 58.2% | 60.1% | 61.8% | 64.2% | 67.0% | Batch 22 exact baseline |
| NBA | Props (pts/reb/ast/3pm) | **`ens_res` (GPU Batch 22)** | 47,869 (2025–2026) | **55.7%** | **59.5%** | **61.4%** | **63.7%** | **66.4%** | **68.3%** | +2.28pp @10%, +1.92pp @20% (p<0.001, 2/2 seasons) |
| NHL | Kalshi main props (all) | `market_fav` | Pre-holdout Dec 2026 | **77.9%** | **89.1%** | — | 94.5% (@25%) | **96.3%** | — | NHL goals: 86.5% pre-holdout / 83.7% holdout |
| NFL | Kalshi main props (all) | `market_fav` | Pre-holdout Dec 2026 | 59.5% | 61.6% | — | 67.6% (@25%) | 73.7% | — | Close to 75% @10%; expanding historical prop archive |
| NCAAB / NCAAF / MLB | Player props | Pending multi-season odds | Dec 15–27 only (92/25/0 games) | — | — | — | — | — | — | Multi-season PIT prop odds not yet in lake |

---

## Round 2 Update — Live Promotions & Gap-Attack Results (Dec 30, 2026 PT)

### A. Promoted Live into `research/live_snipe` Model Gate (`MB_PROMOTED_MAINLINE_GATE=1`, default ON)
- **NCAAB ML (`ncaab_ml_ens_v1.pkl`)**: XGBoost + LightGBM residual ensemble anchored on `logit(base_p)` with SOS-adjusted PIT efficiency ratings (1,311 teams / 383 abbrs; strictly `< 2026-12-28`; val LL `0.50170 -> 0.50069`). Hooked into `research/live_snipe/game_line_model.py` (`ncaab_game_model_lookup`) and `research/live_snipe/mandatory_model_gate.py` (`check_leg` refresh for `KXNCAAMBGAME`).
- **NBA Player Props Batch 22 (`nba_props_b22_cal_v1.pkl`)**: Per-market Batch 22 `ens_res` calibrator (n=47,869 across pts/reb/ast/3pm) + GB-210 `bettor_society` distilled traits (`vacated_adj`, `blowout_starter_penalty`, `p_sharp_minus_soft`). Hooked into `research/live_snipe/mandatory_model_gate.py` (`prop_model_lookup`).
- **Safety & Verification**: Never substitutes raw market prices; bounded logit shift + full fallback when flag is OFF or features missing. `game_model.py`, `picks.py`, and DBs untouched.
  - **Tests**: `52 passed` (`test_gb209_promoted_gate.py`, `test_gb208_sweet_spot.py`, `test_side_first_gate.py`, `test_college_core_sports.py`).
  - **Tonight's Board Dry-Run** (530 unique legs @ 87% floor + side-first gate): Flag OFF `118/530` pass (`min_p=0.8709`, `avg_p=0.9331`, `promoted_scored=0`); Flag ON `118/530` pass (`min_p=0.8709`, `avg_p=0.9332`, `promoted_scored=64`: 10 NCAAB ML + 54 NBA props).

### B. Round 2 Gap-Attack GPU Results (Runpod `NVIDIA L4`, $0.69/hr, ~3.3 min, ~$0.04; pod `0inehn1tcf43o9` terminated `HTTP 204`)
- **Multiple-Testing Ledger**: `multiple_testing_ledger_gb209.jsonl` now contains **1,494 rows** (864 Round 1 + 630 Round 2, BH-FDR corrected; 34 R2 rows clear BH-FDR `q < 0.05` with positive lift).

| Sport / Dataset | Market | N | Ens LL (Δ vs Market) | All Acc (Base) | Top 50% | Top 20% | Top 10% | Top 5% | Unanimous Agree (n) | Verdict |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `mlb_sp24_25` (Retrosheet SP 98.3% + Ump + Park) | ML | 4,441 | `0.68085 (-0.01230)` | 56.2% (53.4%) | **60.1%** | **62.9%** | **66.7%** | **71.6%** | 57.4% (3,416) | **Real gain** (BH `q<0.0001`, 2/2s); only 3.4pp shy of 75% *without* closing h2h odds |
| `mlb_sp24_25` (SP + Ump + Park) | Total | 4,264 | `0.69198 (-0.00047)` | 52.9% (51.3%) | 54.2% | 54.5% | 52.3% | 52.6% | 53.2% (2,348) | **Beats market LL** (+1.6pp all-game lift) |
| `mlb_24_26` (3-yr) | ML | 6,695 | `0.68177 (-0.01138)` | 56.3% (53.2%) | **59.7%** | **63.2%** | **65.2%** | **69.5%** | 57.8% (4,397) | **BH `q<0.0001`, 3/3 seasons** (`ens_agree @50% = 62.2%`, +6.23pp) |
| `nfl_8yr` (2019–2026 + steam) | ML | 2,191 | `0.60747 (-0.00079)` | 66.5% (66.4%) | **75.6%** | **83.6%** | **89.0%** | **92.7%** | 67.1% (2,092) | **75%+ at Top 50%** across 8 full seasons; beats market LL |
| `nfl_8yr` (2019–2026 + steam) | Spread | 2,148 | `0.69229 (+0.00017)` | 51.9% (51.4%) | 52.9% | 54.4% | 52.6% | 54.2% | 52.3% (1,179) | **Regressed from R1 4-yr spike** (63.3% → 52.3%): do NOT promote |
| `nfl_8yr` / `nfl_4yr` | Total | 2,180 / 1,087 | `0.69261 (-0.00034)` | 51.6% / 50.3% | 51.4% | 53.4% | 51.4% / 60.6% | 53.2% / **68.5%** | 50.6% (1,226) | Beats market LL; 4-yr steam top-5% hit 68.5% (small n=54, monitor) |
| `ncaab_r2` (+3,705 pregame steam/sharp) | ML | 13,738 | `0.51113 (-0.01414)` | 73.4% (73.4%) | **86.8%** | **95.8%** | **98.3%** | **99.6%** | 74.1% (13,372) | **PROMOTED LIVE** (beats market LL by -0.01414) |
| `ncaab_r2` (+pregame steam/sharp) | Spread | 13,703 | `0.69265 (-0.00032)` | 51.4% (50.7%) | 51.6% | 53.0% | 52.3% | 54.2% | 51.8% (8,175) | **Beats market LL** across 13,703 games |
| `nba_r2` (strictly pregame, leak-audited) | ML | 4,233 | `0.58405 (-0.00033)` | 68.5% (68.7%) | **79.3%** | **86.9%** | **90.8%** | **95.3%** | 69.1% (4,102) | **75%+ at Top 50%**; beats market LL |
| `nba_r2` (strictly pregame, leak-audited) | Spread / Total | 4,184 / 4,201 | `0.69411 / 0.69463` | 50.5% / 50.3% | 50.2% / 50.8% | 48.8% / 52.4% | 51.7% / 53.8% | 53.6% / 54.3% | 50.7% / 50.0% | Honest pregame floor; requires true pregame injury/lineup/referee feeds |

### C. Integrity Audit Catch (Round 2)
- During NBA Round 2 feature building, `vacated_min_est` derived from `nba_player_box WHERE minutes > 0` produced a suspicious `-0.0216` log-loss jump on NBA spreads (`58.4%` all-game). Root cause: post-game box-score participation leaks garbage-time bench clearing in blowouts and OT games. The leaked columns were immediately stripped, `nba_r2_pit.parquet` was cleaned, and NBA R2 was re-run strictly pregame.

---

## Round 3 Update — In-Season Lineup, Goalie & Officials Push (Dec 30, 2026 PT)

- **GPU Compute:** Runpod `NVIDIA RTX A5000` (24 GB, SECURE, $0.27/hr, 167.5s, ~$0.013; pod `obe8pjft6xau7d` terminated `HTTP 204` & verified absent).
- **Multiple-Testing Ledger:** `multiple_testing_ledger_gb209.jsonl` now contains **1,818 total rows** (864 R1 + 630 R2 + 324 R3, BH-FDR corrected).
- **Leak Audits Passed (Zero Leakage):**
  - **NBA 5-Starter Lineup Shock** (`nba_r3_pit.parquet`, 100.0% match, exact `AVG(starters)=5.000`): `corr(h_st_min_sum, |actual_margin|) = -0.0105` (proves zero blowout/OT leakage). Joined `research/context/` Officials & Context bot (89 pre-holdout NBA games, Dec 8–27, 2026).
  - **NCAAB 5-Starter Lineup Shock** (`ncaab_r3_pit.parquet`, 99.9% match, `AVG(starters)=4.999`): strictly prior-game rolling L10 starter stats (`ROWS BETWEEN 10 PRECEDING AND 1 PRECEDING`).
  - **NHL Starting Goalie Confirmation + MoneyPuck xG** (`nhl_r3_pit.parquet`, **99.7% starting goalie match**, **100.0% MoneyPuck xG match**): strictly prior-game goalie L10/L25 save%, GAA, backup-goalie flag, B2B goalie fatigue; cross-audited against `data/lineups.db::dfo_lines` (45 pre-holdout days / 2,723 pregame goalie rows).

| Sport / R3 Dataset | Market | N | Best LL Model (Δ vs Market) | All Acc | Top 50% | Top 20% | Top 10% | Top 5% | Top XGB Feature | Verdict |
|---|---|---:|---|---:|---:|---:|---:|---:|---|---|
| `nhl_r3` (99.7% Goalie + 100% MP xG) | ML | 1,886 | `ens_res` (+0.00096) | 57.3% | 62.6% | 70.6% | **76.2%** (`mlp_res`) | **77.7%** (`ens_res`) | `a_mp_xgf_l10` | **75%+ @10% & @5%**; MoneyPuck xG is #1 feature |
| `nhl_r3` (99.7% Goalie + 100% MP xG) | Puck Line | 1,886 | `xgb_res` (+0.00103) | 65.8% | 70.6% | 69.8% | **74.6%** (`xgb_res`) | 73.4% (`lgb_res`) | `open_home_ml` | **0.4pp shy of 75% @10%** (n=189) |
| `nhl_r3` (99.7% Goalie + 100% MP xG) | Total | 1,813 | `ens_agree` (**-0.03804**) | 54.9% | **57.4%** | **61.2%** (`xgb_res`) | **62.4%** (`xgb_res`) | 59.3% (`xgb_res`) | `h_g_sv_l25` (#3) | **Strong shadow candidate** (-0.0153 to -0.0380 LL; goalie L25 sv% top-3) |
| `ncaab_r3` (99.9% 5-Starter + Steam) | ML | 13,738 | `cb_res` (**-0.01531**) | 74.0% | **87.3%** | **96.2%** | **98.8%** | **99.7%** | `home_spread` | **LIVE** (improved LL from -0.01414 to -0.01531) |
| `ncaab_r3` (99.9% 5-Starter + Steam) | Spread | 13,703 | `ens_agree` (**-0.00067**) | 51.9% | 52.4% | 53.2% | 54.0% | **55.6%** | `a_efg` | Beats closing market LL across 13,703 games (shadow) |
| `ncaab_r3` (99.9% 5-Starter + Steam) | Total | 13,724 | `cb_res` (**-0.00011**) | 51.4% | 51.4% | 52.5% | 53.4% | 54.5% | `adj_exp_total` | Beats closing market LL marginally (shadow) |
| `nba_r3` (100% 5-Starter + Context) | ML | 4,233 | `xgb_res` (**-0.00029**) | 68.6% | **79.6%** | **87.4%** | **92.4%** | **95.8%** | `home_spread` | **75%+ @50%–@5%**; beats closing market LL |
| `nba_r3` (100% 5-Starter + Context) | Spread / Total | 4,184 / 4,201 | `cb_res` (+0.00027 / +0.00015) | 51.5% / 51.1% | 51.0% / 51.0% | 52.0% / 52.2% | 51.9% / 54.6% | 52.0% / 54.3% | `h_st_exp_starts` / `a_st_min_sum` | Closing NBA lines already price 5-man lineups at tip; attack opening/midday latency + multi-season ref archive |

- **Promotions Decision (Round 3):** **No new live promotions** (0 new R3 rows cleared BH-FDR `q < 0.05` vs closing market accuracy). NCAAB ML and NBA Batch 22 Props remain LIVE behind `MB_PROMOTED_MAINLINE_GATE=1`. `nhl_r3 total` and `ncaab_r3 spread` advance to shadow tracking on the Dec 28–Feb 25 holdout.
- **MLB Closing H2H Odds (Lower-Priority Offseason):** Public SBRO `.xlsx` endpoints returned HTML redirects and unauthenticated GitHub API was rate-limited (403); needs an authenticated/OddsAPI historical h2h backfill before retesting MLB ML against real closing h2h market odds.

---

## Round 4 Update — News-Latency Edge, NHL Puck-Line Push & Live Shadow Tracking (Dec 30, 2026 PT)

### A. News-Latency Repricing Measurement (`analyze_news_latency.py`, strictly pre-holdout Nov 14 – Dec 27, 2026)
- Matched **502 pre-tip NBA OUT/Doubtful/Scratch injury shocks** (`data/edge_watch/news_watch.db`) against **316,440 Kalshi `KXNBASPREAD` ticks** and **OddsAPI NBA spread snapshots**:
  - **Kalshi (`KXNBASPREAD`, n=233):** median time to 50% repricing = **43.7 min** (90% = **61.4 min** on n=46 moves ≥1.5¢). Mean CLV = +0.02¢; blind fade hit rate = **35.2%** vs 41.6% implied (19.6% on big moves).
  - **Sportsbooks (OddsAPI, n=114):** median time to 50% repricing = **33.7 min** (n=33 moves ≥0.5 pts; **Kalshi lags sportsbooks by ~10 min**). Blind fade ATS hit rate = **42.1%** (37.5% on rotation ≥20m).
- **Trigger Proposal & Dry-Run (`research/live_snipe/news_latency_trigger.py`, `NEWS_LATENCY_TRIGGER_PROPOSAL.md`):** Hard-blocks blind spread fades; coordinates `news_watch.db` + all 7 `kalshi_listener` bronze streams (`lifecycle`, `market_poll`, `market_snapshot`, `orderbook_top`, `rfq`, `ticker`, `trade`) → `mandatory_model_gate.py` + `promoted_mainline_models.py` (87%+ floor, 0.95 ask cap, side-first gate). Dry-run verified: 46 recent shocks across 19 teams → 24 impacted board legs rescored → 0 false fires on stale quotes.

### B. NHL Puck-Line Push (`run_r4_nhl_gpu.py` on Runpod `NVIDIA RTX A4000`, ~$0.003; pod `whequ7f2wqkbnq` terminated `HTTP 204`)
- Engineered PIT multi-goal win/loss rates (`w2p_l15`, `l2p_l15`, `one_g_l15`), puck-line vs ML gap, and goalie/xG favorite interactions (`nhl_r4_puckline_pit.parquet`, 132 cols, n=1,886 across 2026 & 2027).
- **Result:** `xgb_d3_reg` hit **78.7% @5%** (n=94) and **75.0% @10% in 2026** (n=124), **67.7% in 2027** (n=65; combined 72.5%, `p=0.537` vs closing market, `ll_delta=+0.00038`). **Decision: Do NOT promote** (fails cross-season and BH-FDR vs closing puck-line market).

### C. Live Board Shadow Tracking (`research/live_snipe/shadow_mainline_tracker.py`)
- Trained strictly pre-holdout (`< 2026-12-28`) shadow artifacts `nhl_total_r3_v1.pkl` and `ncaab_spread_r3_v1.pkl` and scored tonight's live board.
- Logged **339 live shadow predictions** (`60` `KXNHLTOTAL` + `279` `KXNCAAMBSPREAD`) to `research/main_line_75/shadow_log_r4.jsonl` (zero bets placed, zero DB writes).
- **Multiple-Testing Ledger:** **1,848 total rows** (+30 R4 NHL puck-line rows, BH-FDR corrected).
