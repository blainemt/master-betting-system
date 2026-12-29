# Round 525 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-25 PT (2026-12-25 UTC)
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor") on the OPEN Scout hypothesis #217 (`NFL-REC-FLOOR-LOW-YARDS-PER-CATCH`, IDEA_QUEUE lines 1985–1990).

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was not picked. P2 is DONE for paper replay and BLOCKED for production enable.
- **Prospective post-Dec-18 real-ask shadow validation is NOT scoreable this round.** A read-only scan of `research/forward_tracker/results.jsonl` + `log.jsonl` at 2026-12-25 ~11:55 PT finds 30,802 settled tickers; the only settled ticker sides with a ticker date after 2026-12-23 are **3 Dec 25 PT ticker-sides from one game** (SAS@NYK: `KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`, all `result=yes`, settled ~17:57–18:11 UTC Dec 25). Three early alt-rung sides in one in-progress game cannot reopen the frozen `engine/shadow_fixes.py` shadow evaluation; Dec 24 PT had no NBA/NHL/NCAAB slate; round 521 already scored the Dec 23 PT slice (2,116 exposed dedup legs, 24 games); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap).
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).
- Round 525 had no partial work.

## Open Scout lead being tested

`research/scout/FINDINGS.md` #217 (2026-12-08, own data, medium; `research/web_scout/scout217_nfl_ypr_rec_floor.py`; queue entry "2026-12-08 — NFL reception-floor cross-market role ... Status: OPEN, untested by round 484"):
> receptions floors of low yards-per-catch players (yds line / rec line about 7, mostly backs) hit about 1.8 pp under price vs about 0 for deeper targets at the same catch line, biggest on 1.5–2.5 catch lines; main receptions overs agree (−2.75 vs about −0.7).

Scout's number is a near-close exploratory result against a consensus negative-binomial model probability (`data/engine/quotes_nfl.pkl`, 2023–25), not a pre-registered walk-forward factor test against closing market prices, and Scout noted the simple RB flag might explain it.

## Factor (new construction; not a basic column)

**Implied yards per reception (`ypr1`)** from the same player-game's pregame closing main lines:
`ypr_pg = modal main line of player_reception_yds / modal main line of player_receptions`, taken from the `modal==True` rows of the same `(gid, pid)` in `fs_nfl_contracts_features.parquet` (closing bookmaker main lines; no outcomes). Model variable: `ypr1 = (ypr_pg − 9.50) / 1.00` = implied yards per reception in units of **+1.0 yard/reception** above 9.50 (full receptions panel raw mean 9.59, SD 2.96, range 1.0–21.0; terciles ≈ 8.6 / 11.4).

Hypothesis (Scout #217): low-YPR receivers (short-area/checkdown roles, mostly backs and tight ends) have lumpier, game-script-driven reception outcomes and their reception over-probabilities are over-priced relative to realized hits; deep threats (high YPR) are closer to fairly priced. Pre-registered direction: **positive** residual coefficient per +1.0 `ypr_pg` on receptions over-probability (low YPR → actual over-rate lower than the closing market implies; high YPR → actual over-rate at or above the closing market). Tested **beyond the reception line and position** (`is_wr`, `is_te`, `is_rb` controls), per the queue's suggested test. Directional prediction applies to looks 1–2 (receptions market); look 3 (receiving-yards market) has **no directional prediction** (two-sided exploratory specificity check).

Novelty / prior-look disclosure:
- The factor is a cross-market line ratio; it is not in `models/v2/nfl/core.py` (production NFL model uses own rolling stat histories, shares/WOPR/snap, opponent-by-position targets/yards allowed, game total/spread/implied total, dome, prior weather) and not in `research/freebuff_runs/fs_nfl_eval.py` feature lists (which use rolling player usage/rate columns, not the other market's main line).
- `ypr_pg` appears as one of the dimensions in Scout's own exploratory Dec-8 study (#217) and in the related Scout floor-calibration notes (#215/#216/#218/#219/#220). No pre-registered walk-forward factor test against closing consensus `market_p` exists (grep of `research/model_continuous/round_*/PREREG.md` and `REPORT.md`: 0 matches; `LOOK_LEDGER.jsonl` sample id below has 0 existing looks; `check_planned_looks` returns existing 0, planned 3, remaining 3).
- The full-season NFL contracts panel is shared with `research/freebuff_runs/fbq241` (physicality matchup blocks, NO EDGE), `fbq541` (NFL 4th-down/short-week, NO EDGE) and other freebuff_runs studies, but the factor, baseline contrast and sample ID are new. This is a new factor on the full-season walk-forward, not a re-score of an exposed Dec 2–17 slice.

Strongest pre-registered counterargument: the closing consensus price already reflects both main lines and position; a simple `is_rb` flag probably captures most of Scout's effect (Scout said so); and a cross-market ratio computed from closing lines is by construction stale-info-free, so the residual is likely ~0. The panel has only two multi-season folds (2023→2024, 2023–24→2025; no 2026-27 NFL prop outcomes/prices on disk), so power is limited (≈ 6,600 receptions test rows / ≈ 390 game clusters). Historical prices are vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks. A null result is the expected outcome.

## Data (read-only parquet)

`research/freebuff_runs/fs_nfl_contracts_features.parquet` (41,038 contract rows, seasons 2023/2024/2025; markets: `player_reception_yds` 21,145; `player_rush_yds` 10,105; `player_receptions` 9,788; `y=1` iff over hit; `market_p` = bookmaker closing over probability; `modal` marks the main line; `is_wr/is_te/is_rb` position flags).

Metadata-only preflight (no outcome direction opened):
- `player_receptions` rows with non-missing `y`, `market_p` in (0,1), `line`, and `ypr_pg`: **9,771** (2023: 3,150; 2024: 3,656; 2025: 2,965). Main-line-only (`modal==True`) rows: **6,389** (all main-line receptions rows match the modal reception line; 0 duplicate player-game modal rows).
- `player_reception_yds` rows with the same requirements: **20,498** (2023: 6,226; 2024: 6,568; 2025: 7,704).
- Position flags on receptions rows: WR 5,320; TE 2,195; RB 2,264 (9 rows unknown position → all flags 0).

## Fixed folds (strictly chronological; zero gid overlap; no test outcome enters any fit)

- train 2023 → test 2024
- train 2023+2024 → test 2025
(No third fold: the contracts panel ends at the 2025 season, 2026-01-04; 2026-27 NFL prop outcomes/prices are not on disk — documented unavailable, as in FBQ-241.)

## Models (pre-registered)

- **Baseline (both markets):** logistic `y ~ 1 + logit(market_p) + is_wr + is_te + is_rb + line`. Unpenalized MLE.
- **Challenger:** baseline + `ypr1` (per +1.0 implied yard/reception above 9.50).
- Descriptive only (not in the multiplicity family): baseline + `is_rb` alone already contains `is_rb`; we also fit `ypr1 + is_rb` vs `ypr1` to check whether the RB flag subsumes the ratio, and report fixed-tercile (low `ypr_pg` ≤ 8.6, mid, high ≥ 11.4) residual hit-minus-market means per fold.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `receptions_pooled_dBrier` — pooled test ΔBrier (challenger − baseline) on all eligible `player_receptions` rows (2024 + 2025 test folds); negative = challenger better.
2. `receptions_mainline_dBrier` — same on `modal==True` receptions rows only.
3. `rec_yds_pooled_dBrier` — same on all eligible `player_reception_yds` rows (specificity check; no pre-registered sign; negative = challenger better).

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261229); normal-approximation p from bootstrap SE; Holm across the 3 looks. Per-fold, per-position, and coefficient breakdowns are descriptive and not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score or panel signal; a market edge requires a negative receptions ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 (and a positive residual β matching the pre-registered direction) and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.

## Addendum (written after the single registered scoring run; numerical conditioning only)

The registered baseline `1 + logit(market_p) + is_wr + is_te + is_rb + line` has exact collinearity (the three mutually exclusive position dummies sum to 1 for 99.9% of rows), so the Newton fit lands on large offsetting intercept/position coefficients (≈ ±23) while the fitted probabilities and the ypr1 coefficient remain finite. Predictions and scores from that run are the registered looks (3 rows in `LOOK_LEDGER.jsonl`, sample `nfl_rec_floor_ypr_fs_wf_2023_2025`, now closed). A full-rank recoding (`1 + logit(market_p) + is_wr + is_te + line`, RB/other reference) was run as a **robustness check only, not a second registered look**: receptions pooled ΔBrier +0.0000470 [−0.0001642, +0.0002531] p 0.659 (β +0.01436 / +0.01699), receptions main-line ΔBrier +0.0000185, rec-yds pooled ΔBrier +0.0000317 (β +0.01232 / −0.00266). Same signs, same verdict. Verified in `verify_round525.py`.
