# Round 578 pre-registration — first cross-book microstructure walk-forward on the 2026-27 NBA player-prop sharp bookmaker tape (cross-book dispersion, book breadth, open-to-close probability drift)

**Written:** 2026-12-28 ~07:15 PT (round 578 start), after metadata-only preflight (`preflight_578.py` / `preflight_578.json`: schema, row/event/line/book counts, coverage and univariate factor distributions only — no box-score outcome join and no outcome-conditioned statistic) and before extracting outcomes or fitting any model.
**Sample id:** `nba_2026_27_sharp_tape_microstructure_singlewf` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / option (2) — full-season (single-season, current-season) walk-forward test of **microstructure channels** on a **fresh, never-scored 2026-27 NBA player-prop sharp tape** (`research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet`), following the round 575 "what to do next" lead (cross-book dispersion / open-to-close timing needs an event→box-score outcome join first). This round builds that join and runs the first registered test on it.

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same status as rounds 552–577; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` (5,020 sides / 2,304 hits / 16 games, 0 newly scored sides); this round does not reopen it. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked. **P2–P6** are DONE, BLOCKED or time-gated. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- **No fresh scoreable settled real-Kalshi per-leg slice exists on disk this round.** At ~06:55–07:05 PT on 2026-12-28:
  - `research/forward_tracker/results.jsonl` (mtime 02:08 PT Dec 28) ends at `26DEC27` (1,578 tickers), already scored by round 576; 0 `26DEC28` lines; `research/forward_tracker/log.jsonl` has 1,578 `26DEC27` tickers, all resolved in `results.jsonl`.
  - `research/model_continuous/quote_time_log/log/` (573 snapshots, newest `snap_20261228T0530Z.parquet` mtime 21:35 PT Dec 27) — **0 rows dated 2026-12-28**; the Dec 27 QTL residual YES slice (1,123 legs) was already scored by round 577; the remaining 968 Dec 27 QTL tickers not scored by round 576/577 carry **0 non-null `model_p`** (markets the served model does not cover: NBA/NHL team totals/spreads/moneyline and non-modeled props), so they have no recorded model probability and cannot be scored against a rule.
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 06:35 PT Dec 28) holds 2,780 settled `26DEC27` tickers: 1,823 are in the Dec 27 QTL snapshots (scored or model-less as above); the other 957 (KXNHLGOAL 356, KXNHLAST 203, KXNBAPRA 163, KXNBASTL 131, KXNBABLK 38, KXNBAPTS 19, KXNBAREB 14, KXNHLSPREAD 13, KXNBAAST 10, KXNBA3PT 3, KXNFLTOTAL 2, KXNFLSPREAD 2, KXNHLPTS 1, KXNHLTOTAL 1, KXNBATOTAL 1) have **no quote/model rows in QTL or the forward tracker**, so no recorded `model_p` or ask; they cannot be scored. The Dec 28 PT slate was unplayed at round start.
  - No OPEN scout hypothesis is scoreable on already-settled real-Kalshi legs this round.
- `research/model_continuous/round_578/` had no earlier PREREG / REPORT / work (only `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`); nothing was left to finish.

## Hypothesis and strongest counterargument

The 2026-27 NBA player-prop sharp bookmaker tape (`sharp_event_odds.parquet`, 2026-10-20..2026-12-27 UTC) has never been scored in this loop (grep: it appears in rounds 570–575 reports only as "not yet joined to outcomes"). Its main-line player-prop close rows cover **85 games, PT dates 2026-12-15..2026-12-26** (Dec 15 2, Dec 16 13, Dec 17 3, Dec 18 12, Dec 19 4, Dec 20 10, Dec 21 10, Dec 22 3, Dec 23 15, Dec 25 5, Dec 26 8; 4,406 modal main lines; 0 < 0.5 lines, all half-point lines). All 85 events map to completed ESPN games in `nba_games.parquet` (85/85 matched; 85/85 have a box file in `data/raw/nba_box`, 44 also `data/raw/grading/espn_nba_*`).

Three **microstructure channels** (never tested before on any NBA panel in this loop; the closing-consensus vig-structure channels in round 570 were overround / vig skew / `nbooks_all` on the 2023-26 panel — disclosed overlap for the breadth look's concept only):

1. **Cross-book dispersion (`disp`).** Standard deviation (ddof=1) across bookmakers of each book's own devigged over probability at the close modal main line. Hypothesis (two-sided): when books disagree more, the consensus median may be a noisier estimate of the fair price, so realized over rates deviate from the closing consensus in a dispersion-dependent way.
2. **Book breadth (`nbooks`).** Number of distinct bookmakers quoting the close main line (1–9). Hypothesis (two-sided): consensus sharpness varies with how many books quote the line.
3. **Open-to-close probability drift (`prob_drift`).** Close consensus devig over probability minus open consensus devig over probability at the **same point** (same-point open rows only). Hypothesis (two-sided): the closing consensus may under-react (or over-react) to the day's open-to-close move, leaving a residual predictable by the drift.

- **Strongest counterargument (pre-registered):** this is a **bookmaker-close-proxy test on one fresh but small, exposed window** — 85 games over 11 PT dates (Dec 15–26, 2026), a single season slice (~2 months of a season), with outcomes already settled before this PREREG. Test folds are anchored to only ~27–28 games each, so game-cluster bootstrap CIs are wide and unstable. The comparator is the sharp closing bookmaker consensus, **not a Kalshi ask or executable price**; 0 real-Kalshi comparisons and 0 promotions follow by construction. Main lines sit near 50% (nv_over 0.10–0.67, median 0.494), so the tests cannot speak to tail calibration. Cross-book dispersion in this tape is tiny (median 0.0117, p99 0.0287) and bookmakers copy each other, so a null is the base-rate expectation after 17+ null additive-logit looks on the 2023-26 NBA panel. **No promotion regardless of sign.**
- **Prior exposure:** the `sharp_event_odds.parquet` tape was built in batch14 (Dec 27, 2026) and listed as a "what to do next" lead in round 575; no round has joined it to outcomes or scored any model on it. The Dec 2026 PT dates overlap real-Kalshi rounds 549–555/576/577 at the game level (same games), but those rounds scored Kalshi legs; this round scores sharp bookmaker lines on those games, so the underlying game outcomes are already known/exposed. Disclose: **exposed, not held-out OOS**.

## Data (read-only)

1. `research/runpod_gpu/batch14_build/data/sharp_event_odds.parquet` — `sport=="nba"`, `market in {player_points, player_rebounds, player_assists, player_threes}`, `kind in {close, open}` (main prop lines; 80,123 close rows / 52,830 open rows across 85 events).
2. `research/runpod_gpu/batch14_build/data/nba_games.parquet` — 2026-27 games from 2026-12-15 (`gid`, `date`, `start_utc`, `away`, `home`; 85 games).
3. `data/raw/nba_box/<gid>.json` (85/85 games present; `players[*].statistics[*].labels/athletes` box score) and `data/raw/grading/espn_nba_<gid>.json` fallback (44/85).
4. `research/model_continuous/round_578/` outputs only.

## Cohort construction (pre-registered)

From the tape rows above:
1. Convert American prices to implied probabilities (`price<0` → `-price/(100-price)`, else `100/(price+100)`). Keep bookmaker only if it quotes **both** `Over` and `Under` at the same `(event_id, player, market, point, kind)`; devig proportionally `p_over = imp_over / (imp_over + imp_under)`.
2. **Main line** per `(event_id, player, market)` at `kind=="close"`: the `point` with the most distinct bookmakers; ties broken by most bookmaker-rows, then the lower point. (Preflight: 4,406 lines; 4,305 unique, 101 two-way ties.)
3. **`nv_over` (p_raw)** = median across bookmakers of `p_over` at the close main line. **`disp`** = sample std (ddof=1) of `p_over` across bookmakers (non-missing only for ≥2 books: 4,217 / 4,406 lines). **`nbooks`** = number of distinct bookmakers at the close main line (1–9).
4. **`prob_drift`** = close `nv_over` − open `nv_over` at the **same `(event_id, player, market, point)`**, where the open consensus is computed identically from `kind=="open"` rows at that same point (preflight: 2,527 lines with a same-point open consensus).
5. **Event → game**: map tape `(home_team, away_team)` full names to `nba_games` abbreviations (fixed 30-team table in `extract_578.py`, 0 unmapped) and join on `(home, away)` plus nearest `start_utc` to `commence_time` (all 85 events matched; 3 same-matchup pairs within 2 days, resolved by nearest `start_utc`; deltas −15..+6 min).
6. **Outcome**: player box score from `nba_box` (primary) / `espn_nba` grading (fallback), normalized first+last name match on the event's teams; `actual` = PTS / REB / AST / 3PT-made for the four markets; drop rows where the player is absent / DNP / ambiguous or the stat is missing (non-binary DNP scalar — excluded, not scored). All points are half-integers, so **no ties**; assert `actual != point` for every scored row. `y = 1(actual > point)`.
7. Assert unique `(event_id, player, market)`; assert `gid` maps to one PT date; assert `logit(p_raw)` finite.

## Fixed folds (strictly chronological by PT date of `commence_time`; no test outcome enters any fit or standardization)

- **Fold 1:** train `pt_date <= 2026-12-18` (Dec 15–18: 2+13+3+12 = 30 games) → test `2026-12-19..2026-12-22` (4+10+10+3 = 27 games).
- **Fold 2:** train `pt_date <= 2026-12-22` (57 games) → test `2026-12-23..2026-12-26` (15+5+8 = 28 games).
- Pooled test = `pt_date >= 2026-12-19` (55 games, exposure-disclosed). Test row counts are reported after extraction; no outcome metric is looked at before the fit runs on Agent37.

## Models and metrics (zero refit on outcomes; identical family to rounds 552/556–575)

- **Baseline (per fold, training rows only):** logistic MLE `y ~ 1 + logit(p_raw) + line + market one-hot (three dummies)` with tiny ridge 1e-6 on non-intercept slopes, Newton-Raphson; convergence and max |grad| recorded.
- **Challenger (per look, per fold):** baseline + one training-standardized factor `z = (x − mu_train)/sd_train`; **no imputation** — each look is scored only on rows where its factor is non-missing (look 1: `nbooks>=2`; look 2: all rows; look 3: same-point open rows), and baseline and challenger are scored on the identical row set per look.
- **Scores:** Brier, log loss, ΔBrier and ΔLL (challenger − baseline; positive = challenger worse); hit over; mean p; game-cluster (`gid`) bootstrap 2,000 draws (seed 20261278 + look index: 20261279/80/81), 95% percentile CI, two-sided bootstrap p; **Holm step-down across the 3 looks at α = 0.05**; descriptive terciles of each factor and by-market tables.
- **Paper-only shape criterion for a "shape" claim:** (a) CI excludes 0, (b) Holm-adjusted p < 0.05, (c) the same sign of ΔBrier in both folds, (d) negative ΔBrier (challenger better).
- **No promotion** regardless of outcome (bookmaker-close proxy, exposed, fresh-single-window).
- **Leakage guard:** factor columns are pregame market-structure columns only; assert `|corr(factor, y)| < 0.25` pooled and by market; no infinite values; challenger and baseline scored on identical row sets; assert test row/fold counts match preflight; assert fits converged.
- **Off-box compute (CoS-108):** extraction is a light read-only merge (`extract_578.py`, no model fit, no bootstrap) written to `research/model_continuous/round_578/nba26_sharp_props_panel.csv` + `extract_meta.json`; the walk-forward fit, bootstrap and independent verification run on Agent37 via `research/model_researcher/cos108_offload.sh`. No heavy job runs locally.

## Registered looks (3; all exposed bookmaker-close-proxy rows, 0 real-Kalshi comparisons) — new sample `nba_2026_27_sharp_tape_microstructure_singlewf`

Capacity checked before scoring: `look_ledger.look_count('nba_2026_27_sharp_tape_microstructure_singlewf')` = **0** (planned 3).

1. `look1_cross_book_dispersion` — all markets pooled, `nbooks >= 2` rows, factor `disp`, ΔBrier vs baseline.
2. `look2_book_breadth` — all markets pooled, all settled rows, factor `nbooks`, ΔBrier vs baseline.
3. `look3_open_to_close_drift` — all markets pooled, same-point open rows, factor `prob_drift`, ΔBrier vs baseline.

If a registered look has n=0, register it with null effect/CI and n=0. Register the 3 rows under `nba_2026_27_sharp_tape_microstructure_singlewf` in `research/model_continuous/LOOK_LEDGER.jsonl` after scoring.

## Outcome metric expected counts (preflight, outcome-free)

Filled in after the light read-only extraction and before any model fit or outcome metric. See `extract_meta.json`.

## Pre-fit amendments and preflight counts (written before any model fit or outcome metric)

1. **Name-match refinement (before any fit).** The initial extraction matched box-score names on exact normalized first+last name; that dropped 54 of 4,406 modal lines (`player_absent` 43, `dnp_or_empty_stats` 11). Inspection of the 43 absent rows showed generational-suffix and short-first-name variants (e.g., `Herb Jones` vs box `Herbert Jones`, `Paul Reed Jr` vs box `Paul Reed`, `Robert Williams` vs `Robert Williams III`, `Ron Holland` vs `Ron Holland II`). Before any model fit or outcome statistic, `extract_578.py` was amended to strip generational suffixes (`jr/sr/ii/iii/iv/v`) and accept a ≥3-character first-name prefix match on the same last name. After the amendment: **4,394 settled rows / 85 games**; exclusions = `dnp_or_empty_stats` 11, `player_absent` 1; all outcomes from `nba_box` (4,394/4,394).
2. **Extraction counts (outcome-join metadata only; no fit, no factor-outcome regression):**
   - Rows by market: points 1,214, rebounds 1,163, threes 1,020, assists 997.
   - Fold buckets: `pt_date <= 2026-12-18` 1,550 rows / 30 games / 4 dates; `2026-12-19..2026-12-22` 1,407 rows / 27 games / 4 dates; `2026-12-23..2026-12-26` 1,437 rows / 28 games / 3 dates.
   - Pooled test (`pt_date >= 2026-12-19`): **2,844 rows / 55 games**.
   - Registered look test sizes: look 1 (`disp` non-missing, nbooks≥2) **n=2,723 / 55 games**; look 2 (all rows) **n=2,844 / 55 games**; look 3 (`prob_drift` non-missing, same-point open) **n=1,760 / 55 games**.
   - Factor distributions (full panel, post-amendment extraction, same as `extract_meta.json`): `p_raw` mean 0.490915, sd 0.059603, range 0.104072–0.667261; `disp` n=4,208, mean 0.012361, sd 0.005633, range 0–0.059693; `nbooks` mean 6.2756, sd 1.9606, range 1–9; `prob_drift` n=2,522, mean −0.003805, sd 0.029701, range −0.233286..+0.152631; `line_move` n=3,257 (descriptive only, 0 on 2,527 lines, nonzero lines 730).
   - Leakage guard reference correlations with `y` (full panel, not used to choose anything): `p_raw` +0.1300, `disp` +0.0193, `nbooks` −0.0146, `prob_drift` +0.0524, `line_move` −0.0242 — all well below the 0.25 threshold.
4. **Count correction note:** items 2–3 above were first appended with the pre-name-refinement counts (4,213 non-missing `disp`, 2,531 `prob_drift`, 4,406 modal lines); they were corrected to the post-amendment extraction counts (`disp` 4,208, `prob_drift` 2,522, 4,394 settled rows) after the fit, with no change to any pre-registered rule, contrast, fold or threshold. The corrected numbers equal `extract_meta.json`.
3. **Tie handling in the modal main-line rule:** preflight 101 two-way ties across 4,406 lines, resolved by most bookmaker rows then lower point (pre-registered rule unchanged); after outcome join 0 exact ties `actual == point` (all half-point lines).
