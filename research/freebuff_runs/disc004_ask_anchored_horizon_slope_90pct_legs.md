# DISC-004: Horizon-dependent calibration slope for 90%+ NCAAB and NBA legs, anchored to asks

**Verdict: INCONCLUSIVE** — The pre-registered horizon-specific Platt slope cannot be fitted/frozen on 2024-25 + 2025-26 data: 0 historical 90%+ legs exist in the 24-72h and >72h buckets (all historical quote timestamps are within 24.1h of tip, mostly closing ~9 min), and NCAAB has 0 historical rows with hours-to-start. The Dec 2026 real-ask panel also has 0 rows >72h. A clearly-labelled single-window Dec diagnostic did not find any horizon-specific slope improvement over a pooled slope (all CIs span 0; BH/Holm fail).

## Scope and hard rules
- Research only. No bets, no trading API, no live model/recorder/loop/process touched, no credential files read, no git commit/push.
- SQLite opened only with URI `file:<path>?mode=ro` (`odds_hist.db`); no writes/INSERT/UPDATE/VACUUM/checkpoint. No recursive grep on `data/` or `*.db`.
- All F3 joins use ET slate date: `America/New_York` date of `game_start_utc`; 2026 Nov 28-29 excluded (not in this window).
- Read-only inputs: `data/odds_hist.db` (URI ro), `research/freebuff_runs/fs_nba_base.parquet`, `research/freebuff_runs/fs_parlay_legs.parquet`, `research/model_continuous/quote_time_log/log/*.parquet`, `research/forward_tracker/results.jsonl`.
- No raw prediction CSV/parquet dumps were written. Only the final script, compact JSON and this report remain in `research/freebuff_runs/` for this study.

## 1. Coverage audit (pre-registered gate)

### Historical fit seasons 2024-25 and 2025-26

| Source | Sport | Hours-to-start coverage | 90%+ legs by bucket (0-24 / 24-72 / >72) | Notes |
|---|---|---|---:|---|
| `odds_hist.db` `prop_lines` | NBA / NFL / NHL | `snapshot_ts` vs `commence_time`; max **24.073h** | 2 / 0 / 0 | Main lines only; 418,220 precommence rows, 1,404 events; NCAAB absent; 24-72h rows are ~24.07h boundary only (16 NBA events) |
| `fs_nba_base.parquet` alt-rung proxy | NBA | `lead_min` median ~9.36 min, max 546.8 min (9.1h) | 220,605 / 0 / 0 | 2024-25 113,884; 2025-26 106,721; translated zero-vig proxy from odds_hist closing main line; 874 games / 323 dates |
| `fs_parlay_legs.parquet` | NBA (`translated_main_fair`) | **100% missing** (no quote timestamp/tip) | 137,000 / n.a. / n.a. | 2024-25 70,046; 2025-26 66,954; not usable for horizon buckets; zero-vig synthetic (no ROI/EDGE claims) |
| `fs_parlay_legs.parquet` | NCAAB (`book_game_contract`) | **100% missing** (no quote timestamp/tip) | 2,331 / n.a. / n.a. | 2024-25 1,201; 2025-26 1,130; moneyline YES/NO only, all 90%+; real-vig book contract proxy |
| `ncaab_legs.parquet` | NCAAB | `lag_min` only in Dec 2026 FWD split (per DISC-001); no 2024-25/25-26 rows | 0 historical | Cannot supply fit seasons |

**Required fit-bucket counts for 90%+ legs (NBA proxy + NCAAB):**
- `0-24h`: 220,605 NBA proxy legs (plus NCAAB 2,331 with no hours-to-start).
- `24-72h`: **0** historical 90%+ legs (odds_hist has only boundary main-line rows at 24.07h, none 90%+).
- `>72h`: **0** historical rows in any source.

### Dec 1-16 2026 real-ask panel (`quote_time_log` + `results.jsonl`)

Full Dec-2026 F3 coverage (spread<=0.05, pregame, valid, settled):
- All-window (quote_time_log spans Dec 3-24): **57,450 legs**, 28,841 tickers, 932 games, **21 ET dates** (Dec 3-24). Gate (15+ dates, 23k+ legs) passes on the full panel.
- Dec 1-16 window: quote_time_log starts **2026-12-03T06:18Z**, so Dec 1-2 have no quotes. Dec 3-16 has **14 ET dates**, **627,767 snapshot rows**, **38,214 ticker-side legs** (NBA 16,139 / NCAAB 18,569 / NHL 3,506). Overall n_days >=14 passes exactly at 14; per-sport NBA only 11 dates.

90%+ deduped leg panel (one quote per ticker-side-bucket, nearest bucket midpoint 12h / 48h):

| Sport | Bucket | Legs | Games | Dates | Mean ask | Mean hit | Ask − hit (pp) | Median minutes-to-tip |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 0-24h | 2,838 | 61 | 11 | 0.9292 | 0.9172 | +1.20 | 502.9 |
| NBA | 24-72h | 310 | 21 | 7 | 0.9440 | 0.8871 | +5.69 | 1,519.6 |
| NCAAB | 0-24h | 4,616 | 477 | 14 | 0.9490 | 0.9350 | +1.40 | 380.1 |
| NCAAB | 24-72h | 107 | 89 | 12 | 0.9604 | 0.9720 | −1.16 | 1,790.1 |
| NHL | 0-24h | 632 | 82 | 12 | 0.9252 | 0.8956 | +2.96 | 470.1 |
| all | >72h | 0 | 0 | 0 | n.a. | n.a. | n.a. | n.a. |

**Pre-registered gate result:** `pre_registered_horizon_slope_fit_possible = False`. The required horizon-specific Platt slopes for 24-72h and >72h cannot be estimated on 2024-25 + 2025-26 data, so the pre-registered pass rule ("horizon-specific slope beats pooled slope with lower CI above zero on Brier") cannot be evaluated.

## 2. Historical pooled Platt fits (2024-25 + 2025-26 only)

Model: `logit(P(hit)) = a + b * logit(ask-implied q)`; cluster-robust SE by game.

| Sport / source | n | Games | Dates | Mean ask | Mean hit | Brier raw | Brier Platt | LogLoss raw | LogLoss Platt | Slope b | 95% CI (cluster) | Intercept a |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| NBA alt-rung proxy | 220,605 | 874 | 323 | 0.97484 | 0.96497 | 0.03288 | 0.03277 | 0.14159 | 0.13625 | 0.5553 | [0.5249, 0.5856] | 1.0242 |
| NCAAB book_game_contract moneyline | 2,331 | 2,331 | 256 | 0.95250 | 0.94208 | 0.05342 | 0.05328 | 0.20892 | 0.20773 | 1.0613 | [0.7783, 1.3442] | −0.3846 |

Notes: NBA historical asks are translated zero-vig proxies (not real Kalshi asks); NCAAB historical asks are real-vig book contracts, but only moneyline 90%+ legs and no hours-to-start. NCAAB slope CI includes 1; no strong ask-shrink is present in the required fit seasons.

## 3. Frozen pooled slope applied to Dec 3-16 2026 real-ask legs

Comparison against raw ask and current production baseline (conservative 0.94-0.95 cap; `cap95 = min(ask, 0.95)`):

| Sport | n | Games | Dates | Mean ask | Hit | Brier raw | Brier pooled | Brier cap95 | LogLoss raw | LogLoss pooled | LogLoss cap95 | Mean p pooled |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 3,148 | 61 | 11 | 0.93063 | 0.91423 | 0.07813 | 0.07798 | 0.07802 | 0.29226 | 0.28972 | 0.29013 | 0.92354 |
| NCAAB | 4,723 | 477 | 14 | 0.94926 | 0.93585 | 0.05910 | 0.05893 | 0.05927 | 0.23049 | 0.22900 | 0.23207 | 0.93798 |

Leg-level paired Brier tests (improvement = baseline loss − candidate loss; two-sided bootstrap p; B=2000; BH/Holm within family of 6 leg tests):

| Comparison | n | ΔBrier (candidate − baseline) | 95% game-clustered CI | p (2-sided) | BH q | Holm p |
|---|---:|---:|---|---:|---:|---:|
| NBA pooled vs raw ask | 3,148 | −0.000152 | [−0.000355, +0.000061] | 0.176 | 0.335 | 0.825 |
| NBA cap95 vs raw ask | 3,148 | +0.000116 (raw − cap) | [−0.000038, +0.000280] | 0.165 | 0.335 | 0.825 |
| NBA cap95 vs pooled | 3,148 | +0.000036 (cap − pooled) | [−0.000128, +0.000199] | 0.706 | 0.706 | 0.825 |
| NCAAB pooled vs raw ask | 4,723 | −0.000170 | [−0.000475, +0.000129] | 0.279 | 0.335 | 0.825 |
| NCAAB cap95 vs raw ask | 4,723 | +0.000167 (raw − cap) | [−0.000108, +0.000404] | 0.226 | 0.335 | 0.825 |
| NCAAB cap95 vs pooled | 4,723 | +0.000336 (cap − pooled) | [+0.000023, +0.000655] | 0.036 | 0.216 | 0.216 |

- The frozen pooled slope gives tiny point Brier improvements over raw ask (−0.00015 NBA, −0.00017 NCAAB), but both CIs span 0 and both fail BH/Holm.
- NCAAB pooled beats the 0.95 cap pointwise (CI lower >0) but fails BH/Holm after the 6-test correction (q=0.216, Holm=0.216).
- No production-baseline replacement is supported.

### Joint-probability error (same-game pairs of distinct tickers, 90%+ legs)
Joint event `y = hit1*hit2`, predicted joint = product of leg probabilities; ratio = mean(predicted joint) / mean(realized joint).

| Sport | Model | Pairs | Games | Realized joint | Pred joint | Ratio | Joint Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | raw ask | 1,559 | 61 | 0.8358 | 0.8660 | 1.036 | 0.13761 |
| NBA | pooled | 1,559 | 61 | 0.8358 | 0.8529 | 1.020 | 0.13686 |
| NCAAB | raw ask | 2,193 | 472 | 0.9015 | 0.9014 | 0.9998 | 0.08711 |
| NCAAB | pooled | 2,193 | 472 | 0.9015 | 0.8802 | 0.976 | 0.08778 |

- NBA: pooled beats raw on joint Brier by 0.000751 (CI [−0.001345, −0.000182], p2=0.011, BH/Holm 0.044 in the 4-test joint family), but both models still overstate the realized joint rate (raw 3.6%, pooled 2.0%).
- NCAAB: raw ask is best (joint Brier 0.08711 vs pooled 0.08778); pooled difference CI spans 0 (p2=0.099, BH/Holm 0.132).

### Fee / RFQ-haircut survival (diagnostic only; no ROI/EDGE claim)
Exact Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`; RFQ sensitivity applies a 5% payout haircut (`H=0.95`). Mean edge per $1-payout contract (pp):

| Sport | Model | Gross edge | After taker fee | After fee + 5% RFQ haircut |
|---|---|---:|---:|---:|
| NBA | raw ask | 0.00 | −1.00 | −5.95 |
| NBA | pooled | −0.71 | −1.71 | −6.66 |
| NBA | cap95 | −0.49 | −1.49 | −6.44 |
| NCAAB | raw ask | 0.00 | −1.00 | −6.05 |
| NCAAB | pooled | −1.13 | −2.13 | −7.18 |
| NCAAB | cap95 | −1.27 | −2.27 | −7.31 |

No model survives fees or the RFQ haircut; this is a probability calibration study, not a bet edge. Guardrail 3 (maker adverse-selection simulation) is not triggered because no maker-priced ROI/EDGE claim is made.

## 4. Single-window horizon diagnostic (NOT pre-registered)

Fits on Dec 3-8 2026 real asks, tests on Dec 9-16 2026. Cannot satisfy the multi-season fit requirement or the 14-day test gate; reported only as a signal check. One quote per ticker-side-bucket nearest midpoint (0-24h = 12h; 24-72h = 48h); same-game cluster by `gid`.

Fit slopes (Dec 3-8):

| Sport | n_fit | Pooled slope [95% CI] | 0-24h slope [95% CI] (n_fit) | 24-72h slope [95% CI] (n_fit) |
|---|---:|---|---|---|
| NBA | 1,134 | 0.8138 [0.1828, 1.4448] | 0.7193 [0.0867, 1.3518] (959) | 1.4642 [0.2021, 2.7264] (175) |
| NCAAB | 2,257 | 0.6639 [0.3202, 1.0077] | 0.6342 [0.2936, 0.9747] (2,217) | 7.1486 [1.0022, 13.2949] (40) — unstable small sample |

Test results (Dec 9-16) and horizon-specific vs pooled tests (improvement = pooled loss − horizon loss; positive = horizon better; BH/Holm over 4 horizon-vs-pooled leg tests; joint family separately):

| Sport | Bucket | n_test | Games | Dates | Brier raw | Brier cap95 | Brier pooled | Brier horizon | Horizon − pooled | 95% CI | p2 | BH q | Holm p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| NBA | 0-24h | 1,879 | 41 | 5 | 0.077685 | 0.077574 | 0.077498 | 0.077503 | +0.000006 | [−0.000212, +0.000215] | 0.988 | 0.988 | 1.000 |
| NBA | 24-72h | 135 | 12 | 3 | 0.102420 | 0.101688 | 0.100823 | 0.101429 | +0.000606 | [−0.004306, +0.005609] | 0.817 | 0.988 | 1.000 |
| NCAAB | 0-24h | 2,399 | 239 | 8 | 0.054134 | 0.054513 | 0.054195 | 0.054212 | +0.000017 | [−0.000004, +0.000040] | 0.119 | 0.352 | 0.476 |
| NCAAB | 24-72h | 67 | 50 | 7 | 0.014658 | 0.015866 | 0.016205 | 0.029887 | +0.013682 | [−0.007032, +0.032100] | 0.176 | 0.352 | 0.528 |

Joint-probability diagnostic (same-game distinct-ticker pairs):

| Sport | Bucket | Pairs | Realized joint | Joint Brier pooled | Joint Brier horizon | Horizon − pooled | 95% CI | p2 |
|---|---|---:|---:|---:|---:|---:|---|---:|
| NBA | 0-24h | 931 | 0.8357 | 0.13710 | 0.13715 | +0.000057 | [−0.000674, +0.000806] | 0.907 |
| NBA | 24-72h | 65 | 0.8154 | 0.14962 | 0.14592 | −0.003705 | [−0.014230, +0.019978] | 0.688 |
| NCAAB | 0-24h | 1,130 | 0.9133 | 0.07953 | 0.07956 | +0.000029 | [−0.000022, +0.000082] | 0.269 |
| NCAAB | 24-72h | 13 | 1.0000 | 0.01289 | 0.03776 | +0.024870 | [−0.008255, +0.060784] | 0.178 |

- No bucket/sport shows a horizon-specific slope that beats pooled with CI excluding zero; all BH/Holm q and Holm p are far above 0.05.
- Raw ask is as good or better than both fitted models in NCAAB 24-72h (Brier 0.01466) and NCAAB 0-24h (0.05413).
- The fitted NCAAB 24-72h slope (7.15 from 40 legs with hit ~98%) is a small-sample overfit and makes test Brier much worse; this matches Le's warning that much raw slope variation is noise.
- Fee/RFQ survival is negative for every model (e.g., NBA mean edge after fee + 5% RFQ haircut: raw −5.95pp, pooled −7.44pp, horizon −6.93pp; NCAAB: raw −6.05pp, pooled −8.02pp, horizon −8.06pp).

## 5. Multiplicity
- Frozen pooled leg family: 6 tests, BH/Holm reported above; no survivor at q<=0.05.
- Frozen pooled joint family: 4 tests; NBA pooled-vs-raw joint Brier survives (BH/Holm 0.044), but the NCAAB counterpart is null and pooled still overstates realized joint rate (1.020x NBA).
- Horizon diagnostic families: 4 leg-Brier tests and 4 joint tests; min BH q = 0.352 (leg) and 0.538 (joint); min Holm p = 0.476 (leg) and 0.712 (joint). No horizon-specific slope passes.

## 6. Why it missed / data gap
- **Primary blocker:** the required multi-season fit cannot observe the 24-72h and >72h horizons. `odds_hist.db` has a maximum snapshot lead of 24.073h (almost entirely <=24h and mostly closing). `fs_nba_base` alt-rung 90%+ legs have median lead ~9.36 min and max 9.1h. NCAAB has no historical hours-to-start in any derived file. The 24-72h historical 90%+ count is 0; >72h historical count is 0.
- **Eval-side blocker:** real Dec 2026 quotes also have 0 rows >72h (max minutes_to_tip 2,156.8 = 35.9h). Only 0-24h and 24-72h buckets exist in real asks, and the 24-72h bucket is small (310 NBA, 107 NCAAB deduped legs; 7/12 dates).
- **Window blocker:** `quote_time_log` starts Dec 3 2026, so the Dec 1-16 window has 14 ET dates (not 15+); overall gate n_days>=14 passes exactly, NBA alone has 11 dates.
- Historical NBA 90%+ asks are zero-vig translated proxies; no real Kalshi ask history exists for 2024-25/2025-26. No ROI/EDGE claim is made from them.

## 7. Next hypothesis
Build a read-only historical quote-timestamp + scheduled-tip export for Kalshi sports legs across full seasons (or extend odds_hist/quote capture backward with multi-day-out snapshots), then rerun the pre-registered three-bucket Platt slope fit with strict season walk-forward and game-clustered CIs. Until then, do not deploy horizon-specific shrink rules for 90%+ legs; keep the current production rule (ask or conservative 0.94-0.95 cap) and treat any horizon-specific slope as unvalidated. Separately, a season-grouped CV ask-shrink test (DISC-005 candidate) can use the available 90%+ NCAAB/NBA legs without needing horizons.

## Artifacts
- Script: `research/freebuff_runs/disc004_ask_anchored_horizon_slope_90pct_legs.py`
- Compact results JSON: `research/freebuff_runs/disc004_ask_anchored_horizon_slope_90pct_legs.json`
- This report: `research/freebuff_runs/disc004_ask_anchored_horizon_slope_90pct_legs.md`
- No raw prediction dumps retained.
