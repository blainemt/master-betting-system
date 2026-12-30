# Round 590 pre-registration — fresh multi-season (2024–2025 seasons) NBA/NFL/NHL `alternate_totals` close-ladder walk-forward on `odds_api_historical` (tail curvature, cross-book dispersion, ladder vig level)

**Written:** 2026-12-28 ~21:40 PT (round 590 start), after the **outcome-free** metadata preflight (`preflight_590.py` / `preflight_590.json`: tape row/event counts, fold buckets, factor distributions, non-missing counts, pairwise factor correlations — **no score read, no outcome join, no outcome-conditioned statistic, no fit**) and before extracting any final score or fitting any model.
**Sample id:** `oa_hist_alt_totals_microstructure_multi_season_wf_2024_2026` (3 looks, closed)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (1)/(2) — **full-season multi-season walk-forward on a fresh multi-season bookmaker source**, and the explicit lead left by round 588 ("Fresh `odds_api_historical` still has untested `alternate_totals` ladders (NBA/NFL/NHL/NCAAB) ... prefer fresh 2024–2025 outcomes (2026 overlaps batch14 scored slices)"). This round tests three pre-registered microstructure/calibration channels on the fresh multi-season `alternate_totals` close ladders of **NBA, NFL and NHL** (2024–25 and 2025–26 seasons; **6,005 events / 299,536 consensus rungs before push drop**). It does **not** rescore any closed sample.

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same status as rounds 552–589; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` (5,020 sides / 2,304 hits / 16 games, 0 newly scored sides) and is not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. No other OPEN Scout hypothesis is scoreable on already-settled real-Kalshi per-leg data this round.
- **No fresh scoreable settled real-Kalshi per-leg slice exists on disk this round.** At ~21:13–21:35 PT on 2026-12-28:
  - `research/forward_tracker/results.jsonl` (mtime 02:08 PT Dec 28) still ends at `26DEC27`; **0 `26DEC28` lines** (`forward_tracker/log.jsonl` holds 5,493 prospective `26DEC28` ticker rows, unsettled).
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 06:35 PT Dec 28) ends at `26DEC27`.
  - `research/model_continuous/quote_time_log/log/` newest snapshot `snap_20261229T0510Z.parquet` (~21:10 PT) carries only pre-tip Dec 28/29 quotes for the unplayed slate. The **2026-12-28 PT NCAAB quote-time-log residual slice was already scored by round 589** (182 settled legs / 17 games; 0 overlap rules forbid rescoring it); those 3 unfinished Dec 28 NCAAB games remain unfinished in `data/cbb/scoreboard_20261228.json` (mtime 18:52 PT unchanged).
  - NBA Dec 28 has no completed box/update file on disk (`data/raw/nba_v2/box` and `updates/2026-12-28` mtime 15:15 PT; latest box game date 2026-12-28T02:00Z = Dec 27 PT), `data/raw/grading` is stale (mtime 07:48 PT), NHL Dec 28 is not graded, and NFL Dec 28 MNF is not final in `nfl_games.csv`.
  - `research/model_continuous/round_590/` held only `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`; nothing was left to finish.

## Fresh data source and prior-exposure disclosure

- **Source:** `data/odds_api_historical/event_odds/sport={nba,nfl,nhl}/kind=close_alts/*.parquet`, `market == "alternate_totals"`, `outcome in {"Over","Under"}`, PT date of `commence_time` in **[2024-09-01, 2026-09-01)** (two completed seasons: NBA/NHL 2024-25 and 2025-26; NFL 2024 and 2025). The **2026-27 season is excluded** (pt_date >= 2026-09-01) because `odds_api_historical` 2026 events overlap the closed batch14 sharp-tape scored slices (r578–r587; r588 documented 208/208 overlap for NFL). Source harvest is stopped (`manifest.json`: `stopped: phase phase2 cap 1000000 reached`).
- **Prior exposure in other lanes (disclosed):** `model_continuous` used this source only once before: **round 588** (`kind=close_alts`, `sport=nfl`, `market=alternate_spreads`, 2024–2025 seasons) — a different market and different factors; 0 overlap with this round's `alternate_totals` rows. Separate `research/freebuff_runs/` studies used other subsets of `odds_api_historical` close_alts (FBQ-782 sharp alt-ladder LOO quadratic shape vs Kalshi alt rungs — reported vig half-spread descriptively, no outcome-scored additive-vig calibration look; FBQ-798/799/800 extreme alt total/spread booster vetoes for NBA/NFL/NCAAB; others are not registered in `research/model_continuous/LOOK_LEDGER.jsonl`). None of those tested this round's three additive calibration looks on multi-season NBA/NFL/NHL `alternate_totals` settlements against a consensus-close baseline.
- **NCAAB excluded:** `odds_api_historical` has NCAAB `close_alts` (2,032 files), but no multi-season (2024–2025) final-score source is on disk for NCAAB (`data/cbb/scoreboard_*.json` covers Dec 2026 only). NCAAB is left for a future round; not silently dropped from the tape without disclosure.

## Fresh cohort rule (frozen here, applied exactly)

- **Book pair devig:** American odds → implied probability `imp = 100/(price+100)` if `price > 0` else `-price/(100-price)`. Keep rows with finite `price`, finite `point`, `0 < imp < 1`, `outcome in {"Over","Under"}`. Per `(sport, event_id, bookmaker, point)` require both Over and Under (mean within duplicate group if any): `p_book = imp_Over / (imp_Over + imp_Under)`; `overround = imp_Over + imp_Under - 1`.
- **Consensus rung row** per `(sport, event_id, rung=point)`: `p_raw = median(p_book)` across books; `nbooks = number of distinct bookmakers`; `disp = std(p_book, ddof=1)` if `nbooks >= 2` else missing; `overround_mean = mean(overround)` across books.
- **Ladder features (per event):** `ladder_len` = number of consensus rungs on the event's `alternate_totals` ladder; `logit_sq = logit(p_raw)^2` (logit clipped to [1e-6, 1−1e-6]). `ladder_curv` (precomputed outcome-free in preflight) is NOT a registered look this round (left as descriptive only).
- **Event metadata:** `commence_time`, `home_team`, `away_team`, `pt_date` (America/Los_Angeles). One snapshot per close_alts file (preflight: 0 multi-event files).
- **Preflight counts (outcome-free):** NBA 3,039 files → 2,643 in window / 211,046 consensus rungs; NFL 801 → 570 / 52,220; NHL 3,340 → 2,792 / 36,270. Total **299,536 consensus rungs / 6,005 events** (15 NBA + 23 NFL + 13 NHL files had no `alternate_totals` rows; 0 bad files).
- **Factor descriptives (outcome-free):** `p_raw` mean 0.491526, sd 0.251714, range 0.019325–0.980152; `rung` 1.5–279.5; `nbooks` dist 1: 93,152 / 2: 63,545 / 3: 37,917 / 4: 30,222 / 5: 38,880 / 6: 13,063 / 7: 22,757; `disp` (n=206,384 rows, all 6,005 events) mean 0.011442, sd 0.006761; `overround_mean` (all 299,536) mean 0.063440, sd 0.009902; `logit_sq` mean 1.702901, sd 2.251792. Pairwise factor correlations: `disp`–`logit_sq` +0.2579, `disp`–`overround_mean` +0.2450, `overround_mean`–`logit_sq` −0.5028, `ladder_len`–`logit_sq` −0.1120, `rung`–`logit_sq` −0.3151.
- **Folds (chronological, PT date, frozen):**
  - Fold 1: train `pt_date < 2025-09-01` (**146,808 rows / 3,004 events**) → test `2025-09-01..2025-12-31` (**72,402 rows / 1,384 events**).
  - Fold 2: train `pt_date < 2026-01-01` (**219,210 rows / 4,388 events**) → test `2026-01-01..2026-08-31` (**80,326 rows / 1,617 events**).
  - Pooled test **152,728 rows / 3,001 events** (0 overlap between folds or with training). `disp` non-missing test rows: fold 1 50,670 / fold 2 58,517 → **109,187**.
  - All outcomes in this panel settled **before** this PREREG was written (2026-06 or earlier) — exposed historical bookmaker-close proxy, **not** held-out OOS and **not** real Kalshi prices.

## Outcome join rule (frozen here; applied after PREREG)

- **NBA:** `research/runpod_gpu/batch14_build/data/nba_games.parquet` (2023-10-24..2026-12-26; team full name → abbreviation map from the 30 NBA team names in the tape and standard abbreviations), games with `date` in 2024-09-01..2026-09-01 and non-missing scores.
- **NFL:** `data/raw/nfl_games.csv` seasons 2024 and 2025 (`away_score`, `home_score` non-missing), team full name → abbreviation via the round-579 `NFL_TM` table.
- **NHL:** `research/runpod_gpu/batch14_build/data/nhl_games.parquet`, games with `date` in 2024-09-01..2026-09-01 and non-missing scores; full name → abbreviation via the round-579 `NHL_TM` table plus `Utah Hockey Club → UTA` (both Utah names map to UTA).
- **Event match:** same (home, away) team pair; source game date within ±1 day of event `pt_date` or `utc_date`; take the closest-date game; tie-break by date then game id. Unmatched events excluded; multi-game windows reported. Source games with conflicting scores for the same game id are excluded. No imputation.
- **Outcome (YES Over):** `y = 1(home_score + away_score > rung)`; exact pushes (`total == rung`) dropped. Invalid `p_raw` outside (0,1) dropped. All unknowns excluded and counted.

## Models, looks, inference and decision rule (frozen here)

- **Baseline (per fold, training rows only, logistic MLE with small ridge 1e-6 on non-intercept terms):**
  `y ~ 1 + logit(p_raw) + z_rung + I(sport == nfl) + I(sport == nhl)`, with `z_rung = (rung − train mean_rung) / train sd_rung` (training-only standardization; reference sport = NBA).
- **Challenger per look:** baseline + `z_factor = (factor − train mean_factor) / train sd_factor` (training-only; assertions require finite values and sd > 0 on train and test). Baseline is refit on the **same non-missing subset** as the challenger within each fold.
- **Registered looks (3, one factor each):**
  1. `look1_tail_curvature` — factor `logit_sq = logit(p_raw)^2`, scored on **all rows**.
  2. `look2_cross_book_dispersion` — factor `disp`, scored on **`nbooks >= 2` rows** (`disp` non-missing).
  3. `look3_ladder_vig_level` — factor `overround_mean`, scored on **all rows**.
- **Metric:** paired ΔBrier = mean[(y − p_chal)² − (y − p_base)²] over the pooled test rows (positive = challenger worse). Paired ΔLogLoss likewise (descriptive alongside).
- **Inference:** 2,000-draw **event-cluster** bootstrap (`gid` = matched source game id) resampling clusters with replacement, fixed seed **20261295 + look_index** (look 1 → 20261296, look 2 → 20261297, look 3 → 20261298). CI = 2.5th/97.5th percentile; raw two-sided p from the bootstrap sign counts (`min(1, 2·min(p_ge, p_le))`, same arithmetic as rounds 579/588). Holm step-down across the 3 looks at α = 0.05.
- **"Meets the pre-registered shape criterion" (paper-only calibration criterion):** ΔBrier < 0, 95% CI upper bound < 0, Holm p < 0.05, and both folds have the same sign (both < 0). Anything else is null / not confirmed. **Nothing is promoted** (exposed bookmaker-close proxy, not a Kalshi ask or executable price; production untouched; no bets/orders/RFQs).
- **Leakage guard (checked on settled panel before fits):** each look factor's correlation with `y` (pooled and per sport) must be **< 0.25** in absolute value; assert, never tune.
- **Descriptive (not registered looks):** pooled and per-sport baseline vs challenger Brier/LL, hit vs mean `p_raw` vs mean baseline; per-fold details; per-sport ΔBrier (descriptive, within Holm family not separate tests); factor terciles (low/mid/high) hit vs mean `p_raw` vs mean baseline; baseline vs naive `p_raw` Brier comparison.
- **Compute (CoS-108):** extraction is a light read-only local join (`extract_590.py`, small CSV); scoring and independent verification run **off-box on Agent37** (no heavy fit/bootstrap locally). No production change.

## Not allowed

No bets, orders, RFQs, spending, production promotion, live DB writes, recorder/daemon touches, or Firecrawl. No gate loosening. Do not rescore this sample after this round. Do not label exposed numbers as held-out OOS.
