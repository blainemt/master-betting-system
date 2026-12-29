# 00_FBQ-DREAM-20261227-C1-rfq-inventory-skew — Contrarian prototype: RFQ market-maker inventory/skew exploitation

**Study:** `00_FBQ-DREAM-20261227-C1-rfq-inventory-skew` (FIN-03, dream pass 2026-12-27 PT, contrarian rank 1)
**Owners:** Devon (Builder) — prototype and backtest; Maya (Red-Team Auditor) — leakage, fees, multiplicity, maker adverse selection.
**Generated:** 2026-12-28 (PT), seed 20261228.
**Verdict:** **KILL — no EDGE.** The quote-revision streak signal is real in quoted mid prices (date-cluster t up to 7.68, BH q < 0.001), but it is too small to beat the spread plus exact fees: every taker fade cell has negative real-fee EV (T1 n = 6,359, ROI on capital -6.21%, date-cluster t = -4.90), and every maker cell with n >= 50 has negative fill-conditional EV after exact maker fee and adverse-selection simulation. Pass gate not met; KILL gate triggered (fill-conditional EV <= 0).

## Hypothesis

RFQ quote revisions are market-maker inventory signals. Repeated one-way ask revisions imply skew and leave the lagging opposite-side quote stale. Pre-registered test: a signed one-way ask-revision streak predicts next-quote reversion (`-sign(streak) * (mid_{t+1} - mid_t) > 0`), and fading the streak has positive real-fee EV as a taker at the real Kalshi ask or as a passive maker bid on the cheapened side.

## Data and fixed split

Inputs (all read-only): `research/model_continuous/quote_time_log/log/snap_*.parquet` (real Kalshi yes_bid/yes_ask/no_bid/no_ask; no `translated_main_fair`), `research/forward_tracker/results.jsonl` (settled outcomes), `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded; entry timestamps match the quote log 100%).

- Fixed split: fit/calibrate on `slate_date <= 2026-12-02` ET; walk-forward test `2026-12-03..2026-12-26` ET; Dec 27+ sealed.
- The quote log begins 2026-12-03, so the fit window has **0 rows**. The rules are pre-registered with no fitted parameters; the whole evaluation is out-of-sample walk-forward on the test window.
- ET `slate_date` is always derived from `game_start_utc` converted to `America/New_York`. No UTC `[:10]` slicing.

Coverage (CoS-064 guardrail 2):

| Metric | Value |
|---|---:|
| quote_time_log snapshot files scanned | 572 |
| raw quote rows | 3,273,906 |
| raw unique tickers | 73,336 |
| raw ET dates | 27 (2026-12-03 .. 2026-12-29) |
| liquid pregame yes-book panel rows | 1,209,835 |
| liquid panel unique tickers | 64,813 |
| liquid panel ET dates (Dec 3–26) | 23 |
| settled results.jsonl tickers | 31,153 |
| signal-event tickers joined to results | 6,359 |
| shadow_sim rows / match to quote log | 9,989 / 100.0% |
| 15+ ET dates gate / 23k+ legs gate | PASS / PASS |

Liquid panel filters: yes side only (no quotes are exact complements: `no_ask = 1 - yes_bid`), `pregame`, `ask_valid`, `minutes_to_tip > 0`, `0 < yes_bid < yes_ask < 1`, spread <= 5c, one row per (ticker, snapshot), snapshot ET date <= 2026-12-26. Median gap between a ticker's pregame snapshots is 30.15 min.

## Signal definition (pre-registered)

Ask revision in ticks = `round((yes_ask_t - yes_ask_{t-1}) / 0.01)`; a step only counts when the gap from the previous pregame snapshot <= 360 min (otherwise streak resets).
- `streak_ask`: signed length of consecutive same-sign non-zero ask revisions ending at t.
- `streak_askonly`: same, but only steps where the bid revision is 0 (lagging opposite-side quote unchanged).
- Shadow rows: side-specific own-ask streak (side=no uses `no_ask = 1 - yes_bid`, so its revision is the negated yes bid revision).

Pre-registered cells: Q1–Q4 (reversion, `|streak| >= 2/3` for ask and ask-only), T1–T4 (taker fade, same thresholds, one bet per ticker at the first signal), M1_2/M1_3/M2_2/M2_3 (maker fade on shadow_sim, own-ask down-streak <= -2/-3, ask and ask-only). Full definitions and gates are in `research/freebuff_runs/dream_c1_rfq-inventory-skew_prereg.json`.

## Results — quote reversion (out-of-sample walk-forward)

Target: `-sign(streak) * (mid_{t+1} - mid_t)` in ticks (mid = average of yes bid/ask; 1 tick = 1 cent). Positive = next quote reverts against the streak.

| Cell | Signal | n events | Tickers | ET dates | Mean reversion (mid ticks) | Mean reversion (ask ticks) | % positive / % zero | Date-cluster t (mid) | gid-cluster t | BH q (all 12) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Q1 | `abs(streak_ask) >= 2` | 16,484 | 12,422 | 22 | +0.056 | +0.178 | 30.3 / 47.9 | **3.42** | 5.97 | 0.0095 |
| Q2 | `abs(streak_ask) >= 3` | 1,688 | 1,450 | 21 | -0.014 | +0.079 | 25.9 / 47.9 | 1.10 | 2.92 | 0.4485 |
| Q3 | `abs(streak_askonly) >= 2` | 2,351 | 2,188 | 21 | +0.171 | +0.434 | 35.4 / 50.0 | **7.68** | 5.87 | 0.0000024 |
| Q4 | `abs(streak_askonly) >= 3` | 53 | 51 | 15 | +0.226 | +0.472 | 39.6 / 47.2 | **3.08** | 2.43 | 0.0223 |

Q1, Q3 and Q4 clear the revision-streak signal threshold (date-cluster t >= 2.5) and BH q <= 0.05. Q3 is the cleanest: when the ask moves one way while the bid stays unchanged, the next quoted mid reverts by about 0.17 ticks on average. Q2 (streak >= 3 on any ask revisions) is not significant. The reversion magnitudes are small: less than 1 cent of mid move, and 47–50% of next-quote mid changes are exactly zero.

## Results — taker fade EV (real Kalshi asks, exact taker fee, one bet per ticker)

Rule: first signal event per ticker; if ask rose (streak > 0) buy NO at real `no_ask = 1 - yes_bid`; if ask fell buy YES at `yes_ask`. Exact taker fee `ceil(0.07 * p * (1-p) * 100)/100`. Settled from `results.jsonl`. `roi_on_capital_post_fee` = sum(net)/sum(price+fee). Canonical flat-$1 metrics from `frozen_evaluator.py` are in the results JSON (`frozen_evaluator` block per cell).

| Cell | Signal | n bets | ET dates | Hit rate | Mean ask | EV/contract (post fee) | ROI on capital (post fee) | Flat-$1 ROI (post fee, frozen evaluator) | Date-cluster t (PnL) | gid-cluster t | ROI date-boot 95% CI | BH q (all 12) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| T1 | `abs(streak_ask) >= 2` | 6,359 | 20 | 46.42% | 47.92% | -3.07c | -6.21% | -8.40% | **-4.90** | -5.70 | [-8.76%, -3.89%] | 0.0005 |
| T2 | `abs(streak_ask) >= 3` | 676 | 20 | 47.19% | 47.50% | -2.00c | -4.07% | -6.46% | -1.53 | -1.16 | [-10.16%, +0.46%] | 0.3159 |
| T3 | `abs(streak_askonly) >= 2` | 1,328 | 20 | 44.50% | 45.28% | -2.21c | -4.73% | -9.83% | -1.41 | -1.57 | [-8.52%, -1.37%] | 0.3218 |
| T4 | `abs(streak_askonly) >= 3` | 33 | 16 | 45.45% | 41.45% | +2.52c | +5.86% | -21.08% | -0.08 | +0.40 | [-29.25%, +28.13%] | 1.0000 |

No taker cell passes: T1 is significantly **negative** (date-cluster t = -4.90, hit rate 1.50pp below the average ask before fees, mean fee 1.57c), and T2–T4 are insignificant. T4 has n = 33 (< 50 gate) and its positive ROI-on-capital is driven by a few high-priced contracts; its flat-$1 ROI is -21.08% and date-cluster t is -0.08. The directional reversion in Q1/Q3 (+0.06 to +0.17 mid ticks) is far smaller than the 1–2c spread and the ~1.5c taker fee, so fading the streak loses money.

## Results — maker fade EV on shadow_sim (CoS-064 guardrail 3)

Simulator: reusable FBQ-400 `maker_fill_simulator.py` from `research/freebuff_runs/fbq667_work/maker_fill_simulator.py` (the top-level path named in the brief is not present on disk). Strict fill rule `min ask <= L`, `L = bid` primary and `L = bid + 1c` (capped passive) sensitivity; exact maker fee `ceil(0.0175 * p * (1-p) * 100)/100`; date- and gid-cluster bootstrap (B = 1000). No synthetic asks.

| Cell | Signal (own-ask streak) | n rows | n filled (L=bid) | Fill rate | y all | y given fill | Adverse selection (y_fill - y_all) | Fill-conditional EV vs L (post fee) | ROI date-boot 95% CI | Date-boot p(EV <= 0) | BH q (all 12) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| M0 | baseline all shadow rows | 9,989 | 1,260 | 12.6% | 50.57% | 52.70% | +2.13pp | -0.97% | [-4.71%, +3.24%] | 0.680 | (reference) |
| M1_2 | `side_ask_streak <= -2` | 269 | 57 | 21.2% | 43.87% | 40.35% | -3.52pp | -16.45% | [-49.35%, +22.60%] | 0.807 | 1.0 |
| M1_3 | `side_ask_streak <= -3` | 45 | 10 | 22.2% | 42.22% | 40.00% | -2.22pp | -31.03% | [-77.07%, +48.66%] | 0.828 | 1.0 |
| M2_2 | `side_askonly_streak <= -2` | 18 | 2 | 11.1% | 44.44% | 0.00% | -44.44pp | -100.0% | [-100%, -100%] | 1.000 | 1.0 |
| M2_3 | `side_askonly_streak <= -3` | 0 | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |

Sensitivity at `L = bid + 1c`: M0 fill-conditional EV -1.78% (n_filled 2,508); M1_2 -16.11% (n_filled 90); M1_3 -16.20% (n_filled 20); M2_2 -100% (n_filled 2). No maker cell has positive fill-conditional EV; M1_3, M2_2 and M2_3 are below the n >= 50 gate and M2_2/M2_3 are too thin to conclude anything except "no support". The fill-conditional EV <= 0 KILL condition is triggered by M1_2 (n = 269, 57 fills, EV -16.45%, bootstrap p(EV <= 0) = 0.807, CI spans zero) and by the baseline.

## Verdict and reasoning

- **EDGE: false. Label: KILL** (gate rule: fill-conditional EV <= 0 after exact fee and adverse-selection simulation).
- The mechanism is partially confirmed at the quote level: one-way ask-revision streaks predict statistically significant next-quote reversion in the mid (Q1 t = 3.42, q = 0.0095; Q3 t = 7.68, q = 2.4e-6; Q4 t = 3.08, q = 0.022; gid-cluster t 5.87–5.97 for Q1/Q3). This is the first-time evidence for the revision-streak direction.
- It is not tradable at Kalshi costs in this sample. The reversion is 0.06–0.17 mid ticks (0.18–0.43 ask ticks) vs a 1–2c spread and ~1.5c taker fee; the pre-registered taker fade loses 2–3c per contract (T1 flat-$1 ROI -8.40%, one-contract ROI -6.21%, t = -4.90). The maker cells that clear n >= 50 are also negative after exact fee and fill-conditional adverse-selection simulation.
- Q3 (ask-only revision with the bid unchanged) is partly a bid-ask bounce/microstructure effect: the ask moved while the bid stayed stale and the mid partially retraces. That does not imply a tradable directional price move, and T3 confirms no real-fee EV.
- All pre-registered cells and both multiplicity families (BH q per family and across all 12 cells) are reported; no post-hoc cell is claimed.

## Red-team checklist (Maya)

- [x] Split strictly chronological; no post-tip or holdout rows: signals use only snapshots up to t; ET `slate_date` from `game_start_utc`; all dates 2026-12-03..2026-12-26; Dec 27+ sealed. Fit window (<= 2026-12-02) has 0 quote rows; rules pre-registered with no fitted parameters.
- [x] Exact Kalshi fees re-checked: taker `ceil(0.07*p*(1-p)*100)/100` (mean fee 1.43–1.70c), maker `ceil(0.0175*p*(1-p)*100)/100` via `maker_fill_simulator.py`; real Kalshi asks only (no `translated_main_fair`).
- [x] Multiplicity controlled: 4 pre-registered cells per family (12 total), BH q reported per family and combined.
- [x] Maker adverse selection priced: fill-conditional `E[y | min ask <= L]` with `L = bid` and `L = bid + 1c`, strict crossing rule, date and gid cluster bootstrap on `shadow_sim.parquet`.
- [x] `frozen_evaluator.py` rerun on all 4 taker variant preds (T1: n = 6359, flat-$1 ROI post fee -8.40%, one-contract ROI post fee -6.21%, Brier skill vs market -2.47); `blind_recompute.py` on T1: **REPRO_OK_NO_EDGE**, all 12 numeric claims MATCH, split status CLEAN, temporal split clean. No promotion requested (KILL verdict).
- Caveat: quote log snapshots are ~30 min apart (median gap 30.15 min), so "next quote" is the next logged snapshot, not an instantaneous RFQ tick. The signal may look different at true RFQ revision cadence; that data is not available locally (raw `shadow_quotes.db` offloaded).

## Artifacts

- Report: `research/freebuff_runs/dream_c1_rfq-inventory-skew_report.md`
- Results JSON: `research/freebuff_runs/dream_c1_rfq-inventory-skew_results.json`
- Pre-registration: `research/freebuff_runs/dream_c1_rfq-inventory-skew_prereg.json`
- Extraction script: `research/freebuff_runs/dream_c1_rfq-inventory-skew_extract.py`
- Analysis script: `research/freebuff_runs/dream_c1_rfq-inventory-skew.py`
- Agent37 streak job script: `research/freebuff_runs/dream_c1_rfq-inventory-skew_work/compute_streaks.py`
- Compact metadata: `research/freebuff_runs/dream_c1_rfq-inventory-skew_work/extract_meta.json`, `research/freebuff_runs/dream_c1_rfq-inventory-skew_work/compute_summary.json`
- Frozen evaluator outputs: `research/freebuff_runs/dream_c1_rfq-inventory-skew_work/frozen_T1.json`, `research/freebuff_runs/dream_c1_rfq-inventory-skew_work/frozen_T2.json`, `research/freebuff_runs/dream_c1_rfq-inventory-skew_work/frozen_T3.json`, `research/freebuff_runs/dream_c1_rfq-inventory-skew_work/frozen_T4.json`
- Intermediate per-row prediction CSV and derived parquet dumps were deleted after evaluation per disk-hygiene rules.

Repro: `python3 research/freebuff_runs/dream_c1_rfq-inventory-skew_extract.py` -> Agent37 `run-batch --script research/freebuff_runs/dream_c1_rfq-inventory-skew_work/compute_streaks.py --input research/freebuff_runs/dream_c1_rfq-inventory-skew_work/a37_in --output-dir research/freebuff_runs/dream_c1_rfq-inventory-skew_work/a37_out --memory 8 --pip numpy --pip pandas --pip pyarrow` -> `python3 research/freebuff_runs/dream_c1_rfq-inventory-skew.py`.
