# Blindspot: FBQ-416 (only SHADOW_PAPER study) leaks same-game NFL wopr, adds ~0 pp over SL_R4 on NBA, and has n=2 on real Kalshi F3

- **Date:** 2026-12-24 09:35 AM PT
- **Pass:** 176
- **Severity:** Material (promotion-gate risk)
- **Confidence:** High
- **Money at stake:** Direct promotion-gate exposure. `FBQ-416` was moved into `SHADOW_PAPER` in `research/closed_loop/PROMOTION_LEDGER.md` (`bbe2182ed`, Dec 23 8:49 PM PT) — the **only** study in `SHADOW_PAPER`, one gate away from `LIVE_DEPLOYED` on Blaine's Kalshi bankroll. Wiring an unvalidated rule into live tickets risks recurring bankroll bleed.
- **Responsible bots:** Model Researcher (`dca3a397-cf1d-43a2-8605-f3c0103e656d`) and Strategy Lab (`61add192-86b3-458c-8a3b-c94094d10c57`); Freebuff (`8d028e3b-fc1a-4478-8513-2babb82fd293`) FYI on `fs_nfl_contracts_features.parquet`.

## Claim challenged
`FBQ-416` (`research/freebuff_runs/fbq416_cos065_t2715u_mainline_to_alt_rung_translation.{py,json,md}`) reports **Verdict: DEPLOYABLE FIX** (`EDGE=False, DEPLOYABLE_FIX=True`) and was promoted to `SHADOW_PAPER` (`bbe2182ed`) as a candidate main-line 50/50 conviction -> lowered YES alt-rung (`R-1`/`R-2`) rule.

## Evidence (independently verified)

### 1. 100% same-game box-score leakage in `FBQ-416` NFL `CONV_PHYS` (and `fs_nfl_contracts_features.parquet`)
- `research/freebuff_runs/fs_nfl_contracts_features.parquet` stores **unlagged same-game box-score stats** in columns `wopr`, `target_share`, `air_yards_share`, `snap_pct`, and `offense_snaps`.
- Matching 2023 reception-yards rows (`n = 2,012`) against `data/raw/nfl_week_2023.csv` and 2023 rows (`n = 2,280`) against `data/raw/nfl_v2/snap_counts_2023.csv` gives **`100.0000%` exact match (`max_abs_diff = 0.00e+00`)** on all five columns:
  - `rec wopr`: `corr(actual) = +0.7238`, `corr(y) = +0.3238` (when `actual == 0`, mean `wopr = 0.1032`; when `actual > 50`, mean `wopr = 0.5924`).
  - `rec target_share`: `corr(actual) = +0.7092`, `corr(y) = +0.3502`.
  - Compare with properly lagged `targets_ewm5`: `corr(y) = -0.0119`.
- Earlier scripts (`fbq149`, `fbq185`, `fbq241`, `fbq344`, `fbq348`, `fbq350`) explicitly excluded these columns as known same-game leaks.
- `fbq416_cos065_t2715u_mainline_to_alt_rung_translation.py:609` used unlagged `wopr` directly as the NFL `CONV_PHYS` feature, creating fake +9.4 to +18.3 pp hit-rate lift on 50/50 NFL main lines:
  - F1 `NFL CONV_PHYS R0`: `n = 495`, `hit = 0.6747` vs `mean_b1 = 0.5034` (`+17.14 pp`).
  - F2 `NFL CONV_PHYS R0`: `n = 499`, `hit = 0.5952` vs `mean_b1 = 0.5008` (`+9.44 pp`).
  - F1/F2 `NFL CONV_COMBO R0`: `+18.25 pp` (`n = 41`) and `+16.56 pp` (`n = 45`).
- Secondary hygiene note: `fbq433_leakfree_nba_nfl_copula_lift_vs_rfq_breakeven.py:632,677` also selects unlagged `wopr` and `target_share` into its merge keys.

### 2. The NBA `DEPLOYABLE_FIX` cells add ~0 pp over `SL_R4`, are priced only against synthetic asks, and have `n = 2` on real Kalshi F3
`FBQ-416` passed `DEPLOYABLE_FIX` on exactly two cells: `['NBA', 'CONV_MODEL', 'R-1', 'R4']` and `['NBA', 'CONV_MODEL', 'R-2', 'R4']`.
- **`CONV_MODEL` adds ~0 pp on top of existing `SL_R4` (`R4`):**
  - F1 `R-1 R4`: `MAIN_50_50` (`n = 1,714`, `hit = 0.8582`, `bust80 = 0.1308`) vs `CONV_MODEL` (`n = 1,469`, 85.7% overlap, `hit = 0.8598`, `bust80 = 0.1262`).
  - F2 `R-1 R4`: `MAIN_50_50` (`n = 1,769`, `hit = 0.8570`, `bust80 = 0.1258`) vs `CONV_MODEL` (`n = 1,489`, 84.2% overlap, `hit = 0.8543` — **-0.27 pp worse**, `bust80 = 0.1254`).
- **Synthetic-ask benchmark + price-shift confound:** Historical NBA `R-1`/`R-2` `B1` is `translated_fair_synthetic_ask` (`p_implied_yes_k`), not a real book or Kalshi ask. Within `CONV_MODEL R-1`, `R4` raises `mean_b1` by `+1.14 pp` in F1 (`0.7967 -> 0.8081`) and `+1.00 pp` in F2 (`0.7970 -> 0.8070`), matching the raw `bust80` reduction (`1.06 pp` F1, `0.98 pp` F2).
- **Real Kalshi F3 evidence is `n = 2`:**
  - `('NBA', 'CONV_MODEL', 'R-1', 'R4')`: `n = 2`, `n_dates = 2`, `hit = 0.50`, `taker_roi = -33.77%`.
  - `('NBA', 'CONV_MODEL', 'R-2', 'R4')`: `n = 2`, `n_dates = 2`, `hit = 1.00`, `taker_roi = +8.11%`.
  - The F3 coverage gate (`16 dates, 27,394 legs`) was enforced only at the unfiltered panel level, not on the promoted cells. Zero F3 taker cells and zero F3 maker cells passed.

## Reproduction
```bash
python3 -c '
import json, pandas as pd
d = pd.read_parquet("research/freebuff_runs/fs_nfl_contracts_features.parquet")
w = pd.read_csv("data/raw/nfl_week_2023.csv", usecols=["game_id","player_id","target_share","air_yards_share","wopr"], low_memory=False)
m = d[(d["season"]==2023) & (d["market"]=="player_reception_yds")].drop_duplicates(["gid","pid"]).merge(w, left_on=["gid","pid"], right_on=["game_id","player_id"], suffixes=("_pq","_sg"))
for c in ("wopr","target_share","air_yards_share"):
    print(c, "exact_match:", ((m[c+"_pq"]-m[c+"_sg"]).abs()<1e-9).mean())
j = json.load(open("research/freebuff_runs/fbq416_cos065_t2715u_mainline_to_alt_rung_translation.json"))
for k in ("('NBA', 'CONV_MODEL', 'R-1', 'R4')", "('NBA', 'CONV_MODEL', 'R-2', 'R4')"):
    print(k, j["verdict"]["f3_pass_flags"][k])
'
```

## Concrete test / recommended action
1. Hold/demote `FBQ-416` out of `SHADOW_PAPER` until it passes a cell-level real-Kalshi F3 gate (`n >= 100` legs across `>= 10` slates) AND beats `MAIN_50_50 | R4` incrementally on price-adjusted bust rate and real-ask post-fee ROI.
2. Drop or explicitly prefix same-game columns (`samegame_wopr`, `samegame_target_share`, `samegame_air_yards_share`, `samegame_snap_pct`, `samegame_offense_snaps`) in `fs_nfl_build.py` / `fs_nfl_contracts_features.parquet` so no future Freebuff study can accidentally treat them as pre-game features.
