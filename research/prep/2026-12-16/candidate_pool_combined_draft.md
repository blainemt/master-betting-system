# Combined draft candidate leg pool: Wed Dec 16 2026

Refreshed Dec 16 09:25 AM PT. DRAFT ONLY, nothing placed. Data: candidate_pool_combined_draft.json.

## Counts by sport

| Sport | Before (Dec 15 ~9:09 PM PT) | After (Dec 16 AM) |
|---|---|---|
| CBB | 871 | 871 (unchanged) |
| NBA | 468 | 2145 |
| NHL | 0 | 185 |
| Total | 1339 | 3201 |

## CBB
871 legs kept as they were (CBB shadow model run 8:56 PM PT Dec 15): {'KXNCAAMBSPREAD': 387, 'KXNCAAMBTOTAL': 433, 'KXNCAAMBGAME': 51}.

## NBA games covered
Before: only PHX@DET, LAC@CHA, MIA@MEM had props listed. Now all 13 Dec 16 NBA games have player props (points, rebounds, assists, threes).

| Game | Matchup | Legs |
|---|---|---|
| LALMIN | Los Angeles L vs Minnesota | 124 |
| MILHOU | Milwaukee vs Houston | 134 |
| UTACHI | Utah vs Chicago | 195 |
| SACOKC | Sacramento vs Oklahoma City | 128 |
| NYKNOP | New York vs New Orleans | 200 |
| MIAMEM | Miami vs Memphis | 195 |
| SASTOR | San Antonio vs Toronto | 145 |
| DALBKN | Dallas vs Brooklyn | 163 |
| WASBOS | Washington vs Boston | 156 |
| PHXDET | Phoenix vs Detroit | 189 |
| LACCHA | Los Angeles C vs Charlotte | 206 |
| GSWIND | Golden State vs Indiana | 135 |
| CLEORL | Cleveland vs Orlando | 175 |

## NHL status
NHL: 185 legs from KXNHLPTS (points) props, now listed for all 4 Dec 16 games (SJVGK, VANANA, NYICOL, NYRPHI). KXNHLSOG (shots on goal) not listed as of 9:25 AM PT Dec 16. KXNHLAST (assists) listed for all 4 games but excluded: NHL model predicts only points and SOG (real model p only).

| Game | Matchup | Legs |
|---|---|---|
| SJVGK | San Jose vs Vegas | 50 |
| VANANA | Vancouver vs Anaheim | 47 |
| NYICOL | New York I vs Colorado | 45 |
| NYRPHI | New York R vs Philadelphia | 43 |

## Drops (NBA/NHL rebuild)
{"raw p < 0.50": 2470, "player Q/O/D/DTD": 134, "no usable ask": 6}. No "no model p" or "team mismatch" drops remain in the final build. Before the San Jose fix, the tracked script dropped 22 San Jose markets as team mismatch.

## Rules
NBA/NHL: real model p only; raw p >= 0.50; skip spread > 20c; skip players questionable/out/doubtful/day-to-day; legs on the main X+ line flagged (on_main_line) and sorted last; same-game NO scoring props flagged (no_scoring_prop) for the max-3-per-ticket cap.
Ticket rule: When building: at most 3 same-game NO scoring props (no_scoring_prop=true) per ticket; prefer on_main_line=false.

## Model and injury freshness
- NBA/NHL predictions regenerated Dec 16 ~9:18 AM PT via run_predict_redirect.py (predict_daily.py not run directly; data/predictions unchanged).
- ESPN site API basketball/nba/injuries HTTP 200, ESPN timestamp 2026-12-16T17:24:00Z (9:24 AM PT Dec 16), 29 teams / 99 injuries (Miami not listed = no Miami injuries; core API team 14 injuries count 0).
- ESPN site API hockey/nhl/injuries HTTP 200, ESPN timestamp 2026-12-16T17:24:05Z (9:24 AM PT Dec 16), 28 teams / 100 injuries.
- instrumented rerun logging every urllib request (build script swallows ESPN failures); 0 non-200 responses across 82 HTTP calls.
- Miami Nikola Jovic: Day-To-Day in 7:36 AM model snapshot, absent from live ESPN list; conservatively skipped via model status.

## Build note
Built with a local copy of build_nba_nhl_legs.py (/workspace/dec16prep_checks/build_nba_nhl_legs_sjs_fixed_copy.py) because the tracked script drops every San Jose (model team SJS) NHL market as 'team mismatch' (Kalshi game code SJVGK). The copy adds the reverse NHL team-code mapping; tracked source unchanged.

## Remaining gaps
- NHL shots-on-goal props (KXNHLSOG) not listed yet.
- NHL assists props (KXNHLAST) listed but no NHL model assists prediction, so excluded.
- Some GSWIND markets were still "initialized" (not open) at ~9:19 AM PT, so they are not included.
