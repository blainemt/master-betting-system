# Preregistered Spec: CoS-065 Addendum — Lowered YES Alt Rungs vs High-Tail NO Rungs on Active Rotation Players

- **Date:** 2026-12-23 PT
- **Directive:** Blaine `t2702u`, Chief of Staff `ask-mvf2wd` (0 live wiring, read-only)
- **RNG Seed:** `SEED = 20261223`, Cluster Bootstrap `B = 2000` (game-clustered primary, date-clustered secondary)
- **Multiplicity Family:** `N_cells = 110` formal cells across 4 families (BH FDR `q` and Holm-Bonferroni `p_holm`)

## 1. Strict CoS-064 Guardrails
1. **NO `translated_main_fair` synthetic-ask ROI claims:** On Historical Multi-Season OOS (`F1` 2024-25 + `F2` 2025-26, `fs_parlay_legs.parquet`), report **hit rate, bust rate, exact-on-`N` share, bust-reduction pp & %, and calibration lift** ONLY. Zero synthetic-ask ROI.
2. **ET `slate_date` joins + full Dec-2026 F3:** Join ALL `quote_time_log/log/snap_*.parquet` (`pregame=True`, `minutes_to_tip>=5`, `0.01<=bid<=ask<=0.99`, `spread<=0.05`, closest pre-tip snapshot per `(ticker, side)`) to `results.jsonl` (explicitly dropping `scalar`/`void_scalar` settlements) and ET-derived `nba_box` (`data/odds_hist.db?mode=ro`), excluding `11-28, 11-29`. Primary F3 drops DNP (`min<=0` or absent from `nba_box`); sensitivity check audits any non-voided binary DNP rows for exact `7cba1bb9f` replication. Flag `n_days < 14` as `TOO SHORT`.
3. **`shadow_quotes.db?mode=ro` fill-conditional maker adverse-selection sim:** Horizons `T-60m` and `T-30m`; styles `passive_bid` (`p=bid`) and `penny+1c` (`p=min(bid+0.01, ask-0.01)`); fill iff `fut_ask_min <= p` pre-tip. Report `fill_rate`, `E[y|all]`, `E[y|filled]`, `E[y|unfilled]`, adverse-selection gap (pp), exact (`0.0175*p*(1-p)`) & ceil (`ceil(1.75*p*(1-p))/100`) maker ROI + game-clustered 95% CI.
4. **Taker fees:** Exact `0.07*p*(1-p)` and ceil `ceil(7*p*(1-p))/100` on real Kalshi asks only.

## 2. Universes & Strictly Causal (`< game_date`) Features
- **Causal player log:** Unified `data/nba_factors/player_features.pkl` + ET `nba_box` (`data/odds_hist.db?mode=ro`), played games (`dnp==0 & min>0`) strictly prior to `game_date`.
- **`ALL` universe:** All valid NBA prop legs (`pts`, `reb`, `ast`, `tpm`).
- **`ROT20` universe (Active Rotation Scorers/Shooters):** `prior_min_mean >= 20.0` AND `prior_n >= 10` (last 20 played games).
- **Discrete threshold `K`:** `K = ceil(line - 1e-9)` (e.g. `14.5 -> 15+`, `2.5 -> 3+`).

## 3. Exact Arm Definitions
### Baseline Low/Mid NO
- `BASE_NO_80_90`: `side==NO`, `ask in [0.80, 0.90]` (Hist OOS: `fair in [0.80, 0.90]`).
- `BASE_NO_85_93`: `side==NO`, `ask in [0.85, 0.93]` (Hist OOS: `fair in [0.85, 0.93]`).

### Arm A — Lowered YES Alt Rungs (in `0.80-0.90`, `0.85-0.93`, plus `>=0.85`, `>=0.90` on `ALL`)
- `YES_BASE`: unfiltered `side==YES` in band.
- `YES_F_NO_BUST20` (exact `7cba1bb9f` replication): `prior_n >= 10` AND `min(last 20 played stat values) >= K` (i.e. `ever_busted_20 == 0`).
- `YES_R4` (exact Exp 320 `~R4_OVERDISP_CUSHION`): `((prior_mean - line) / max(prior_sd, 0.5)) >= 1.2` AND `prior_min_mean >= 24.0`.
- `YES_BOTH` (Intersection): `YES_F_NO_BUST20 & YES_R4`.
- `YES_UNION` (Union): `YES_F_NO_BUST20 | YES_R4`.

### Arm B — Pushed-Higher Tail NO Rungs
- `NO_HIGH_92`: `side==NO`, `ask >= 0.92` (`fair >= 0.92` on Hist OOS).
- `NO_HIGH_94`: `side==NO`, `ask >= 0.94` (`fair >= 0.94` on Hist OOS).
- `NO_HIGH_95`: `side==NO`, `ask >= 0.95` (`fair >= 0.95` on Hist OOS).
- `NO_Z20`: `side==NO`, `ask >= 0.80`, `z_no = (line - prior_mean) / max(prior_sd, 0.5) >= 2.0`.
- `NO_Z25`: `side==NO`, `ask >= 0.80`, `z_no >= 2.5`.
- `NO_HIGH_92_R5`: `NO_HIGH_92 & ~R5_CORE` (Exp 320 core veto: excludes `ast<=3.5 | tpm<=1.5 | reb<=3.5 | min_sd>=6.5 | 0.15<=role<=0.85 | prior_n<10` [+ `proj_min-min_mean>=3.5` on F3]).
- `NO_HIGH_94_R5`: `NO_HIGH_94 & ~R5_CORE`.
- `NO_Z20_R5`: `NO_Z20 & ~R5_CORE`.

### Matched-Player / Matched-Game Swap Test
- On `(date, gid, player, stat)` tuples in `ROT20` that have a `BASE_NO_80_90` leg (closest ask to `0.85` if multiple), pair with:
  - Lowered YES rung (`ask in [0.80, 0.95]`, closest ask to the paired NO leg) under `YES_BASE`, `YES_F_NO_BUST20`, `YES_R4`, `YES_BOTH`.
  - Higher NO rung (`NO_HIGH_92`, `NO_HIGH_94`, lowest qualifying ask above threshold).
- Compute paired `delta_bust` (pp) and (on F3 real asks) paired `delta_roi_ceil` (pp) with game-clustered 95% CI.

### Exact-on-`N` Boundary Bust Diagnostic
- For NO busts (`actual >= K`): share with `actual == K` (exact-on-`N`), `actual == K+1`, `actual >= K+2`.
- For YES busts (`actual < K`): share with `actual == K-1` (exact-on-`N-1`), `actual == K-2`, `actual <= K-3`.

## 4. Formal Multiplicity Family (`N_cells = 110`)
- **Family 1 (Hist OOS F1+F2 bust reduction vs band baseline):** `32` cells (`2 universes x (2 YES bands x 4 filters + 8 High-NO arms)`).
- **Family 2 (F3 Dec-2026 real-ask taker `ROI_ceil > 0`):** `48` cells (`2 universes x (2 YES bands x 5 arms + 2 NO baselines + 8 High-NO arms) + 2 wider YES bands on ALL x 4 filters`).
- **Family 3 (F3 Matched-Player/Game swaps `delta_ROI_ceil > 0`):** `6` cells (`4 YES swaps + 2 High-NO swaps`).
- **Family 4 (`shadow_quotes.db` fill-conditional maker `ROI_ceil > 0`):** `24` cells (`2 horizons x 2 styles x 6 arms`).
- **Total:** `32 + 48 + 6 + 24 = 110` formal cells.

## 5. Preregistered Decision Gates
- **`PROMOTE_SPEC`**: Replicates bust reduction on Hist OOS (`F1+F2`), F3 real-ask `ROI_ceil > 0` with game-clustered 95% CI LB `> 0`, `q_bh <= 0.10`, `n >= 50`, `n_days >= 14`, and (if maker) fill-conditional maker ROI not collapsing.
- **`SHADOW_LEAD`**: Replicates Hist OOS bust reduction + positive F3 real-ask `ROI_ceil` (`q_bh <= 0.10` or CI LB `> 0`), but low volume (`n < 150`) or short maker panel (`n_days < 14`).
- **`VETO_KEEP`**: Replicates Hist OOS + F3 bust reduction, but real-ask `ROI_ceil <= 0`.
- **`NO_EDGE`**: Fails Hist OOS replication or null/negative real-ask ROI.
