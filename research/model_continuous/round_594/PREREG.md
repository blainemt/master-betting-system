# Round 594 preregistration — fresh NCAAB `alternate_totals` close-ladder walk-forward on `odds_api_historical` (tail curvature, cross-book dispersion, ladder vig level)

**Written:** 2026-12-29 ~08:58 PT, after the **outcome-free** metadata preflight (`preflight_594.py` / `preflight_594.json`: tape row/event counts, fold buckets, factor distributions, non-missing counts, pairwise factor correlations, metadata-only team-match coverage — **no score read, no outcome join, no fit**) and before extracting any final score or fitting any model.
**Sample id:** `oa_hist_ncaab_alt_totals_microstructure_wf_novdec2024` (3 looks, closed)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (1)/(2) — full walk-forward on a fresh never-scored bookmaker source/panel, following the explicit lead left by round 590 ("Fresh `odds_api_historical` still has untested ... NCAAB `alternate_totals`") and round 591/592/593 leads. This round tests three pre-registered microstructure/calibration channels on the fresh NCAAB `alternate_totals` close ladders.

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same status as rounds 552–593; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and is not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis is scoreable on already-settled real-Kalshi per-leg data this round.
- **No clean fresh scoreable settled real-Kalshi per-leg slice exists on disk this round.** At ~08:40 PT on 2026-12-29:
  - `research/forward_tracker/results.jsonl` still ends at `26DEC27`; **0 `26DEC28`/`26DEC29` lines** (`forward_tracker/log.jsonl` holds 5,493 prospective `26DEC28` rows and 10,655 `26DEC29` rows, unsettled).
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 07:26 PT Dec 29) has **0 `26DEC29` rows**; the 26DEC28 NCAAB tracker + residual slices were scored by rounds 589/591, NBA+NHL by round 592, NFL residual by round 593.
  - `data/cbb/scoreboard_20261229.json`: 77 events, **0 completed**. Newest quote-time-log snapshots (`snap_20261229T1600Z..1630Z`) are pre-tip Dec 29 quotes (`data/raw/nba_v2/updates/2026-12-28` mtime 00:21 PT Dec 29; no Dec 29 outcomes yet).
  - The only newly completed Dec 28 NCAAB tickers are **32 legs** that round 589 explicitly excluded with `exclude_reason=no_completed_scoreboard_event` (3 games: WSU@LSU, UIW@ARIZ, COR@WASH, all now final). They are **not a clean fresh slice**: all 32 tickers are already listed in round 589's `legs_dec28_qtl_ncaab_residual.csv` (prior-round scored-union rule), and 22 of 32 now also appear in `chalk_capture/data/settled.jsonl`. They are **not rescored** here (closed-sample cleanup, not a new sample).
  - `research/model_continuous/round_594/` held only the harness `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`; nothing was left to finish.

## Fresh data source and prior-exposure disclosure

- **Source:** `data/odds_api_historical/event_odds/sport=ncaab/kind=close_alts/*.parquet`, `market == "alternate_totals"`, `outcome in {"Over","Under"}`, PT date of `commence_time` in [2024-09-01, 2026-09-01).
- **Actual coverage (outcome-free preflight, correcting the round 590 lead's "multi-season" wording):** the NCAAB `close_alts` harvest on disk covers only **2024-11-04..2024-12-28** (2,032 files; 2,029 events with alt-totals rows; Nov 2024: 1,229 events, Dec 2024: 800 events). This is a **single-season two-month panel**, not multi-season. Folds are chronological **within** the Nov–Dec 2024 window (below). 2026-27 NCAAB events (only in `kind=close`, 373 files, Dec 2026) are excluded because they overlap the closed batch14 sharp-tape scored slices (r582).
- **Prior exposure in other lanes (disclosed):** `model_continuous` has never scored NCAAB `alternate_totals`. Round 590 scored NBA/NFL/NHL `alternate_totals` close ladders on the same source with the same three pre-registered channels (null); round 588 scored NFL `alternate_spreads`; separate `research/freebuff_runs/` studies used other subsets of `odds_api_historical` close_alts (FBQ-782/798/799/800; not registered in `research/model_continuous/LOOK_LEDGER.jsonl`). None tested these three additive calibration looks on NCAAB `alternate_totals` settlements against a consensus-close baseline.
- **Outcome source:** `data/cbb/games.parquet` (31,281 games, seasons 2023–2027; ESPN `game_id`; `home_score`, `away_score`, `state`, `final`). Season 2025 (2024-11-04..2025-04-08) is the panel season.

## Fresh cohort rule (frozen here, applied exactly)

- **Book pair devig:** American odds → implied probability `imp = 100/(price+100)` if `price > 0` else `-price/(100-price)`. Keep rows with finite `price`, finite `point`, `0 < imp < 1`, `outcome in {"Over","Under"}`. Per `(event_id, bookmaker, point)` require both Over and Under (mean within duplicate group if any): `p_book = imp_Over / (imp_Over + imp_Under)`; `overround = imp_Over + imp_Under - 1`.
- **Consensus rung row** per `(event_id, rung=point)`: `p_raw = median(p_book)` across books; `nbooks = number of distinct bookmakers`; `disp = std(p_book, ddof=1)` if `nbooks >= 2` else missing; `overround_mean = mean(overround)` across books.
- **Ladder features (per event):** `ladder_len` = number of consensus rungs on the event's `alternate_totals` ladder; `logit_sq = logit(p_raw)^2` (logit clipped to [1e-6, 1−1e-6]); `ladder_curv` (precomputed outcome-free in preflight) is NOT a registered look this round (descriptive only).
- **Preflight counts (outcome-free):** 2,032 files → 3 files with no `alternate_totals` rows → **2,029 events / 99,832 consensus rungs / 165,467 book-pair rows / 330,946 raw alt-totals rows**; `pt_date` range 2024-11-04..2024-12-28; rows by month Nov 63,292 / Dec 36,540; events by month 1,229 / 800.
- **Factor descriptives (outcome-free):** `p_raw` mean 0.492476, sd 0.214757, range 0.092559–0.907441; `rung` 95.5–204.5 (mean 146.562); `nbooks` dist 1: 60,369 / 2: 19,647 / 3: 14,196 / 4: 4,885 / 5: 734 / 6: 1; `disp` (n=39,463 rows / 2,014 events) mean 0.011210, sd 0.007965; `overround_mean` (all 99,832) mean 0.080694, sd 0.014875; `logit_sq` mean 1.031059, sd 1.208988; `ladder_len` mean 53.276; `ladder_curv` non-missing 91,352 rows / 2,026 events. Pairwise factor correlations: `disp`–`logit_sq` +0.0972, `ladder_curv`–`logit_sq` +0.0033, `ladder_curv`–`disp` −0.2085, `ladder_len`–`logit_sq` +0.3190, `rung`–`logit_sq` +0.0804.
- **Folds (chronological, PT date, frozen):**
  - Fold 1: train `pt_date < 2024-12-01` (**63,292 rows / 1,229 events**) → test `2024-12-01..2024-12-15` (**24,165 rows / 498 events**).
  - Fold 2: train `pt_date < 2024-12-16` (**87,457 rows / 1,727 events**) → test `2024-12-16..2024-12-31` (**12,375 rows / 302 events**).
  - Pooled test **36,540 rows / 800 events** (0 overlap between folds or with training). `disp` non-missing test rows will be reported after extraction.
  - All outcomes in this panel settled in **Dec 2024–Jan 2025**, before this PREREG — exposed historical bookmaker-close proxy, **not** held-out OOS and **not** real Kalshi prices.
- **Metadata-only event-match coverage (outcome-free):** 2,029/2,029 events matched by token-set team-name + ±1-day match against `data/cbb/games.parquet` metadata (12,617 games in seasons 2025–2026 window), 0 unmatched, 0 ambiguous (1,892 oriented / 137 reversed; 2,028 at date distance 0, 1 at distance 1).

## Outcome join rule (frozen here; applied after PREREG)

- **Source:** `data/cbb/games.parquet` season 2025 games with date `2024-09-01..2026-08-31`, `state == "post"`, `final == True`, both `home_score` and `away_score` numeric non-missing.
- **Event match:** same token-set team-name matcher as preflight (aliases: `st→state`, `univ→university`, `intl→international`, `cal→california`, `csu→cal state`, `fiu→florida international`, `gw→george washington`, `sfsu→san francisco state`, `sbu→st bonaventure`, `ut→texas`, `utsa→texas sant antonio`, `unlv→nevada las vegas`, `umbc→maryland baltimore county`, `uic→illinois chicago`, `siu→southern illinois`, `smiss→southern mississippi`, `umkc→kansas city`, `pitt→pittsburgh`, `ole miss→mississippi`), containment/Jaccard score ≥ 0.5 for both teams in either orientation, game date within ±1 day of event PT/UTC date; pick highest score then closest date then game_id; ties across distinct game_ids excluded as ambiguous. Unmatched/ambiguous events excluded and counted. No imputation.
- **Outcome (YES Over):** `y = 1(home_score + away_score > rung)`; exact pushes (`total == rung`) dropped. Invalid `p_raw` outside (0,1) dropped. All unknowns excluded and counted.
- **Settlement-rule validation before scoring (already-settled tickers NOT in this cohort):** join the prior settled NCAAB legs (round 589 182, round 591 309, round 555 1,131 = 1,622 legs) to `data/cbb/games.parquet` by ESPN `game_id`, re-derive `stat_value` and `y` from games scores for every leg where the ticker team code matches a games `home_abbr`/`away_abbr` (all totals; moneyline/spread where code matches directly), and require exact agreement with stored `stat_value` and `y` (0 mismatches over covered legs; uncovered legs counted and disclosed). Any mismatch stops scoring and reports the discrepancy.

## Models, looks, inference and decision rule (frozen here)

- **Baseline (per fold, training rows only, logistic MLE with small ridge 1e-6 on non-intercept terms):**
  `y ~ 1 + logit(p_raw) + z_rung`, with `z_rung = (rung − train mean_rung) / train sd_rung` (training-only standardization).
- **Challenger per look:** baseline + `z_factor = (factor − train mean_factor) / train sd_factor` (training-only; assertions require finite values and sd > 0 on train and test). Baseline is refit on the **same non-missing subset** as the challenger within each fold.
- **Registered looks (3, one factor each):**
  1. `look1_tail_curvature` — factor `logit_sq = logit(p_raw)^2`, scored on **all rows**.
  2. `look2_cross_book_dispersion` — factor `disp`, scored on **`nbooks >= 2` rows** (`disp` non-missing).
  3. `look3_ladder_vig_level` — factor `overround_mean`, scored on **all rows**.
- **Metric:** paired ΔBrier = mean[(y − p_chal)² − (y − p_base)²] over the pooled test rows (positive = challenger worse). Paired ΔLogLoss likewise (descriptive alongside).
- **Inference:** 2,000-draw **event-cluster** bootstrap (`cluster` = matched games `game_id`), resampling clusters with replacement, fixed seed **20261304 + look_index** (look 1 → 20261305, look 2 → 20261306, look 3 → 20261307). CI = 2.5th/97.5th percentile; raw two-sided p from the bootstrap sign counts (`min(1, 2·min(p_ge, p_le))`, same arithmetic as rounds 579/588/590). Holm step-down across the 3 looks at α = 0.05.
- **"Meets the pre-registered shape criterion" (paper-only calibration criterion):** ΔBrier < 0, 95% CI upper bound < 0, Holm p < 0.05, and both folds have the same sign (both < 0). Anything else is null / not confirmed. **Nothing is promoted** (exposed bookmaker-close proxy, not a Kalshi ask or executable price; production untouched; no bets/orders/RFQs).
- **Leakage guard (checked on settled panel before fits):** each look factor's correlation with `y` (pooled) must be **< 0.25** in absolute value; assert, never tune.
- **Descriptive (not registered looks):** pooled baseline vs challenger Brier/LL, hit vs mean `p_raw` vs mean baseline; per-fold details; factor terciles (low/mid/high) hit vs mean `p_raw` vs mean baseline; baseline vs naive `p_raw` Brier comparison; `ladder_len` and `ladder_curv` descriptives.
- **Compute (CoS-108):** extraction is a light read-only local join (`extract_594.py`, small CSV + gz); scoring and independent verification run **off-box on Agent37** (no heavy fit/bootstrap locally). No production change.

## Not allowed

No bets, orders, RFQs, spending, production promotion, live DB writes, recorder/daemon touches, or Firecrawl. No gate loosening. Do not rescore this sample after this round. Do not label exposed numbers as held-out OOS.
