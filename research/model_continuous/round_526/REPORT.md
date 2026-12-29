# Round 526 report — NHL skater individual finishing luck (`finish_luck`) full-season walk-forward test

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor"): a new prior-timed player-level factor, **individual finishing luck** (`finish_luck` = prior up-to-10-game shooting% minus prior up-to-40-game shooting%, both shrunk to 0.10 with 30 shots), on NHL skater points and SOG props (bookmaker-close proxy).
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

The **strong box-points signal is a standalone outcome association, not a price edge, and the price test is a null that leans worse.** On 108,257 box skater-game test rows (3,169 games) adding `finish_luck` to the prior-rate/TOI Poisson baseline gained **+0.001776 log-likelihood per row** (95% CI [0.001418, 0.002136], Holm p 4.5e-22), with the residual coefficient **negative in all 3 folds** (−0.1425/−0.1437/−0.1463, IRR 0.8671/0.8661/0.8639 per +5.0 pp finishing luck) — exactly the pre-registered regression-to-the-mean direction. But on the actual prop prices, the closing bookmaker market already absorbs this: on 5,250 bookmaker-close points contract test rows (284 games) adding `finish_luck` to a calibrated market-logit baseline changed pooled Brier by **+0.0001862** (95% CI [−0.0000104, +0.0003905], Holm p 0.1393; raw bookmaker Brier 0.233942, baseline 0.233893, challenger 0.234079) — slightly **worse**, with a residual β that flips sign across folds (+0.0311 in 2024-25, −0.0792 in 2025-26, −0.0306 in 2026-27). Two more reasons to discount the box result: (1) the box baseline `point_rate60_prior` is itself a shrunk prior points/60 built from the same box history, so the gain partly shows that the shrinkage under-weights recent finishing — not that sportsbooks misprice it; (2) `finish_luck` from goals-per-shot can reflect real changes in role/linemates/shot quality, so "luck" is only a hypothesis, and the 2024-25 contracts fold has the opposite sign. The panel is only 382 usable games / 284 test games and uses vig-free **bookmaker closing consensus**, not Kalshi asks; 0 real-Kalshi comparisons were scored.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). The December reliability refresh already exists; the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**.

The first half of priority queue (a), prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`, is **not scoreable this round**: a read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 ~16:15 PT (file mtime 10:12 PT) finds 30,802 rows / **30,437 unique settled tickers**; the only settled ticker sides with a ticker date after 2026-12-23 are **3 Dec 25 PT ticker-sides from one game** (`KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`, all `result=yes`, settled ~17:57–18:11 UTC Dec 25 — SAS@NYK early alt rungs). Three sides from one in-progress game cannot reopen the frozen shadow-fix evaluation; Dec 24 PT had no NBA/NHL/NCAAB slate; round 521 already scored the Dec 23 PT slice (2,116 exposed dedup pre-tip legs, 24 games); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap).

Chosen work is the Dec 16 standing-order primary: **full-season multi-season walk-forward factor test** of **individual finishing luck**:
- Strictly PRIOR construction from `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, 161,297 rows, 4,481 games, 2023-10-10..2026-12-15). Rows sorted by `(pid, start_dt, gid)`; all rolling sums use `shift(1)` inside each player group, so the target game's own result never enters its factor.
- `G10, SOG10` = sums over prior up-to-10 games; `G40, SOG40` = sums over prior up-to-40 games; `sh10 = (G10 + 30*0.10)/(SOG10 + 30)`, `shL = (G40 + 30*0.10)/(SOG40 + 30)`, `finish_luck = sh10 − shL`. Eligibility: ≥5 prior player-games and ≥5 SOG in the prior-10 window. Model variable `fl1 = (finish_luck − 0.0)/0.05` = per **+5.0 pp** finishing luck above the player's longer-run baseline.
- Pre-registered direction: **negative** residual coefficient on points over-probability (hot finishers regress, so their actual over-rate is below the calibrated market; cold finishers above); box expected points also decrease with `finish_luck`; **SOG is a specificity check with no directional prediction** (finishing luck is goal conversion per shot, not shot volume).
- New factor disclosure: absent from production NHL code (`models/v2/nhl/core.py`, `v3_features.py`), absent from `fs_nhl_eval.py` FEATURES, not tested in rounds 511–524 (all team traits). Prior exposure disclosed: an Oct 30 O2 small-screen `finishing_residual` in `NEGATIVE_RESULTS.md` (873 rows / 24 games / 3 dates, failed joint-loss gate, OFF; source files not in repo, not reused) and a method note in `research/library/FACTORS_NHL_EFFECTS.md` (E12–E14); fresh sample id `nhl_finish_luck_skater_fs_wf_2023_2026` (0 existing looks in `LOOK_LEDGER.jsonl`; 3 registered). Folds: train 2023-24 → test 2024-25; train 2023-24..2024-25 → test 2025-26; train 2023-24..2025-26 → test 2026-27. 2,000-draw game-cluster percentile bootstrap (seed 20261230); normal p from bootstrap SE; Holm across 3 looks.

## Results (all verified by `verify_round526.py`, 56/56 checks PASS)

### 1. Contracts — points (primary; NOT real Kalshi)

Pooled test **5,250 rows / 284 games** (2024-25 1,501/96; 2025-26 1,562/92; 2026-27 2,187/96; usable 7,362 rows / 382 games):

- Raw bookmaker `market_p` Brier **0.2339418**; calibrated market-only baseline **0.2338932**; challenger + `finish_luck` **0.2340793**.
- **ΔBrier (challenger − baseline) = +0.0001862**, 95% CI **[−0.0000104, +0.0003905]**, bootstrap SE 0.0001026, normal p **0.0696**, **Holm p 0.1393** (slightly worse; CI touches 0; Δ log loss **+0.0003980**, also worse).
- Per-fold ΔBrier: 2024-25 **+0.0002401** [+0.0000160, +0.0004520] (β `finish_luck` **+0.03106**); 2025-26 **+0.0003259** [−0.0002440, +0.0009340] (β **−0.07915**); 2026-27 **+0.0000493** [−0.0001170, +0.0002160] (β **−0.03063**).
- Residual β per +5.0 pp finishing luck: **+0.03106 / −0.07915 / −0.03063** — mixed sign; 2024-25 is opposite the pre-registered negative direction; not supported by the proper score (ΔBrier worse).
- Verdict: **no market edge** vs the closing bookmaker market; challenger slightly worse than the calibrated baseline, not distinguishable from noise.

### 2. Box points (secondary; outcomes, no price)

Player points (`y_points`), test **108,257 rows / 3,169 games** (2024-25 44,816/1,312; 2025-26 44,869/1,312; 2026-27 18,572/545; usable 149,588 / 4,406):

- Pooled mean per-row Poisson log-likelihood gain = **+0.0017761**, 95% CI **[0.0014178, 0.0021360]**, bootstrap SE 0.0001818, normal p **1.50e-22**, **Holm p 4.51e-22** (excludes 0; positive).
- Coefficients β(`finish_luck`), IRR: 2024-25 **−0.14254** (0.8671); 2025-26 **−0.14373** (0.8661); 2026-27 **−0.14631** (0.8639) — **negative in all 3 folds**, same sign as pre-registered; fold ΔLL/row: 2024-25 **+0.0016535** [+0.0011023, +0.0021710]; 2025-26 **+0.0018716** [+0.0013020, +0.0024049]; 2026-27 **+0.0018411** [+0.0010497, +0.0026795].
- Interpretation: +5.0 pp of recent finishing luck above a player's own longer-run rate predicts about **13% fewer future points** than the prior points-rate × TOI baseline, a substantial and stable standalone outcome association.

### 3. Box SOG (specificity check; outcomes, no price)

Shots on goal (`y_sog`), same test **108,257 rows / 3,169 games**:

- Pooled mean per-row Poisson log-likelihood gain = **+0.00001926**, 95% CI **[−0.00003243, +0.00007149]**, bootstrap SE 0.00002677, normal p **0.4717**, **Holm p 0.4717** (null).
- Coefficients β(`finish_luck`), IRR: **−0.01339** (0.9867); **−0.00969** (0.9904); **−0.01021** (0.9898) — small and every fold CI crosses 0. Specificity holds: finishing luck is about converting shots into goals, not taking more shots.

### Descriptive breakdowns (not used for the verdict)

- **Contracts SOG** (not in the registered Holm family): test 4,926 rows / 284 games (usable 6,572 / 382); raw bookmaker Brier **0.2446122**; baseline **0.2442956**; challenger **0.2443725**; ΔBrier **+0.0000770** [−0.0000999, +0.0002488], p 0.402; β **−0.07425 / −0.02124 / +0.02597** (mixed/sign flip).
- **Contracts points fixed `finish_luck` terciles** (hit vs mean market_p, hit−market_p, ΔBrier [CI]): cold ≤ −1 pp n=2,193 **46.15% vs 47.90%** (−1.76 pp, Δ +0.000400); mid n=1,464 **43.65% vs 44.76%** (−1.11 pp, Δ −0.0000318); hot ≥ +1 pp n=1,593 **39.92% vs 42.91%** (−2.99 pp, Δ +0.0000924). Descriptively the hot-finishing tercile is the most overpriced (negative hit-minus-market), consistent with a regression story, but the challenger only helps in the mid/hot cells and is worse overall.

## What this means

- Adding the prior-timed individual finishing-luck factor to a calibrated closing-market-logit baseline does **not** improve Brier on NHL points contracts in any meaningful sense (pooled ΔBrier +0.000186, Holm p 0.139; mixed-sign β; slightly worse log loss).
- The factor does carry a large, stable **standalone box-score** association for points (IRR ≈ 0.87 per +5.0 pp luck, all 3 folds, Holm p 4.5e-22) and is null for SOG as pre-registered. That outcome association is **not** a price edge: the closing bookmaker prop market already prices it (contracts points test worse, 0 real-Kalshi comparisons).
- Counts: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.** Historical full-season walk-forward rows scored: 5,250 points contract test rows (284 games), 4,926 SOG contract test rows (284 games; descriptive), 108,257 box points test rows (3,169 games), 108,257 box SOG test rows (3,169 games) across 3 chronological folds (2024-25, 2025-26, 2026-27). No overlap with the Dec 2–17 chalk_capture or Dec 19–23 forward-tracker real-Kalshi cohorts.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## What to do next

1. Do **not** rerun this factor on this panel; it is closed as a null against closing consensus. Do not promote the box-points association. If it is ever revisited, test a fixed `finish_luck`-adjusted expected-points term against **real Kalshi asks** on fresh, independently captured seasons — not another closing-consensus column — and keep the distinction between standalone outcome association and price edge explicit.
2. Wait for fresh **settled post-Dec-23 real-Kalshi prop dates** (Dec 25–28 PT; `log.jsonl` held 7,705 Dec 25 PT references at 16:06 PT but `results.jsonl` has only 3 settled Dec 25 ticker-sides from one SAS@NYK game and was last written 10:12 PT). Once at least one full new PT date settles, run the round 510 frozen zero-refit `engine/shadow_fixes.py` increment on that new slice.
3. The round 511–524 NHL team-trait series (13 factors), the round 525 NFL cross-market factor and this player-level finishing-luck factor are all null against bookmaker closing consensus. Prefer **real-Kalshi asks** for any next factor test; if the full-season panel must be used again, the remaining untested prior columns are situational (team travel/schedule) or CTK lineup features, and new player-level factors such as teammate opportunity need independently timed confirmed-lineup data.

Files: [PREREG.md](PREREG.md), [score_round526.py](score_round526.py), [result.json](result.json), [verify_round526.py](verify_round526.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nhl_finish_luck_skater_fs_wf_2023_2026` (3 looks, round 526; sample closed).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NHL skater individual finishing-luck (`finish_luck`, prior up-to-10 vs up-to-40-game shooting% shrunk to 0.10 with 30 shots, per +5.0 pp) contrasts registered and 0 promotions; on 5,250 bookmaker-close points-contract test rows (284 games) adding `finish_luck` to a calibrated market-logit baseline changed pooled Brier by +0.0001862 [95% CI −0.0000104, +0.0003905], Holm p 0.1393 (raw bookmaker Brier 0.233942, baseline 0.233893, challenger 0.234079; residual β per +5 pp mixed +0.03106/−0.07915/−0.03063), while on 108,257 box skater-game test rows (3,169 games) it gave a large stable standalone points association (+0.0017761 log-likelihood/row [0.001418, 0.002136], Holm p 4.51e-22; β −0.14254/−0.14373/−0.14631, IRR 0.8671/0.8661/0.8639, all 3 folds in the pre-registered direction) and was null for SOG (+0.00001926 [−0.00003243, +0.00007149], Holm p 0.4717; β −0.01339/−0.00969/−0.01021, IRR 0.9867/0.9904/0.9898), with descriptive SOG contracts ΔBrier +0.0000770 [−0.0000999, +0.0002488] and a hot-tercile hit-minus-market of −2.99 pp vs cold −1.76 pp; 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
