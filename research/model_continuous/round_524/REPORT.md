# Round 524 report — NHL opponent prior empty-net goals against (`opp_en_ga`) full-season walk-forward test

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed alternative "fresh full-season walk-forward or genuinely new factor").
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

The **only panel with prices is a null with the wrong sign**. On 10,275 bookmaker-close prop-contract test rows (284 games), adding `opp_en_ga` made pooled Brier slightly **worse**: **+0.00001939** [95% CI **−0.00003130, +0.00007169**], **Holm p 0.4648** (raw bookmaker Brier 0.238629, calibrated baseline 0.238413, challenger 0.238432; Δ log loss +0.00004062, also worse). The residual coefficient per +0.10 opponent empty-net goals against was **negative in all three folds** (−0.014770, −0.017784, −0.012382 log-odds) — **opposite the pre-registered positive sign** — and the per-fold ΔBrier intervals all cross 0. The one statistically strong hit is a **standalone box-score SOG association**, not a price test: pooled mean per-row Poisson log-likelihood gain **+0.00007505** [0.00005695, 0.00009406], **Holm p 1.15e-14**, positive in all three folds (β +0.002456 / +0.003381 / +0.006369, IRR 1.0025 / 1.0034 / 1.0064). That box baseline has **no market price in it** — it is only an intercept on `log(prior SOG rate × prior TOI / 60)`. `opp_en_ga` is a shared team-level trait largely driven by how often the opponent trails late (team quality and score state), which closing team and prop markets already price; the contracts residual confirms the market absorbs it and then some. Box points was mixed-sign and crossed zero (Holm p 0.105), and its first fold was negative. Prices are vig-free **bookmaker closing consensus**, not Kalshi asks, and 0 real-Kalshi comparisons were scored. This is the thirteenth full-season factor test in rounds 511–520 and 522–524 with no market edge on this panel.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). The December reliability refresh already exists; the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**.

The first half of priority queue (a), prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`, is **not scoreable this round**: a read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 found 30,799 rows (30,423 finalized, 30,434 unique settled tickers), max settled ticker date **2026-12-23** (2,108 settled tickers on Dec 23), and **0 settled tickers with ticker date after 2026-12-23** (Dec 24 PT was Christmas Eve with no NBA/NHL/NCAAB slate; `log.jsonl` holds pre-tip rows for tip date 2026-12-25 only). Round 521 already scored the Dec 23 PT slice (2,116 exposed dedup pre-tip legs, 24 games; 0 overlap with MR-60 Dec 3–18 and round 510 Dec 19–22). Rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap), so it was not rescored.

Chosen work is the Dec 16 standing-order primary: **full-season multi-season walk-forward factor test** of **opponent prior empty-net goals against per game, `opp_en_ga`** — the opponent's EWMA (hl=20) prior empty-net goals conceded per game, strictly **PRIOR** clock, mirrored from own `en_ga` onto `opp_en_ga` in `fs_nhl_*`. Variable `oe1 = (opp_en_ga − 0.20) / 0.10` (per **+0.10 goals/game**; contracts raw mean 0.1948 / SD 0.1380, box mean 0.1999 / SD 0.1415). This was the last untested trait in the round 511–523 series; round 519 tested the target team's own empty-net goals **for** (`en_gf`), not `en_ga` or the opponent mirror. Pre-registered direction: **positive** (frequently trailing/weak opponent concedes empty-netters → target skaters get lead-late and empty-net goal chances). Novelty: absent from `engine/*.py`, `fs_nhl_eval.py` FEATURES, `fs_gbdt_nhl.py` FEATS and `LOOK_LEDGER.jsonl` (0 prior looks); prior-exposure disclosure in PREREG: appears as one of dozens of covariates in two small exposed Dec-2026 research feature lists (`ext007_build_panel.py`, `fbq149_cross_sport_efron_npmle_nfl_nhl.py`), same profile as `pdo10` / `opp_pdo10`; no isolated OOS skater-prop price test exists. Folds: train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27. Models: contracts logistic `y ~ 1 + logit(market_p) + is_sog` (+ `oe1`); box Poisson GLM with prior-rate × TOI offset (+ `oe1`). 2,000-draw game-cluster percentile bootstrap (seed 20261228); 3 looks registered under sample `nhl_opp_en_ga_skater_fs_wf_2023_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (existing 0, planned 3).

## Results (all verified by `verify_round524.py`, 52/52 checks PASS)

### 1. Contract panel vs bookmaker closing consensus (primary; NOT real Kalshi)

Pooled test **10,275 rows / 284 games** (2024-25 3,035/96; 2025-26 3,093/92; 2026-27 4,147/96, 14 dates; usable rows 14,235 / 387 games):

- Raw bookmaker `market_p` Brier **0.238629**; calibrated market-only baseline **0.238413**; challenger + `oe1` **0.238432**.
- **ΔBrier (challenger − baseline) = +0.00001939**, 95% CI **[−0.00003130, +0.00007169]**, bootstrap SE 0.00002653, normal p **0.46481**, **Holm p 0.46481** (CI crosses 0; Δ log loss **+0.00004062**, also worse).
- Per-fold ΔBrier: 2024-25 **−0.00004584** [−0.00015696, +0.00006373]; 2025-26 **+0.00008099** [−0.00003166, +0.00019922]; 2026-27 **+0.00002120** [−0.00003070, +0.00007338]. Every fold CI crosses 0.
- Residual β(`oe1`) per +0.10 opponent EN goals against, log-odds on over: **−0.014770** (2024-25), **−0.017784** (2025-26), **−0.012382** (2026-27) — negative in all 3 folds, **opposite the pre-registered positive sign**; not supported by the proper score (ΔBrier/ΔLL positive/worse).
- Descriptive by stat: points ΔBrier **+0.00002974** [−0.00004573, +0.00010540], n=5,317, p=0.435; SOG ΔBrier **+0.00000830** [−0.00005857, +0.00007339], n=4,958, p=0.805. Both CIs cross 0.
- Verdict: **no market edge** vs the closing bookmaker market; challenger slightly worse than the calibrated baseline, not distinguishable from noise.

### 2. Box-score panel (secondary; outcomes, no price)

Player points (`y_points`, n=**99,766** test rows / 2,772 games; 2024-25 47,207/1,312; 2025-26 47,231/1,312; 2026-27 5,328/148):

- Pooled mean per-row Poisson log-likelihood gain = **+0.000008377**, 95% CI **[−0.0000003318, +0.000016687]**, bootstrap SE 0.0000043205, normal p **0.05251**, **Holm p 0.10502** (CI touches/crosses 0).
- Coefficients β(`oe1`), IRR: 2024-25 **−0.000982** (0.99902); 2025-26 **+0.001933** (1.00194); 2026-27 **+0.005842** (1.00586) — mixed sign (first fold negative); fold ΔLL/row: 2024-25 **−0.00000771** [−0.00001435, −0.00000154]; 2025-26 **+0.00002210** [+0.00000967, +0.00003444]; 2026-27 **+0.00002928** [−0.00007423, +0.00013161].

SOG (`y_sog`, same rows/games):

- Pooled mean per-row log-likelihood gain = **+0.00007505**, 95% CI **[0.00005695, 0.00009406]**, bootstrap SE 0.0000095489, normal p **3.85e-15**, **Holm p 1.15e-14** (excludes 0; positive).
- Coefficients β(`oe1`), IRR: **+0.002456** (1.00246); **+0.003381** (1.00339); **+0.006369** (1.00639) — positive in all 3 folds, same sign as pre-registered; fold ΔLL/row: 2024-25 **+0.00003162** [+0.00001062, +0.00005486]; 2025-26 **+0.00011497** [+0.00008633, +0.00014549]; 2026-27 **+0.00010603** [−0.00004168, +0.00024993].

## What this means

- `opp_en_ga` has a small but consistent **standalone** association with skater SOG against the own-prior-rate/TOI box baseline (+0.25% to +0.64% expected SOG per +0.10 opponent EN goals against), but **no incremental value over the closing bookmaker prop market**: the contracts residual coefficient is negative in all three folds and the proper score is worse than the calibrated baseline (ΔBrier +0.0000194, Holm p 0.465). Nothing here is promotable.
- Counts: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.** Historical full-season walk-forward rows scored: 10,275 contract-proxy rows (284 games) and 99,766 box skater-game rows (2,772 games) across 3 chronological folds. No overlap with the Dec 2–17 chalk_capture or Dec 19–23 forward-tracker real-Kalshi cohorts.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## What to do next

1. Do **not** rerun `opp_en_ga` on this bookmaker-consensus `fs_nhl_*` panel; this test closes the round 511–524 team-trait series (13 factors, 0 market edges). Do not rescore the Dec 19–23 real-Kalshi cohorts (0 newly settled dates since Dec 23).
2. Wait for fresh **settled post-Dec-23 real-Kalshi prop dates** (Dec 25–28 PT; `log.jsonl` already held 5,752 rows for tip date 2026-12-25 on Dec 25 morning). Once at least one new PT date settles, run the round 510 frozen zero-refit `engine/shadow_fixes.py` increment on that new slice, and prefer **real-Kalshi asks** for any next factor test rather than another team-context column on the bookmaker-close proxy.
3. If future rounds must use the full-season panel again while real-Kalshi props are thin, pick a **non-team-context prior-timed player/situational factor** (not another team trait from `fs_nhl_*`), and report any box-score signal separately from any price test so a standalone outcome association is never mistaken for an edge.

Files: [PREREG.md](PREREG.md), [score_round524.py](score_round524.py), [result.json](result.json), [verify_round524.py](verify_round524.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_opp_en_ga_skater_fs_wf_2023_2026` (3 looks, round 524).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL opponent prior empty-net goals against (`opp_en_ga`) contrasts registered and 0 promotions; on 10,275 bookmaker-close prop-contract test rows (284 games) adding `opp_en_ga` to a calibrated market-logit baseline changed pooled Brier by +0.00001939 [95% CI −0.00003130, +0.00007169], Holm p 0.465 (raw bookmaker Brier 0.238629, baseline 0.238413, challenger 0.238432; residual β per +0.10 negative in all 3 folds −0.014770/−0.017784/−0.012382, opposite the pre-registered positive sign), while on 99,766 box skater-game test rows (2,772 games) it was null/mixed for points (mean log-likelihood gain +0.000008377 [−0.0000003318, +0.000016687], Holm p 0.105; β −0.000982/+0.001933/+0.005842, IRR 0.9990/1.0019/1.0059) and a positive standalone association for SOG (+0.00007505 [0.00005695, 0.00009406], Holm p 1.15e-14; β +0.002456/+0.003381/+0.006369, IRR 1.0025/1.0034/1.0064) with no price edge; 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
