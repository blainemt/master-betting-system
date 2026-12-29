# Pre-Flight — Dec 26, 2026 Wave 5: empty grid cells, 50x / 100x and higher

- Written: 2026-12-26T13:54:39.504528-08:00 (before any RFQ or fill).
- Request: Slate Planner ask-h4slpu; blaine_request_id t2934u. Stake USD 5.00 all-in per ticket. Live Kalshi cash before: USD 444.2307. Cash differs from the earlier USD 484.11 because of a separate, previously unlogged protected-picks combo filled at 1:47 PM PT (order 01a2b452-e060-7f01-8781-492ba2f06c8c) and other account changes.
- :8787 model health: GET / -> 200; GET /status -> 200.
- CoS-101: commit ad7d8655d is an ancestor of HEAD 148f05d35; differences in placement/calibration files: none.
- QUOTE_EV_MIN override (t3104u): Blaine t3104u (Dec 26 2026, 11:16 AM PT): larger-leg parlays are not optimizing for quote EV; more legs are wanted to increase payout. QUOTE_EV_MIN >= 1.05 and positive combined calibrated EV are waived for this wave only; all leg-accuracy and safety checks and fill/fair >= 60% remain enforced. Implemented only in this placement process by removing quote_ev_below_min and passing require_positive_cal_ev=False. Shared placement code is unchanged.
- Protection: protected_picks: false. Blaine previously preferred Protected Picks as a default, but CoS-085C/CoS-086/CoS-094 hard-deny Kalshi *PROT YES injury-protection markets (83.0% OOS vs 88.3% ask). Main Grok Bot and Chief of Staff approved protected_picks: false at 10:53 AM PT Dec 26. All legs are standard markets; injured or uncertain players are excluded. This wave explicitly specifies protected_picks: false. Blaine's 1:49 PM PT t3152u Protected Star-Floor Booster preference describes a separate protected style.
- Quote guards: fill/fair >= 60%, where fair = 1 / product of live side asks; BP-64 fill multiple >= 50% of target. If the first RFQ fails either guard, cancel only that RFQ and requote once. Abort if neither quote is acceptable.
- Calibration: every leg recomputed from raw model_p and live side ask with engine.alt_ladder.cal_prob through place_combo.enrich_cal_p; alt_ladder.cal_prob provenance throughout.
- Baseline: 0 resting orders; 3 preexisting open RFQ(s): 9378c58e-1012-4740-b6bb-b2dba31a2cd5, aed4ba74-3d4a-42f5-9c8f-28554761f87c, a25d6942-4d02-4fb1-a302-c5edd650acdc. Preexisting RFQs will not be cancelled.
- Scope: unstarted Dec 26 NBA/NHL games starting at 3:00 PM PT or later only, ahead of the 2:45 PM PT deadline. Excluded POR @ WAS, CHA @ ATL, IND @ UTAH, Dec 27+, NCAAB/CBB, and NFL.
- Forecast: data/predictions/nba_2026-12-26.json generated 2026-12-26T13:45:13.637557-08:00, injuries as of 2026-12-26T13:45:16-08:00; NHL forecast data/predictions/nhl_2026-12-26.json generated 2026-12-25T19:33:35.502475-08:00.
- NHL goalies (data/logs/nhl_goalie_pretip.log): [2026-12-26 13:51:59 PST] slate 2026-12-26: games=11 inserted=11 skipped_post_tip=0 | TBL@FLA 2026-12-26T23:00:00Z Andrei Vasilevskiy(Likely)/Jacob Markstrom(Confirmed); WPG@MIN 2026-12-27T00:00:00Z Stuart Skinner(Confirmed)/Jesper Wallstedt(Confirmed); DET@NSH 2026-12-27T00:00:00Z Michal Postava(None)/Juuse Saros(Likely); NJD@BUF 2026-12-27T00:00:00Z Connor Hellebuyck(Confirmed)/Colten Ellis(Likely); TOR@MTL 2026-12-27T00:00:00Z Anthony Stolarz(Likely)/Jakub Dobes(Confirmed); PIT@CAR 2026-12-27T00:00:00Z Arturs Silovs(Confirmed)/Pyotr Kochetkov(Likely); NYI@BOS 2026-12-27T00:00:00Z Semyon Varlamov(Confirmed)/Michael DiPietro(Confirmed); CBJ@WSH 2026-12-27T01:00:00Z Jet Greaves(Likely)/Logan Thompson(Confirmed); VGK@SJS 2026-12-27T03:00:00Z Adin Hill(Likely)/Alex Nedeljkovic(Confirmed); UTA@LAK 2026-12-27T03:00:00Z Karel Vejmelka(None)/Anton Forsberg(None); VAN@CGY 2026-12-27T03:00:00Z Leevi Merilainen(Likely)/Dustin Wolf(Confirmed)
- Injuries: live ESPN NBA and NHL feeds checked at 2026-12-26T13:54:39.504586-08:00; latest official NBA report research/availability/snapshots/2026-12-26/nba_official_03_00PM_1209PT.txt. Selected legs: 0 Q/O/D/DTD.
- Forecast timing: the latest available forecast is used; the generic check rejecting a forecast fetched more than 90 minutes before a later tip is recorded as a warning only, as in earlier waves. Live injury and game-status checks remain enforced.
- Provenance: research/leg_provenance/2026-12-26_wave5_grid_50_100.json and research/leg_provenance/2026-12-26_wave5_grid_50_100_selected.json (38 selected unique legs allowed).
- Ranking: legs are listed by highest alt_ladder_cal_p first. Tickets maximize joint calibrated survival probability subject to at least 55x fair, a small buffer above the 50x target for quote movement and maker haircut.
- Anti-trap filters: all legs side ask >= 0.85, including NBA NO; NO legs with model_p - side_ask >= 5pp vetoed unless an extreme ceiling (threshold >= 2x forecast mean and model_p >= 95%); no lower NO rung used after a safer ceiling rung on the same player/stat reaches its exposure cap.
- Leg filters: model_p and alt_ladder_cal_p meet each ticket floor; model_p > side ask and alt_ladder_cal_p > side ask; spread <= 0.04; CoS-101 OOS tier gate passed; 0 quarantined CoS-094 props; 0 *PROT YES; BP-59 KXNBA3PT NO veto; <= 2 capped low-count NO per ticket; <= 1 prop per player per ticket.
- Additional markets checked: no qualifying KXNBAPRA or NHL YES legs; no open KXNHLSOG markets today. Accent-normalized player-name matching recovered additional modeled legs.
- Exposure: ordinary legs <= 2 tickets within Wave 5. Capped low-count NO props, including KXNHLPTS NO, have 0 repeats across Wave 5 and the entire day.
- Legs removed during planning refresh: [].

## Pool depth

- 66 qualifying legs (39 NBA, 27 NHL), 61 distinct players, 15 games; 31 legs unused earlier today.
- 80%+ tier: 66 legs (39 NBA, 27 NHL), 61 players, 15 games; maximum 63.86x fair with 36 legs; longest compatible ticket 36 legs.
- 85%+ tier: 66 legs (39 NBA, 27 NHL), 61 players, 15 games; maximum 63.86x fair with 36 legs; longest compatible ticket 36 legs.
- Allocation: the two 50x tickets are the reachable cells. Remaining capacity after them: 10 legs, 2.41x fair.
- 70% and 75% cells skipped: blocked by the standing 80% floor.

- Skipped D26_85_100X (100x): 85%+ pool ceiling is 63.86x fair (36 legs), below 100x. Remaining capacity after the two 50x tickets: 10 legs, 2.41x fair.
- Skipped D26_85_250X (250x): 85%+ pool ceiling is 63.86x fair (36 legs), below 250x. Remaining capacity after the two 50x tickets: 10 legs, 2.41x fair.
- Skipped D26_85_500X (500x): 85%+ pool ceiling is 63.86x fair (36 legs), below 500x. Remaining capacity after the two 50x tickets: 10 legs, 2.41x fair.
- Skipped D26_85_1000X (1000x): 85%+ pool ceiling is 63.86x fair (36 legs), below 1000x. Remaining capacity after the two 50x tickets: 10 legs, 2.41x fair.
- Skipped D26_85_LONG (50-60 legs): Longest compatible 85%+ ticket is 36 legs, below the required 50-60 legs; pool ceiling 63.86x fair.

## D26_80_50X

35 legs; tier >= 80%; stake USD 5.00; target 50.00x; requested_target: "50x"; fair multiple from live asks 55.01x; calibrated-model fair multiple 48.77x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 5 tickets |
|---:|---|---|---|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 1 |
| 2 | KXNHLPTS-26DEC26VANCGY-CGYRSTROME22-2 | NO | Ryan Strome | 0.93 | 0.03 | 0.9495 | 0.9368 | Not listed | CAPPED_OK | 1 |
| 3 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.93 | 0.01 | 0.9456 | 0.9320 | Not listed | STD | 2 |
| 4 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-20 | NO | Ja'Kobe Walter | 0.93 | 0.01 | 0.9413 | 0.9315 | Not listed | STD | 2 |
| 5 | KXNBAAST-26DEC26TORORL-TORCMURRAYBOYLES30-6 | NO | Collin Murray-Boyles | 0.93 | 0.02 | 0.9365 | 0.9308 | Not listed | STD | 2 |
| 6 | KXNBAAST-26DEC26NOPBKN-BKNTMURPHY25-6 | NO | Trey Murphy III | 0.93 | 0.01 | 0.9315 | 0.9302 | Not listed | STD | 1 |
| 7 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 8 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 9 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.92 | 0.01 | 0.9327 | 0.9217 | Not listed | STD | 2 |
| 10 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.92 | 0.01 | 0.9299 | 0.9213 | Not listed | STD | 2 |
| 11 | KXNBAREB-26DEC26PHXDAL-PHXDMURRAY5-8 | NO | Dejounte Murray | 0.92 | 0.01 | 0.9292 | 0.9212 | Not listed | STD | 2 |
| 12 | KXNBAPTS-26DEC26DETCHI-DETIJOESF-25 | NO | Isaiah Joe | 0.92 | 0.02 | 0.9204 | 0.9201 | Not listed | STD | 2 |
| 13 | KXNHLPTS-26DEC26NYIBOS-NYIMMACCELLI63-2 | NO | Matias Maccelli | 0.90 | 0.01 | 0.9369 | 0.9129 | Not listed | CAPPED_OK | 1 |
| 14 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.91 | 0.02 | 0.9125 | 0.9103 | Not listed | STD | 2 |
| 15 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.90 | 0.02 | 0.9486 | 0.9063 | Not listed | STD | 2 |
| 16 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.90 | 0.01 | 0.9370 | 0.9048 | Not listed | STD | 2 |
| 17 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 18 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 19 | KXNBAREB-26DEC26TORORL-ORLNVUCEVIC9-12 | NO | Nikola Vucevic | 0.89 | 0.01 | 0.9339 | 0.8957 | Not listed | STD | 2 |
| 20 | KXNBAREB-26DEC26MEMLAC-MEMZEDEY14-12 | NO | Zach Edey | 0.89 | 0.01 | 0.8924 | 0.8903 | Not listed | STD | 2 |
| 21 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.88 | 0.02 | 0.9139 | 0.8844 | Not listed | STD | 2 |
| 22 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.88 | 0.03 | 0.9034 | 0.8830 | Not listed | STD | 2 |
| 23 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.88 | 0.01 | 0.8884 | 0.8811 | Not listed | STD | 2 |
| 24 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.87 | 0.02 | 0.9094 | 0.8751 | Not listed | STD | 2 |
| 25 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 26 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.87 | 0.02 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 27 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.86 | 0.01 | 0.8921 | 0.8642 | Not listed | STD | 2 |
| 28 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.86 | 0.01 | 0.8901 | 0.8639 | Not listed | STD | 2 |
| 29 | KXNBAREB-26DEC26DETCHI-DETDJENKINS24-6 | NO | Daniss Jenkins | 0.86 | 0.01 | 0.8698 | 0.8613 | Not listed | STD | 2 |
| 30 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | STD | 2 |
| 31 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 32 | KXNBAREB-26DEC26DETCHI-DETPREED7-10 | NO | Paul Reed | 0.85 | 0.03 | 0.8832 | 0.8543 | Not listed | STD | 2 |
| 33 | KXNBA3PT-26DEC26NOPBKN-BKNEDEMIN8-1 | YES | Egor Demin | 0.85 | 0.01 | 0.8687 | 0.8524 | Not listed | STD | 2 |
| 34 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-12 | NO | Ausar Thompson | 0.85 | 0.01 | 0.8528 | 0.8504 | Not listed | STD | 2 |
| 35 | KXNBAREB-26DEC26NOPBKN-NOPMPORTER17-10 | NO | Michael Porter Jr. | 0.85 | 0.01 | 0.8510 | 0.8501 | Not listed | STD | 2 |

## D26_85_50X

34 legs; tier >= 85%; stake USD 5.00; target 50.00x; requested_target: "50x"; fair multiple from live asks 55.22x; calibrated-model fair multiple 48.84x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 5 tickets |
|---:|---|---|---|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.93 | 0.01 | 0.9456 | 0.9320 | Not listed | STD | 2 |
| 2 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-20 | NO | Ja'Kobe Walter | 0.93 | 0.01 | 0.9413 | 0.9315 | Not listed | STD | 2 |
| 3 | KXNBAAST-26DEC26TORORL-TORCMURRAYBOYLES30-6 | NO | Collin Murray-Boyles | 0.93 | 0.02 | 0.9365 | 0.9308 | Not listed | STD | 2 |
| 4 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 5 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 6 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.92 | 0.01 | 0.9327 | 0.9217 | Not listed | STD | 2 |
| 7 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.92 | 0.01 | 0.9299 | 0.9213 | Not listed | STD | 2 |
| 8 | KXNBAREB-26DEC26PHXDAL-PHXDMURRAY5-8 | NO | Dejounte Murray | 0.92 | 0.01 | 0.9292 | 0.9212 | Not listed | STD | 2 |
| 9 | KXNBAPTS-26DEC26DETCHI-DETIJOESF-25 | NO | Isaiah Joe | 0.92 | 0.02 | 0.9204 | 0.9201 | Not listed | STD | 2 |
| 10 | KXNHLPTS-26DEC26UTALA-UTAALEE72-2 | NO | Anders Lee | 0.90 | 0.01 | 0.9323 | 0.9113 | Not listed | CAPPED_OK | 1 |
| 11 | KXNHLPTS-26DEC26NJBUF-NJDHAMILTON7-2 | NO | Dougie Hamilton | 0.90 | 0.02 | 0.9305 | 0.9107 | Not listed | CAPPED_OK | 1 |
| 12 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.91 | 0.02 | 0.9125 | 0.9103 | Not listed | STD | 2 |
| 13 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.90 | 0.02 | 0.9486 | 0.9063 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.90 | 0.01 | 0.9370 | 0.9048 | Not listed | STD | 2 |
| 15 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 16 | KXNBAAST-26DEC26NOPBKN-NOPZWILLIAMSON1-6 | NO | Zion Williamson | 0.90 | 0.01 | 0.9019 | 0.9002 | Not listed | STD | 1 |
| 17 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 18 | KXNBAREB-26DEC26TORORL-ORLNVUCEVIC9-12 | NO | Nikola Vucevic | 0.89 | 0.01 | 0.9339 | 0.8957 | Not listed | STD | 2 |
| 19 | KXNBAREB-26DEC26MEMLAC-MEMZEDEY14-12 | NO | Zach Edey | 0.89 | 0.01 | 0.8924 | 0.8903 | Not listed | STD | 2 |
| 20 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.88 | 0.02 | 0.9139 | 0.8844 | Not listed | STD | 2 |
| 21 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.88 | 0.03 | 0.9034 | 0.8830 | Not listed | STD | 2 |
| 22 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.88 | 0.01 | 0.8884 | 0.8811 | Not listed | STD | 2 |
| 23 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.87 | 0.02 | 0.9094 | 0.8751 | Not listed | STD | 2 |
| 24 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 25 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.87 | 0.02 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 26 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.86 | 0.01 | 0.8921 | 0.8642 | Not listed | STD | 2 |
| 27 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.86 | 0.01 | 0.8901 | 0.8639 | Not listed | STD | 2 |
| 28 | KXNBAREB-26DEC26DETCHI-DETDJENKINS24-6 | NO | Daniss Jenkins | 0.86 | 0.01 | 0.8698 | 0.8613 | Not listed | STD | 2 |
| 29 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | STD | 2 |
| 30 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 31 | KXNBAREB-26DEC26DETCHI-DETPREED7-10 | NO | Paul Reed | 0.85 | 0.03 | 0.8832 | 0.8543 | Not listed | STD | 2 |
| 32 | KXNBA3PT-26DEC26NOPBKN-BKNEDEMIN8-1 | YES | Egor Demin | 0.85 | 0.01 | 0.8687 | 0.8524 | Not listed | STD | 2 |
| 33 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-12 | NO | Ausar Thompson | 0.85 | 0.01 | 0.8528 | 0.8504 | Not listed | STD | 2 |
| 34 | KXNBAREB-26DEC26NOPBKN-NOPMPORTER17-10 | NO | Michael Porter Jr. | 0.85 | 0.01 | 0.8510 | 0.8501 | Not listed | STD | 2 |


## Final result — 2026-12-26T13:56:15.133617-08:00

- D26_80_50X filled: order 01a2b459-e540-75cb-b0c8-eab4f44a3431, 35 legs, 245.09 contracts, gross USD 4.6567 + fee USD 0.3198 = USD 4.9765 all-in, max payout USD 245.09, net 49.25x, fill/fair 0.895, calibrated EV 1.0099.
- D26_85_50X filled: order 01a2b45a-8568-72c7-8519-bd26a24eac74, 34 legs, 245.09 contracts, gross USD 4.6567 + fee USD 0.3198 = USD 4.9765 all-in, max payout USD 245.09, net 49.25x, fill/fair 0.892, calibrated EV 1.0084.
- Total staked USD 9.9530; combined max payout USD 490.18.
- API reconciliation: 0 resting orders; 1 new open RFQs; 0 own open RFQs; 2 preexisting RFQs left untouched.
- Cash before USD 444.2307; cash after USD 434.2777.
- Both fills met fill/fair >= 60% on the accepted quote. No fill/fair exception was used.
- The additional open RFQ a9106bf9-2111-436b-8db6-70cdaa2b44e0 was created by another process for the earlier protected combo KXMVECROSSCATEGORY-S20266GDIXDF7GUCE33G6-VKA5VBCUX. It was left untouched. Neither RFQ created by this wave remains open.
- grid_status.py still counts only event accept_fill, a preexisting issue documented by Slate Planner; both new rows are logged as combo_fill with the exact grid-cell identifiers, floors, and targets.
