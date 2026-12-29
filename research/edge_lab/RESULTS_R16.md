# Edge R16 results — Kalshi vs sportsbook median-consensus divergence (2026-11-14 PT, Grok Bot, no Codex) — NOT_GO

Prereg d8125367 (HYPOTHESES_R16.md), committed before extraction/tests; Addendum A d8982253 (exploratory ≥1-book
sensitivity, declared before running it). Zero network / zero Odds API calls. One read-only pass over
kalshi_ladder_snapshot (NBA/NHL PROP tickers, line = threshold − .5) and line_snapshot (Pinnacle/FanDuel/Bovada);
settlements from cached hunt_b_settlements.json. Games Oct 21–Nov 13 PT. Bets at last-pregame Kalshi ask + fee; book
pairs timestamp-safe (≤ Kalshi quote time, ≤120 min older, pregame), multiplicative de-vig, median across books.
Game-clustered bootstrap 4,000 reps (seed 16); BH q=.10 over 6 endpoints. Files: r16_extract.py, r16_run.py,
results_r16.json (primary), results_r16_s1.json (exploratory).

## Primary (registered: ≥2 two-sided books)
45,560 Kalshi prop tickers → 1,076 usable rows (19,027 no exact-line book; 22,530 <2 two-sided books; 125 last quote
post-start; 2,802 out of date range). **FanDuel rows are one-sided (alt Overs only)**, so ≥2 books = Bovada+Pinnacle
NBA main lines only; NHL has only Pinnacle two-sided → NHL endpoints empty.

| ID | Endpoint | Bets(or tickers)/games | ROI at ask+fee [95% CI] / dLL | q | Verdict |
|---|---|---:|---|---:|---|
| R16-01 | NBA props, edge>3pp | 13/9 | −48.6% [−100, +25.7] | 1.00 | NOT_GO (underpowered) |
| R16-02 | NBA props, edge>6pp | 1/1 | −100% | 1.00 | NOT_GO (empty) |
| R16-03 | NHL props, edge>3pp | 0/0 | — | 1.00 | NOT_GO (no data) |
| R16-04 | NHL props, edge>6pp | 0/0 | — | 1.00 | NOT_GO (no data) |
| R16-05 | NBA dLL book-median over recal Kalshi mid (walk-fwd) | 758/76 | −0.00077 [−0.00208, +0.00048] | 1.00 | NOT_GO |
| R16-06 | NHL dLL | 0/0 | — | 1.00 | NOT_GO (no data) |

## Exploratory S1 (≥1 two-sided book; not in BH family; cannot promote)
9,564 rows.

| ID | Bets/games | ROI [95% CI] / dLL | q(S1) |
|---|---:|---|---:|
| S1-01 NBA >3pp | 323/81 | −5.0% [−21.4, +12.8] | 1.00 |
| S1-02 NBA >6pp | 67/31 | +13.8% [−33.5, +72.7] | 1.00 |
| S1-03 NHL >3pp | 17/13 | −22.1% [−100, +54.9] | 1.00 |
| S1-04 NHL >6pp | 1/1 | −100% | 1.00 |
| S1-05 NBA dLL | 6,502/95 | −0.00085 [−0.00247, +0.00104] | 1.00 |
| S1-06 NHL dLL | 2,002/78 | −0.00076 [−0.00334, +0.00179] | 1.00 |

* Kalshi prop asks are almost never ≥3pp below the de-vigged book (NBA 323 of ~7k matched rungs, mostly Bovada-only
  YES legs); when they are, buying them doesn't pay (−5%). Book median adds no OOS log-loss information over a
  recalibrated Kalshi mid in either sport (both CIs span 0, point estimates negative), even though in-sample the NHL
  fit leans on the Pinnacle price (coef .97 vs .17 for Kalshi mid) — i.e. Kalshi already tracks the book.
* Descriptive: S1-01 YES −1.1% (287) / NO −36% (36); Pinnacle-only subset −64% (18). Nothing near the 200-bet /
  100-game gate except S1-01 bets (81 games). No survivor at any level; nothing promoted; no live changes.
* Data gap for any future version: no two-sided FanDuel prop capture and NHL single-book coverage. Not worth a
  prospective prereg at current coverage.
