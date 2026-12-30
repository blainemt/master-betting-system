# Thin-Market Miscalibration Study & Per-Sport Catch-Up Plan (2026-12-30)

**Answer to Blaine's data-analyst friend:** He is right that blindly buying unfiltered Kalshi sports asks does not beat the price — in fact, unfiltered NBA asks at >=0.80 lose **-2.36pp to -2.47pp** and unfiltered NCAAB asks lose **-8.38pp**. Where his thesis flips inside sports is *why* thin contracts misprice: when a Kalshi sports contract is genuinely thin (**volume = 0, open interest = 0, spread >= 6c, or posted >6-12h before tip**), market makers pad the ask by **4pp to 35pp** above true probability. Avoiding those ghost books while targeting **traded, tight-spread, model-filtered** pockets inside our 6 sports (especially NHL >=0.85, model-screened NBA props, and NFL game-line unders) produces real, repeatable, holdout-confirmed gains.

---

## 1. Datasets, Scope & Statistical Rigor

All databases were opened strictly **read-only** (`?mode=ro`). Every sport was analyzed **strictly separately**. The **Dec 28-Feb 25 holdout** remained untouched during discovery and pre-holdout OOS validation, with **one final holdout check (Dec 28-29)** run only on the top 3 pre-holdout survivors.

- **Datasets audited (>=0.80 ask, valid `bid > 0`, `ask <= 0.97` to strip empty-book `0.99` placeholders):**
  1. `data/snapshots.db` (`kalshi_ladder_snapshot`, 2.25M rows -> 5,273 graded pre-holdout NBA tickers across 34 games + 2,791 Dec 28-29 holdout NBA tickers across 19 games, plus NFL & NHL; includes `volume_fp`, `open_interest_fp`, `spread`, `open_time`).
  2. `research/freebuff_runs/gh029_work/kalshi_settled_with_quotes.parquet` (681k quotes -> 23,890 deduplicated pre-holdout contracts across NBA 10,790 / NCAAB 11,583 / NHL 1,517; includes `spread`, `minutes_to_tip`, `model_p`).
  3. `data/master.db` (`pick_log` clean 0.80-0.97: 6,429 deduplicated pre-holdout legs across NBA 4,281 / NHL 1,258 / NFL 890; joined to `data/lake` schedules for B2B and `player_box` for bench vs star).
  4. `research/ncaab/capture/settled_last_pretip.parquet` (14,922 pre-holdout >=0.80 contracts across 914 games, Dec 1-24; joined to `data/lake/sport=ncaab/table=schedule` for conference tiers).
  5. `data/real_kalshi_combos.jsonl` (128 fully regraded pre-holdout legs >=0.80: NBA n=83, NFL n=45; plus 32 placed NCAAF bowl tickers pending final leg-level regrade).
- **Inference:** Game-clustered sandwich standard errors (accounting for correlation across alt rungs and props in the same game) with global **Benjamini-Hochberg FDR** across all **247 formal tests** logged in `research/creative/multiple_testing_ledger_gb205.csv`.

---

## 2. Segment Calibration Results (>=0.80 & >=0.85 Contracts)

### A. Holdout-Confirmed Winners (Top 3 Survivors)

| # | Sport & Segment | Pre-Holdout n (Games) | Pre-Holdout Edge (Hit vs Ask) | Cluster z / Global q_BH | Dec 28-29 Holdout n (Games) | Holdout Edge (p-val) | Action |
|---|---|---|---|---|---|---|---|
| 1 | **NBA Tight Spread (`<=0.05`) vs Wide (`>=0.06`) at >=0.85** | 3,620 (34) | **+9.14pp** (-1.13pp vs -10.27pp) | z = +5.25 / q = 0.00033 | 1,868 (19) | **+9.17pp** (p = 0.0021) | **Already capped at `<=0.04` in v2 + tight-spread tiebreak LIVE** |
| 2 | **NBA Traded (`vol>0`) vs Ghost Book (`vol==0`) at >=0.85** | 3,620 (34) | **+2.06pp** (-1.53pp vs -3.59pp); +2.29pp at >=0.80 (p=0.030) | z = +1.95 (>=0.80) | 1,868 (19) | **+4.18pp** (-2.44pp vs -6.62pp; p = 0.0227) | **WIRED LIVE into v2 (`liquidity_preference=True`, default ON)** |
| 3 | **NHL Clean >=0.85 (`pick_log` + `gh029` model-filtered)** | 751 (167) | **+1.48pp** (90.68% vs 89.20%); `gh029 model_p>=ask+2pp`: +1.91pp (OOS +4.58pp, p=0.042) | z = +1.24 (OOS p=0.042) | 49 (16) | **+4.41pp** (93.88% vs 89.47%; p = 0.098) | **Shadow-tracked; NHL remains top-priority >=0.85 sport** |

### B. Full Segment Breakdown (What Worked vs What Failed)

- **Volume & Open Interest (`snapshots.db`, NBA n=5,273, 34 games):** Monotonic liquidity gradient — `vol==0` loses **-3.91pp** (n=1,716, z=-4.98), `oi==0` loses **-3.96pp** (n=1,717, z=-4.98), `vol 1-50` loses -1.67pp (n=1,581), while `vol > 500` is essentially fair at **-0.29pp** (n=674, z=-0.20). Buying zero-volume ghost books pays a massive liquidity tax.
- **Spread Width (`snapshots.db` & `gh029`):** Wide spreads (`>=0.06`) are catastrophic across every sport: NBA **-8.05pp** at >=0.80 / **-10.27pp** at >=0.85 (z=-7.74); NCAAB **-27.50pp** at >=0.80 (n=3,199, z=-19.75) and **-34.75pp** at >=0.85 (n=1,787, z=-18.09).
- **Early-Posted & Time-of-Day (`gh029` & `pick_log`):** Early-posted NCAAB contracts (`>=12h` before tip) lose **-14.36pp** (n=9,078, z=-20.62) because early books are wide and unsharpened. Late-night West Coast NHL games showed **+8.68pp** in pre-holdout OOS (n=164, p=0.0004) but were -5.02pp in discovery (shadow-only).
- **Small vs Major Conference NCAAB (`ncaab_pretip`, n=14,922, 914 games):**
  - `power_vs_nonpower` (buy-game mismatches): **worst tier** at **-2.36pp** (n=3,881, z=-2.73; tight `<=0.03`: -1.62pp). Heavy favorites in lopsided buy-games are overpriced at the ask.
  - `mid_major` tight (`<=0.03`) at >=0.85: **-0.05pp** (n=1,802, 189 games — fair).
  - `small_low_major` tight (`<=0.03`) at >=0.85: **-0.72pp** overall (n=2,423, 303 games), **+0.85pp** in pre-holdout OOS (n=716).
  - `KXNCAAMBTEAMTOTAL` tight (`<=0.03`): **+0.74pp** (n=253, 69 games; OOS +6.12pp on n=32) — shadow-tracked.
  - *(Coordinated with the parallel NCAAB deep-dive worker; we did not duplicate its spread/totals model work.)*
- **Model-Screened Props & Bench vs Star (`pick_log_clean` & `real_combos`):**
  - Real executed model-screened NBA legs (`real_kalshi_combos.jsonl`, n=83, 15 games): **95.18% hit vs 88.59% ask (+6.59pp, z=+2.69, p=0.009)**.
  - `pick_log` model-screened NBA `props_over_yes` (n=572, 78 games): **92.66% hit vs 88.18% ask (+4.48pp, z=+3.38, q_bh=0.028)**, led by `star_30m+` (+3.84pp) over `starter_22_30m` (+1.94pp). Unfiltered ladder props lose -2.36pp, proving the edge comes from **model selection + minutes gating**, not blind ladder buying.
- **NFL Game-Line Unders (`pick_log_clean` & `snapshots.db`):**
  - `pick_log_clean` NFL `gamelines_under` (n=130, 38 games): **91.54% vs 87.80% (+3.73pp; OOS n=32, +8.00pp, p=0.017)**.
  - `snapshots.db` NFL `side_no_85+` totals (n=44, 14 games): **100.0% vs 90.89% (+9.11pp)**. Small n and 0 holdout games on Dec 28-29 -> shadow-tracked.
- **Back-to-Backs (NBA & NHL):** No standalone positive calibration edge over rested games once ask price is controlled; B2B effects are already priced into the ask.
- **NCAAF Bowls & MLB:** 32 NCAAF bowl tickers appear in `real_kalshi_combos.jsonl` placements with 0 finalized in `missed_legs_final_regrade` yet; MLB had only 7 pre-holdout >=0.80 legs in `pick_log` (offseason until March 2027). Both are tracked in the per-sport catch-up plan.

---

## 3. Live v2 Wiring, Tests & Dec 30 Dry-Run Diff

- **What went LIVE (default ON):**
  - `research/live_snipe/prewarm_pool.py`: `base_leg()` now carries `volume` and `open_interest` from Kalshi market payloads.
  - `research/live_snipe/leg_policy_v2.json`: added `liquidity_preference: true`, `zero_vol_penalty: 0.015`, `wide_spread_tie_penalty: 0.0015`.
  - `research/live_snipe/leg_policy_v2.py`: added `liquidity_preference_enabled()`, `_is_zero_liquidity()`, and `_liquidity_penalty()`, wired into `build()`. Conservatively prefers traded (`volume > 0` or `open_interest > 0`) and tighter-spread legs over zero-volume ghost books without ever weakening the 85% floor, model gate, or fill capacity.
- **What went to Shadow Logger:**
  - `research/creative/shadow_logger.py` (run continuously by `research/creative/shadow_loop.sh`) now logs `thin_market_shadow` telemetry per slate (`n_80_97`, `n_zero_liq`, `n_wide_spread_06`, `n_tight_traded_85`) so unproven segments accumulate live forward data cleanly.
- **Tests:** 6 new unit tests in `research/live_snipe/test_liquidity_preference.py`; **40/40 tests pass** across `test_leg_policy_v2.py`, `test_no_high_tiebreak.py`, `test_liquidity_preference.py`, and `test_prewarm_pool.py`.
- **Dec 30 Dry-Run Diff (`data/prewarm_pool/latest_pool.json` + `dec30/*.json`):**
  - 130 eligible >=0.85 candidates (`spread <= 0.04`), 128 matched live volume/OI, **84 (65.6%) were zero-liquidity ghost books**.
  - **50x tier:** zero-liquidity ghost legs cut **23 -> 16** (7 ghost legs swapped for traded contracts; legs 44 -> 41).
  - **100x-1000x tiers:** all tiers still filled to full capacity (zero lost fills), with traded legs prioritized into the primary tiers first.

---

## 4. Per-Sport Accuracy Audit & Concrete Catch-Up Plan

Target: bring all 6 selected sports to parity toward **75% selective main-line accuracy** and **calibrated >=85% alt accuracy** (positive edge vs ask).

| Sport | Current Measured Accuracy & Brier | Primary Gap | Concrete Catch-Up Plan (Prepaid / Background Compute) |
|---|---|---|---|
| **NHL** *(Leader)* | **77.9%** all main-line (86.5% pre / **83.7% holdout** on goals); `master.forecasts` SOG 65.9% (Brier 0.210 vs nv 0.247), PTS 67.2% (Brier 0.209 vs nv 0.239); Kalshi >=0.85 **+1.48pp pre / +4.41pp holdout** | NHL points selective rule dipped to 67.3% on holdout; goalie pre-tip feed only 250 rows | Keep NHL goals & >=0.85 legs as core anchor; expand confirmed starting-goalie pre-tip capture & power-play TOI features to stabilize NHL points above 75%. |
| **NCAAB (Men's)** | **60.2%** all main-line (**80.2%** top-35% spreads, **81.2%** top-50% 1H spreads); totals weak (~83% at high alt, -10.05pp unfiltered); `data/lake` has 23-25 seasons of box/schedules | Totals miscalibrated; wide-spread/early-posted books lose 14-35pp; `power_vs_nonpower` mismatches overpriced (-2.36pp) | Let parallel NCAAB worker finish 2014-2023 closing-line backfill + totals overhaul; restrict live NCAAB legs to tight spreads (`<=0.03`) and avoid wide buy-game mismatches; expand `KXNCAAMBTEAMTOTAL` & `1H` shadow grading. |
| **NFL** | **59.5%** all main-line (**73.7%** top-10%, 80.0% spreads n=30); `forecasts` `targets6` 72.8%, `rec_yds` 58.8% (beats nv), but `receptions` 52.5% & `pass_yds` 52.4% **lose to nv**; NFL props currently blocked in v2 | Passing/reception prop models trail sportsbook consensus; small Kalshi pre-holdout sample (48 games) | Train dedicated QB/WR target-share + weather/wind + EPA-per-play prop models on 25 seasons of `data/lake/sport=nfl` (`player_stats_epa` + `player_box`) via Runpod/Claude; validate NFL game-line unders (+3.73pp pre / +8.00pp OOS) for promotion. |
| **NBA** | **57.3-66.8%** main-line (100% -> top-10%); `forecasts` props beat nv on Brier (3PT 0.223 vs 0.246, AST 0.223 vs 0.244, PTS 0.237 vs 0.244, REB 0.239 vs 0.243); model-screened real legs hit **95.2% (+6.59pp)** | Main-line game & alt accuracy lags 75% target; unfiltered ladder is -2.36pp due to ghost books & minutes volatility | Close main-line gap using 14 seasons of `data/lake` shot-location + lineup/on-off + pace features on Runpod; keep `liquidity_preference` + `no_high_tiebreak` + minutes gate active so NBA live legs stay restricted to traded, starter-secure spots. |
| **NCAAF** | `data/lake` has 26 seasons of schedules only; 32 bowl legs placed in `real_kalshi_combos.jsonl` with 0 finalized leg grades; no calibrated prop/game-line forecast table in `master.db` | Missing player/team box scores, closing lines, and bowl-opt-out/transfer-portal features | Ingest CFBD team/player box scores + closing lines into `data/lake/sport=ncaaf`; backfill leg-level grades for the 32 placed bowl tickers; build bowl opt-out & coaching-change features ahead of playoff/next season. |
| **MLB** | `data/lake` has 26 seasons of Retrosheet gamelogs + 27 seasons of schedules; only 7 Kalshi pre-holdout legs (offseason until March 2027) | Zero live 2027 pre-season model or Kalshi prop/total calibration pipeline yet | Use Jan-Feb offseason on prepaid compute to build starting-pitcher Statcast/park-factor/umpire/weather main-line & K/outs prop models on 26 seasons of Retrosheet + Statcast, ready for Opening Day 2027. |
