# CoS-050 NBA Physicality Features — Out-of-Sample Evaluation (2026-12-22)

**Owner:** Model Researcher  
**Handoff Reference:** Matchup Engineer `7a342598e` (`research/matchup_features/physicality/HANDOFF_SPEC.md`, Section 5)  
**Reproducible Script:** `research/model_researcher/cos050_physicality_oos_2026-12-22/run_cos050_oos.py` (`seed=20261222`, clustered bootstrap `B=2000`)  
**Structured Output:** `research/model_researcher/cos050_physicality_oos_2026-12-22/results.json`

---

## 1. Executive Verdict & Counterarguments First

| Hypothesis / Market | Verdict | Confidence | Headline OOS Evidence |
|---|---|---|---|
| **H1: `KXNBAREB`** (Non-linear GBDT alt-line tails) | **KILL** | **High** | Multi-season WF tails (`n=213,796`, 2,635g): T1 `dBrier=-0.000043` (gCI crosses 0, **fails Fold 3 2026-27 `+0.000064`**); T2 `-0.000026` (null). Dec 3–22 Kalshi asks (`n=2,747`, 73g): T1 `dBrier=-0.000240` (null), T2 **hurts** (`+0.000574`), both lose post-fee ROI (`-1.01%` / `-1.05%`). |
| **H1: `KXNBAPTS`** (Non-linear GBDT alt-line tails) | **KILL** | **High** | Multi-season WF tails (`n=217,992`, 2,635g): T1 `dBrier=-0.000009` (1/3 folds), T2 `-0.000023` (both CIs cross 0). Dec 3–22 Kalshi asks (`n=2,529`, 73g): T1 `-0.000203` (null), T2 `-0.000531` (both CIs cross 0), both lose post-fee ROI (`-1.57%` / `-1.08%`). |
| **H1: `KXNBABLK`** (Non-linear GBDT alt-line tails) | **KILL** | **High** (WF) / **Unknown** (real asks N/A) | Multi-season WF tails (`n=151,503`, 2,635g): T1 `dBrier=+0.000013` (hurts), T2 `-0.000008` (null). **0 `KXNBABLK` rows** exist in `research/forward_tracker/log.jsonl`. |
| **H2: NBA Rim-Protector Absence Shock** | **INCONCLUSIVE** (Do NOT promote) | **Low** (true effect) / **High** (no promote) | Strictly pre-tip injury timestamps exist **only** for Nov 25–Dec 22, 2026 (89 games, 178 team-games), yielding just **11** `opp_start_c_out` team-games (**9** in Dec 3–22 Kalshi window). Expanding-date WF **hurts** Brier on both `KXNBAPTS` (`+0.000091`) and `KXNBAREB` (`+0.000011`); Kalshi ROI CIs span `±10%`. |

### Lead Counterarguments (Why We Do Not Promote Any Physicality Spec)
1. **Even inside a non-linear LightGBM count-tail model, static/lagged physicality adds zero material OOS lift.** Matchup Engineer's hypothesis was that linear/L2-logistic residuals missed non-linear tail interactions. Testing both the tight 2-feature spec (**T1**: `nba_phys_oreb_x_opp_weak_dreb`, `nba_weight_delta_pos`) and the full 26-feature block (**T2**) inside LightGBM across **3 expanding seasons (2,635 games, 357 dates)** yields pooled tail `dBrier` between `-0.000043` and `+0.000013` — indistinguishable from zero under game-clustered bootstrap and inconsistent across folds.
2. **The one borderline point estimate (`KXNBAREB` T1 tails `dBrier=-0.000043`, date CI `[-0.000084, -0.000001]`) fails the live 2026-27 fold.** On Fold 3 (2026-27, `n=20,641`, 257g), T1 *degrades* Brier by `+0.000064 [-0.000056, +0.000176]` and log-loss by `+0.000365`. On Dec 3–22 real Kalshi asks, T1 vs B0 is `-0.000240 [-0.001119, +0.000645]` (pure noise).
3. **All standalone GBDT models (B0, T1, T2) trail real Kalshi asks by `+0.0071` to `+0.0122` Brier and lose money after Kalshi fees (`-1.01%` to `-1.57%` ROI at `edge > 0`).** Adding physicality does not close the gap to market consensus or produce positive post-fee ROI.
4. **Subtle causality bug found in `build_nba_physicality.py` (fixed in our wrapper):** `build_nba_physicality.py` builds `p_pos_wt` from `pf_act = pf[pf["min_safe"] > 0]`. When an opponent plays zero players of `posg` (e.g., 0 listed Centers) in the *current* game, `(gid, opp, posg)` drops out of `p_pos_wt`, causing `opp_pos_wt_prior` (and `nba_weight_delta_pos`) to fall back to the constant `POS_WT` instead of the opponent's true prior 5-game weight. Our strict mutation check (which mutates `min = 999.0` in addition to counting stats) caught a `0.392857` leak on `2026-12-22`. Computing `opp_pos_wt_prior` on the full `(gid, team, posg)` grid eliminated the leak (`0.0` max diff on both `2026-04-12` and `2026-12-22`).
5. **Hypothesis 2 cannot be tested historically without post-hoc leakage.** No pre-tip injury archive exists for 2023–2025. With only 11 verified pre-tip `opp_start_c_out` team-games in Nov 25–Dec 22, any claim of an edge would be underpowered noise; moreover, the observed expanding-date WF point estimates are negative (worse Brier) on both PTS and REB.

---

## 2. Dataset, Feature Construction & Causality Verification

- **Unified 4-Season Dataset:**
  - Seasons `2023, 2024, 2025` (`2023-10-24 .. 2026-04-12`): raw box scores from `data/nba_factors/player_features.pkl` (`79,105` rows) and `data/nba_factors/team_games.pkl` (`7,386` rows). Zero `CLOSE_KNOWN` precomputed columns used (no `opp_vacated_min`, no `starter_now`).
  - Season `2026` (`2026-10-20 .. 2026-12-22`): parsed from `299` finalized box-score JSONs in `data/raw/nba_v2/box/*.json` (`7,879` player-game rows, `598` team-game rows).
  - Total: `86,984` player-game rows; `66,938` strictly prior-only rotation-eligible rows (`p_n_prior >= 3` and `p_min_r5 >= 12.0` — zero same-game `min > 0` conditioning).
- **Causality Mutation Check (mutating `min, pts, reb, blk, oreb, dreb, pf, fga, fta, tpa, ast, starter = 999.0` on season max date):**
  - `2025-26` max date (`2026-04-12`): `baseline_max_diff = 0.0`, `physicality_max_diff = 0.0`.
  - `2026-27` max date (`2026-12-22`): `baseline_max_diff = 0.0`, `physicality_max_diff = 0.0`.
- **Models & Expanding Walk-Forward Folds:**
  - Regularized LightGBM binary classifier (`n_estimators=250, lr=0.04, num_leaves=31, min_child_samples=60, subsample=0.8, colsample_bytree=0.8, reg_alpha=0.5, reg_lambda=2.0, seed=20261222`) on stacked `(player_game, threshold)` rows with `threshold`, `z_thresh`, `ratio_thresh`.
  - **B0:** 37 strictly `shift(1)` player + opponent baseline features + 3 threshold features.
  - **T1:** B0 + `nba_phys_oreb_x_opp_weak_dreb` + `nba_weight_delta_pos`.
  - **T2:** B0 + all 26 leak-free physicality features.
  - **Folds:** Fold 1 (Train `2023` → Eval `2024`), Fold 2 (Train `2023-24` → Eval `2025`), Fold 3 (Train `2023-25` → Eval `2026`).

---

## 3. Hypothesis 1 Results — Multi-Season Walk-Forward Alt-Line Tails

Alt-line tails defined strictly pregame by `p_B0 <= 0.25` or `p_B0 >= 0.75`. Negative `dBrier` / `dLL` = improvement over B0.

### 3.1 Pooled 3-Fold OOS Results (2024-25 through 2026-27; 2,635 games, 357 dates)

| Market | Slice | Spec | `n` | `Brier_B0` | `Brier_T` | `dBrier` | Game 95% CI | Date 95% CI | `dLL` | Game 95% CI | Folds < 0 |
|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|
| `KXNBAREB` | All (4..14) | T1 (2-feat) | 278,106 | 0.092322 | 0.092315 | -0.000007 | [-0.000095, +0.000077] | [-0.000092, +0.000086] | -0.000072 | [-0.000324, +0.000178] | 2/3 |
| `KXNBAREB` | All (4..14) | T2 (26-feat) | 278,106 | 0.092322 | 0.092319 | -0.000004 | [-0.000128, +0.000119] | [-0.000118, +0.000111] | -0.000092 | [-0.000441, +0.000257] | 1/3 |
| `KXNBAREB` | **Tails** | **T1 (2-feat)** | 213,796 | 0.051448 | 0.051405 | -0.000043 | [-0.000085, +0.000001] | [-0.000084, -0.000001] | -0.000173 | [-0.000368, +0.000023] | 2/3 |
| `KXNBAREB` | **Tails** | **T2 (26-feat)** | 213,796 | 0.051448 | 0.051422 | -0.000026 | [-0.000087, +0.000033] | [-0.000085, +0.000033] | -0.000166 | [-0.000445, +0.000116] | 1/3 |
| `KXNBAPTS` | All (10..35) | T1 (2-feat) | 278,106 | 0.089452 | 0.089466 | +0.000014 | [-0.000058, +0.000093] | [-0.000061, +0.000089] | +0.000015 | [-0.000199, +0.000232] | 1/3 |
| `KXNBAPTS` | All (10..35) | T2 (26-feat) | 278,106 | 0.089452 | 0.089487 | +0.000035 | [-0.000065, +0.000137] | [-0.000064, +0.000130] | +0.000107 | [-0.000165, +0.000393] | 0/3 |
| `KXNBAPTS` | **Tails** | **T1 (2-feat)** | 217,992 | 0.051072 | 0.051063 | -0.000009 | [-0.000046, +0.000029] | [-0.000043, +0.000026] | -0.000044 | [-0.000217, +0.000134] | 1/3 |
| `KXNBAPTS` | **Tails** | **T2 (26-feat)** | 217,992 | 0.051072 | 0.051049 | -0.000023 | [-0.000070, +0.000027] | [-0.000069, +0.000021] | -0.000026 | [-0.000242, +0.000185] | 3/3 |
| `KXNBABLK` | All (1..4) | T1 (2-feat) | 185,404 | 0.080007 | 0.080076 | +0.000069 | [-0.000019, +0.000158] | [-0.000020, +0.000157] | +0.000165 | [-0.000094, +0.000423] | 1/3 |
| `KXNBABLK` | All (1..4) | T2 (26-feat) | 185,404 | 0.080007 | 0.079962 | -0.000045 | [-0.000167, +0.000080] | [-0.000170, +0.000092] | -0.000183 | [-0.000557, +0.000202] | 2/3 |
| `KXNBABLK` | **Tails** | **T1 (2-feat)** | 151,503 | 0.047289 | 0.047302 | +0.000013 | [-0.000030, +0.000060] | [-0.000034, +0.000059] | +0.000044 | [-0.000154, +0.000257] | 1/3 |
| `KXNBABLK` | **Tails** | **T2 (26-feat)** | 151,503 | 0.047289 | 0.047281 | -0.000008 | [-0.000075, +0.000062] | [-0.000072, +0.000057] | -0.000106 | [-0.000396, +0.000199] | 2/3 |

### 3.2 Fold-by-Fold Consistency (Alt-Line Tails)

| Market | Fold 1 (2024-25, 1,189g) T1 / T2 `dBrier` | Fold 2 (2025-26, 1,189g) T1 / T2 `dBrier` | Fold 3 (2026-27, 257g) T1 / T2 `dBrier` |
|---|---|---|---|
| `KXNBAREB` | `-0.000067` / `-0.000067` | `-0.000042` / `+0.000001` | **`+0.000064`** / **`+0.000036`** |
| `KXNBAPTS` | `+0.000007` / `-0.000041` | `-0.000029` / `-0.000004` | `+0.000017` / `-0.000023` |
| `KXNBABLK` | `+0.000020` / `+0.000045` | `+0.000024` / `-0.000029` | `-0.000071` / `-0.000148` |

---

## 4. Hypothesis 1 Results — Actual Dec 3–22 Real Kalshi Asks

Joined strictly pre-tip deduped legs from `research/forward_tracker/log.jsonl` + `results.jsonl` (`sport == "nba"`).
- `KXNBAREB`: `2,747 / 3,294` legs joined (**83.4%**), `73` games, `13` dates, empirical hit rate `83.22%`.
- `KXNBAPTS`: `2,529 / 3,038` legs joined (**83.3%**), `73` games, `13` dates, empirical hit rate `81.42%`.
- `KXNBABLK`: **0 rows** in `research/forward_tracker/log.jsonl` (only 3 lines in `data/real_kalshi_combos.jsonl`).
- *Unjoined ~16.6% reason:* Dec 22 late/unfinalized box scores or players without a matching 2026-27 box-score row (e.g., scratched before game / name mismatch).

### 4.1 Model-vs-Model and Model-vs-Ask on Real Kalshi Asks

| Market | Comparison / Model | `n` | `Brier` | `dBrier` (vs B0 or vs Ask) | Game 95% CI | `edge>0` `n` | Post-Fee `ROI_ceil` | Game 95% CI | Date 95% CI | `ROI_cont` |
|---|---|---:|---:|---:|---|---:|---:|---|---|---:|
| `KXNBAREB` | **T1 vs B0** | 2,747 | 0.141347 | -0.000240 | [-0.001119, +0.000645] | — | — | — | — | — |
| `KXNBAREB` | **T2 vs B0** | 2,747 | 0.142161 | +0.000574 | [-0.000393, +0.001586] | — | — | — | — | — |
| `KXNBAREB` | B0 vs Ask (0.134218) | 2,747 | 0.141587 | +0.007369 | [+0.002062, +0.012429] | 825 | -1.82% | [-4.84%, +0.87%] | [-5.25%, +0.80%] | -1.32% |
| `KXNBAREB` | T1 vs Ask (0.134218) | 2,747 | 0.141347 | +0.007129 | [+0.002033, +0.012031] | 854 | -1.01% | [-3.80%, +1.74%] | [-4.07%, +1.19%] | -0.52% |
| `KXNBAREB` | T2 vs Ask (0.134218) | 2,747 | 0.142161 | +0.007943 | [+0.002760, +0.013204] | 850 | -1.05% | [-3.88%, +1.76%] | [-4.50%, +1.04%] | -0.55% |
| `KXNBAREB` | Served `cal_p` vs Ask | 2,747 | 0.133095 | -0.001123 | [-0.002128, -0.000316] | 39 | +0.69% | [-13.37%, +15.18%] | [-7.42%, +10.69%] | +0.96% |
| `KXNBAPTS` | **T1 vs B0** | 2,529 | 0.155883 | -0.000203 | [-0.000862, +0.000454] | — | — | — | — | — |
| `KXNBAPTS` | **T2 vs B0** | 2,529 | 0.155555 | -0.000531 | [-0.001366, +0.000347] | — | — | — | — | — |
| `KXNBAPTS` | B0 vs Ask (0.143886) | 2,529 | 0.156086 | +0.012199 | [+0.006471, +0.018156] | 918 | -1.33% | [-3.91%, +1.18%] | [-3.01%, +0.66%] | -0.86% |
| `KXNBAPTS` | T1 vs Ask (0.143886) | 2,529 | 0.155883 | +0.011997 | [+0.005986, +0.017822] | 912 | -1.57% | [-4.02%, +0.79%] | [-3.70%, +0.37%] | -1.11% |
| `KXNBAPTS` | T2 vs Ask (0.143886) | 2,529 | 0.155555 | +0.011668 | [+0.005770, +0.017593] | 875 | -1.08% | [-3.49%, +1.39%] | [-3.25%, +0.88%] | -0.61% |
| `KXNBAPTS` | Served `cal_p` vs Ask | 2,529 | 0.143112 | -0.000774 | [-0.001494, -0.000106] | 54 | -3.02% | [-17.01%, +10.15%] | [-11.64%, +3.38%] | -2.75% |

*At `edge >= 2%`, post-fee `ROI_ceil` remains negative across all standalone specs: `KXNBAREB` B0 `-1.12%`, T1 `-1.28%`, T2 `-1.97%`; `KXNBAPTS` B0 `-1.68%`, T1 `-2.12%`, T2 `-1.11%`.*

### 4.2 Calibration by Ask Band (T2, Dec 3–22 Real Kalshi Asks)

| Ask Band | `KXNBAREB` `n` | Mean Ask | Mean `p_T2` | Hit Rate | `KXNBAPTS` `n` | Mean Ask | Mean `p_T2` | Hit Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `<0.70` | 141 | 0.6428 | 0.7148 | 0.6312 | 154 | 0.6272 | 0.7052 | 0.6299 |
| `0.70-0.80` | 774 | 0.7472 | 0.7035 | 0.7713 | 780 | 0.7473 | 0.6987 | 0.7333 |
| `0.80-0.85` | 440 | 0.8215 | 0.7756 | 0.8000 | 445 | 0.8213 | 0.7781 | 0.8202 |
| `0.85-0.90` | 547 | 0.8715 | 0.8281 | 0.8611 | 502 | 0.8697 | 0.8405 | 0.8725 |
| `0.90-0.95` | 557 | 0.9181 | 0.8736 | 0.9228 | 476 | 0.9184 | 0.8865 | 0.8971 |
| `0.95+` | 288 | 0.9647 | 0.9077 | 0.9132 | 172 | 0.9644 | 0.9243 | 0.9302 |

*(Note: `95+` Kalshi asks hit `91.32%` on REB and `93.02%` on PTS vs `96.5%` ask — consistent with known NBA 95+ overconfidence in market/model asks, but T1/T2 physicality features do not add edge over B0.)*

---

## 5. Hypothesis 2 Results — NBA Rim-Protector Absence Shock

### 5.1 Critical Injury-Timestamp Causality Audit
- **Source:** `data/raw/nba_v2/injuries/*.json` — `143` files total, **`142` valid** JSON snapshots, **`1` corrupt/truncated** (`2026-12-20.json`, `Unterminated string` at char 290,815; `2026-12-20_T1556.json` is valid).
- **Timestamp coverage:** `2026-11-25T08:06:45Z` through `2026-12-23T02:15:23Z` (27 calendar dates).
- **Historical gap:** **Zero** pre-tip injury snapshots exist on disk for 2023-24, 2024-25, 2025-26, or Oct 20–Nov 24, 2026. We explicitly refused to use post-hoc DNP as a fake historical proxy.
- **Pre-tip enforcement:** For Nov 25–Dec 22, **89/89 finalized box games (100%)** matched a strictly pre-tip snapshot (`snapshot_utc < game_tip_utc`, <=36h before tip), with lead-time quantiles `[min=3.6, p25=23.0, median=53.1, p75=74.8, max=1435.9]` minutes before tip.
- **Forward-logger cross-check:** `research/nba_specialist/forward_logger/logs/*/injuries.jsonl` covers 4 dates (Dec 17, 18, 21, 22) with `6,063` pre-tip rows and `0` post-tip rows.
- **Strictly prior-only starting C identification:** Identified each team's primary starting Center strictly from prior 10 games (`shift(1)`). Across `178` team-games, `opp_start_c_out == 1` in **`11` team-games (`6.18%`)**. Sanity check (post-hoc verification only): **`100.0%` (`11/11`)** of those pre-tip OUT centers recorded `0` actual minutes.

### 5.2 Out-of-Sample Evaluation (Nov 25–Dec 22, 2026)

| Market | Test | `n` | Games / Dates | Metric | Point Est | Game 95% CI | Date 95% CI |
|---|---|---:|---|---|---:|---|---|
| `KXNBAPTS` | Zero-fit `Y - p_B0` (`c_out`) | 776 | 89g / 16d | Mean resid | +0.01621 | [-0.00390, +0.03693] | [-0.00231, +0.03164] |
| `KXNBAPTS` | Zero-fit `Y - p_B0` (`c_in`) | 11,760 | 89g / 16d | Mean resid | +0.00839 | [+0.00140, +0.01567] | — |
| `KXNBAPTS` | High-rim × High-blk × `c_out` | 128 | 56g | Mean resid | +0.00229 | [-0.04014, +0.04605] | — |
| `KXNBAPTS` | Expanding-date WF (All) | 11,256 | 80g / 11d | `dBrier` vs B0_recal | **+0.000091** | [-0.000180, +0.000383] | [-0.000066, +0.000206] |
| `KXNBAPTS` | Expanding-date WF (`c_out` only) | 712 | 9g / 6d | `dBrier` vs B0_recal | **+0.001946** | [-0.002212, +0.006454] | [-0.000309, +0.004012] |
| `KXNBAREB` | Zero-fit `Y - p_B0` (`c_out`) | 873 | 89g / 16d | Mean resid | +0.00040 | [-0.02145, +0.02026] | [-0.01661, +0.02193] |
| `KXNBAREB` | Zero-fit `Y - p_B0` (`c_in`) | 13,230 | 89g / 16d | Mean resid | +0.00523 | [-0.00325, +0.01369] | — |
| `KXNBAREB` | High-rim × High-blk × `c_out` | 144 | 57g | Mean resid | +0.02513 | [-0.01860, +0.07367] | — |
| `KXNBAREB` | Expanding-date WF (All) | 12,663 | 80g / 11d | `dBrier` vs B0_recal | **+0.000011** | [-0.000171, +0.000233] | [-0.000107, +0.000131] |
| `KXNBAREB` | Expanding-date WF (`c_out` only) | 801 | 9g / 6d | `dBrier` vs B0_recal | **+0.000763** | [-0.001964, +0.004194] | [-0.001266, +0.004324] |

### 5.3 Dec 3–22 Real Kalshi Asks Stratified by `opp_start_c_out` (9 `c_out` games)
- **`KXNBAPTS YES`:** `c_out` (`n=62`, 9g) hit `82.26%` vs ask `80.53%`, `ROI_ceil = +0.07% [-12.96%, +10.73%]` (vs `c_in` `-3.45% [-6.10%, -0.73%]`).
- **`KXNBAPTS NO`:** `c_out` (`n=105`, 9g) hit `84.76%` vs ask `83.74%`, `ROI_ceil = -0.24% [-7.89%, +6.71%]` (vs `c_in` `-2.22% [-4.07%, -0.33%]`).
- **`KXNBAREB YES`:** `c_out` (`n=74`, 9g) hit `79.73%` vs ask `82.77%`, `ROI_ceil = -3.94% [-10.62%, +2.86%]` (vs `c_in` `-2.26% [-4.68%, +0.16%]`).
- **`KXNBAREB NO`:** `c_out` (`n=101`, 9g) hit `79.21%` vs ask `83.96%`, `ROI_ceil = -6.38% [-13.31%, +0.78%]` (vs `c_in` `-1.27% [-3.58%, +1.04%]`).

**Actionable Recommendation:**
1. **KILL** Hypothesis 1 (static/lagged NBA physicality features inside non-linear GBDT alt-line tails for `KXNBAREB`, `KXNBAPTS`, `KXNBABLK`). Do not wire into production or shadow.
2. **Hold** Hypothesis 2 as **INCONCLUSIVE** (do not promote). Re-evaluate only once >=50 strictly pre-tip `opp_start_c_out` team-games accumulate (~late Feb / March 2027), and patch `build_nba_physicality.py`'s `p_pos_wt` grid if it is ever reused.
