# GH-021: Injury-Report Event-Time Repricing Half-Life and Stale-Ladder Capture

**Verdict: NO EDGE**

## 1. Hypothesis and pre-registered test plan

Public injury/roster transactions create heterogeneous, short-lived stale prices across prop ladders and books. Event-time aligned first-seen injury reports should predict pre-close repricing direction and magnitude, and executable stale-leg edges net of fees/RFQ tax should exist only in a narrow post-report window and specific rungs — not as a durable full-slate signal.

Pre-registered design:
- Build a first-seen UTC injury/roster/transaction event table keyed to player + game ID from local archived injury report snapshots (statpad-style official editions).
- `event_utc` = report_utc of the edition where a status is first observed; every pre-event price anchor strictly `< event_utc` (no pre-report leakage); post-tip events excluded.
- Align events to Kalshi and read-only `data/odds_hist.db` snapshots at -60/-15/-5/+5/+15/+60 minutes, excluding post-start observations.
- Walk-forward (season-forward) repricing model using prior seasons for training and next season + 2026-27 as OOS/F3.
- Test executable edge after exact Kalshi fees (`ceil(0.07*p*(1-p))`) and RFQ haircut where relevant; cluster by game/ET date; BH/Holm; pre-register minimum n/date gates.
- If historical injury timestamps are absent, mark non-estimable (do NOT substitute game date as event time). Historical timestamps are present here, so the study is estimable.

## 2. Data and event construction

Source: `research/freebuff_runs/gh011_work/gh011_injury_snapshots.parquet` (official NBA injury-report editions; `report_utc` = publication time; `game_date` = America/New_York ET slate date, verified `tip_utc` -> ET date == `game_date` for 100% of rows).

| Metric | Value |
|---|---|
| First-seen events | 54,016 |
| Players | 831 |
| ET slate dates | 503 (2023-10-24 to 2026-12-16) |
| by season | 2023-24: 16,441; 2024-25: 18,054; 2025-26: 18,284; 2026-27: 1,237 |
| by transition | first_seen_listing: 42,145; to_available: 6,356; to_out: 4,714; to_probable: 354; to_questionable: 281; to_doubtful: 166 |
| minutes to tip (p10/p50/p90) | 60 / 1470 / 1620 |

Event definition (one row per first-seen status change per `player_norm` x ET game date, editions sorted by `report_utc`; emit when `new_status != prev_status`; transition classes `first_seen_listing`, `to_out`, `to_doubtful`, `to_questionable`, `to_probable`, `to_available`, `other`). All pre-event anchors strictly before `event_utc`; post-tip excluded.

## 3. Coverage and data availability (gates)

### Arm A — book (`data/odds_hist.db`, read-only URI mode=ro)
- 475,013 prop snapshot rows; 1,117 distinct snapshot timestamps over 455 days (median 2/day); NBA prop data ends 2026-04-12 (no Nov 28-29, 2026 rows).
- Prescribed -15/-5/+5 windows are near-empty; **events with both a pre and post anchor = 0**, so prescribed-offset book alignment is **non-estimable**. A relaxed pre[-720,-1 min) / post(0 min, start) pairing is used instead (141 paired events, 951 rows) and labelled as such.

### Arm B — Kalshi F3 (`research/model_continuous/quote_time_log/log/snap_*.parquet` + `research/forward_tracker/results.jsonl`)
Full F3 coverage gate **PASSED**:

| Gate | Required | Actual |
|---|---|---|
| ET dates (quote_time_log) | >= 15 | 23 (2026-12-03 to 2026-12-25) |
| Unique legs | >= 23,000 | 65,093 |
| results.jsonl rows | >= 23,000 | 30,799 |
| Settled dates | >= 15 | 22 |

- `slate_date` = America/New_York date of `game_start_utc` (never raw UTC `[:10]`). Multi-date Dec-2026 coverage satisfied; not single-date `real_kalshi_combos.jsonl` alone.
- 918 F3 events; 113 with quotes; 58,665 quote rows matched; 48 with a pre-event baseline. Prescribed `-5` window empty under 10-30 min snapshot cadence; baseline = last valid quote in [-180,-1] min.

## 4. Arm A — book event study (non-estimable at prescribed offsets; weak signal otherwise)

Price = American odds -> implied prob; no-vig over prob = over/(over+under); vig = over+under. Baseline = mean no-vig over prob in [-720,-360) (strictly pre-event). Event-time bins [-720,-360) ... [480,1440); game-cluster bootstrap 95% CIs.

Mean no-vig delta (pp) vs baseline:
- [-360,-60): -0.19 pp (CI [-0.63, +0.10])
- [-60,0): -0.94 pp (n_events=1)
- [0,60): -1.07 pp (CI [-1.62, -0.52])
- [60,180): -0.45 pp (CI [-1.07, +0.11])
- [180,480): -0.99 pp (CI [-2.37, +0.49])

Paired pre/post by transition (raw over-prob, not direction-aligned, sub-pp magnitude):
- to_available: -0.57 pp (CI [-0.94, -0.18], n=97, sign_p=8.9e-08)
- first_seen_listing: -0.97 pp (CI [-1.84, +0.18], n=24)
- to_out: +0.05 pp (CI spans zero, n=6)

Placebo (last two PRE-event snapshots, same pairing, zero news): -0.24 pp (CI [-0.66, +0.10]). Real minus placebo: +0.11 pp (CI [-1.42, +1.64], p_le0=0.43) — **no real excess over placebo**.

Walk-forward (chronological season-forward, gid groups never shared):
- fold1 train 2023-24 -> test 2024-25: insufficient n.
- fold2 train 2023-24..2024-25 -> test 2025-26: ridge MAE 0.0187 vs zero 0.0178 vs rule 0.0181; MSE-diff CI [-0.00011, +0.00007], p=0.64 — **ridge no better than zero baseline**.

Half-life fit (pooled binned): half-life 1.13 min but r2 ≈ -8.7e-09 — **not reliable; no CI**.
Ladder re-slope: null (no paired book series with >=2 rungs pre/post).

Arm A conclusion: NO EDGE; prescribed-offset alignment non-estimable, relaxed pairing shows only sub-pp moves that do not survive placebo or walk-forward.

## 5. Arm B — Kalshi F3 event study (real asks, real settlement)

Taker-only: flat $1 at the ask; exact Kalshi taker fee `ceil(0.07*p*(1-p))` via `frozen_evaluator`; no maker-fill claim, no RFQ haircut. Arms (side fixed by event): A1 `to_out`/`to_doubtful` -> NO; A2 `to_available` -> YES; A3 `first_seen_listing` with status Out -> NO. Stale gate: |entry_ask - pre_ask| <= 0.03 on traded side; entry always pre-start. Entry windows: early_15 (T,T+15], mid_60 (T+5,T+60], late_180 (T+60,T+180].

### Event-time profile (pooled yes-mid delta vs baseline, pp)
- -60: -0.19 (CI [-0.46, +0.04]); -15: 0.0
- +5 (1,15]: +0.68 pp (CI [-0.04, +15.52]) — marginal pre-correction, CI spans zero
- +15 (10,30]: +0.31 pp (CI spans zero)
- +60 (40,90]: -0.15 pp (CI spans zero)

### Direction-aligned profiles (sign applied so opposite transitions don't cancel)
- `out_down` (n=19 total, 18 with baseline): +5 window **-3.54 pp** (CI [-4.59, -2.58]); +15 -2.08 pp (CI [-3.11, -0.92]). YES price drops on Out news — a **real pre-close directional move**.
- `avail_up` (n=32 total, 21 with baseline): +5 window **-0.51 pp** (CI [-0.80, -0.22]) — moves *against* expectation on availability news = **no edge**.

### Half-life (pooled, positive-offset bins)
Half-life ~64.8 min point estimate, r2 = 0.07, n_games_boot = 27, **no bootstrap CI** (<50 valid draws). Weak fit, point estimate only.

### Ladder re-slope (Kalshi rungs)
n=168, n_events=43, mean d_slope +0.00148 (CI [-0.00143, +0.00479], p_le0=0.195) — **no significant re-slope**.

## 6. Executable edge: trades, gates, settlement neutralization

520 trades built (A1: 90, A2: 398, A3: 32); 359 binary, 161 scalar DNP; 250 candidates excluded (no graded settlement). Post-fee ROI by arm/window:

| Arm | Window | n | Dates | ROI post-fee | 95% CI (gid) | Passes gates? |
|---|---|---|---|---|---|---|
| A1 out->NO | early_15 | 75 | 6 | -14.3% | [-17.2%, -12.1%] | No (significant loss) |
| A1 out->NO | mid_60 | 15 | 1 | -13.9% | — | No |
| A2 avail->YES | early_15 | 224 | 7 | -6.6% | [-35.4%, +32.1%] | No |
| A2 avail->YES | mid_60 | 118 | 4 | +9.3% | [-36.2%, +70.9%] | No |
| A2 avail->YES | late_180 | 56 | 3 | +47.1% | [-33.3%, +167.3%] | No |
| A3 firstseen-out->NO | early_15 | 26 | 3 | -10.0% | [-11.2%, -8.2%] | No |
| A3 firstseen-out->NO | mid_60 | 6 | 1 | -11.4% | — | No |

Gates (n>=50, dates>=8, both game- and date-cluster 95% CI > 0, BH q<=0.05):
- n>=50: passed by A1-early, A2-early, A2-mid, A2-late
- **dates>=8: FAILED by all arms (max 7 dates)**
- both CI positive: FAILED by all arms
- BH/Holm: **all p_bh = 1.0** (smallest raw p 0.19 x 6 tests > 1)

Scalar settlement diagnostic: DNP/void fair-price settle ~= entry_ask (corr ~0.999), so the stale edge is neutralized and only fees remain. E.g. A1 early_15: mean payout - ask = -2.77c on all 75 scalar trades — a guaranteed per-trade loss before fees.

## 7. Guardrail compliance (CoS-064)

1. **No synthetic-ask ROI claims**: ROI/edge computed only from real Kalshi asks (`quote_time_log`) and real settlement (`results.jsonl`). Never `fs_parlay_legs.parquet` `translated_main_fair` (fair == ask, zero-vig).
2. **ET slate-date joins / full F3 coverage**: `slate_date` = America/New_York date of `game_start_utc`; no raw UTC `[:10]` slicing; full multi-date Dec-2026 coverage (23 dates, 65k legs, 30k results, 22 settled dates) — not single-date `real_kalshi_combos.jsonl` alone.
3. **Maker adverse-selection sim**: not applicable — GH-021 is taker-only, so no maker-priced ROI/EDGE claim is made and `FBQ-400 maker_fill_simulator.py` against `shadow_sim.parquet` is not invoked.
4. Walk-forward OOS, fee-adjusted ROI, game+date clustered 95% bootstrap CIs, BH/Holm: all applied.
5. Read-only SQLite only: `data/odds_hist.db` via `sqlite3.connect('file:...?mode=ro', uri=True)`; no `master.db`/`pm.db`/`snapshots.db`/`-wal`/`-shm` touched.

## 8. Verdict

**NO EDGE.**

Injury news produces a measurable, short-lived pre-close directional move in Kalshi props (Out news -> YES price down ~3.5pp within ~15 min; pooled +5 window +0.68pp marginal pre-correction), but it does **not** convert to an executable post-fee edge: DNP scalar settlement at fair ~ ask removes the stale ask leaving only fees, binary outcomes are too sparse and date-thin to clear multiplicity or the >=8-date gate, and every tested arm fails all gates. Half-life is a weak point estimate (~65 min pooled, r2=0.07; book arm r2 ~ 0) with no reliable CI. Stale-ladder capture exists only as a pre-close repricing signal, not a tradeable edge. No DEPLOYABLE FIX is supported.

## 9. Artifacts

- Report: `research/freebuff_runs/gh021_injury_news_repricing_halflife.md`
- Metrics: `research/freebuff_runs/gh021_injury_news_repricing_halflife.json`
- Work dir: `research/freebuff_runs/gh021_work/` (`events.parquet`, `book_eventstudy.json`, `f3_eventstudy.json`, `coverage_probe.json`, `book_paired_rows.csv`, `f3_trades.csv`)
- Scripts: `gh021_build_events.py`, `gh021_probe_coverage.py`, `gh021_book_eventstudy.py`, `gh021_f3_eventstudy.py`
