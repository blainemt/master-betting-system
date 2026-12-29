# PREREG — Firecrawl pregame data sources (registered Nov 24 2026 ~9:00 PM PT, before any outcome was looked at)
Data: research/firecrawl_sources/fc_signals.db (docs, mentions, picks, consensus, schedule, players). Prices: Kalshi data already in the repo (master.db / snapshots as used by the lanes). Paper only.

## No-lookahead rule (binding)
A row is usable for a game only if `published_before_tip=1` (picks/mentions) or `scraped_before_tip=1` (consensus) AND its known time is ≥ the decision lead (default 30 min before tip; also report 90 and 5 min).
Known time = tz-aware publish meta (YouTube datePublished, article:published_time, monitor check finish) → else end-of-day PT for date-only items → else scrape time. `actionnetwork_close` rows (backfilled final pregame %) may only be paired with prices observed ≤ 5 min before tip and are labelled CLOSE-ONLY.

## Splits (by game date, PT)
- Discovery: Oct 21 – Nov 15 2026 (backfill). Validation: Nov 16 – Nov 23 (backfill; matches the 18,244-leg calibration set). Sealed forward holdout: Nov 25 – Dec 21 2026 (forward captures only; do not peek before Dec 22).
- Other sports: same discovery/validation cut at Nov 15/Nov 23; NFL forward holdout = Weeks 13–16; MLB starts when its season does (new prereg needed before first test).

## Hypotheses (each tested in BOTH directions; one family; Benjamini–Yekutieli q=0.10 over every test actually run, count reported)
F1 Tout/podcast picks (picks table, mapped to the Kalshi prop/game-line rung nearest the stated line): FOLLOW (buy YES on the pick side at ask) vs FADE (buy the other side). Metric: hit rate − Kalshi mid-implied at decision time, EV after fee 0.07·P·(1−P) and +1¢ stress; also Brier/log-loss of blend(Kalshi mid, pick indicator) vs Kalshi mid alone. Sub-cuts: per channel (≥30 picks), pick consensus (≥3 independent shows same side), over vs under picks.
F2 News speed: exact-timestamped status news (mentions signal_type out/doubtful/questionable/rest/min_restriction/return/starting) → does the affected player's and teammates' Kalshi props reprice within 5/15/60 min? Trade at the first ask after publish vs settlement. Both directions: under-reaction (buy the news-favoured side) and over-reaction (fade the move after it happens).
F3 Public betting split (Action Network tickets% / money%): follow vs fade the ticket-heavy side (≥70%), and follow vs fade the money-minus-tickets divergence (≥15 pts) on Kalshi game lines (ML/spread/total). Forward snapshots for any lead; CLOSE-ONLY rows only for ≤5 min leads.
F4 Hype volume: count of pregame mentions of a player across videos/podcasts/social/forums in the 24h before tip (z-scored vs his own trailing 10 games). Test popular-over bias: overs on high-hype players are overpriced (fade) vs information (follow).
F5 Monitor change events (CBS injuries / RotoWire lineups diffs, AI-judged news monitor): same as F2 with monitor first-seen times; report median lag between monitor detection and Kalshi repricing.
F6 Pick-extracted injury/rotation notes (picks JSON injury_or_rotation_notes) as a feature for minutes-sensitive props (both directions).

## Model rule
Signals are model INPUTS (Blaine Nov 22): never a standalone "fade the public" rule. Promote a feature only if it improves OOS log-loss/Brier vs the Kalshi mid AND survives BY + game clustering + bootstrap CI + +1¢ stress on validation, then confirms on the sealed forward holdout.

## Clustering / inference
Cluster by game (all legs of one game = one cluster); bootstrap 2,000 cluster resamples; report n games, n legs, effect, 95% CI, BY-adjusted p.
