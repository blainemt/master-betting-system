# Round 595 preregistration — fresh multi-season NFL `game_snapshots` closing-moneyline walk-forward (market move, cross-book dispersion, sharp-consensus gap)

**Written:** 2026-12-29 ~10:20 PT, after the **outcome-free** metadata preflight (`preflight_595.py` / `agent37_preflight/000/output/preflight_595.json`; CoS-108 off-box on Agent37, cost $0.00084749) and before reading any final score, outcome join or fit.
**Sample id:** `oa_hist_nfl_gamesnap_microstructure_wf_2024_2026` (3 looks, closed)
**Work item:** Queue order step 5 / HARD RULE 2026-12-26 PT option (1)/(2) — refreshed walk-forward on a fresh never-scored multi-season bookmaker source/panel, following the round 594 lead ("Still unscored on the fresh `odds_api_historical` source: multi-season `game_snapshots/` ..."). No clean fresh settled real-Kalshi per-leg slice existed on disk this round (see queue check).

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–594; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. No OPEN Scout hypothesis is scoreable on already-settled real-Kalshi per-leg data this round.
- **No clean fresh scoreable settled real-Kalshi per-leg slice exists on disk this round.** At ~10:05–10:15 PT on 2026-12-29:
  - `research/forward_tracker/results.jsonl` still ends at `26DEC27` (mtime Dec 28 02:08 PT; 0 `26DEC28`/`26DEC29` lines); `forward_tracker/log.jsonl` holds prospective `26DEC28`/`26DEC29` rows, unsettled.
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` has 2,415 settled `26DEC28` tickers (mtime 07:26 PT Dec 29; 0 `26DEC29` rows). The Dec 28 QTL tracker + residual slices were scored by rounds 589/591 (NCAAB), 592 (NBA+NHL), 593 (NFL residual); 1,089 of the 2,415 are in that scored union. The 1,326 residual chalk tickers are mostly series with no QTL served `model_p` (e.g. KXNHLGOAL/KXNHLAST/KXNBABLK/KXNBASTL), and `chalk_capture` data is a separate lane's active scoring dataset (prior rounds treated `chalk_settled` as an existing source).
  - QTL Dec 28 residual tickers outside the full prior union (208 tickers across 28 snapshots) have a served `model_p` on only 25 tickers (227 rows; NCAAB KXNCAAMBGAME/KXNCAAMBSPREAD, NO-side-only longshot quotes 0.01–0.25, model p 0.01–0.058) — not a clean fresh slice.
  - The 32 newly completed Dec 28 NCAAB tickers (`exclude_reason=no_completed_scoreboard_event` in round 589) are already listed in round 589's `legs_dec28_qtl_ncaab_residual.csv` (prior-round scored-union rule), and `data/cbb/scoreboard_20261229.json` has 0 completed events; Dec 29 games had not started. They are not rescored.
  - `research/model_continuous/round_595/` held only the harness `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`; nothing was left to finish.

## Fresh data source and prior-exposure disclosure

- **Source:** `data/odds_api_historical/game_snapshots/sport=nfl/*.parquet` (1,199 files; Odds API historical snapshot tape; **2,858,126 rows total**, **987,050 pregame h2h rows**). The `game_snapshots/` tape has **never been scored by any `model_continuous` round** (prior `odds_api_historical` rounds 588/590/594 used `event_odds/*/kind=close_alts`; rounds 582/587 used the sharp tape). Separate `research/freebuff_runs/` studies used other subsets of the close/alt-ladder family; none used this snapshot tape, and none tested these three time-series/book-identity factors on NFL moneyline settlements.
- **Actual coverage (outcome-free preflight):** 827 events with a ≥3-book pregame `h2h` consensus close; PT dates 2024-09-05..2027-01-04; seasons 2024: 286 events (2024-09-05..2025-02-09), 2025: 285 (2025-09-04..2026-02-08), 2026: 256 (2026-09-09..2027-01-04; unplayed/unscheduled-in-`nfl_games.csv` events drop at the outcome join). All 827 events have ≥2 qualifying snapshots (open and close); closing quote age before kickoff: mean 4.15 h, median 0.073 h (~4.4 min), 800/827 within 6 h (8 events 24 h+ — max 240 h). Books: 36 (median 27 at close, min 6, max 31); Pinnacle present at close on 810/827 (97.9%).
- **Factors (preflight, outcome-free):** `p_close` mean 0.5464 sd 0.1859 range 0.0885–0.9348; `p_open` mean 0.5454 sd 0.1594; `move_abs` = |logit(p_close) − logit(p_open)| mean 0.2966 sd 0.3210 median 0.1986 max 2.5431; `disp_close` = cross-book std of devigged `p_home` at close mean 0.008758 sd 0.002556 range 0.002588–0.024467; `sharp_gap` = logit(p_close) − logit(p_pin_close) mean −0.003687 sd 0.04189 range −0.1996..+0.1814; `quote_age_h` mean 4.149 h median 0.0731 h. Factor-factor correlations: `p_close~sharp_gap` +0.412, `move_abs~nbooks_close` +0.212, `quote_age_h~nbooks_close` −0.492, all others |r| < 0.13. No factor-y statistic was computed in preflight.
- **Outcome source:** `data/raw/nfl_games.csv` (seasons 1999–2026; `home_score`, `away_score`, `gameday`; 2024: 285 rows, 2025: 285, 2026: 240 completed of 272 as read at ~10:15 PT Dec 29). All joined outcomes in 2024 and 2025 settled before PREREG; 2026 completed games settled through Dec 28, 2026 (also before PREREG, exposed; disclosed).
- **Team map:** static full-name → abbreviation map identical to round 588's validated Odds API→`nfl_games.csv` map (32 teams); preflight shows 0 unmapped team names and 0 unmapped events.

## Fresh cohort rule (frozen here, applied exactly)

- **Book rows:** `market == "h2h"` only (excludes `h2h_lay`); pregame only (`snapshot_ts < commence_time`, UTC); outcome must be the event's `home_team` or `away_team`; American odds → implied prob (`imp = 100/(price+100)` if `price > 0` else `-price/(100-price)`); keep finite `0 < imp < 1`.
- **Devig per `(event_id, bookmaker, snapshot_ts)`:** require both Home and Away implied probabilities; mean within duplicate group if any; `p_home = imp_Home / (imp_Home + imp_Away)`.
- **Consensus per `(event_id, snapshot_ts)`:** require `nbooks >= 3` distinct books; `p_cons = median(p_home)`; `nbooks`; `disp = std(p_home, ddof=1)`; `p_pin` = mean `p_home` for `bookmaker == "pinnacle"` if present else missing.
- **Opening / closing snapshot per event:** opening = earliest qualifying (≥3-book) pregame snapshot; closing = latest qualifying pregame snapshot. All preflight events have `open_snapshot_ts < close_snapshot_ts`.
- **Event-level factors:**
  1. `move_abs = |logit(p_close) − logit(p_open)|` (defined for all two-snapshot events; non-missing 827/827).
  2. `disp_close = disp` at the closing snapshot (non-missing 827/827; all closes have ≥3 books).
  3. `sharp_gap = logit(p_close) − logit(p_pin_close)` (non-missing 810/827; missing when no Pinnacle h2h quote at close).
  - `logit(p) = log(clip(p, 1e-6, 1−1e-6) / (1−clip(p, 1e-6, 1−1e-6)))`.
  - Descriptive only: `quote_age_h`, `nbooks_close`, `n_snapshots_all_pre`, `n_snapshots_qual`.
- **Seasons:** PT date of `commence_time` (America/Los_Angeles): month ≥ 8 → that year else year−1.
- **Outcome join:** `data/raw/nfl_games.csv` rows with season in {2024, 2025, 2026}, `away_score` and `home_score` non-missing (drop score-conflict `game_id`s), match by (home abbr, away abbr) and `|gameday − pt_date| <= 1 day` or `|gameday − utc_date| <= 1 day` (same rule as round 588); sort by `(d_pt, d_utc, gameday, game_id)` and keep first per `event_id`. Drop exact score ties (count them). `y = 1` if `home_score > away_score`, else 0. Report matched / unmatched / ambiguous events. Cross-check the known round 593 game `2026_16_NYG_DET` (DET 17, NYG 10) and score-conflict count.
- **Panel:** one row per matched non-tie event. Folds: **fold 1** train season 2024 → test season 2025; **fold 2** train seasons 2024+2025 → test season 2026 (only completed matched games as of PREREG). No event is in both train and test of a fold.

## Models, looks, inference and decision rule (frozen here)

- **Baseline (per fold, training rows only, logistic MLE with small ridge 1e-6 on non-intercept terms):** `y ~ 1 + logit(p_close)`.
- **Challenger per look:** baseline + `z_factor = (factor − train mean_factor) / train sd_factor` (training-only standardization; assert finite values and sd > 0 on train and test). Baseline is refit on the **same non-missing subset** as the challenger within each fold.
- **Registered looks (3, one factor each):**
  1. `look1_market_move` — factor `move_abs`, scored on all matched events (non-missing `move_abs`).
  2. `look2_cross_book_dispersion` — factor `disp_close`, scored on all matched events (non-missing `disp_close`).
  3. `look3_sharp_consensus_gap` — factor `sharp_gap`, scored on matched events with Pinnacle at close (non-missing `sharp_gap`).
- **Metric:** paired ΔBrier = mean[(y − p_chal)² − (y − p_base)²] over the pooled test rows (both test folds); positive = challenger worse. Paired ΔLogLoss likewise (descriptive alongside).
- **Inference:** 2,000-draw **game-cluster** bootstrap (`cluster` = matched `match_gid`), resampling clusters with replacement, fixed seed **20261305 + look_index** (look 1 → 20261306, look 2 → 20261307, look 3 → 20261308). CI = 2.5th/97.5th percentile; raw two-sided p from the bootstrap sign counts (`min(1, 2·min(p_ge, p_le))`, same arithmetic as rounds 579/588/594). Holm step-down across the 3 looks at α = 0.05.
- **"Meets the pre-registered shape criterion" (paper-only calibration criterion):** ΔBrier < 0, 95% CI upper bound < 0, Holm p < 0.05, and both test folds have the same negative sign (fold 1 < 0 and fold 2 < 0). Anything else is null / not confirmed. **Nothing is promoted** (exposed bookmaker-close proxy, not a Kalshi ask or executable price; production untouched; no bets/orders/RFQs).
- **Leakage guard (checked on the settled panel before fits):** each look factor's correlation with `y` (pooled, on its non-missing subset) must be **< 0.25** in absolute value; assert, never tune.
- **Descriptive (not registered looks):** pooled baseline/challenger/naive `p_close` Brier and log-loss, hit vs mean `p_close`, mean p; per-fold and per-season details; factor terciles (low/mid/high; cuts from test factor quantiles) hit vs mean `p_close` vs mean baseline; `quote_age_h` and `nbooks_close` terciles; open/close snapshot metadata; training slopes per fold; counts matched/unmatched/ambiguous/ties.
- **Compute (CoS-108):** preflight ran off-box on Agent37 (uploaded the 16.6 MB NFL snapshot directory); outcome join, panel build, scoring and independent verification run **off-box on Agent37** (uploaded snapshot directory + `nfl_games.csv` + scripts). Local controller stays tiny. No production change.

## Not allowed

No bets, orders, RFQs, spending, production promotion, live DB writes, recorder/daemon touches, or Firecrawl. No gate loosening. Do not rescore this sample after this round. Do not label exposed numbers as held-out OOS.
