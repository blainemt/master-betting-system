# Round 523 report — NHL opponent prior-10-game PDO (`opp_pdo10`) full-season walk-forward test

**Date:** 2026-12-24 PT
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

This is a clean **null on the priced panel**, and the box-points coefficient runs the **wrong way**. On the only panel with prices (10,275 bookmaker-close prop-contract test rows, 284 games), adding `opp_pdo10` made pooled Brier slightly **worse**: **+0.00003751** [95% CI **−0.00003482, +0.00011241**], raw p 0.313, **Holm p 0.313**. The residual coefficient was **mixed in sign** and tiny (+0.003280, +0.001827, −0.005141 per +1 pp opponent PDO across the 3 folds), with no fold CI near significance, and both Brier and log loss were worse than the calibrated market baseline. On 99,694 box skater-game test rows (2,772 games), the points Poisson coefficient was **negative in all three folds** (−0.006198, −0.006649, −0.007209 per +1 pp `opp_pdo10`, IRR 0.9938 / 0.9934 / 0.9928), **opposite the pre-registered positive sign**; the pooled +0.00011643 log-likelihood/row gain [−0.00001961, +0.00027262], **Holm p 0.261**, only reflects fitting that opposite-sign negative relation and still crosses zero. Box SOG was slightly worse and null (−0.00002475 [−0.00005269, +0.00000297], Holm p 0.261; IRR 0.9990 / 0.9990 / 1.0005). Mechanistically, PDO mean reversion is public and already priced into closing team and prop markets; opponent prior-10 PDO is a noisy team trait shared by every skater in a game, and high opponent PDO also tracks opponent quality/goaltending that the closing market already prices. Prices are vig-free **bookmaker closing consensus**, not Kalshi asks, and 0 real-Kalshi comparisons were scored. This is the twelfth full-season factor test in rounds 511–520, 522 and 523 with no market edge on this panel.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). The December reliability refresh already exists; the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**.

The first half of priority queue (a), prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`, is **not scoreable this round**: round 521 already scored the fresh Dec 23, 2026 PT slice (2,116 exposed dedup pre-tip legs, 24 games; 0 overlap with MR-60 Dec 3–18 and round 510 Dec 19–22). A read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-24 10:28 AM PT found **30,434 unique settled tickers**, max settled ticker date **2026-12-23** (2,108 settled tickers on Dec 23), and **0 settled tickers with ticker date after 2026-12-23**. Rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap), so it was not rescored.

Chosen work is the Dec 16 standing-order primary: **full-season multi-season walk-forward factor test** of **opponent prior-10-game PDO, `opp_pdo10`** — the opponent's shooting percentage plus save percentage over its previous up-to-10 games (minimum 5 prior games), minus 1.000, strictly **PRIOR** clock, mirrored to the opponent in `fs_nhl_*`. Variable `op1 = 100.0 * opp_pdo10` (per **+1 pp** above 0; contracts raw mean 0.00117 / SD 0.03294, box mean 0.00012 / SD 0.03149). Pre-registered direction: **positive** (high opponent PDO mean-reverts → opponent save%/shooting falls → target skaters score more). Novelty: absent from `engine/*.py` production code, `fs_nhl_eval.py` FEATURES, `fs_gbdt_nhl.py` FEATS and `LOOK_LEDGER.jsonl` (0 prior looks); prior-exposure disclosure in PREREG: appears as one of dozens of covariates in five small exposed Dec-2026 research GBDT feature lists (same profile as own `pdo10` in round 511); no isolated OOS skater-prop price test exists. Round 511 tested the **own-team** `pdo10`, not the opponent mirror. Folds: train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27. Models: contracts logistic `y ~ 1 + logit(market_p) + is_sog` (+ `op1`); box Poisson GLM with prior-rate × TOI offset (+ `op1`). 2,000-draw game-cluster percentile bootstrap (seed 20261227); 3 looks registered under sample `nhl_opp_pdo10_skater_fs_wf_2023_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (existing 0, planned 3).

## Results (all verified by `verify_round523.py`, 52/52 checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates):

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238392**; challenger + `op1` **0.238430**.
- **ΔBrier (challenger − baseline) = +0.00003751**, 95% CI **[−0.00003482, +0.00011241]**, bootstrap SE 0.00003720, normal p **0.31326**, **Holm p 0.31326** (CI crosses 0; Δ log loss **+0.00008785**, also worse).
- Per-fold ΔBrier: 2024-25 **+0.00000601** [−0.00011618, +0.00012735]; 2025-26 **+0.00004704** [−0.00002731, +0.00012506]; 2026-27 **+0.00005400** [−0.00008909, +0.00020066]. Every fold CI crosses 0.
- Residual β(`op1`) per +1 pp opponent PDO, log-odds on over: **+0.003280** (2024-25), **+0.001827** (2025-26), **−0.005141** (2026-27) — mixed sign, opposite the pre-registered positive sign in the final fold; not supported by the proper score (ΔBrier/ΔLL positive/worse).
- Descriptive by stat: points ΔBrier **+0.00008986** [−0.00002286, +0.00021012], n=5,317, p=0.121; SOG ΔBrier **−0.00001863** [−0.00010929, +0.00007146], n=4,958, p=0.681. Both CIs cross 0.
- Verdict: **no market edge** vs the closing bookmaker market; challenger slightly worse than the calibrated baseline, not distinguishable from noise.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,694** test rows / 2,772 games; 2024-25 47,135/1,312; 2025-26 47,231/1,312; 2026-27 5,328/148):

- Pooled mean per-row Poisson log-likelihood gain = **+0.00011643**, 95% CI **[−0.00001961, +0.00027262]**, bootstrap SE 0.00007443, normal p **0.11775**, **Holm p 0.26105** (CI crosses 0).
- Coefficients β(`op1`), IRR: 2024-25 **−0.006198** (0.99382); 2025-26 **−0.006649** (0.99337); 2026-27 **−0.007209** (0.99282) — negative in all 3 folds, **opposite the pre-registered positive sign**; ~−0.6% to −0.7% expected points per +1 pp opponent PDO. Fold ΔLL/row: 2024-25 **+0.000106** [−0.0000865, +0.0003188]; 2025-26 **+0.000155** [−0.0000508, +0.0003672]; 2026-27 **−0.000130** [−0.0008884, +0.0006310].

SOG (`y_sog`, same rows/games):

- Pooled mean per-row log-likelihood gain = **−0.00002475**, 95% CI **[−0.00005269, +0.00000297]**, bootstrap SE 0.00001446, normal p **0.08702**, **Holm p 0.26105** (slightly worse, crosses 0).
- Coefficients β(`op1`), IRR: **−0.001042** (0.99896); **−0.000966** (0.99903); **+0.000463** (1.00046). Fold ΔLL/row: 2024-25 **+0.0000059** [−0.0000370, +0.0000474]; 2025-26 **−0.0000563** [−0.0000991, −0.0000131]; 2026-27 **−0.0000162** [−0.0000685, +0.0000377].

## What this means

- Opponent prior-10-game PDO has **no detectable incremental value over the closing bookmaker prop market**, and the tiny box-points association runs the wrong way. Nothing here is promotable.
- Counts: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,694 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–23 forward-tracker real-Kalshi cohorts.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## What to do next

1. Do **not** rerun `opp_pdo10` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–23 real-Kalshi cohorts (0 newly settled dates since Dec 23).
2. Stop spending rounds on marginal team-context columns on the bookmaker-close proxy (rounds 511–523 produced no market edge; `opp_pdo10` was the last untested trait in the round-522 list besides `opp_en_ga`). Wait for a fresh **multi-date post-Dec-23 real-Kalshi prop weekend** (Dec 25–28 PT; `log.jsonl` already held 441 rows for tip date 2026-12-25 on Dec 24 morning) and then run the round 510 frozen zero-refit `engine/shadow_fixes.py` increment on that new settled slice, and use the real-Kalshi asks for any next factor test. Christmas Eve (Dec 24 PT) has 0 NBA/NHL/NCAAB slates, so no new settled prop cohort is expected until Dec 25–26.
3. `opp_en_ga` is the only remaining untested team trait in that series; if a future round must use the full-season panel while real-Kalshi prop data is thin, test it only on real Kalshi asks if any are available, and otherwise prefer a genuinely new non-team-context factor with a prior-timed feature.

Files: [PREREG.md](PREREG.md), [score_round523.py](score_round523.py), [result.json](result.json), [verify_round523.py](verify_round523.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_opp_pdo10_skater_fs_wf_2023_2026` (3 looks, round 523).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL opponent prior-10-game PDO (`opp_pdo10`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `opp_pdo10` to a calibrated market-logit baseline changed pooled Brier by +0.00003751 [95% CI −0.00003482, +0.00011241], Holm p 0.313 (raw bookmaker Brier 0.238629, baseline 0.238392, challenger 0.238430; residual β per +1 pp mixed +0.003280/+0.001827/−0.005141), while on 99,694 box skater-game test rows (2,772 games) it was null for points (mean log-likelihood gain +0.00011643 [−0.00001961, +0.00027262], Holm p 0.261; β negative in all 3 folds −0.006198/−0.006649/−0.007209, IRR 0.9938/0.9934/0.9928, opposite the pre-registered positive sign) and null/slightly worse for SOG (−0.00002475 [−0.00005269, +0.00000297], Holm p 0.261; β −0.001042/−0.000966/+0.000463, IRR 0.9990/0.9990/1.0005); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
