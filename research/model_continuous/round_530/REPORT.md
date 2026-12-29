# Round 530 report — NHL skater prior venue-specific SOG rate divergence (`venue_sog_dev`) full-season walk-forward test

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor"): a new prior-timed player-level construct, **player prior venue-specific SOG rate divergence** (`venue_sog_dev` = prior up-to-20-game SOG/60 at the target venue minus the player's overall prior SOG/60, both strictly PRIOR within player groups, shrunk toward 0 with 240 pseudo-minutes; per +0.50 SOG/60), on NHL skater points and SOG props (bookmaker-close proxy).
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

This is a clean **null everywhere**. On **4,919 bookmaker-close SOG-contract test rows (284 games)**, adding `venue_sog_dev` to a calibrated market-logit baseline changed pooled Brier by **+0.0000256** [95% CI **−0.0000955, +0.0001530**], raw p **0.6820**, **Holm p 1.000** (raw bookmaker Brier 0.2446516, baseline 0.2443518, challenger 0.2443773; Δ log loss **+0.0000468**, slightly worse). The residual coefficient is **negative in all three folds** (β **−0.0287 / −0.0130 / −0.0055** per +0.50 SOG/60), **opposite** the pre-registered positive direction, and every fold CI crosses zero; the single-fold ΔBrier sign is 2 positive / 1 negative. Box SOG (+0.00000196 log-likelihood/row, Holm p **1.000**; β +0.00573/+0.00285/+0.00324, IRR 1.0058/1.0029/1.0032) and box points (−0.00000827, Holm p **0.976**) are both indistinguishable from zero. The shrunk venue deviation has SD only **0.4227 SOG/60**, about 7% of the panel's mean prior SOG rate (6.30), so the construct is mostly small-sample noise by construction; the closing prop market already prices both the venue and the player's scoring role, and a league-wide home effect is standard bookmaker practice. That the priced panel is null is exactly what the pre-registered counterargument predicted. Descriptive contracts-points terciles even run against the hypothesis (high-venue-deviation tercile hit-minus-market **−4.16 pp** vs low **+0.69 pp**; ΔBrier −0.0001283 pooled, Holm-excluded descriptive only). This is the seventeenth full-season factor test in rounds 511–530; sixteen of the prior seventeen were null against this closing-consensus panel. A null market edge is the expected outcome.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). The December reliability refresh already exists; the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**.

The first half of priority queue (a), prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`, is **not scoreable this round**: a read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 23:57 PT (file mtime 2026-12-25 10:12:54 PT) finds **30,437 unique settled tickers**, max settled ticker date **2026-12-25**; the only settled ticker sides with a ticker date after 2026-12-23 are **3 Dec 25 PT ticker-sides from one game** (`KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`). The file has not updated since round 525 (10:12 PT). Dec 24 PT had no NBA/NHL/NCAAB slate; round 521 already scored the Dec 23 PT slice (2,108 settled tickers on that date); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.

Chosen work is the Dec 16 standing-order primary: **full-season multi-season walk-forward factor test** of **player prior venue-specific SOG rate divergence**:
- Strictly PRIOR construction from `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, 161,297 rows, 4,481 games, 2023-10-10..2026-12-15). The dataset carries current-game shots on goal `y_sog`, ice time `cur_toi` (minutes), and a `home` flag for every row.
- For each player, rows sorted by `start_dt` (tie-break `gid`); window = the player's last **up to 20** strictly prior games. Overall prior SOG rate `r_all = 60 * sum(y_sog) / sum(cur_toi)` over that window; venue-specific prior sums over the same window restricted to prior games whose `home` equals the target game's venue. Shrunk deviation `venue_sog_dev = (60 * vsog − r_all * vtoi) / (vtoi + 240.0)` with **240.0 pseudo-minutes**; model variable `vd1 = venue_sog_dev / 0.50` = per **+0.50 SOG/60** above the player's overall prior rate.
- **Eligibility** (else NaN): at least 5 prior games in the overall window; no missing `y_sog` in the window (`n_valid == n_rows`); `toi_s >= 60.0` min; at least 2 prior games at the target venue; `vtoi >= 30.0` min. The target game's own inputs/outcome never enter the feature (verified by direct recomputation and by a current-row invariance check).
- Pre-registered direction: **positive** residual coefficient on `vd1` (if venue splits persist and the closing market under-prices them; expected challenger improves contracts SOG ΔBrier, negative) and **positive** box SOG coefficient; box points two-sided. Expected: null was the stated counterargument.
- Novelty: the rolling prior venue-specific SOG-rate deviation does not appear in `fs_nhl_eval.py` FEATURES, `fs_gbdt_nhl.py` FEATS, serving models (`models/v2/nhl`, `models/v3`, `engine/`), rounds 511–529, or the `models/nhl_situ` player-prop P-list (only a league-wide `home` main effect exists). Prior exposure disclosed in PREREG: an Oct 21 2026 exploratory "home_away" player-prop feature sweep in `research/NEGATIVE_RESULTS.md` rejected NHL SOG home_away incremental/residual (p=0.169 / 0.721) and marked NHL points residual rejected (p=0.236) — a generic home/away indicator, never this shrunk prior venue-rate deviation on the closing-market walk-forward panel. Opponent block rate was rejected as the candidate factor this round because `models/nhl_situ` already lists `o_block_rate` as a player-prop test. Fresh sample id `nhl_venue_split_sog_skater_fs_wf_2023_2026` (0 existing looks in `LOOK_LEDGER.jsonl`; 3 registered). Folds: train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27. 2,000-draw game-cluster percentile bootstrap (seed 20261234); normal p from bootstrap SE; Holm across 3 looks.

## Results (all verified by `verify_round530.py`, 78/78 checks PASS)

### 1. Contracts — SOG (primary priced look; NOT real Kalshi)

Pooled test **4,919 rows / 284 games** (usable 6,556 rows / 382 games / 298 dates; 2024-25 1,521/96; 2025-26 1,525/92; 2026-27 1,873/96):

- Raw bookmaker `market_p` Brier **0.2446516**; baseline **0.2443518**; challenger **0.2443773**.
- Pooled ΔBrier (challenger − baseline) **+0.0000256** [95% CI **−0.0000955, +0.0001530**], raw p **0.6820**, **Holm p 1.000**; Δ log loss **+0.0000468** (slightly worse).
- Per-fold: 2024-25 ΔBrier **+0.0000622** [−0.0003094, +0.0004303], β(`vd1`) **−0.0287**; 2025-26 ΔBrier **+0.0000274** [−0.0001287, +0.0001878], β **−0.0130**; 2026-27 ΔBrier **−0.0000056** [−0.0000604, +0.0000496], β **−0.0055**. All three fold coefficients are negative (opposite the pre-registered positive direction) and negligible; all CIs cross 0.
- Descriptive terciles (fixed thresholds; hit − mean market_p): low `<= −0.25` **−1.98 pp** (1,436 rows / 284 games), mid **−2.86 pp** (1,973 / 283), high `>= +0.25` **−0.84 pp** (1,510 / 282). Every bucket is overpriced; the high-venue-deviation bucket was least overpriced as pre-registered, but the difference is ~2 pp and not a tested endpoint. Within-tercile ΔBrier: low −0.0000579, mid +0.0000014, high +0.0001366.

### 2. Contracts — points (descriptive only, NOT in the Holm family)

Test **5,269 rows / 284 games** (usable 7,372 / 382; 2024-25 1,504/96; 2025-26 1,563/92; 2026-27 2,202/96): raw bookmaker Brier **0.2334283**, baseline **0.2333501**, challenger **0.2332218**; ΔBrier **−0.0001283** [−0.0004293, +0.0001543], raw p **0.3904**; Δ log loss **−0.0002617** (slightly better); β negative in all 3 folds (**−0.0398 / −0.0424 / −0.0610**), all negligible; fold ΔBrier −0.0001070 / −0.0003514 / +0.0000155. Descriptive terciles: low hit-minus-market **+0.69 pp**, mid **−2.39 pp**, high **−4.16 pp**.

### 3. Box SOG (standalone outcome; NOT a market edge)

Pooled test **111,805 rows / 3,169 games** (usable 153,787 rows / 4,406 games; 2024-25 46,253/1,312; 2025-26 46,328/1,312; 2026-27 19,224/545):

- Mean per-row Poisson log-likelihood gain (challenger − baseline) **+0.00000196** [95% CI **−0.00002970, +0.00003374**], raw p **0.9048**, **Holm p 1.000**.
- Per-fold β(`vd1`) **+0.00573 / +0.00285 / +0.00324**, IRR **1.0058 / 1.0029 / 1.0032** (positive sign in all 3 folds, pre-registered direction, but ~0.3–0.6% per +0.50 SOG/60, negligible). Fold ΔLL: 2024-25 −0.0000211 [−0.0000906, +0.0000453]; 2025-26 +0.0000095 [−0.0000252, +0.0000430]; 2026-27 +0.0000393 [−0.0000178, +0.0000945].

### 4. Box points (standalone outcome; two-sided, NOT a market edge)

Same test rows 111,805 / 3,169: mean per-row LL gain **−0.00000827** [**−0.00002528, +0.00000777**], raw p **0.3254**, **Holm p 0.9761**; β **+0.00158 / +0.00638 / +0.00154**, IRR **1.0016 / 1.0064 / 1.0015** (all negligible).

### Multiplicity

Family size 3: contracts SOG ΔBrier p 0.6820 (Holm 1.000); box SOG ΔLL p 0.9048 (Holm 1.000); box points ΔLL p 0.3254 (Holm 0.9761).

## What was promoted

**Nothing.** No model, blend, calibrator, feature, policy or production code was promoted or changed. The only market-priced test (contracts SOG) is null: ΔBrier +0.000026 with a CI crossing zero, coefficient of the wrong sign in all three folds, Holm p 1.00.

## Real-Kalshi / holdout counts

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS comparisons; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.

## What to do next

1. Wait for at least one full post-Dec-23 PT date to settle in `research/forward_tracker/results.jsonl` (file mtime was still 2026-12-25 10:12 PT with only 3 Dec 25 PT settled sides from one SAS@NYK game). Once it does, run the round 510 frozen zero-refit `engine/shadow_fixes.py` increment on that new slice; do not rescore Dec 19–23.
2. The rounds 511–530 NHL factor series (17 factors: team traits, player finishing/process/accuracy/venue traits) is null against bookmaker closing consensus. Prefer **real-Kalshi asks** for any next factor test; new player-level factors such as confirmed-lineup/teammate context need independently timed data not in the current parquet.
3. Treat the tiny positive box SOG sign (IRR ≈ 1.003–1.006 per +0.50 SOG/60) as no evidence of a persistent venue split after shrinkage; it is not evidence the closing market is beatable and must not be promoted.

Files: [PREREG.md](PREREG.md), [score_round530.py](score_round530.py), [result.json](result.json), [verify_round530.py](verify_round530.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_venue_split_sog_skater_fs_wf_2023_2026` (3 looks, round 530; sample closed).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL skater prior venue-specific SOG rate divergence (`venue_sog_dev`, prior up-to-20-game SOG/60 at the target venue minus overall prior SOG/60, shrunk with 240 pseudo-minutes, per +0.50 SOG/60) contrasts registered and 0 promotions; on 4,919 bookmaker-close SOG-contract test rows (284 games) adding `venue_sog_dev` to a calibrated market-logit baseline changed pooled Brier by +0.0000256 [95% CI −0.0000955, +0.0001530], Holm p 1.000 (raw bookmaker Brier 0.2446516, baseline 0.2443518, challenger 0.2443773; residual β per +0.50 SOG/60 −0.0287/−0.0130/−0.0055, opposite pre-registered direction, all CIs cross zero; descriptive tercile hit-minus-market low −1.98 pp, mid −2.86 pp, high −0.84 pp), while on 111,805 box skater-game test rows (3,169 games) it was null for SOG (+0.00000196 [−0.00002970, +0.00003374], Holm p 1.000; β +0.00573/+0.00285/+0.00324, IRR 1.0058/1.0029/1.0032) and null for points (−0.00000827 [−0.00002528, +0.00000777], Holm p 0.976; β +0.00158/+0.00638/+0.00154, IRR 1.0016/1.0064/1.0015); descriptive contracts points ΔBrier −0.0001283 [−0.0004293, +0.0001543]; 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
