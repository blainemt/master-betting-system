# Round 597 report — fresh NCAAB `game_snapshots` closing-spread walk-forward (market move, cross-book dispersion, sharp-consensus gap; all 3 looks null, 0 promotions)

**Date:** 2026-12-29 PT (round partial work from ~13:15–14:57 PT: extract 14:11 PT, outcome-free preflight 13:40 / 14:20 PT, PREREG 14:27 PT, failed run 1 14:31 PT, `PREREG_CORRECTION.md` 14:32 PT, scoring run 2 succeeded 14:39 PT; finished in this session: merge `--prepare` ~14:58 PT, independent off-box verification ~15:00 PT, ledger registration ~15:00 PT)
**Sample id:** `oa_hist_ncaab_gamesnap_spreads_wf_2025_2027` (3 looks, closed)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (1)/(2) — finishing the round-597 partial work already started in `research/model_continuous/round_597/` (`preflight_597.py`, `score_597_worker.py`, `merge_round597.py`), a fresh never-scored NCAAB `game_snapshots` closing-spread walk-forward following the round-594 lead.
**Status:** PARTIAL — all 3 pre-registered looks **null** (look 1 is significantly WORSE, looks 2/3 CIs cross 0); **0 shape criteria met, 0 promotions**.

## Strongest counterargument to this result (lead)

Read this as a **null calibration fact on an exposed bookmaker-close proxy**, not as a test of Kalshi prices or an edge.

1. **Comparator is not a Kalshi ask or executable price.** The closing comparator is the median devigged home-cover probability across bookmakers on the modal home spread (median 9 books on the modal line at close, min 3, max 23). It says nothing about Kalshi prices, fees or fills. 0 real-Kalshi comparisons; 0 held-out OOS.
2. **Exposed, all outcomes settled before PREREG.** Every 2024-25 game settled Nov 2024–Apr 2025 and every 2026-27 game settled in Dec 2026 (last date 2026-12-23), all before PREREG (14:27 PT Dec 29). Outcomes were read into the worker only after PREREG.
3. **The one statistically significant look is in the wrong direction.** `look1_market_move` (raw p 0.0090, Holm p 0.0270) is **positive/worse**: adding `|logit move|` raises Brier by +0.000975 [0.000306, 0.001651] and log-loss by +0.001973 [0.000604, 0.003436] with both folds positive. That is harm, not an edge. The registered shape criterion needs a negative effect with CI upper bound < 0, so it fails.
4. **The spread-cover target is near a coin flip by construction.** Mean `p_close` is ≈0.5002 in every look and realized hit is 0.492–0.496; the closing spread no-vig probability sits within ≈0.48–0.52 for almost every game. The fitted baseline slope on `logit(p_close)` is negative and noisy (−2.71/−1.89 fold 1/2 for look 1), so the baseline is essentially a flat ~0.50. The three microstructure factors only move predictions by ~0.001–0.003, and none of them recovers signal.
5. **Fold 2 test is small** (381 games, Dec 2026 partial), so fold-2 estimates are noisy; look 3 has only 208 test rows in fold 2.
6. **Coverage gaps disclosed:** 9 events unmatched and 5 ambiguous in the join (the 9 unmatched include 3 2025-04-07 Final Four games: Auburn–Houston, Auburn–Duke, Duke–Florida) and 84 exact pushes dropped. The settlement mapper was validated with 0 mismatches over 1,504 covered prior NCAAB legs; 145 prior legs were uncovered (team code not a direct `games.parquet` abbreviation) and are counted, not hidden.
7. **Same null family:** rounds 594 (NCAAB `alternate_totals` close ladders) and 595 (NFL `game_snapshots` moneyline) tested the same three microstructure factors on bookmaker-close proxies and were null too. A fourth null here is a consistency check, not evidence of a tradable effect.

## What was tested

Fresh never-scored source: `data/odds_api_historical/game_snapshots/sport=ncaab/*.parquet` (2,557 files → 8,780,060 tape rows → 3,097,204 `spreads` rows → 2,681,736 pregame spread rows; 6,182 events; 27 bookmakers; compact extract 3.4 MB, 35.7 s local read-only filter). Off-box on Agent37 (CoS-108; run 2 cost $0.00190685; verification run $0.00042374):

- Panel build: 1,340,776 book-snapshot rows → **6,157 events** with a ≥3-book modal-line close snapshot; 6,145 events with ≥2 qualifying snapshots.
- Outcome join to `data/cbb/games.parquet` (seasons 2025/2027, `state == "post"`, `final == True`): 6,143 matched → 7 duplicate-`match_gid` events dropped → 84 exact pushes dropped → **6,052 settled panel games** (season labels: 2024-25 5,671; 2026-27 381; PT dates 2024-11-04..2026-12-23; `y` ones 3,012, mean 0.497687). Conservation: 6,052 + 84 + 7 + 9 + 5 = 6,157.
- Outcome: `y = 1((home_score − away_score) + line_home_close > 0)`.
- Folds (pt_date): fold 1 train `< 2025-01-01` (2,124 rows) → test `2025-01-01..2025-07-31` (3,547 rows); fold 2 train `< 2026-08-01` (5,671 rows) → test `>= 2026-08-01` (381 rows).
- Baseline per fold: `y ~ 1 + logit(p_close)` logistic MLE (ridge 1e-6); challenger adds one training-standardized factor.
- Inference: 2,000-draw game-cluster bootstrap (seed 20261307 + look index), Holm across 3 looks at α = 0.05.
- Settlement-mapper validation before scoring: round 589 165/182 covered, round 591 293/309, round 596 22/27 (13 blank stored `stat_value` checked on `y` only per `PREREG_CORRECTION.md`), round 555 1,024/1,131; **0 `stat_value` mismatches, 0 `y` mismatches**.

## Results (all 3 looks null; 0 shape criteria met)

| Look | factor | test n (games) | baseline Brier | challenger Brier | ΔBrier [95% CI] | raw p | Holm p | both folds same sign |
|---|---|---|---|---|---|---|---|---|
| look1_market_move | `move_abs` | 3,926 (3,926) | 0.250044 | 0.251018 | **+0.000975 [+0.000306, +0.001651]** | 0.008996 | 0.026987 | yes (both positive/worse) |
| look2_cross_book_dispersion | `disp_close` | 3,928 (3,928) | 0.250063 | 0.250173 | +0.000110 [−0.000077, +0.000317] | 0.293853 | 0.587706 | no (+0.000123 / −0.000005) |
| look3_sharp_consensus_gap | `sharp_gap` | 2,409 (2,409) | 0.250830 | 0.250741 | −0.000088 [−0.000403, +0.000236] | 0.604698 | 0.604698 | yes (both negative) |

- **ΔLogLoss:** look 1 +0.001973 [+0.000604, +0.003436] (raw p 0.0080); look 2 +0.000221 [−0.000187, +0.000616] (p 0.3018); look 3 −0.000176 [−0.000799, +0.000456] (p 0.6357).
- **Naive `p_close` Brier:** look 1 0.250061, look 2 0.250060, look 3 0.249967.
- **Per-fold ΔBrier:** look 1 +0.001078 (n 3,545) / +0.000014 (n 381); look 2 +0.000123 (n 3,547) / −0.000005 (n 381); look 3 −0.000074 (n 2,201) / −0.000244 (n 208).
- **Hit vs mean `p_close`:** look 1 0.495670 vs 0.500195 (mean p_base 0.500822, mean p_chal 0.504066); look 2 0.495418 vs 0.500194; look 3 0.492320 vs 0.500219.
- **Training z-slopes (fold 1 / fold 2):** look 1 +0.08570 / +0.00330; look 2 +0.02893 / +0.00025; look 3 −0.03314 / −0.03381. Factor means/sds per fold are in `result.json`.
- **Leakage guard |corr(factor, y)|:** 0.000196 / 0.004187 / 0.017863 (all < 0.25).
- **Fits:** all converged, max |grad| 9.65e-13, `fits_ok` True.
- **Verification:** 307/307 independent off-box checks PASS (`verification.json`, `verify_597.py`; re-derives panel counts, factor rules, folds, fits, predictions, Brier/LL, bootstrap CI/raw-p, Holm, shape flags, ledger rows, leakage guards, settlement-mapper counts).
- **Ledger:** 3 rows registered in `research/model_continuous/LOOK_LEDGER.jsonl` under `oa_hist_ncaab_gamesnap_spreads_wf_2025_2027` (capacity now 3/3, sample closed).

## Counts

- Exposed bookmaker-close-proxy test rows across looks: **10,263** (3,926 + 3,928 + 2,409; game-level, each `gid` unique within a look).
- Exposed real-Kalshi comparisons: **0**.
- Prospective legs: **0**. Held-out OOS: **0**. Clock snapshots: **0**. Promotions: **0**.

## Process notes / disclosures

- Scoring run 1 (`agent37_run`, batch `589bb8ecea5a4536acf6d3d20106f80a`) failed at the pre-fit settlement-mapper validation and printed only validation counts (no outcome join, no Brier/LL, no fits), because 13 round-596 tracker legs have blank stored `stat_value`. The fix is documented in `PREREG_CORRECTION.md` (skip only the `stat_value` equality check when stored is blank; `y` still checked on all covered legs). Run 2 (`agent37_run2`, batch `9bdd185aa69244dd8b501bab582a4341`) succeeded.
- `merge_round597.py` read from the failed `agent37_run` path; corrected to `agent37_run2` before `--prepare` and before ledger registration.
- Queue assignment check (same as PREREG): CURRENT 9 OPEN/WAITING, CURRENT 10 WAITING (`live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`), Nov 29 holdout 0 qualifying held-out OOS, round 450 CBB capture sealed, P1 locked BLOCKED and not picked.
- **No clean fresh scoreable settled real-Kalshi per-leg slice existed on disk this round.** At both 14:25 PT and 15:01 PT Dec 29: `research/forward_tracker/results.jsonl` (mtime 10:10 PT) still ends at `26DEC28` with **0 `26DEC29` rows**; `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 07:26 PT) has **0 `26DEC29` rows**. Dec 29 PT games had not settled.

## What to do next

1. Wait for the first settled Dec 29 PT slice (official `forward_tracker/results.jsonl` `26DEC29` and/or `chalk_capture` settled + QTL residual) and score it under one new pre-registered sample; compare official settlement with prior ESPN/chalk-derived `y` when available.
2. Do not rescore `oa_hist_ncaab_gamesnap_spreads_wf_2025_2027` (3 of 3 looks used). Do not add `move_abs` / `disp_close` / `sharp_gap` to a closing spread-cover calibration on NCAAB; look 1 is weakly harmful and looks 2/3 are null.
3. Remaining unscored fresh `odds_api_historical/game_snapshots/` panels on disk: `sport=nba` (3,486 files), `sport=nhl` (3,607 files), `sport=ncaaf` (72 files). Only do one with a new pre-registered hypothesis each round.
4. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and is never picked.

**Confidence:** high in the counts, join/dedupe arithmetic (6,052 + 84 + 7 + 9 + 5 = 6,157), leakage guards, fits and 307/307 verification; moderate in the slice-specific null (3,928/3,926/2,409 exposed closing-spread consensus test rows, all outcomes settled before PREREG, fold 2 only 381 games, spread-cover target near 0.50 by construction, one significant look is harm); low in any general or tradable-edge claim (0 real-Kalshi comparisons, 0 held-out OOS, comparator is closing bookmaker consensus, not an executable price).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed bookmaker-close-proxy looks on the fresh NCAAB `game_snapshots` closing-spread panel from `odds_api_historical` (2,557 files → 8,780,060 tape rows → 3,097,204 spreads rows → 2,681,736 pregame spread rows / 6,182 events / 27 books → 1,340,776 book-snapshot rows → 6,157 events with a ≥3-book modal-line close [6,145 with ≥2 qualifying snapshots] → 6,143 matched to `data/cbb/games.parquet` → 7 duplicate-`match_gid` events dropped → 84 exact pushes dropped → 6,052 settled panel games: 2024-25 5,671, 2026-27 381; `y` ones 3,012, mean 0.497687; PT dates 2024-11-04..2026-12-23; folds train pt<2025-01-01 (2,124) → test 2025 Jan–Jul (3,547) and train pt<2026-08-01 (5,671) → test Dec 2026 (381); baseline Brier 0.250044 / 0.250063 / 0.250830, naive `p_close` 0.250061 / 0.250060 / 0.249967) — all 3 looks null, 0 shape criteria met, 0 promotions — `look1_market_move` n=3,926/3,926 games ΔBrier +0.000975 [+0.000306, +0.001651] (raw p 0.008996, Holm p 0.026987, challenger significantly WORSE; ΔLL +0.001973 [+0.000604, +0.003436]; folds +0.001078/+0.000014), `look2_cross_book_dispersion` n=3,928/3,928 games ΔBrier +0.000110 [−0.000077, +0.000317] (raw p 0.293853, Holm p 0.587706; folds +0.000123/−0.000005), `look3_sharp_consensus_gap` n=2,409/2,409 games ΔBrier −0.000088 [−0.000403, +0.000236] (raw p 0.604698, Holm p 0.604698; folds −0.000074/−0.000244), leakage guard |corr(factor, y)| 0.000196/0.004187/0.017863, 0 failed fits and max |grad| 9.65e-13, settlement mapper validated 1,504/1,504 covered prior NCAAB legs with 0 mismatches (r589 165/182, r591 293/309, r596 22/27 with 13 blank stored `stat_value`, r555 1,024/1,131; 145 uncovered team codes counted), 307/307 verification checks PASS, 10,263 exposed bookmaker-close-proxy test rows, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the closing bookmaker consensus on NCAAB spread, not a Kalshi ask or executable price; all outcomes settled before PREREG; spread-cover `p_close` sits at ~0.500 so the baseline is a near-constant coin flip with low room for improvement; the only significant look is harm; fold 2 has 381 games; 9 unmatched events include 3 2025-04-07 Final Four games; same three microstructure factors were null on rounds 594/595 — a null calibration fact on a fresh bookmaker-close proxy panel, not proof about Kalshi prices; confidence: moderate)
