# Exp 131 forward-grade spec (FROZEN Dec 2 2026 ~3:45 PM PT): NHL player-points YES legs, Dec 2 to Dec 9
**Status:** exploratory paper flag only. NOT a formal prereg (registry policy: none opened). It adopts no exclusion and changes no pool, builder, placer, or protection. Model Researcher and Grok Bot decide what, if anything, to do with a result. CURRENT 4 stays open.

## What is frozen
- Script: `exp131_nhl_points_yes_forward.py`, SHA-256 `82648eddba4f870c3fea4af6843e434b53ef8df9b9dc88a730d820b102a1ccb3`.
- Family offsets from k_legs, 2026-11-06..2026-11-29 (as instructed; the -0.03 trigger is the Blindspots/user rule, not tuned on any data): `exp131_nhl_points_yes_offsets_frozen.json`, SHA-256 `1b381b3c7a030de815a314ddff720f8c4455a221d5c0ff0cb6e734f1a62f1cc0`. NHL points YES: n=1122, games=137, mean(y - ask) = -0.0467 [-0.0789, -0.0111], mean(y - ask - fee) = -0.0633.
- Seed 20261202, bootstrap B=10000, game-clustered (cluster = event ticker = one game). This spec's own SHA-256 is in `exp131_nhl_points_yes_SHA256.txt` (a file cannot contain its own hash).

## Population ("every quoted leg")
Every KXNHLPTS market (all rungs) with ticker date code 26DEC02..26DEC09, YES side. The quote is the LAST public snapshot of that ticker with hours_to_occurrence >= 3.25 (start = occurrence - 3h, so at least 15 minutes before puck drop). Primary set: YES ask in [0.50, 0.94]. Secondary set (descriptive only): all asks. A quoted ticker that never settles yes/no (void, postponed) is dropped and counted in the report. Tickers with no snapshot at least 15 minutes before start are not in the population (coverage is printed).

## Score and rule
Per leg r = y - ask - 0.07*ask*(1 - ask). The one look prints mean(r) and the 95% game-clustered bootstrap CI.
**FLAG** iff mean(r) < -0.03 AND CI upper bound < 0. Mean below -0.03 with upper bound >= 0 prints LEANS-NEGATIVE-NOT-FLAGGED; otherwise NO FLAG.
IDEA-56 line printed with the verdict (date_min, date_max, n_days, n_games). This window has at most 8 game days, so **n_days < 14 = TOO SHORT** always: even a FLAG is "FLAG (TOO SHORT, paper flag only)".
One look: run `report` once, after the last game of Dec 9 has settled (earliest Dec 10 2026 06:00 PT). No peeking, no re-run with other parameters, no extension.

## Power (from Exp 131 section 3b, whole games resampled from Nov 6-27; honest)
P(FLAG) if the true family mean r is -0.055 (the Nov 6-27 estimate): 31% at 25 games, 45% at 40, 59% at 60. If the true mean is -0.03: 13% / 16% / 21%. If 0: 4% / 3% / 3%. So a NO FLAG is weak evidence of nothing; only a FLAG carries information, and it is TOO SHORT.

## How to run (I started nothing; no daemon, cron, or codex)
Owner suggestion: the strategy-lab-experiment-cycle routine, or Data Guardian. Commands from `research/strategy_lab/`:
- `python3 exp131_nhl_points_yes_forward.py snap` hourly 09:00-19:30 PT on Dec 2-9 (NHL starts 4:00-7:30 PM PT; the last snapshot at least 15 minutes before each start is the one scored).
- `python3 exp131_nhl_points_yes_forward.py grade` once a day at 06:00 PT, Dec 3-10.
- `python3 exp131_nhl_points_yes_forward.py report` ONCE, on or after Dec 10 06:00 PT.
Output goes to `exp131_nhl_points_yes_forward_data/` (not committed). Public unauthenticated GETs only.
Dec 2 has one manual snapshot from me at 3:24 PM PT (129 tickets, 3 games: WPG-UTA, PIT-STL, TB-MTL) taken before the game starts, which is not a daemon; Dec 2's scored quote is therefore a snapshot 1-3 hours before start unless the runner adds a later one.

## Evidence this flag is based on (k_legs, ask .50-.94, saturated rows excluded; details in `exp131_nhl_points_yes_check_results.json`)
NHL points YES, Nov 6-27 primary: n=998, 122 games, 16 days, hit .5531 vs ask .5920, mean r -0.0554 [-0.0920, -0.0195]. Nov 28-29 barred, shown apart: n=124, 15 games, 2 days (TOO SHORT), -0.1262 [-0.2430, -0.0207]. Early Nov 6-15 -0.0623 [-0.1250, +0.0011]; late Nov 17-27 -0.0513 [-0.0945, -0.0124]. The shortfall sits at asks .50-.65 (n=769, -0.0731 [-0.1117, -0.0310]); asks .65-.80 are flat (n=219, +0.0006 [-0.0686, +0.0607]).
