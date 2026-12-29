# Round 552 report — full-season multi-season walk-forward test of a closing no-vig main-line over-bias shift on NBA/NFL/NHL prop panels

**Date:** 2026-12-27 PT (round 552)
**Work item:** HARD RULE 2026-12-26 PT option (1) / primary Dec 16 standing order — full-season multi-season walk-forward. No fresh settled real-Kalshi per-leg slice exists this round (checked below), so rescoring earlier real-Kalshi cohorts would violate HARD RULE 2026-12-22 (>20% leg overlap / zero newly settled dates). CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1–P6 are BLOCKED/DONE (P1 locked, not picked); the Nov 29 holdout has 0 qualifying held-out OOS; round 450 CBB capture stays sealed. Off-box scoring per CoS-108 on Agent37 (1 shard, cost $0.00042).

**Pre-registration:** [PREREG.md](PREREG.md). **Status:** PARTIAL — 1 of 3 registered looks meets the paper-only calibration-shape criterion (NBA), 2 are null (NFL, NHL); **0 promotions, 0 production changes**.

## Strongest counterargument (lead)

The NBA win is **0.000234 Brier** (0.023 pp, from 0.245054 to 0.244820) and **0.000482 log-loss** — a **tiny** bias correction, and its comparator is the **closing bookmaker no-vig consensus**, not a Kalshi ask and not an executable price. Rounds 546–548 already flagged the 1.0–2.4 pp "over" overpricing; this round only shows that a single training-fitted logit shift on **NBA** closes about 0.1–0.2 pp of the gap with the correct negative sign in both folds and all four markets. It does **not** replicate in NFL (training 2023 gave a **positive** δ = +0.043, wrong sign; test fold 1 was significantly **worse** +0.000364 [+0.000057, +0.000676]; pooled +0.000145 touches zero) and is a null in NHL (pooled −0.000369 [−0.000945, +0.000203], fold 2 alone −0.000986; mixed fold signs). Rows repeat within games (cluster bootstrap used); the 2026-27 NHL fold is 14 dates only. **No real Kalshi ask, no held-out post-T0 leg, no promotion, no tradable edge.** If anything, the negative result for NFL/NHL is the more useful fact: a constant over-bias is not a universal property of these closing panels.

## Queue and data checks

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`.
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture (`live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`).
- **No fresh settled real-Kalshi per-leg slice:**
  - `research/forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`, **0** `26DEC26` rows; `chalk_capture/data/settled.jsonl` ends `26DEC25`.
  - Dec 26 quote-log slice scored: round 549 (1,281 forward-tracker tickers) and round 550 (901 residual quote-log tickers with valid `model_p`); round 551 documents the remaining 742 unscored Dec 26 tickers all have null `model_p` / missing `model_source`.
  - Dec 25 scored by rounds 532/534/539/551; Dec 24 by round 540; Dec 18/21/22/23 residuals by round 544; Dec 19/21/22 forward-tracker by round 510; Dec 23 by round 521.
  - Newest snapshot `snap_20261227T0540Z.parquet` (Dec 26 21:40 PT) contains only `game_date_pt` 2026-12-27/28 rows (unplayed at 03:20 PT Dec 27). Dec 27 games have not started.
  - OPEN Scout leads: #225 lacks an authenticated prequote bookmaker main-spread source; #397 (NBA after OT), #398 (NFL/NHL discrete-boundary masses), #399 (NBA halftime 3PT) have no scoreable fresh settled per-leg panel; #400 NCAAB KenPom experience holdout starts Dec 27 (unsettled); the rounds 541–548 copula-vs-joint-quote leads need a real joint/SGP quote panel not on disk; round 540's `alt_dist-v1` NFL serve was already exposed-scored descriptively on the Dec 26 residual slice in round 550.
- `research/model_continuous/round_552/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md), confirmed by [verify_round552.py](verify_round552.py): **219/219 checks PASS** ([verification.json](verification.json)). Inputs are read-only closing-line panels; no parquet reads outside the light extract.

**Hypothesis.** Rounds 546–548 reported that the closing no-vig main-line "over" probability sits 1.0–2.4 pp above the realized over rate and that both copula and independence models leave it unfixed. This round asks whether that over-bias is stable enough **out of season** to correct: fit one scalar logit shift `p_cal = sigmoid(logit(p_raw) + δ_sport)` on training seasons only and score it out-of-season against the raw `p_raw` on the same rows.

**Data and folds (exposed historical bookmaker-close proxy; no real Kalshi ask):**

| Sport | Rows | Games | Markets | Folds (test: train) | Test rows / games |
|---|---:|---:|---|---|---:|
| NBA (`fs_nba_base.parquet`) | 73,943 | 1,297 | points, rebounds, assists, threes | 2024-25: 2023-24; 2025-26: 2023-24+2024-25 | **49,231 / 874** |
| NFL (`fs_nfl_contracts_features.parquet`, `modal=True`) | 16,396 | 561 | receptions, rec yards, rush yards | 2024: 2023; 2025: 2023+2024 | **11,570 / 388** |
| NHL (`fs_nhl_contracts_features.parquet`, `modal=True`) | 12,866 | 389 | points, SOG | 2024-25: 2023-24; 2025-26: +2024-25; 2026-27: +2025-26 | **9,660 / 284** |

Train/test `gid` sets are disjoint in every fold. Outcome `y = 1(actual > line)`; 0 ties, 0 nulls, 0 out-of-range probabilities in all three panels.

## Results — registered looks (3; all exposed bookmaker-close proxy; positive Δ = shifted worse)

| Look | n / games | Brier raw → shifted | ΔBrier (95% game-cluster CI) | raw p | Holm p |
|---|---:|---:|---|---:|---:|
| `nba_closing_overbias_shift_dBrier` | 49,231 / 874 | 0.245054 → 0.244820 | **−0.000234** [−0.000396, −0.000060] | 0.00703 | **0.0211** |
| `nfl_closing_overbias_shift_dBrier` | 11,570 / 388 | 0.246827 → 0.246972 | +0.000145 [−0.000003, +0.000297] | 0.0620 | 0.124 |
| `nhl_closing_overbias_shift_dBrier` | 9,660 / 284 | 0.239709 → 0.239340 | −0.000369 [−0.000945, +0.000203] | 0.205 | 0.205 |

- **NBA (meets the pre-registered shape criterion):** both folds negative in Brier (−0.000211 [−0.000449, +0.000038]; −0.000258 [−0.000498, −0.000021]); pooled Δlog-loss −0.000482 [−0.000817, −0.000131], raw p 0.00633; fitted δ −0.0797 (fold 1) and −0.0708 (fold 2); game-equal sensitivity −0.000241 [−0.000413, −0.000061]; mean raw p 0.49296 vs realized over 0.47724 (−1.57 pp). All four NBA markets have negative δ in both folds and negative ΔBrier, but only threes is individually CI-below-zero (−0.000509 [−0.000812, −0.000213]; realized 0.4580 vs mean p 0.4815); assists −0.000184, points −0.000166, rebounds −0.000102, all CIs crossing 0. Fold 1 ΔBrier CI crosses 0 individually; the pooled CI excludes 0.
- **NFL (null; sign not negative):** training 2023 over-bias ran the opposite way (δ = +0.0430), so fold 1 was significantly worse (+0.000364 [+0.000057, +0.000676]) and fold 2 only −0.000060 [−0.000108, −0.000011] (δ = −0.0064); pooled +0.000145, CI touching 0, Holm 0.124. Realized 0.47986 vs mean p 0.49586.
- **NHL (null):** δ stable negative across all 3 folds (−0.110, −0.083, −0.103; realized 0.45290 vs mean p 0.47411), fold ΔBrier +0.000006 / −0.000986 / −0.000182 — mixed signs, pooled CI crosses 0 (Holm 0.205).
- **Descriptive (not registered):** full Platt calibration (`sigmoid(a + b·logit(p_raw))`, per sport×fold) gives NBA Brier 0.244795 (a −0.078, b 1.1395; fold 2 a −0.0685, b 1.1263), slightly better than the one-parameter shift; NFL 0.246911; NHL 0.239398. No fit failed; max |gradient| 3.6e-11; 0 clipped logits.

## Verification

[verify_round552.py](verify_round552.py) independently rechecks panel counts/games/markets, unique `(gid, pid, market)` keys, fold counts and train/test game-disjointness, re-fits every δ (bisection) and Platt pair (Newton IRLS), recomputes all 70,461 row-level probabilities/Brier/log-loss values, the pooled effects, game-cluster bootstrap CIs and p-values (seed 20261222, 2,000 draws), Holm, per-fold/per-market summaries, the 3 look-ledger rows and the count markers: **219/219 checks PASS** ([verification.json](verification.json)).

**Process note:** a first Agent37 run (`agent37_run/`) used an extract CSV without the `pid` column; `merge_round552.py` stopped at a uniqueness assertion **before** any outcome metric was computed. The extract was regenerated with `pid` and the worker rerun (`agent37_run2/`); rows and scores are identical (same panels, same folds), extra cost $0.00042 (total $0.00085).

## Promotion and counts

- **0 promotions, no production change, no model edit.** The sample `closing_novig_overbias_shift_fs_wf_2023_2027` is now closed at 3 of 3 looks; do not rescore it.
- Exposed bookmaker-close-proxy rows scored: **70,461** (NBA 49,231, NFL 11,570, NHL 9,660).
- **Real-Kalshi comparisons: 0. Prospective legs: 0. Held-out OOS: 0. Clock snapshots: 0.**
- Paper only. No bets, orders, RFQs, spending, Firecrawl use, live-database writes, or daemon touches.

## What to do next

1. Treat the NBA scalar over-bias shift as a **paper calibration fact only** — do not wire it into the live model, blends, floors or paper parlay joint without a real-Kalshi test.
2. Test the frozen NBA δ (−0.075 logit shift; or re-fit on the 2023-24..2025-26 panel) against **real Kalshi served `model_p` and asks** on the first newly settled Dec 27+ PT slice (one canonical YES side per contract, pre-registered before settlement), and against the Dec 26+ forward-tracker panel when `results.jsonl` updates. The comparator must be the Kalshi ask, not the bookmaker close.
3. Do **not** apply a pooled per-sport shift on small training windows: NFL's 2023 season trained the opposite sign and made fold 1 worse.
4. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED. The rounds 541–548 copula leads still need a real joint/SGP quote panel not on disk.

**Confidence:** high in the counts, fit arithmetic and 219/219 verification; moderate in the NBA calibration-shape claim (tiny 0.000234 Brier gain on bookmaker-close proxy, fold 1 CI crosses 0); low in any general or tradable-edge claim (0 real Kalshi asks, 0 held-out OOS, 1 sport out of 3).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season multi-season walk-forward looks of a training-only scalar logit shift correcting closing no-vig main-line over-bias on 70,461 exposed historical bookmaker-close-proxy test rows — NBA 49,231 rows / 874 games ΔBrier −0.000234 [−0.000396, −0.000060] (Holm p 0.0211; 0.245054 → 0.244820; Δlog-loss −0.000482 [−0.000817, −0.000131]; both folds negative; δ −0.0797 / −0.0708; realized over 0.47724 vs mean raw p 0.49296; all 4 markets negative, threes −0.000509 CI below 0), NFL 11,570 / 388 ΔBrier +0.000145 [−0.000003, +0.000297] (Holm p 0.124; fold 1 worse +0.000364 after training δ +0.0430; realized 0.47986 vs 0.49586), NHL 9,660 / 284 ΔBrier −0.000369 [−0.000945, +0.000203] (Holm p 0.205; mixed fold signs; realized 0.45290 vs 0.47411), only NBA meets the pre-registered paper-only shape criterion, 0 clipped logits, 0 fit failures, 219/219 verification checks PASS, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: the NBA gain is 0.023 pp Brier over the sharpest public closing consensus, not over a Kalshi ask or any executable price, and the shift fails in NFL and is null in NHL, so this is a small calibration fact, not an edge); confidence: high in counts, fit arithmetic and verification, moderate in the NBA calibration-shape claim, low in any general or tradable-edge claim.
