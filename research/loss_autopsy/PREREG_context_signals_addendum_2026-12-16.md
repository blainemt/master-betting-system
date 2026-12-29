# PREREG addendum — LA-2 context signals, Wed Dec 16 2026, ~7:05 PM PT

Committed BEFORE any OOS evaluation (no outcome-by-flag numbers had been computed). Between the main prereg (commit 9da667ff2) and this file I built features and looked only at coverage and flag rates, not hit rates. Clarifications and two new dimensions (Blaine 6:51 PM PT via Grok Bot, the MIL@HOU Kuzma/Sengun example).

## Clarifications (fixed now)
- Distinct-leg flags come from the leg's earliest-placed ticket slot (matters only for #5, #13, #14, which use the placement time).
- #4 needs >= 5 prior games (not 8); the other base-dependent flags still need >= 8.
- #5 NHL: ESPN NHL feed lists absences as "Out" or "Injured Reserve"; both count as out. High-usage = mean over the team's last 5 games with missed games counted as 0 (so long-term absences are not a "new" vacuum).
- #7 NHL props: the puck line is always 1.5, so the spread rule is replaced by the moneyline: NO adverse if de-vigged win-prob gap <= 0.10; YES adverse if gap >= 0.40. NHL totals: NO adverse if gap <= 0.10.
- #11 NHL: nhl_games_refs_asof.csv only covers 2026-27 games through gid 2026020419 (about Nov 30), and every NHL leg is gid 2026020442 or later, so NHL refs are NO-DATA. NBA refs come from research/context/<date>.json, which only exists for Dec 8–13 and 16.
- #2: NO totals and spreads/moneylines are not flagged (out of scope, counted as uncovered).
- Coverage seen before this file (share of in-scope legs with the flag computable): NBA props #1–4, #6–10 about 98–100%, #12 80%, #5 38%, #11 28%. NHL props #1–4, #6–10 about 92–99%, #12 89%, #5 56%, #11 0%. CBB totals #2 65%, #7 97%.
- Dec 16: at build time 37 of 122 slots on the 2 settled Dec 16 tickets had a final Kalshi leg result. Only those count. A later rerun can add the rest.
- Verdict PASS needs delta CI upper bound < 0 as written. Primary BH family = the 14 primary flags below.

## New dimension 13: opponent position-specific late out (NBA props, NO side)
Source: research/availability/snapshots/<slate date>/nba_inj_HHMMPT.json (ESPN injury feed, timestamped through the day; Dec 8–16 only). Flag (NO adverse) if an opponent rotation player (mean >= 20 MIN over the opponent's last 5 games before the date, missed games as 0) in the matching position group has a "Day-To-Day", "Questionable" or "Doubtful" status in an earlier snapshot that day AND "Out" in the last snapshot taken before the ticket's placement time. Position groups use the ESPN injury-feed abbreviation: reb/blk -> {F, PF, SF, C}; threes/ast/stl -> {G, PG, SG, SF}; pts -> any. YES legs not flagged. Secondary (descriptive only, not BH): the same rule using the last snapshot before tip ("near-tip recheck" policy).

## New dimension 14: teammate at the same position cleared off a questionable tag (NBA props, YES side)
Same source. Flag (YES adverse: the returning teammate eats usage) if a teammate rotation player (same 20-MIN rule) in the same position group was "Day-To-Day", "Questionable" or "Doubtful" in an earlier snapshot that day and, in the last snapshot before placement, is either off the list or listed with a status not in that set and not "Out". NO legs not flagged. Secondary: the same rule at the last snapshot before tip.

Postgame DNPs or minutes are never used for #5, #13 or #14. Slates without same-day snapshots (Dec 1–7) count as missing, not unflagged, so discovery n will be ~0. Those two flags can't get better than FORWARD-TEST this round.
