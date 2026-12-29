# Round 525 report — NFL implied yards-per-reception cross-market factor (`ypr1`, Scout #217) full-season walk-forward test

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor") on the OPEN Scout hypothesis #217 (`NFL-REC-FLOOR-LOW-YARDS-PER-CATCH`, IDEA_QUEUE lines 1985–1990).
**Status:** PARTIAL — 3 new full-season walk-forward contrasts registered, **0 promotions**.

## Strongest counterargument to this result (lead)

The **null is on the bookmaker closing consensus, not on Scout's claim, and the linear all-lines test may dilute a floor-only effect.** Scout #217 measured a hit-minus-*negative-binomial-model* gap on reception floors (p 0.80–0.95), biggest on 1.5–2.5 catch lines, not a walk-forward residual against closing consensus `market_p`. In this test the closing market already prices the implied-YPR information: on 6,621 receptions test rows (388 games) adding `ypr1` made pooled Brier slightly **worse** (+0.0000526, 95% CI [−0.0001663, +0.0002642], Holm p 1.000), and the pooled coefficient is only +0.015/+0.017 log-odds per +1 ypr in the two folds (positive, the pre-registered direction, but tiny). One honest positive note for Scout: the coefficient sign is correct in both folds, and the main-line low-YPR tercile shows challenger slightly better (ΔBrier −0.000154 [−0.000312, −0.0000025]), but the high-YPR tercile is slightly worse (+0.000223 [+0.000024, +0.000442]) — the **opposite** of "only low-YPR is mispriced" — and all three terciles have realized over rates below the market price (low −1.14 pp, mid −0.66 pp, high −2.14 pp). The test is also small: only two multi-season folds (2023→2024, 2023–24→2025; no 2026-27 NFL prop outcomes/prices on disk) and a pooled 95% CI half-width of about ±0.000215 Brier, so a localized 0.5–1 pp effect on low-line floors could be missed. The closing prices are vig-free **bookmaker consensus**, not Kalshi asks, and 0 real-Kalshi comparisons were scored.

## What was tried

Queue assignment in [PREREG.md](PREREG.md): no OPEN `## CURRENT` item is scoreable with new data (CURRENT 9 waits on the unioned ledger; CURRENT 10 waits on a live-clock capture; CURRENT 4/5/6/8/13/14/15/19 and P1–P6 are DONE, BLOCKED or time-gated; P1 is locked BLOCKED and was not picked; round 450 CBB capture stays sealed). The December reliability refresh already exists; the frozen live-clock paper test stays WAITING; the November 29 holdout adds **0 qualifying held-out OOS**.

The first half of priority queue (a), prospective post-Dec-18 real-ask shadow validation of `engine/shadow_fixes.py`, is **not scoreable this round**: a read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 ~11:55 PT finds 30,802 settled tickers; the only settled ticker sides with a ticker date after 2026-12-23 are **3 Dec 25 PT ticker-sides from one game** (`KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`, all `result=yes`, settled ~17:57–18:11 UTC Dec 25 — SAS@NYK early alt rungs). Three sides from one in-progress game cannot reopen the frozen shadow-fix evaluation; Dec 24 PT had no NBA/NHL/NCAAB slate; round 521 already scored the Dec 23 PT slice (2,116 exposed dedup pre-tip legs, 24 games); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap).

Chosen work is the Dec 16 standing-order primary: **full-season multi-season walk-forward factor test** of the **implied yards-per-reception cross-market factor (`ypr1`)** from the same player-game's pregame **closing main lines**: `ypr_pg = modal main line of player_reception_yds / modal main line of player_receptions`, variable `ypr1 = (ypr_pg − 9.50) / 1.00` (per +1.0 implied yard/reception; panel raw mean 9.59, SD 2.96, range 1.0–21.0; fixed terciles ≤8.6 / 11.4). This is the OPEN queue lead from Web Research Scout #217 (`research/scout/FINDINGS.md` 2026-12-08): low-YPR receivers' reception floors hit under price, mostly backs/checkdown roles. Pre-registered direction: **positive** residual coefficient per +1 ypr on receptions over-probability (low YPR → lower actual over-rate relative to close). Fresh panel for model_continuous: `research/freebuff_runs/fs_nfl_contracts_features.parquet` (41,038 rows, seasons 2023–2025; `market_p` = bookmaker closing over probability; 36,200 rows / 6,389 player-games have the cross-market ratio). Folds: train 2023 → test 2024; train 2023+2024 → test 2025 (zero gid overlap asserted in script and verify). Models: logistic `y ~ 1 + logit(market_p) + is_wr + is_te + is_rb + line` vs challenger + `ypr1`. 2,000-draw game-cluster percentile bootstrap (seed 20261229); 3 looks registered under sample `nfl_rec_floor_ypr_fs_wf_2023_2025` in `research/model_continuous/LOOK_LEDGER.jsonl` (existing 0, planned 3).

## Results (all verified by `verify_round525.py`, 75/75 checks PASS)

### 1. Receptions market — pooled all contract rows (primary; NOT real Kalshi)

Pooled test **6,621 rows / 388 games** (2024: 3,656/193; 2025: 2,965/195; usable 9,771 / 561):

- Raw bookmaker `market_p` Brier **0.236097**; calibrated market-only baseline **0.237310**; challenger + `ypr1` **0.237363**.
- **ΔBrier (challenger − baseline) = +0.0000526**, 95% CI **[−0.0001663, +0.0002642]**, bootstrap SE 0.0001096, normal p **0.6312**, **Holm p 1.000** (CI crosses 0; slightly worse).
- Per-fold ΔBrier: 2024 **−0.0000595** [−0.0002920, +0.0001668] (β `ypr1` **+0.01514**); 2025 **+0.0001908** [−0.0001691, +0.0005583] (β **+0.01734**). Both fold CIs cross 0.
- Residual β(`ypr1`) per +1.0 implied ypr: **+0.01514** (2024), **+0.01734** (2025) — positive in both folds, **same sign as pre-registered**, magnitude negligible (~0.15 log-odds per +10 ypr) and not supported by the proper score (ΔBrier worse).
- Verdict: **no market edge** vs the closing bookmaker market; challenger slightly worse than the calibrated baseline, not distinguishable from noise.

### 2. Receptions market — main-line rows only (secondary)

Pooled test **4,506 rows / 388 games** (2024: 2,151/193; 2025: 2,355/195; usable 6,389 / 561):

- Raw bookmaker Brier **0.243712**; baseline **0.245084**; challenger **0.245112**.
- **ΔBrier = +0.0000284**, 95% CI **[−0.0000660, +0.0001281]**, SE 0.0000501, normal p **0.5706**, **Holm p 1.000**.
- Per-fold: 2024 **+0.0000373** [−0.0001681, +0.0002398] (β +0.01608); 2025 **+0.0000203** [−0.0000111, +0.0000512] (β +0.00170).

### 3. Receiving-yards market — pooled (specificity check; no pre-registered sign)

Pooled test **14,272 rows / 388 games** (2024: 6,568/193; 2025: 7,704/195; usable 20,498 / 561):

- Raw bookmaker Brier **0.247667**; baseline **0.248250**; challenger **0.248284**.
- **ΔBrier = +0.0000341**, 95% CI **[−0.0000634, +0.0001307]**, SE 0.0000495, normal p **0.4910**, **Holm p 1.000**.
- Per-fold: 2024 **+0.0000806** [−0.0001265, +0.0002972] (β +0.01266); 2025 **−0.0000056** [−0.0000559, +0.0000447] (β −0.00249).

### Descriptive breakdowns (not used for the verdict)

- **Receptions pooled by position** (ΔBrier [CI]): WR n=3,586 **+0.000149** [−0.000181, +0.000480]; TE n=1,519 **+0.0000987** [−0.000260, +0.000459]; RB n=1,508 **−0.000224** [−0.000573, +0.000090]. No position shows a beneficial effect outside noise.
- **Fixed YPR terciles, receptions pooled** (hit vs mean market_p, hit−market_p, ΔBrier [CI]): low ≤8.6 n=2,248 **45.55% vs 46.69%** (−1.14 pp, Δ −0.000241 [−0.000597, +0.000120]); mid n=2,220 **47.52% vs 48.18%** (−0.66 pp, Δ −0.0000068); high ≥11.4 n=2,153 **47.61% vs 49.75%** (−2.14 pp, Δ +0.000420 [−0.0000003, +0.000824]). Main-line only: low n=1,730 −1.62 pp (Δ −0.000154 [−0.000312, −0.0000025]); mid n=1,458 −1.71 pp (Δ +0.0000689); high n=1,318 −2.51 pp (Δ +0.000223 [+0.000024, +0.000442]). **The Scout pattern (low-YPR overpriced, deep threats fair) does not appear in these terciles**: the high-YPR tercile has the largest realized-minus-market gap.
- **Conditioning addendum** (recorded in PREREG after the single registered run): the registered baseline with intercept + three mutually exclusive position dummies is exactly collinear (Newton lands on ±23 offsetting coefficients; probabilities finite). A full-rank recoding (WR/TE dummies, RB/other reference) as a robustness check gives the same verdict: receptions pooled ΔBrier **+0.0000470** [−0.0001642, +0.0002531] p 0.659 (β +0.01436/+0.01699); main-line **+0.0000185** [−0.0000646, +0.0001035] p 0.666; rec-yds **+0.0000317** [−0.0000648, +0.0001266] p 0.512.

## What this means

- Adding the same-game implied yards-per-reception line ratio to a calibrated closing-market-logit baseline does **not** improve Brier on NFL receptions or receiving-yards props in either multi-season fold. The residual coefficient has Scout's predicted sign in both receptions folds but its magnitude is negligible (~0.15 log-odds per +10 ypr) and the proper score is slightly worse; all CIs cross zero and every Holm p is 1.000.
- Counts: **0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots in 0 games; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.** Historical full-season walk-forward rows scored: 6,621 receptions pooled test rows (388 games), 4,506 receptions main-line rows (388 games) and 14,272 receiving-yards rows (388 games) across 2 chronological folds (2024, 2025). No overlap with the Dec 2–17 chalk_capture or Dec 19–23 forward-tracker real-Kalshi cohorts.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## What to do next

1. Do **not** rerun this factor on this panel. Scout #217's floor-specific claim is now closed as null against the closing consensus; if it is ever revisited, test a floor-only (p 0.80–0.95 alt-rung) interaction with a proper rung selection, which this all-lines linear test does not isolate.
2. Wait for fresh **settled post-Dec-23 real-Kalshi prop dates** (Dec 25–28 PT; the Dec 25 tracker log already holds 6,877 pre-tip rows / 714 tickers, and 3 early SAS@NYK sides have settled). Once at least one full new PT date settles, run the round 510 frozen zero-refit `engine/shadow_fixes.py` increment on that new slice.
3. The round 511–524 NHL team-trait series (13 factors) and this NFL cross-market factor are all null against bookmaker closing consensus. Prefer **real-Kalshi asks** for any next factor test rather than another single column on a closing-consensus proxy; if the panels are used again, prefer a factor that is genuinely new on disk (not a derived trend of production model inputs) and report any box-score/standalone signal separately from the price test.

Files: [PREREG.md](PREREG.md), [score_round525.py](score_round525.py), [result.json](result.json), [verify_round525.py](verify_round525.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nfl_rec_floor_ypr_fs_wf_2023_2025` (3 looks, round 525; sample now closed).

VERDICT_SUMMARY: PARTIAL with 3 new full-season walk-forward NFL implied yards-per-reception (`ypr1`) contrasts registered and 0 promotions; on 6,621 bookmaker-close receptions test rows (388 games) adding `ypr1` to a calibrated market-logit baseline with position and line controls changed pooled Brier by +0.0000526 [95% CI −0.0001663, +0.0002642], Holm p 1.000 (raw bookmaker Brier 0.236097, baseline 0.237310, challenger 0.237363; residual β per +1 ypr positive in both folds +0.01514/+0.01734, same sign as pre-registered but negligible; full-rank robustness ΔBrier +0.0000470 [−0.0001642, +0.0002531]), receptive main-line only rows (4,506/388 games) ΔBrier +0.0000284 [−0.0000660, +0.0001281] Holm p 1.000, and receiving-yards test rows (14,272/388 games) ΔBrier +0.0000341 [−0.0000634, +0.0001307] Holm p 1.000, with tercile descriptives showing high-YPR rows most overpriced (−2.14 pp hit-minus-market vs low-YPR −1.14 pp, opposite the Scout pattern); 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
