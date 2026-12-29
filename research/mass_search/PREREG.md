# MASS SEARCH — preregistration (frozen 2026-11-24 ~3:30 PM PT, before the first pass)

Owner: Grok (head coach). Paper research only. **This harness never places bets, never edits live
promotion rules, never touches the recorder, stall_watchdog, the :8787 app, forever2.sh/watchdog, or
`*.box-store-snap-*` files.** All database reads are SQLite `mode=ro`.

Any change to the rules below needs a new dated section at the bottom (PREREG amendments), a bump of
`PREREG_VERSION` in `search.py`, and the test counter keeps counting (amendments never reset it).

## 1. Data families (inputs only; pregame-available features only)

**K = Kalshi player-prop / game-line legs** from the paper trial
`data/paper_trial_2026-11-06_to_2026-12-05/days/*/candidates.json.gz` (frozen ~11 AM PT, before the
first start) joined on (day, ticker, side) to the latest `leg_grades_*.json.gz` (Kalshi settlement).
- Price = the frozen taker ask (`ask`) for the side. Outcome = grade win/loss; void/pending dropped.
- Leakage guards: row dropped if `source_fetched_at` ≥ start or `frozen_at_pt` ≥ `start_pt`. No
  feature uses anything observed after the freeze. Rest/back-to-back come from the schedule
  (`master.db.events`, previous game dates only).

**G = Book game lines** from `data/game_lines.db` (`book_or_source='nflverse'`, NFL closing
spread/total with real posted prices, `is_close=1`, `price_assumed=0`; nflverse moneyline with
unspecified timing kept as market `ml_untimed`), joined to `game_results`. Context from
`game_context` restricted to pregame fields (rest days, division game, roof, surface, week, game
type). Weather/temperature/wind are excluded (observed at game time). Pushes are dropped. These are
sportsbook prices, not Kalshi; a G survivor is research context, not a Kalshi bet.

## 2. Splits (chronological; computed fresh each pass)

- K: distinct settled days sorted. Holdout = last max(3, round(0.25·D)) days; validation = the
  preceding max(3, round(0.25·D)) days; discovery = the rest. (First pass D=14: discovery Nov 6–14,
  validation Nov 15–19, holdout Nov 20–23.)
- G: discovery seasons ≤ 2016, validation 2017–2020, holdout 2021+.
- Search (cell enumeration, p-values, BH) uses discovery rows only. Validation and holdout rows are
  read only for cells that already passed discovery BH (stage 2 in code).
- Honest caveat: the Codex loop has already looked at these paper-trial days in other studies, so
  the holdout is sealed for *this harness*, not for the whole program. The real seal is forward:
  every survivor is frozen with a timestamp and only days settled after the freeze count toward
  promotion.

## 3. Hypothesis space

A hypothesis = "bet every leg in cell C at the taker ask, 1 contract." A cell is a conjunction of
1–4 dimension=value conditions (all combinations of up to 4 of the binned dimensions listed in
`search.py:K_DIMS` / `G_DIMS`). Profit per contract: win `1-ask-fee`, loss `-ask-fee`, fee =
ceil(100·0.07·P·(1−P))/100 (Kalshi taker, 1-contract rounding = conservative). For G, profit uses
decimal odds from the posted American price, stake 1.

A cell is **tested** iff discovery N ≥ 100 legs and ≥ 20 distinct games (K) / N ≥ 150 and ≥ 100
games (G). Every tested cell counts toward m, whatever its sign.

## 4. Statistics

- Discovery: one-sided test of mean profit > 0, game-clustered (CR0 · G/(G−1)) SE, Student-t with
  G−1 df. Benjamini–Hochberg at q = 0.10 across **all tested cells of both families in the pass**
  (one family). Benjamini–Yekutieli count also reported.
- Validation: same cell, ROI > 0, N ≥ 30 legs, ≥ 8 games (G: N ≥ 50, ≥ 30 games).
- Holdout: same cell, ROI > 0, N ≥ 30 legs, ≥ 8 games (G: N ≥ 50, ≥ 30 games).
- Bootstrap: 2,000 game-cluster resamples of ROI on validation+holdout pooled; SURVIVOR requires the
  95% lower bound > 0.
- **SURVIVOR** = BH pass + validation pass + holdout pass + pooled bootstrap lower bound > 0 +
  still ROI > 0 after +1¢ ask slippage on val+holdout.
- **LEAD** = BH pass + same-direction in validation and holdout, but fails a CI/slippage/N gate.
- Null simulation each pass: 2 block-permutation runs (outcomes shuffled within day × 5¢ price
  block) through the identical discovery+BH pipeline; reported as expected false discoveries.

## 5. Simulations attached to SURVIVORs and LEADs

- Fill/fee: ROI at ask +0/+1/+2¢, fee rounding per contract vs per 10-contract order.
- Parlays: random 2/3/4-leg combos built only from cell legs on validation+holdout days, separate
  cross-game and same-game draws, actual joint outcomes (keeps real correlation), payout =
  haircut·Π(1/ask) with haircut ~ U[0.91, 0.96] and fee on the combo price; day-bootstrap CI of EV.

## 6. Outputs and promotion

- Every pass appends its test counts to `TEST_COUNTS.csv` (cumulative m across passes is shown in
  LEADERBOARD.md; nothing is ever reset).
- `registry.parquet` (+ `registry.csv`): one row per pass per BH-passing cell plus the top 50 by
  discovery p, with all split stats.
- SURVIVORs get `survivors/MS-R<n>_SURVIVOR.md` (frozen rule + timestamp) and a pointer in
  `research/edge_lab/` and NEXT_FOCUS.md.
- **Promotion to real money is never done by this harness.** A SURVIVOR is a candidate for the
  existing OOS promotion rule only (forward, after the freeze: ≥ 200 settled legs / ≥ 100 games and
  hit-rate CI above break-even), run by the existing loop.

## PREREG amendments
(none)
