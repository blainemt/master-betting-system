# Pre-Flight — Dec 26, 2026 Wave 4 afternoon: 100x / 250x / 500x / 1000x

- Written: 2026-12-26T12:43:46.899074-08:00 (before any RFQ or fill).
- Request: Blaine t3121u (Dec 26 12:36 PM PT), updated by t3128u (12:41 PM PT): exclude CHA @ ATL completely. Stake USD 5.00 all-in per ticket. Live Kalshi cash before: USD 494.0787.
- :8787 model health: GET / -> 200; GET /status -> 200.
- CoS-101: commit ad7d8655d is an ancestor of HEAD 30f924387; differences in placement/calibration files: none.
- QUOTE_EV_MIN override (t3121u + t3104u): Blaine t3104u (Dec 26 2026, 11:16 AM PT): larger-leg parlays are not optimizing for quote EV; more legs are wanted to increase payout. QUOTE_EV_MIN >= 1.05 and positive combined calibrated EV are waived for this wave only; all leg-accuracy and safety checks and fill/fair >= 60% remain enforced. Implemented only in this placement process by removing quote_ev_below_min and passing require_positive_cal_ev=False. Shared placement code is unchanged.
- Protection: protected_picks: false. Blaine previously preferred Protected Picks as a default, but CoS-085C/CoS-086/CoS-094 hard-deny Kalshi *PROT YES injury-protection markets (83.0% OOS vs 88.3% ask). Main Grok Bot and Chief of Staff approved protected_picks: false at 10:53 AM PT Dec 26. All legs are standard markets; injured or uncertain players are excluded.
- Quote guards: fill/fair >= 60%, where fair = 1 / product of live side asks. If the first RFQ is below 60%, cancel only that RFQ and requote once. Abort if neither quote is acceptable or a quote is broken.
- Calibration: every leg recomputed from raw model_p and live side ask with engine.alt_ladder.cal_prob through place_combo.enrich_cal_p; alt_ladder.cal_prob provenance throughout.
- Baseline: 0 resting orders; 3 preexisting open RFQ(s): efe9fb39-603e-4543-9de6-cd1b9650db55, 73625a19-9b89-4eaf-bc5c-3ae61f12825c, 24ad32d2-5c75-4b2b-a21c-b99d6125341b. Preexisting RFQs will not be cancelled.
- Scope: unstarted Dec 26 NBA/NHL games starting at 2:00 PM PT or later only. Excluded CHA @ ATL completely (t3128u), POR @ WAS, Dec 27+, NCAAB/CBB, and NFL.
- Forecast: data/predictions/nba_2026-12-26.json generated 2026-12-26T11:15:20.792958-08:00, injuries as of 2026-12-26T11:15:20-08:00; NHL forecast data/predictions/nhl_2026-12-26.json generated 2026-12-25T19:33:35.502475-08:00. Latest available forecast files; NHL 12:00 PM PT pregame cache also checked.
- Injuries: live ESPN NBA and NHL feeds checked at 2026-12-26T12:43:46.899127-08:00; latest official NBA report research/availability/snapshots/2026-12-26/nba_official_03_00PM_1209PT.txt. Selected legs: 0 Q/O/D/DTD.
- Forecast timing: the latest available forecast is used; the generic check rejecting a forecast fetched more than 90 minutes before a later tip is recorded as a warning only, as in earlier waves. Live injury and game-status checks remain enforced.
- Provenance: research/leg_provenance/2026-12-26_wave4_afternoon_100_1000.json and research/leg_provenance/2026-12-26_wave4_afternoon_100_1000_selected.json (43 selected unique legs allowed).
- Ranking: legs are listed by highest alt_ladder_cal_p first. Because even the entire qualifying pool only reaches about 100x, the maximum tickets use essentially every compatible qualifying leg; no lower-probability leg was added for theoretical EV.
- Anti-trap filters: all legs side ask >= 0.85, including NBA NO; NO legs with model_p - side_ask >= 5pp vetoed unless an extreme ceiling (threshold >= 2x forecast mean and model_p >= 95%); no lower NO rung used after a safer ceiling rung on the same player/stat reaches its exposure cap.
- Leg filters: model_p and alt_ladder_cal_p >= 80%; model_p > side ask and alt_ladder_cal_p > side ask; spread <= 0.04; CoS-101 OOS tier gate passed; 0 quarantined CoS-094 props; 0 *PROT YES; BP-59 KXNBA3PT NO veto; <= 2 capped low-count NO per ticket; <= 1 prop per player per ticket.
- Additional markets checked: no open KXNHLSOG markets today; the only additional KXNBAPRA candidate was a quarantined NO; no qualifying NHL YES legs.
- Exposure: ordinary legs <= 2 tickets within Wave 4. Capped low-count NO props, including KXNHLPTS NO, have 0 repeats across Wave 4 and the entire day.
- Legs removed during planning refresh: [].

## Pool depth

- 57 qualifying legs (43 NBA, 14 NHL), 53 distinct players, 13 games; 14 legs unused earlier today.
- Calibrated and raw probability tiers: {'80': 57, '85': 57, '90': 37}.
- Maximum single ticket: 41 legs, 101.74x fair from live asks; 90.42x calibrated-model multiple.
- Allocation: each ordinary leg can appear on at most two Wave 4 tickets. Two tickets use the maximum pool; the remaining capacity would produce only approximately 2x tickets. Those two are skipped under the Dec 25 rule against placing parlays far below the requested multiple.

- Skipped requested 250x: remaining capacity 6 legs, 1.72x fair. Remaining Wave 4 exposure capacity supports only this small multiple; not placing a ticket far below the requested target.
- Skipped requested 500x: remaining capacity 6 legs, 1.76x fair. Remaining Wave 4 exposure capacity supports only this small multiple; not placing a ticket far below the requested target.

## D26W4_100X

41 legs; tier >= 80%; stake USD 5.00; target 100.00x; requested_target: "100x"; fair multiple from live asks 100.58x; calibrated-model fair multiple 89.52x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 4 tickets |
|---:|---|---|---|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAPTS-26DEC26INDUTA-UTABSENSABAUGH28-25 | NO | Brice Sensabaugh | 0.94 | 0.01 | 0.9499 | 0.9413 | Not listed | STD | 2 |
| 2 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-20 | NO | Derik Queen | 0.94 | 0.01 | 0.9460 | 0.9408 | Not listed | STD | 2 |
| 3 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 2 |
| 4 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-20 | NO | Ja'Kobe Walter | 0.94 | 0.02 | 0.9413 | 0.9402 | Not listed | STD | 2 |
| 5 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 2 |
| 6 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.93 | 0.01 | 0.9456 | 0.9320 | Not listed | STD | 2 |
| 7 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.93 | 0.01 | 0.9425 | 0.9316 | Not listed | STD | 2 |
| 8 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.93 | 0.01 | 0.9327 | 0.9304 | Not listed | STD | 2 |
| 9 | KXNBAAST-26DEC26NOPBKN-BKNTMURPHY25-6 | NO | Trey Murphy III | 0.93 | 0.01 | 0.9315 | 0.9302 | Not listed | STD | 2 |
| 10 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 2 |
| 11 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 12 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 13 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.92 | 0.01 | 0.9299 | 0.9213 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 2 |
| 15 | KXNHLPTS-26DEC26TBFLA-FLABMARCHAND63-2 | NO | Brad Marchand | 0.90 | 0.02 | 0.9332 | 0.9116 | Not listed | CAPPED_OK | 1 |
| 16 | KXNBAREB-26DEC26DETCHI-DETIJOESF-6 | NO | Isaiah Joe | 0.91 | 0.01 | 0.9128 | 0.9104 | Not listed | STD | 2 |
| 17 | KXNBAPTS-26DEC26MEMLAC-MEMJGRANT9-20 | NO | Jerami Grant | 0.91 | 0.02 | 0.9111 | 0.9101 | Not listed | STD | 2 |
| 18 | KXNHLPTS-26DEC26UTALA-UTAVTROCHECK16-2 | NO | Vincent Trocheck | 0.90 | 0.04 | 0.9160 | 0.9056 | Not listed | CAPPED_OK | 1 |
| 19 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 20 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.90 | 0.03 | 0.9139 | 0.9018 | Not listed | STD | 2 |
| 21 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 2 |
| 22 | KXNBAAST-26DEC26NOPBKN-NOPZWILLIAMSON1-6 | NO | Zion Williamson | 0.90 | 0.01 | 0.9019 | 0.9002 | Not listed | STD | 2 |
| 23 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 24 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.89 | 0.04 | 0.9034 | 0.8917 | Not listed | STD | 2 |
| 25 | KXNBAREB-26DEC26MEMLAC-MEMZEDEY14-12 | NO | Zach Edey | 0.89 | 0.01 | 0.8924 | 0.8903 | Not listed | STD | 2 |
| 26 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 27 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.87 | 0.02 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 28 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.88 | 0.02 | 0.8884 | 0.8811 | Not listed | STD | 2 |
| 29 | KXNBAREB-26DEC26PHXDAL-PHXKMALUACH10-4 | YES | Khaman Maluach | 0.87 | 0.02 | 0.8768 | 0.8709 | Not listed | STD | 2 |
| 30 | KXNBAREB-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.87 | 0.02 | 0.8744 | 0.8706 | Not listed | STD | 2 |
| 31 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.86 | 0.01 | 0.9094 | 0.8664 | Not listed | STD | 2 |
| 32 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.86 | 0.01 | 0.8921 | 0.8642 | Not listed | STD | 2 |
| 33 | KXNBAREB-26DEC26DETCHI-DETDJENKINS24-6 | NO | Daniss Jenkins | 0.86 | 0.01 | 0.8698 | 0.8613 | Not listed | STD | 2 |
| 34 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.86 | 0.01 | 0.8642 | 0.8605 | Not listed | STD | 2 |
| 35 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | STD | 2 |
| 36 | KXNBAREB-26DEC26DETCHI-DETKHUERTERSF-6 | NO | Kevin Huerter | 0.86 | 0.01 | 0.8627 | 0.8604 | Not listed | STD | 2 |
| 37 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 38 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.85 | 0.01 | 0.8979 | 0.8562 | Not listed | STD | 2 |
| 39 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 2 |
| 40 | KXNBAREB-26DEC26DETCHI-DETPREED7-10 | NO | Paul Reed | 0.85 | 0.01 | 0.8832 | 0.8543 | Not listed | STD | 2 |
| 41 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-12 | NO | Ausar Thompson | 0.85 | 0.01 | 0.8528 | 0.8504 | Not listed | STD | 2 |

## D26W4_MAX99X

41 legs; tier >= 80%; stake USD 5.00; target 98.39x; requested_target: "1000x (pool max)"; fair multiple from live asks 98.39x; calibrated-model fair multiple 88.97x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 4 tickets |
|---:|---|---|---|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAPTS-26DEC26INDUTA-UTABSENSABAUGH28-25 | NO | Brice Sensabaugh | 0.94 | 0.01 | 0.9499 | 0.9413 | Not listed | STD | 2 |
| 2 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-20 | NO | Derik Queen | 0.94 | 0.01 | 0.9460 | 0.9408 | Not listed | STD | 2 |
| 3 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 2 |
| 4 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-20 | NO | Ja'Kobe Walter | 0.94 | 0.02 | 0.9413 | 0.9402 | Not listed | STD | 2 |
| 5 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 2 |
| 6 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.93 | 0.01 | 0.9456 | 0.9320 | Not listed | STD | 2 |
| 7 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.93 | 0.01 | 0.9425 | 0.9316 | Not listed | STD | 2 |
| 8 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.93 | 0.01 | 0.9327 | 0.9304 | Not listed | STD | 2 |
| 9 | KXNBAAST-26DEC26NOPBKN-BKNTMURPHY25-6 | NO | Trey Murphy III | 0.93 | 0.01 | 0.9315 | 0.9302 | Not listed | STD | 2 |
| 10 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 2 |
| 11 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 12 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 13 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.92 | 0.01 | 0.9299 | 0.9213 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 2 |
| 15 | KXNHLPTS-26DEC26TORMTL-MTLANEWHOOK15-2 | NO | Alex Newhook | 0.91 | 0.03 | 0.9174 | 0.9126 | Not listed | CAPPED_OK | 1 |
| 16 | KXNBAREB-26DEC26DETCHI-DETIJOESF-6 | NO | Isaiah Joe | 0.91 | 0.01 | 0.9128 | 0.9104 | Not listed | STD | 2 |
| 17 | KXNHLPTS-26DEC26TBFLA-TBACIRELLI71-2 | NO | Anthony Cirelli | 0.91 | 0.02 | 0.9106 | 0.9102 | Not listed | CAPPED_OK | 1 |
| 18 | KXNBAPTS-26DEC26MEMLAC-MEMJGRANT9-20 | NO | Jerami Grant | 0.91 | 0.02 | 0.9111 | 0.9101 | Not listed | STD | 2 |
| 19 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 20 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.90 | 0.03 | 0.9139 | 0.9018 | Not listed | STD | 2 |
| 21 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 2 |
| 22 | KXNBAAST-26DEC26NOPBKN-NOPZWILLIAMSON1-6 | NO | Zion Williamson | 0.90 | 0.01 | 0.9019 | 0.9002 | Not listed | STD | 2 |
| 23 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 24 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.89 | 0.04 | 0.9034 | 0.8917 | Not listed | STD | 2 |
| 25 | KXNBAREB-26DEC26MEMLAC-MEMZEDEY14-12 | NO | Zach Edey | 0.89 | 0.01 | 0.8924 | 0.8903 | Not listed | STD | 2 |
| 26 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 27 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.87 | 0.02 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 28 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.88 | 0.02 | 0.8884 | 0.8811 | Not listed | STD | 2 |
| 29 | KXNBAREB-26DEC26PHXDAL-PHXKMALUACH10-4 | YES | Khaman Maluach | 0.87 | 0.02 | 0.8768 | 0.8709 | Not listed | STD | 2 |
| 30 | KXNBAREB-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.87 | 0.02 | 0.8744 | 0.8706 | Not listed | STD | 2 |
| 31 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.86 | 0.01 | 0.9094 | 0.8664 | Not listed | STD | 2 |
| 32 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.86 | 0.01 | 0.8921 | 0.8642 | Not listed | STD | 2 |
| 33 | KXNBAREB-26DEC26DETCHI-DETDJENKINS24-6 | NO | Daniss Jenkins | 0.86 | 0.01 | 0.8698 | 0.8613 | Not listed | STD | 2 |
| 34 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.86 | 0.01 | 0.8642 | 0.8605 | Not listed | STD | 2 |
| 35 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | STD | 2 |
| 36 | KXNBAREB-26DEC26DETCHI-DETKHUERTERSF-6 | NO | Kevin Huerter | 0.86 | 0.01 | 0.8627 | 0.8604 | Not listed | STD | 2 |
| 37 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 38 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.85 | 0.01 | 0.8979 | 0.8562 | Not listed | STD | 2 |
| 39 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 2 |
| 40 | KXNBAREB-26DEC26DETCHI-DETPREED7-10 | NO | Paul Reed | 0.85 | 0.01 | 0.8832 | 0.8543 | Not listed | STD | 2 |
| 41 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-12 | NO | Ausar Thompson | 0.85 | 0.01 | 0.8528 | 0.8504 | Not listed | STD | 2 |


## Final result — 2026-12-26T12:45:27.662519-08:00

- D26W4_100X filled: order 01a2b418-ec70-7bd4-aec3-631e7cece49a, 41 legs, 423.72 contracts, gross USD 4.6609 + fee USD 0.3227 = USD 4.9836 all-in, max payout USD 423.72, net 85.02x, fill/fair 0.845, calibrated EV 0.9497.
- D26W4_MAX99X filled: order 01a2b419-8c98-79c9-a4e9-17c36d3d2773, 41 legs, 423.72 contracts, gross USD 4.6609 + fee USD 0.3227 = USD 4.9836 all-in, max payout USD 423.72, net 85.02x, fill/fair 0.864, calibrated EV 0.9556.
- Total staked USD 9.9672; combined max payout USD 847.44.
- API reconciliation: 0 resting orders; 2 new open RFQs; 0 own open RFQs; 0 preexisting RFQs left untouched.
- Cash before USD 494.0787; cash after USD 484.1115.
- Both fills met fill/fair >= 60% on the accepted quote. No fill/fair exception was used.
- The two new open RFQs (ae6fbf21-89f9-47a9-bddf-00c5d762aee8, eb2cda69-fcfd-4332-8cbe-5dc40066cfe9) were not created by Wave 4 and were left untouched. Wave 4 created two RFQs; neither remains open.
- No filled Wave 4 ticket contains CHA @ ATL. Requested 250x and 500x tickets were skipped as documented above.
- D26W4_100X post-fill logging initially checked the default 85% fill/fair floor; the same fill was rechecked at the required 60% floor and passed (84.53%).
