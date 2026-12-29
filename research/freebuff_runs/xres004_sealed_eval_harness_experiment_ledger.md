# XRES-004 — Sealed evaluation harness + append-only experiment ledger

**Verdict: DEPLOYABLE FIX** (harness engineering only; **no betting EDGE claim**).
Generated 2026-12-17 PT. All work is read-only on data/databases. No live process, recorder, queue, contract, or existing study file was touched.

## 1. What was built

The canonical frozen core `frozen_evaluator.py` (version `frozen_evaluator/1.0.0`, sha256 `395483be4b68fdc696cbe1c264f53c7fd0418ace18e7472528853bf53905ef22`) already owns the exact Kalshi fee schedule, chronological split checks, canonical metrics, clustered bootstrap, and append-only writer. It was **not edited**.

Added under `research/freebuff_runs/`:

| File | Role |
|---|---|
| `eval_harness.py` | Frozen entrypoint (`eval_harness/1.0.0`, split spec `split_spec/1.0`). Takes a predictions file + declarative split spec and returns one metrics JSON with harness version, predictions sha256, split check, OOS Brier/log loss, 10-bin calibration, fee-adjusted ROI at price/ask, clustered bootstrap 95% CI, and n. Supports modes `all`, `split_column`, `walk_forward`, `date_range`. Raises `LookaheadError` on train time >= test time or shared game/group id. |
| `experiment_ledger.py` | Append-only ledger helper. Reads/counts variants per study and family (including discards and crashes) for BH/Holm. Appends only through `frozen_evaluator.append_log` (`O_APPEND` + flock + fsync); never rewrites lines. Adds required row fields: `study_id`, `variant_id`, `parent_variant`, `git_commit`, `harness_version`, `preds_sha256`, `oos_metric`, `n`, `status keep/discard/crash`, `description`, `ts_pt`. |
| `xres004_sealed_eval_harness_experiment_ledger.json` | Machine-readable inventory, backtest results, mismatches, ledger counts, and proposal. |

Example commands:

```
python3 eval_harness.py eval --preds FILE --split-spec '{"mode":"all"}' --study-id ID --variant-id V --no-log
python3 experiment_ledger.py count --family FBQ
python3 experiment_ledger.py append --study-id ID --variant-id V --status discard --preds FILE --split-spec '{"mode":"all"}'
```

A synthetic leak smoke test with a shared group id in train and test raised `LookaheadError: group leakage`. No metrics were produced for the leaky split. The backtest runs used `--no-log` so the shared ledger was not polluted.

## 2. Inventory of completed study conventions

Full machine-readable rows are in the JSON `inventory_conventions` array.

| Study | Split definition | Fees / fill-fair haircut | Metrics / multiplicity |
|---|---|---|---|
| FBQ-001 | Season walk-forward 2023-24 -> 2024-25, +2024-25 -> 2025-26; inner chronological validation; no 2026 in fit | Net = hit - ask - 0.07*ask*(1-ask); consensus derived ask proxy; no fill/fair haircut | Delta Brier/log-loss vs close, hit edge pp, fee ROI, game/date bootstrap B=500, BH/Holm |
| FBQ-002 | Sport season walk-forward 2023-24 -> 2024-25, +2024-25 -> 2025-26; NCAAB Nov 1-27 -> Dec 1-16; frozen q70/q80/q90 cutoffs | Fee ROI at p_market; NBA/NHL translated proxies; NCAAB real ask; no fill/fair haircut | Kept-vs-dropped gap pp, Brier/AUC, fee ROI, game/date bootstrap B=1000, BH/Holm on 18 tests |
| FBQ-003 | Season walk-forward 2024-25, 2025-26, 2026-27; prior-only features; OOF Platt on training seasons | Empirical RFQ concentration markup on 133 fills/13 dates (median fill/fair 0.672, 1.49x); synthetic p-range prices | Joint hit lift, Brier/log-loss, OOS EV, game/date bootstrap B=1000/800/500, BH/Holm |
| FBQ-004 | Train 2024 -> test 2025; train 2024-25 -> test 2026; train 2024-26 -> test 2027 Kalshi Nov 1-Dec 16 and Dec 1-16 FWD | r = y - a - 0.07*a*(1-a); 2027 real ask; historical book proxies; no fill/fair haircut | Brier/log-loss vs anchor, fee ROI, game/date bootstrap, BH/Holm over 120 ROI and 114 Brier tests |
| FBQ-005 | Earlier fills train; Dec 9-16 OOS (51 fills); Nov 28-29 holdout (29 fills) | Predicts log(fill/fair) RFQ haircut; exact fee formula without cent rounding in EV; markup buckets | OOS R2, MAE(log fill/fair), bootstrap B=2000, BH/Holm over 15 feature + 8 rule tests |
| FBQ-006 | Season walk-forward 2023 -> 2024, 2023-24 -> 2025; prior-only features | net = y - a - 0.07*a*(1-a) cents per $1; best-price/consensus book proxies; no fill/fair haircut | Model-vs-market Brier/log-loss/ECE, edge pp, fee ROI, game/date bootstrap B=1000, BH |
| FBQ-007 | No season walk-forward; 21 tickets, 183 tracker rows, latest per ticket; no training | Realized sale proceeds vs held payouts; paired hold-minus-sell fee term; no leg quote history | Descriptive Brier/log-loss, ticket-cluster bootstrap; no executable edge claim |
| FBQ-008 | Season walk-forward 2024-25 and 2025-26; 184 model x bucket x fold Brier contrasts | Fee benchmark with a=p_market proxy; no historical alt ask; no fill/fair haircut | Calibration gap pp, Brier delta, fee ROI pp, game/date bootstrap B=300, BH/Holm |
| FBQ-009 | Walk-forward pair phi fit on dates strictly before each of 34 test dates; synthetic tickets | RFQ markup model cost plus base/+20%/+50% stress; tickets = prod(ask)*markup | Ticket ROI/hit, slate-date bootstrap, leg calibration, BH q/Holm p |
| FBQ-010 | Archive -> recent calibration; LODO CV; recent Dec 1-11 choice dates | Dabble multiplier schedule and 0.7/observed-scale anchors; leg fee ROI; no fill/fair haircut | Brier/gap, net EV per $1, Poisson-binomial tiers, date/game bootstrap B=2000, BH/Holm |
| full_season_nba_edge | Season walk-forward 2024-25, 2025-26 plus Dec 1-16 2026 forward; prior-only features | Fee ceil(7*p*(1-p))/100 per contract; translated historical proxies; Dec real ask; no fill/fair haircut | Hit edge pp, fee ROI, Brier/log-loss, game bootstrap, BH q_edge over 363 tests |
| full_season_ncaab_edge | Test 2024 fit 2023; test 2025 fit 2024; test 2026 fit 2024-25; test 2027 fit 2024-26 | cost = price + 0.07*price*(1-price); historical book closes, 2027 real ask; no fill/fair haircut | Brier/log-loss, calibration, closing-line gap, game bootstrap B=1000/500/300/200, BH over 392 ROI tests |
| full_season_nfl_edge | Strict season walk-forward 2023-2025; 2026 forward stat check; prior-only features | Fee ceil(7*p*(1-p))/100; edge = hit - vig-free implied; game bootstrap B=300; no fill/fair haircut | Brier/log-loss/ECE, edge pp, filter fee ROI, BH over 161 filter tests |
| reliability_alt_study | Train 2023-24/2024-25, test 2025-26 OOS; real Dec 1-16 2026 Kalshi ticket legs | Historical 90c ask benchmark; real ticket actual ask (hit - ask); no fill/fair haircut | Hit vs ask tier/cushion pp, game-cluster CI; real slices n=115 and n=44; no fee-ROI edge claim |
| ncaab_calibration_study | Nov 1-27 train -> Dec 1-16 test OOS; walk-forward within Dec refit on earlier dates | r = (y - a - 0.07*a*(1-a))*100 cents per $1; real Kalshi ask; no fill/fair haircut | Brier/log-loss, calibration gap pp, fee ROI cents/$1, game bootstrap B=2000, BH/Holm |

### Main inconsistencies found

1. **Splits:** most studies use season walk-forward, but windows and fold counts differ; FBQ-007 is a descriptive tracker, FBQ-010 uses a recent choice-date window, and the reliability study uses a real Dec ticket slice.
2. **Fees:** some use unrounded `y - a - 0.07*a*(1-a)`, some use cent-rounded `ceil(7*p*(1-p))/100`, some report cents per $1 instead of fractional ROI, and many historical prices are translated/book proxies, not real Kalshi asks.
3. **Fill/fair haircut:** only FBQ-003, FBQ-005, and FBQ-009 model RFQ fill/fair or concentration markup; FBQ-007 uses cashout proceeds; the rest apply fee only.
4. **Metrics and multiplicity:** bootstrap draws range from 200 to 2000 and cluster by game, date, ticket, slate date, or row; BH/Holm families range from 12 to 392 tests; headline metric varies between hit edge pp, Brier/log-loss, ROI, and EV.

## 3. Harness backtest on saved prediction artifacts

Five completed studies had per-row prediction files. The saved files contain OOS/test rows only, so `split_check` is `CLEAN_ROW_FILE_ONLY`: dates fall in the reported OOS window, but the original train/test boundary cannot be re-verified without training rows. The harness does verify such boundaries when a split column or walk-forward spec is supplied.

| Study | Preds sha256 (prefix) | n | Harness Brier | Harness log-loss | Harness post-fee ROI | Harness clustered 95% CI | Match |
|---|---|---:|---:|---:|---:|---|---|
| FBQ-125 | `2dae366cd606` | 16,972 | 0.235351 | 0.659817 | -8.204% | [-9.609%, -6.839%] | Matches reported C2 variant exactly |
| FBQ-126 | `25d9c0fb208e` | — | — | — | — | — | CRASH: outcomes are counts 0-7, not binary 0/1 |
| FBQ-127 | `1f1689dac2a1` | 2,806 | 0.238161 | 0.668994 | -5.382% | [-9.792%, -0.973%] | Exact match |
| SLQ-007 | `9e9f25148536` | 360 | 0.336642 | 1.105013 | -94.243% | [-97.178%, -90.901%] | Matches study frozen-evaluator record; differs from stake-weighted headline |
| SLQ-009 | `5a29e2bd7fe7` | 114 | 0.018584 | 0.057738 | -98.821% | [-100.000%, -96.048%] | Exact match |

### Mismatch list and causes

| Study | Field | Reported | Harness | Cause |
|---|---|---:|---:|---|
| FBQ-125 | Brier / log-loss vs raw headline | 0.241337 / 0.674430 | 0.235351 / 0.659817 | Saved file is calibrated C2, not raw. Harness matches reported C2 exactly; raw headline cannot be recomputed from this file. |
| FBQ-125 | ROI proxy F1 C2 | -9.329% (n=7,528) | -8.204% (n=16,972) | Reported ROI used a selected subset; subset column is not saved in the prediction file. |
| FBQ-126 | Pooled Brier/log-loss/ROI | Brier 5.555602, log-loss 0.891139 | CRASH (`InputError`) | Prediction file stores SOG count outcomes 0-7 (3,001 non-binary rows) and a count-scale Brier. Canonical harness requires binary 0/1 leg outcomes and a buy price (`market_p` mapped). Correct refusal. |
| SLQ-007 | Headline ROI vs harness ROI | -50.664% | -94.243% | Headline is stake-weighted realized ticket-stream PnL (-$348.997 on $688.847 all-in stake). Harness uses flat-$1 per row at `p_market`; this matches the study's own frozen-evaluator record (-94.243%). |
| FBQ-127 | All canonical metrics | Brier 0.238161, log-loss 0.668994, ROI -5.382% | Same | Exact match, n=2,806. |
| SLQ-009 | Brier / ROI | 0.018584 / -98.821% | Same | Exact match, n=114. |

No arithmetic disagreement was found in a correctly saved canonical file. All four differences are schema, variant-label, subset, or metric-definition mismatches.

## 4. Appendix-only ledger counts (multiplicity)

Read-only snapshot of `experiment_log.jsonl` at report generation via `experiment_ledger.py count` (other workers may append later rows):

- Raw rows: 6,012; corrupt lines: 0.
- Distinct study ids: 89; distinct families: 26.
- Raw status counts: keep 761, discard 5,240, crash 11.
- Counts below use the latest row per variant id, following `frozen_evaluator.multiplicity`, so retried variant ids count once and discards/crashes still count as tried.

| Scope | Variants tried | keep | discard | crash |
|---|---:|---:|---:|---:|
| family `FBQ` | 2,407 | 504 | 1,903 | 0 |
| family `audit_dec16` | 122 | 0 | 122 | 0 |
| family `ESS` | 114 | 0 | 108 | 6 |
| family `FBQ-040` | 70 | 0 | 70 | 0 |
| family `FBQ-110` | 70 | 0 | 70 | 0 |
| family `ppa_teammate_redistribution` | 56 | 0 | 56 | 0 |
| family `edge_breakthrough_dec16` | 44 | 0 | 44 | 0 |
| study `FBQ-062` | 348 | 1 | 347 | 0 |
| study `FBQ-082` | 348 | 1 | 347 | 0 |
| study `FBQ-032` | 289 | 0 | 289 | 0 |
| study `FBQ-055` | 276 | 221 | 55 | 0 |
| study `FBQ-060` | 226 | 16 | 210 | 0 |
| study `FBQ-097` | 89 | 1 | 88 | 0 |

Full per-study and per-family counts are in the JSON `ledger_counts` object. This run did not append backtest rows to the shared ledger, so these counts are unchanged.

## 5. Proposal: require harness output for promotion (not enforced)

No change was made to `verify_study_evidence.py`, `HARNESS_CONTRACT.md`, or `queue.json`. Proposed gate for the coordinator:

1. Keep `verify_study_evidence.py` PASS as the first check.
2. Add `blind_recompute.py` PROMOTE_OK as the second check.
3. Require a harness metrics JSON from `eval_harness.py` with matching `preds_sha256` and current `harness_version`.
4. Require `split_check.status` to be `CLEAN`; allow `CLEAN_ROW_FILE_ONLY` only for already-frozen OOS row files with a documented parent split. Any `LookaheadError` blocks promotion.
5. Read `experiment_ledger.py count --study-id ID --family F` and require BH/Holm correction using `variants_tried`, including discards and crashes.
6. Refuse promotion when outcomes are non-binary or required date/group/price fields are missing; force workers to save canonical prediction rows.
7. Keep the harness, ledger helper, and frozen core owner-only; bump `HARNESS_VERSION` on any change.

## 6. Limitations

- Only 5 of 15 inventoried studies saved per-row predictions, and FBQ-126 used a non-binary count target and is refused.
- Saved files are OOS rows only, so original train/test boundaries cannot be re-run from them.
- The shared ledger was already populated by earlier harness work; this run read it only.
- No betting edge is claimed or certified by this work. All re-scored studies remain NO EDGE or non-positive after fees.

## 7. Artifacts

- `research/freebuff_runs/eval_harness.py`
- `research/freebuff_runs/experiment_ledger.py`
- `research/freebuff_runs/xres004_sealed_eval_harness_experiment_ledger.md`
- `research/freebuff_runs/xres004_sealed_eval_harness_experiment_ledger.json`
- `research/freebuff_runs/frozen_evaluator.py` (existing frozen core; not edited)
- `research/freebuff_runs/experiment_log.jsonl` (existing append-only ledger; not modified by this run)
