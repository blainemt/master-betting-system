# Round 529 report — NHL skater prior on-net shot accuracy (`shot_acc_prior`) full-season walk-forward test

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor"): a new prior-timed player-level construct, **player prior on-net shot accuracy** (`shot_acc_prior` = prior up-to-20-game `y_sog / iff`, shrunk to 0.67 with 100 pseudo unblocked attempts, strictly PRIOR within player groups; per +5.0 pp above 0.670), on NHL skater points and SOG props (bookmaker-close proxy).
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

The **priced** panel is a clean null: on **3,969 bookmaker-close SOG-contract test rows (284 games)**, adding `shot_acc_prior` to a calibrated market-logit baseline changed pooled Brier by **−0.00005171** [95% CI **−0.00041836, +0.00032282**], raw p **0.7914**, **Holm p 0.8472** (raw bookmaker Brier 0.244561, baseline 0.244408, challenger 0.244356; Δ log loss −0.00011013, slightly better). The pre-registered negative residual sign does hold in all three folds (**β −0.0742 / −0.0976 / −0.0967** per +5 pp accuracy), but every fold CI crosses zero and the 2026-27 fold is slightly **worse** (ΔBrier +0.00012142). The descriptive SOG terciles point the pre-registered way — hit-minus-market **−4.23 pp** in the high-accuracy tercile (`>= 0.685`, 976 rows / 267 games) versus **−1.11 pp** in the low tercile (`<= 0.655`, 1,261 rows / 274 games) — but every bucket is still overpriced and the ~3 pp spread was not a tested endpoint.

The one strong number, box SOG **+0.0015130** log-likelihood/row [0.0008934, 0.0021205], Holm p **7.85e-6**, β **−0.0653 / −0.0690 / −0.0710** (IRR 0.9368 / 0.9333 / 0.9315, all 3 folds pre-registered direction), is only an **outcome association** against a deliberately thin baseline (prior SOG rate × prior TOI with one global intercept). It says on-net accuracy mean-reverts toward 0.67; it does not show the closing market is beatable — and the priced panel confirms the market already absorbs it. The 2026-27 box fold is early-season only and small (2,194 rows / 193 games, its fold CI crosses zero). The panel uses vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks, and 0 real-Kalshi comparisons were scored. This is the sixteenth full-season factor test in rounds 511–529; fifteen of the prior sixteen were null against this closing-consensus panel. A null market edge is the expected outcome.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). The December reliability refresh already exists; the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**.

The first half of priority queue (a), prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`, is **not scoreable this round**: a read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 23:19 PT (file mtime 2026-12-25 10:12:54 PT) finds **30,437 unique settled tickers**, max settled ticker date **2026-12-25**; the only settled ticker sides with a ticker date after 2026-12-23 are **3 Dec 25 PT ticker-sides from one game** (`KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`, all `result=yes`, SAS@NYK early alt rungs). The file has not updated since round 525 (10:12 PT). Dec 24 PT had no NBA/NHL/NCAAB slate; round 521 already scored the Dec 23 PT slice (2,108 settled tickers on that date); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.

Chosen work is the Dec 16 standing-order primary: **full-season multi-season walk-forward factor test** of **player prior on-net shot accuracy**:
- Strictly PRIOR construction from `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, 161,297 rows, 4,481 games, 2023-10-10..2026-12-15). The dataset carries current-game individual **unblocked shot attempts** `iff` (individual Fenwick For; non-null on the 147,002 r2-sourced rows through 2026-10-20; NaN on box-only 2026-27 rows after 2026-10-20) and shots on goal `y_sog`.
- For each player, rows sorted by `start_dt` (tie-break `gid`); window = the player's last **up to 20** strictly prior games. `iff_s` = sum of `iff`, `sog_s` = sum of `y_sog`, `toi_s` = sum of `cur_toi` over that window. **Eligibility** (else NaN): at least 5 prior games in the window; **no missing** `iff` among the prior games in the window; `toi_s >= 60.0` minutes; and `iff_s >= 50` unblocked attempts.
- Shrunk accuracy `shot_acc_prior = (sog_s + 0.67*100) / (iff_s + 100)`. Model variable `ac1 = (shot_acc_prior − 0.670) / 0.050` = per **+5.0 pp** prior on-net accuracy. The target game's own `iff`/`y_sog`/`cur_toi` never enter the feature (verified by direct recomputation and by a current-row invariance check).
- Pre-registered direction: **negative** residual coefficient on `ac1` — on-net accuracy is a partially noisy trait, so high prior accuracy should mean-revert toward 0.67 (actual SOG below what the prior SOG rate / closing price implies). Expected: challenger improves contracts SOG ΔBrier (negative) and box SOG ΔLL (positive); box points has no directional prediction.
- Novelty: `iff`/`icf`/`on_cf`/`on_ca` are absent from `fs_nhl_eval.py` FEATURES, `fs_gbdt_nhl.py` FEATS, serving models (`models/v2/nhl`, `models/v3`, `engine/`), and rounds 511–528 (`pdo10, pull_secs, pens_drawn, fo_pct, close_tot, ppg_for, shot_minus_goal, opp_ppg_against, en_gf, comeback, opp_pull_secs, opp_pdo10, opp_en_ga, finish_luck, travel7, oi_cf_share`) or round 525 (NFL `ypr1`). The research-only `models/nhl_r2` worker (not serving) uses `icf_60` (blocked-inclusive Corsi) and a conversion ratio on an older panel; this construct (rolling prior on-net share of *unblocked* attempts `iff` on the fs_nhl full-season walk-forward panel) has never been scored. Feature collinearity disclosed: `shot_acc_prior` correlates **0.335** with `sog_rate60_prior` and **0.130** with `point_rate60_prior` on eligible rows. Fresh sample id `nhl_shot_accuracy_skater_fs_wf_2023_2026` (0 existing looks in `LOOK_LEDGER.jsonl`; 3 registered). Folds: train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27. 2,000-draw game-cluster percentile bootstrap (seed 20261233); normal p from bootstrap SE; Holm across 3 looks.

## Results (all verified by `verify_round529.py`, 77/77 checks PASS)

### 1. Contracts — SOG (primary priced look; NOT real Kalshi)

Pooled test **3,969 rows / 284 games** (usable 5,256 rows / 379 games / 295 dates; 2024-25 1,312/96; 2025-26 1,289/92; 2026-27 1,368/96):

- Raw bookmaker `market_p` Brier **0.244561**; baseline **0.244408**; challenger **0.244356**.
- Pooled ΔBrier (challenger − baseline) **−0.00005171** [95% CI **−0.00041836, +0.00032282**], raw p **0.7914**, **Holm p 0.8472**; Δ log loss **−0.00011013** (slightly better).
- Per-fold: 2024-25 ΔBrier **−0.00013999** [−0.00069986, +0.00040470], β(`ac1`) **−0.0742**; 2025-26 ΔBrier **−0.00014560** [−0.00085182, +0.00056869], β **−0.0976**; 2026-27 ΔBrier **+0.00012142** [−0.00056855, +0.00085586], β **−0.0967**. Pre-registered negative sign holds in **3 of 3** folds, all CIs cross 0, and the single-fold sign of ΔBrier is 2 negative / 1 positive (negligible).
- Descriptive terciles (fixed thresholds; hit − mean market_p): low `<= 0.655` **−1.11 pp** (1,261 rows / 274 games), mid **−0.78 pp** (1,732 / 284), high `>= 0.685` **−4.23 pp** (976 / 267). Every bucket is overpriced; the high-accuracy bucket is most overpriced as pre-registered, but the difference is ~3 pp and not a tested endpoint. Within-tercile ΔBrier: low +0.0000101, mid +0.0001673, high −0.0005203.

### 2. Contracts — points (descriptive only, NOT in the Holm family)

Test **3,580 rows / 284 games** (usable 5,129 / 379; 2024-25 1,185/96; 2025-26 1,179/92; 2026-27 1,216/96): raw bookmaker Brier **0.240774**, baseline **0.240914**, challenger **0.241007**; ΔBrier **+0.00009253** [−0.00016326, +0.00033551], raw p **0.4621**; Δ log loss **+0.00020253** (worse); β negative in all 3 folds (**−0.1020 / −0.0217 / −0.0217**).

### 3. Box SOG (standalone outcome; NOT a market edge)

Pooled test **38,849 rows / 2,817 games** (usable 54,429 / 3,982; 2024-25 18,389/1,312; 2025-26 18,266/1,312; 2026-27 2,194/193 — early-season subset because `iff` source coverage ends 2026-10-20):

- Mean per-row Poisson log-likelihood gain (challenger − baseline) **+0.0015130** [95% CI **+0.0008934, +0.0021205**], raw p **2.62e-6**, **Holm p 7.85e-6**.
- Per-fold β(`ac1`) **−0.0653 / −0.0690 / −0.0710**, IRR **0.9368 / 0.9333 / 0.9315** (all 3 folds negative, pre-registered direction: per +5 pp prior accuracy, expected SOG = 0.93× the prior-SOG-rate baseline). Fold ΔLL: 2024-25 +0.0013013 [0.0004056, 0.0021543]; 2025-26 +0.0016681 [0.0008062, 0.0025933]; 2026-27 +0.0019964 [−0.0005819, 0.0045990].

### 4. Box points (standalone outcome; NOT in the Holm family verdict direction)

Same test rows 38,849 / 2,817: mean per-row LL gain **+0.00005363** [**−0.00007412, +0.00018238**], raw p **0.4236**, **Holm p 0.8472**; β **−0.0136 / −0.0330 / −0.0292**, IRR **0.9865 / 0.9675 / 0.9712** (all negative but negligible).

### Multiplicity

Family size 3: contracts SOG ΔBrier p 0.7914 (Holm 0.8472); box SOG ΔLL p 2.62e-6 (Holm 7.85e-6); box points ΔLL p 0.4236 (Holm 0.8472).

## What was promoted

**Nothing.** No model, blend, calibrator, feature, policy or production code was promoted or changed. The only market-priced test (contracts SOG) is null: ΔBrier −0.00005 with a CI crossing zero and Holm p 0.85.

## Real-Kalshi / holdout counts

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS comparisons; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.

## What to do next

1. Wait for at least one full post-Dec-23 PT date to settle in `research/forward_tracker/results.jsonl` (file mtime was still 2026-12-25 10:12 PT with only 3 Dec 25 PT settled sides from one SAS@NYK game). Once it does, run the round 510 frozen zero-refit `engine/shadow_fixes.py` increment on that new slice; do not rescore Dec 19–23.
2. The round 511–529 NHL factor series (16 factors, mostly team traits or prior player finishing/process/accuracy) is null against bookmaker closing consensus. Prefer **real-Kalshi asks** for any next factor test; new player-level factors such as confirmed-lineup/teammate context need independently timed data not in the current parquet.
3. Treat the positive box association for `shot_acc_prior` (SOG IRR ≈ 0.93 per +5 pp, mean reversion toward 0.67) as a standalone outcome predictor only; it is not evidence the closing market is beatable. Do not promote it and do not build a production feature off it without a fresh real-Kalshi OOS test.

Files: [PREREG.md](PREREG.md), [score_round529.py](score_round529.py), [result.json](result.json), [verify_round529.py](verify_round529.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_shot_accuracy_skater_fs_wf_2023_2026` (3 looks, round 529; sample closed).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL skater prior on-net shot accuracy (`shot_acc_prior`, prior up-to-20-game SOG/iFF shrunk to 0.67 with 100 pseudo unblocked attempts, per +5.0 pp) contrasts registered and 0 promotions; on 3,969 bookmaker-close SOG-contract test rows (284 games) adding `shot_acc_prior` to a calibrated market-logit baseline changed pooled Brier by −0.00005171 [95% CI −0.00041836, +0.00032282], Holm p 0.847 (raw bookmaker Brier 0.244561, baseline 0.244408, challenger 0.244356; residual β per +5 pp −0.0742/−0.0976/−0.0967, all 3 folds pre-registered direction but CIs cross zero; descriptive tercile hit-minus-market low −1.11 pp, mid −0.78 pp, high −4.23 pp), while on 38,849 box skater-game test rows (2,817 games) it was a positive standalone association for SOG (mean log-likelihood gain +0.0015130 [+0.0008934, +0.0021205], Holm p 7.85e-6; β −0.0653/−0.0690/−0.0710, IRR 0.9368/0.9333/0.9315, all 3 folds pre-registered mean-reversion direction) and null for points (+0.00005363 [−0.00007412, +0.00018238], Holm p 0.847; β −0.0136/−0.0330/−0.0292, IRR 0.9865/0.9675/0.9712); descriptive contracts points ΔBrier +0.00009253 [−0.00016326, +0.00033551]; 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
