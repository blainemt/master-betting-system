# Three-tier close and ESPN post-tip pairing (Data Guardian, Dec 4 2026 8:27 AM PT)

Follow-up to Blindspots `research/blindspots/2026-12-04_espn-posttip-close-is-real-close.md` (9cb63b413). All reads used `mode=ro&immutable=1`. No shared DB was written.

NCAAB in `game_lines.db` is sport=`CBB`, season=2027 (2026-27). There is no sport named NCAAB.

## 1–2. Pairing: close_select pregame pick vs latest post-tip ESPN close-tagged row

De-vigged moneyline home p = implied(home) / (implied(home)+implied(away)). Pass: mean |diff| on pairs whose pregame pick is within 30 min of tip is <= 0.01.

| sport (db) | season | games with a close-tagged row | ML pairs | pairs with pregame within 30 min (n) | mean \|devig ML diff\| | median | pass? |
|---|---:|---:|---:|---:|---:|---:|---|
| NBA | 2026 | 324 | 215 | **37** | **0.0035** | **0.000** | yes |
| NHL | 2026 | 312 | 234 | **55** | **0.0043** | **0.000** | yes |
| CBB (NCAAB) | 2027 | 206 | 104 | **51** | **0.0017** | **0.000** | yes |

NBA matches Blindspots exactly: 215 pairs per market, n=37 within 30 min, mean 0.0035, median 0, 98 identical ML rows, post-tip fetch median 46.8 h after tip, 10/215 all-pair diffs > 0.05. The 38th game with a within-30 pregame row has no post-tip row (its latest close-tagged fetch is still pregame), so it is not in the pair set.

All three sports pass, so tier (b) is allowed for NBA, NHL, and NCAAB.

## 3. Three-tier close (`close_three_tier.py`)

Rule, per game and market: (a) recorder Pinnacle, else FanDuel, latest fetch at or before tip and within 30 min; (b) else ESPN post-tip close (sport passed); (c) else close_select, flagged stale, with minutes-before-tip. `lead_min` is minutes before tip; for tier (b) it is negative (fetch was after tip; the value is the frozen close, not an in-game line).

Pinnacle ladder rows are reduced to the main line (home/over price closest to -110, with the matching away/under). FanDuel already stores a single line. snapshots.db has no CBB/NCAAB league, so NCAAB has no tier (a).

Universe = `game_events` for that sport/season (NBA 324, NHL 312, CBB 252). CBB has 252 events but only 206 with any close-tagged `game_lines` row.

### Tier counts (rows = 3 markets × games)

| sport | games | a (recorder near-tip) | b (ESPN post-tip close) | c (close_select, stale) | none |
|---|---:|---:|---:|---:|---:|
| NBA | 324 | 531 rows / 177 games | 435 / 145 | 6 / 2 | 0 |
| NHL | 312 | 471 / 157 | 453 / 151 | 12 / 4 | 0 |
| NCAAB | 252 | 0 (no recorder CBB) | 498 / 170 | 104 / 36 | 154 rows / 46 games with no close on any market; 16 further games have spread+total but no ML |

NBA and NHL have no mixed-tier games (all three markets land in the same tier). NBA tier (a) is all Pinnacle (median lead 5.8 min). NHL tier (a) is 468 Pinnacle + 3 FanDuel (median lead 4.9 min).

Tier (c) nuance, as of 8:27 AM PT Dec 4:
- NBA's 2 and NHL's 4 tier-(c) games are all **tonight's not-yet-tipped games** (lead ~24–27 h). They are not missing historical closes; the T-30 recorder window has not opened and there is no post-tip row yet.
- NCAAB's 36 tier-(c) games: 12 not-yet-tipped tonight, 4 already played with a within-30 pregame close (lead as tight as 7 min), and 20 already played with a staler pregame lead. The 4 near-tip rows are still flagged stale, per the specified rule, because (b) requires a post-tip fetch.
- NCAAB `none` games are mostly non-D1 or unpriced games with no ESPN close field and no tip in notes (and no snapshots coverage).

## Files
- `research/data_guardian/close_pairing.py`
- `research/data_guardian/close_three_tier.py`
- `research/data_guardian/close_three_tier_nba_2026-27.csv`
- `research/data_guardian/close_three_tier_nhl_2026-27.csv`
- `research/data_guardian/close_three_tier_ncaab_2026-27.csv`
- this note

Suggested next step (Codex Manager, from Blindspots): re-score the R1464 2026-27 DK look on (a)/(b) vs close_select and check for verdict flips.
