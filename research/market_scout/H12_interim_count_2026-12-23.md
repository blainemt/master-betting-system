# H12 Interim Count-Only Check — NFL Alt-Spread YES (Mid + F1)

- **Generated:** Wednesday, Dec 23, 2026, ~10:05 AM PT (America/Los_Angeles)
- **Preregistration:** `research/market_scout/prereg_2026-12-02_H12_nfl_altspread_forward.md` (frozen Dec 2, 2026 ~12:00 PM PT)
- **Compliance:** **STRICTLY COUNT-ONLY.** Zero outcomes, zero scores, zero settlement lookups, zero ROI were queried or viewed. Per prereg: *"First score on or after the Tuesday after the last regular-season game [Jan 5, 2027 PT]; an interim count-only check (games and sides, no ROI) is allowed after Monday, December 21, 2026 PT."*
- **Script / output:** `research/market_scout/H12_interim_count.py`, `research/market_scout/H12_interim_count_2026-12-23.json` (read-only `data/master.db`, `mode=ro`, `PRAGMA query_only=ON`).

## 1. Completed Forward Window Counts (Dec 3–22, 2026 PT)

Definition (exact Sweep-1 / H12 rule): last pregame Kalshi `SPREAD` quote `>= 2 min` before `start_utc`; `main` = line quoted by the most non-Kalshi books within `±15 min` of that Kalshi snapshot (ties → closest to 50/50; `main unknown` excluded); `alt` = all other Kalshi spread lines. Buckets on executable `ask`: `mid [0.40, 0.60)`, `F1 [0.60, 0.80)`.

| NFL Week (PT) | Games total | Games w/ Kalshi SPREAD | Games w/ main known | Games w/ pooled alt | `mid [0.40,0.60)` sides | `F1 [0.60,0.80)` sides | Pooled `mid ∪ F1` sides |
|---|---:|---:|---:|---:|---:|---:|---:|
| W14 (Dec 3–8) | 14 | 14 | 14 | 14 | 113 | 137 | 250 |
| W15 (Dec 9–15) | 15 | 15 | 15 | 15 | 105 | 149 | 254 |
| W16 (Dec 16–22) | 16 | 16 | 16 | 16 | 121 | 160 | 281 |
| **Total (Dec 3–22)** | **45** | **45** | **45** | **45** | **339** | **446** | **785** |

- `main_unknown_sides`: **0** across all 45 games (100% main-line coverage).
- Favorite-covering `line < 0` subset (diagnostic count only): 178 `mid` + 95 `F1` = **273** sides (vs 785 total sides including both `home` and `away` rows in `quotes`, matching Sweep 1's ~3.8 sides/game in `mid`).

## 2. Power & Data-Pipeline Status for Final Scoring (Jan 5, 2027 PT)

- **Medium threshold (`>= 30` games):** Already cleared (**45 games**).
- **High threshold (`>= 60` games):** On track. `master.db` already holds **16 Week 17 NFL games** (Dec 24 5:15 PM PT – Dec 28 5:15 PM PT) with **6,192** Kalshi `SPREAD` rows fetched as recently as `2026-12-23 09:17 AM PT` (`2026-12-23T17:17:37Z`), so the `:8787` / `snapshots.db` cutover gap flagged by Data Guardian does **not** affect H12's `master.db` quote capture. Adding Week 17 (16 games) + Week 18 (~16 games) puts final sample size around **~77 games**, well above the 60-game high-confidence threshold.
- **Next action:** Do **not** view outcomes or score H12 until on or after **Tuesday, Jan 5, 2027 PT** (Tuesday after the last NFL regular-season game).
