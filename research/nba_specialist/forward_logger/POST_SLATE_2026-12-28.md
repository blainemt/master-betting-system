# Post-slate grading — 2026-12-28 (PT)

Run: `2026-12-29T08:17:54-08:00` PT (`grade_slate.py --date 2026-12-28 --no-summary`, exit 0, `errors: []`, `audit.db_touches: 0`, `kalshi_box_mismatch: 0`).
Paper only — no live bets, no DB access, no git-tracked source edits. `--no-summary` was used so `summarize.py` would not rebuild `summary.md` from the incomplete on-disk logs.

## Slate check & completion status

ESPN scoreboard for `2026-12-28` (PT) lists **4 NBA games**, all `STATUS_FINAL`. All 4 were forward-logged and all 4 qualified as both clean blowout-minutes games and clean Q/DTD-mixture games. **0 starter mismatches** (139 lineup rows).

| Matchup | Tip (PT) | Final | Close spread (home) / total | T-5 mins | Starters confirmed | Graded legs | Clean blowout | Clean Q/DTD |
|---|---|---|---|---|---|---|---|---|
| NO@TOR | 4:30 PM | TOR 108 – NO 95 (mgn +13) | -4.5 / 223.5 | 7.0 | yes / yes | 388 | YES | YES |
| CLE@BOS | 5:00 PM | BOS 134 – CLE 120 (mgn +14) | -9.5 / 221.5 | 5.8 | yes / yes | 464 | YES | YES |
| GS@PHX | 6:00 PM | PHX 110 – GS 107 (mgn +3) | -8.5 / 219.5 | 5.1 | yes / yes | 396 | YES | YES |
| MIN@DEN | 7:30 PM | DEN 101 – MIN 113 (mgn -12) | -6.5 / 230.5 | 13.1 | yes / yes | 410 | YES | YES |

- Script counts: **1,658** ladder legs, **1,658** hit/miss, **0 DNP**, **0** ungraded, **0** Kalshi-vs-box mismatches.
- No game reached |margin| >= 20. Closest were CLE@BOS +14 and NO@TOR +13.
- No empty-book quotes: no graded leg had both `yes_ask` and `no_ask` >= 0.90, and none had yes ask + no ask >= 1.15.

## Injury-listed players (Dec 28)

Consensus latest: **41 players**. **36 OUT -> 0 played**. **AVAILABLE: 5**, **2 played**, **3 did not**:
- BOS Amari Williams, AVAILABLE, not in box
- BOS Christopher Cenac Jr., AVAILABLE, not in box
- BOS Dillon Mitchell, AVAILABLE, 0.0 min (in box)

Played while AVAILABLE: TOR Jamison Battle (22 min), TOR Nate Bittle (5 min). No OUT player appeared. No Q/DTD/Doubtful/Probable consensus rows on this slate, so the Q/DTD play-rate sample did not grow.

Notable absences that shifted roles: GS Stephen Curry, Jimmy Butler III, Draymond Green, Kristaps Porzingis, Moses Moody, Al Horford; PHX Dillon Brooks, Mark Williams; MIN Anthony Edwards, Jonathan Kuminga; DEN DeMar DeRozan, Rui Hachimura; TOR Kawhi Leonard, Scottie Barnes.

## Dec 28 single-slate ladder metrics (official definitions)

| Bucket | n | g | hit | ask | hit - ask | ROI (fee) |
|---|---|---|---|---|---|---|
| YES mid 40–60c | 134 | 4 | 0.478 | 0.491 | -0.013 | -0.060 |
| NO mid 40–60c | 134 | 4 | 0.493 | 0.509 | -0.016 | -0.063 |
| YES alt 70–85c | 103 | 4 | 0.757 | 0.769 | -0.012 | -0.031 |
| YES alt 85–95c | 85 | 4 | 0.918 | 0.897 | +0.020 | +0.015 |
| Low alt YES all (ask >= .85) | 94 | 4 | 0.915 | 0.904 | +0.011 | +0.005 |
| — kept (`!drop_miss15`) | 76 | 4 | 0.895 | 0.907 | -0.012 | -0.019 |
| — dropped | 18 | 4 | 1.000 | 0.893 | +0.107 | +0.111 |
| — `lowalt_thr` kept / dropped | 70 / 15 | 4 | 0.914 / 1.000 | 0.907 / 0.898 | +0.007 / +0.102 | +0.001 / +0.106 |
| `model_below_ask` low alt YES kept / dropped | 14 / 71 | 4 | 1.000 / 0.887 | 0.887 / 0.903 | +0.113 / -0.015 | +0.118 / -0.024 |
| NO alt 70–85c | 136 | 4 | 0.750 | 0.774 | -0.024 | -0.046 |
| NO alt 85–95c | 153 | 4 | 0.843 | 0.897 | -0.054 | -0.067 |
| NO >=85c trap kept / dropped | 226 / 24 | 4 | 0.903 / 0.833 | 0.931 / 0.884 | -0.029 / -0.051 | -0.035 / -0.065 |

- `blend40` (n=83, g=4): cal Brier `0.0868` / LL `0.3237` vs blend40 Brier `0.0892` / LL `0.3401`. Blend worse on this slate (Brier diff `+0.0024`, CI n/a, only 4 games). Raw Brier `0.0867`.
- Mid: YES cal Brier `0.2453` vs ask `0.2454`; NO cal Brier `0.2437` vs ask `0.2435`.
- Mid anchors with `raw_model_p - ask >= 10pt`: n=24, hit `0.500` vs mean ask `0.490`. Same-ladder alts from those anchors: 70–85c n=19 hit `0.789` ask `0.767` (+0.022); 85–95c n=18 hit `0.944` ask `0.904` (+0.041). `cal_edge_ge10` anchors: n=0.
- On this slate the >=15% miss-rate drop went the wrong way: the 18 dropped low-alt YES legs all hit, and the kept set was slightly below its ask. Four games, no CI.

## Notable high-rated misses (ask >= 0.85): 34 (8 YES / 26 NO)

| Game | Player | Leg | Actual (min / proj / delta) | Ask | Prior miss | Flags | Why / rule |
|---|---|---|---|---|---|---|---|
| MIN@DEN | Nikola Jokić | AST YES 4; AST YES 6 | 2 AST (36m / 34.9m) | 0.98; 0.89 | 0.0%; 13.3% | model_below_ask | Full minutes, scoring night (32 PTS, 4 3PM) but only 2 assists. Not a minutes cut. Prior miss under 15%, so drop15/trap did not fire. `model_below_ask` was true on both. |
| GS@PHX | Brandin Podziemski | REB YES 2; AST YES 2 | 0 REB, 1 AST (31m / 33.9m) | 0.94; 0.93 | 0.0%; 13.3% | model_below_ask | Started, near-normal minutes, 15 PTS and 3 threes, no rebounds. Cold counting stats, not a blowout. Both `model_below_ask`. |
| NO@TOR | Ja'Kobe Walter | REB YES 2 | 1 (21m / 31.4m / **-10.4m**) | 0.86 | 12.9% | model_below_ask | Confirmed starter, large minutes shortfall. A minutes-risk flag would have been the relevant check; drop15 did not fire. |
| NO@TOR | Zion Williamson | PTS YES 15 | 12 (30m / 34.9m / -4.9m) | 0.86 | 6.9% | model_below_ask | Modest minutes short, scoring short. |
| MIN@DEN | Cameron Johnson | REB YES 2; 3PT YES 1 | 1 REB, 0 3PM, 0 PTS (25m / 26.6m) | 0.86; 0.85 | 7.4% | model_below_ask | Minutes close to projection; scoreless night. |
| GS@PHX | Brandon Williams | PTS NO 20; 3PT NO 3 | 34 PTS, 3 3PM (22m / 16.5m / +5.5m) | 0.89; 0.93 | 8.0%; 4.0% | none | Bench scoring spike with Curry, Butler, Green, Porzingis and Moody out. Usage shift when stars sit. Not flagged. |
| GS@PHX | Ryan Dunn | PTS NO 10 | 14 (29m / **18.2m** / **+10.8m**) | 0.87 | 9.7% | none | Confirmed starter whose minute projection was far below actual (PHX missing Dillon Brooks and Mark Williams). Minutes-projection miss. |
| GS@PHX | Gui Santos | AST NO 6 | 8 (28m / 23.2m / +4.8m) | 0.91 | 6.9% | none | Started, extra assists with GS stars out. |
| MIN@DEN | Rudy Gobert | REB NO 16; AST NO 6 | 20 REB, 6 AST (36m / 32.5m) | 0.86; 0.96 | 6.5%; 9.7% | none | Rebound spike; AST landed exactly on the NO threshold. |
| MIN@DEN | Christian Braun | 3PT NO 4; 3PT NO 3 | 4 (35m / 29.8m / +5.2m) | 0.96; 0.86 | 3.5%; 20.7% | NO 3 caught by trap | Exact 3PT threshold. The lower strike was a trap; the 4-make NO was not. |
| CLE@BOS | Payton Pritchard | PTS NO 25; 3PT NO 5 | 28 PTS, 7 3PM (34m / 29.3m) | 0.93; 0.88 | 6.9%; 3.5% | none | Bench scoring night, 254-point game. |
| CLE@BOS | Jarrett Allen | AST NO 4 | 4 (27m / 28.8m) | 0.92 | 17.2% | trap | Caught. Exact threshold. |
| CLE@BOS | Paul George | AST NO 6; REB NO 8 | 6 AST, 8 REB (35m / 30.5m) | 0.87; 0.92 | 23.1%; 11.5% | AST caught by trap | Exact thresholds. |
| GS@PHX | Dejounte Murray | PTS NO 20; 3PT NO 3 | 23 PTS, 3 3PM (30m / 25.7m) | 0.87; 0.89 | 16.7%; 0.0% | PTS caught by trap | Exact 3PT threshold unflagged. |

Of the 8 YES ask>=0.85 misses, **0** were flagged by `drop15`/trap, and **8** had `model_below_ask` (cal_p slightly under the ask). Of the 26 NO ask>=0.85 misses, **4** were flagged by trap. **16 of 26** NO misses landed exactly on the listed threshold. Exact-threshold NO tails, bench scoring spikes with stars out, and one large minutes shortfall are the main unflagged patterns. `model_below_ask` catching every YES miss on one 4-game slate is not a promotion: the kept slice is only 14 legs here, and the full Dec 17–27 cumulative cannot be recomputed.

## Gate

Dec 28 adds **+4** clean blowout and **+4** clean Q/DTD games. Cumulative through Dec 28: **64 / 100** clean blowout, **65 / 100** clean Q/DTD, **86** final games. The ~100-game re-test milestone is not reached. No verified actionable edge.
