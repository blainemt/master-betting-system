# Preregistration: paper:gap_scan (sharp-vs-soft probability gap scanner)

Registered 2026-10-21 ~12:50 PT, before any gap_scan pick was frozen and before any outcome of the 2026-10-21 slate existed. Frozen; amendments need a separately dated addendum and a separate cohort tag.

## Question
Blaine's north star: lines whose venue break-even is ~50% (or lower) but whose true probability is far higher. Gaps that large should only come from (1) a venue price left stale after news, (2) a soft venue (Dabble, Underdog, Kalshi) disagreeing with the sharp consensus, (3) a Kalshi/alt strike priced off a wrong distribution. Do frozen pregame gaps of >= 5 probability points, measured against the sharp fair at the exact strike, realize hit rates above the venue break-even and positive CLV?

## Data (read-only, no new network calls, zero Odds API credits)
- Recorder `data/snapshots.db`: `line_snapshot` (Pinnacle, FanDuel, Bovada, Dabble, Underdog), `kalshi_ladder_snapshot` (Kalshi player-prop ladders), `news_event`.
- App `data/master.db`: `quotes` (same books as captured by the app; Kalshi ML/SPREAD/TOTAL with executable `ask`), `events` (authoritative start), `pick_log` (model overlay).
- DraftKings is never used as a reference (403 policy; no evasion).
- Per (source, event, market, player) only the latest capture is used (rows within 180 s of that source's latest fetch). Pregame only: event start >= now + 3 min.

## Sharp fair probability at the exact strike (frozen)
1. **Exact strike**: Pinnacle two-sided quote at the identical event/market/player/line, power de-vig (`app.novig`).
2. **Ladder interpolation** (strike Pinnacle doesn't list): anchor = the Pinnacle two-sided line nearest the strike for that player/market (props) or game market; fair P(strike) from `models.lab.kalshi_alt.fair_probability` (Addendum A distribution, frozen): player counting props = negative binomial with mean solved to the anchor no-vig and dispersion from the earlier-season artifact `models/lab/artifacts/kalshi_alt_dispersion.json` (2023–24 fits). Markets without a fitted dispersion use a documented fallback, tagged `dist:fallback`: NBA combos (PR/PA/RA/PRA) borrow the NBA points dispersion of the same 10-unit bucket; NBA steals/blocks, NHL goals/assists/points/saves and NFL receptions/TDs use Poisson (r = 1e6); NFL yardage markets are **not interpolated** (exact strike only). Spreads: normal, sd NBA 12.5 / NFL 13.5; NHL spread uses Skellam with total mean from the Pinnacle total anchor; totals: normal sd NBA 18 / NFL 10, NHL Poisson. Interpolation is only used for |strike − anchor| <= 2 fitted sd.
3. **Fallback reference** when Pinnacle has no quote for that player/market: FanDuel and Bovada both two-sided at the exact strike, median power de-vig (tagged `ref:FD+BOV`). One book alone is not a reference.

## Venue break-even (frozen)
- Dabble / Underdog: 1 / decimal(shown American price) of the selected side — the leg's price-implied probability including the venue's vig. (Dabble standard ±100-ish legs: also recorded vs the Dabble best all-in break-even, 53.4%, and 2-leg 57.7%, descriptive only.)
- Kalshi: ask + 0.07·ask·(1−ask) (per-contract taker fee approximation). Rows with no ask, ask >= 0.99 or ask size < 1 are ineligible.
- gap = sharp_fair − venue_break_even (probability points). Logged iff gap >= 0.05.

## Tags (frozen at freeze time)
- `paper:gap_scan`, `gap_bucket:[5,10)|[10,20)|[20,30)|30+`.
- Cause (first that applies): `cause:stale-after-news` (a `news_event` for the same event's team or player first seen after the venue quote's capture and at/before the reference capture), `cause:ladder-interpolation` (fair needed step 2), else `cause:venue-disagreement`.
- `age:<15m|15-60m|1-3h|3h+` = now − venue quote capture; `ref_age:` likewise for the reference; `skew_min:` = |venue capture − reference capture| minutes.
- Artifact flags (frozen, not used to drop rows except where noted): `artifact:ref-stale` (reference > 3 h old), `artifact:skew` (> 60 min), `artifact:extreme-fair` (fair < .03 or > .97), `artifact:player-out` (latest news status out/doubtful → likely void), `artifact:far-strike` (> 1.5 sd from anchor). Underdog/Bovada groups with two different prices for the identical leg in one capture are **dropped** as ambiguous parses.
- Model overlay: latest frozen `pick_log.model_prob` for the identical leg (descriptive only).
- Cross-refs: `r3:pinnacle_vs_dabble` on Dabble rows meeting R3 idea-3 criteria (exact strike, Pinnacle capture within 10 min, fair >= .58); `news_event:<id>` on news-caused rows (paper:news_lag keeps its own trigger and cohort).

## Freeze rule
One frozen row per (leg_key, venue): the first scan where the gap >= 5 pts, pregame, via `edge_log.log_legs` (immutable pick_log + p0 ledger, with source quotes and timestamps in `book_prices_json`). Later scans never overwrite or add a second row for the same leg/venue.

## Evaluation (per gap bucket and per cause; also overall)
- Result graded by the existing grader. Hit rate with Wilson 95% CI and a game-clustered bootstrap CI.
- ROI per leg at the venue break-even price (win pays 1/be − 1, loss −1; for pick'em venues this is a single-leg proxy, ticket returns remain the true measure).
- CLV: sharp fair at the same strike from the last pregame capture (same method as entry) minus entry venue break-even; CLV win = > 0. Also report fair drift (close fair − entry fair).
- **Go rule per gap bucket**: N >= 200 settled, realized hit-rate 95% CI lower bound > the bucket's mean venue break-even, mean CLV > 0 with CLV win-rate 95% CI excluding 50% favorably, and no integrity faults. Stop rule: N >= 100 and hit-rate CI upper bound < mean break-even, or CLV win-rate CI upper bound < 50%.
- No automatic promotion; no threshold changes after seeing outcomes; artifact-flagged rows are reported both included and excluded (primary = included, as frozen).

## Known risks stated in advance
Most large gaps are expected to be artifacts: mismatched player/market mapping, Underdog/Dabble boosted or discounted variants, stale reference captures, players ruled out (venue voids), and interpolation error far from the anchor. The artifact tags exist so that this is measurable rather than argued.

## Addendum 1 (2026-10-21 ~12:55 PT, before any paper:gap_scan row was frozen; no outcomes exist)
A dry-run scan (no freezing) exposed a parser artifact: `feeds/parsers.py` mapped Underdog period / first-scorer / longest / fantasy contracts onto full-game markets by substring match (e.g. "1st Period Shots on Goal" 0.5 → full-game SOG 0.5 at +135; "1Q/1H Receptions" → full-game receptions). These produced every 20+ pt gap in the dry run. Fixes, frozen before the first freeze: (1) the Underdog parser now skips period/1Q/1H/1st…/first/last/longest/fantasy/blocked contracts; (2) the scanner re-parses each stored Underdog capture's raw payload (`raw_blob`, same fetched_at) with the fixed parser and keeps only contracts it still emits; with no raw payload, an Underdog player/market is kept only if that capture shows a single line. Thresholds, buckets, causes and go/stop rules are unchanged.

## Addendum 2 (2026-10-21 ~13:05 PT, before any paper:gap_scan row was frozen)
Descriptive sub-tag only (no change to cause precedence, buckets or go/stop rules): `venue-unmoved-after-sharp-move:<min>` when, at an exact Pinnacle strike, the reference no-vig fair moved >= 3 pp to its current level and the venue's price at that strike has been identical in every capture since before that move. Reported as a separate slice; it is the recorder-observable form of "stale price" when no news_event fired.

## Addendum 3 (2026-10-21 ~13:05 PT, AFTER the first 81 rows froze at 12:56 PT; no outcomes exist yet)
The Dabble payout worker (`dabble_payouts.py`, research/edge_lab/DABBLE_PAYOUT.md) established that Dabble US payouts are fixed leg-count multipliers, and non-near-even per-leg prices are Boosted/Shielded "Adjusted Picks" whose multiplier the feed doesn't expose. So the frozen Dabble break-even (1/decimal of the shown price) is not a verified payout for non-near-even legs. From now on, every Dabble row also carries `artifact:dabble-adjusted-multiplier-unknown` when either side's shown price is not within ±3 pp of 50%, plus a descriptive `dabble_2pick_gap_pts:` (fair − 57.74%, the 2-pick All-In fixed break-even). The primary cohort and go rule are unchanged; Dabble results will be reported (a) as frozen, (b) restricted to near-even legs, (c) against 57.74%. The 81 rows frozen before this addendum lack these two tags; they'll be computed at review from their frozen quotes (both sides are in book_prices_json only for the reference; Dabble's opposite side is recoverable from stored quotes at the frozen capture time).
