# 00_FBQ-SHARP_STRUCTURAL_ANGLES_MASTER_SWEEP: Deep-Dive Discovery & Walk-Forward Backtest of 20+ Structural Sharp Angles

## Mandate (Blaine Direct Order, Dec 27 2026 9:50 PM PT)
Brainstorm, formalize, and walk-forward test a comprehensive catalog of **20+ genuinely sharp structural betting angles** across NBA, NFL, NHL, and MLB (offloading heavy sweeps to **Agent37 Tier 2**, max_date <= 2026-12-26, real Kalshi/sharp prices, zero proxy-price illusions).

## Core Angles to Test & Expand (Target 20–30 Concrete Testable Hypotheses)
1. **Period-specific markets (1Q / 1H NBA, 1Q/1H NFL, 1P NHL, F5 MLB):** Eliminating Q4 blowout benching, empty-net goals, and bullpen chaos.
2. **Opening-line vs. closing-line timing (CLV):** Overnight prop drop (12:30–4:30 AM PT) vs. pre-tip pricing efficiency.
3. **Late injury / scratch usage-redistribution lags:** Teammate floor mispricing after a >=25% usage NBA starter is ruled OUT.
4. **NHL confirmed starting/backup goalie & travel/B2B mismatches:** Extreme Under boosters (NO Over 8.5/9.5) and opponent SOG/team-total edges.
5. **Rest & schedule-spot asymmetry:** Road-road B2B, 3-in-4 nights, altitude (DEN/UTA), cross-country early starts -> dominant-side safe alts & tired-team ceiling fades.
6. **NFL key-number hooks (-2.5, -6.5, +3.5, +7.5) & outdoor wind/weather (>=15 mph)** -> RB volume floors + Unders.
7. **MLB F5 + Ace K-floor + Under stacks + umpire/park/wind factors.**
8. **Positive-correlation same-game stacks:** QB+WR1/TE, PG assists+scorer points, NHL PP1 linemates, Ace+Under.
9. **NBA referee foul-rate regimes:** FT-heavy star floors vs. foul-prone rim-protector bust risk.
10. **Recency-bias / outlier-game mean-reversion fades** on player props & totals.
11. **Additional novel angles:** Invent 10+ more testable structural inefficiencies grounded in market microstructure, rotation physics, or sportsbook-vs-Kalshi pricing lags.

## Strict Guardrails
- NEVER touch `master.db`, `pm.db`, `snapshots.db`, `-wal`/`-shm`, `:8787`, or live production models.
- Read-only `data/odds_hist.db` (`?mode=ro`, `PRAGMA query_only = ON`) + existing research datasets only.
- Hard date cutoff: `max_date <= 2026-12-26` (Dec 27+ and Dec 28–Feb 25 holdout unopened).
- Route heavy parallel backtests to Agent37 (`agent37_runner.py`). Log every tested angle in the multiple-testing ledger; rank by real out-of-sample hit rate, EV after real Kalshi fees, and cluster-robust t-stat.
- Save master ranked report to `/workspace/master-betting/research/freebuff_runs/outputs/sharp_structural_angles_master_sweep.md`.
