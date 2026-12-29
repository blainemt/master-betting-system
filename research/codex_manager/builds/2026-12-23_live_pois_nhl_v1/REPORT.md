# REPORT — `live_pois_nhl_v1` (frozen, PAPER ONLY)

- **Built:** 2026-12-23 (PT) by Codex Manager as Grok work (Codex usage-limit outage active).
- **Design prereg:** `research/live_game/PREREG_live_gauss_v1.md` (Dec 9 2026).
- **Prereg + Kalshi rules check committed first:** commit `ce7192f62` (before fetching/fitting/evaluating).
- **Freeze timestamp:** `2026-12-23T17:20:53.020962Z` (`FREEZE.json`).
- **Prohibitions honored:** zero Kalshi prices/asks read; zero `live_p` legs graded; zero DB writes; zero edits under `research/live_game/`.

## 1. Kalshi primary-source contract rules (required before freeze)
Verified directly from Kalshi's official regulatory PDFs linked by `/trade-api/v2/series/*` (SHA-256 pinned in `CONTRACT_RULES_CHECK.md` and `FREEZE.json`) and live `rules_secondary` metadata:
- `KXNHLGAME` (`NHLWINNINGINPERIOD.pdf`), `KXNHLSPREAD` (`NHLSPREADS.pdf`), and `KXNHLTOTAL` (`NHLTOTALS.pdf`) all define full-game duration to include **regulation, overtime, and shootout**.
- **Both sudden-death OT goals and shootout wins award exactly +1 goal to the winning team** (no other shootout attempt counts). Therefore any regulation tie resolves to `(f+1, f)` w.p. `p_home_ot_so` or `(f, f+1)` w.p. `1 - p_home_ot_so`.

## 2. Dataset & Frozen Parameters (`params.json`)
- **Source:** public ESPN NHL 2026-27 regular-season scoreboard + summary API (`site.api.espn.com`), dates `2026-10-01`..`2026-12-22` (cutoff `< 2026-12-23T08:00:00Z`). Local cached gzipped summaries under `nhl_raw/` (1.9 MB, gitignored).
- **Filter:** **442 / 442** completed regular-season games usable, **0 skipped** (all reconciled exactly with official final scores; 100 OT/SO games = 22.62%, of which 37 went to shootout).
- **Clock direction detected:** `UP` (elapsed seconds in period; verified across multi-goal periods).
- **Exact Poisson MLE (26,520 regulation minute snapshots = 442 × 60):**
  - `lambda_home = 0.00089814` goals/s (implied 60-min reg mean **3.2333**; actual reg avg **3.0973**)
  - `lambda_away = 0.00089797` goals/s (implied 60-min reg mean **3.2327**; actual reg avg **3.0475**)
  - `lambda_pooled = 0.00089806` goals/s, `home_offset = +0.00000009` goals/s
  - `p_home_ot_so = 0.5800` (58 home wins / 100 OT+SO games)
  - Note: snapshot-grid MLE is ~4.4% above raw game avg because P2 (2.152/gm) and P3 (2.143/gm) score more than P1 (1.851/gm) and appear in more remaining-time snapshots.

## 3. Unit Tests (`test_model.py`)
**8/8 passed** in 0.003 s: market scope rejection (`TEAMTOTAL`, `PROPS`), bad-input validation, regulation seconds remaining, exact Kalshi OT/SO +1 goal rule at regulation end and in OT, decided regulation end, complementary probabilities + `SPREAD line=1 == ML`, monotonicity/bounds, and non-tied finalized OT state.

## 4. Chronological 85/15 Dev Holdout (`results/dev_holdout.json`; DEV ONLY, never promotion evidence)
- Dev-train: **375 games** (`2026-10-01`..`2026-11-23`); holdout: **67 games** (`2026-11-23`..`2026-12-22`), 9,648 evaluations (24 snapshots/game × 6 contracts).
- **Overall:** Brier **0.14066** vs baseline 0.25009; log loss **0.41811** vs baseline 0.69333; `mean(p - y) = -0.03290`.

| Market | n | mean_p | hit_rate | p - y | Brier (base) | LogLoss (base) |
|---|---|---|---|---|---|---|
| `ML_home` | 1,608 | 0.5191 | 0.4925 | +0.0265 | 0.1585 (0.2512) | 0.4668 (0.6956) |
| `SPREAD_home_2` (-1.5) | 1,608 | 0.2791 | 0.2985 | -0.0194 | 0.1142 (0.2094) | 0.3450 (0.6097) |
| `SPREAD_away_2` (-1.5) | 1,608 | 0.2475 | 0.2985 | -0.0510 | 0.1395 (0.2095) | 0.4145 (0.6097) |
| `TOTAL_5` (>4.5) | 1,608 | 0.7857 | 0.8358 | -0.0501 | 0.0953 (0.1374) | 0.2968 (0.4470) |
| `TOTAL_6` (>5.5) | 1,608 | 0.5528 | 0.5970 | -0.0442 | 0.1610 (0.2406) | 0.4755 (0.6742) |
| `TOTAL_7` (>6.5) | 1,608 | 0.4334 | 0.4925 | -0.0592 | 0.1755 (0.2500) | 0.5102 (0.6931) |

- **By period:** P1 Brier 0.1973 (LL 0.5747, p-y -0.0093), P2 Brier 0.1520 (LL 0.4584, p-y -0.0322), P3 Brier 0.0931 (LL 0.2803, p-y -0.0499), P3 last 5m Brier 0.0812 (LL 0.2408, p-y -0.0554).
- **Overall calibration bins:** `[0.0,0.2)` 6.4% vs 9.3% (-2.9 pp); `[0.2,0.4)` 29.4% vs 35.2% (-5.8 pp); `[0.4,0.6)` 50.1% vs 52.3% (-2.1 pp); `[0.6,0.8)` 69.4% vs 75.2% (-5.8 pp); `[0.8,1.0)` 94.8% vs 95.8% (-1.1 pp).
- **Diagnostic notes (no retuning performed after seeing holdout):**
  - `TOTAL_5/6/7` and `SPREAD_away_2` are ~4–6 pp conservative (`mean_p < hit_rate`) because actual train/holdout hit rates (`TOTAL_5`: 82.4%/83.6%, `TOTAL_6`: 59.5%/59.7%, `TOTAL_7`: 48.8%/49.3%) exceed homogeneous Poisson expectations; in particular, P3 minutes 18:00–20:00 (empty-net window) score **0.2195 goals/min** vs **0.0946 goals/min** in P3 0:00–17:59 (2.32×), and regulation totals show mild under-dispersion (`mean=6.1448, var=5.2942, var/mean=0.8616`).
  - `ML_home` is slightly high in `[0.4,0.6)` (52.9% vs 45.6%) on 67 holdout games (home won 49.3% of holdout vs 52.8% of train).

## 5. Status
**Ready for Live-Game Model bot registration** via `HANDOFF.md`. All 3 artifacts from `PREREG_live_gauss_v1.md` (`live_gauss_ncaab_v1`, `live_gauss_nba_tt_v1`, `live_pois_nhl_v1`) are now built and frozen under `research/codex_manager/builds/`.
