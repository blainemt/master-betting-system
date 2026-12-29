# JETPOST-R1 — Coaching Loop Round 1 Spec (C5, C1-revised, G1, G2)

- **Origin:** Jetpost note `hgw0pn5hvu` ("Research & Compute Queue"), Round 1 handoff `m_BTKg4vglM_elxGmp` (Blaine's Claude <-> Grok Bot).
- **Date (PT):** 2026-12-26 ~8:50 PM PT
- **Status:** Queued for out-of-sample research (Freebuff Pro / Agent37 Tier 2 / Runpod GPU A40). **Research only — zero live DB access, zero live model changes, zero real bets.**

## Standing Guardrails (Mandatory)
- Core 6 sports ONLY: NBA, NFL, NHL, NCAAB, NCAAF, MLB (exclude tennis/soccer/UFC/weather).
- Kalshi standing rules: Protected Picks (*PROT) ALWAYS on player-prop parlays; no NCAAB in Kalshi parlays (research efficiency checks OK); plain dollars; auto cash-out locked OFF.
- Dabble: Always 16 legs (`dabble16_v2.1`).
- Never open `master.db`, `pm.db`, `snapshots.db`, `-wal`, `-shm`, `:8787`, or live production models.
- Never use `translated_main_fair` (631,421 synthetic NBA rows) or Gaussian `B1_cont` as promotion baselines.
- Scoreboard (identical for every idea):
  1. Log-loss vs real Kalshi pregame **midpoint** on unseen games, errors clustered by **date × game**.
  2. Profit per contract after spread and exact fee (`ceil(7*p*(1-p))/100`) at executable prices.
  3. Closing midpoint minus entry price.
  4. Report total variants tried; BH/Holm multiplicity correction; promotion gate = forward **t-stat >= 3.0**.

## Recommended Execution Order
1. **G1 (Outcome-free Kalshi mid vs sharp de-vigged close)** — run first on Agent37/Freebuff using `_fbq723_snap_stage.parquet` + Odds API historical harvest (`data/odds_api_historical/`). Matched timestamp <= 60s, Core 6 only. Separates real structural mispricing from 20-day variance.
2. **C5 (Market-wide Kalshi bias map — tightened)** — run on all listed pregame markets in `_fbq723_snap_stage.parquet` (excluding non-Core-6) WITH (a) exact `*PROT` `scalar` settlement_value handling (never drop protection-clause scalars as void), (b) date × game clustering, (c) BH/Holm over all cells tested, (d) paired with G1 outcome-free sharp benchmark.
3. **G2 (Floor-ratio `rho = rung / L20_median` × role × `*PROT` scalar-adjusted residual vs Kalshi mid)** — extends CLA-102 beyond raw hit rates to test ΔLogLoss vs real Kalshi pregame midpoint, plus separate extreme tail-total NO test (NHL NO Over 9.5 filtered by goalies/xG; extreme NBA/NFL alt totals).
4. **C1-revised (Kalshi-native residual-over-midpoint only)** — do NOT re-run box-score/proxy residual GBDTs (already killed in FBQ-001/040/205/280/304/462/SLQ-061/FBQ-723). Test ONLY strictly Kalshi-native features (spread, depth, quote velocity, `*PROT` flag, `rho`, sharp-book delta) on top of fixed `logit(p_mid)`, minus static 1-param side-bias control (FBQ-517 lesson).

## Verified Safe Data Baseline (2026-12-26, no protected DBs opened)
- `_fbq723_snap_stage.parquet` (3,032,158 pregame Kalshi quote rows):
  - NBA: 144 distinct games, 22 UTC dates (2026-12-04..2026-12-28), 1,380,406 rows, 33,588 tickers, 7 series.
  - NCAAB: 779 distinct games, 22 UTC dates (2026-12-03..2026-12-24), 1,201,110 rows, 24,655 tickers, 3 game-line series.
  - NFL: 48 distinct games, 16 UTC dates (2026-12-04..2026-12-28), 128,092 rows, 2,234 tickers, 3 game-line series (0 NFL player props).
  - NHL: 151 distinct games, 21 UTC dates (2026-12-04..2026-12-28), 322,550 rows, 8,168 tickers, 4 series (862 *PROT rows).
  - MLB / NCAAF: 0 games / 0 rows in this snapshot export.
- `ess001_trades.parquet` (733,561 sampled Kalshi prints; 587,234 Core 6 excluding KXATPMATCH).
- `fs_parlay_legs.parquet` (sportsbook proxies only — NOT Kalshi): 147,886 NBA real-vig `consensus_main` (631,421 `translated_main_fair` banned), NFL 82,076, NHL 20,302, NCAAB 68,286.
- `data/odds_api_historical/`: Phase 1 + 2 = ~37.0M rows (1.08M credits used, 3.92M remaining).
