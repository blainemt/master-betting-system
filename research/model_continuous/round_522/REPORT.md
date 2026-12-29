# Round 522 report — NHL opponent goalie-pull aggressiveness (`opp_pull_secs`) full-season walk-forward test

**Date:** 2026-12-24 PT
**Work item:** Priority queue (a) top item — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

This is a clean **null on the priced panel** with a **borderline worse** box outcome-only signal, not an edge. On the only panel with prices (10,275 bookmaker-close prop-contract test rows, 284 games), adding `opp_pull_secs` made pooled Brier slightly **worse**: **+0.00002967** [95% CI **−0.00003720, +0.00010105**], raw p 0.383, **Holm p 0.767**. The residual coefficient was **negative in all three folds** (−0.01905, −0.01530, −0.00995 per +10 seconds), **opposite the pre-registered positive sign**, and both Brier and log loss were worse than the calibrated market baseline. The box-points look is nominally "significant" (**Holm p 0.0328**) only because it is **negative — challenger worse** (−0.00003163 log-likelihood/row [−0.00005657, −0.00000777]); the coefficient is tiny (−0.005227 per +10 s, IRR 0.9948, i.e. ~0.5% per +10 s and ~0.7% at 1 SD = 15 s) and **flips positive** in the 2026-27 fold (+0.003599), with 2,772 game clusters that turn a practically negligible effect into a nominal p-value. Box SOG is flat null (+0.000000099 [−0.00000451, +0.00000474], Holm p 0.967). Mechanistically, `opp_pull_secs` is the **opponent's** own empty-net time; opponents that pull often are usually trailing (weak or close-game teams), so the negative points tilt is most likely team-quality/game-script confounding already reflected in the closing market, not a durable effect. Prices are vig-free **bookmaker closing consensus**, not Kalshi asks, and 0 real-Kalshi comparisons were scored. This is the eleventh full-season factor test in rounds 511–520 and 522 with no market edge on this panel.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/14/15/19 and P1–P6 are DONE/BLOCKED; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). The December reliability refresh already exists; the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**.

The first half of priority queue (a), prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`, is **not scoreable this round**: round 521 already scored the fresh Dec 23, 2026 PT slice (2,116 exposed dedup pre-tip legs, 24 games; 0 overlap with MR-60 Dec 3–18 and round 510 Dec 19–22). A read-only scan of `research/forward_tracker/results.jsonl` found **0 settled tickers with ticker date after 2026-12-23** (Dec 23 = 2,108 settled tickers; post-Dec-23 = none), and `log.jsonl` holds 441 rows for tip date **2026-12-25** that are not yet settled. Rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap), so it was not rescored.

Chosen work is the Dec 16 standing-order primary: **full-season multi-season walk-forward factor test** of **opponent goalie-pull aggressiveness, `opp_pull_secs`** — the opponent's EWMA (hl=20) seconds per game with its own net empty while trailing in regulation P3 (excluding delayed-penalty pulls), strictly **PRIOR** clock, mirrored to the opponent in `fs_nhl_*`. Variable `op1 = (opp_pull_secs − 28.0) / 10.0` (per +10 s above the ~28 s panel mean; contracts mean 28.79, SD 15.41; box mean 27.15, SD 14.06). Pre-registered direction: **positive**. Novelty: absent from `engine/*.py`, `fs_nhl_eval.py` FEATURES, `fs_gbdt_nhl.py` FEATS and `LOOK_LEDGER.jsonl` (0 prior looks); round 512 tested the **own-team** `pull_secs`, not the opponent mirror. Folds: train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27. Models: contracts logistic `y ~ 1 + logit(market_p) + is_sog` (+ `op1`); box Poisson GLM with prior-rate × TOI offset (+ `op1`). 2,000-draw game-cluster percentile bootstrap (seed 20261226); 3 looks registered under sample `nhl_opp_pull_secs_skater_fs_wf_2023_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (existing 0, planned 3).

## Results (all verified by `verify_round522.py`, 52/52 checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates):

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238413**; challenger + `op1` **0.238443**.
- **ΔBrier (challenger − baseline) = +0.00002967**, 95% CI **[−0.00003720, +0.00010105]**, bootstrap SE 0.00003405, normal p **0.38349**, **Holm p 0.76697** (CI crosses 0; Δ log loss **+0.00005909**, also worse).
- Per-fold ΔBrier: 2024-25 **+0.00005215** [−0.00010424, +0.00021844]; 2025-26 **+0.00007915** [−0.00004975, +0.00019900]; 2026-27 **−0.00002368** [−0.00010194, +0.00004752]. Every fold CI crosses 0.
- Residual β(`op1`) per +10 s opponent pull, log-odds on over: **−0.01905** (2024-25), **−0.01530** (2025-26), **−0.00995** (2026-27) — negative in all 3 folds, **opposite the pre-registered positive sign**; small and not supported by the proper score (ΔBrier/ΔLL positive/worse).
- Descriptive by stat: points ΔBrier **+0.00004603** [−0.00005563, +0.00015383], n=5,317, p=0.393; SOG ΔBrier **+0.00001213** [−0.00007608, +0.00010668], n=4,958, p=0.792. Both CIs cross 0.
- Verdict: **no market edge** vs the closing bookmaker market; challenger slightly worse than the calibrated baseline, not distinguishable from noise.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,766** test rows / 2,772 games; 2024-25 47,207/1,312; 2025-26 47,231/1,312; 2026-27 5,328/148):

- Pooled mean per-row Poisson log-likelihood gain = **−0.00003163**, 95% CI **[−0.00005657, −0.00000777]**, bootstrap SE 0.00001243, normal p **0.01092**, **Holm p 0.03276** — **negative/worse**, opposite the pre-registered positive direction.
- Coefficients β(`op1`), IRR: 2024-25 **−0.005227** (0.99479); 2025-26 **−0.000683** (0.99932); 2026-27 **+0.003599** (1.00361). Fold ΔLL/row: 2024-25 **−0.00005205** [−0.00010140, −0.00000544]; 2025-26 **−0.00000800** [−0.00001321, −0.00000292]; 2026-27 **−0.00006014** [−0.00018425, +0.00006169].
- Magnitude is negligible in practice: ~−0.5% expected points per +10 s, ~−0.7% at 1 SD (15 s).

SOG (`y_sog`, same rows/games):

- Pooled mean per-row log-likelihood gain = **+0.0000000986**, 95% CI **[−0.00000451, +0.00000474]**, bootstrap SE 0.00000239, normal p **0.96710**, **Holm p 0.96710**.
- Coefficients β(`op1`), IRR: **+0.000459** (1.00046); **+0.000713** (1.00071); **+0.000847** (1.00085) — tiny positive in all folds. Fold ΔLL/row: 2024-25 **−0.000000548** [−0.00000548, +0.00000475]; 2025-26 **+0.00000126** [−0.00000628, +0.00000855]; 2026-27 **−0.00000443** [−0.00003392, +0.00002740]. Every fold CI crosses 0.

## What this means

- Opponent goalie-pull aggressiveness has **no detectable incremental value over the closing bookmaker prop market**, and the tiny box-points association runs the wrong way. Nothing here is promotable.
- Counts: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,766 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–23 forward-tracker real-Kalshi cohorts.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## What to do next

1. Do **not** rerun `opp_pull_secs` on this bookmaker-consensus `fs_nhl_*` panel; this test closes that lead. Do not rescore the Dec 19–23 real-Kalshi cohorts (0 newly settled dates since Dec 23).
2. Stop spending rounds on marginal team-context columns on the bookmaker-close proxy (rounds 511–520 and 522 produced no market edge). Wait for a fresh **multi-date post-Dec-23 real-Kalshi prop weekend** (Dec 25–28 PT; `log.jsonl` already holds 441 rows for tip date 2026-12-25) and then run the round 510 frozen zero-refit `engine/shadow_fixes.py` increment on that new settled slice, and use the real-Kalshi asks for any next factor test.
3. `opp_pdo10` and `opp_en_ga` remain untested in this series; if a future round must use the full-season panel while real-Kalshi prop data is thin, test at most one of them, ideally on real Kalshi asks.

Files: [PREREG.md](PREREG.md), [score_round522.py](score_round522.py), [result.json](result.json), [verify_round522.py](verify_round522.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_opp_pull_secs_skater_fs_wf_2023_2026` (3 looks, round 522).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL opponent goalie-pull aggressiveness (`opp_pull_secs`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `opp_pull_secs` to a calibrated market-logit baseline changed pooled Brier by +0.00002967 [95% CI −0.00003720, +0.00010105], Holm p 0.767 (raw bookmaker Brier 0.238629, baseline 0.238413, challenger 0.238443; residual β per +10 s negative in all 3 folds −0.01905/−0.01530/−0.00995, opposite the pre-registered positive sign), while on 99,766 box skater-game test rows (2,772 games) it was significantly worse for points (−0.00003163 log-likelihood/row [−0.00005657, −0.00000777], Holm p 0.0328; β −0.005227/−0.000683/+0.003599, IRR 0.9948/0.9993/1.0036) and null for SOG (+0.000000099 [−0.00000451, +0.00000474], Holm p 0.967; β +0.000459/+0.000713/+0.000847, IRR 1.0005/1.0007/1.0008); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
