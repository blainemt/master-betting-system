# CLA-243: Implementation Prototype — Pregame projected PP1 unit changes (NHL-05)

Claude Architect, Worker 4. Written 2026-12-27, 7:01–7:45 AM PT. Research and prototype only: nothing was placed, no RFQ was created or accepted, no production file was edited, no daemon was touched, no SQLite database was opened, nothing was committed.

## 1. Verdict

**The feed is built and runs on today's slate. Keep every flag in shadow ($0 moved). Fix the capture time before any flag is tested for promotion.**

| Question | Answer | Evidence |
|---|---|---|
| Can the pregame projection be read from disk? | **Yes, now.** The DailyFaceoff archive was unreadable in CLA-153. This brief decoded all 667 saved pages (21 capture days) with `od` + `jq` | Every page passes the gzip length check; every one of the 646 team pages lists exactly five PP1 and five PP2 players |
| Does the projection know tonight's first unit better than last game's realised unit? | **Yes, modestly.** It names 85.4% of tonight's unit against 81.2% for the carry-forward | 248 team-games, 16 dates, capture within 30 hours before puck drop: +0.21 slots per team-game ± 0.07 |
| When the page and the last game disagree, who is right? | **The page, about two times in three** | 131 projected promotions: 89 were on tonight's unit (67.9%). 131 projected drops: 37 stayed on it (28.2%) |
| Does a projected change beat the Kalshi ask on a leg? | **No confirmed edge** | Projected promotion, NO points legs: 81.8% hit against an 81.8c ask (55 legs). Projected drop: 78.4% against 85.2c (51 legs, −6.8 ± 4.6), not repeated on Dec 26 (8 of 9) |
| Should a projected drop from PP1 be treated as a safer NO ceiling? | **No.** That tempting rule would have lost on Dec 3–10 | 17 NO legs at a 90c+ ask on projected-dropped players: 12 hit (70.6%) against 92.1c |
| Do class offsets improve calibration on real legs? | **No** | Walk-forward, 722 test legs: Brier 0.14509 with class offsets against 0.14484 for the plain mid |
| Is there a model-side lead? | **Yes, for the NHL model owner.** Production is low on points 1+ for projected PP1 incumbents | +3.75 ± 1.7 points over 1,042 player-games; +9.7 on 87 players on Dec 26 |

What the prototype delivers:

- **Five stage programs** (game extract, as-of unit state, shadow feed, leg annotator, post-mortem) plus the gzip decoder, all run in this session on real data.
- **Tonight's feed**: `shadow_nhl05_2026-12-27.jsonl`, 323 player rows, 14 teams, every row built from a page captured at 6:20 PM PT on Dec 26, before all seven Dec 27 games.
- **A graded backfill** for Dec 26 (299 tracked legs, 292 graded) and an annotated, ungraded leg file for tonight (108 legs) to grade tomorrow.
- **24 fixture assertions**, all passing, and a Python port with a unittest file. Python was refused by the runner, so the port was **not executed**; the `jq` programs produced every number here.

Two limits to keep in view:

- **Capture timing is the weak point, not the parser.** 233 of the 248 usable pregame captures are "night before" pages (saved during the previous evening's games). Only 15 team-games have a same-day pregame capture. The topic's real value, a morning-skate change, is barely sampled.
- **Leg evidence is 8 to 9 dates of real legs** from one partial season, with about ten cells inspected. Nothing here supports a stake change.

## 2. Data

### 2.1 Sources used

| Source | Content | Size |
|---|---|---|
| `data/raw/grading/espn_nhl_*.json` | ESPN summaries with power-play ice time per skater | 317 games (Oct 28–Dec 11, Dec 16–17 and Dec 26; gaps in section 2.4); 634 team-games; 11,412 skater-games |
| `data/raw/lineups/dailyfaceoff/<day>/*.html.gz` | Saved DailyFaceoff line-combination pages | 667 pages, 21 capture days, 646 team pages |
| `data/raw/lineups/runs/<day>.json` | Start and finish time of each capture run | 21 runs |
| `CLA-153_scripts/sched.jsonl` + `data/raw/nhl_v2/schedule/*.json` | Full schedule, used to count games a team played that the ESPN set lacks | 673 games (to Jan 3) |
| `data/predictions/nhl_2026-12-26.json`, `nhl_2026-12-27.json` | Production points and shots pmfs per player | 491 and 323 players |
| `CLA-153_scripts/pj.jsonl`, `kl153.jsonl` | Production forecast + outcome panel; graded real `KXNHLPTS` legs with last pregame ask and bid | 10,708 forecast rows; 2,136 legs |
| `CLA-240_scripts/ft_dec26.jsonl` | Dec 26 tracked `KXNHLPTS` legs, last pregame quote | 299 legs |
| `CLA-239_scripts/trk_pts_2026-12-27.jsonl` | Tonight's tracked `KXNHLPTS` legs | 108 legs |

### 2.2 The DailyFaceoff archive is now readable

CLA-153 could not open the gzipped pages and guessed at the field names. A fork of this session wrote a gzip/DEFLATE decoder as one `jq` program fed by `od` bytes (`CLA-243_scripts/inflate_gz.jq`, notes in `dfo/README_inflate.md`).

- All 667 pages decode and pass the length check in the gzip trailer. CRC-32 is not checked.
- Field names match `models/nhl_r2/capture.py:48-57` (171 lines when read): `props.pageProps.combinations` with `teamAbbreviation`, `updatedAt`, `source`, and `players[]` carrying `name`, `groupIdentifier` (`f1`–`f4`, `d1`–`d4`, `pp1`, `pp2`, `pk1`, `pk2`, `g`, `ir`), `injuryStatus` (`dtd`, `out`, `ir`, and on older days the string `none`), `gameTimeDecision`.
- Decoding costs about 0.6 seconds per page, 20 seconds per capture day.
- Two capture days are partial: Dec 8 has 8 teams (the run stopped early) and Dec 23 lacks two teams.

The capture job also writes these rows to `data/lineups.db`. That is a SQLite database and was not opened.

### 2.3 When the pages were captured

| Capture type | Definition | Team-games with a realised unit |
|---|---|---:|
| Same-day pregame | Capture finished 0–8 hours before puck drop | 15 |
| Night before | Capture finished 8–30 hours before puck drop | 233 |
| Older | More than 30 hours before | 30 |
| After puck drop | Same slate day, saved during or after the game | 211 (validity check only) |

Most runs started between 5:43 PM and 8:02 PM PT. A page saved then is a legitimate pregame record for the team's **next** game, and that is how this brief uses it. It is not a morning-skate record.

A page is only as fresh as its own `updatedAt`. On the Dec 26 capture, four of tonight's fourteen teams had not been edited for more than 48 hours (CBJ 80 hours, DAL 98, PHI 107, COL 131). The feed flags these rows.

### 2.4 Gaps

- **ESPN summaries are missing for Dec 12–15 (33 games), Dec 18–22 (42 games) and one of the four Dec 11 games.** No games were played Dec 23–25. Earlier holes: nothing before Oct 28, and 20 games missing across Nov 1, 7, 8, 16 and 17. For nine of tonight's fourteen teams the last realised unit is two to six games old. The projection page is the only fresh source for them.
- The forecast file lists a team's roster, not its dressed lineup, so without a page the feed cannot see a scratch.
- NHL shift charts are not on disk. A unit is "the five skaters with the most power-play seconds", which is not always the listed first unit (section 4.2).
- Web access is withheld in this runner; nothing was fetched.

## 3. Feature definitions

All fields use only games before the one being predicted. The `tonight` block is deleted from the state row before the feed is built (fixture test `no_outcome_fields`).

### 3.1 Realised unit state (stage B)

- **Slate date**: UTC start minus 10 hours.
- **Team PP seconds**: sum of skater PP seconds divided by 5.
- **Unit of a game**: top five skaters by PP seconds; ties by ice time, then by name key. Defined only when team PP seconds ≥ 120.
- **Last unit** (`lu`): the unit of the team's most recent covered game that has one.
- **Base unit** (`bu`): top five by total PP seconds over the five covered games before the previous one; needs at least three.
- **`games_since_unit`**: real scheduled games the team played after the last-unit game and before tonight. Zero means the unit is from the true previous game ("fresh").
- **Name key**: accents folded to ASCII, lower-cased, letters only. `Juraj Slafkovský` and `Juraj Slafkovsky` both give `jurajslafkovsky`.

### 3.2 Projected unit (stage C)

- **Chosen capture**: for each team, the latest capture whose run finished before that game's scheduled start. A capture that finished after the start is never used (fixture test `late_capture_ignored`).
- **Projected PP1** (`team_proj_pp1`): players the page lists in group `pp1`, minus anyone the same page marks `out` or `ir`. `open_pp1_slots` = 5 minus that count.
- **Dressed list**: players in a line group (`f1`–`f4`, `d1`–`d4`) who are not `out` or `ir`. Without a page, the forecast file's roster stands in.
- **Fallback**: with no pregame capture, `proj_pp1` = membership of the last realised unit, and the row says `unit_source: "carry_forward"`.

### 3.3 Labels

`proj_change` compares the projection with the last realised unit:

| `proj_change` | Rule |
|---|---|
| `PROMOTED` | on projected PP1, not in the last realised unit |
| `DEMOTED` | in the last realised unit, not on projected PP1 |
| `STAY` | in both |
| `OFF` | in neither |

`pp1_class` is the CLA-153 realised-history label, rebuilt here from a pregame dressed list:

| `pp1_class` | Rule |
|---|---|
| `NA` | last unit or base unit undefined |
| `UPV` | predicted to fill a vacancy: same position group as the missing unit member, highest PP seconds per game over the last five, not already in the unit |
| `UPL` | in last unit, not in base unit (promoted last game) |
| `INCV` | in last unit and base unit, and a unit-mate is not dressed |
| `STAY` | in last unit and base unit |
| `DNL` | in base unit, dressed last game, not in last unit (demoted last game) |
| `RET` | in base unit, missed last game |
| `NONE` | otherwise |

When a page exists and does not list the `UPV` player on PP1, the vacancy-fill flag is suppressed: the projection overrides the guess (fixture test `e_guess_overridden`).

### 3.4 Status and flags

`status` is one of `OK_PROJECTED`, `OK_CARRY_FORWARD`, `STALE_UNIT`, `NO_UNIT_HISTORY`, `AMBIGUOUS_NAME`, `NO_SCHEDULE`.

| Flag | Meaning |
|---|---|
| `PP1_PROJ_PROMOTED`, `PP1_PROJ_DEMOTED` | projection differs from the last realised unit for this player |
| `PP1_PROMOTED_LAST_GAME`, `PP1_DEMOTED_LAST_GAME`, `PP1_VACANCY_FILL`, `PP1_UNIT_MATE_OUT`, `PP1_RETURNING` | realised-history classes `UPL`, `DNL`, `UPV`, `INCV`, `RET` |
| `PP1_STALE_REALIZED_UNIT` | `games_since_unit` ≥ 1: the "change" is measured against an old unit |
| `PP1_NO_PREGAME_PROJECTION` | no capture finished before this game's start |
| `PP1_PROJECTION_NOT_PREGAME` | a page exists on disk for this team but none qualifies |
| `PP1_PROJECTION_PAGE_OLD` | page last edited more than 48 hours before the capture |
| `PP1_PROJ_PLAYER_OUT` | listed on PP1 and marked out on the same page |
| `PP1_DFO_INJURY_TAG` | the page carries `dtd`, `out` or `ir` for this player |
| `PP1_NAME_AMBIGUOUS` | two skaters on the team share a name key |

Leg-level shadow tags on NO points legs: `NO_CEILING_ROLE_RISING_CAUTION` (projected promotion, promoted last game, or vacancy fill), `NO_CEILING_DEMOTED_WATCH` (projected drop or demoted last game), `NO_CEILING_PP1_MEMBER_WATCH` (projected PP1 member). All three are log fields.

## 4. Validity: does the feature describe tonight's unit?

### 4.1 Parity with CLA-153

Stage B and the label rule were rebuilt from scratch and compared with CLA-153's panel.

| Check | Result |
|---|---|
| Skater-games matched (by team, game and stat line) | 11,398 of 11,412 |
| In-last-unit, in-tonight's-unit, predicted-promotee fields equal | 11,398 of 11,398 |
| Class label equal | 11,397 of 11,398 |
| Primary sample (previous real game covered, unit defined) | identical: 489 team-games, 402 with every label, 8,802 skater rows |

One definitional difference: when the last unit comes from two covered games back, CLA-153 counted the unit-less game as "missing"; this build does not. It changes 1,008 rows outside the primary sample and none inside it.

### 4.2 How fast a carried-forward unit goes stale

Share of tonight's five unit members named by the unit from k covered games earlier:

| Lag (covered games) | Team-games | Share named | All five right | Three or fewer right |
|---:|---:|---:|---:|---:|
| 1 | 528 | 83.9% | 51.7% | 16.3% |
| 2 | 501 | 80.6% | 40.5% | 20.4% |
| 3 | 472 | 76.9% | 31.4% | 27.5% |
| 4 | 443 | 75.0% | 26.4% | 31.4% |
| 5 | 419 | 73.2% | 21.5% | 34.4% |
| 6 | 388 | 72.0% | 20.4% | 38.1% |

- A unit loses about 2 to 4 points of accuracy per game of age. After six games it still names 72%.
- The base unit names 77.6% against 82.0% for the last unit on the same 373 team-games.
- On Dec 26, the first slate after the break, every team's realised unit was two to six games old. It still named 81.8% of that night's unit (22 team-games; all five right in 9).

So the gap a projection page can close is at most 16 points of membership, less than one slot in five per team-game.

### 4.3 The projection against the carry-forward

Captures finishing within 30 hours before puck drop, team-games where both a realised last unit and tonight's unit exist:

| Sample | Team-games | Projection names | Carry-forward names | Difference in slots ± SE | All five: projection / carry-forward |
|---|---:|---:|---:|---:|---:|
| All | 248 | 85.4% | 81.2% | +0.21 ± 0.07 | 139 / 110 |
| Same-day pregame | 15 | 96.0% | 90.7% | +0.27 ± 0.12 | 13 / 9 |
| Night before | 233 | 84.7% | 80.6% | +0.21 ± 0.07 | 126 / 101 |
| Realised unit fresh | 214 | 84.7% | 80.9% | +0.19 ± 0.08 | 116 / 96 |
| Realised unit stale | 34 | 90.0% | 82.9% | +0.35 ± 0.12 | 23 / 14 |
| Page edited within 24 h of capture | 193 | 85.7% | 81.9% | +0.19 ± 0.08 | 109 / 89 |
| Page older than 24 h | 55 | 84.4% | 78.9% | +0.27 ± 0.10 | 30 / 21 |
| Capture more than 30 h before | 30 | 86.0% | 84.0% | +0.10 ± 0.15 | 15 / 14 |

Standard errors treat team-games as independent; they are somewhat too small.

- The projection and the last realised unit are the **same five players in 177 of 248 team-games (71%)**.
- In the other 71, the projection names 82.5% and the carry-forward 67.9% (+0.73 ± 0.23 slots).
- Slot by slot: of 131 projected promotions, 89 were on the unit that night (67.9%). Of 131 projected drops, 37 stayed on it (28.2%); 120 of the 131 dressed.
- The gain is largest where the realised unit is stale (+0.35), which is exactly tonight's situation for nine teams.
- Ceiling: pages saved after puck drop on the same day match 87.3% of that game's top five by PP seconds (211 team-games, all five in 140). A listed first unit and "most PP seconds" are not the same thing, so about 87% is the most this measure can show.

Dec 26 forward check, players with a tracked leg: the projection's PP1 call was right for 216 of 237 (91.1%); the stale carry-forward's for 206 of 237 (86.9%). Seven of ten projected promotions were on the unit; one of eight projected drops was.

## 5. Leg-level results

Every label below uses only information stamped before the game started. The labels are rules with no fitted parameter, so the tables are out-of-sample by construction; the one fitted test (5.3) uses a chronological walk-forward split.

### 5.1 Projection labels against the production forecast

4,273 player-games with a pregame capture within 30 hours, 15 dates. "Production" is the v3 forecast in `data/predictions`. Standard errors are clustered by date.

| Label | Player-games | Production P(points ≥ 1) | Actual | Difference ± SE | Brier |
|---|---:|---:|---:|---:|---:|
| Projected drop (`DEMOTED`) | 125 | 39.2% | 53.6% | +14.4 ± 5.3 | 0.2546 |
| Projected promotion (`PROMOTED`) | 124 | 43.9% | 49.2% | +5.3 ± 4.5 | 0.2415 |
| Incumbent (`STAY`) | 1,042 | 50.8% | 54.5% | +3.75 ± 1.7 | 0.2411 |
| Not on PP1 (`OFF`) | 2,982 | 26.5% | 27.8% | +1.2 ± 1.1 | 0.1945 |

Model NO ceilings on points 2+ at a modelled 90%+:

| Label | Rungs | Modelled NO | Hit | Difference ± SE |
|---|---:|---:|---:|---:|
| `DEMOTED` | 64 | 94.2% | 85.9% | −8.3 ± 3.9 |
| `PROMOTED` | 49 | 93.5% | 91.8% | −1.7 ± 3.3 |
| `STAY` | 168 | 92.7% | 92.9% | +0.1 ± 2.6 |
| `OFF` | 2,754 | 96.2% | 95.6% | −0.6 ± 0.6 |

- The surprise is the projected-drop group. These players were in last game's top five by PP seconds, the page does not list them on PP1, and they scored far more often than production expected.
- My reading: last game's heavy PP time is real information about the player's form and role that the page ignores, and production under-weights it. I did not test that explanation.
- It is one cell of four at 2.7 standard errors. Treat it as a lead.

### 5.2 Projection labels against the Kalshi ask

1,284 graded real `KXNHLPTS` legs with a pregame capture within 30 hours, 8 dates (Dec 3–10). Ask and bid are the last pregame quote.

| Label, side | Legs | Hit | Ask | Mid | Hit − ask ± SE | Hit − mid ± SE | Brier (ask) | Brier (mid) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `DEMOTED`, NO | 51 | 78.4% | 85.2c | 84.3c | −6.8 ± 4.6 | −5.9 ± 4.6 | 0.1904 | 0.1893 |
| `PROMOTED`, NO | 55 | 81.8% | 81.8c | 80.9c | +0.0 ± 3.1 | +0.9 ± 3.0 | 0.1337 | 0.1333 |
| `STAY`, NO | 635 | 81.6% | 82.1c | 81.1c | −0.5 ± 0.8 | +0.4 ± 0.9 | 0.1424 | 0.1417 |
| `OFF`, NO | 514 | 81.5% | 84.5c | 83.1c | −3.0 ± 1.5 | −1.6 ± 1.9 | 0.1392 | 0.1378 |
| `STAY`, YES | 24 | 87.5% | 75.8c | 74.9c | +11.7 ± 4.1 | +12.7 ± 4.0 | 0.1217 | 0.1249 |

NO legs at a 90c+ ask (the band a ceiling leg has to live in):

| Label | Legs | Hit | Ask | Hit − ask ± SE |
|---|---:|---:|---:|---:|
| `DEMOTED` | 17 | 70.6% | 92.1c | −21.5 ± 12.2 |
| `PROMOTED` | 6 | 100% | 93.3c | +6.7 |
| `STAY` | 123 | 87.8% | 92.5c | −4.7 ± 3.2 |
| `OFF` | 242 | 91.3% | 92.6c | −1.3 ± 0.8 |

- **Projected promotions are priced.** The market's ask on these NO legs equalled their hit rate.
- **Projected drops under-hit as NO legs**, in the same direction as the production table. 51 legs cannot carry a rule, but the result is enough to block the opposite rule ("a dropped player is a safe ceiling").
- The 24 YES legs on incumbents hit well above their ask. They are not *PROT series legs, so they are outside the standing rule for YES player props and are reported only as a count.

### 5.3 Realised-history classes: walk-forward class offsets

1,293 real legs in CLA-153's primary sample (Dec 3–11, 9 dates), reproduced here from the rebuilt labels:

| Class | Legs | Hit | Ask | Hit − ask ± SE | Brier (ask) | Brier (mid) |
|---|---:|---:|---:|---:|---:|---:|
| Demoted last game (`DNL`) | 87 | 89.7% | 84.8c | +4.9 ± 2.0 | 0.0902 | 0.0910 |
| Promoted last game (`UPL`) | 112 | 84.8% | 82.8c | +2.0 ± 2.5 | 0.1305 | 0.1308 |
| Incumbent (`STAY`) | 582 | 79.2% | 81.8c | −2.6 ± 1.2 | 0.1576 | 0.1565 |
| Incumbent, unit-mate out (`INCV`) | 29 | 86.2% | 83.0c | +3.2 ± 7.9 | 0.1242 | 0.1249 |
| Not on a unit (`NONE`) | 474 | 80.8% | 84.5c | −3.7 ± 1.4 | 0.1453 | 0.1399 |

Walk-forward test: dates in order; for each test date from the fourth on, a shrunk log-odds offset per class is learned on all earlier dates and applied to the mid.

| Arm | Test legs | Dates | Brier |
|---|---:|---:|---:|
| Mid, unadjusted | 722 | 6 | 0.14484 |
| Ask, unadjusted | 722 | 6 | 0.14877 |
| Mid + one global offset | 722 | 6 | 0.14494 |
| Mid + class offsets | 722 | 6 | 0.14509 |

- Class offsets are worse than the plain mid by 0.0002 ± 0.0011 and worse than the global offset by 0.0001 ± 0.0008.
- In the 90%+ band (mid ≥ 0.90): 166 test legs, hit 89.8% against a 92.0% mid; Brier 0.09324 for the mid and 0.09358 with class offsets.
- **Reject as a probability adjustment.** This agrees with CLA-153.

Note the two "demoted" labels disagree. Demoted by realised ice time last game (`DNL`): NO legs ran 4.9 points above the ask. Dropped by the projection page while still in last game's top five (`DEMOTED`): NO legs ran 6.8 points below it. They are different players, and neither result is confirmed.

### 5.4 Forward holdout: Dec 26

None of the Dec 26 slate was in CLA-153. 299 tracked legs; 292 graded from the ESPN box (6 players did not dress, 1 name was ambiguous).

| Group | Legs | Hit | Ask | Mid | Brier (ask) | Brier (mid) |
|---|---:|---:|---:|---:|---:|---:|
| All graded legs | 292 | 84.2% | 83.0c | 81.9c | 0.1204 | 0.1215 |
| `PROMOTED`, NO | 11 | 90.9% | 84.6c | 83.7c | 0.0560 | 0.0568 |
| `DEMOTED`, NO | 9 | 88.9% | 85.9c | 85.0c | 0.0729 | 0.0734 |
| `STAY`, NO | 129 | 85.3% | 83.9c | 82.9c | 0.1194 | 0.1205 |
| `OFF`, NO | 136 | 82.4% | 82.3c | 81.3c | 0.1281 | 0.1294 |

Calibration of the mid on the same 292 legs:

| Mid band | Legs | Hit | Mean mid | Mean ask |
|---|---:|---:|---:|---:|
| under 80% | 122 | 73.0% | 72.2% | 73.4c |
| 80–90% | 93 | 87.1% | 85.6% | 86.5c |
| 90–95% | 66 | 98.5% | 92.5% | 93.3c |
| 95%+ | 11 | 100% | 96.0% | 97.2c |

NO legs at a 90c+ ask: `DEMOTED` 5 of 5, `PROMOTED` 3 of 3, `STAY` 34 of 36 (94.4% against 93.8c), `OFF` 55 of 56.

- **The Dec 3–10 under-hit on projected drops did not repeat** (8 of 9, and 5 of 5 at 90c+). Nine legs settle nothing either way.
- **The earlier "PP1 member at 90c+" shortfall did not repeat either** (34 of 36), as on Dec 16–17 in CLA-153.
- One more model-side reading from the same night: production gave carried-forward PP1 members a 51.3% chance of a point and 59.4% scored (106 players); model NO ceilings on tagged players hit 92.8% against 95.6% modelled (139 stacked rungs), while untagged ceilings hit 98.7% against 97.8% (536).
- Shots floors at a modelled 90%+: 32 of 35 for projected PP1 members (91.4% against 92.4% modelled), 5 of 6 for others. Too few to read.

### 5.5 What this means for each goal in the brief

| Goal | Finding | Use |
|---|---|---|
| Protected star floors (YES, *PROT) | No *PROT points legs exist in the data; shots floors are 32 of 35 | No evidence; log only |
| Right-tail breakouts / NO ceilings | Projected promotion is priced; projected drop under-hit once and not the second time | Shadow tags only; never treat a projected drop as a safer ceiling |
| Tail-total and spread boosters | CLA-153 found no stable effect of a PP1 vacancy on totals; not re-tested | None |
| Dabble 16-leg accuracy | CLA-153 had 18 and 12 graded legs in the change classes; no new graded Dabble legs | Not testable; the feed carries `dabble_line` for when legs accrue |
| Combo multiplier efficiency | No probability change survives, so no multiplier effect | None |
| Pre-bet and post-mortem audit | Works today: source freshness, stale-unit, page-age, *PROT and name guards | Adopt as log fields |

## 6. Prototype

Folder: `research/claude_architect/reports/CLA-243_scripts/`.

### 6.1 Files

| File | Role | Run in this session |
|---|---|---|
| `inflate_gz.jq`, `dfo/README_inflate.md` | gzip/DEFLATE decoder and page parser | Yes: 667 pages |
| `stage_a_games.jq` | ESPN summary → game row with PP seconds | Yes: 317 games |
| `stage_b_asof.jq` | games + schedule → as-of unit state per team-game, plus the current state | Yes: 666 rows |
| `stage_b2_panel.jq` | historical skater-game label panel (validation) | Yes: 11,412 rows |
| `stage_c_shadow.jq` | state + forecast + capture runs + pages → shadow feed | Yes: Dec 26, Dec 27, fixtures |
| `stage_d_legs.jq` | feed + leg requests → pre-bet audit rows | Yes: 299 + 108 legs, fixtures |
| `stage_e_postmortem.jq` | audit rows + realised panel → graded rows | Yes: Dec 26 |
| `pp1_projected_changes.py`, `test_pp1_projected_changes.py` | Python port and unittest | **No. Python was refused.** |
| `dfo/dfo_<day>.jsonl` (21 files) | parsed pages | Output |
| `shadow_nhl05_2026-12-26.jsonl`, `shadow_nhl05_2026-12-27.jsonl` | feed | Output |
| `legs_nhl05_2026-12-26.jsonl`, `legs_nhl05_2026-12-27.jsonl`, `postmortem_nhl05_2026-12-26.jsonl` | audit and graded rows | Output |
| `tests/` | fixtures (`fx_*`) and stage outputs on them (`out_*`) | Output |

`jq -f` is refused in this runner, so each program was pasted inline; the saved `.jq` files hold the same text. Stage B carries the cutoff date as a literal (`"2026-12-27"`); stage C reads the slate date from the forecast file.

### 6.2 Daily run order

```
1. od -An -v -tu1 data/raw/lineups/dailyfaceoff/<day>/*.html.gz | jq -s -c '<inflate_gz.jq>'  > dfo/dfo_<day>.jsonl
2. cat data/raw/grading/espn_nhl_*.json | jq -c '<stage_a_games.jq>'                          > stage_a_games.jsonl
3. cat sched243.jsonl stage_a_games.jsonl | jq -s -c '<stage_b_asof.jq>'                      > stage_b_asof.jsonl
4. cat sched243.jsonl stage_b_asof.jsonl data/predictions/nhl_<slate>.json \
       data/raw/lineups/runs/*.json dfo/dfo_*.jsonl | jq -s -c '<stage_c_shadow.jq>'          > shadow_nhl05_<slate>.jsonl
5. cat shadow_nhl05_<slate>.jsonl <legs>.jsonl | jq -s -c '<stage_d_legs.jq>'                 > legs_nhl05_<slate>.jsonl
6. (next day) cat legs_nhl05_<slate>.jsonl panel243.jsonl | jq -s -c '<stage_e_postmortem.jq>' > postmortem_nhl05_<slate>.jsonl
```

With Python available, `pp1_projected_changes.py` exposes the same stages as subcommands (`stage-a`, `stage-b`, `dfo`, `stage-c`, `stage-d`, `stage-e`) and reads the gzip pages directly.

### 6.3 Core logic

```
state(team, slate):                      # games before the slate only
    last_unit   = top5_by_pp_seconds(latest covered game with team PP >= 120 s)
    base_unit   = top5_by_total_pp_seconds(5 covered games before the previous one, >= 3)
    stale_games = scheduled games after the last-unit game and before the slate

projection(team, game):
    page = latest capture whose run finished before game.start      # else none
    proj_pp1 = page.pp1 minus players the page marks out or ir

row(player):
    proj        = player in proj_pp1            if page else player in last_unit
    proj_change = PROMOTED | DEMOTED | STAY | OFF   (proj against last_unit)
    pp1_class   = CLA-153 label from last_unit, base_unit and the dressed list
    status      = OK_PROJECTED if page else OK_CARRY_FORWARD if stale_games == 0 else STALE_UNIT
    applied = false; p_adjustment = 0; stake_usd_change = 0
```

### 6.4 Tests

Fixtures are two synthetic teams over six games (`tests/fx_*`): one unit change in the last game, one missing player, one team with two uncovered games, one pregame page and one page captured after the start.

| Group | Assertions | Passed |
|---|---:|---:|
| Feed with a projection page (`out_stage_c_dfo.jsonl`) | 11 | 11 |
| Feed without a page (`out_stage_c_nodfo.jsonl`) | 5 | 5 |
| Leg annotator (`out_stage_d.jsonl`) | 8 | 8 |

What they pin down, by example:

- Player G is on the page's PP1 and was not in the last unit → `PROMOTED`, flag `PP1_PROJ_PROMOTED`, NO leg tagged `NO_CEILING_ROLE_RISING_CAUTION`.
- Player E would be the vacancy-fill guess from ice time, but the page gives the slot to G → no `PP1_VACANCY_FILL` flag. Without the page, E gets `UPV` and the flag.
- Team CCC's only page finished after puck drop → ignored; rows stay `carry_forward`, `STALE_UNIT`, `games_since_unit` 2, flags `PP1_PROJECTION_NOT_PREGAME` and `PP1_STALE_REALIZED_UNIT`.
- A YES leg on a non-*PROT ticker → `audit.yes_without_prot: true`.
- A player name with a bracketed suffix → `join: "AMBIGUOUS_NAME"`, no flags.
- No row contains outcome data; every row has `applied: false` and `stake_usd_change: 0`.

On real data the checks were the CLA-153 parity (4.1), the page counts (2.2) and the Dec 26 grading totals (5.4).

`test_pp1_projected_changes.py` repeats these cases against the Python port and compares the port's output with the saved `jq` outputs. It has not been run.

## 7. Shadow-output schema

### 7.1 Feed row: `cla243.nhl05.v1` (one per forecast player per slate)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `generated_at_utc`, `slate_date`, `forecast_generated_utc` | string | provenance |
| `game_id`, `start_utc`, `team`, `opp`, `is_home` | string / bool | NHL game id and scheduled start |
| `athlete_id`, `player`, `player_key` | string | NHL player id, display name, join key |
| `status` | string | see 3.4 |
| `unit_source` | string | `dfo_projected`, `carry_forward` or `none` |
| `proj_pp1` | bool or null | best pregame answer to "is he on PP1 tonight" |
| `proj_change` | string or null | `PROMOTED`, `DEMOTED`, `STAY`, `OFF` |
| `pp1_class` | string or null | realised-history class (3.3) |
| `realized` | object | `last_unit_date`, `games_since_unit`, `fresh`, `in_last_unit`, `in_base_unit`, `last_pp_sec`, `last_team_pp_sec`, `pp_sec_per_game_last5`, `games_last5`, `covered_games` |
| `projection` | object or null | `source`, `cap_day`, `captured_utc`, `page_updated_at`, `page_age_hours`, `pregame_ok`, `listed`, `groups`, `on_pp1`, `on_pp2`, `injury`, `game_time_decision`, `open_pp1_slots` |
| `team_last_unit`, `team_base_unit`, `team_proj_pp1`, `team_vacancies` | arrays of keys | team context |
| `flags` | array | see 3.4 |
| `rungs` | array | per market (`points` 1–3, `shots_on_goal` 1–5): `k`, `dabble_line` (k − 0.5), `p_yes`, `p_no`, `class` (`floor` if P(yes) ≥ 0.90, `ceiling` if ≤ 0.10), `band` (`90-95`, `95-98`, `98+`), `shadow_tag` |
| `prot_required_on_yes` | true | standing rule, restated on every row |
| `applied`, `p_adjustment`, `stake_usd_change` | false, 0, 0 | nothing is applied |

### 7.2 Leg row: `cla243.nhl05.leg.v1` (one per requested leg)

`ticker`, `side`, `market`, `threshold`, `player`, `player_key`, `team`, `slate_date`, `tip`, `quote_time`, `ask`, `bid`, `mid`, `tracker_cal_p`, `tracker_model_p`, `join` (`OK`, `NO_SHADOW_ROW`, `AMBIGUOUS_NAME`), `status`, `unit_source`, `proj_pp1`, `proj_change`, `pp1_class`, `in_last_unit`, `games_since_unit`, `flags`, `prod_p_side`, `shadow_tag`, `audit` {`prot_required`, `yes_without_prot`, `quote_before_tip`, `unit_source_fresh`}, `action` (`LOG_ONLY`), `applied`, `p_adjustment`, `stake_usd_change`.

### 7.3 Post-mortem row: `cla243.nhl05.postmortem.v1`

The leg row plus `graded`, `void_reason` (`NOT_IN_BOX`, `AMBIGUOUS_NAME`, `NO_SHADOW_ROW`), `points`, `won`, `pp_sec_tonight`, `team_pp_sec_tonight`, `in_unit_tonight`, `unit_call` (`RIGHT` or `WRONG`: was `proj_pp1` right).

### 7.4 How each consumer reads it

**Kalshi parlay builder** (Protected Picks stays enabled on every parlay; *PROT stays mandatory on every YES player prop):

- Join on `team` + `player_key`. Log `status`, `proj_change`, `flags` and the rung's `shadow_tag` beside each candidate leg.
- Change nothing: no probability shift, no veto, no stake change. The leg probability stays the existing price-anchored value.
- If a flag is ever promoted (section 8), its only permitted action is a swap: when two candidate ceilings are otherwise equal, or the safer rung is at its exposure cap, **switch to a different player** without the tag. It never moves a leg to a tighter rung.

**Dabble 16-leg builder** (slips stay exactly 16 legs):

- Read `rungs[].dabble_line` and `flags`. Log the tag for each of the 16 legs.
- Same swap-only rule; a tagged leg is replaced by another player's leg, so the slip still has 16.

**Pre-bet audit** (stage D rows):

- `audit.yes_without_prot` true → the existing *PROT rule already refuses the leg; this field makes the reason visible.
- `audit.unit_source_fresh` false, or flags `PP1_STALE_REALIZED_UNIT` / `PP1_PROJECTION_PAGE_OLD` → note "PP role not confirmed today" on the ticket. Informational.
- `join` not `OK` → the leg has no PP1 context; do not infer one.

**Post-mortem** (stage E rows): after a miss, `unit_call`, `proj_change` and `pp_sec_tonight` say whether the role moved against the leg and whether the projection saw it coming.

### 7.5 Tonight's feed (Dec 27)

- 323 rows, 14 teams, all `OK_PROJECTED` from the capture that finished at 6:20 PM PT on Dec 26.
- Realised unit fresh for 5 teams (BOS, CBJ, MTL, NJD, NYI); 2 to 6 games stale for 9 (209 rows flagged).
- Page older than 48 hours for CBJ, COL, DAL, PHI (91 rows flagged).
- 11 projected promotions and 13 projected drops, most of them measured against a stale unit. One open PP1 slot: Chicago lists Patrick Kane on PP1 and as out.
- 108 tracked legs annotated in `legs_nhl05_2026-12-27.jsonl`: 63 `STAY`, 30 `OFF`, 8 `PROMOTED`, 7 `DEMOTED`; 3 YES legs on non-*PROT tickers. These are ungraded and form the next forward day.

## 8. Promotion criteria

Nothing is promoted by this brief. Stake changes proposed: $0.

**A. The feed becomes a trusted pregame input when all hold:**

1. At least 20 slates with a capture finishing 30 minutes or more before the first puck drop, covering 95% or more of slate teams.
2. On 300 or more team-games with a same-day capture, the projection names at least 85% of the realised unit and beats the carry-forward by at least 0.15 slots per team-game.
3. The Python port has been executed and its unittest passes, including equality with the `jq` outputs.

**B. A flag may influence leg choice (swap only) when all hold, on legs not used to find it:**

1. At least 300 graded real legs in the flagged cell at an ask of 90c or more, over at least 20 dates.
2. Hit rate minus ask at least two date-clustered standard errors from zero, with the same sign in both chronological halves.
3. Walk-forward Brier better than the mid by at least 0.001, with the interval excluding zero.
4. It also beats the current `min(model, mid)` anchor on the same legs.

**C. Drop a tag** if, after 300 graded legs, its hit rate minus ask is within two standard errors of zero. At roughly 7 to 15 legs per night in the change cells, B.1 needs about two months of slates.

**D. Never** used to raise a stake, to move a leg to a tighter rung, or to place a YES player prop outside a *PROT series.

## 9. Tickets

| # | Owner | Ticket | Why |
|---|---|---|---|
| 1 | Bet Placer / capture owner | Run the lineup capture before games: late morning PT after skates, and again about 45 minutes before the first puck drop | 233 of 248 usable pregame pages were night-before pages; only 15 team-games have a same-day capture |
| 2 | Capture owner | Record each page's own capture second and `updatedAt` in the run file | The feed currently uses the run's finish time for every page |
| 3 | Data | Backfill ESPN summaries for Dec 12–15 and Dec 18–22 (75 games) plus the missing Dec 11 game, and keep them daily | Nine of tonight's fourteen teams have a realised unit two to six games old |
| 4 | NHL model owner | Check the PP features: production is 3.75 ± 1.7 points low on points 1+ for projected PP1 incumbents (1,042 player-games) and 14.4 ± 5.3 low for players the page drops (125) | Model-side lead; CLA-153 relayed a report that the `pp` column has been empty since Dec 9 |
| 5 | Any worker with Python | Execute `test_pp1_projected_changes.py` | The port is unexecuted |
| 6 | Pre-bet audit owner | Add the stage D row as log fields | Works today, costs nothing |

## 10. Limits

- One partial season. Real-leg tables cover 8 or 9 dates in early December plus one forward day.
- About ten label cells were inspected across sections 5.1 to 5.4; a 2.7-standard-error cell among them is unremarkable.
- Only `KXNHLPTS` points legs were available as real legs. No *PROT points legs, no real shots legs, no graded Dabble legs in the change classes.
- The pregame dressed list comes from the page when there is one, otherwise from the forecast roster, which does not know scratches.
- Unit-accuracy standard errors ignore that two teams share a game and that a team repeats across dates.
- Ask and bid are the last tracked pregame quote, not a fill price.
- All computation was inline `jq`. Python, DuckDB and gzip tools were refused; the Python port and its tests were written but not run.
- Line references: `models/nhl_r2/capture.py:48-57` as read at about 7:05 AM PT on Dec 27.
