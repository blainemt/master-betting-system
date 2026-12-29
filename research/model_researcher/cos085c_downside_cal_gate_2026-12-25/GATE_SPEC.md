# Bet Placer Empirical OOS 85%+ / 90%+ Gate Specification (CoS-085B / CoS-085C)

**Status:** Paper/OOS-verified specification for Bet Placer (`346c4e9d`). Zero live wiring until Bet Placer integrates and passes unit tests.
**Artifact to load:** `research/model_researcher/cos085c_downside_cal_gate_2026-12-25/empirical_oos_gate_table.json`
**Default behavior:** **FAIL-CLOSED (`DENY`)** for any missing, sparse, unverified, or overridden cell.

---

## 1. Purpose

Prevent Bet Placer from labeling or placing any leg as `85%+` or `90%+` based on unverified `model_p`, ask-anchored `p_cal`, or `*PROT` labels when the real settled Kalshi hit rate for that `(sport, is_prot, market_family, side, ask_band)` cell does not empirically support `85%+` or `90%+`.

Had this gate been active on Dec 25, 2026, **all 5 missed MIA@BOS legs** (Giannis 8+ reb, Klay 2+ 3PM, Klay 10+ PRA, Davion Mitchell 4+ ast, Paul George 10+ pts — all `nba|PROT|yes`) would have been **hard-blocked** from `85%+` and `90%+` ladders.

---

## 2. Exact Lookup & Eligibility Contract

Given a candidate leg with fields `(sport, series, side, bid, ask, p_cal)`:

1. **Normalize keys:**
   - `sport` in `{"nba", "nfl", "nhl", "ncaab", "ncaaf"}` (`cbb -> ncaab`, `cfb -> ncaaf`).
   - `side` in `{"yes", "no"}` — **NEVER pool YES and NO**.
   - `is_prot = "PROT" if series.endswith("PROT") else "STD"` — **NEVER pool `*PROT` with `STD`**.
   - `ask_band` in `{"0.70-0.75", "0.75-0.80", "0.80-0.85", "0.85-0.90", "0.90-0.95", "0.95-0.99"}`.
   - `mid = 0.5 * (bid + ask)` (require `0 < bid <= ask < 1`; if `bid` missing -> **DENY**).

2. **Hard pre-checks (before table lookup):**
   - **Block low-ask / low-floor leakage:**
     - To qualify for `85%+`: require `ask >= 0.85` (or `ask >= 0.80` ONLY if cell passes `gate_85_pass` — currently NO `0.80-0.85` cell passes) AND `mid >= 0.83`.
     - To qualify for `90%+`: require `ask >= 0.90` AND `mid >= 0.88`.
     - **Hard ban on `floor=0.70` and `floor=0.75`** legs for any `85%+` / `90%+` ticket (empirical YES hit rates: `69.6%` and `76.9%`, `-10.3pp` and `-7.7pp` vs ask).
   - **No `allow_model_below_side_ask` override on `85%+` / `90%+` YES legs** unless explicitly logged AND still passing the empirical table below.
   - **Block wide-spread ask inflation:** require `(ask - bid) <= 0.04` on `85%+` / `90%+` legs (Giannis 8+ reb had `bid=0.85, ask=0.90`, spread `5c`, `mid=0.875` masquerading as `90%`!).

3. **Table lookup (strict fail-closed conjunction):**
   Look up cell `k_prot = f"{sport}|{is_prot}|{side}|{ask_band}"` in `dataset_a_live_combos.by_sport_prot_side_ask` AND (if `series` is present with `n_unique >= 30`) `k_ser = f"{sport}|{series}|{side}|{ask_band}"` in `dataset_a_live_combos.by_series_side_ask`, AND cross-check `k_ft = f"{sport}|{side}|{ask_band}"` in `dataset_b_forward_tracker.by_sport_side_ask` (when that sport/side exists in Dataset B).

   A cell passes **`gate_85_pass`** iff ALL hold on deduplicated unique contracts:
   - `n_unique_contracts >= 30` AND `n_dates >= 7`
   - `empirical_hit_rate >= 0.85`
   - `wilson_95_lo >= 0.80` AND `cluster_boot_95_lo >= 0.80` (`B=2000`, clustered by `slate_date_et`)
   - `mean_ask >= 0.80`
   - If `mean_p_cal` present: `cal_error_vs_pcal >= -0.025`

   A cell passes **`gate_90_pass`** iff ALL hold on deduplicated unique contracts:
   - `n_unique_contracts >= 30` AND `n_dates >= 7`
   - `empirical_hit_rate >= 0.90`
   - `wilson_95_lo >= 0.85` AND `cluster_boot_95_lo >= 0.85` (`B=2000`, clustered by `slate_date_et`)
   - `mean_ask >= 0.85`
   - If `mean_p_cal` present: `cal_error_vs_pcal >= -0.025`

   **Conjunction rule:**
   - If `k_prot` is missing or `False` -> **DENY**.
   - If `k_ser` exists with `n_unique >= 30` and is `False` -> **DENY** (series-level override cannot be masked by sport rollup).
   - If `k_ft` exists in Dataset B and is `False` -> **DENY** (prospective forward-tracker disagreement blocks promotion; e.g., `nba|no|0.95-0.99` hits `93.09%` vs `ask=0.966`, `cal_error_vs_pcal = -2.76pp` in Dataset B).

---

## 3. Current PASS / FAIL Matrix (as of 2026-12-25)

### PASS `90%+` (Verified in Dataset A AND not contradicted by Dataset B)
| Cell | Dataset A `n_u` (dates) | Dataset A Hit (boot 95% lo) | Dataset B `n_u` (dates) | Dataset B Hit (boot 95% lo) | Status |
|---|---:|---:|---:|---:|---|
| `nba\|STD\|no\|0.90-0.95` | 854 (21d) | 92.39% (90.77%) | 1,825 (16d) | 91.29% (90.30%) | **PASS 90%+** |
| `nba\|STD\|yes\|0.90-0.95` | 560 (32d) | 91.61% (89.04%) | 884 (17d) | 90.16% (88.70%) | **PASS 90%+** (STD only; NEVER `*PROT`) |
| `nba\|STD\|yes\|0.95-0.99` | 137 (17d) | 95.62% (92.55%) | 226 (17d) | 92.92% (90.20%) | **PASS 90%+** (STD only; NEVER `*PROT`) |
| `nhl\|STD\|no\|0.90-0.95` | 321 (15d) | 93.15% (91.33%) | 588 (14d) | 90.65% (89.30%) | **PASS 90%+** |
| `nhl\|STD\|no\|0.95-0.99` | 65 (9d) | 93.85% (90.54%) | 43 (12d)* | 95.35% (83.30%)* | **PASS 85%+** (90%+ borderline: Dataset B `boot_lo=83.3%` < 85%) |
| `ncaab\|STD\|no\|0.90-0.95` | 140 (9d) | 92.86% (87.29%) | 1,641 (19d) | 90.55% (88.70%) | **PASS 90%+** (note: CBB excluded from Kalshi parlays) |

**Note on `nba|STD|no|0.95-0.99`: passes Dataset A (96.48%, n=227, 13d), but FAILS Dataset B by `ask_band` (93.09% vs p_cal 95.9%, `err_p = -2.76pp`, n=1,202, 16d). Passes Dataset B by `p_cal_band` (95.39%, n=867, 16d). Require `mid >= 0.94` for 90%+.*

### PASS `85%+` (Additional cells passing `85%+` but NOT `90%+`)
| Cell | Dataset A `n_u` (dates) | Dataset A Hit (boot 95% lo) | Dataset B `n_u` (dates) | Dataset B Hit (boot 95% lo) | Status |
|---|---:|---:|---:|---:|---|
| `nba\|STD\|no\|0.85-0.90` | 647 (21d) | 88.72% (85.71%) | 1,738 (16d) | 85.96% (84.80%) | **PASS 85%+** |
| `nba\|STD\|yes\|0.85-0.90` | 461 (30d) | 88.50% (85.00%) | 955 (16d) | 87.85% (85.50%) | **PASS 85%+** (STD only; NEVER `*PROT`) |
| `nhl\|STD\|no\|0.85-0.90` | 380 (19d) | 88.16% (85.10%) | 499 (14d) | 86.37% (82.60%) | **PASS 85%+** |

### HARD DENY (FAILS BOTH `85%+` AND `90%+` TODAY)
- **ALL `nba|PROT|yes` cells:** `0.90-0.95` hits **84.12%** (`n=170, 4d, -8.03pp` vs ask); `0.80-0.85` hits **75.79%** (`n=95, 4d, -6.69pp`); `0.75-0.80` hits **45.00%** (`n=20, 2d, -31.60pp`); `0.85-0.90` has only 5 dates (<7).
- **ALL `nfl` cells (`yes` and `no`, `STD` and `PROT`):** `nfl|yes|0.85-0.90` hits **79.49%** (`-7.36pp`); `nfl|yes|0.90-0.95` hits **72.73%** (`-19.00pp`); `nfl|no|0.85-0.90` hits **82.93%** (`-3.83pp`); `nfl|no|0.90-0.95` has only 5 dates (<7).
- **ALL `ncaab|yes` cells:** Dataset A `0.85-0.90` **84.00%** (`-3.20pp`), `0.90-0.95` **86.92%** (`-5.27pp`); Dataset B `p_cal 0.85-0.90` **82.19%** (`-5.79pp`), `0.90-0.95` **87.68%** (`-4.51pp`).
- **ALL `nhl|yes` cells:** sparse/unverified (`n <= 23`, `<= 7` dates).
- **ALL `ask < 0.85` cells** across every sport and side (not one `0.70-0.75`, `0.75-0.80`, or `0.80-0.85` cell passes `85%+`!).

---

## 4. Refresh & Governance
- Re-run `audit_and_calibrate.py` weekly (read-only) to refresh `empirical_oos_gate_table.json`.
- Never relax `min_unique_contracts = 30`, `min_dates = 7`, or the `DENY` default without a preregistered OOS study.
- Pair with a **per-game leg cap** (<= 2 legs per game per ticket; <= 3 tickets sharing any single player/game) so a single blowout cannot wipe out 11/12 tickets simultaneously.
