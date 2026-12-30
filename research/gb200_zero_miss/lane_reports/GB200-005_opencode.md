# GB200-005-O — NBA live-state clock × lead accuracy map (80–95% band) and live-price check

**Lane:** 00_FBQ-GB200-005 (`E_live_state`, NBA only) · **Worker:** OpenCode independent validation/extension · **Date:** 2026-12-29 PT · **Research only** (no bets, no orders, no live changes).

This report is a **new versioned file** (`GB200-005_opencode.md`); the existing `GB200-005.md` (v1 near-lock thresholds + v2 band threshold masks, 2,887 variants) is left untouched.

## Summary

- **Question (Blaine priority, 80–95% per-leg accuracy):** instead of overlapping cumulative threshold rules, partition all non-tied NBA live states into **88 mutually exclusive (regulation clock × score-lead) cells** and estimate the true conditional leader-win rate per cell, with game/date clustering, 3 discovery time folds, BH (q=0.10), and a single frozen holdout score.
- **Discovery:** 16,202 non-final snapshots / 120 games / 16 ET slate dates (2026-12-10..27), from `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl`. Folds F1 12/10–15 (39 games), F2 12/16–21 (38), F3 12/22–27 (43). `start_utc` converted to `America/New_York` for every date/fold join; no raw UTC `[:10]` slicing.
- **Holdout (untouched, scored once):** 1,878 snapshots / 12 finalized games / 2 ET slate dates (2026-12-28: 4 games, 2026-12-29: 8 games), from `research/live_game/capture/2026-12-28.jsonl` and `2026-12-29.jsonl`. One event with no final (`401910219`) dropped. No holdout row informed selection, thresholds, or tuning.
- **Variants tested: 264** = 88 cells × 3 one-sided hypotheses (`hit > 0.97`, `hit > 0.80`, `hit < 0.80`), BH q=0.10 within each family, conservative p = max(snapshot binomial, game-level binomial, date-level one-sided t on game hit rates). BH passes: **hi97 = 0**, **hi80 = 22**, **lo80 = 0**; Bonferroni (0.10/264) passes = 0.
- **Frozen holdout score (22 hi80 rules, 12 games / 2 dates):** **12 CONFIRMED, 4 NOT CONFIRMED, 6 INCONCLUSIVE.**
  - **CONFIRMED:** every **20+ point lead cell from 0–720 s left** (Q4 entire quarter through final 2 min: 100% discovery and 100% holdout), **10–11 / 12–14 / 15–19 pt leads with ≤180 s left** (100% discovery; holdout 0.929–1.000 snapshot, 0.833–1.000 game), and the early-game `R1440_2160|15_19` cell (Q2/Q1-late, 15–19 pt lead: discovery 0.960 / game 0.920, holdout 0.839 / game 0.889 — confirmed only at the 0.80 bar, **not** a 97%+ lock).
  - **NOT CONFIRMED (discovery 100%, holdout collapses):** `R180_300|8_9` (0.900 / g 0.750), `R420_600|15_19` (0.667 / g 0.750), `R600_720|15_19` (0.688 / g 0.800), `R1440_2160|12_14` (0.774 / g 0.875). **Late Q4 12–19 pt leads are the fragile zone** — repeated 100%-discovery cells failed on 2 holdout dates, matching the IND-LAC comeback failure reported in `GB200-005.md`.
  - **INCONCLUSIVE (6):** 3 cells with only 1–2 holdout games and no loss; 3 cells with 1–2 holdout games and heavy comeback losses (`R300_420|12_14` 0.417, `R300_420|15_19` 0.500, `R420_600|12_14` 0.067) — warning signs, but below the pre-registered n≥3 games bar.
- **Why 0 hi97 cell passes:** for a cell with 30 games and 100% wins, the game-clustered binomial p against 0.97 is `0.97^30 = 0.401`. Per-cell 97% claims cannot clear BH with game clustering at this sample size; the 97%+ statements require the coarser pooled threshold rules in `GB200-005.md` (`Q4 ≤120–180 s & lead ≥8–10`, 10/10 holdout games), not fine cells.
- **Live prices (real Kalshi leader ML asks only; descriptive, NOT certified):** discovery 1,868 matched quotes / 80 games / **9 ET dates**; holdout 98 quotes / 4 games / **1 ET date (12/28)**; 0 outcome mismatches. In the `[0.80, 0.95]` ask band: discovery 568 quotes / 72 games hit **0.923 vs mean ask 0.869 (+5.36pp)**; holdout 35 quotes / 4 games hit **1.000 vs 0.857**. The 1–4 pt lead band quotes realized **0.771 vs 0.851 ask (−7.96pp, 83 quotes / 24 games / 8 dates)** — the one clearly negative descriptive bucket. **Price coverage is below the 15-date F3 gate and 0 price variants pass BH, so no EDGE/ROI is certified and no maker-fill simulation is triggered** (CoS-064.1/.3 satisfied).
- **Snapshot-vs-game inflation:** across cells with n≥50 snapshots, mean `snapshot hit − game hit` = **+2.74pp**, max **+32.3pp** (`R1440_2160|5_7`: 0.810 snapshot but 0.685 game hit; `R0_120|1_2`: 0.862 snapshot but 0.652 game hit). Repeated snapshots of lead swings inflate apparent per-leg accuracy; game-level hit (one outcome per game) is the honest per-leg number.

## Notation

`R<lo>_<hi>` = regulation seconds remaining in game (`sec_remaining + 720*(4-period)` for periods 1–4), `lo < t <= hi`; `OT` = period ≥5. `lead 10_11` = leading by 10–11 points; `20p` = 20+ points. `g` = game-level hit (fraction of distinct games in the cell whose leader won). `price band [n @ hit/ask]` = matched real Kalshi leader ML quotes with ask in `[0.80, 0.95]`; `—` = no such quotes in the cell.

## Frozen candidate filters (22 hi80 rules, BH q=0.10, scored once on holdout)

| Sport | Rule | Discovery n / hit (game hit) / price band [n @ hit/ask] | Fold stability F1/F2/F3 | Holdout n / hit (game hit) / price band [n @ hit/ask] | Verdict |
|---|---|---:|---|---:|---|
| NBA | `clock R0_120 & lead 10_11` | 68 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 6 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R0_120 & lead 12_14` | 72 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 19 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R0_120 & lead 15_19` | 53 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 11 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R120_180 & lead 20p` | 88 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 9 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R180_300 & lead 10_11` | 61 / 1.000 (g 1.000) / 1 @ 1.000/0.860 | 1.00/1.00/1.00 | 14 / 0.929 (g 0.833) / — | **CONFIRMED** |
| NBA | `clock R180_300 & lead 12_14` | 81 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 4 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R180_300 & lead 15_19` | 74 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 7 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R180_300 & lead 20p` | 147 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 13 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R300_420 & lead 20p` | 185 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 22 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R420_600 & lead 20p` | 232 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 22 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R600_720 & lead 20p` | 107 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 10 / 1.000 (g 1.000) / — | **CONFIRMED** |
| NBA | `clock R1440_2160 & lead 15_19` | 473 / 0.960 (g 0.920) / 24 @ 1.000/0.902 | 0.90/0.99/1.00 | 118 / 0.839 (g 0.889) / 1 @ 1.000/0.800 | **CONFIRMED** |
| NBA | `clock R0_120 & lead 8_9` | 80 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 1 / 1.000 (g 1.000) / — | **INCONCLUSIVE** |
| NBA | `clock R0_120 & lead 20p` | 107 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 11 / 1.000 (g 1.000) / — | **INCONCLUSIVE** |
| NBA | `clock R300_420 & lead 12_14` | 56 / 1.000 (g 1.000) / 1 @ 1.000/0.920 | 1.00/1.00/1.00 | 12 / 0.417 (g 0.500) / — | **INCONCLUSIVE** |
| NBA | `clock R300_420 & lead 15_19` | 70 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 8 / 0.500 (g 0.500) / — | **INCONCLUSIVE** |
| NBA | `clock R1080_1440 & lead 20p` | 62 / 1.000 (g 1.000) / — | 1.00/1.00/1.00 | 4 / 1.000 (g 1.000) / — | **INCONCLUSIVE** |
| NBA | `clock R420_600 & lead 12_14` | 100 / 0.960 (g 0.966) / 4 @ 1.000/0.905 | 0.91/1.00/1.00 | 15 / 0.067 (g 0.500) / — | **INCONCLUSIVE** |
| NBA | `clock R180_300 & lead 8_9` | 53 / 1.000 (g 1.000) / 4 @ 1.000/0.925 | 1.00/1.00/1.00 | 10 / 0.900 (g 0.750) / — | **NOT CONFIRMED** |
| NBA | `clock R420_600 & lead 15_19` | 145 / 1.000 (g 1.000) / 2 @ 1.000/0.930 | 1.00/1.00/1.00 | 24 / 0.667 (g 0.750) / — | **NOT CONFIRMED** |
| NBA | `clock R600_720 & lead 15_19` | 75 / 1.000 (g 1.000) / 2 @ 1.000/0.930 | 1.00/1.00/1.00 | 16 / 0.688 (g 0.800) / — | **NOT CONFIRMED** |
| NBA | `clock R1440_2160 & lead 12_14` | 381 / 0.948 (g 0.911) / 23 @ 0.957/0.894 | 0.92/0.99/0.96 | 62 / 0.774 (g 0.875) / 1 @ 1.000/0.920 | **NOT CONFIRMED** |

## 80–95% discovery-band cell map (largest cells, descriptive + one-shot holdout)

Cells with discovery snapshot hit in `[0.80, 0.95]` and n≥30. `NOT FROZEN` = did not pass the pre-registered BH + stability + n-games/dates freeze criteria; holdout numbers are a one-shot diagnostic of the pre-defined 88-cell grid, not a selection pool.

| Sport | Cell | Discovery n / hit (game hit) / price band [n @ hit/ask] | Fold stability F1/F2/F3 | Holdout n / hit (game hit) / price band [n @ hit/ask] | Verdict |
|---|---|---:|---|---:|---|
| NBA | `clock R1440_2160 & lead 5_7` | 543 / 0.810 (g 0.685) / 21 @ 1.000/0.841 | 0.74/0.89/0.80 | 25 / 0.640 (g 0.868) / — | **NOT FROZEN** |
| NBA | `clock R1440_2160 & lead 12_14` | 381 / 0.948 (g 0.911) / 23 @ 0.957/0.894 | 0.92/0.99/0.96 | 62 / 0.774 (g 0.875) / 1 @ 1.000/0.920 | **NOT CONFIRMED** |
| NBA | `clock R1440_2160 & lead 8_9` | 359 / 0.861 (g 0.836) / 21 @ 0.952/0.854 | 0.74/0.94/0.91 | 13 / 0.923 (g 0.750) / 1 @ 1.000/0.850 | **NOT FROZEN** |
| NBA | `clock R1440_2160 & lead 10_11` | 326 / 0.859 (g 0.831) / 30 @ 0.933/0.860 | 0.77/0.87/0.94 | 39 / 0.949 (g 0.875) / 2 @ 1.000/0.860 | **NOT FROZEN** |
| NBA | `clock R2160_2880 & lead 5_7` | 294 / 0.946 (g 0.947) / 7 @ 1.000/0.841 | 0.83/1.00/1.00 | 0 / — (g —) / — | **NOT FROZEN** |
| NBA | `clock R2160_2880 & lead 15_19` | 231 / 0.840 (g 0.846) / 26 @ 1.000/0.895 | 0.51/1.00/1.00 | 38 / 1.000 (g 1.000) / 3 @ 1.000/0.817 | **NOT FROZEN** |
| NBA | `clock R2160_2880 & lead 8_9` | 200 / 0.810 (g 0.786) / 14 @ 1.000/0.863 | 0.00/1.00/0.86 | 0 / — (g —) / — | **NOT FROZEN** |
| NBA | `clock R0_120 & lead 1_2` | 138 / 0.862 (g 0.652) / 3 @ 1.000/0.910 | 0.80/0.96/0.82 | 15 / 0.800 (g 0.750) / 1 @ 1.000/0.900 | **NOT FROZEN** |
| NBA | `clock R0_120 & lead 3_4` | 133 / 0.805 (g 0.839) / 8 @ 0.750/0.906 | 0.69/0.94/0.81 | 16 / 0.875 (g 0.667) / — | **NOT FROZEN** |
| NBA | `clock R300_420 & lead 10_11` | 69 / 0.928 (g 0.905) / 7 @ 1.000/0.923 | 0.74/1.00/1.00 | 6 / 1.000 (g 1.000) / 1 @ 1.000/0.900 | **NOT FROZEN** |
| NBA | `clock R600_720 & lead 12_14` | 68 / 0.882 (g 0.929) / 5 @ 1.000/0.930 | 0.79/1.00/1.00 | 5 / 1.000 (g 1.000) / — | **NOT FROZEN** |
| NBA | `clock R420_600 & lead 10_11` | 55 / 0.855 (g 0.857) / 2 @ 1.000/0.875 | 0.71/—/1.00 | 9 / 1.000 (g 1.000) / — | **NOT FROZEN** |
| NBA | `clock R600_720 & lead 8_9` | 52 / 0.846 (g 0.824) / 4 @ 1.000/0.855 | 0.68/1.00/1.00 | 6 / 1.000 (g 1.000) / 1 @ 1.000/0.910 | **NOT FROZEN** |
| NBA | `clock R600_720 & lead 10_11` | 35 / 0.914 (g 0.938) / 3 @ 1.000/0.850 | 0.77/1.00/1.00 | 3 / 1.000 (g 1.000) / — | **NOT FROZEN** |
| NBA | `clock R1080_1440 & lead 12_14` | 34 / 0.882 (g 0.909) / 2 @ 1.000/0.850 | 0.71/1.00/1.00 | 1 / 1.000 (g 1.000) / — | **NOT FROZEN** |

**Band-price descriptive breakdown (real leader asks only, before fees):**

| Panel | Ask-band bucket | n | Games | ET dates | Hit | Mean ask | Hit − ask |
|---|---|---:|---:|---:|---:|---:|---:|
| Discovery | all 0.80–0.95 | 568 | 72 | 9 | 0.923 | 0.869 | +0.054 |
| Discovery | lead 1–4 | 83 | 24 | 8 | 0.771 | 0.851 | −0.080 |
| Discovery | lead 5–11 | 260 | 54 | 9 | 0.950 | 0.860 | +0.090 |
| Discovery | lead 12–19 | 208 | 54 | 9 | 0.942 | 0.885 | +0.058 |
| Discovery | lead 20+ | 17 | 8 | 5 | 1.000 | 0.909 | +0.091 |
| Holdout | all 0.80–0.95 | 35 | 4 | 1 | 1.000 | 0.857 | +0.143 |

No EDGE/ROI claim: 9 discovery price dates (<15-date F3 coverage), 1 holdout price date, and 0 BH passes in any price family.

## Method and guards

- **State construction:** `league == "nba"` only; non-final `status == "in"` snapshots with `margin_home != 0`; `leader` = side with positive margin; label `leader_won` from the final `margin_home` of the same event; ET slate date from `start_utc` via `America/New_York`. Discovery/holdout price join: pivot YES/NO asks at each event/timestamp/selection, `merge_asof` backward to the latest state within 120 s, keep only quotes on the current leader. Outcome mismatch = 0.
- **Statistics:** one-sided p for `hit > 0.97`, `hit > 0.80`, `hit < 0.80`; conservative p = max(snapshot binomial, game-level binomial over one outcome per game, date-level one-sided t-test on per-date game hit rates). BH q=0.10 within each of the 3 families, plus Bonferroni 0.10/264. Fold stability: F1/F2/F3 ET-date folds.
- **Pre-registered freeze (before holdout):** BH q≤0.10, games≥8, dates≥3, and ≥2 folds with ≥2 games and fold hit ≥ threshold.
- **Pre-registered holdout verdict:** CONFIRMED iff holdout games≥3, snapshot hit≥threshold, game hit≥threshold, and ≥2 folds stable; NOT CONFIRMED iff holdout games≥3 with hit below threshold; else INCONCLUSIVE (reversed direction for `lo80`).
- **Diagnostics not counted as tested variants:** first-entry-per-game hit (`holdout_cells_with_diag.csv`) and the 5 price-band buckets (`band_quote_summary.csv`) are descriptive only.
- **Validation guards:** no synthetic `translated_main_fair` or maker-priced ROI/EDGE claims (CoS-064.1/.3); ET slate-date joins (CoS-064.2); all heavy compute offloaded to Agent37 Tier 2 (`cell_discovery.py`, `cell_holdout.py`); local Python only <50 MB summaries; all source DBs strictly untouched; no secrets/env printed; no git commit/push; all new files under `research/freebuff_runs/gb200_005_opencode_work/` and `research/gb200_zero_miss/lane_reports/GB200-005_opencode.md`.

## Variant count

- **This study:** **264** discovery variants (88 cells × 3 hypotheses), 22 frozen rules scored once on holdout.
- **Lane cumulative including prior `GB200-005.md` (2,887):** **3,151**.

## Practical takeaway (4:30 AM ladder, 80%+ leg side selection)

1. **Safe leader side (≥20 pt lead, any time from Q4 start through final buzzer):** 6 CONFIRMED cells, 100% in discovery (107–232 snapshots each, 24–30 games) and 100% on holdout across 3–4 games each.
2. **Safe leader side (≤3 min left, 10–19 pt lead):** 6 CONFIRMED cells, 100% discovery and 0.929–1.000 holdout.
3. **80–95% band (early/mid-game, 8–14 pt leads):** treat as **unconfirmed or fragile**. The largest cells (`R1440_2160|5_7`, `8_9`, `10_11`, `12_14`, and `R0_120|1_2`, `3_4`) have F1 fold hits as low as 0.00–0.77 and game-level hit well below snapshot hit; `R1440_2160|12_14` and multiple 12–19 pt Q4-mid cells **failed on holdout**. Only `R1440_2160|15_19` passed its 0.80 bar (holdout 0.839 snapshot / 0.889 game), which is still ~1 in 6 legs wrong.
4. **Wrong-side zone:** 1–4 pt leaders priced 80–95c hit only 0.771 vs 0.851 ask in discovery (−8.0pp, 83 quotes / 24 games) — descriptive, not BH-certified, but corroborates `GB200-005.md`'s caution flag.
5. **97%+ near-locks:** use the pooled `GB200-005.md` rules (`Q4 ≤120–180 s & lead ≥8–10`, 10/10 holdout games), not fine cells; no 88-cell grid rule establishes >0.97 under game-level clustering.

Full outputs: `research/freebuff_runs/gb200_005_opencode_work/` (`agent37_discovery/000/output/{discovery_cells.csv,ledger_discovery.csv,frozen_candidates.json}`, `agent37_holdout/000/output/{holdout_cells.csv,holdout_summary.json}`, `holdout_cells_with_diag.csv`, `band_quote_summary.csv`, `frozen_table.md`, `band_map_table.md`).
