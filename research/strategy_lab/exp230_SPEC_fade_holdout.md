# Exp 230 SPEC (full spec written 7:06 AM PT Dec 9 2026; number claimed by stub in commit just before): IDEA-303 fade holdout + V-303a, Oct 21 - Dec 2 ladder snapshots
Paper only. Script exp230_fade_holdout.py (extract | count | fetch | score). Outputs exp230_fade_holdout_counts.json, exp230_fade_holdout_results.json/.md, exp230_data/ (cache, not committed). Hash-locked in exp230_SHA256.txt BEFORE extract/count/score. Never recurse over data/; the only data file opened is data/snapshots.db with mode=ro, table kalshi_ladder_snapshot, raw_json never selected.
Data: games with start_utc in [2026-10-21, 2026-12-03T00:00Z) (same slice as Exp 229; disjoint from the Dec 3-8 in-sample of Exp 225/228). Leagues nba, nhl, nfl (props ladders; no CBB). Snapshot cadence is whatever the ladder recorder produced.
## Definitions (identical to Exp 225/228 except the quote source)
- Leg = (ticker, side yes|no), side bid/ask from yes_bid/yes_ask or no_bid/no_ask. Unique legs.
- early = the EARLIEST snapshot with lead >= 8h before start_utc (largest lead); late = the LAST snapshot with 0 < lead <= 3h. Both need non-null bid/ask, bid>0, ask-bid <= 6c at both times. Late ask in [0.70, 0.99).
- drift d = 100*(late mid - early mid) cents. FADED d<=-4; FLAT -2<d<2; STEAMED d>=+4.
- Settlement: Kalshi public results (exp229 cache first; missing events via public unauthenticated GET). Legs without a yes/no result are excluded and counted.
- e = y - a - 0.07*a*(1-a) at the late ask a, in cents. Game cluster = ticker segment 2; date cluster = PT date of start_utc. Bootstrap 2000, seed 20261209.
## Step one (no outcomes): counts
markets/sides with both windows; both narrow; late ask .70-.99; faded legs/games/dates overall, in band .74-.82, by league. STOP RULE: if faded legs (late ask .70-.99) < 100 -> write INCONCLUSIVE (insufficient coverage), report counts, do not score.
## Primary (only if >=100 faded legs)
Band late ask .74-.82 inclusive; ONE LEG PER GAME with the V-295c picking rule (FADED most negative drift, FLAT largest |d|, STEAMED most positive; ties by ticker, side). FADED vs band-matched FLAT. Also all legs and unmatched all-asks as context. STEAMED vs FLAT = V-300a on the holdout.
PASS rule (pre-stated): FADED e > 0 with date-clustered 95% CI lower > 0 AND FADED-FLAT > 0 with date-clustered CI lower > 0 AND the same positive sign (FADED e > 0 and FADED-FLAT > 0) in NBA and NHL one-per-game. If NBA or NHL has <10 faded games or <10 flat games in band, the league check is unavailable and the verdict is INCONCLUSIVE at best. Game-clustered CIs reported alongside. n_days<14 would be TOO SHORT (this slice spans ~33 dates).
V-303a: the same FADED/FLAT/diff per league nba, nhl, nfl (NFL has few dates; flag).
Alt-rung skew (descriptive): ladders list many rungs per player; report yes/no share, series mix, legs per game and mean early lead for faded vs flat in band, so a rung-structure artifact can be spotted. A ladder holdout is also a different quote source (recorder snapshots, not tracker rows), different markets (no CBB) and has long early leads (earliest snapshot, possibly days before tip).
## m
Cells counted by the script registry, added to 3,753 (= 3,693 start + 22 Exp 229 + 34 Exp 228 retro cells + 4 Exp 228 pre-registered forward tests; the routine's 3,715 counted Exp 229 only). Step-one counts are not cells.
## Gates
Exploratory, no construction change; eval_set/grade.py gate does not apply.
