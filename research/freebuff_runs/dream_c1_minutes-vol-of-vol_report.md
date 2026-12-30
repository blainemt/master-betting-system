# 00_FBQ-DREAM-20261229-C1-minutes-vol-of-vol — Contrarian prototype: Volatility-of-volatility on player minutes

**Study:** `00_FBQ-DREAM-20261229-C1-minutes-vol-of-vol` (FIN-02, dream pass 2026-12-29 PT, contrarian prototype rank 1)
**Owners:** Devon (Builder) — prototype and backtest; Maya (Red-Team Auditor) — leakage, fees, multiplicity and maker adverse selection.
**Generated:** 2026-12-29 (PT), seed 20261229.
**Verdict:** **KILL — no EDGE.** Deep-alt tail prop sides for high-minutes-dispersion players do not beat the real Kalshi ask after exact fees. The high-vol bucket has negative post-fee EV in every pre-registered cell (best high-vol cell T6 date-cluster t = -0.61; primary T1 n = 2,838, hit rate 11.38% vs mean ask 13.64%, EV -3.51c/contract, date-cluster t = -2.51, BH q = 0.056). The low-vol bucket is also negative (T2 t = -5.09). Every maker cell has non-positive fill-conditional EV after exact maker fee and adverse-selection simulation. Pass gate not met; KILL gate triggered.

## Hypothesis

The market prices alt lines off a point minutes projection. When a player's prior minutes dispersion is high, the true prop distribution has wider tails, so deep-alt tail sides are underpriced relative to the real Kalshi ask. Pre-registered test: estimate per-player minutes dispersion from prior box-score games, bucket deep-alt tail prop sides into high/low minutes-dispersion buckets, and compare realized hit rate and post-fee EV against real Kalshi asks.

## Data and fixed split

Inputs (all read-only):
- `research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet` (box-score player games, 2026-11-18..2026-12-26, 6,579 rows)
- `research/freebuff_runs/_fbq711_work/f3_panel.parquet` (real Kalshi bid/ask panel; `fair`/`translated_main_fair` never used)
- `research/forward_tracker/results.jsonl` (settled outcomes)
- `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (maker fill cache; raw `shadow_quotes.db` offloaded by Backup Bot)
- `research/model_continuous/quote_time_log/log/manifest.jsonl` (recorder manifest coverage)

- Fixed split: fit/calibrate on box-score games with date <= 2026-12-02 ET; walk-forward test on 2026-12-03..2026-12-26 ET (max_date <= 2026-12-26; Dec 27+ sealed). No fitted model coefficients; only the high/low dispersion threshold is calibrated on the fit window (median prior minutes std of 402 players with >=4 games through 2026-12-02 = **4.745 minutes**).
- Test features use box-score games strictly before the ET `slate_date` (walk-forward, no same-day or future info).
- ET `slate_date` is derived from `game_start_utc` converted to `America/New_York` for every panel row (100.0% match with the panel `date` column). No UTC `[:10]` slicing.

Coverage (CoS-064 guardrail 2):

| Metric | Value |
|---|---:|
| quote_time_log manifest files | 601 |
| quote_time_log manifest rows | 3,442,416 |
| f3_panel all-sport rows / ET dates | 57,566 / 18 (2026-12-03..2026-12-25) |
| f3_panel NBA rows / unique tickers / ET dates | 28,233 / 14,126 / 17 (2026-12-03..2026-12-25) |
| results.jsonl settled tickers | 33,925 |
| NBA panel ticker match to results.jsonl | 100.0% (0 missing) |
| joined NBA tickers after prior-history filter | 13,550 (17 ET dates) |
| prior games per player (min / median / max) | 5 / 10 / 18 |
| shadow_sim NBA rows / matched tail-side rows / dates | 5,536 / 2,655 / 9 |
| 15+ ET dates gate / 23k+ legs gate | PASS / PASS |

Note: the box-score file starts 2026-11-18, so the prior-20-game window has 5–18 available games (median 10), not a full 20 for early dates. Box-score `reason` tags are sparse and non-informative (94 non-COACH'S DECISION rows, 99% DNP); DNP rows carry availability through `minutes = 0` and `stat = 0`. f3_panel has one pregame snapshot per ticker-side (mean 51.6 minutes to tip). NBA panel rows end 2026-12-25 (no 2026-12-26 NBA rows).

## Signal definition (pre-registered)

Full definitions are in `research/freebuff_runs/dream_c1_minutes-vol-of-vol_prereg.json`.

- History: last 20 box-score games strictly before ET `slate_date`; DNP rows have minutes = 0 and stat values = 0; require >= 5 prior games.
- Minutes dispersion: sample standard deviation (ddof = 1) of prior-window minutes. `high_vol` = dispersion >= 4.745 min (fit-window median); `low_vol` = below threshold.
- Line depth: `z = (line - prior_stat_mean) / max(prior_stat_std, 0.5)` for the prop's stat (`pts`, `reb`, `ast`, `tpm`), using the same prior window with DNP stats = 0.
- Deep tail: `|z| >= 1.0` (primary) and `|z| >= 1.5` (stricter). If `z >= +thr`, buy YES (over) at the real yes ask; if `z <= -thr`, buy NO (under) at the real no ask.
- Price: real Kalshi side ask from `f3_panel` (`0 < ask < 1`); exact taker fee `ceil(0.07 * p * (1-p) * 100)/100` per contract.
- `p_model`: Jeffreys-smoothed empirical prior tail-side win rate `(wins + 0.5) / (n_prior + 1)`.
- Pre-registered cells: T1–T8 (taker tail buys) and M1–M4 (maker tail buys on `shadow_sim`), 12 cells total. M0 is a reference baseline and is excluded from multiplicity.

## Results — taker tail buys (real Kalshi ask, exact taker fee)

`roi_on_capital_post_fee` = sum(net PnL)/sum(ask+fee, one contract). Flat-$1 ROI and `roi_one_contract_post_fee` are from `frozen_evaluator.py`. Date-cluster t is on per-row post-fee PnL, cluster = ET `slate_date` (17 dates).

| Cell | Bucket / tail / market | n | ET dates | Hit rate | Mean ask | EV/contract (post fee) | ROI on capital (post fee) | Date-cluster t (PnL) | Date-cluster p | BH q (all 12) | Frozen flat-$1 ROI | Frozen one-contract ROI | Brier skill vs market |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| T1 | high_vol `|z|>=1.0` all | 2,838 | 17 | 11.38% | 13.64% | -3.51c | -23.56% | -2.51 | 0.0233 | 0.0560 | -21.48% | -23.56% | -0.0536 |
| T2 | low_vol `|z|>=1.0` all | 4,139 | 17 | 11.81% | 13.67% | -3.10c | -20.78% | -5.09 | 0.0001 | 0.0013 | -18.57% | -20.78% | -0.0548 |
| T3 | high_vol `|z|>=1.5` all | 1,331 | 17 | 9.02% | 11.24% | -3.37c | -27.18% | -1.998 | 0.0630 | 0.1259 | -21.31% | -27.18% | -0.0333 |
| T4 | low_vol `|z|>=1.5` all | 1,861 | 17 | 9.73% | 11.33% | -2.74c | -21.98% | -2.78 | 0.0135 | 0.0406 | -20.87% | -21.98% | -0.0568 |
| T5 | high_vol `|z|>=1.0` points | 713 | 17 | 12.48% | 14.06% | -2.84c | -18.54% | -1.41 | 0.1781 | 0.3053 | -19.34% | -18.54% | -0.0610 |
| T6 | high_vol `|z|>=1.0` rebounds | 821 | 17 | 12.91% | 14.26% | -2.62c | -16.86% | -0.61 | 0.5483 | 0.7526 | -13.79% | -16.86% | -0.0472 |
| T7 | high_vol `|z|>=1.0` assists | 546 | 17 | 9.71% | 12.46% | -3.94c | -28.89% | -3.42 | 0.0035 | 0.0212 | -21.43% | -28.89% | -0.0631 |
| T8 | high_vol `|z|>=1.0` threes | 758 | 17 | 9.89% | 13.43% | -4.78c | -32.59% | -2.83 | 0.0120 | 0.0406 | -31.85% | -32.59% | -0.0468 |

The market overprices these deep tails in both buckets: realized hit rate is below the mean ask in every cell, and the exact taker fee makes EV more negative. Primary high-vol cell T1: mean ask 13.64c, realized hit 11.38%, mean prior `p_model` 11.04%, realized-minus-ask -2.26c pre-fee, -3.51c post-fee; date-cluster t on realized-minus-ask -1.53; ROI date-bootstrap 95% CI [-34.24%, -12.23%]; `p_roi_le0_date_boot` = 0.9985. Frozen evaluator label sanity is OK for all 8 taker cells.

## Results — maker tail buys on shadow_sim (CoS-064 guardrail 3)

Simulator: `research/freebuff_runs/fbq667_work/maker_fill_simulator.py` (reusable FBQ-400 copy; the prompt-named `research/freebuff_runs/maker_fill_simulator.py` is absent on disk) against `research/freebuff_runs/fbq404_work/shadow_sim.parquet`. Strict fill rule: minimum side ask over later pre-tip snapshots <= L. Maker fee exact `ceil(0.0175 * p * (1-p) * 100)/100`. Adverse selection is `y_fill - y_all`.

| Cell | Bucket / tail / limit | n | ET dates | Filled | Fill rate | y all | y given fill | Adverse selection | Fill-conditional EV vs L | Date-boot p(ROI<=0) | BH q (all 12) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| M0_ref | all matched tail sides, L=bid | 2,655 | 9 | 279 | 10.51% | 18.68% | 22.22% | +3.54pp | -14.40% | 0.844 | — |
| M1 | high_vol `|z|>=1.0` L=bid | 479 | 9 | 52 | 10.86% | 11.69% | 19.23% | +7.54pp | -0.20% | 0.564 | 0.7526 |
| M2 | high_vol `|z|>=1.5` L=bid | 193 | 9 | 13 | 6.74% | 8.29% | 7.69% | -0.60pp | -52.38% | 0.912 | 0.9121 |
| M3 | low_vol `|z|>=1.0` L=bid | 913 | 9 | 52 | 5.70% | 13.47% | 13.46% | -0.01pp | -23.66% | 0.790 | 0.9121 |
| M4 | high_vol `|z|>=1.0` L=bid+1c | 479 | 9 | 117 | 24.43% | 11.69% | 14.53% | +2.84pp | -15.72% | 0.842 | 0.9121 |

Every maker cell has non-positive fill-conditional EV after the exact maker fee and adverse-selection simulation. M1 is essentially zero (-0.20% after fee, fill rate 10.86%, date-boot p = 0.564), and M4 (bid+1c) is -15.72% after fee with 24.43% fill rate. Shadow_sim covers 9 NBA dates (2026-12-08..2026-12-21), a subset of the 17-date taker panel.

## Multiplicity and gate evaluation

- 12 pre-registered cells (8 taker, 4 maker), BH q reported across all 12 combined and within each family (taker 8, maker 4).
- No cell clears `n >= 50`, date-cluster `t >= 3.0`, `BH q <= 0.05`, and real-fee positive EV.
- T2, T4, T7 and T8 have BH q <= 0.05, but all are negative-EV (wrong sign for any edge claim).
- High-vol bucket (T1, T3, T5–T8) never reaches date-cluster post-fee t >= 2.5; best is T6 at -0.61. KILL gate triggered.
- Maker cells with n >= 50 all have fill-conditional EV <= 0; second KILL reason recorded.
- Verdict: **KILL, EDGE = false**, edge_pass_cells = [].
- `frozen_evaluator.py` evaluated all 8 taker cells (all label_sanity OK, variants logged to `experiment_log.jsonl` as discard). `blind_recompute.py` on primary T1: **REPRO_OK_NO_EDGE**, all 5 numeric claims MATCH (n, hit_rate, roi_one_contract_post_fee, roi_post_fee, brier_skill_vs_market), split status **CLEAN** (train max 2026-12-02 < test min 2026-12-03), `brier_skill_vs_market = -0.0536 <= 0`. No promotion requested.

## Red-Team Checklist (Maya)

- [x] Split is strictly chronological; no post-tip data or holdout leakage. Box-score features use only games with date < ET `slate_date`; fit data <= 2026-12-02; test 2026-12-03..2026-12-25; Dec 27+ sealed. ET `slate_date` derived from UTC `game_start_utc` (100% match).
- [x] Exact Kalshi fee and RFQ/maker fill assumptions re-checked from raw quotes. Taker fee `ceil(0.07*p*(1-p)*100)/100`; maker fee `ceil(0.0175*p*(1-p)*100)/100`; strict fill `min ask <= L` at bid and bid+1c on `shadow_sim.parquet`; adverse selection priced (+7.54pp on M1 fill vs all, +2.84pp on M4).
- [x] Multiplicity controlled: 12 pre-registered cells, BH q across all 12 and per family; no cell passes EDGE.
- [x] `frozen_evaluator.py` rerun on all 8 taker cells; `blind_recompute.py` rerun on primary T1 (`REPRO_OK_NO_EDGE`, split CLEAN).
- [x] Real-vig asks only: `f3_panel` real Kalshi ask; `translated_main_fair` never used for any ROI/EDGE claim.
- [x] Maker adverse selection simulation run via `maker_fill_simulator.py` against `shadow_sim.parquet` (raw `shadow_quotes.db` offloaded).

## Data limitations

- Box-score history starts 2026-11-18, so prior windows have 5–18 games (median 10), not a full 20; early test dates have shorter histories.
- Injury reason tags are sparse/non-informative; high dispersion is measured from realized DNP=0 minutes and stat zeroes.
- The panel has one pregame snapshot per ticker-side; no intra-day quote path is used for the taker test.
- `shadow_sim.parquet` covers 9 NBA dates for maker tests; maker results are a subset, not full 17-date coverage.
- Deep-tail extreme asks are low (median 12c); exact per-contract fee rounds up to a floor of 1c, which is a large share of low prices.

## Artifacts and repro

- Pre-registration: `research/freebuff_runs/dream_c1_minutes-vol-of-vol_prereg.json`
- Script: `research/freebuff_runs/dream_c1_minutes-vol-of-vol.py` (local lightweight; inputs ~57k panel rows / ~6.6k box rows / ~9.9k shadow rows, <512 MB RAM; no heavy compute, Agent37 not needed)
- Results JSON: `research/freebuff_runs/dream_c1_minutes-vol-of-vol_results.json`
- Report: `research/freebuff_runs/dream_c1_minutes-vol-of-vol_report.md`
- Evaluation JSONs: `research/freebuff_runs/dream_c1_minutes-vol-of-vol_work/frozen_T1.json` .. `frozen_T8.json`, `blind_T1.json`, `claimed_T1.json`, `train_dates.csv`
- Disk hygiene: per-cell and combined `*_preds.csv` dumps were deleted after `frozen_evaluator.py` and `blind_recompute.py`; only compact eval JSONs, report, prereg and script remain.
- Repro: `python3 research/freebuff_runs/dream_c1_minutes-vol-of-vol.py` (read-only on shared inputs; writes only `dream_c1_minutes-vol-of-vol*` files in `research/freebuff_runs/`).
