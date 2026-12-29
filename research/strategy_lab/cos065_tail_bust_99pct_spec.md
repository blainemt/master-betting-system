# Preregistered Spec: CoS-065 Track 3 — Tail-Bust Exclusion Rules & Empirical 99%+ Leg Filters (YES & NO)

- **Project / Directive:** CoS-065 Track 3 (Blaine directive `t2691u–t2693u`, CoS `b700f00bc`, Strategy Lab, 0 live wiring)
- **Date Preregistered:** 2026-12-23 (PT)
- **Deterministic Seed:** `20261223` | **Cluster Bootstrap Replicates:** `B = 2,000` (game-clustered & date-clustered 95% CIs)
- **Exact Formal Cell Count (`N_cells`):** `120` (all 120 cells jointly controlled via Benjamini-Hochberg FDR `q` and Holm-Bonferroni `p_holm`)

---

## 1. Hard Guardrails (CoS-064 Compliance & Zero-Leakage)

1. **NO `translated_main_fair` synthetic-ask ROI claims:** Multi-season historical evaluation on `research/freebuff_runs/fs_parlay_legs.parquet` (`2023-24`, `2024-25`, `2025-26` NBA) reports **hit rate, bust rate, relative bust-rate reduction %, retention %, and Wilson / game- & date-clustered 95% CIs ONLY** — zero ROI or EV claims from synthetic asks.
2. **ET `slate_date` joins + Full Multi-Date Dec-2026 Real-Kalshi Panel (F3):**
   - Join `research/model_continuous/quote_time_log/log/snap_*.parquet` + `research/forward_tracker/results.jsonl` + `data/raw/nba_box/*.json` using `America/New_York` (ET) game dates (`_utc_to_et_date`).
   - Explicitly drop `scalar` / `void_scalar` settlements (`result not in {'yes', 'no'}`) AND exclude DNPs (`dnp == 1` or `min <= 0`).
   - Liquid pre-tip filter: `pregame == True`, `minutes_to_tip >= 5.0`, `0.01 <= bid <= ask <= 0.99`, `spread = ask - bid <= 0.05`. Latest pre-tip snapshot per `(ticker, side)`.
   - Exclude `11-28` and `11-29` across all panels. Flag `TOO SHORT` if `n_days < 14`.
3. **`shadow_quotes.db` (`?mode=ro`) Fill-Conditional Adverse-Selection Simulation for Maker:**
   - All maker ROI claims use `research/line_movement/shadow_logger/shadow_quotes.db?mode=ro` at `T-60m` and `T-30m` pre-tip across all available settled NBA nights.
   - Resting bids: `passive_bid` (`L = bid`) and `penny_bid_plus_1c` (`L = min(bid + 0.01, max(0.01, ask - 0.01))`).
   - Strict fill condition: `fut_ask_min <= L + 1e-9` (later pre-tip snapshot's ask crosses our resting bid).
   - Report `fill_rate`, `E[y | all]`, `E[y | filled]`, `E[y | unfilled]`, adverse-selection gap (`E[y | filled] - E[y | all]` and `E[y | filled] - E[y | unfilled]`), and fill-conditional maker ROI under BOTH exact (`0.0175 * p * (1 - p)`) and ceil (`ceil(1.75 * p * (1 - p)) / 100`) fees.
4. **Exact Kalshi Taker Fees:** Report BOTH exact (`0.07 * p * (1 - p)`) and conservative ceil (`ceil(7.0 * p * (1 - p)) / 100`) taker fees on all real-Kalshi F3 cells.
5. **Zero Leakage:** All rolling player/team priors use strictly prior games (`date < game_date`). Walk-forward models train strictly on prior seasons (`F1`: train `2023-24` -> OOS `2024-25`; `F2`: train `2023-24..2024-25` -> OOS `2025-26`; `F3`: train `2023-24..2025-26` -> OOS Dec-2026 real Kalshi).
6. **Read-Only Discipline:** Zero access to `master.db`, `pm.db`, `snapshots.db`, live daemons, or live models. Read-only SQLite `?mode=ro` on `shadow_quotes.db` only.

---

## 2. Track 1 — Tail-Bust Exclusion Rules (YES & NO)

Evaluated on high-probability bands (`fair >= 0.85`, `>= 0.90`, `>= 0.93` on historical OOS `F1+F2`; `ask >= 0.85`, `>= 0.90` on Dec-2026 real-Kalshi F3). Target benchmark: `>= 80%` and `>= 90%` relative bust-rate reduction (`1 - bust_filt / bust_base`) while preserving actionable retention and positive OOS lift.

- **`R1_LOW_COUNT_DISCRETE` (Low-count discrete stat variance):**
  - **NO:** Exclude `(stat == 'ast' & line <= 3.5) | (stat == 'tpm' & line <= 1.5) | (stat == 'reb' & line <= 3.5)`.
  - **YES:** Exclude `(stat in {'ast', 'tpm'}) & (prior_sd / max(prior_mean, 0.5) >= 0.65)`.
- **`R2_USAGE_ROLE_SPIKE` (Teammate-out usage spike & starter/bench role flips):**
  - **NO (Historical):** Exclude `(prior_min_sd >= 6.5) | (0.15 <= prior_role_rate <= 0.85) | (prior_n < 10)` (where `prior_role_rate` is `f_pct_min24` on Hist and `prior_starter_rate` on F3).
  - **NO (Dec-2026 F3):** Same plus live teammate-out shock `(proj_minutes - prior_min_mean >= 3.5)`.
  - **YES (Historical):** Exclude `(prior_min_sd >= 6.5) | (0.15 <= prior_role_rate <= 0.85) | (prior_n < 10)`.
  - **YES (Dec-2026 F3):** Same plus minute-truncation/injury shock `(proj_minutes - prior_min_mean <= -3.5) | (injury_status not in {'Not listed', '', 'None'})`.
- **`R3_OT_BLOWOUT_RISK` (OT & blowout competing risks):**
  - **NO:** Exclude `(abs_spread <= 3.5)` [OT inflation risk] OR `(abs_spread >= 10.5 & prior_min_mean < 24.0)` [blowout garbage-time bench spike].
  - **YES:** Exclude `(abs_spread >= 9.5)` [Q4 blowout starter pull].
- **`R4_OVERDISPERSION_FAT_TAIL` (Stat overdispersion / thin cushion):**
  - **NO:** Exclude `(prior_sd^2 / max(prior_mean, 0.5) >= 1.8) | ((line - prior_mean) / max(prior_sd, 0.5) < 1.5)`.
  - **YES:** Exclude `((prior_mean - line) / max(prior_sd, 0.5) < 1.2) | (prior_min_mean < 24.0)`.
- **`R5_CORE`:** Exclude `R1 | R2`.
- **`R5_COMPOSITE`:** Exclude `R1 | R2 | R3 | R4`.

---

## 3. Track 2 — Empirical 99%+ Leg Filters (YES & NO)

Evaluated strictly OOS on `F1` (`2024-25`), `F2` (`2025-26`), pooled `F1+F2`, and `F3` (Dec-2026 real Kalshi):

1. **`F99_NO_EXTREME_PTS_ROLE`:** `NO`, `stat == 'pts'`, `p_ref >= 0.95`, `line >= 19.5`, `prior_min_mean <= 28.0`, `(line - prior_mean) / max(prior_sd, 1.0) >= 2.2`, passes `R2`.
2. **`F99_NO_MULTI_STAT_SAFE`:** `NO`, `p_ref >= 0.95`, passes `R1 & R2`, `(line - prior_mean) / max(prior_sd, 0.5) >= 2.0`.
3. **`F99_NO_LOGIT_99`:** Strictly IS-fit L2 Logistic Regression (standardized causal features: `logit(p_ref)`, `z_cushion`, `cv`, `overdisp`, `prior_min_mean`, `prior_min_sd`, `prior_role_rate`, `abs_spread`, `is_low_count`, stat one-hots; `C=0.5`), selecting OOS `p_hat >= 0.990`.
4. **`F99_YES_STAR_FLOOR_PTS`:** `YES`, `stat == 'pts'`, `p_ref >= 0.93`, `prior_min_mean >= 32.0`, `prior_min_sd <= 5.5`, `prior_role_rate >= 0.90`, `abs_spread <= 9.0`, `(prior_mean - line) / max(prior_sd, 1.0) >= 1.8`.
5. **`F99_YES_MULTI_STAT_SAFE`:** `YES`, `p_ref >= 0.95`, `prior_min_mean >= 30.0`, `prior_min_sd <= 5.5`, `abs_spread <= 9.0`, `(prior_mean - line) / max(prior_sd, 0.5) >= 1.8`, passes `R2`.
6. **`F99_YES_LOGIT_99`:** Strictly IS-fit L2 Logistic Regression on YES legs, selecting OOS `p_hat >= 0.990` (reporting `p_hat >= 0.980` diagnostically if `n == 0` at `0.990`).

Where `p_ref = fair` on Historical OOS (`F1`/`F2`) and `p_ref = ask` on Dec-2026 Real-Kalshi (`F3`).

---

## 4. Track 3 — `shadow_quotes.db` Empirical Maker Adverse-Selection Simulation

Horizons: `T-60m`, `T-30m`. Posting styles: `passive_bid`, `penny_bid_plus_1c`. Sides: `NO`, `YES`. Band: `ask >= 0.85` (plus `ask >= 0.90` diagnostic). Strategies: `BASE`, `R5_CORE` (keep non-`R1|R2`), `R5_COMPOSITE` (keep non-`R1|R2|R3|R4`).

---

## 5. Exact Formal Cell Accounting (`N_cells = 120`)

1. Track 1 Historical OOS (`F1+F2` pooled): `2 sides x 3 bands (0.85/0.90/0.93) x 6 rules` = **36 cells** (`H1: hit_filt > hit_base`, game-clustered bootstrap p-value).
2. Track 1 Dec-2026 Real-Kalshi (`F3`): `2 sides x 2 bands (0.85/0.90) x 6 rules` x `2 metrics (hit_filt > hit_base, taker_ceil_ROI > 0)` = **48 cells**.
3. Track 2 Empirical 99%+ Filters: `6 filters x 2 panels` (`Hist F1+F2: hit > baseline_0.95` [6 cells] + `F3 Dec-2026: taker_ceil_ROI > 0` [6 cells]) = **12 cells**.
4. Track 3 Maker Adverse-Selection Sim (`shadow_quotes.db` RO): `2 horizons x 2 posting styles x 2 sides x 3 strategies (BASE, R5_CORE, R5_COMPOSITE at ask >= 0.85)` = **24 cells** (`H1: fill_conditional_maker_ceil_ROI > 0`).
- **Total `N_cells` = `36 + 48 + 12 + 24 = 120`.**

## 6. Promotion / Verdict Gates

- **`PROMOTE_SPEC`**: Real-Kalshi F3 (`n_days >= 14`) taker ceil-fee ROI > 0 OR `shadow_quotes.db` fill-conditional maker ceil-fee ROI > 0 with game- & date-clustered 95% CI > 0 AND BH `q <= 0.05` (and Holm `p_holm <= 0.05` noted).
- **`VETO_KEEP`**: Real-Kalshi ROI does not turn positive, OR a tail-bust exclusion rule delivers statistically significant OOS hit-rate lift / bust-rate reduction (`BH q <= 0.05`, consistent across F1/F2 and F3) as a defensive leg-veto rule (reducing busts on high-prob legs without claiming standalone positive ROI).
- **`SHADOW_LEAD`**: Positive point estimate on real asks or bust reduction `>= 50%` on F3, but CIs cross 0 or `n_days < 14` or fails BH/Holm.
- **`NO_EDGE`**: Fails both ROI and defensive veto gates (or bust reduction is purely mechanical via raising average `fair`/`ask` with zero calibration/ROI gain).
