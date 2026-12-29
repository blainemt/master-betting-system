# Round 498 preregistration — Scout #354/#355 CBB cal_p vs Kalshi mid, near-tip shadow increment (Dec 14–16 PT)

Written 2026-12-17 ~01:15 PT, before any outcome aggregation for this cohort.

## Queue assignment

Checked in order:
- No OPEN `## CURRENT` item is scoreable with new data now. CURRENT 9 waits for the unioned historical-tier ledger; CURRENT 10 waits for an eligible live-clock capture (last frozen audit: 0 eligible snapshots in 0 games, 0 timed asks; the queue bars repeating that source scan until a new eligible capture exists); CURRENT 13 is under CURRENT 16's no-new-final gate; CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED or locked; CURRENT 15 is BLOCKED for full-window completion; CURRENT 19 is DONE (round 487, look-limit breach); P2 is DONE for paper replay and BLOCKED for production enable. Do not pick P1.
- Assigned checks for this date: the December 17 printed Model % reliability refresh already exists at `research/model_continuous/reliability_2026-11-29/2026-12-17_REFRESH.md` (written by round 497) and is not repeated. The frozen live-clock paper test stays WAITING at 0 snapshots / 0 timed asks and its source scan is not repeated. The November 29 holdout remains BLOCKED; this round adds **0 qualifying held-out OOS comparisons**. The round 450 frozen CBB M_all capture already took its first sealed look in round 497 (44 prospective comparisons); it is not re-scored and its other passes are not opened.
- Chosen work (queue priority 5, OPEN scout hypotheses scoreable on already-settled real-Kalshi legs): **Scout #354 and Scout #355** (logged 2026-12-15 ~21:28 PT in `research/scout/FINDINGS.md` and `research/scout/scout355_mid_favored_legs.py`, `research/web_scout/scout354_sorting_vs_calibration.py`), scored on the freshly settled CBB shadow near-tip cohort for games starting on December 14–16, 2026 PT. The Scout declared its holdout as legs tipping on/after 2026-12-14 PT. The CBB shadow capture (`research/cbb_track_2026-11-30/PREREG_SHADOW.md`, model `cbb_track_travel_v1_2026-11-30`) logged model p and Kalshi quotes before tip on those dates, and the saved scoreboards contain final scores. This cohort was not scored by prior `model_continuous` rounds: the shadow-ladder look sample `cbb_2027_shadow_ladders_spread/total` (nightly_2026-12-09) covers Dec 1–8, rounds 494/496 used the forward tracker (which logged only forward-tracker-selected rows and has almost no Dec 14–15 near-tip rows and no graded Dec 16 rows), and round 497 used the round 450 capture.

## Hypothesis and strongest counterargument

Scout #354 (Krishnan et al. arXiv 2612.19068): when the calibrated CBB model `cal_p` is well above the Kalshi mid near tip, the gap is the model failing to sort, not a price error; those legs hit at the mid, not at `cal_p`. Scout #355 mirror: CBB legs the mid rates >=80% but `cal_p` rates 3pp+ lower hit at the mid and well above `cal_p`, so rating at the mid would admit legs the 80% floor rejects. Both bear directly on Blaine's 80% floor rule. This round tests both directions on a fresh, disjoint date block (Dec 14–16 PT, settled in the saved scoreboards) against exact-side Kalshi quotes.

The strongest counterargument is decisive for interpretation: **this is an exposed diagnostic, not held-out OOS.** All games settled before this preregistration, Scout wrote #354/#355 on Dec 15 after the Dec 14 games, and no capture of this lane froze a rule before Dec 16 tips. Only December 16 has a near-tip (<=3h) shadow quote run: the Dec 14–15 games have only stale pre-start quotes (>6h), so the eligible near-tip cohort is one Pacific date (39 games). Rungs on the same game are strongly correlated; recorded quotes are not fills; the #355 subset has well under Scout's own 400-leg adoption bar (and #354 under its 500-leg bar). `nightly_2026-12-16` already reported the #354 direction on a different, selected forward-tracker cohort (Dec 9–15) and flagged CBB served p worse than the ask. The shadow capture's own `PREREG_SHADOW.md` one-look seal was already overlapped by exposed scoring of earlier dates (Dec 1–13) in other lanes; this round does not claim that sealed look.

## Frozen cohort and selection

Sources (read-only, on disk; no live DB/API):
- `research/cbb_track_2026-11-30/shadow/forecasts.jsonl` (record_type `forecast`, `dry_run` false)
- `research/cbb_track_2026-11-30/shadow/quotes.jsonl` (`dry_run` false; `frozen_model_sha256` matching the forecast)
- `research/cbb_track_2026-11-30/shadow/scoreboards/scoreboard_cbb_20261214.json`, `20261215.json`, `20261216.json` (STATUS_FINAL scores)
- `research/cbb/reliability.csv` (cohort `all` buckets; same `cal_p` mapping as `research/forward_tracker/logger.py` `cbb()`)
- `research/forward_tracker/results.jsonl` and `research/forward_tracker/log.jsonl` are used only to validate the settlement derivation on already-exposed Dec 14 Kalshi results; they are not the cohort or predictor source.

Selection (fixed):
1. Games whose `start_utc` converts to a US/Pacific date in {2026-12-14, 2026-12-15, 2026-12-16} (tips on/after 2026-12-14 PT).
2. Per game, among quote runs with the same `game_id` and `run_id` as a forecast row, require: same `frozen_model_sha256`; forecast `observed_at` <= quote `observed_at`; every quote's `observed_at` strictly before `start_utc`; and the run's max `observed_at` within **0 < lead <= 3.0 hours** before `start_utc`. Choose the run with the latest max `observed_at` (tie: later `run_id`). The game must have a unique STATUS_FINAL score in the matching PT-date scoreboard.
3. Legs: every quote row in that run with `family` in {winner, spread, total}. YES side always; NO side for spread and total only (winner NO duplicates the other team's YES, as in the forward tracker logger). Exact-side prices: YES uses `yes_ask`/`yes_bid`; NO uses `no_ask`/`no_bid`. Require both finite with `0 < bid < ask < 1`.
4. Model probability: `p_yes = quote.model_p` (finite, 0<=p<=1); side model p is `p_yes` for YES, `1 - p_yes` for NO.
5. Calibrated probability `cal_p`: map side model p via the `research/cbb/reliability.csv` cohort `all` observed-hit buckets (for p<0.5 mirror `1-obs(1-p)`), with kind `moneyline` for winner, `synthetic_alt_spread` for spread, `synthetic_alt_total` for total — identical to `research/forward_tracker/logger.py`. Require non-null.
6. Candidate filter: `max(model_p, cal_p) >= 0.70` (the forward tracker's default min-p). Clamp `cal_p` and `mid` to [0.005, 0.995] as in Scout's script, where `mid = (ask + bid) / 2` on the exact side.
7. Outcomes from the final scores: total = home + away (total YES "Over X" settles yes iff total > X); spread YES "Team wins by over X" settles yes iff (team margin) > X; winner YES "Team" settles yes iff that team won. Team direction matches the quoted team name (normalized) with a ticker-suffix abbreviation fallback (`home_abbr`/`away_abbr` from the forecast row). Exclude pushes (result == X) and rows with missing score, missing threshold, or unresolved team direction. Charge no fee in probability scores; report hit-minus-ask descriptively only.

The settlement derivation was validated before this prereg on the 220 finalized Dec 14 CBB tickers in `research/forward_tracker/results.jsonl` (already exposed; method check only, not scored): 220/220 agreement, 0 conflicts.

## Fixed subsets and metrics

All rows are NCAAB (CBB). Scout definitions, fixed:
- **#354 model-favored**: `cal_p >= 0.80` and `cal_p - mid >= 0.03`.
- **#355 mid-favored**: `mid >= 0.80` and `mid - cal_p >= 0.03`; primary gate-rejected subset `cal_p < 0.80`.
- **Descriptive baseline**: `mid >= 0.80` and `|mid - cal_p| < 0.03`.

Outcome `y` = 1 if the exact side settles yes, else 0. Loss uses the side `cal_p` and the side `mid`:
- Registered primary/secondary looks (family size 4, Holm over 4):
  1. #355 primary: mean paired Brier difference `(cal_p - y)^2 - (mid - y)^2` on the mid-favored `cal_p<0.80` subset. Positive favors the mid (cal_p overstates/in the wrong direction); negative favors `cal_p`.
  2. #355 secondary: mean paired log-loss difference on the same rows (probabilities clipped to [0.001, 0.999]).
  3. #354 primary: mean paired Brier difference on the model-favored subset.
  4. #354 secondary: mean paired log-loss difference on the same rows.
- Uncertainty: 2,000-draw percentile bootstrap resampling games (`game_id` cluster), seed `498354`, 95% interval; intervals unavailable if fewer than 10 games.
- Descriptive only: n, games, dates, hit rate, mean `cal_p`, mean `mid`, mean `ask`, hit−cal_p, hit−mid, hit−ask (game-clustered SE as in Scout's `cse`), per family, mid bands (0.80–0.85 / 0.85–0.90 / 0.90–0.95 / 0.95–1.00), `cal_p` vs `ask` and `mid` vs `ask` paired Brier/log-loss, and baseline subset.

## Look ledger

The shared ledger caps one sample ID at 3 looks, so the two mutually exclusive subsets use two new sample IDs (each capped at 3): `cbb_shadow_near_tip_dec14_16_midfav_2026` (#355 mid-favored `cal_p<0.80`, 2 planned looks) and `cbb_shadow_near_tip_dec14_16_modelfav_2026` (#354 model-favored, 2 planned looks). Neither overlaps the closed Dec 1 / Dec 1–8 CBB shadow samples or any forward-tracker sample. Before computing outcomes, call `look_ledger.check_planned_looks({id_a: 2, id_b: 2})` and save the result in `look_preflight.json`. After scoring, register the four planned looks with `look_ledger.register_look` (two per sample ID). Report Holm adjustment over all four planned looks (family of four; computed with the same split-normal p approximation as the ledger) and also each sample ID's own ledger Holm result. (Amendment recorded 2026-12-17 ~01:20 PT: the first preflight attempt with one sample ID and 4 planned looks failed the ledger cap before any quote/outcome data was aggregated; no outcomes had been computed.)

## Decision rules and limits

- Report this as **exposed_n = number of eligible legs**, **prospective_n = 0**, **held-out OOS = 0** (outcomes settled before this prereg; single date). Do not call it held-out OOS or a prospective validation.
- No promotion and no production change regardless of sign. Do not adopt the mid as the CBB floor probability, do not alter `cal_p`/calibrators, and do not change Bet Placer rules. Report honestly that the #355 subset is below Scout's 400-new-leg bar and the #354 subset below its 500-new-leg bar; any keep/kill wording is descriptive only.
- If the point estimates replicate the Scout direction (mid beats `cal_p` on both subsets), say so as an exposed same-sign replication on a fresh single date and keep the item OPEN for a genuinely prospective frozen cohort. If they do not, report the non-replication.
- No bets, orders, RFQs, spending, Firecrawl, production changes, or live-database writes. Do not open November 29 live-ticket settlements or other sealed samples. Do not run the forward tracker grader or write outside this round folder, queue status lines, the look ledger, and backlog append.
