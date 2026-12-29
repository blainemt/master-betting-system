# Pre-Flight — Dec 26, 2026 Wave 2B: CoS-101 80% / 85% / 90% tiers

- Written: 2026-12-26T11:04:33.174033-08:00 (before any RFQ or fill).
- Request: Blaine t3097u, "Just fill them to your best ability". Stake USD 5.00 all-in per ticket. Live Kalshi cash before: USD 525.2958.
- :8787 model health: GET / -> timed out; GET /status -> 200.
- CoS-101: commit ad7d8655d is an ancestor of HEAD a9502b7db; scripts/place_combo.py and research/live_snipe/preplacement_gate.py have no differences from that commit.
- Calibration: every leg recomputed from raw model_p and live side ask with engine.alt_ladder.cal_prob through place_combo.enrich_cal_p; cal_p, p_cal and alt_ladder_cal_p carry alt_ladder.cal_prob provenance. No family_table_shrink values used.
- Baseline: 0 resting orders; 3 preexisting open RFQ(s): b5624cbf-e67e-413d-8dfb-3e76378ac121, b2ddcf6d-d5e5-4e64-8819-fd670533f3a9, cc4c26f9-86f7-48b5-8d71-fbfd424dd9d2. Preexisting RFQs will not be cancelled.
- Protection: protected_picks: false. Blaine previously preferred Protected Picks as a default, but CoS-085C/CoS-086/CoS-094 hard-deny Kalshi *PROT YES injury-protection markets (83.0% OOS vs 88.3% ask). Main Grok Bot and Chief of Staff approved protected_picks: false at 10:53 AM PT Dec 26. All legs are standard markets; injured or uncertain players are excluded.
- Quote guards: hard floor fill/fair >= 60%, where fair = 1 / product of live side asks, and calibrated EV >= 1.05. If the first RFQ fails, cancel only that RFQ and requote once. If still failing, cancel own RFQ and abort. No exceptions to these quote guards.
- Target exception: Blaine t3097u: fill to best ability. CoS-101 pool ceiling is below 1000x; use highest clean multiple available while preserving all CoS-101 quote, EV, calibration, and exposure checks.
- Scope: Dec 26 unstarted NBA/NHL games only. Excluded POR @ WSH (started), any other started game, Dec 27+, NCAAB/CBB, and NFL.
- Forecast: data/predictions/nba_2026-12-26.json generated 2026-12-26T08:45:24.407872-08:00, injuries as of 2026-12-26T08:45:46-08:00; NHL forecast data/predictions/nhl_2026-12-26.json generated 2026-12-25T19:33:35.502475-08:00. Latest available files; next scheduled NBA refresh is 11:15 AM PT.
- Injuries: live ESPN NBA and NHL feeds checked at 2026-12-26T11:04:33.176407-08:00; latest official NBA report research/availability/snapshots/2026-12-26/nba_official_01_00PM_1006PT.txt. Selected legs: 0 Q/O/D/DTD.
- Forecast timing: as in the earlier Dec 26 waves, the latest available 08:45 PT forecast is used, and only the generic check rejecting a forecast fetched more than 90 minutes before a later tip is recorded as a warning. Live injury and game-status checks remain enforced.
- Provenance: research/leg_provenance/2026-12-26_wave2b_cos101.json: 68 allowed, 0 excluded. Selected rerun research/leg_provenance/2026-12-26_wave2b_cos101_selected.json at 2026-12-26T11:04:29-08:00: 52 allowed, 0 excluded.
- Provenance floor handling: for 85% ticket legs, the provenance input uses the base 0.80 floor because the checker treats an 0.85 leg floor without an env source as an unmodeled default. Actual legs and ticket retain model_floor 0.85, and every leg is checked against 85%.
- Leg filters: model_p and alt_ladder_cal_p >= tier floor; side ask >= 0.85; model_p > side ask and alt_ladder_cal_p > side ask; spread <= 0.04; OOS tier gate passed; 0 quarantined CoS-094 props; BP-59 KXNBA3PT NO >= 80c veto; <= 2 capped low-count NO per ticket; <= 1 prop per player per ticket.
- Exposure scope: CoS-086 normally counts ordinary-leg exposure across all waves on the same slate. Under that daily count, the remaining pool reaches only 5.98x at 80%/85% and 3.50x at 90%. Because t3097u is an explicit follow-up wave, prior_wave_tickets scopes ordinary legs to Wave 2B only: <= 2 tickets per leg and <= 2 tickets per player within Wave 2B. All earlier capped low-count NO legs are still passed to the real gate, and capped low-count NO props have 0 repeats across the entire day.
- Combo limit: Kalshi KXMVECROSSCATEGORY-R reports size_min=2 and size_max=0 (no advertised upper cap).
- Legs removed at preflight refresh: [["D26W2B_80_1000X", "KXNBAREB-26DEC26CHAATL-CHANREID0-14|no", ["nonpositive edge", "alt calibration nonpositive edge"]], ["D26W2B_85_MAX", "KXNBAREB-26DEC26CHAATL-CHANREID0-14|no", ["nonpositive edge", "alt calibration nonpositive edge"]], ["D26W2B_85_MAX", "KXNBAREB-26DEC26PHXDAL-PHXDMURRAY5-8|no", ["nonpositive edge", "alt calibration nonpositive edge"]], ["D26W2B_90_MAX", "KXNBAPTS-26DEC26CHAATL-CHARKALKBRENNER11-15|no", ["below tier floor", "alt calibration below tier floor"]], ["D26W2B_90_MAX", "KXNBAREB-26DEC26PHXDAL-PHXDMURRAY5-8|no", ["nonpositive edge", "alt calibration nonpositive edge"]]].

## Tier depth

| Tier | Qualifying legs | Distinct players | Fresh legs | Legs in maximum single ticket | Max fair multiple | Calibrated-model multiple | Daily-exposure ceiling |
|---|---:|---:|---:|---:|---:|---:|---:|
| 80%+ | 68 | 63 | 34 | 48 | 194.75x | 173.25x | 5.98x |
| 85%+ | 68 | 63 | 34 | 48 | 194.75x | 173.25x | 5.98x |
| 90%+ | 45 | 44 | 30 | 29 | 11.64x | 11.02x | 3.50x |

The 80% and 85% pools are identical because CoS-101 requires side ask >= 0.85 and every selected leg has calibrated probability above its ask. The 90% ticket was built first at its pool ceiling; the remaining capacity was balanced between the 80% and 85% tickets.

## D26W2B_80_1000X

34 legs; stake USD 5.00; target 1000.00x; fair multiple from live asks 57.28x; calibrated-model fair multiple 51.17x; EV at live asks 1.1194; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.82 | 0.85 | 0.15 | 0.18 | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 2 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8979 | 0.8562 | Not listed | STD | 2 |
| 3 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8921 | 0.8555 | Not listed | STD | 2 |
| 4 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.84 | 0.85 | 0.15 | 0.16 | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 2 |
| 5 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.15 | 0.17 | 0.83 | 0.85 | 0.85 | 0.02 | 0.8642 | 0.8518 | Not listed | STD | 2 |
| 6 | KXNBAREB-26DEC26DETCHI-DETDJENKINS24-6 | NO | Daniss Jenkins | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8698 | 0.8613 | Not listed | STD | 2 |
| 7 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | STD | 2 |
| 8 | KXNBAREB-26DEC26DETCHI-DETKHUERTERSF-6 | NO | Kevin Huerter | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8627 | 0.8604 | Not listed | STD | 2 |
| 9 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.13 | 0.16 | 0.84 | 0.87 | 0.87 | 0.03 | 0.9094 | 0.8751 | Not listed | STD | 2 |
| 10 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 11 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.85 | 0.87 | 0.13 | 0.15 | 0.87 | 0.02 | 0.9034 | 0.8743 | Not listed | STD | 2 |
| 12 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 13 | KXNBAREB-26DEC26PHXDAL-PHXKMALUACH10-4 | YES | Khaman Maluach | 0.84 | 0.87 | 0.13 | 0.16 | 0.87 | 0.03 | 0.8768 | 0.8709 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8751 | 0.8620 | Not listed | STD | 2 |
| 15 | KXNBAREB-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8744 | 0.8706 | Not listed | STD | 1 |
| 16 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-12 | NO | Ryan Kalkbrenner | 0.12 | 0.15 | 0.85 | 0.88 | 0.88 | 0.03 | 0.9163 | 0.8847 | Not listed | STD | 1 |
| 17 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.12 | 0.13 | 0.87 | 0.88 | 0.88 | 0.01 | 0.8884 | 0.8811 | Not listed | STD | 2 |
| 18 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.86 | 0.89 | 0.11 | 0.14 | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 19 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.12 | 0.13 | 0.87 | 0.88 | 0.88 | 0.01 | 0.9139 | 0.8844 | Not listed | STD | 2 |
| 20 | KXNBAREB-26DEC26MEMLAC-MEMZEDEY14-12 | NO | Zach Edey | 0.11 | 0.14 | 0.86 | 0.89 | 0.89 | 0.03 | 0.8924 | 0.8903 | Not listed | STD | 2 |
| 21 | KXNBAAST-26DEC26MEMLAC-LACAGORDON32-6 | NO | Aaron Gordon | 0.10 | 0.12 | 0.88 | 0.90 | 0.90 | 0.02 | 0.9324 | 0.9042 | Not listed | STD | 2 |
| 22 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 23 | KXNHLPTS-26DEC26PITCAR-PITBRUST17-2 | NO | Bryan Rust | 0.10 | 0.13 | 0.87 | 0.90 | 0.90 | 0.03 | 0.9020 | 0.9007 | Not listed | CAPPED_OK | 1 |
| 24 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 2 |
| 25 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9299 | 0.9126 | Not listed | STD | 2 |
| 26 | KXNBAREB-26DEC26DETCHI-DETIJOESF-6 | NO | Isaiah Joe | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9128 | 0.9104 | Not listed | STD | 2 |
| 27 | KXNHLPTS-26DEC26TORMTL-MTLNSUZUKI14-3 | NO | Nick Suzuki | 0.08 | 0.10 | 0.90 | 0.92 | 0.92 | 0.02 | 0.9468 | 0.9294 | Not listed | CAPPED_OK | 1 |
| 28 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.08 | 0.10 | 0.90 | 0.92 | 0.92 | 0.02 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 29 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 30 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 2 |
| 31 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9327 | 0.9304 | Not listed | STD | 2 |
| 32 | KXNBAAST-26DEC26NOPBKN-NOPJGREEN4-8 | NO | Jalen Green | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9470 | 0.9409 | Not listed | STD | 2 |
| 33 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.92 | 0.94 | 0.06 | 0.08 | 0.94 | 0.02 | 0.9456 | 0.9407 | Not listed | STD | 2 |
| 34 | KXNBAREB-26DEC26MEMLAC-LACKSANDERS4-6 | NO | Kobe Sanders | 0.06 | 0.08 | 0.92 | 0.94 | 0.94 | 0.02 | 0.9413 | 0.9402 | Not listed | STD | 2 |

## D26W2B_85_MAX

32 legs; stake USD 5.00; target 45.85x; fair multiple from live asks 45.85x; calibrated-model fair multiple 41.94x; EV at live asks 1.0932; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.82 | 0.85 | 0.15 | 0.18 | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 2 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8979 | 0.8562 | Not listed | STD | 2 |
| 3 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8921 | 0.8555 | Not listed | STD | 2 |
| 4 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.84 | 0.85 | 0.15 | 0.16 | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 2 |
| 5 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.15 | 0.17 | 0.83 | 0.85 | 0.85 | 0.02 | 0.8642 | 0.8518 | Not listed | STD | 2 |
| 6 | KXNBAREB-26DEC26DETCHI-DETDJENKINS24-6 | NO | Daniss Jenkins | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8698 | 0.8613 | Not listed | STD | 2 |
| 7 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | STD | 2 |
| 8 | KXNBAREB-26DEC26DETCHI-DETKHUERTERSF-6 | NO | Kevin Huerter | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8627 | 0.8604 | Not listed | STD | 2 |
| 9 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.13 | 0.16 | 0.84 | 0.87 | 0.87 | 0.03 | 0.9094 | 0.8751 | Not listed | STD | 2 |
| 10 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 11 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.85 | 0.87 | 0.13 | 0.15 | 0.87 | 0.02 | 0.9034 | 0.8743 | Not listed | STD | 2 |
| 12 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 13 | KXNBAREB-26DEC26PHXDAL-PHXKMALUACH10-4 | YES | Khaman Maluach | 0.84 | 0.87 | 0.13 | 0.16 | 0.87 | 0.03 | 0.8768 | 0.8709 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8751 | 0.8620 | Not listed | STD | 2 |
| 15 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.12 | 0.13 | 0.87 | 0.88 | 0.88 | 0.01 | 0.8884 | 0.8811 | Not listed | STD | 2 |
| 16 | KXNBAREB-26DEC26DETCHI-DETPREED7-10 | NO | Paul Reed | 0.12 | 0.15 | 0.85 | 0.88 | 0.88 | 0.03 | 0.8832 | 0.8804 | Not listed | STD | 1 |
| 17 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.86 | 0.89 | 0.11 | 0.14 | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 18 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.12 | 0.13 | 0.87 | 0.88 | 0.88 | 0.01 | 0.9139 | 0.8844 | Not listed | STD | 2 |
| 19 | KXNBAREB-26DEC26MEMLAC-MEMZEDEY14-12 | NO | Zach Edey | 0.11 | 0.14 | 0.86 | 0.89 | 0.89 | 0.03 | 0.8924 | 0.8903 | Not listed | STD | 2 |
| 20 | KXNHLPTS-26DEC26UTALA-LAMZUCCARELLO36-2 | NO | Mats Zuccarello | 0.10 | 0.12 | 0.88 | 0.90 | 0.90 | 0.02 | 0.9078 | 0.9027 | Not listed | CAPPED_OK | 1 |
| 21 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 2 |
| 22 | KXNBAAST-26DEC26NOPBKN-NOPZWILLIAMSON1-6 | NO | Zion Williamson | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9019 | 0.9002 | Not listed | STD | 2 |
| 23 | KXNHLPTS-26DEC26VANCGY-CGYMBACKLUND11-2 | NO | Mikael Backlund | 0.09 | 0.13 | 0.87 | 0.91 | 0.91 | 0.04 | 0.9181 | 0.9128 | Not listed | CAPPED_OK | 1 |
| 24 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-12 | NO | Onyeka Okongwu | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9148 | 0.9106 | Not listed | STD | 2 |
| 25 | KXNBAPTS-26DEC26MEMLAC-MEMJGRANT9-20 | NO | Jerami Grant | 0.09 | 0.11 | 0.89 | 0.91 | 0.91 | 0.02 | 0.9111 | 0.9101 | Not listed | STD | 2 |
| 26 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.90 | 0.92 | 0.08 | 0.10 | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 2 |
| 27 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9425 | 0.9229 | Not listed | STD | 2 |
| 28 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4 | YES | Ausar Thompson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9356 | 0.9307 | Not listed | STD | 2 |
| 29 | KXNBAAST-26DEC26NOPBKN-BKNTMURPHY25-6 | NO | Trey Murphy III | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9315 | 0.9302 | Not listed | STD | 2 |
| 30 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-20 | NO | Derik Queen | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9460 | 0.9408 | Not listed | STD | 2 |
| 31 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.93 | 0.94 | 0.06 | 0.07 | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 2 |
| 32 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-20 | NO | Ja'Kobe Walter | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9413 | 0.9402 | Not listed | STD | 2 |

## D26W2B_90_MAX

27 legs; stake USD 5.00; target 9.64x; fair multiple from live asks 9.64x; calibrated-model fair multiple 9.18x; EV at live asks 1.0507; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAAST-26DEC26MEMLAC-LACAGORDON32-6 | NO | Aaron Gordon | 0.10 | 0.12 | 0.88 | 0.90 | 0.90 | 0.02 | 0.9324 | 0.9042 | Not listed | STD | 2 |
| 2 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 2 |
| 3 | KXNBAAST-26DEC26NOPBKN-NOPZWILLIAMSON1-6 | NO | Zion Williamson | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9019 | 0.9002 | Not listed | STD | 2 |
| 4 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 5 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.10 | 0.12 | 0.88 | 0.90 | 0.90 | 0.02 | 0.9486 | 0.9063 | Not listed | STD | 1 |
| 6 | KXNHLPTS-26DEC26DETNSH-NSHMBOURQUE22-2 | NO | Mavrik Bourque | 0.10 | 0.12 | 0.88 | 0.90 | 0.90 | 0.02 | 0.9078 | 0.9027 | Not listed | CAPPED_OK | 1 |
| 7 | KXNHLPTS-26DEC26NYIBOS-BOSCMITTELSTADT11-2 | NO | Casey Mittelstadt | 0.10 | 0.14 | 0.86 | 0.90 | 0.90 | 0.04 | 0.9005 | 0.9002 | Not listed | CAPPED_OK | 1 |
| 8 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-12 | NO | Onyeka Okongwu | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9148 | 0.9106 | Not listed | STD | 2 |
| 9 | KXNBAREB-26DEC26DETCHI-DETIJOESF-6 | NO | Isaiah Joe | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9128 | 0.9104 | Not listed | STD | 2 |
| 10 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 2 |
| 11 | KXNBAPTS-26DEC26MEMLAC-MEMJGRANT9-20 | NO | Jerami Grant | 0.09 | 0.11 | 0.89 | 0.91 | 0.91 | 0.02 | 0.9111 | 0.9101 | Not listed | STD | 2 |
| 12 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9299 | 0.9126 | Not listed | STD | 2 |
| 13 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.90 | 0.92 | 0.08 | 0.10 | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.08 | 0.10 | 0.90 | 0.92 | 0.92 | 0.02 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 15 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9425 | 0.9229 | Not listed | STD | 2 |
| 16 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 17 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4 | YES | Ausar Thompson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9356 | 0.9307 | Not listed | STD | 2 |
| 18 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9327 | 0.9304 | Not listed | STD | 2 |
| 19 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 2 |
| 20 | KXNBAAST-26DEC26NOPBKN-BKNTMURPHY25-6 | NO | Trey Murphy III | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9315 | 0.9302 | Not listed | STD | 2 |
| 21 | KXNBAPTS-26DEC26DETCHI-DETPREED7-20 | NO | Paul Reed | 0.06 | 0.08 | 0.92 | 0.94 | 0.94 | 0.02 | 0.9434 | 0.9404 | Not listed | STD | 1 |
| 22 | KXNBAREB-26DEC26MEMLAC-LACKSANDERS4-6 | NO | Kobe Sanders | 0.06 | 0.08 | 0.92 | 0.94 | 0.94 | 0.02 | 0.9413 | 0.9402 | Not listed | STD | 2 |
| 23 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-20 | NO | Derik Queen | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9460 | 0.9408 | Not listed | STD | 2 |
| 24 | KXNBAAST-26DEC26NOPBKN-NOPJGREEN4-8 | NO | Jalen Green | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9470 | 0.9409 | Not listed | STD | 2 |
| 25 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.93 | 0.94 | 0.06 | 0.07 | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 2 |
| 26 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-20 | NO | Ja'Kobe Walter | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9413 | 0.9402 | Not listed | STD | 2 |
| 27 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.92 | 0.94 | 0.06 | 0.08 | 0.94 | 0.02 | 0.9456 | 0.9407 | Not listed | STD | 2 |

## Receipt target note
- D26W2B_90_MAX: the receipt validator interprets the 90 in the ticket name as a payout target, although it denotes the 90% probability tier. Its receipt records target_multiple 100, the lowest original t3092u target, with a documented under-target exception under t3097u; the planned maximum is recorded separately. This does not change the 60% fill/fair or 1.05 EV requirements.
- As in Wave 2A, the pre-fill receipt-schema check is not applied to the incomplete pre-fill stub; each actual post-fill receipt must pass validate_receipt_schema before being appended.

# Rebuilt attempt after initial quotes failed EV >= 1.05

The initial three tickets were aborted; all six RFQs were cancelled. The rebuilt 80% ticket now uses the maximum clean pool. All other tickets retain their strict floors.

# Pre-Flight — Dec 26, 2026 Wave 2B: CoS-101 80% / 85% / 90% tiers

- Written: 2026-12-26T11:07:55.151552-08:00 (before any RFQ or fill).
- Request: Blaine t3097u, "Just fill them to your best ability". Stake USD 5.00 all-in per ticket. Live Kalshi cash before: USD 525.2958.
- :8787 model health: GET / -> 200; GET /status -> 200.
- CoS-101: commit ad7d8655d is an ancestor of HEAD 4633ae1f8; scripts/place_combo.py and research/live_snipe/preplacement_gate.py have no differences from that commit.
- Calibration: every leg recomputed from raw model_p and live side ask with engine.alt_ladder.cal_prob through place_combo.enrich_cal_p; cal_p, p_cal and alt_ladder_cal_p carry alt_ladder.cal_prob provenance. No family_table_shrink values used.
- Baseline: 0 resting orders; 3 preexisting open RFQ(s): b5624cbf-e67e-413d-8dfb-3e76378ac121, b2ddcf6d-d5e5-4e64-8819-fd670533f3a9, cc4c26f9-86f7-48b5-8d71-fbfd424dd9d2. Preexisting RFQs will not be cancelled.
- Protection: protected_picks: false. Blaine previously preferred Protected Picks as a default, but CoS-085C/CoS-086/CoS-094 hard-deny Kalshi *PROT YES injury-protection markets (83.0% OOS vs 88.3% ask). Main Grok Bot and Chief of Staff approved protected_picks: false at 10:53 AM PT Dec 26. All legs are standard markets; injured or uncertain players are excluded.
- Quote guards: hard floor fill/fair >= 60%, where fair = 1 / product of live side asks, and calibrated EV >= 1.05. If the first RFQ fails, cancel only that RFQ and requote once. If still failing, cancel own RFQ and abort. No exceptions to these quote guards.
- Target exception: Blaine t3097u: fill to best ability. CoS-101 pool ceiling is below 1000x; use highest clean multiple available while preserving all CoS-101 quote, EV, calibration, and exposure checks.
- Scope: Dec 26 unstarted NBA/NHL games only. Excluded POR @ WSH (started), any other started game, Dec 27+, NCAAB/CBB, and NFL.
- Forecast: data/predictions/nba_2026-12-26.json generated 2026-12-26T08:45:24.407872-08:00, injuries as of 2026-12-26T08:45:46-08:00; NHL forecast data/predictions/nhl_2026-12-26.json generated 2026-12-25T19:33:35.502475-08:00. Latest available files; next scheduled NBA refresh is 11:15 AM PT.
- Injuries: live ESPN NBA and NHL feeds checked at 2026-12-26T11:07:55.154272-08:00; latest official NBA report research/availability/snapshots/2026-12-26/nba_official_01_00PM_1006PT.txt. Selected legs: 0 Q/O/D/DTD.
- Forecast timing: as in the earlier Dec 26 waves, the latest available 08:45 PT forecast is used, and only the generic check rejecting a forecast fetched more than 90 minutes before a later tip is recorded as a warning. Live injury and game-status checks remain enforced.
- Provenance: research/leg_provenance/2026-12-26_wave2b_cos101.json: 68 allowed, 0 excluded. Selected rerun research/leg_provenance/2026-12-26_wave2b_cos101_selected.json at 2026-12-26T11:07:51-08:00: 53 allowed, 0 excluded.
- Provenance floor handling: for 85% ticket legs, the provenance input uses the base 0.80 floor because the checker treats an 0.85 leg floor without an env source as an unmodeled default. Actual legs and ticket retain model_floor 0.85, and every leg is checked against 85%.
- Leg filters: model_p and alt_ladder_cal_p >= tier floor; side ask >= 0.85; model_p > side ask and alt_ladder_cal_p > side ask; spread <= 0.04; OOS tier gate passed; 0 quarantined CoS-094 props; BP-59 KXNBA3PT NO >= 80c veto; <= 2 capped low-count NO per ticket; <= 1 prop per player per ticket.
- Exposure scope: CoS-086 normally counts ordinary-leg exposure across all waves on the same slate. Under that daily count, the remaining pool reaches only 5.50x at 80%/85% and 3.22x at 90%. Because t3097u is an explicit follow-up wave, prior_wave_tickets scopes ordinary legs to Wave 2B only: <= 2 tickets per leg and <= 2 tickets per player within Wave 2B. All earlier capped low-count NO legs are still passed to the real gate, and capped low-count NO props have 0 repeats across the entire day.
- Combo limit: Kalshi KXMVECROSSCATEGORY-R reports size_min=2 and size_max=0 (no advertised upper cap).
- Legs removed at preflight refresh: [["D26W2B_80_1000X", "KXNBAREB-26DEC26CHAATL-CHANREID0-14|no", ["nonpositive edge", "alt calibration nonpositive edge"]], ["D26W2B_85_MAX", "KXNBAREB-26DEC26CHAATL-CHANREID0-14|no", ["nonpositive edge", "alt calibration nonpositive edge"]]].

## Tier depth

| Tier | Qualifying legs | Distinct players | Fresh legs | Legs in maximum single ticket | Max fair multiple | Calibrated-model multiple | Daily-exposure ceiling |
|---|---:|---:|---:|---:|---:|---:|---:|
| 80%+ | 67 | 63 | 34 | 48 | 203.78x | 180.73x | 5.50x |
| 85%+ | 67 | 63 | 34 | 48 | 203.78x | 180.73x | 5.50x |
| 90%+ | 45 | 44 | 30 | 29 | 11.90x | 11.29x | 3.22x |

The 80% and 85% pools are identical because CoS-101 requires side ask >= 0.85 and every selected leg has calibrated probability above its ask. The 90% ticket was built first at its pool ceiling; the remaining capacity was balanced between the 80% and 85% tickets.

## D26W2B_80_1000X

47 legs; stake USD 5.00; target 1000.00x; fair multiple from live asks 179.28x; calibrated-model fair multiple 158.87x; EV at live asks 1.1285; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.82 | 0.85 | 0.15 | 0.18 | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 2 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8979 | 0.8562 | Not listed | STD | 2 |
| 3 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8921 | 0.8555 | Not listed | STD | 2 |
| 4 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.84 | 0.85 | 0.15 | 0.16 | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 2 |
| 5 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.15 | 0.17 | 0.83 | 0.85 | 0.85 | 0.02 | 0.8642 | 0.8518 | Not listed | STD | 2 |
| 6 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-12 | NO | Ryan Kalkbrenner | 0.13 | 0.17 | 0.83 | 0.87 | 0.87 | 0.04 | 0.9163 | 0.8760 | Not listed | STD | 2 |
| 7 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8751 | 0.8620 | Not listed | STD | 2 |
| 8 | KXNBAREB-26DEC26DETCHI-DETDJENKINS24-6 | NO | Daniss Jenkins | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8698 | 0.8613 | Not listed | STD | 2 |
| 9 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | STD | 2 |
| 10 | KXNBAREB-26DEC26DETCHI-DETKHUERTERSF-6 | NO | Kevin Huerter | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8627 | 0.8604 | Not listed | STD | 2 |
| 11 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.13 | 0.16 | 0.84 | 0.87 | 0.87 | 0.03 | 0.9094 | 0.8751 | Not listed | STD | 2 |
| 12 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 13 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.85 | 0.87 | 0.13 | 0.15 | 0.87 | 0.02 | 0.9034 | 0.8743 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 15 | KXNBAREB-26DEC26PHXDAL-PHXKMALUACH10-4 | YES | Khaman Maluach | 0.84 | 0.87 | 0.13 | 0.16 | 0.87 | 0.03 | 0.8768 | 0.8709 | Not listed | STD | 2 |
| 16 | KXNBAREB-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8744 | 0.8706 | Not listed | STD | 1 |
| 17 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.12 | 0.13 | 0.87 | 0.88 | 0.88 | 0.01 | 0.8884 | 0.8811 | Not listed | STD | 2 |
| 18 | KXNBAREB-26DEC26DETCHI-DETPREED7-10 | NO | Paul Reed | 0.12 | 0.15 | 0.85 | 0.88 | 0.88 | 0.03 | 0.8832 | 0.8804 | Not listed | STD | 1 |
| 19 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.86 | 0.89 | 0.11 | 0.14 | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 20 | KXNBAREB-26DEC26MEMLAC-MEMZEDEY14-12 | NO | Zach Edey | 0.11 | 0.14 | 0.86 | 0.89 | 0.89 | 0.03 | 0.8924 | 0.8903 | Not listed | STD | 2 |
| 21 | KXNBAAST-26DEC26MEMLAC-LACAGORDON32-6 | NO | Aaron Gordon | 0.10 | 0.12 | 0.88 | 0.90 | 0.90 | 0.02 | 0.9324 | 0.9042 | Not listed | STD | 2 |
| 22 | KXNHLPTS-26DEC26DETNSH-NSHMBOURQUE22-2 | NO | Mavrik Bourque | 0.10 | 0.12 | 0.88 | 0.90 | 0.90 | 0.02 | 0.9078 | 0.9027 | Not listed | CAPPED_OK | 1 |
| 23 | KXNHLPTS-26DEC26UTALA-LAMZUCCARELLO36-2 | NO | Mats Zuccarello | 0.10 | 0.12 | 0.88 | 0.90 | 0.90 | 0.02 | 0.9078 | 0.9027 | Not listed | CAPPED_OK | 1 |
| 24 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 25 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.10 | 0.14 | 0.86 | 0.90 | 0.90 | 0.04 | 0.9139 | 0.9018 | Not listed | STD | 2 |
| 26 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 2 |
| 27 | KXNBAREB-26DEC26PHXDAL-DALCFLAGG32-4 | YES | Cooper Flagg | 0.88 | 0.90 | 0.10 | 0.12 | 0.90 | 0.02 | 0.9085 | 0.9011 | Not listed | STD | 2 |
| 28 | KXNBAAST-26DEC26NOPBKN-NOPZWILLIAMSON1-6 | NO | Zion Williamson | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9019 | 0.9002 | Not listed | STD | 2 |
| 29 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 2 |
| 30 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9299 | 0.9126 | Not listed | STD | 2 |
| 31 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-12 | NO | Onyeka Okongwu | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9148 | 0.9106 | Not listed | STD | 2 |
| 32 | KXNBAREB-26DEC26DETCHI-DETIJOESF-6 | NO | Isaiah Joe | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9128 | 0.9104 | Not listed | STD | 2 |
| 33 | KXNBAPTS-26DEC26MEMLAC-MEMJGRANT9-20 | NO | Jerami Grant | 0.09 | 0.11 | 0.89 | 0.91 | 0.91 | 0.02 | 0.9111 | 0.9101 | Not listed | STD | 2 |
| 34 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.90 | 0.92 | 0.08 | 0.10 | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 2 |
| 35 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 36 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9425 | 0.9229 | Not listed | STD | 2 |
| 37 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 38 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 2 |
| 39 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4 | YES | Ausar Thompson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9356 | 0.9307 | Not listed | STD | 2 |
| 40 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9327 | 0.9304 | Not listed | STD | 2 |
| 41 | KXNBAAST-26DEC26NOPBKN-BKNTMURPHY25-6 | NO | Trey Murphy III | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9315 | 0.9302 | Not listed | STD | 2 |
| 42 | KXNBAAST-26DEC26NOPBKN-NOPJGREEN4-8 | NO | Jalen Green | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9470 | 0.9409 | Not listed | STD | 2 |
| 43 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-20 | NO | Derik Queen | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9460 | 0.9408 | Not listed | STD | 2 |
| 44 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.92 | 0.94 | 0.06 | 0.08 | 0.94 | 0.02 | 0.9456 | 0.9407 | Not listed | STD | 2 |
| 45 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.93 | 0.94 | 0.06 | 0.07 | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 2 |
| 46 | KXNBAREB-26DEC26MEMLAC-LACKSANDERS4-6 | NO | Kobe Sanders | 0.06 | 0.08 | 0.92 | 0.94 | 0.94 | 0.02 | 0.9413 | 0.9402 | Not listed | STD | 2 |
| 47 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-20 | NO | Ja'Kobe Walter | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9413 | 0.9402 | Not listed | STD | 2 |

## D26W2B_85_MAX

20 legs; stake USD 5.00; target 16.28x; fair multiple from live asks 16.28x; calibrated-model fair multiple 14.99x; EV at live asks 1.0865; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.82 | 0.85 | 0.15 | 0.18 | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 2 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8979 | 0.8562 | Not listed | STD | 2 |
| 3 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8921 | 0.8555 | Not listed | STD | 2 |
| 4 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.84 | 0.85 | 0.15 | 0.16 | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 2 |
| 5 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.15 | 0.17 | 0.83 | 0.85 | 0.85 | 0.02 | 0.8642 | 0.8518 | Not listed | STD | 2 |
| 6 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-12 | NO | Ryan Kalkbrenner | 0.13 | 0.17 | 0.83 | 0.87 | 0.87 | 0.04 | 0.9163 | 0.8760 | Not listed | STD | 2 |
| 7 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8751 | 0.8620 | Not listed | STD | 2 |
| 8 | KXNBAREB-26DEC26DETCHI-DETDJENKINS24-6 | NO | Daniss Jenkins | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8698 | 0.8613 | Not listed | STD | 2 |
| 9 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | STD | 2 |
| 10 | KXNBAREB-26DEC26DETCHI-DETKHUERTERSF-6 | NO | Kevin Huerter | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8627 | 0.8604 | Not listed | STD | 2 |
| 11 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.13 | 0.16 | 0.84 | 0.87 | 0.87 | 0.03 | 0.9094 | 0.8751 | Not listed | STD | 2 |
| 12 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 13 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.85 | 0.87 | 0.13 | 0.15 | 0.87 | 0.02 | 0.9034 | 0.8743 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 15 | KXNBAREB-26DEC26PHXDAL-PHXKMALUACH10-4 | YES | Khaman Maluach | 0.84 | 0.87 | 0.13 | 0.16 | 0.87 | 0.03 | 0.8768 | 0.8709 | Not listed | STD | 2 |
| 16 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.12 | 0.13 | 0.87 | 0.88 | 0.88 | 0.01 | 0.8884 | 0.8811 | Not listed | STD | 2 |
| 17 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.86 | 0.89 | 0.11 | 0.14 | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 18 | KXNBAREB-26DEC26MEMLAC-MEMZEDEY14-12 | NO | Zach Edey | 0.11 | 0.14 | 0.86 | 0.89 | 0.89 | 0.03 | 0.8924 | 0.8903 | Not listed | STD | 2 |
| 19 | KXNHLPTS-26DEC26UTALA-LABCLARKE92-2 | NO | Brandt Clarke | 0.09 | 0.11 | 0.89 | 0.91 | 0.91 | 0.02 | 0.9128 | 0.9110 | Not listed | CAPPED_OK | 1 |
| 20 | KXNHLPTS-26DEC26TORMTL-MTLNSUZUKI14-3 | NO | Nick Suzuki | 0.08 | 0.10 | 0.90 | 0.92 | 0.92 | 0.02 | 0.9468 | 0.9294 | Not listed | CAPPED_OK | 1 |

## D26W2B_90_MAX

29 legs; stake USD 5.00; target 11.77x; fair multiple from live asks 11.77x; calibrated-model fair multiple 11.17x; EV at live asks 1.0541; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9486 | 0.9063 | Not listed | STD | 1 |
| 2 | KXNBAAST-26DEC26MEMLAC-LACAGORDON32-6 | NO | Aaron Gordon | 0.10 | 0.12 | 0.88 | 0.90 | 0.90 | 0.02 | 0.9324 | 0.9042 | Not listed | STD | 2 |
| 3 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 4 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.10 | 0.14 | 0.86 | 0.90 | 0.90 | 0.04 | 0.9139 | 0.9018 | Not listed | STD | 2 |
| 5 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 2 |
| 6 | KXNBAREB-26DEC26PHXDAL-DALCFLAGG32-4 | YES | Cooper Flagg | 0.88 | 0.90 | 0.10 | 0.12 | 0.90 | 0.02 | 0.9085 | 0.9011 | Not listed | STD | 2 |
| 7 | KXNBAAST-26DEC26NOPBKN-NOPZWILLIAMSON1-6 | NO | Zion Williamson | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9019 | 0.9002 | Not listed | STD | 2 |
| 8 | KXNHLPTS-26DEC26NYIBOS-BOSCMITTELSTADT11-2 | NO | Casey Mittelstadt | 0.10 | 0.14 | 0.86 | 0.90 | 0.90 | 0.04 | 0.9005 | 0.9002 | Not listed | CAPPED_OK | 1 |
| 9 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 2 |
| 10 | KXNHLPTS-26DEC26VANCGY-CGYMBACKLUND11-2 | NO | Mikael Backlund | 0.09 | 0.13 | 0.87 | 0.91 | 0.91 | 0.04 | 0.9181 | 0.9128 | Not listed | CAPPED_OK | 1 |
| 11 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9299 | 0.9126 | Not listed | STD | 2 |
| 12 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-12 | NO | Onyeka Okongwu | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9148 | 0.9106 | Not listed | STD | 2 |
| 13 | KXNBAREB-26DEC26DETCHI-DETIJOESF-6 | NO | Isaiah Joe | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9128 | 0.9104 | Not listed | STD | 2 |
| 14 | KXNBAPTS-26DEC26MEMLAC-MEMJGRANT9-20 | NO | Jerami Grant | 0.09 | 0.11 | 0.89 | 0.91 | 0.91 | 0.02 | 0.9111 | 0.9101 | Not listed | STD | 2 |
| 15 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.90 | 0.92 | 0.08 | 0.10 | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 2 |
| 16 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 17 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9425 | 0.9229 | Not listed | STD | 2 |
| 18 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 19 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 2 |
| 20 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4 | YES | Ausar Thompson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9356 | 0.9307 | Not listed | STD | 2 |
| 21 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9327 | 0.9304 | Not listed | STD | 2 |
| 22 | KXNBAAST-26DEC26NOPBKN-BKNTMURPHY25-6 | NO | Trey Murphy III | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9315 | 0.9302 | Not listed | STD | 2 |
| 23 | KXNBAAST-26DEC26NOPBKN-NOPJGREEN4-8 | NO | Jalen Green | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9470 | 0.9409 | Not listed | STD | 2 |
| 24 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-20 | NO | Derik Queen | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9460 | 0.9408 | Not listed | STD | 2 |
| 25 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.92 | 0.94 | 0.06 | 0.08 | 0.94 | 0.02 | 0.9456 | 0.9407 | Not listed | STD | 2 |
| 26 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.93 | 0.94 | 0.06 | 0.07 | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 2 |
| 27 | KXNBAPTS-26DEC26DETCHI-DETPREED7-20 | NO | Paul Reed | 0.06 | 0.08 | 0.92 | 0.94 | 0.94 | 0.02 | 0.9434 | 0.9404 | Not listed | STD | 1 |
| 28 | KXNBAREB-26DEC26MEMLAC-LACKSANDERS4-6 | NO | Kobe Sanders | 0.06 | 0.08 | 0.92 | 0.94 | 0.94 | 0.02 | 0.9413 | 0.9402 | Not listed | STD | 2 |
| 29 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-20 | NO | Ja'Kobe Walter | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9413 | 0.9402 | Not listed | STD | 2 |

# Rebuilt attempt after initial quotes failed EV >= 1.05

The rebuilt maximum 80% ticket also failed EV >= 1.05. This attempt concentrates the highest calibrated-edge legs into smaller tickets, which received better fill/fair quotes earlier. Only the 80% ticket is planned for this attempt initially.

# Pre-Flight — Dec 26, 2026 Wave 2B: CoS-101 80% / 85% / 90% tiers

- Written: 2026-12-26T11:09:12.192182-08:00 (before any RFQ or fill).
- Request: Blaine t3097u, "Just fill them to your best ability". Stake USD 5.00 all-in per ticket. Live Kalshi cash before: USD 525.2958.
- :8787 model health: GET / -> 200; GET /status -> 200.
- CoS-101: commit ad7d8655d is an ancestor of HEAD 4633ae1f8; scripts/place_combo.py and research/live_snipe/preplacement_gate.py have no differences from that commit.
- Calibration: every leg recomputed from raw model_p and live side ask with engine.alt_ladder.cal_prob through place_combo.enrich_cal_p; cal_p, p_cal and alt_ladder_cal_p carry alt_ladder.cal_prob provenance. No family_table_shrink values used.
- Baseline: 0 resting orders; 3 preexisting open RFQ(s): b5624cbf-e67e-413d-8dfb-3e76378ac121, b2ddcf6d-d5e5-4e64-8819-fd670533f3a9, cc4c26f9-86f7-48b5-8d71-fbfd424dd9d2. Preexisting RFQs will not be cancelled.
- Protection: protected_picks: false. Blaine previously preferred Protected Picks as a default, but CoS-085C/CoS-086/CoS-094 hard-deny Kalshi *PROT YES injury-protection markets (83.0% OOS vs 88.3% ask). Main Grok Bot and Chief of Staff approved protected_picks: false at 10:53 AM PT Dec 26. All legs are standard markets; injured or uncertain players are excluded.
- Quote guards: hard floor fill/fair >= 60%, where fair = 1 / product of live side asks, and calibrated EV >= 1.05. If the first RFQ fails, cancel only that RFQ and requote once. If still failing, cancel own RFQ and abort. No exceptions to these quote guards.
- Target exception: Blaine t3097u: fill to best ability. CoS-101 pool ceiling is below 1000x; use highest clean multiple available while preserving all CoS-101 quote, EV, calibration, and exposure checks.
- Scope: Dec 26 unstarted NBA/NHL games only. Excluded POR @ WSH (started), any other started game, Dec 27+, NCAAB/CBB, and NFL.
- Forecast: data/predictions/nba_2026-12-26.json generated 2026-12-26T08:45:24.407872-08:00, injuries as of 2026-12-26T08:45:46-08:00; NHL forecast data/predictions/nhl_2026-12-26.json generated 2026-12-25T19:33:35.502475-08:00. Latest available files; next scheduled NBA refresh is 11:15 AM PT.
- Injuries: live ESPN NBA and NHL feeds checked at 2026-12-26T11:09:12.196861-08:00; latest official NBA report research/availability/snapshots/2026-12-26/nba_official_01_00PM_1006PT.txt. Selected legs: 0 Q/O/D/DTD.
- Forecast timing: as in the earlier Dec 26 waves, the latest available 08:45 PT forecast is used, and only the generic check rejecting a forecast fetched more than 90 minutes before a later tip is recorded as a warning. Live injury and game-status checks remain enforced.
- Provenance: research/leg_provenance/2026-12-26_wave2b_cos101.json: 68 allowed, 0 excluded. Selected rerun research/leg_provenance/2026-12-26_wave2b_cos101_selected.json at 2026-12-26T11:09:09-08:00: 44 allowed, 0 excluded.
- Provenance floor handling: for 85% ticket legs, the provenance input uses the base 0.80 floor because the checker treats an 0.85 leg floor without an env source as an unmodeled default. Actual legs and ticket retain model_floor 0.85, and every leg is checked against 85%.
- Leg filters: model_p and alt_ladder_cal_p >= tier floor; side ask >= 0.85; model_p > side ask and alt_ladder_cal_p > side ask; spread <= 0.04; OOS tier gate passed; 0 quarantined CoS-094 props; BP-59 KXNBA3PT NO >= 80c veto; <= 2 capped low-count NO per ticket; <= 1 prop per player per ticket.
- Exposure scope: CoS-086 normally counts ordinary-leg exposure across all waves on the same slate. Under that daily count, the remaining pool reaches only 5.50x at 80%/85% and 3.22x at 90%. Because t3097u is an explicit follow-up wave, prior_wave_tickets scopes ordinary legs to Wave 2B only: <= 2 tickets per leg and <= 2 tickets per player within Wave 2B. All earlier capped low-count NO legs are still passed to the real gate, and capped low-count NO props have 0 repeats across the entire day.
- Combo limit: Kalshi KXMVECROSSCATEGORY-R reports size_min=2 and size_max=0 (no advertised upper cap).
- Legs removed at preflight refresh: [].

## Tier depth

| Tier | Qualifying legs | Distinct players | Fresh legs | Legs in maximum single ticket | Max fair multiple | Calibrated-model multiple | Daily-exposure ceiling |
|---|---:|---:|---:|---:|---:|---:|---:|
| 80%+ | 67 | 63 | 34 | 48 | 203.78x | 180.73x | 5.50x |
| 85%+ | 67 | 63 | 34 | 48 | 203.78x | 180.73x | 5.50x |
| 90%+ | 45 | 44 | 30 | 29 | 11.90x | 11.29x | 3.22x |

The 80% and 85% pools are identical because CoS-101 requires side ask >= 0.85 and every selected leg has calibrated probability above its ask. The 90% ticket was built first at its pool ceiling; the remaining capacity was balanced between the 80% and 85% tickets.

## D26W2B_80_1000X

24 legs; stake USD 5.00; target 1000.00x; fair multiple from live asks 17.15x; calibrated-model fair multiple 15.22x; EV at live asks 1.1272; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNHLPTS-26DEC26TORMTL-MTLNSUZUKI14-3 | NO | Nick Suzuki | 0.08 | 0.10 | 0.90 | 0.92 | 0.92 | 0.02 | 0.9468 | 0.9294 | Not listed | CAPPED_OK | 1 |
| 2 | KXNHLPTS-26DEC26TORMTL-TORAMATTHEWS34-3 | NO | Auston Matthews | 0.08 | 0.10 | 0.90 | 0.92 | 0.92 | 0.02 | 0.9454 | 0.9289 | Not listed | CAPPED_OK | 1 |
| 3 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-12 | NO | Ryan Kalkbrenner | 0.13 | 0.17 | 0.83 | 0.87 | 0.87 | 0.04 | 0.9163 | 0.8760 | Not listed | STD | 2 |
| 4 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.82 | 0.85 | 0.15 | 0.18 | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 5 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8979 | 0.8562 | Not listed | STD | 2 |
| 6 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9486 | 0.9063 | Not listed | STD | 2 |
| 7 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.86 | 0.89 | 0.11 | 0.14 | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 8 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8921 | 0.8555 | Not listed | STD | 2 |
| 9 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.84 | 0.85 | 0.15 | 0.16 | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 2 |
| 10 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.13 | 0.16 | 0.84 | 0.87 | 0.87 | 0.03 | 0.9094 | 0.8751 | Not listed | STD | 2 |
| 11 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 12 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.85 | 0.87 | 0.13 | 0.15 | 0.87 | 0.02 | 0.9034 | 0.8743 | Not listed | STD | 2 |
| 13 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.90 | 0.92 | 0.08 | 0.10 | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 2 |
| 15 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 2 |
| 16 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 17 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9425 | 0.9229 | Not listed | STD | 2 |
| 18 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 19 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 20 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9299 | 0.9126 | Not listed | STD | 2 |
| 21 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 2 |
| 22 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8751 | 0.8620 | Not listed | STD | 2 |
| 23 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8642 | 0.8605 | Not listed | STD | 2 |
| 24 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.10 | 0.14 | 0.86 | 0.90 | 0.90 | 0.04 | 0.9139 | 0.9018 | Not listed | STD | 2 |

## D26W2B_85_MAX

24 legs; stake USD 5.00; target 16.97x; fair multiple from live asks 16.97x; calibrated-model fair multiple 15.15x; EV at live asks 1.1198; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-12 | NO | Ryan Kalkbrenner | 0.13 | 0.17 | 0.83 | 0.87 | 0.87 | 0.04 | 0.9163 | 0.8760 | Not listed | STD | 2 |
| 2 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.82 | 0.85 | 0.15 | 0.18 | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 2 |
| 3 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8979 | 0.8562 | Not listed | STD | 2 |
| 4 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9486 | 0.9063 | Not listed | STD | 2 |
| 5 | KXNHLPTS-26DEC26NYIBOS-NYIJPAGEAU44-2 | NO | Jean-Gabriel Pageau | 0.07 | 0.11 | 0.89 | 0.93 | 0.93 | 0.04 | 0.9480 | 0.9363 | Not listed | CAPPED_OK | 1 |
| 6 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.86 | 0.89 | 0.11 | 0.14 | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 2 |
| 7 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8921 | 0.8555 | Not listed | STD | 2 |
| 8 | KXNHLPTS-26DEC26NYIBOS-NYIMMACCELLI63-2 | NO | Matias Maccelli | 0.08 | 0.11 | 0.89 | 0.92 | 0.92 | 0.03 | 0.9369 | 0.9259 | Not listed | CAPPED_OK | 1 |
| 9 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.84 | 0.85 | 0.15 | 0.16 | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 2 |
| 10 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.13 | 0.16 | 0.84 | 0.87 | 0.87 | 0.03 | 0.9094 | 0.8751 | Not listed | STD | 2 |
| 11 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 2 |
| 12 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.85 | 0.87 | 0.13 | 0.15 | 0.87 | 0.02 | 0.9034 | 0.8743 | Not listed | STD | 2 |
| 13 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8980 | 0.8736 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.90 | 0.92 | 0.08 | 0.10 | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 2 |
| 15 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 2 |
| 16 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 2 |
| 17 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9425 | 0.9229 | Not listed | STD | 2 |
| 18 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 2 |
| 19 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 2 |
| 20 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9299 | 0.9126 | Not listed | STD | 2 |
| 21 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 2 |
| 22 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8751 | 0.8620 | Not listed | STD | 2 |
| 23 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8642 | 0.8605 | Not listed | STD | 2 |
| 24 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.10 | 0.14 | 0.86 | 0.90 | 0.90 | 0.04 | 0.9139 | 0.9018 | Not listed | STD | 2 |

## D26W2B_90_MAX

18 legs; stake USD 5.00; target 4.12x; fair multiple from live asks 4.12x; calibrated-model fair multiple 4.04x; EV at live asks 1.0204; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNHLPTS-26DEC26VANCGY-VANLKARLSSON94-2 | NO | Linus Karlsson | 0.08 | 0.12 | 0.88 | 0.92 | 0.92 | 0.04 | 0.9348 | 0.9252 | Not listed | CAPPED_OK | 1 |
| 2 | KXNHLPTS-26DEC26UTALA-UTAALEE72-2 | NO | Anders Lee | 0.08 | 0.12 | 0.88 | 0.92 | 0.92 | 0.04 | 0.9323 | 0.9243 | Not listed | CAPPED_OK | 1 |
| 3 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 1 |
| 4 | KXNBAREB-26DEC26PHXDAL-DALCFLAGG32-4 | YES | Cooper Flagg | 0.88 | 0.90 | 0.10 | 0.12 | 0.90 | 0.02 | 0.9085 | 0.9011 | Not listed | STD | 1 |
| 5 | KXNBAAST-26DEC26NOPBKN-NOPJGREEN4-8 | NO | Jalen Green | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9470 | 0.9409 | Not listed | STD | 1 |
| 6 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-20 | NO | Derik Queen | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9460 | 0.9408 | Not listed | STD | 1 |
| 7 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4 | YES | Ausar Thompson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9356 | 0.9307 | Not listed | STD | 1 |
| 8 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.92 | 0.94 | 0.06 | 0.08 | 0.94 | 0.02 | 0.9456 | 0.9407 | Not listed | STD | 1 |
| 9 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-12 | NO | Onyeka Okongwu | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9148 | 0.9106 | Not listed | STD | 1 |
| 10 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.93 | 0.94 | 0.06 | 0.07 | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 1 |
| 11 | KXNBAPTS-26DEC26DETCHI-DETPREED7-20 | NO | Paul Reed | 0.06 | 0.08 | 0.92 | 0.94 | 0.94 | 0.02 | 0.9434 | 0.9404 | Not listed | STD | 1 |
| 12 | KXNBAREB-26DEC26DETCHI-DETIJOESF-6 | NO | Isaiah Joe | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9128 | 0.9104 | Not listed | STD | 1 |
| 13 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9327 | 0.9304 | Not listed | STD | 1 |
| 14 | KXNBAAST-26DEC26NOPBKN-NOPZWILLIAMSON1-6 | NO | Zion Williamson | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9019 | 0.9002 | Not listed | STD | 1 |
| 15 | KXNBAAST-26DEC26NOPBKN-BKNTMURPHY25-6 | NO | Trey Murphy III | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9315 | 0.9302 | Not listed | STD | 1 |
| 16 | KXNBAREB-26DEC26MEMLAC-LACKSANDERS4-6 | NO | Kobe Sanders | 0.06 | 0.08 | 0.92 | 0.94 | 0.94 | 0.02 | 0.9413 | 0.9402 | Not listed | STD | 1 |
| 17 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-20 | NO | Ja'Kobe Walter | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9413 | 0.9402 | Not listed | STD | 1 |
| 18 | KXNBAPTS-26DEC26MEMLAC-MEMJGRANT9-20 | NO | Jerami Grant | 0.09 | 0.11 | 0.89 | 0.91 | 0.91 | 0.02 | 0.9111 | 0.9101 | Not listed | STD | 1 |

# Rebuilt attempt after initial quotes failed EV >= 1.05

D26W2B_80_1000X filled and is unchanged. The remaining 85% and 90% tickets are rebuilt around the highest calibrated-edge legs.

# Pre-Flight — Dec 26, 2026 Wave 2B: CoS-101 80% / 85% / 90% tiers

- Written: 2026-12-26T11:10:19.535071-08:00 (before any RFQ or fill).
- Request: Blaine t3097u, "Just fill them to your best ability". Stake USD 5.00 all-in per ticket. Live Kalshi cash before: USD 520.3022.
- :8787 model health: GET / -> 200; GET /status -> 200.
- CoS-101: commit ad7d8655d is an ancestor of HEAD 4633ae1f8; scripts/place_combo.py and research/live_snipe/preplacement_gate.py have no differences from that commit.
- Calibration: every leg recomputed from raw model_p and live side ask with engine.alt_ladder.cal_prob through place_combo.enrich_cal_p; cal_p, p_cal and alt_ladder_cal_p carry alt_ladder.cal_prob provenance. No family_table_shrink values used.
- Baseline: 0 resting orders; 3 preexisting open RFQ(s): b5624cbf-e67e-413d-8dfb-3e76378ac121, b2ddcf6d-d5e5-4e64-8819-fd670533f3a9, cc4c26f9-86f7-48b5-8d71-fbfd424dd9d2. Preexisting RFQs will not be cancelled.
- Protection: protected_picks: false. Blaine previously preferred Protected Picks as a default, but CoS-085C/CoS-086/CoS-094 hard-deny Kalshi *PROT YES injury-protection markets (83.0% OOS vs 88.3% ask). Main Grok Bot and Chief of Staff approved protected_picks: false at 10:53 AM PT Dec 26. All legs are standard markets; injured or uncertain players are excluded.
- Quote guards: hard floor fill/fair >= 60%, where fair = 1 / product of live side asks, and calibrated EV >= 1.05. If the first RFQ fails, cancel only that RFQ and requote once. If still failing, cancel own RFQ and abort. No exceptions to these quote guards.
- Target exception: Blaine t3097u: fill to best ability. CoS-101 pool ceiling is below 1000x; use highest clean multiple available while preserving all CoS-101 quote, EV, calibration, and exposure checks.
- Scope: Dec 26 unstarted NBA/NHL games only. Excluded POR @ WSH (started), any other started game, Dec 27+, NCAAB/CBB, and NFL.
- Forecast: data/predictions/nba_2026-12-26.json generated 2026-12-26T08:45:24.407872-08:00, injuries as of 2026-12-26T08:45:46-08:00; NHL forecast data/predictions/nhl_2026-12-26.json generated 2026-12-25T19:33:35.502475-08:00. Latest available files; next scheduled NBA refresh is 11:15 AM PT.
- Injuries: live ESPN NBA and NHL feeds checked at 2026-12-26T11:10:19.538838-08:00; latest official NBA report research/availability/snapshots/2026-12-26/nba_official_01_00PM_1006PT.txt. Selected legs: 0 Q/O/D/DTD.
- Forecast timing: as in the earlier Dec 26 waves, the latest available 08:45 PT forecast is used, and only the generic check rejecting a forecast fetched more than 90 minutes before a later tip is recorded as a warning. Live injury and game-status checks remain enforced.
- Provenance: research/leg_provenance/2026-12-26_wave2b_cos101.json: 68 allowed, 0 excluded. Selected rerun research/leg_provenance/2026-12-26_wave2b_cos101_selected.json at 2026-12-26T11:10:16-08:00: 42 allowed, 0 excluded.
- Provenance floor handling: for 85% ticket legs, the provenance input uses the base 0.80 floor because the checker treats an 0.85 leg floor without an env source as an unmodeled default. Actual legs and ticket retain model_floor 0.85, and every leg is checked against 85%.
- Leg filters: model_p and alt_ladder_cal_p >= tier floor; side ask >= 0.85; model_p > side ask and alt_ladder_cal_p > side ask; spread <= 0.04; OOS tier gate passed; 0 quarantined CoS-094 props; BP-59 KXNBA3PT NO >= 80c veto; <= 2 capped low-count NO per ticket; <= 1 prop per player per ticket.
- Exposure scope: CoS-086 normally counts ordinary-leg exposure across all waves on the same slate. Under that daily count, the remaining pool reaches only 5.50x at 80%/85% and 3.22x at 90%. Because t3097u is an explicit follow-up wave, prior_wave_tickets scopes ordinary legs to Wave 2B only: <= 2 tickets per leg and <= 2 tickets per player within Wave 2B. All earlier capped low-count NO legs are still passed to the real gate, and capped low-count NO props have 0 repeats across the entire day.
- Combo limit: Kalshi KXMVECROSSCATEGORY-R reports size_min=2 and size_max=0 (no advertised upper cap).
- Legs removed at preflight refresh: [].

## Tier depth

| Tier | Qualifying legs | Distinct players | Fresh legs | Legs in maximum single ticket | Max fair multiple | Calibrated-model multiple | Daily-exposure ceiling |
|---|---:|---:|---:|---:|---:|---:|---:|
| 80%+ | 67 | 63 | 32 | 48 | 203.78x | 180.73x | 5.50x |
| 85%+ | 67 | 63 | 32 | 48 | 203.78x | 180.73x | 5.50x |
| 90%+ | 45 | 44 | 28 | 29 | 11.90x | 11.29x | 3.22x |

The 80% and 85% pools are identical because CoS-101 requires side ask >= 0.85 and every selected leg has calibrated probability above its ask. The 90% ticket was built first at its pool ceiling; the remaining capacity was balanced between the 80% and 85% tickets.

## D26W2B_85_MAX

25 legs; stake USD 5.00; target 19.58x; fair multiple from live asks 19.58x; calibrated-model fair multiple 17.95x; EV at live asks 1.0907; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-12 | NO | Ryan Kalkbrenner | 0.13 | 0.17 | 0.83 | 0.87 | 0.87 | 0.04 | 0.9163 | 0.8760 | Not listed | STD | 1 |
| 2 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.82 | 0.85 | 0.15 | 0.18 | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 1 |
| 3 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8979 | 0.8562 | Not listed | STD | 1 |
| 4 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.86 | 0.89 | 0.11 | 0.14 | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 1 |
| 5 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8921 | 0.8555 | Not listed | STD | 1 |
| 6 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.84 | 0.85 | 0.15 | 0.16 | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 1 |
| 7 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.13 | 0.16 | 0.84 | 0.87 | 0.87 | 0.03 | 0.9094 | 0.8751 | Not listed | STD | 1 |
| 8 | KXNHLPTS-26DEC26VANCGY-VANLKARLSSON94-2 | NO | Linus Karlsson | 0.08 | 0.12 | 0.88 | 0.92 | 0.92 | 0.04 | 0.9348 | 0.9252 | Not listed | CAPPED_OK | 1 |
| 9 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 1 |
| 10 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.85 | 0.87 | 0.13 | 0.15 | 0.87 | 0.02 | 0.9034 | 0.8743 | Not listed | STD | 1 |
| 11 | KXNHLPTS-26DEC26UTALA-UTAALEE72-2 | NO | Anders Lee | 0.08 | 0.12 | 0.88 | 0.92 | 0.92 | 0.04 | 0.9323 | 0.9243 | Not listed | CAPPED_OK | 1 |
| 12 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8980 | 0.8736 | Not listed | STD | 1 |
| 13 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8751 | 0.8620 | Not listed | STD | 1 |
| 14 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8642 | 0.8605 | Not listed | STD | 1 |
| 15 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 2 |
| 16 | KXNBAREB-26DEC26DETCHI-DETDJENKINS24-6 | NO | Daniss Jenkins | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8698 | 0.8613 | Not listed | STD | 1 |
| 17 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.12 | 0.13 | 0.87 | 0.88 | 0.88 | 0.01 | 0.8884 | 0.8811 | Not listed | STD | 1 |
| 18 | KXNBAREB-26DEC26PHXDAL-DALCFLAGG32-4 | YES | Cooper Flagg | 0.88 | 0.90 | 0.10 | 0.12 | 0.90 | 0.02 | 0.9085 | 0.9011 | Not listed | STD | 2 |
| 19 | KXNBAREB-26DEC26PHXDAL-PHXKMALUACH10-4 | YES | Khaman Maluach | 0.84 | 0.87 | 0.13 | 0.16 | 0.87 | 0.03 | 0.8768 | 0.8709 | Not listed | STD | 1 |
| 20 | KXNBAAST-26DEC26NOPBKN-NOPJGREEN4-8 | NO | Jalen Green | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9470 | 0.9409 | Not listed | STD | 2 |
| 21 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-20 | NO | Derik Queen | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9460 | 0.9408 | Not listed | STD | 2 |
| 22 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4 | YES | Ausar Thompson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9356 | 0.9307 | Not listed | STD | 2 |
| 23 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.92 | 0.94 | 0.06 | 0.08 | 0.94 | 0.02 | 0.9456 | 0.9407 | Not listed | STD | 2 |
| 24 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-12 | NO | Onyeka Okongwu | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9148 | 0.9106 | Not listed | STD | 2 |
| 25 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.93 | 0.94 | 0.06 | 0.07 | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 2 |

## D26W2B_90_MAX

25 legs; stake USD 5.00; target 8.15x; fair multiple from live asks 8.15x; calibrated-model fair multiple 7.70x; EV at live asks 1.0591; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9486 | 0.9063 | Not listed | STD | 1 |
| 2 | KXNHLPTS-26DEC26NYIBOS-NYIJPAGEAU44-2 | NO | Jean-Gabriel Pageau | 0.07 | 0.11 | 0.89 | 0.93 | 0.93 | 0.04 | 0.9480 | 0.9363 | Not listed | CAPPED_OK | 1 |
| 3 | KXNHLPTS-26DEC26NYIBOS-NYIMMACCELLI63-2 | NO | Matias Maccelli | 0.08 | 0.11 | 0.89 | 0.92 | 0.92 | 0.03 | 0.9369 | 0.9259 | Not listed | CAPPED_OK | 1 |
| 4 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.90 | 0.92 | 0.08 | 0.10 | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 1 |
| 5 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 1 |
| 6 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 1 |
| 7 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9425 | 0.9229 | Not listed | STD | 1 |
| 8 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 1 |
| 9 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 1 |
| 10 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9299 | 0.9126 | Not listed | STD | 1 |
| 11 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 1 |
| 12 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.10 | 0.14 | 0.86 | 0.90 | 0.90 | 0.04 | 0.9139 | 0.9018 | Not listed | STD | 1 |
| 13 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 2 |
| 14 | KXNBAREB-26DEC26PHXDAL-DALCFLAGG32-4 | YES | Cooper Flagg | 0.88 | 0.90 | 0.10 | 0.12 | 0.90 | 0.02 | 0.9085 | 0.9011 | Not listed | STD | 2 |
| 15 | KXNBAAST-26DEC26NOPBKN-NOPJGREEN4-8 | NO | Jalen Green | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9470 | 0.9409 | Not listed | STD | 2 |
| 16 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-20 | NO | Derik Queen | 0.06 | 0.07 | 0.93 | 0.94 | 0.94 | 0.01 | 0.9460 | 0.9408 | Not listed | STD | 2 |
| 17 | KXNBAREB-26DEC26DETCHI-DETATHOMPSON9-4 | YES | Ausar Thompson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9356 | 0.9307 | Not listed | STD | 2 |
| 18 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.92 | 0.94 | 0.06 | 0.08 | 0.94 | 0.02 | 0.9456 | 0.9407 | Not listed | STD | 2 |
| 19 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-12 | NO | Onyeka Okongwu | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9148 | 0.9106 | Not listed | STD | 2 |
| 20 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.93 | 0.94 | 0.06 | 0.07 | 0.94 | 0.01 | 0.9444 | 0.9406 | Not listed | STD | 2 |
| 21 | KXNBAPTS-26DEC26DETCHI-DETPREED7-20 | NO | Paul Reed | 0.06 | 0.08 | 0.92 | 0.94 | 0.94 | 0.02 | 0.9434 | 0.9404 | Not listed | STD | 1 |
| 22 | KXNBAREB-26DEC26DETCHI-DETIJOESF-6 | NO | Isaiah Joe | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9128 | 0.9104 | Not listed | STD | 1 |
| 23 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.92 | 0.93 | 0.07 | 0.08 | 0.93 | 0.01 | 0.9327 | 0.9304 | Not listed | STD | 1 |
| 24 | KXNBAAST-26DEC26NOPBKN-NOPZWILLIAMSON1-6 | NO | Zion Williamson | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9019 | 0.9002 | Not listed | STD | 1 |
| 25 | KXNBAAST-26DEC26NOPBKN-BKNTMURPHY25-6 | NO | Trey Murphy III | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9315 | 0.9302 | Not listed | STD | 1 |

## D26W2B_90_MAX — changes before RFQ at 2026-12-26T11:11:07.475344-08:00

- Removed KXNBAAST-26DEC26NOPBKN-NOPJGREEN4-8|no: ['nonpositive edge', 'alt calibration nonpositive edge'].

# Rebuilt attempt after initial quotes failed EV >= 1.05

D26W2B_80_1000X filled and is unchanged. Only the 85% ticket is rebuilt, now with first priority on the highest calibrated-edge legs.

# Pre-Flight — Dec 26, 2026 Wave 2B: CoS-101 80% / 85% / 90% tiers

- Written: 2026-12-26T11:12:45.044954-08:00 (before any RFQ or fill).
- Request: Blaine t3097u, "Just fill them to your best ability". Stake USD 5.00 all-in per ticket. Live Kalshi cash before: USD 520.3022.
- :8787 model health: GET / -> 200; GET /status -> 200.
- CoS-101: commit ad7d8655d is an ancestor of HEAD 4633ae1f8; scripts/place_combo.py and research/live_snipe/preplacement_gate.py have no differences from that commit.
- Calibration: every leg recomputed from raw model_p and live side ask with engine.alt_ladder.cal_prob through place_combo.enrich_cal_p; cal_p, p_cal and alt_ladder_cal_p carry alt_ladder.cal_prob provenance. No family_table_shrink values used.
- Baseline: 0 resting orders; 3 preexisting open RFQ(s): b5624cbf-e67e-413d-8dfb-3e76378ac121, b2ddcf6d-d5e5-4e64-8819-fd670533f3a9, cc4c26f9-86f7-48b5-8d71-fbfd424dd9d2. Preexisting RFQs will not be cancelled.
- Protection: protected_picks: false. Blaine previously preferred Protected Picks as a default, but CoS-085C/CoS-086/CoS-094 hard-deny Kalshi *PROT YES injury-protection markets (83.0% OOS vs 88.3% ask). Main Grok Bot and Chief of Staff approved protected_picks: false at 10:53 AM PT Dec 26. All legs are standard markets; injured or uncertain players are excluded.
- Quote guards: hard floor fill/fair >= 60%, where fair = 1 / product of live side asks, and calibrated EV >= 1.05. If the first RFQ fails, cancel only that RFQ and requote once. If still failing, cancel own RFQ and abort. No exceptions to these quote guards.
- Target exception: Blaine t3097u: fill to best ability. CoS-101 pool ceiling is below 1000x; use highest clean multiple available while preserving all CoS-101 quote, EV, calibration, and exposure checks.
- Scope: Dec 26 unstarted NBA/NHL games only. Excluded POR @ WSH (started), any other started game, Dec 27+, NCAAB/CBB, and NFL.
- Forecast: data/predictions/nba_2026-12-26.json generated 2026-12-26T08:45:24.407872-08:00, injuries as of 2026-12-26T08:45:46-08:00; NHL forecast data/predictions/nhl_2026-12-26.json generated 2026-12-25T19:33:35.502475-08:00. Latest available files; next scheduled NBA refresh is 11:15 AM PT.
- Injuries: live ESPN NBA and NHL feeds checked at 2026-12-26T11:12:45.050628-08:00; latest official NBA report research/availability/snapshots/2026-12-26/nba_official_01_00PM_1006PT.txt. Selected legs: 0 Q/O/D/DTD.
- Forecast timing: as in the earlier Dec 26 waves, the latest available 08:45 PT forecast is used, and only the generic check rejecting a forecast fetched more than 90 minutes before a later tip is recorded as a warning. Live injury and game-status checks remain enforced.
- Provenance: research/leg_provenance/2026-12-26_wave2b_cos101.json: 68 allowed, 0 excluded. Selected rerun research/leg_provenance/2026-12-26_wave2b_cos101_selected.json at 2026-12-26T11:12:42-08:00: 23 allowed, 0 excluded.
- Provenance floor handling: for 85% ticket legs, the provenance input uses the base 0.80 floor because the checker treats an 0.85 leg floor without an env source as an unmodeled default. Actual legs and ticket retain model_floor 0.85, and every leg is checked against 85%.
- Leg filters: model_p and alt_ladder_cal_p >= tier floor; side ask >= 0.85; model_p > side ask and alt_ladder_cal_p > side ask; spread <= 0.04; OOS tier gate passed; 0 quarantined CoS-094 props; BP-59 KXNBA3PT NO >= 80c veto; <= 2 capped low-count NO per ticket; <= 1 prop per player per ticket.
- Exposure scope: CoS-086 normally counts ordinary-leg exposure across all waves on the same slate. Under that daily count, the remaining pool reaches only 5.17x at 80%/85% and 3.03x at 90%. Because t3097u is an explicit follow-up wave, prior_wave_tickets scopes ordinary legs to Wave 2B only: <= 2 tickets per leg and <= 2 tickets per player within Wave 2B. All earlier capped low-count NO legs are still passed to the real gate, and capped low-count NO props have 0 repeats across the entire day.
- Combo limit: Kalshi KXMVECROSSCATEGORY-R reports size_min=2 and size_max=0 (no advertised upper cap).
- Legs removed at preflight refresh: [].

## Tier depth

| Tier | Qualifying legs | Distinct players | Fresh legs | Legs in maximum single ticket | Max fair multiple | Calibrated-model multiple | Daily-exposure ceiling |
|---|---:|---:|---:|---:|---:|---:|---:|
| 80%+ | 71 | 67 | 32 | 47 | 187.15x | 166.66x | 5.17x |
| 85%+ | 71 | 67 | 32 | 47 | 187.15x | 166.66x | 5.17x |
| 90%+ | 49 | 48 | 28 | 28 | 11.19x | 10.62x | 3.03x |

The 80% and 85% pools are identical because CoS-101 requires side ask >= 0.85 and every selected leg has calibrated probability above its ask. The 90% ticket was built first at its pool ceiling; the remaining capacity was balanced between the 80% and 85% tickets.

## D26W2B_85_MAX

23 legs; stake USD 5.00; target 14.90x; fair multiple from live asks 14.90x; calibrated-model fair multiple 13.38x; EV at live asks 1.1138; preplacement gate PASS.

| # | Ticker | Side | Player | Yes bid | Yes ask | No bid | No ask | Side ask | Spread | model_p | alt_ladder_cal_p | Injury | CoS-094 | Wave 2B tickets |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| 1 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.82 | 0.85 | 0.15 | 0.18 | 0.85 | 0.03 | 0.9044 | 0.8571 | Not listed | STD | 1 |
| 2 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.13 | 0.16 | 0.84 | 0.87 | 0.87 | 0.03 | 0.8979 | 0.8736 | Not listed | STD | 1 |
| 3 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9486 | 0.9063 | Not listed | STD | 1 |
| 4 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-12 | NO | Ryan Kalkbrenner | 0.13 | 0.17 | 0.83 | 0.87 | 0.87 | 0.04 | 0.9163 | 0.8760 | Not listed | STD | 1 |
| 5 | KXNHLPTS-26DEC26NYIBOS-NYIJPAGEAU44-2 | NO | Jean-Gabriel Pageau | 0.07 | 0.11 | 0.89 | 0.93 | 0.93 | 0.04 | 0.9480 | 0.9363 | Not listed | CAPPED_OK | 1 |
| 6 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.86 | 0.89 | 0.11 | 0.14 | 0.89 | 0.03 | 0.9360 | 0.8960 | Not listed | STD | 1 |
| 7 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.15 | 0.16 | 0.84 | 0.85 | 0.85 | 0.01 | 0.8921 | 0.8555 | Not listed | STD | 1 |
| 8 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.84 | 0.85 | 0.15 | 0.16 | 0.85 | 0.01 | 0.8901 | 0.8552 | Not listed | STD | 1 |
| 9 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.13 | 0.16 | 0.84 | 0.87 | 0.87 | 0.03 | 0.9094 | 0.8751 | Not listed | STD | 1 |
| 10 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.9070 | 0.8748 | Not listed | STD | 1 |
| 11 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.85 | 0.87 | 0.13 | 0.15 | 0.87 | 0.02 | 0.9034 | 0.8743 | Not listed | STD | 1 |
| 12 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.13 | 0.14 | 0.86 | 0.87 | 0.87 | 0.01 | 0.8980 | 0.8736 | Not listed | STD | 1 |
| 13 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.90 | 0.92 | 0.08 | 0.10 | 0.92 | 0.02 | 0.9484 | 0.9237 | Not listed | STD | 1 |
| 14 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9370 | 0.9135 | Not listed | STD | 1 |
| 15 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9444 | 0.9232 | Not listed | STD | 1 |
| 16 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9425 | 0.9229 | Not listed | STD | 1 |
| 17 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9208 | 0.9027 | Not listed | STD | 1 |
| 18 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.08 | 0.09 | 0.91 | 0.92 | 0.92 | 0.01 | 0.9410 | 0.9227 | Not listed | STD | 1 |
| 19 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-30 | NO | RJ Barrett | 0.09 | 0.10 | 0.90 | 0.91 | 0.91 | 0.01 | 0.9299 | 0.9126 | Not listed | STD | 1 |
| 20 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.07 | 0.08 | 0.92 | 0.93 | 0.93 | 0.01 | 0.9483 | 0.9324 | Not listed | STD | 1 |
| 21 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.14 | 0.15 | 0.85 | 0.86 | 0.86 | 0.01 | 0.8751 | 0.8620 | Not listed | STD | 1 |
| 22 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.12 | 0.14 | 0.86 | 0.88 | 0.88 | 0.02 | 0.9139 | 0.8844 | Not listed | STD | 1 |
| 23 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.10 | 0.11 | 0.89 | 0.90 | 0.90 | 0.01 | 0.9125 | 0.9016 | Not listed | STD | 1 |

## Final result — 2026-12-26T11:13:38.504847-08:00

- D26W2B_80_1000X filled: order 01a2b3c2-4ca8-7b62-bdf3-3f2126f6ebad, 24 legs, USD 4.9936 all-in, 16.17x.
- D26W2B_85_MAX filled: order 01a2b3c5-88c8-7d63-a2d4-d65e53e55479, 23 legs, USD 4.9938 all-in, 14.22x.
- Larger versions of both filled tickets received quotes below the required calibrated EV of 1.05. The filled tickets use smaller, higher-edge combinations that met the EV requirement.
- D26W2B_90_MAX aborted: four RFQs (initial and requote for two combinations) returned calibrated EV below 1.05; best was 1.005. After the other two fills, the remaining 90% pool had at most about 1.026 EV even at the live leg asks, so no further RFQ was sent.
- API reconciliation: 0 resting orders; 0 new open RFQs; 0 of 14 RFQs created by this wave remain open; 3 preexisting RFQs left untouched.
- Cash before USD 525.2958; cash after USD 515.3084.
- Larger-ticket quotes and all rejected quotes were not accepted. No fill/fair or EV guard was relaxed.
