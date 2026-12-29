# Pricing Drift Report — Sportsbook / Kalshi RFQ Pricing Engine Monitor

Generated: 2026-12-28T10:52:59.745601+00:00  |  Status: **OK**  |  Runs in history: 1  |  Baseline: median of previous 0 run(s)

Research & monitoring only. Zero live bets, zero APIs, zero DB writes. Inputs: real fill receipts, Target-1 alt-extrapolation JSON, Target-3 repricing-lag JSON (all read-only).

## 1. Alerts

- **No material pricing drift vs rolling baseline.**
- First run (or unchanged data): baselines are initialized from current study metrics; subsequent runs compare against the rolling median.

## 2. RFQ effective multiplier / haircut monitor

`y = log(p_fill / product(real leg side asks))`; positive y = fill price above product of real single-leg asks (correlation drag / payout multiple haircut). `retention = exp(y)`; `per_leg_ratio = exp(y/K)`.

| slice | n | median K | median y | baseline y | Δ y | median retention | baseline retention | Δ retention | status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| K:11-25 | 66 | 19.0 | 0.332 | — | — | 1.394 | — | — | baseline |
| K:2-10 | 11 | 8.0 | -0.007 | — | — | 0.993 | — | — | baseline |
| K:26-50 | 104 | 37.0 | 0.368 | — | — | 1.445 | — | — | baseline |
| K:51-80 | 44 | 61.0 | 0.413 | — | — | 1.511 | — | — | baseline |
| K:81+ | 20 | 101.0 | 1.122 | — | — | 3.080 | — | — | baseline |
| PROT:no | 165 | 32.0 | 0.335 | — | — | 1.398 | — | — | baseline |
| PROT:yes | 80 | 49.5 | 0.471 | — | — | 1.603 | — | — | baseline |
| corr:high_same_game | 67 | 34.0 | 0.505 | — | — | 1.657 | — | — | baseline |
| corr:low_same_game | 138 | 44.0 | 0.335 | — | — | 1.398 | — | — | baseline |
| corr:zero_same_game | 40 | 23.0 | 0.324 | — | — | 1.383 | — | — | baseline |
| overall | 245 | 36.0 | 0.361 | — | — | 1.435 | — | — | baseline |
| prop:all_game_lines | 8 | 20.0 | -0.052 | — | — | 0.950 | — | — | baseline |
| prop:all_props | 111 | 35.0 | 0.256 | — | — | 1.292 | — | — | baseline |
| prop:mixed | 126 | 37.5 | 0.496 | — | — | 1.643 | — | — | baseline |
| sport:CBB | 18 | 31.5 | 0.077 | — | — | 1.082 | — | — | baseline |
| sport:NBA | 144 | 38.5 | 0.318 | — | — | 1.374 | — | — | baseline |
| sport:NCAAB | 2 | 21.0 | 0.373 | — | — | 1.484 | — | — | baseline |
| sport:NCAAF | 2 | 20.0 | 0.369 | — | — | 1.692 | — | — | baseline |
| sport:NFL | 6 | 45.0 | 0.667 | — | — | 1.952 | — | — | baseline |
| sport:NHL | 43 | 22.0 | 0.604 | — | — | 1.829 | — | — | baseline |
| sport:UNK | 30 | 47.0 | 0.296 | — | — | 1.348 | — | — | baseline |

## 3. Alt-rung tail mispricing residuals

Tail residual in probability percentage points: `book tail - model tail` for family rows; `empirical hit - book prob` for `emp:` rows. Positive = tail priced higher than model/realized.

| metric | n | value | baseline | delta | status |
|---|---:|---:|---:|---:|---|
| alt:kalshi_props|lognormal | 8142 | 10.55 | — | — | baseline |
| alt:kalshi_props|negbin | 8142 | 9.15 | — | — | baseline |
| alt:kalshi_props|normal | 8142 | 5.99 | — | — | baseline |
| alt:kalshi_props|poisson | 8142 | 3.67 | — | — | baseline |
| alt:sportsbook_gameline|lognormal | 9382 | 24.57 | — | — | baseline |
| alt:sportsbook_gameline|negbin | 9382 | 7.95 | — | — | baseline |
| alt:sportsbook_gameline|normal | 9382 | 10.47 | — | — | baseline |
| alt:sportsbook_gameline|poisson | 9382 | 18.09 | — | — | baseline |
| alt:sportsbook_player|lognormal | 137552 | 13.84 | — | — | baseline |
| alt:sportsbook_player|negbin | 137420 | 7.28 | — | — | baseline |
| alt:sportsbook_player|normal | 137552 | 5.91 | — | — | baseline |
| alt:sportsbook_player|poisson | 137191 | 5.00 | — | — | baseline |
| emp:kalshi_props|mid|50-80 | 6501 | 1.23 | — | — | baseline |
| emp:kalshi_props|no_ceiling|85-90 | 2355 | 0.24 | — | — | baseline |
| emp:kalshi_props|no_ceiling|90-95 | 2529 | 0.52 | — | — | baseline |
| emp:kalshi_props|no_ceiling|95-98 | 915 | -0.31 | — | — | baseline |
| emp:kalshi_props|no_ceiling|98-100 | 37 | 1.97 | — | — | baseline |
| emp:kalshi_props|yes_floor|85-90 | 1138 | 2.02 | — | — | baseline |
| emp:kalshi_props|yes_floor|90-95 | 782 | -0.64 | — | — | baseline |
| emp:kalshi_props|yes_floor|95-98 | 101 | 0.08 | — | — | baseline |
| emp:sportsbook_player|mid|50-80 | 10823 | -0.58 | — | — | baseline |
| emp:sportsbook_player|over_floor|80-85 | 2384 | 0.73 | — | — | baseline |
| emp:sportsbook_player|over_floor|85-90 | 2971 | 1.55 | — | — | baseline |
| emp:sportsbook_player|over_floor|90-95 | 1604 | 2.28 | — | — | baseline |
| emp:sportsbook_player|under_ceiling|80-85 | 3576 | 3.04 | — | — | baseline |
| emp:sportsbook_player|under_ceiling|85-90 | 4915 | 4.30 | — | — | baseline |
| emp:sportsbook_player|under_ceiling|90-95 | 9276 | 3.49 | — | — | baseline |
| emp:sportsbook_player|under_ceiling|95-98 | 10980 | 2.46 | — | — | baseline |
| emp:sportsbook_player|under_ceiling|98-100 | 467 | 1.23 | — | — | baseline |

## 4. Originator-to-follower / Kalshi lag monitor

| metric | measured | baseline | delta | status |
|---|---:|---:|---:|---|
| lag:intl_retail | median_lag90_min=0.00 (base — Δ —); mean_cap_first=0.68 (base — Δ —); resid_pp_6h=1.99 (base — Δ —); pct_full90=49.84 (base — Δ —) | baseline |
| lag:kalshi | median_lag90_min=-25.60 (base — Δ —); mean_cap_first=0.58 (base — Δ —); resid_pp_6h=1.50 (base — Δ —); pct_full90=47.00 (base — Δ —) | baseline |
| lag:kalshi_minus_originator | median_kalshi_minus_originator_min=-25.60 (base — Δ —) | baseline |
| lag:originator | median_lag90_min=0.00 (base — Δ —); mean_cap_first=0.98 (base — Δ —); resid_pp_6h=0.92 (base — Δ —); pct_full90=76.13 (base — Δ —) | baseline |
| lag:sharp_follower | median_lag90_min=0.00 (base — Δ —); mean_cap_first=0.88 (base — Δ —); resid_pp_6h=1.09 (base — Δ —); pct_full90=64.31 (base — Δ —) | baseline |
| lag:us_retail | median_lag90_min=0.00 (base — Δ —); mean_cap_first=0.74 (base — Δ —); resid_pp_6h=1.63 (base — Δ —); pct_full90=52.16 (base — Δ —) | baseline |

## 5. Coverage & data freshness

- Receipt files scanned: 567; combo docs: 409; usable fills: 245; fill day range: 2026-10-28 .. 2026-12-27
- Alt study: ok (generated 2026-12-28T10:46:17.197034+00:00)
- Lag study: ok (generated 2026-12-28T10:39:56.194764+00:00)
- History file: `drift_metrics_history.json` (1 snapshots)

## 6. Drift thresholds and pod actions

| Trigger | Threshold | Likely meaning | Pod action |
|---|---|---|---|
| RFQ median log-drag shift | |Δy| ≥ 0.15 log units (or retention Δ ≥ 25%) | Maker tightened/loosened correlation haircut or changed multiplier ladder | Re-check same-game / high-K ticket EV vs real asks; adjust target multiple / skip tight cells |
| Alt tail residual shift | |Δ| ≥ 2.0 pp | Book changed alt extrapolation model or moved tail floor/ceiling | Re-price 85–95% alt legs; check newly fatter tail cells for value; stop claiming tightened cells |
| Originator/Kalshi lag shift | lag90 Δ ≥ 30 min or shock-capture Δ ≥ 0.10 or residual Δ ≥ 0.50pp | Feed/repricing model change or execution delay | Tighten stale-quote sniper windows / reduce resting exposure while repricing is slow |

## 7. How to run

```bash
python3 research/freebuff_runs/rfq_monitor/pricing_drift_monitor.py
```
Run daily (or after each new fill batch / odds refresh). The script is stdlib-only and opens only read-only receipts and study JSONs. History is appended to `drift_metrics_history.json`; copy the directory to `research/rfq_monitor/` if the Morning Brief reads that path.
