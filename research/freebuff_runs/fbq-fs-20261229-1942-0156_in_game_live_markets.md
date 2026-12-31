# FBQ-FS-20261229-1942-0156 — Fleet backlog refill: in-game live markets (ALL)

**Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=False, DEPLOYABLE_FIX=False; research only; data cutoff 2026-12-26 ET; no bets/orders; no protected DB opened; no live model edited; no git commit/push).

## 0. Strongest counterargument and confidence
**Strongest counterargument:** the only positive pooled-ROI cells are too weak or too small to survive the gate — `C2a_late_favorite` +0.56% post-fee (n=15,526, 111 games, 15 dates; game-cluster 95% CI [-1.82%, +2.75%], p=0.316, BH q=1.0) and `C5a_hot_pace_total_NO` +10.03% (n=133, 27 games, **5 ET dates**, game-cluster CI [-19.63%, +44.53%], BH q=1.0, below the 15-date coverage gate). Meanwhile the primary hypothesis is *significantly negative*: buying the inverse side of accelerating moves on near-miss rungs loses -5.83% post-fee with a cluster CI entirely below zero. The live real-ask book already embeds in-game information; exact Kalshi taker fees (1–3c per $1 stake) consume the small pre-fee edges. **Confidence: high (0.90)** that no positive-EV taker variant exists in this 15-date real-ask panel; **medium (0.60)** for generalization beyond the NBA game-line panel because non-NBA live real asks are unavailable.

## 1. Prior results in MASTER_FINDINGS.md (checked before testing)
- `FBQ-FS-20261229-1455-0084` (family `in_game_live_markets`, 32 untested audit rows, no prior best variant): primary `V07_nearmiss_adjacent_NO` NO EDGE, -3.71% post-fee (n=23,933), 0/60 formal cells survive BH.
- `FBQ-FS-20261229-1803-0132` (same family): primary `V01_mom_fade_drop08` NO EDGE, -12.58% post-fee (n=25,172), 0/56 formal cells survive BH.
- Both prior studies used the same 15-date NBA real-ask forward panel; capture-state files (`research/live_game/capture/2026-12-*.jsonl` for ≤ 2026-12-26) have since been rotated off the box, so this study uses **causal quote lags, cross-market quote divergence, and wallclock-stamped ESPN play-by-play** as new prior-only information.

## 2. Data, exact files, and fixed split
Real-ask in-game panel (all real Kalshi asks, no synthetic/zero-vig prices):
- `research/live_game/forward/ladder_2026-12-15/` — gzip rows (candle_grid_rows)
- `research/live_game/forward/dec16_2026-12-16/` — gzip rows (dec16_rows_spread_total, dec16_rows_ml)
- `research/live_game/forward/dec17_22_2026-12-22/` — gzip rows (dec17_22_rows_spread_total, dec17_22_rows_ml)
- `research/live_game/forward/dec23_2026-12-23/` — gzip rows (dec23_rows_spread_total, dec23_rows_ml)
- `research/live_game/forward/dec25_2026-12-25/` — gzip rows (dec25_rows_spread_total, dec25_rows_ml)
- `research/live_game/forward/dec26_2026-12-26/` — gzip rows (dec26_rows_spread_total, dec26_rows_ml)
- `research/live_game/forward/*/manifest.json` and the per-date metrics JSON files for `start_utc` → `America/New_York` ET slate dates and finals; `research/live_game/forward/2026-12-08/` — gzip rows (v1_forward_rows; train-only early Dec 01–07).
- `research/live_game/forward/*/espn_summary/*.json.gz`: 44 wallclock-stamped ESPN PBP files (18,053 plays) used only with `play.wallclock <= quote.ts - 2s` (prior state `<= ts - 242s`).
- `research/model_continuous/quote_time_log/log/snap_*.parquet` (653 files) and `research/forward_tracker/results.jsonl`: F3 coverage audit only; all quote_time_log rows are `pregame=True`, so they cannot supply in-game prices.

Base filters: `ask ∈ [0.05,0.95]`, paired YES/NO quotes, `ticker_spread = yes_ask + no_ask - 1 ∈ [0,0.06]`, `ts_epoch >= play_wallclock_epoch`, `main_line_rank` computed per `(event_id, market, ts)` by `|mid-0.5|`, ET slate date ≤ 2026-12-26. Result: **248,942 base rows / 111 games / 15 ET dates (2026-12-11..26)** from 407,542 raw rows (10,548 future-state rows excluded).

Expanding walk-forward folds (zero game overlap, strictly chronological, no fitting on Nov 28–29 or Dec 27+):
| Fold | Test ET dates | Train ET dates | Base rows | Games | Dates |
|---|---|---|---:|---:|---:|
| OOS_A | 2026-12-11..15 | v1 Dec 01–07 (no paired-lag train rows → default theta) | 61,096 | 28 | 5 |
| OOS_B | 2026-12-16..22 | ≤ 2026-12-15 | 124,453 | 55 | 7 |
| OOS_C | 2026-12-23..26 | ≤ 2026-12-22 | 63,393 | 28 | 3 |

Exact fee: `fee = ceil(0.07 * contracts * ask * (1 - ask) * 100 - 1e-12)/100` dollars per contract, flat $1 stake (`contracts = 1/ask`, capital `$1 + fee`). One-sided p = cluster-bootstrap `P(ROI_post_fee <= 0)` (small p = evidence of positive edge), B=1000, game- and ET-date-clustered; BH and Holm over **all 52 formal cells** (13 variants × 4 splits).

## 3. Preregistered primary test and new candidate variables
Preregistration: `research/freebuff_runs/fbq_fs_20261229_1942_0156_work/preregistration.json`.

**Primary `P1_accel_fade_nearmiss_inverse`**: on near-miss rungs `main_line_rank ∈ [2,5]` (`SPREAD`/`TOTAL`), compute causal side-mid acceleration `Δ1 - Δ2` where `Δ1 = side_mid_t - side_mid_prev` and `Δ2 = side_mid_prev - side_mid_prev2` from strictly earlier same-ticker quotes (lag gaps 60–900s). Fit `theta ∈ {0.06,0.08,0.10,0.12}` on strictly earlier ET dates maximizing train post-fee ROI with n_train ≥ 200 (default 0.10); buy the **inverse side** of the accelerating move at real ask. Fitted theta = 0.10 in all three folds (no training theta produced positive ROI).

Six new candidate variables (all in BH/Holm):
1. **C1 `xmarket_spread_ml_divergence_15m`**: 15-min change in home SPREAD main-line mid minus 15-min change in home ML mid at same `(event_id, ts)` → `C1_xmarket_spread_follow`.
2. **C2 `clock_decay_sec_rem`**: live `sec_rem` × `side_mid` → `C2a_late_favorite`, `C2b_late_heavy_fav_inverse`.
3. **C3 `acceleration_follow_all`**: same acceleration feature, follow direction on all rungs.
4. **C4 `quoted_spread_width`**: `ticker_spread` bucket → `C4a_wide_spread_nearmiss_NO` (≥0.04), `C4b_tight_spread_nearmiss_NO` (≤0.02).
5. **C5 `pbp_causal_recent_total_pace`**: ESPN PBP points scored in `(ts-240s, ts]` → `C5a_hot_pace_total_NO` (theta ∈ {12,16,20}, fit=16 on OOS_B/C).
6. **C6 `main_line_rank_transition`**: `rank_chg = main_line_rank_t - rank_prev` → `C6_rank_drift_away_NO` (rank_chg ≥ +1, buy NO).

Plus baselines `B1_all_yes`, `B2_model_edge_ge05`, `B3_nearmiss_adjacent_NO`, `B4_nearmiss_adjacent_YES`.

## 4. Formal walk-forward results (pooled OOS; exact taker fees, flat $1)
| Variant | n | Games | Dates | Hit | Mean ask | ROI pre-fee | ROI post-fee | Game-cluster 95% CI | Date-cluster 95% CI | p_game | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| **P1_accel_fade_nearmiss_inverse** | **18,344** | **111** | **15** | **0.4930** | **0.5000** | **-2.08%** | **-5.83%** | **[-7.66%, -4.00%]** | **[-7.23%, -4.08%]** | **1.000** | **1.0** | **1.0** |
| C1_xmarket_spread_follow | 422 | 49 | 10 | 0.5000 | 0.5058 | -1.69% | -5.47% | [-6.46%, -4.61%] | [-6.16%, -4.67%] | 1.000 | 1.0 | 1.0 |
| C2a_late_favorite | 15,526 | 111 | 15 | 0.8682 | 0.8503 | +2.07% | +0.56% | [-1.82%, +2.75%] | [-1.36%, +2.44%] | 0.316 | 1.0 | 1.0 |
| C2b_late_heavy_fav_inverse | 11,728 | 111 | 15 | 0.0582 | 0.0890 | -34.48% | -38.77% | [-54.83%, -20.86%] | [-58.51%, -21.28%] | 1.000 | 1.0 | 1.0 |
| C3_accel_follow_all | 55,530 | 111 | 15 | 0.5174 | 0.5256 | -4.77% | -8.27% | [-11.45%, -5.21%] | [-11.57%, -5.21%] | 1.000 | 1.0 | 1.0 |
| C4a_wide_spread_nearmiss_NO | 798 | 109 | 15 | 0.5125 | 0.5437 | -7.28% | -10.56% | [-23.64%, +1.96%] | [-23.58%, +2.73%] | 0.955 | 1.0 | 1.0 |
| C4b_tight_spread_nearmiss_NO | 19,773 | 111 | 15 | 0.5150 | 0.5093 | +0.65% | -3.15% | [-11.36%, +5.75%] | [-10.02%, +3.72%] | 0.735 | 1.0 | 1.0 |
| C5a_hot_pace_total_NO | 133 | 27 | 5 | 0.5865 | 0.5089 | +14.36% | +10.03% | [-19.63%, +44.53%] | [-35.09%, +31.09%] | 0.277 | 1.0 | 1.0 |
| C6_rank_drift_away_NO | 7,456 | 111 | 15 | 0.5105 | 0.5058 | +0.25% | -3.55% | [-12.62%, +4.63%] | [-12.17%, +3.82%] | 0.773 | 1.0 | 1.0 |
| B1_all_yes_baseline | 126,313 | 111 | 15 | 0.3820 | 0.4005 | -11.72% | -15.68% | [-24.81%, -7.20%] | [-25.53%, -6.97%] | 0.998 | 1.0 | 1.0 |
| B2_model_edge_ge05_baseline | 84,985 | 111 | 15 | 0.4095 | 0.3946 | -1.64% | -6.09% | [-14.86%, +3.64%] | [-19.99%, +4.77%] | 0.895 | 1.0 | 1.0 |
| B3_nearmiss_adjacent_NO | 23,928 | 111 | 15 | 0.5158 | 0.5132 | +0.04% | -3.71% | [-11.81%, +4.16%] | [-11.42%, +4.22%] | 0.799 | 1.0 | 1.0 |
| B4_nearmiss_adjacent_YES | 23,963 | 111 | 15 | 0.4829 | 0.4984 | -3.77% | -7.46% | [-15.53%, +1.13%] | [-14.94%, +1.00%] | 0.956 | 1.0 | 1.0 |

Primary `P1_accel_fade_nearmiss_inverse` by fold:
| Split | n | Games | Dates | Hit | Mean ask | ROI post-fee | Game-cluster 95% CI | Date-cluster 95% CI | p_game |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| OOS_A | 4,681 | 28 | 5 | 0.5052 | 0.5021 | -4.56% | [-7.68%, -1.28%] | [-6.32%, -1.90%] | 0.997 |
| OOS_B | 8,929 | 55 | 7 | 0.4942 | 0.4984 | -5.20% | [-8.41%, -1.83%] | [-7.76%, -3.07%] | 1.000 |
| OOS_C | 4,734 | 28 | 3 | 0.4787 | 0.5009 | -8.30% | [-11.76%, -4.60%] | [-8.88%, -7.85%] | 1.000 |
| OOS_POOLED | 18,344 | 111 | 15 | 0.4930 | 0.5000 | -5.83% | [-7.66%, -4.00%] | [-7.23%, -4.08%] | 1.000 |

**Multiplicity:** 52 formal cells; game-cluster: 0 survive BH/Holm (min q = 1.0). Date-cluster: one cell reaches BH/Holm q = 0.04995 — C2a_late_favorite on OOS_A (n=4,970, 5 dates Dec 11–15, ROI post-fee +3.32%, date-cluster CI [+1.56%, +7.74%], p_date = 0.001) — but it fails the ≥15-ET-date gate and its game-cluster CI crosses zero ([-0.63%, +7.08%], p_game = 0.0519), so **0/52 cells pass the full promotion bar**. Promotion bar (ROI>0 AND both cluster CI lower>0 AND p≤0.05 AND BH≤0.05 AND Holm≤0.05 AND ≥15 dates AND Brier skill>0): **0/52**.

## 5. Calibration (base-filtered OOS rows, both sides)
| Split | Rows | Hit | Mean ask | Mean model | Brier model | Brier ask | Skill vs ask | LogLoss model | LogLoss ask | ECE(10) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OOS_A | 61,096 | 0.4833 | 0.4906 | 0.4877 | 0.1927 | 0.1466 | -31.5% | 0.5733 | 0.4533 | 0.0533 |
| OOS_B | 124,453 | 0.4844 | 0.4914 | 0.4884 | 0.1915 | 0.1542 | -24.2% | 0.5669 | 0.4717 | 0.0448 |
| OOS_C | 63,393 | 0.4874 | 0.4929 | 0.4898 | 0.2072 | 0.1680 | -23.3% | 0.6120 | 0.5098 | 0.0727 |
| OOS_POOLED | 248,942 | 0.4849 | 0.4916 | 0.4886 | 0.1958 | 0.1558 | -25.6% | 0.5799 | 0.4769 | 0.0540 |

Fold-fit Platt calibration on the frozen `clock_emp_v1` model gives slopes 1.0 (OOS_A, no train rows), 0.135 (OOS_B), 0.140 (OOS_C) — severe overconfidence; no calibrated-model variant beats the real ask. No DEPLOYABLE FIX calibration claim is made.

## 6. Leakage checks and F3 coverage (CoS-064 G2)
- `leakage.all_pass = True`: paired `y` complement mismatches 0; model complement max err 0.0; ET slate-date mismatches 0 across 22 ET dates (UTC → America/New_York, never UTC `[:10]`); 10,548 rows with `play_wallclock > ts` excluded; causal lag min gap 300.0s, 0 nonpositive, 0 prev-after-current; folds chronological with 0 shared games; `translated_main_fair` absent; 0 negative ticker spreads; PBP strictly capped at `now <= ts-2s`, `prev <= ts-242s`, max age 300s.
- F3 coverage audit: `quote_time_log` ≤ 2026-12-26 = 3,087,642 rows / 68,254 legs / 1,094 game_keys / **24 ET dates** (2026-12-03..26); `results.jsonl` = 38,257 rows / 24 ET dates ≤ 2026-12-26. **`full_f3_coverage_gate = True`** (≥15 dates, ≥23k legs). All quote_time_log rows are `pregame=True`; they serve coverage verification only and no pregame price is used as an in-game proxy.

## 7. Near-miss lines and inverse side
- Near-miss rungs (rank 2–5) YES-side losing share 25.88% of 47,891 rows (ex-post diagnostic); conditional inverse hit rate 100% by construction and excluded from formal tests as tautological settlement.
- Tradeable near-miss + inverse variants: primary `P1` (inverse of accelerating near-miss move) -5.83%; `B3_nearmiss_adjacent_NO` -3.71%; `B4_nearmiss_adjacent_YES` -7.46%; `C4a_wide_spread_nearmiss_NO` -10.56%; `C4b_tight_spread_nearmiss_NO` -3.15%; `C6_rank_drift_away_NO` -3.55%; `C5a_hot_pace_total_NO` +10.03% but n=133 / 5 dates / wide CI. No tradeable near-miss or inverse-side edge after exact taker fees.

## 8. Cross-sport coverage (focus sport ALL) and data gap
Capture-state files for ≤ 2026-12-26 were rotated off the box; derived real-ask in-game ladder files exist **only for NBA game SPREAD/TOTAL/ML**. `quote_time_log` (NCAAB, NHL, NFL, NBA) is strictly pregame. Therefore NCAAB/NHL/NFL/NCAAMB/MLB in-game real-ask tests **fail closed** as a data gap; no non-NBA ROI claim is made despite focus sport ALL. ESPN PBP coverage for the new C5 variable is 85,332 base rows / 44 games / **5 ET dates**, below the 15-date gate, so C5 is a low-power candidate only.

## 9. Maker adverse-selection check (CoS-064 G3)
Reusable simulator `research/freebuff_runs/fbq732_work/maker_fill_simulator.py` run on `research/freebuff_runs/fbq_fs_20261228_0809_0007_v4_work/bundle/shadow_sim.parquet` (identical copy of the offloaded original shadow panel; original not present locally; n=9,989; NBA 5,536 / NCAAB 3,889 / NHL 564). Overlap with the 6,970 target-panel tickers = **0** (`maker_claim_allowed = False`); shadow cache contains only NBA player-prop series (`KXNBAREB`, `KXNBAPTS`, `KXNBA3PT`, `KXNBAAST`) and no NBA game SPREAD/TOTAL/ML rows. **No maker ROI/EDGE claim is made**; all results are taker-fee only. NBA-prop fill diagnostic (not target panel): fill rate 12.23%, adverse `y_fill - y_all` +3.58pp, `roi_fill_ceil` -3.61%.

## 10. Guardrail compliance and limitations
- Research only; no orders, bets, trading APIs, protected DB (`master.db`, `pm.db`, `snapshots.db`, WAL/SHM), recorder, port 8787, live models, or git commit/push; all new files written inside `research/freebuff_runs/`; no secrets read/printed.
- No synthetic/zero-vig ask (`translated_main_fair` absent; `fs_parlay_legs.parquet` unused); exact Kalshi taker fee; 0.06 spread cap; DNP/void excluded via `y ∈ {0,1}`.
- Heavy compute offloaded to Agent37 (`8 GB performance` sandbox, ~$0.0033); local box only compact JSON/CSV summaries and the ≤256 MB coverage audit.
- Limitations: 15 ET dates / 111 games / NBA-only real asks; short window; primary training window empty for OOS_A (default theta used); frozen model p miscalibrated; no maker-fill evaluation possible on target panel. Fee sensitivity (blind recompute from the OOS predictions table): under the stricter per-contract ceil variant (fee = contracts × ceil(0.07·p·(1−p)·100)/100, ROI per $1 stake) P1 = −6.47% and C2a = +0.41% — verdict unchanged.
- **Two next branches:** (1) obtain or reconstruct non-NBA in-game real-ask quote histories (NCAAB/NHL/NFL) to test C1/C2/C4 cross-sport, since NBA live taker fees are unbeatable here; (2) switch from taker to **fill-conditional maker limit orders at 0–1c** on near-miss rungs once a target-panel shadow quote cache exists, pricing the empirical ~2–4pp adverse selection explicitly instead of using taker asks.

## 11. Artifacts
- Report: `research/freebuff_runs/fbq-fs-20261229-1942-0156_in_game_live_markets.md`
- Metrics JSON: `research/freebuff_runs/fbq-fs-20261229-1942-0156_in_game_live_markets.json`
- Script: `research/freebuff_runs/fbq-fs-20261229-1942-0156_in_game_live_markets.py`
- OOS predictions: raw prediction dump deleted after evaluation per disk-hygiene rule (verdict NO EDGE / not DEPLOYABLE FIX); per-cell counts and metrics remain in the metrics JSON, the work-dir eval outputs, and the multiple-testing ledger.
- Work dir: `research/freebuff_runs/fbq_fs_20261229_1942_0156_work/` (preregistration, ledger CSV, variant summary, calibration, leakage, coverage, maker check, Agent37 logs)

## 12. Verified summary for findings owner
1. family=in_game_live_markets, focus=ALL (real-ask panel NBA-only, 248,942 base rows / 111 games / 15 ET dates ≤ 2026-12-26).
2. Primary `P1_accel_fade_nearmiss_inverse`: n=18,344, hit 0.4930 vs ask 0.5000, ROI post-fee -5.83% (game CI [-7.66%,-4.00%], date CI [-7.23%,-4.08%]).
3. 13 formal variants / 52 ledger cells; 0 pass the full promotion bar (one date-cluster cell, C2a_late_favorite x OOS_A (5 dates), reaches BH/Holm q = 0.04995 with +3.32% post-fee ROI but fails the >=15-date gate and has a game-cluster CI crossing zero); best pooled ROI among ≥15-ET-date cells +0.56% (`C2a_late_favorite`, CI crosses 0); C5a_hot_pace_total_NO has the highest raw pooled ROI (+10.03%) but n=133 / 5 ET dates and fails the ≥15-date gate.
4. Leakage all_pass=True, F3 coverage PASS (24 ET dates, 68,254 legs), calibration Brier skill -25.6% vs real ask, maker claim disallowed (0 shadow overlap).
5. **Verdict: NO EDGE / NOT DEPLOYABLE** (EDGE=False, DEPLOYABLE_FIX=False; confidence 0.90 on tested panel).
