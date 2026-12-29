# NBA/NHL draft legs: Wed Dec 16 2026

Rebuilt Dec 16 09:24 AM PT (previous build Dec 15 ~9:10 PM PT). DRAFT ONLY, nothing placed.

NBA: 2145 legs (was 468), from all 13 Dec 16 NBA games. NHL: 185 legs (was 0), points props from all 4 Dec 16 NHL games.
Model predictions: regenerated Dec 16 ~9:18 AM PT with run_predict_redirect.py (writes only under model_runs/). NBA model injury snapshot as of 7:36 AM PT.

Rules: real model p only; raw p >= 0.50; skip spread > 20c; skip players questionable/out/doubtful/day-to-day; legs on the main X+ line flagged (on_main_line) and sorted last; same-game NO scoring props flagged (no_scoring_prop) for the max-3-per-ticket cap.

Drops: {"raw p < 0.50": 2470, "player Q/O/D/DTD": 134, "no usable ask": 6}

Injury check: ESPN site API basketball/nba/injuries HTTP 200, ESPN timestamp 2026-12-16T17:24:00Z (9:24 AM PT Dec 16), 29 teams / 99 injuries (Miami not listed = no Miami injuries; core API team 14 injuries count 0). ESPN site API hockey/nhl/injuries HTTP 200, ESPN timestamp 2026-12-16T17:24:05Z (9:24 AM PT Dec 16), 28 teams / 100 injuries. instrumented rerun logging every urllib request (build script swallows ESPN failures); 0 non-200 responses across 82 HTTP calls. Miami Nikola Jovic: Day-To-Day in 7:36 AM model snapshot, absent from live ESPN list; conservatively skipped via model status.

Build note: Built with a local copy of build_nba_nhl_legs.py (/workspace/dec16prep_checks/build_nba_nhl_legs_sjs_fixed_copy.py) because the tracked script drops every San Jose (model team SJS) NHL market as 'team mismatch' (Kalshi game code SJVGK). The copy adds the reverse NHL team-code mapping; tracked source unchanged.

Coverage note: NBA: all 13 Dec 16 games have player props listed. NHL: points props (KXNHLPTS) listed for all 4 games; shots-on-goal props (KXNHLSOG) not listed; assists props (KXNHLAST) are listed but the NHL model has no assists market, so they are excluded (real model p only).

## NBA legs by game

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

## NHL legs by game

| Game | Matchup | Legs |
|---|---|---|
| SJVGK | San Jose vs Vegas | 50 |
| VANANA | Vancouver vs Anaheim | 47 |
| NYICOL | New York I vs Colorado | 45 |
| NYRPHI | New York R vs Philadelphia | 43 |

Off main line: NBA 1612, NHL 109. Legs with ask .85-.97: NBA 717, NHL 70.

## Top NBA legs priced .85-.97, not on the main line

- YES Yves Missi 2+ rebounds | NYKNOP | model p 0.994 | bid 0.94 / ask 0.95
- NO Kevin Porter Jr. 8+ assists | CLEORL | model p 0.994 | bid 0.94 / ask 0.95
- YES Jaden McDaniels 2+ rebounds | LALMIN | model p 0.989 | bid 0.95 / ask 0.97
- YES Jaxson Hayes 2+ rebounds | UTACHI | model p 0.987 | bid 0.93 / ask 0.94
- NO Santi Aldama 20+ points | DALBKN | model p 0.984 | bid 0.93 / ask 0.95
- YES Zion Williamson 2+ rebounds | NYKNOP | model p 0.983 | bid 0.94 / ask 0.96
- NO Dejounte Murray 4+ threes | PHXDET | model p 0.983 | bid 0.95 / ask 0.97
- NO Karl-Anthony Towns 5+ threes | NYKNOP | model p 0.980 | bid 0.96 / ask 0.97
- NO Bam Adebayo 4+ threes | MIAMEM | model p 0.979 | bid 0.95 / ask 0.97
- YES Zion Williamson 10+ points | NYKNOP | model p 0.978 | bid 0.94 / ask 0.95
- NO Dejounte Murray 8+ assists | PHXDET | model p 0.978 | bid 0.87 / ask 0.89
- NO Zaccharie Risacher 4+ threes | DALBKN | model p 0.976 | bid 0.93 / ask 0.94
- NO Kel'el Ware 4+ threes | MILHOU | model p 0.976 | bid 0.94 / ask 0.97
- NO Derik Queen 6+ assists | NYKNOP | model p 0.972 | bid 0.92 / ask 0.94
- NO Miles Bridges 5+ threes | PHXDET | model p 0.971 | bid 0.96 / ask 0.97
- NO Marcus Smart 8+ assists | MILHOU | model p 0.970 | bid 0.96 / ask 0.97
- YES Brandon Ingram 2+ rebounds | LACCHA | model p 0.970 | bid 0.94 / ask 0.95
- YES Rui Hachimura 2+ rebounds | LACCHA | model p 0.967 | bid 0.93 / ask 0.94
- NO Gui Santos 4+ threes | GSWIND | model p 0.967 | bid 0.95 / ask 0.96
- YES Anthony Davis 6+ rebounds | WASBOS | model p 0.967 | bid 0.89 / ask 0.91

## Top NHL legs priced .85-.97, not on the main line

- NO Elias Pettersson (#40) 2+ points | VANANA | model p 0.989 | bid 0.81 / ask 0.88
- NO Mathew Barzal 3+ points | NYICOL | model p 0.985 | bid 0.94 / ask 0.96
- NO Ivan Barbashev 3+ points | SJVGK | model p 0.984 | bid 0.95 / ask 0.97
- NO Adam Fox 3+ points | NYRPHI | model p 0.983 | bid 0.94 / ask 0.96
- NO Alexis Lafreniere 3+ points | NYRPHI | model p 0.979 | bid 0.95 / ask 0.97
- NO Jack Eichel 4+ points | SJVGK | model p 0.978 | bid 0.92 / ask 0.93
- NO Cutter Gauthier 4+ points | VANANA | model p 0.978 | bid 0.93 / ask 0.95
- NO Trevor Zegras 3+ points | NYRPHI | model p 0.977 | bid 0.95 / ask 0.97
- NO J.T. Miller 3+ points | NYRPHI | model p 0.975 | bid 0.93 / ask 0.94
- NO Tomas Hertl 3+ points | SJVGK | model p 0.974 | bid 0.94 / ask 0.97
- NO Mika Zibanejad 3+ points | NYRPHI | model p 0.974 | bid 0.93 / ask 0.94
- NO Will Smith 3+ points | SJVGK | model p 0.971 | bid 0.94 / ask 0.96
- NO Luca Cagnoni 2+ points | SJVGK | model p 0.970 | bid 0.91 / ask 0.92
- NO Bo Horvat 3+ points | NYICOL | model p 0.968 | bid 0.95 / ask 0.97
- NO Jeff Malott 2+ points | VANANA | model p 0.965 | bid 0.93 / ask 0.94
- NO Travis Konecny 3+ points | NYRPHI | model p 0.964 | bid 0.94 / ask 0.95
- NO Gabriel Landeskog 3+ points | NYICOL | model p 0.964 | bid 0.93 / ask 0.95
- NO Braeden Bowman 2+ points | SJVGK | model p 0.963 | bid 0.92 / ask 0.93
- NO Jackson LaCombe 3+ points | VANANA | model p 0.962 | bid 0.90 / ask 0.91
- NO Noah Hanifin 2+ points | SJVGK | model p 0.957 | bid 0.93 / ask 0.94
