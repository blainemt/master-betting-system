# Round 528 report — NHL skater prior on-ice shot-attempt share (`oi_cf_share`) full-season walk-forward test

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor"): a new prior-timed player-level construct, **player prior on-ice shot-attempt share** (`oi_cf_share` = prior up-to-20-game `on_cf / (on_cf + on_ca)`, shrunk to 0.500 with 100 pseudo attempts, strictly PRIOR within player groups; per +10.0 pp above 0.500), on NHL skater points and SOG props (bookmaker-close proxy).
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

This is a clean **null on the priced panel**, and the box-score signal is an outcome association, not an edge. On **5,282 bookmaker-close points-contract test rows (284 games)**, adding `oi_cf_share` to a calibrated market-logit baseline changed pooled Brier by **+0.00001227** [95% CI **−0.00005634, +0.00008461**], raw p 0.733, **Holm p 0.733** (raw bookmaker Brier 0.233399, baseline 0.233328, challenger 0.233340 — slightly **worse**, and Δ log loss **+0.00002556**, also worse). The residual β(`oc1`) was positive in two folds and negative in one (**+0.04436 / −0.00507 / +0.00394** per +10 pp), so the pre-registered positive sign is not stable. The descriptive contract terciles do not support a betting edge either: the high-share tercile (`>= 0.52`) is still overpriced by **−1.29 pp** hit-minus-market, versus **−3.35 pp** for the low tercile (`<= 0.48`) — the gradient points the pre-registered way, but every bucket is negative and the market already separates them. The contracts SOG descriptive check is also null: ΔBrier **+0.00000986** [−0.00058956, +0.00058308], p 0.974 (β positive in all three folds but tiny). On **99,031 box skater-game test rows (2,909 games)** the factor has a large, stable positive association with both outcomes — box points **+0.00075756** log-likelihood/row [0.00043373, 0.00108843], Holm p **1.17e-5**, β **+0.13498 / +0.13995 / +0.13643** (IRR 1.1445 / 1.1502 / 1.1462); box SOG **+0.00149258** [0.00108910, 0.00187986], Holm p **1.17e-13**, β **+0.10419 / +0.10641 / +0.10548** (IRR 1.1098 / 1.1123 / 1.1112) — but that is measured only against a deliberately thin baseline (prior individual rate × prior TOI with one global intercept), and the priced panel shows the closing market already absorbs it: on-ice shot share is mostly a team/line/deployment trait. The panel uses vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks, and 0 real-Kalshi comparisons were scored. This is the fifteenth full-season factor test in rounds 511–527 with no market edge on this panel.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). The December reliability refresh already exists; the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**.

The first half of priority queue (a), prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`, is **not scoreable this round**: a read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 ~22:25 PT (file mtime 2026-12-25 10:12:54 PT) finds **30,802 rows / 30,437 unique settled tickers**, max settled ticker date **2026-12-25**; the only settled ticker sides with a ticker date after 2026-12-23 are **3 Dec 25 PT ticker-sides from one game** (`KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`, all `result=yes`, SAS@NYK early alt rungs). The file has not updated since round 527 (10:12 PT). Dec 24 PT had no NBA/NHL/NCAAB slate; round 521 already scored the Dec 23 PT slice (2,116 exposed dedup pre-tip legs, 24 games); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.

Chosen work is the Dec 16 standing-order primary: **full-season multi-season walk-forward factor test** of **player prior on-ice shot-attempt share**:
- Strictly PRIOR construction from `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, 161,297 rows, 4,481 games, 2023-10-10..2026-12-15). For each player, rows sorted by `start_dt` (tie-break `gid`); window = the player's last **up to 20** strictly prior games. `cf` = sum of `on_cf`, `ca` = sum of `on_ca` over that window. **Eligibility** (else NaN): at least 5 prior games in the window; **no missing** `on_cf`/`on_ca` among the prior games in the window; and `cf + ca >= 50`. Shrunk share `oi_cf_share = (cf + 0.5*100)/(cf + ca + 100)`. Model variable `oc1 = (oi_cf_share − 0.500)/0.100` = per **+10.0 pp** prior on-ice shot share. The target game's own `on_cf`/`on_ca` never enter the feature.
- Pre-registered direction: **positive** residual coefficient on points over-probability (players with higher prior on-ice shot share exceed the calibrated closing-market baseline); box expected points and SOG **increase** with `oc1`.
- Novelty: `on_cf`/`on_ca` are only raw current-game columns in the dataset build (`fs_nhl_build.py`) and are absent from `fs_nhl_eval.py` FEATURES, `fs_gbdt_nhl.py` FEATS, production NHL models (`models/v2/nhl`, `models/v3`, `engine/`), and rounds 511–527 (`pdo10, pull_secs, pens_drawn, fo_pct, close_tot, ppg_for, shot_minus_goal, opp_ppg_against, en_gf, comeback, opp_pull_secs, opp_pdo10, opp_en_ga, finish_luck, travel7`) or round 525 (NFL `ypr1`). Queue Scout leads about absent-player shot-share concentration (line ~946) and rebound-shot share (line ~957) are different concepts and were never tested on this panel. Fresh sample id `nhl_oi_cf_share_skater_fs_wf_2023_2026` (0 existing looks in `LOOK_LEDGER.jsonl`; 3 registered).
- Prior exposure disclosed: an earlier single-game `travel_distance` NHL look in `NEGATIVE_RESULTS.md` (unrelated), round 517's team-level `shot_minus_goal` (team process vs results, different construct), and the `on_cf`/`on_ca` raw columns in the dataset build; none isolates a player's rolling prior on-ice Corsi share on skater props. Folds: train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27. 2,000-draw game-cluster percentile bootstrap (seed 20261232); normal p from bootstrap SE; Holm across 3 looks.

## Results (all verified by `verify_round528.py`, 56/56 checks PASS)

### 1. Contracts — points (primary; NOT real Kalshi)

Pooled test **5,282 rows / 284 games** (usable 7,394 rows / 382 games; 2024-25 1,504/96; 2025-26 1,563/92; 2026-27 2,215/96):

- Raw bookmaker `market_p` Brier **0.233399**; baseline **0.233328**; challenger **0.233340**.
- Pooled ΔBrier (challenger − baseline) **+0.00001227** [95% CI **−0.00005634, +0.00008461**], raw p **0.7331**, **Holm p 0.7331**; Δ log loss **+0.00002556** (worse).
- Per-fold: 2024-25 ΔBrier **+0.00007334** [−0.00018015, +0.00032183], β(`oc1`) **+0.04436**; 2025-26 ΔBrier **+0.00000300** [−0.00002072, +0.00002724], β **−0.00507**; 2026-27 ΔBrier **−0.00002265** [−0.00004216, −0.00000225], β **+0.00394**. Pre-registered positive sign holds in 2 of 3 folds; the one CI that excludes 0 (2026-27) is a 0.00002 Brier improvement — negligible.
- Descriptive terciles (fixed thresholds; hit − mean market_p): low `<= 0.48` **−3.35 pp** (1,232 rows / 246 games), mid **−1.90 pp** (2,025 / 281), high `>= 0.52` **−1.29 pp** (2,025 / 278). Every bucket is overpriced; the high-share bucket is least overpriced as pre-registered, but the difference is ~2 pp and not a tested endpoint.

### 2. Contracts — SOG (descriptive only, NOT in the Holm family)

Test **4,929 rows / 284 games** (usable 6,575 / 382): raw bookmaker Brier **0.244618**, baseline **0.244310**, challenger **0.244320**; ΔBrier **+0.00000986** [−0.00058956, +0.00058308], raw p **0.9737**; β positive in all 3 folds (**+0.27039 / +0.19191 / +0.15415**). Terciles hit−market: low −1.60 pp, mid −3.78 pp, high −0.55 pp.

### 3. Box points (standalone outcome; NOT a market edge)

Pooled test **99,031 rows / 2,909 games** (usable 141,917 / 4,146; 2024-25 46,529/1,312; 2025-26 46,575/1,312; 2026-27 5,927/285 — early-season subset because `on_cf`/`on_ca` source coverage ends 2026-10-20):

- Mean per-row Poisson log-likelihood gain (challenger − baseline) **+0.00075756** [95% CI **+0.00043373, +0.00108843**], raw p **5.87e-6**, **Holm p 1.17e-5**.
- Per-fold β(`oc1`) **+0.13498 / +0.13995 / +0.13643**, IRR **1.1445 / 1.1502 / 1.1462** (all 3 folds positive, pre-registered direction). Fold ΔLL: 2024-25 +0.00079428 [0.00031604, 0.00123760]; 2025-26 +0.00063577 [0.00017428, 0.00114120]; 2026-27 +0.00142643 [−0.00022568, 0.00294703].

### 4. Box SOG (standalone outcome; NOT a market edge)

Same rows: mean per-row LL gain **+0.00149258** [**+0.00108910, +0.00187986**], raw p **3.91e-14**, **Holm p 1.17e-13**; β **+0.10419 / +0.10641 / +0.10548**, IRR **1.1098 / 1.1123 / 1.1112** (all 3 folds positive). Fold ΔLL: 2024-25 +0.00158725 [0.00103137, 0.00214212]; 2025-26 +0.00138709 [0.00080586, 0.00197771]; 2026-27 +0.00157829 [−0.00019204, 0.00329098].

### Multiplicity

Family size 3: contracts points ΔBrier p 0.7331 (Holm 0.7331); box points ΔLL p 5.87e-6 (Holm 1.17e-5); box SOG ΔLL p 3.91e-14 (Holm 1.17e-13).

## What was promoted

**Nothing.** No model, blend, calibrator, feature, policy or production code was promoted or changed. The contracts-points test (the only market-priced test) is null and slightly worse on Brier and log loss.

## Real-Kalshi / holdout counts

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS comparisons; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.

## What to do next

1. Wait for at least one full post-Dec-23 PT date to settle in `research/forward_tracker/results.jsonl` (file mtime was still 2026-12-25 10:12 PT with only 3 Dec 25 PT settled sides from one SAS@NYK game). Once it does, run the round 510 frozen zero-refit `engine/shadow_fixes.py` increment on that new slice; do not rescore Dec 19–23.
2. The round 511–528 NHL factor series (15 factors, mostly team traits or prior player finishing/process) is null against bookmaker closing consensus. Prefer **real-Kalshi asks** for any next factor test; new player-level factors such as teammate/lineup context need independently timed confirmed-lineup data, which is not in the current parquet.
3. Treat the positive box association for `oi_cf_share` (points IRR ≈ 1.15, SOG IRR ≈ 1.11 per +10 pp) as a standalone outcome predictor only; it is not evidence the closing market is beatable. Do not promote it and do not build a production feature off it without a fresh real-Kalshi OOS test.

Files: [PREREG.md](PREREG.md), [score_round528.py](score_round528.py), [result.json](result.json), [verify_round528.py](verify_round528.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_oi_cf_share_skater_fs_wf_2023_2026` (3 looks, round 528; sample closed).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL skater prior on-ice shot-attempt share (`oi_cf_share`, prior up-to-20-game on-ice CF/(CF+CA) shrunk to 0.500 with 100 pseudo attempts, per +10.0 pp) contrasts registered and 0 promotions; on 5,282 bookmaker-close points-contract test rows (284 games) adding `oi_cf_share` to a calibrated market-logit baseline changed pooled Brier by +0.00001227 [95% CI −0.00005634, +0.00008461], Holm p 0.733 (raw bookmaker Brier 0.233399, baseline 0.233328, challenger 0.233340; residual β per +10 pp +0.04436/−0.00507/+0.00394, mixed sign), while on 99,031 box skater-game test rows (2,909 games) it was a positive standalone association for points (mean log-likelihood gain +0.00075756 [+0.00043373, +0.00108843], Holm p 1.17e-5; β +0.13498/+0.13995/+0.13643, IRR 1.1445/1.1502/1.1462, all 3 folds pre-registered direction) and SOG (+0.00149258 [+0.00108910, +0.00187986], Holm p 1.17e-13; β +0.10419/+0.10641/+0.10548, IRR 1.1098/1.1123/1.1112); descriptive contracts SOG ΔBrier +0.00000986 [−0.00058956, +0.00058308]; 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
