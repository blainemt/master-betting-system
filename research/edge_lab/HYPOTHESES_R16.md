# Edge R16 preregistration — Kalshi vs sportsbook median-consensus divergence (2026-11-14 ~5:40 PM PT, Grok Bot, no Codex)

Committed BEFORE any R16 extraction, matching, fit or outcome comparison. Zero network, zero Odds API.
Paper only: no frozen lists, bet files, placement code or live outputs touched.

## Why this is new (precheck)
Grepped NEGATIVE_RESULTS.md (R1–R15, W-waves) and edge_lab files. Adjacent prior work:
* gap_scan (PREREG_GAP_SCAN.md, Oct 21): forward paper monitor of venue-vs-**Pinnacle-exact / NB-interpolated** gaps
  ≥5pp, dominated by Dabble rows; reviewed only as monitoring stats in RESULTS_R5 (no settled Kalshi-ask ROI test).
* W40 (Oct 29): **model** soft floors vs stored book prices (n ≤ 28 per date), not Kalshi-price-vs-book.
* W42: per-book agreement for big model-gap Less picks (model-driven).
* Hunt B (today): static category scan of the last Kalshi quote (no book input). R15: Kalshi own price path.
Not yet tested: direct settled-ROI test of buying the Kalshi side whose **ask+fee is below the de-vigged
median of ≥2 sportsbooks at the exact same strike** at the last pregame Kalshi quote, plus whether the book
median adds OOS log-loss information over a recalibrated Kalshi mid. Hunt B B1–B4, H_SPREAD and Hunt A forward
preregs are NOT retested (they are distinct last-quote category claims; R16 conditions on book divergence).

## Universe
* Kalshi: `kalshi_ladder_snapshot` (data/snapshots.db, read-only), NBA + NHL `PROP:*` tickers with `line == threshold − .5`
  (Kalshi "N+" = Over N−.5). Executable quote = LAST pregame snapshot (fetched_at < start_utc). YES ask = yes_ask;
  NO ask = 1 − yes_bid. Fee = ceil(7·p·(1−p))/100 per contract (as R15).
* Books: `line_snapshot` rows from Pinnacle, FanDuel, Bovada only (DFS venues Dabble/Underdog excluded), same
  event_id, market, normalized player name, exact same line, both over and under present in the same fetch.
  Timestamp-safe: book fetch ≤ Kalshi last-quote fetch time AND < start, and ≥ Kalshi last-quote time − 120 min.
  Per book take the latest such pair; multiplicative de-vig; consensus = median across books; **require ≥2 books**.
* Settlement: cached hunt_b_settlements.json (no new fetches). yes/no for fitting; scalar (DNP/void) enters ROI at its
  settlement value and is excluded from fits/LL.
* Games with PT start date Oct 21 – Nov 13 2026. Game cluster = event_id.

## Hypotheses / endpoints (6, one BH family q = .10)
Edge_YES = nv_over − (yes_ask + fee); Edge_NO = nv_under − (no_ask + fee). Bet the side with the larger edge if it
exceeds X; one $1-risk-normalized contract per ticker (ROI = (payoff − ask − fee)/(ask + fee), averaged per bet).
* R16-01 NBA props, X = 3pp, ROI at Kalshi ask+fee.
* R16-02 NBA props, X = 6pp.
* R16-03 NHL props, X = 3pp.
* R16-04 NHL props, X = 6pp.
  (Fixed thresholds — no fitting, so every date is out of sample.)
* R16-05 NBA dLL: walk-forward (fit on PT dates < d, test d = Oct 28…Nov 13) logistic
  y ~ 1 + logit(kalshi_mid) + logit(book_nv_over) vs baseline y ~ 1 + logit(kalshi_mid), per-ticker mean log-loss gain.
* R16-06 NHL dLL: same.
Inference: game-clustered bootstrap, 4,000 reps, seed 16, 95% percentile CI; one-sided p = share of reps ≤ 0;
BH across all 6 endpoints.

## Gates
* Statistical survivor: q ≤ .10 and CI lower bound > 0.
* GO (paper): survivor AND ≥ 200 bets AND ≥ 100 games (ROI endpoints) / ≥ 100 OOS games (dLL endpoints).
* Live promotion additionally requires beating the current live model OOS on the same contracts (paired, CI excl. 0)
  — if no paired live-model probabilities are available timestamp-safe, NO promotion; at most a prospective prereg.
* Descriptive only (no p/q): Pinnacle-only consensus, side split (YES vs NO), market-type split.

## Addendum A (2026-11-14 ~5:55 PM PT) — coverage finding, before running any sensitivity outcome
Primary run done (results stand as registered). Coverage diagnostic: FanDuel rows are one-sided (alt Overs only), so
the "≥2 two-sided books" rule leaves only Bovada+Pinnacle NBA main lines (≈1.1k tickers) and zero NHL (Pinnacle is the
only two-sided NHL book). Exploratory sensitivity S1 (NOT part of the BH family, cannot produce GO/promotion; at most
a prospective prereg): identical endpoints R16-01..06 with **≥1 two-sided book** (median of available = the single book
when only one). Same thresholds, windows, bootstrap, seed. Reported with its own BH over the 6 S1 endpoints, flagged
exploratory.
