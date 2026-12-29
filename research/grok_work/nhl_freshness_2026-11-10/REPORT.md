# NHL team-history freshness (Nov 10, 2026, ~8:00 AM PT)

Grok Bot by hand (no Codex). Paper only, no bets. Continues `../freshness_2026-11-10` (NBA), whose open item was "NHL/CBB history just as stale; only an abstain guard".

## Pre-stated criterion
Before wiring an NHL refresh: finals from each evidence source must match the snapshot on every overlapping game, and the refreshed history must cover every regular-season game in the official NHL schedule receipts for Nov 1–9.

## Result: criterion met
- Recorder ESPN NHL scoreboard finals: 51/51 overlapping gids match the snapshot (teams, scores incl. OT/SO, PT date) once ESPN aliases LA/NJ/SJ/TB map to LAK/NJD/SJS/TBL (12 "mismatches" were aliases only). The recorder alone covers only 68 finals since Oct 21 (misses 48 snapshot games), so it can't be the only source.
- master.db `events` (completed=1): 70/70 overlapping gids match on scores. `updated_at` is the last update, so as a known-at time it's conservative (proxy, flagged).
- Refreshed history vs official NHL schedule receipts (recorder "NHL schedule", gameType 2): Nov 1–9 every day 100% present (5,4,11,4,11,3,12,6,3 games), 0 missing. 35 finals appended Nov 4–9 PT.

## Shipped (correctness fix, no promotion)
- `models/history_freshness_nhl.py`: point-in-time refresh (recorder first, master.db proxy), append-only, unresolved-gap check (a scheduled game started >6 h before as_of with no known final makes both teams stale), CLI `python3 -m models.history_freshness_nhl` → FRESH exit 0 / STALE exit 2.
- `models/gamelines_certified.py::probability()`: NHL now uses the refreshed history and abstains on StaleHistoryError, replacing the blanket ">3 days old → abstain". CBB still abstains (no refresh source yet).
- Tests: `tests/test_history_freshness_nhl.py` (5 new); the old NHL-abstain test was rewritten for the new behaviour. 844 pass (freshness + gamelines suites).
- Live picks unchanged: all 96 game-line cells are uncertified, so `probability()` returns None before reading history.

## Point-in-time finding
At 1 PM PT Nov 8 the check correctly raises STALE for 24 teams: during the ~48 h box freeze the Nov 6–7 finals weren't recorded until Nov 9. Any NHL forecast made then would have been stale; now it would abstain.

## Held-out comparison (complete-refresh arm, 35 NHL games Nov 5–9 PT)
| | ML home log loss | ML Brier | Total o5.5 log loss | Brier |
|---|---:|---:|---:|---:|
| stale (Nov 4 snapshot) | 0.62478 | 0.21717 | 0.66749 | 0.23754 |
| fresh | 0.61706 | 0.21375 | 0.66514 | 0.23651 |
Mean shift 1.98 pt, max 7.26 pt. Fresh is slightly better on both, but 35 games is far too few to call, and no market baseline was scored here. promotion=false.

## Next
- CBB refresh (master.db events likely the same route; needs CBB team-id mapping and features like raw_margin).
- Score fresh-vs-stale NHL against captured Kalshi/market prices on Nov 10+ with fresh arm frozen pregame.
