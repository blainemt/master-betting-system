# Round 530 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-25 PT
**Work item:** Priority queue (a) — full-season multi-season walk-forward factor test (Dec 16 standing order primary; 2026-12-22 PT HARD RULE allowed "fresh full-season walk-forward or genuinely new factor").

## Queue assignment

No OPEN `## CURRENT` item is scoreable with new data this round:
- CURRENT 9 stays OPEN / WAITING (unioned historical-tier ledger still missing).
- CURRENT 10 stays OPEN / WAITING (no newly established eligible live-clock capture; the daily reliability refresh already exists).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was not picked. P2 is DONE for paper replay and BLOCKED for production enable.
- **Prospective post-Dec-18 real-ask shadow validation is NOT scoreable this round.** A read-only scan of `research/forward_tracker/results.jsonl` at 2026-12-25 23:57 PT (file mtime 2026-12-25 10:12:54 PT) finds **30,437 unique settled tickers**, max settled ticker date **2026-12-25**; ticker dates after 2026-12-23 are **only the same 3 Dec 25 PT sides from one SAS@NYK game** (`KXNBAAST-26DEC25SASNYK-SASDHARPER2-2`, `KXNBAAST-26DEC25SASNYK-SASDHARPER2-4`, `KXNBAREB-26DEC25SASNYK-NYKJHART3-4`). The file has not updated since rounds 525–529. Round 521 already scored the Dec 23 PT slice (2,108 settled tickers on that date); rescoring Dec 19–23 would violate the 2026-12-22 HARD RULE (0 newly settled dates, ~100% leg overlap). It was not rescored.
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game).
- Round 450 CBB capture stays sealed (not reopened).
- Round 530 had no partial work (only PROMPT/freebuff files; no PREREG/REPORT/scripts).

## Factor (new construction; prior-timed player venue-specific SOG rate divergence)

**Player prior venue-specific SOG rate divergence (`venue_sog_dev`)** — strictly PRIOR within player groups from `research/freebuff_runs/fs_nhl_dataset.parquet` (box skater-games, 161,297 rows, 4,481 games, 2023-10-10..2026-12-15). The dataset carries current-game shots on goal `y_sog`, ice time `cur_toi` (minutes), and a `home` flag for every row.

- For each player, rows sorted by `start_dt` (tie-break `gid`). Only **strictly prior** games (`shift(1)` then rolling) enter the feature; the target game's own `y_sog`/`cur_toi`/outcome never enter it.
- Window = the player's last **up to 20** prior games. Let `sog_s`, `toi_s` = sums of `y_sog`, `cur_toi` over that window; `n_valid` = non-missing `y_sog` count, `n_rows` = window row count. Player's overall prior SOG rate is `r_all = 60 * sog_s / toi_s`.
- Venue-specific prior sums over the same last-**up to-20** prior games, restricted to prior games whose `home` flag **equals the target game's venue** (`home=1` → prior home games; `home=0` → prior away games): `vsog` = sum of `y_sog`, `vtoi` = sum of `cur_toi`, `vn` = count of prior venue games.
- **Eligibility** (else NaN): at least **5** prior games in the overall window; **no missing** `y_sog` among the prior games in the window (`n_valid == n_rows`); `toi_s >= 60.0` minutes; at least **2** prior games at the target venue (`vn >= 2`); and `vtoi >= 30.0` minutes at the target venue.
- Shrunk venue deviation (per 60 minutes): `venue_sog_dev = (60 * vsog − r_all * vtoi) / (vtoi + 240.0)`. This is the player's observed venue-specific SOG/60 minus their overall prior SOG/60, shrunk toward 0 with **240.0 pseudo-minutes**. Positive = the player has shot more per minute at the target venue than their overall prior rate.
- Model variable: `vd1 = venue_sog_dev / 0.50` = prior venue SOG-rate divergence **per +0.50 SOG/60** above the player's overall prior rate.

Panel preflight (feature-only, no outcome direction opened; read-only):
- Eligible box rows: **153,787 rows / 4,406 games** — 2023-24 41,982; 2024-25 46,253; 2025-26 46,328; 2026-27 19,224. Expected test rows **111,805** (2024-25 + 2025-26 + 2026-27).
- Feature distribution on eligible box rows: mean **0.0001**, SD **0.4227**, min −2.6912, p25 −0.2656, median −0.0010, p75 +0.2656, max +2.6155. Correlation with `sog_rate60_prior` **−0.005** (orthogonal to the baseline volume prior).
- **Contracts** usable rows (non-missing `y`, `market_p`, `venue_sog_dev`): **6,556 rows / 382 games / 298 dates** for `sog` (2023-24 1,637; 2024-25 1,521; 2025-26 1,525; 2026-27 1,873; expected test **4,919 rows / 284 games**), and **7,372 rows / 382 games / 298 dates** for `points` (2,103; 1,504; 1,563; 2,202; expected test **5,269 rows / 284 games**). All contract seasons are fully covered because the construct uses only `y_sog`/`cur_toi`/`home`, which are present on every row (including box-only 2026-27 rows).

Hypothesis: some players have persistent home/away SOG-rate differences. A shrunk prior venue-specific deviation measures any real venue trait without overfitting short venue samples. If venue splits persist, a player with a positive frozen venue deviation should shoot more per minute at the target venue than their overall prior rate (and their overall prior rate baseline) says; if the closing prop market under-adjusts for player-specific venue splits, over-probability at the current venue rises with `vd1` above what `market_p` implies. This is distinct from the model's `home` main effect (a league-wide home boost), from round 527's team travel load, and from round 529's shot accuracy (`sog/iff`).

Pre-registered direction:
- **Contracts SOG over-probability (primary, priced): positive** residual coefficient on `vd1` (per +0.50 SOG/60 venue divergence, actual over-rate is HIGHER than the calibrated closing-market baseline implies if venue splits persist and the market under-prices them; challenger ΔBrier expected negative = better).
- **Box SOG: positive** `vd1` coefficient beyond the offset `log(sog_rate60_prior * toi_prior / 60)` (venue split persists after shrinkage); positive ΔLL = challenger better.
- **Box points: two-sided** (no directional prediction; points is a downstream outcome).
- Contracts points is evaluated as a **descriptive specificity check only** (not in the registered Holm family).

Novelty / prior-look disclosure:
- The rolling prior venue-specific SOG-rate deviation construct `venue_sog_dev` is **new**: it does not appear in `fs_nhl_eval.py` FEATURES, `fs_gbdt_nhl.py` FEATS, serving models (`models/v2/nhl`, `models/v3`, `engine/`), rounds 511–529 (`pdo10, pull_secs, pens_drawn, fo_pct, close_tot, ppg_for, shot_minus_goal, opp_ppg_against, en_gf, comeback, opp_pull_secs, opp_pdo10, opp_en_ga, finish_luck, travel7, oi_cf_share, shot_acc_prior`), round 525 (NFL `ypr1`), or the `models/nhl_situ` player-prop P-list (rink_sog, oz_share, miss_toi, ref_rate×pp_share, o_block_rate, o_goalie_b2b, impl_vs_form, pp_promo, bottom_share, divisional, travel flag). The model only carries a league-wide `home` main effect.
- Prior exposure disclosed: an Oct 21 2026 exploratory "home_away" player-prop feature sweep in `research/NEGATIVE_RESULTS.md` (existing-feature pseudo-line covariance on an older panel) rejected NHL SOG `home_away:incremental` (n=41,249, p=0.169) and `home_away:residual` (n=47,224, p=0.721), and marked NHL points `home_away:incremental` (p=0.0025, BH discovery only, "unconfirmed") and `residual` (p=0.236) rejected/unconfirmed. That sweep tested a generic home/away indicator, not a player-level shrunk venue-specific prior SOG-rate deviation, and never scored this construct on the closing-market walk-forward panel.
- No sample exists in `research/model_continuous/LOOK_LEDGER.jsonl` under the new sample id below (`check_planned_looks` reports existing 0, planned 3, remaining 3; grep `venue` returns 0 rows).

Strongest pre-registered counterargument: player home/away split differences are mostly small-sample noise (shrunk SD 0.42 SOG/60, roughly one third of the typical player's prior SOG rate), the closing prop market already prices the venue and the player's scoring role, and a league-wide home effect is standard bookmaker practice. Any residual venue signal is tiny and likely attenuates toward zero; a null priced result is the expected outcome. The panel uses vig-free **bookmaker closing consensus** (`market_p`), not Kalshi asks, and 0 real-Kalshi comparisons are scored.

## Data (read-only parquet)

- `research/freebuff_runs/fs_nhl_dataset.parquet` (161,297 box skater-game rows, 4,481 games, seasons 2023-24..2026-27 through 2026-12-15; `y_goals`, `y_sog`, `y_points`, `toi_prior`, `cur_toi`, `point_rate60_prior`, `sog_rate60_prior`, `home`, `start_dt`).
- `research/freebuff_runs/fs_nhl_contracts_features.parquet` (14,298 rows; `player_points`, `player_shots_on_goal`; `y=1` iff over hit; `market_p` = bookmaker closing over probability; `modal` marks the main line).

## Fixed folds (strictly chronological; no test outcome enters any fit, sign or threshold)

- train 2023-24 → test 2024-25
- train 2023-24..2024-25 → test 2025-26
- train 2023-24..2025-26 → test 2026-27

## Models (fitted per fold on training seasons only)

- **Contracts SOG (primary priced look):** logistic `y ~ 1 + logit(market_p)` (baseline) vs challenger `+ vd1`, on all eligible `player_shots_on_goal` contract rows (modal and alt lines). Report the residual `vd1` coefficient (log-odds per +0.50 SOG/60 venue divergence) per fold.
- **Box SOG:** Poisson GLM with offset `log(sog_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `vd1`.
- **Box points:** Poisson GLM with offset `log(point_rate60_prior * toi_prior / 60)`; baseline intercept; challenger adds `vd1`.
- Contracts points uses the same logistic contrast, descriptive only.

## Endpoints, inference, multiplicity, decision

Three pre-registered looks (family size 3; Holm):
1. `contracts_sog_dBrier_vs_cal_market` — pooled test ΔBrier (challenger − baseline) on eligible SOG contract rows across the 3 test folds; negative = challenger better.
2. `box_sog_dLL_per_row` — pooled test mean per-row Poisson log-likelihood gain (challenger − baseline) on box SOG; positive = challenger better.
3. `box_points_dLL_per_row` — same for box points; positive = challenger better.

Inference: 2,000-draw game-cluster percentile bootstrap (seed 20261234); normal-approximation p from bootstrap SE; Holm across the 3 looks. Per-fold, contracts-points, and any fixed-threshold descriptives (low `venue_sog_dev <= -0.25`, mid, high `>= 0.25`) are descriptive and not used for the verdict.

**Decision rule:** no promotion of any model, blend or production code regardless of a box-score or panel signal; a market edge requires a negative contracts-SOG ΔBrier with a 95% CI excluding 0 at Holm p ≤ 0.05 (and a positive residual `vd1` coefficient in the pre-registered direction) and still needs a real-Kalshi OOS test separate from this bookmaker-close panel. Exposed diagnostic only.

## Counts expected

0 newly scored real-Kalshi comparisons; 0 exposed real-Kalshi legs; 0 qualifying November 29 held-out OOS; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.
