# Post-slate grading — 2026-12-29 (PT)

Run: `2026-12-30T08:23:26-08:00` PT (`grade_slate.py --date 2026-12-29 --no-summary`, exit 0, `errors: []`, `audit.db_touches: 0`, `kalshi_box_mismatch: 0`).
Paper only — no live bets, no DB access, no git-tracked source edits. `--no-summary` was used so `summarize.py` would not rebuild `summary.md` from the incomplete on-disk logs.

## Slate check & completion status

ESPN scoreboard for `2026-12-29` (PT) lists **9 NBA games**, all `STATUS_FINAL`. All 9 were forward-logged and all 9 qualified as both clean blowout-minutes games and clean Q/DTD-mixture games. **0 starter mismatches** (319 lineup rows).

| Matchup | Tip (PT) | Final | Close spread (home) / total | T-5 mins | Starters confirmed | Graded legs | Clean blowout | Clean Q/DTD |
|---|---|---|---|---|---|---|---|---|
| CHI@ATL | 4:00 PM | ATL 112 – CHI 111 (mgn +1) | -5.5 / 234.5 | 13.1 | yes / yes | 506 | YES | YES |
| ORL@CHA | 4:00 PM | CHA 102 – ORL 79 (mgn +23) | -1.5 / 204.5 | 13.1 | yes / yes | 420 | YES | YES |
| LAC@IND | 4:00 PM | IND 120 – LAC 118 (mgn +2) | -9.5 / 220.5 | 13.1 | yes / yes | 382 | YES | YES |
| MIA@DAL | 5:00 PM | DAL 115 – MIA 99 (mgn +16) | +2.5 / 230.5 | 7.1 | yes / yes | 444 | YES | YES |
| SA@MEM | 5:00 PM | MEM 104 – SA 123 (mgn -19) | +5.5 / 218.5 | 7.1 | yes / yes | 450 | YES | YES |
| MIL@OKC | 5:00 PM | OKC 116 – MIL 104 (mgn +12) | -12.5 / 226.5 | 7.1 | yes / yes | 384 | YES | YES |
| BKN@POR | 7:00 PM | POR 132 – BKN 118 (mgn +14) | -9.5 / 223.5 | 6.0 | yes / yes | 426 | YES | YES |
| PHI@SAC | 7:00 PM | SAC 85 – PHI 128 (mgn -43) | +10.5 / 227.5 | 6.0 | yes / yes | 412 | YES | YES |
| HOU@LAL | 7:30 PM | LAL 131 – HOU 113 (mgn +18) | +1.5 / 225.5 | 14.1 | yes / yes | 384 | YES | YES |

- Script counts: **3,866** ladder legs, **3,808** hit/miss, **58 DNP**, **13** ungraded, **0** Kalshi-vs-box mismatches.
- The 13 ungraded legs are NO quotes with `ask = 1.00` (outside `0 < ask < 1`), all hits: Kelly Oubre Jr. AST NO 6; Zach Edey AST NO 6 and NO 8; Jaylen Wells AST NO 8; Isaiah Stewart AST NO 6 and NO 8; Jerami Grant AST NO 8; Zaccharie Risacher AST NO 6; Daniel Gafford 3PT NO 4; Morez Johnson Jr. 3PT NO 4; Precious Achiuwa AST NO 6 and 3PT NO 4; Day'Ron Sharpe 3PT NO 4.
- Legs used in hit-rate metrics (`hit` set, `0 < ask < 1`): **3,795**.
- Blowouts at |margin| >= 20: PHI@SAC (PHI won by 43) and ORL@CHA (CHA won by 23). SA won at MEM by 19; LAL beat HOU by 18.
- No empty-book quotes (both `yes_ask` and `no_ask` >= 0.90): 0. Wide books (yes ask + no ask >= 1.15): 18 graded legs, all Baba Miller (LAC@IND) or Quentin Grimes rebounds (HOU@LAL).
- DNP legs: 26 on HOU Tari Eason (ladder `own_status` QUESTIONABLE; consensus latest OUT, 0 min in box) and 32 on LAC Darius Garland (ladder `own_status` DOUBTFUL; consensus latest OUT, not in box).

## Injury-listed players (Dec 29)

Consensus latest: **112 players**. **88 OUT -> 0 played**. **DTD: 1**, did not play: MEM Lawson Lovering (not in box). **AVAILABLE: 23**, **19 played**, **4 did not**:
- IND Jarace Walker, AVAILABLE, 0.0 min
- LAC Isaiah Jackson, AVAILABLE, 0.0 min
- POR Branden Carlson, AVAILABLE, 0.0 min
- POR Hansen Yang, AVAILABLE, not in box

No OUT player appeared. No QUESTIONABLE or Probable consensus rows. The one DTD row did not play, so the DTD play count stayed 0.

Notable absences that shifted roles: ATL Jalen Johnson; DAL Kyrie Irving, P.J. Washington, Dereck Lively II; OKC Chet Holmgren, Jalen Williams, Cason Wallace; ORL Paolo Banchero, Franz Wagner; PHI Jaylen Brown; SAC Keegan Murray, Ben Simmons; SA De'Aaron Fox, Keldon Johnson; POR Shaedon Sharpe; IND Tyrese Haliburton; LAC Darius Garland, Bradley Beal; MIL Myles Turner, Kyle Kuzma, Ryan Rollins; HOU Tari Eason; CHI Nic Claxton was AVAILABLE and started (27 min).

## Dec 29 single-slate ladder metrics (official definitions)

| Bucket | n | g | hit | ask | hit - ask | ROI (fee) |
|---|---|---|---|---|---|---|
| YES mid 40–60c | 311 | 9 | 0.514 | 0.498 | +0.017 | -0.002 |
| NO mid 40–60c | 322 | 9 | 0.481 | 0.503 | -0.022 | -0.075 |
| YES alt 70–85c | 226 | 9 | 0.765 | 0.773 | -0.007 | -0.025 |
| YES alt 85–95c | 178 | 9 | 0.921 | 0.894 | +0.028 | +0.023 |
| Low alt YES all (ask >= .85) | 202 | 9 | 0.931 | 0.903 | +0.028 | +0.024 |
| — kept (`!drop_miss15`) | 147 | 9 | 0.939 | 0.911 | +0.028 | +0.024 |
| — dropped | 55 | 9 | 0.909 | 0.880 | +0.029 | +0.024 |
| — `lowalt_thr` kept / dropped | 133 / 49 | 9 | 0.940 / 0.898 | 0.914 / 0.880 | +0.026 / +0.018 | +0.022 / +0.012 |
| `model_below_ask` low alt YES kept / dropped | 32 / 144 | 9 | 0.906 / 0.924 | 0.895 / 0.897 | +0.011 / +0.026 | +0.005 / +0.022 |
| NO alt 70–85c | 309 | 9 | 0.757 | 0.776 | -0.019 | -0.039 |
| NO alt 85–95c | 331 | 9 | 0.900 | 0.897 | +0.004 | -0.003 |
| NO >=85c trap kept / dropped | 525 / 85 | 9 | 0.928 / 0.894 | 0.940 / 0.884 | -0.012 / +0.010 | -0.017 / +0.003 |

- `blend40` (n=176, g=9): cal Brier `0.0725` / LL `0.2718` vs blend40 Brier `0.0754` / LL `0.2818`. Blend worse on this slate (Brier diff `+0.00292`, CI `[+0.0006, +0.0052]`; LL diff `+0.00998`, CI `[+0.0007, +0.0194]`). Raw Brier `0.0784`.
- Mid: YES cal Brier `0.2469` vs ask `0.2468`; NO cal Brier `0.2477` vs ask `0.2477`.
- Mid anchors with `raw_model_p - ask >= 10pt`: n=60, hit `0.533` vs mean ask `0.481` (+0.052). Same-ladder alts from those anchors: 70–85c n=43 hit `0.721` ask `0.769` (-0.048); 85–95c n=33 hit `0.909` ask `0.895` (+0.014). `cal_edge_ge10` anchors: n=0.
- On this slate the >=15% miss-rate drop did not separate: kept and dropped low-alt YES both beat the ask by about 2.8 points. `model_below_ask` kept legs were worse than the dropped legs. Nine games, and neither is a promotion.

## Notable high-rated misses (ask >= 0.85): 61 (14 YES / 47 NO)

| Game | Player | Leg | Actual (min / proj / delta) | Ask | Prior miss | Flags | Why / rule |
|---|---|---|---|---|---|---|---|
| ORL@CHA | Desmond Bane | PTS YES 10; AST YES 2; 3PT YES 2 | 3 PTS, 1 AST, 0 3PM (27m / 33.8m / **-6.8m**) | 0.92; 0.87; 0.85 | 6.7% | PTS and AST `model_below_ask`; 3PT neither | Started. ORL lost by 23 with Banchero and Wagner out. Cold night plus a minutes shortfall. Prior miss under 15%, so drop15/trap did not fire. |
| ORL@CHA | Jalen Suggs | 3PT YES 1 | 0 (32m / 29.7m / +2.3m) | 0.86 | 17.4% | drop15, trap, model_below_ask | Full minutes, no threes. Caught by drop15. |
| PHI@SAC | Zach LaVine | PTS YES 10 | 7 (20m / 31.2m / **-11.2m**) | 0.88 | 4.3% | model_below_ask | SAC lost by 43. Starter minutes collapse in the blowout. A blowout-minutes haircut would have been the relevant check; drop15 did not fire. |
| PHI@SAC | Darius Acuff Jr. | PTS YES 15 | 14 (30m / 36.4m / -6.4m) | 0.88 | 10.0% | model_below_ask | One point short, minutes down in the 43-point game. |
| PHI@SAC | Joel Embiid | AST YES 2 | 1 (28m / 31.5m / -3.5m) | 0.90 | 22.7% | drop15, trap, model_below_ask | Caught by drop15. PHI won by 43. |
| MIA@DAL | Bobby Portis | REB YES 2 | 0 (4m / 16.9m / **-12.9m**) | 0.88 | 6.3% | none | Bench, only 4 minutes, scoreless on rebounds. Minutes collapse, not a prior-miss trap. |
| MIA@DAL | Caleb Martin | PTS YES 5 | 3 (23m / 26.0m / -3.0m) | 0.85 | 30.4% | drop15, trap | Caught. |
| LAC@IND | Aaron Gordon | AST YES 2 | 1 (29m / 27.1m / +1.9m) | 0.86 | 25.9% | drop15, trap, model_below_ask | Minutes fine (21 PTS, 10 REB). Caught by drop15. |
| SA@MEM | Devin Vassell | 3PT YES 1 | 0 (29m / 32.2m / -3.2m) | 0.86 | 18.8% | drop15, trap, model_below_ask | Caught. |
| SA@MEM | Cameron Boozer | REB YES 4 | 3 (25m / 27.0m / -2.0m) | 0.89 | 5.0% | model_below_ask | One rebound short, minutes close. |
| BKN@POR | Mikel Brown Jr. | AST YES 2 | 1 (28m / 29.4m / -1.4m) | 0.90 | 7.4% | model_below_ask | One assist short, minutes close. |
| MIL@OKC | Kenrich Williams | REB YES 2 | 1 (23m / 26.0m / -3.0m) | 0.92 | 12.5% | model_below_ask | One rebound short. |
| PHI@SAC | LeBron James | AST NO 10; REB NO 10 | 11 AST, 10 REB (23m / 33.0m / **-10.0m**) | 0.89; 0.87 | 12.5%; 16.7% | both model_below_ask; REB caught by trap | PHI won by 43 and he sat late, but still posted 11 assists and 10 rebounds. Blowout minutes cuts do not protect NO tails when the rate is high. |
| PHI@SAC | Tyrese Maxey | AST NO 8 | 9 (23m / 34.7m / **-11.7m**) | 0.86 | 12.9% | model_below_ask | Same blowout sit, still 9 assists. |
| PHI@SAC | Malik Monk | AST NO 8; AST NO 6 | 8 (28m / 15.4m / **+12.6m**) | 0.97; 0.89 | 3.8%; 15.4% | AST NO 6 caught by trap | Bench, projected 15 minutes, played 28 with Keegan Murray and Ben Simmons out. Minutes-projection miss plus usage shift. |
| MIA@DAL | Santi Aldama | PTS NO 20; 3PT NO 4 | 24 PTS, 4 3PM (32m / 20.2m / **+11.8m**) | 0.94; 0.95 | 4.8%; 0.0% | none | Bench, minutes nearly doubled with Kyrie Irving, P.J. Washington and Lively out. |
| HOU@LAL | Quentin Grimes | REB NO 6; 3PT NO 5; PTS NO 20; 3PT NO 4; REB NO 4 | 6 REB, 7 3PM, 21 PTS (30m / 30.2m) | 0.99; 0.98; 0.97; 0.93; 0.87 | 16.7%; 10.0%; 23.3%; 13.3%; 33.3% | REB NO 6, PTS NO 20, REB NO 4 caught by trap | Bench scoring/rebounding night, minutes on projection. Wide book on his rebound ladder. |
| HOU@LAL | Reed Sheppard | 3PT NO 5; PTS NO 15; 3PT NO 4 | 7 3PM, 23 PTS (23m / 18.7m / +4.3m) | 0.96; 0.88; 0.86 | 7.1%; 10.7%; 14.3% | none | Bench spike. |
| HOU@LAL | Amen Thompson | AST NO 8; AST NO 6 | 8 (37m / 31.9m / +5.1m) | 0.98; 0.88 | 0.0%; 13.3% | none | Exact 8-assist threshold on the 0.98 NO. cal_p missing on the 0.98 leg. |
| HOU@LAL | Jake LaRavia | PTS NO 15 | 15 (18m / 27.2m / -9.2m) | 0.95 | 6.5% | model_below_ask | Exact threshold despite a minutes shortfall. |
| SA@MEM | Carter Bryant | PTS NO 15; PTS NO 10; 3PT NO 3 | 18 PTS, 3 3PM (21m / 20.7m) | 0.98; 0.85; 0.86 | 5.9%; 14.7%; 11.8% | none | Bench scoring spike, minutes on projection. |
| BKN@POR | Jrue Holiday | 3PT NO 5; PTS NO 20; 3PT NO 4 | 5 3PM, 23 PTS (30m / 30.0m) | 0.94; 0.92; 0.85 | 11.1%; 14.8%; 14.8% | none | Bench, 23 points and 5 threes. |
| LAC@IND | Baba Miller | PTS NO 15 | 19 (19m / 17.4m) | 0.98 | 8.3% | model_below_ask | Bench, 19 points. Wide book on his ladder. |

Of the 14 YES ask>=0.85 misses, **5** were flagged by `drop15`/trap, and **11** had `model_below_ask`. Of the 47 NO ask>=0.85 misses, **9** were flagged by trap, and **32** had `model_below_ask` (7 had no cal_p). **24 of 47** NO misses landed exactly on the listed threshold. The unflagged patterns are exact-threshold NO tails, bench minutes/usage spikes when stars sit (Monk, Aldama, Sheppard, Grimes, Carter Bryant), and minutes collapses (LaVine in the 43-point game, Portis at 4 minutes, Bane down 6.8 minutes in a 23-point loss). Blowout sits cut PHI starters' minutes but did not stop LeBron and Maxey from clearing NO assist/rebound thresholds.

## Gate

Dec 29 adds **+9** clean blowout and **+9** clean Q/DTD games. Cumulative through Dec 29: **73 / 100** clean blowout, **74 / 100** clean Q/DTD, **95** final games. The ~100-game re-test milestone is not reached. No verified actionable edge.
