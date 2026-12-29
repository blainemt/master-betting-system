# Pre-Flight — Dec 26, 2026 morning CoS-089 and 80% ladder

- Written: 2026-12-26T09:15:40.244003-08:00 (before any RFQ or fill)
- :8787 model health: GET / -> timed out; GET /status -> 200.
- Injury/forecast file: data/predictions/nba_2026-12-26.json; generated 2026-12-26T08:45:24.407872-08:00, injuries as of 2026-12-26T08:45:46-08:00, fetched 2026-12-26T08:45:54.543887-08:00. Cross-checked with live ESPN NBA/NHL injuries and the official NBA report. Selected legs: 0 Q/O/D/DTD.
- Forecast timing: this is the latest morning forecast. The generic place_combo check rejects forecasts fetched more than 90 minutes before a later game tip; the morning slate explicitly uses this forecast for all of today's games. Only that timing check is recorded as a warning for this wave; all other injury checks remain enforced.
- Provenance: full refreshed pool research/leg_provenance/2026-12-26_cos089_morning.json: 638 allowed, 0 excluded. Selected legs rerun at 2026-12-26T09:15:33-08:00: research/leg_provenance/2026-12-26_cos089_morning_selected.json, status ok, 92 allowed, 0 excluded. Also consulted research/leg_provenance/2026-12-26_kalshi_w1.json.
- Live Kalshi cash before: USD 580.0113. Stake target USD 5.00 all-in per ticket; blaine_request_id t2934u; protected_picks false.
- Consulted: research/slate_planner/2026-12-26.md, cos089_10_15_20_25_ladder_spec.md, 2026-12-26_leg_pool.csv, 2026-12-26_cell_pools.csv, research/availability/2026-12-26.md.
- Exposure: ordinary legs <= 2 tickets across all 8 tickets; capped low-count NO <= 1; 0 quarantined; 0 protected YES.
- Quote guards: target >= 25x requires net multiple >= 50% of target; all quotes require fill/fair >= 40%; shorter ladder tickets require positive calibrated EV.

## Dropped and replaced legs

- Dropped Zach Edey: KXNBAREB-26DEC26MEMLAC-MEMZEDEY14-12|no; live ask 0.89, model_p 0.8924, p_cal 0.8893; reasons: negative_edge.
- Dropped Trae Young: KXNBA3PT-26DEC26PORWAS-WASTYOUNG3-1|yes; live ask 0.89, model_p 0.8805, p_cal 0.8805; reasons: negative_edge, enriched_cal_negative_edge.
- Dropped AJ Dybantsa: KXNBAREB-26DEC26PORWAS-WASADYBANTSA4-4|yes; live ask 0.91, model_p 0.8829, p_cal 0.8803; reasons: negative_edge, enriched_cal_negative_edge.
- Dropped Khaman Maluach: KXNBAREB-26DEC26PHXDAL-PHXKMALUACH10-4|yes; live ask 0.88, model_p 0.8768, p_cal 0.8742; reasons: negative_edge, enriched_cal_negative_edge.
- Dropped Jrue Holiday: KXNBA3PT-26DEC26PORWAS-PORJHOLIDAY5-1|yes; live ask 0.87, model_p 0.8666, p_cal 0.8666; reasons: negative_edge.
- Replacement on D26_COS089_20: KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25|no.
- Replacement on D26_COS089_20: KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30|no.
- Replacement on D26_COS089_20: KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12|no.
- Replacement on D26_COS089_20: KXNBAPTS-26DEC26CHAATL-ATLNALEXANDERWALKER7-30|no.
- Replacement on D26_COS089_20: KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-15|no (D26_COS089_20).
- Replacement on D26_COS089_20: KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30|no (D26_80_100X).

## D26_COS089_25

25 legs; stake USD 5.00; target 16.30x; fair multiple from live asks 16.30x; calibrated-model fair multiple 8.63x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | p_cal | Injury | Provenance | CoS-094 | Wave exposure |
|---:|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| 1 | KXNBAREB-26DEC26PORWAS-PORDAVDIJA8-4 | YES | Deni Avdija | 0.93 | 0.01 | 0.9489 | 0.9460 | Not listed | allowed | STD | 2 |
| 2 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.93 | 0.01 | 0.9456 | 0.9456 | Not listed | allowed | STD | 2 |
| 3 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.92 | 0.02 | 0.9484 | 0.9456 | Not listed | allowed | STD | 2 |
| 4 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.94 | 0.01 | 0.9444 | 0.9416 | Not listed | allowed | STD | 2 |
| 5 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.92 | 0.02 | 0.9444 | 0.9411 | Not listed | allowed | STD | 2 |
| 6 | KXNBA3PT-26DEC26PORWAS-PORTCAMARA33-1 | YES | Toumani Camara | 0.92 | 0.01 | 0.9358 | 0.9358 | Not listed | allowed | STD | 2 |
| 7 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.90 | 0.01 | 0.9370 | 0.9338 | Not listed | allowed | STD | 2 |
| 8 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.89 | 0.03 | 0.9360 | 0.9332 | Not listed | allowed | STD | 2 |
| 9 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.93 | 0.01 | 0.9327 | 0.9327 | Not listed | allowed | STD | 2 |
| 10 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.92 | 0.01 | 0.9410 | 0.9238 | Not listed | allowed | STD | 2 |
| 11 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.90 | 0.01 | 0.9208 | 0.9175 | Not listed | allowed | STD | 2 |
| 12 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.91 | 0.02 | 0.9486 | 0.9133 | Not listed | allowed | STD | 2 |
| 13 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-12 | NO | Ryan Kalkbrenner | 0.87 | 0.02 | 0.9163 | 0.9131 | Not listed | allowed | STD | 2 |
| 14 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-12 | NO | Onyeka Okongwu | 0.91 | 0.01 | 0.9148 | 0.9115 | Not listed | allowed | STD | 2 |
| 15 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.90 | 0.03 | 0.9139 | 0.9107 | Not listed | allowed | STD | 2 |
| 16 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.89 | 0.01 | 0.9125 | 0.9093 | Not listed | allowed | STD | 2 |
| 17 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.86 | 0.02 | 0.9094 | 0.9062 | Not listed | allowed | STD | 2 |
| 18 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.87 | 0.01 | 0.9070 | 0.9038 | Not listed | allowed | STD | 2 |
| 19 | KXNBAREB-26DEC26PORWAS-PORDCLINGAN23-16 | NO | Donovan Clingan | 0.90 | 0.01 | 0.9062 | 0.9030 | Not listed | allowed | STD | 2 |
| 20 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.85 | 0.03 | 0.9044 | 0.9017 | Not listed | allowed | STD | 2 |
| 21 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.86 | 0.01 | 0.9034 | 0.9008 | Not listed | allowed | STD | 2 |
| 22 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.85 | 0.01 | 0.8979 | 0.8948 | Not listed | allowed | STD | 2 |
| 23 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.87 | 0.03 | 0.8980 | 0.8948 | Not listed | allowed | STD | 2 |
| 24 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.85 | 0.01 | 0.8901 | 0.8901 | Not listed | allowed | STD | 2 |
| 25 | KXNBA3PT-26DEC26DETCHI-DETDJENKINS24-1 | YES | Daniss Jenkins | 0.88 | 0.02 | 0.8896 | 0.8896 | Not listed | allowed | STD | 2 |

## D26_COS089_10

10 legs; stake USD 5.00; target 2.30x; fair multiple from live asks 2.30x; calibrated-model fair multiple 1.90x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | p_cal | Injury | Provenance | CoS-094 | Wave exposure |
|---:|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| 1 | KXNBAREB-26DEC26PORWAS-PORDAVDIJA8-4 | YES | Deni Avdija | 0.93 | 0.01 | 0.9489 | 0.9460 | Not listed | allowed | STD | 2 |
| 2 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-1 | YES | Tristan da Silva | 0.93 | 0.01 | 0.9456 | 0.9456 | Not listed | allowed | STD | 2 |
| 3 | KXNBAREB-26DEC26INDUTA-INDIZUBAC40-6 | YES | Ivica Zubac | 0.92 | 0.02 | 0.9484 | 0.9456 | Not listed | allowed | STD | 2 |
| 4 | KXNBAREB-26DEC26TORORL-TORAGRAVES22-2 | YES | Allen Graves | 0.94 | 0.01 | 0.9444 | 0.9416 | Not listed | allowed | STD | 2 |
| 5 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-8 | NO | Keaton Wagler | 0.92 | 0.02 | 0.9444 | 0.9411 | Not listed | allowed | STD | 2 |
| 6 | KXNBA3PT-26DEC26PORWAS-PORTCAMARA33-1 | YES | Toumani Camara | 0.92 | 0.01 | 0.9358 | 0.9358 | Not listed | allowed | STD | 2 |
| 7 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-12 | NO | Josh Giddey | 0.90 | 0.01 | 0.9370 | 0.9338 | Not listed | allowed | STD | 2 |
| 8 | KXNBAREB-26DEC26MEMLAC-LACBLOPEZ11-2 | YES | Brook Lopez | 0.89 | 0.03 | 0.9360 | 0.9332 | Not listed | allowed | STD | 2 |
| 9 | KXNBA3PT-26DEC26DETCHI-DETDROBINSON55-1 | YES | Duncan Robinson | 0.93 | 0.01 | 0.9327 | 0.9327 | Not listed | allowed | STD | 2 |
| 10 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-30 | NO | Immanuel Quickley | 0.92 | 0.01 | 0.9410 | 0.9238 | Not listed | allowed | STD | 2 |

## D26_COS089_15

15 legs; stake USD 5.00; target 7.07x; fair multiple from live asks 7.07x; calibrated-model fair multiple 4.55x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | p_cal | Injury | Provenance | CoS-094 | Wave exposure |
|---:|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| 1 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-12 | NO | Morez Johnson Jr. | 0.90 | 0.01 | 0.9208 | 0.9175 | Not listed | allowed | STD | 2 |
| 2 | KXNBAAST-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.91 | 0.02 | 0.9486 | 0.9133 | Not listed | allowed | STD | 2 |
| 3 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-12 | NO | Ryan Kalkbrenner | 0.87 | 0.02 | 0.9163 | 0.9131 | Not listed | allowed | STD | 2 |
| 4 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-12 | NO | Onyeka Okongwu | 0.91 | 0.01 | 0.9148 | 0.9115 | Not listed | allowed | STD | 2 |
| 5 | KXNBAREB-26DEC26PHXDAL-PHXJGOODWIN23-8 | NO | Jordan Goodwin | 0.90 | 0.03 | 0.9139 | 0.9107 | Not listed | allowed | STD | 2 |
| 6 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-14 | NO | Day'Ron Sharpe | 0.89 | 0.01 | 0.9125 | 0.9093 | Not listed | allowed | STD | 2 |
| 7 | KXNBAREB-26DEC26MEMLAC-LACBMILLER18-8 | NO | Baba Miller | 0.86 | 0.02 | 0.9094 | 0.9062 | Not listed | allowed | STD | 2 |
| 8 | KXNBAREB-26DEC26DETCHI-DETJCOLLINS20-10 | NO | John Collins | 0.87 | 0.01 | 0.9070 | 0.9038 | Not listed | allowed | STD | 2 |
| 9 | KXNBAREB-26DEC26PORWAS-PORDCLINGAN23-16 | NO | Donovan Clingan | 0.90 | 0.01 | 0.9062 | 0.9030 | Not listed | allowed | STD | 2 |
| 10 | KXNBAREB-26DEC26MEMLAC-MEMCBOOZER27-4 | YES | Cameron Boozer | 0.85 | 0.03 | 0.9044 | 0.9017 | Not listed | allowed | STD | 2 |
| 11 | KXNBAREB-26DEC26MEMLAC-MEMKMURRAY24-2 | YES | Kris Murray | 0.86 | 0.01 | 0.9034 | 0.9008 | Not listed | allowed | STD | 2 |
| 12 | KXNBAREB-26DEC26INDUTA-UTAABAILEY19-8 | NO | Ace Bailey | 0.85 | 0.01 | 0.8979 | 0.8948 | Not listed | allowed | STD | 2 |
| 13 | KXNBAREB-26DEC26PHXDAL-DALSALDAMA34-8 | NO | Santi Aldama | 0.87 | 0.03 | 0.8980 | 0.8948 | Not listed | allowed | STD | 2 |
| 14 | KXNBA3PT-26DEC26TORORL-ORLDBANE3-2 | YES | Desmond Bane | 0.85 | 0.01 | 0.8901 | 0.8901 | Not listed | allowed | STD | 2 |
| 15 | KXNBA3PT-26DEC26DETCHI-DETDJENKINS24-1 | YES | Daniss Jenkins | 0.88 | 0.02 | 0.8896 | 0.8896 | Not listed | allowed | STD | 2 |

## D26_COS089_20

20 legs; stake USD 5.00; target 33.73x; fair multiple from live asks 33.73x; calibrated-model fair multiple 14.00x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | p_cal | Injury | Provenance | CoS-094 | Wave exposure |
|---:|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| 1 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.84 | 0.01 | 0.8921 | 0.8890 | Not listed | allowed | STD | 2 |
| 2 | KXNBAPTS-26DEC26MEMLAC-LACBINGRAM7-25 | NO | Brandon Ingram | 0.79 | 0.02 | 0.9048 | 0.8882 | Not listed | allowed | STD | 2 |
| 3 | KXNBAAST-26DEC26INDUTA-UTABSENSABAUGH28-4 | NO | Brice Sensabaugh | 0.81 | 0.02 | 0.9213 | 0.8870 | Not listed | allowed | STD | 2 |
| 4 | KXNBAAST-26DEC26MEMLAC-LACKSANDERS4-4 | NO | Kobe Sanders | 0.83 | 0.01 | 0.9160 | 0.8819 | Not listed | allowed | STD | 2 |
| 5 | KXNBAREB-26DEC26DETCHI-DETPREED7-10 | NO | Paul Reed | 0.85 | 0.02 | 0.8832 | 0.8801 | Not listed | allowed | STD | 2 |
| 6 | KXNBAPTS-26DEC26PHXDAL-PHXDMURRAY5-20 | NO | Dejounte Murray | 0.79 | 0.04 | 0.8963 | 0.8799 | Not listed | allowed | STD | 2 |
| 7 | KXNBAREB-26DEC26NOPBKN-NOPYMISSI21-4 | YES | Yves Missi | 0.81 | 0.01 | 0.8760 | 0.8734 | Not listed | allowed | STD | 2 |
| 8 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.85 | 0.01 | 0.8751 | 0.8720 | Not listed | allowed | STD | 2 |
| 9 | KXNBAPTS-26DEC26NOPBKN-NOPDQUEEN22-15 | NO | Derik Queen | 0.78 | 0.01 | 0.8306 | 0.8154 | Not listed | allowed | STD | 1 |
| 10 | KXNBAREB-26DEC26DETCHI-CHIMBUZELIS14-8 | NO | Matas Buzelis | 0.82 | 0.01 | 0.8691 | 0.8660 | Not listed | allowed | STD | 2 |
| 11 | KXNBAPTS-26DEC26DETCHI-CHINPOWELL24-30 | NO | Norman Powell | 0.84 | 0.02 | 0.8786 | 0.8625 | Not listed | allowed | STD | 2 |
| 12 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | allowed | STD | 2 |
| 13 | KXNBAREB-26DEC26TORORL-TORCMURRAYBOYLES30-10 | NO | Collin Murray-Boyles | 0.85 | 0.03 | 0.8633 | 0.8603 | Not listed | allowed | STD | 1 |
| 14 | KXNBAREB-26DEC26TORORL-TORJWALTER14-6 | NO | Ja'Kobe Walter | 0.84 | 0.01 | 0.8616 | 0.8586 | Not listed | allowed | STD | 2 |
| 15 | KXNBAPTS-26DEC26CHAATL-CHABMILLER24-30 | NO | Brandon Miller | 0.83 | 0.01 | 0.8735 | 0.8575 | Not listed | allowed | STD | 2 |
| 16 | KXNBAREB-26DEC26NOPBKN-NOPSBEY41-2 | YES | Saddiq Bey | 0.84 | 0.01 | 0.8582 | 0.8557 | Not listed | allowed | STD | 2 |
| 17 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.93 | 0.01 | 0.9483 | 0.9309 | Not listed | allowed | STD | 2 |
| 18 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.92 | 0.02 | 0.9425 | 0.9252 | Not listed | allowed | STD | 2 |
| 19 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.88 | 0.01 | 0.8884 | 0.8853 | Not listed | allowed | STD | 2 |
| 20 | KXNBAPTS-26DEC26CHAATL-ATLNALEXANDERWALKER7-30 | NO | Nickeil Alexander-Walker | 0.83 | 0.01 | 0.8677 | 0.8518 | Not listed | allowed | STD | 2 |

## D26_80_100X

27 legs; stake USD 5.00; target 100.00x; fair multiple from live asks 104.84x; calibrated-model fair multiple 56.02x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | p_cal | Injury | Provenance | CoS-094 | Wave exposure |
|---:|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| 1 | KXNBAREB-26DEC26MEMLAC-LACAGORDON32-8 | NO | Aaron Gordon | 0.81 | 0.02 | 0.8270 | 0.8241 | Not listed | allowed | STD | 2 |
| 2 | KXNBAAST-26DEC26DETCHI-DETIJOESF-2 | YES | Isaiah Joe | 0.81 | 0.01 | 0.8193 | 0.8193 | Not listed | allowed | STD | 2 |
| 3 | KXNBA3PT-26DEC26INDUTA-INDOTOPPIN1-1 | YES | Obi Toppin | 0.81 | 0.01 | 0.8197 | 0.8197 | Not listed | allowed | STD | 2 |
| 4 | KXNBAREB-26DEC26NOPBKN-NOPDQUEEN22-4 | YES | Derik Queen | 0.81 | 0.01 | 0.8475 | 0.8450 | Not listed | allowed | STD | 2 |
| 5 | KXNBAAST-26DEC26PHXDAL-DALSALDAMA34-4 | NO | Santi Aldama | 0.81 | 0.03 | 0.8864 | 0.8534 | Not listed | allowed | STD | 2 |
| 6 | KXNBAAST-26DEC26DETCHI-DETKHUERTERSF-2 | YES | Kevin Huerter | 0.82 | 0.01 | 0.8301 | 0.8301 | Not listed | allowed | STD | 2 |
| 7 | KXNBAPTS-26DEC26INDUTA-INDPSIAKAM43-30 | NO | Pascal Siakam | 0.82 | 0.01 | 0.8391 | 0.8238 | Not listed | allowed | STD | 2 |
| 8 | KXNBAAST-26DEC26MEMLAC-MEMCBOOZER27-2 | YES | Cameron Boozer | 0.84 | 0.02 | 0.9005 | 0.9005 | Not listed | allowed | STD | 2 |
| 9 | KXNBA3PT-26DEC26PORWAS-PORSHENDERSON00-1 | YES | Scoot Henderson | 0.83 | 0.03 | 0.8448 | 0.8448 | Not listed | allowed | STD | 2 |
| 10 | KXNBAREB-26DEC26CHAATL-ATLCKISPERT24-2 | YES | Corey Kispert | 0.83 | 0.01 | 0.8444 | 0.8419 | Not listed | allowed | STD | 2 |
| 11 | KXNBAAST-26DEC26DETCHI-DETDJENKINS24-8 | NO | Daniss Jenkins | 0.83 | 0.01 | 0.9106 | 0.8767 | Not listed | allowed | STD | 2 |
| 12 | KXNBAPTS-26DEC26INDUTA-UTABSENSABAUGH28-20 | NO | Brice Sensabaugh | 0.83 | 0.02 | 0.8638 | 0.8480 | Not listed | allowed | STD | 1 |
| 13 | KXNBAREB-26DEC26TORORL-ORLDBANE3-6 | NO | Desmond Bane | 0.84 | 0.01 | 0.8598 | 0.8568 | Not listed | allowed | STD | 2 |
| 14 | KXNBAAST-26DEC26MEMLAC-LACBMILLER18-4 | NO | Baba Miller | 0.84 | 0.02 | 0.8849 | 0.8519 | Not listed | allowed | STD | 1 |
| 15 | KXNBAREB-26DEC26NOPBKN-NOPSBEY41-2 | YES | Saddiq Bey | 0.84 | 0.01 | 0.8582 | 0.8557 | Not listed | allowed | STD | 2 |
| 16 | KXNBAPTS-26DEC26TORORL-TORCMURRAYBOYLES30-20 | NO | Collin Murray-Boyles | 0.84 | 0.02 | 0.8588 | 0.8431 | Not listed | allowed | STD | 1 |
| 17 | KXNBAREB-26DEC26CHAATL-ATLDDANIELS5-12 | NO | Dyson Daniels | 0.85 | 0.01 | 0.8751 | 0.8720 | Not listed | allowed | STD | 2 |
| 18 | KXNBAREB-26DEC26MEMLAC-LACBINGRAM7-8 | NO | Brandon Ingram | 0.85 | 0.02 | 0.8642 | 0.8611 | Not listed | allowed | STD | 1 |
| 19 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-6 | NO | Keaton Wagler | 0.74 | 0.01 | 0.8341 | 0.8311 | Not listed | allowed | STD | 2 |
| 20 | KXNBAREB-26DEC26TORORL-ORLKPORTER7-6 | NO | Kevin Porter Jr. | 0.86 | 0.01 | 0.8744 | 0.8713 | Not listed | allowed | STD | 1 |
| 21 | KXNBAREB-26DEC26DETCHI-DETPREED7-10 | NO | Paul Reed | 0.85 | 0.02 | 0.8832 | 0.8801 | Not listed | allowed | STD | 2 |
| 22 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-30 | NO | Michael Porter Jr. | 0.92 | 0.02 | 0.9425 | 0.9252 | Not listed | allowed | STD | 2 |
| 23 | KXNBAREB-26DEC26TORORL-ORLWCARTER34-12 | NO | Wendell Carter Jr. | 0.86 | 0.01 | 0.8635 | 0.8605 | Not listed | allowed | STD | 2 |
| 24 | KXNBAREB-26DEC26PHXDAL-DALDGAFFORD21-12 | NO | Daniel Gafford | 0.88 | 0.01 | 0.8884 | 0.8853 | Not listed | allowed | STD | 2 |
| 25 | KXNBAPTS-26DEC26CHAATL-CHARKALKBRENNER11-15 | NO | Ryan Kalkbrenner | 0.90 | 0.01 | 0.9285 | 0.9115 | Not listed | allowed | STD | 1 |
| 26 | KXNHLPTS-26DEC26PITCAR-CARJSTAAL11-2 | NO | Jordan Staal | 0.90 | 0.03 | 0.9184 | 0.9059 | Not listed | allowed | CAPPED_OK | 1 |
| 27 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-25 | NO | Andrew Nembhard | 0.93 | 0.01 | 0.9483 | 0.9309 | Not listed | allowed | STD | 2 |

## D26_80_250X

27 legs; stake USD 5.00; target 250.00x; fair multiple from live asks 248.39x; calibrated-model fair multiple 76.70x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | p_cal | Injury | Provenance | CoS-094 | Wave exposure |
|---:|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| 1 | KXNBA3PT-26DEC26MEMLAC-MEMJGRANT9-1 | YES | Jerami Grant | 0.79 | 0.01 | 0.8254 | 0.8254 | Not listed | allowed | STD | 2 |
| 2 | KXNBAREB-26DEC26CHAATL-ATLKFLEMINGS4-6 | NO | Kingston Flemings | 0.80 | 0.01 | 0.8201 | 0.8172 | Not listed | allowed | STD | 2 |
| 3 | KXNBAPTS-26DEC26INDUTA-UTAJJACKSON20-20 | NO | Jaren Jackson Jr. | 0.81 | 0.03 | 0.8669 | 0.8510 | Not listed | allowed | STD | 2 |
| 4 | KXNBAREB-26DEC26MEMLAC-LACAGORDON32-8 | NO | Aaron Gordon | 0.81 | 0.02 | 0.8270 | 0.8241 | Not listed | allowed | STD | 2 |
| 5 | KXNBAAST-26DEC26DETCHI-DETIJOESF-2 | YES | Isaiah Joe | 0.81 | 0.01 | 0.8193 | 0.8193 | Not listed | allowed | STD | 2 |
| 6 | KXNBAAST-26DEC26INDUTA-UTABSENSABAUGH28-4 | NO | Brice Sensabaugh | 0.81 | 0.02 | 0.9213 | 0.8870 | Not listed | allowed | STD | 2 |
| 7 | KXNBA3PT-26DEC26INDUTA-INDOTOPPIN1-1 | YES | Obi Toppin | 0.81 | 0.01 | 0.8197 | 0.8197 | Not listed | allowed | STD | 2 |
| 8 | KXNBAREB-26DEC26NOPBKN-NOPDQUEEN22-4 | YES | Derik Queen | 0.81 | 0.01 | 0.8475 | 0.8450 | Not listed | allowed | STD | 2 |
| 9 | KXNBAAST-26DEC26PHXDAL-DALSALDAMA34-4 | NO | Santi Aldama | 0.81 | 0.03 | 0.8864 | 0.8534 | Not listed | allowed | STD | 2 |
| 10 | KXNBAAST-26DEC26DETCHI-DETKHUERTERSF-2 | YES | Kevin Huerter | 0.82 | 0.01 | 0.8301 | 0.8301 | Not listed | allowed | STD | 2 |
| 11 | KXNBAPTS-26DEC26INDUTA-INDPSIAKAM43-30 | NO | Pascal Siakam | 0.82 | 0.01 | 0.8391 | 0.8238 | Not listed | allowed | STD | 2 |
| 12 | KXNBAAST-26DEC26MEMLAC-MEMCBOOZER27-2 | YES | Cameron Boozer | 0.84 | 0.02 | 0.9005 | 0.9005 | Not listed | allowed | STD | 2 |
| 13 | KXNBAREB-26DEC26NOPBKN-NOPYMISSI21-4 | YES | Yves Missi | 0.81 | 0.01 | 0.8760 | 0.8734 | Not listed | allowed | STD | 2 |
| 14 | KXNBA3PT-26DEC26PORWAS-PORSHENDERSON00-1 | YES | Scoot Henderson | 0.83 | 0.03 | 0.8448 | 0.8448 | Not listed | allowed | STD | 2 |
| 15 | KXNBAPTS-26DEC26CHAATL-CHABMILLER24-30 | NO | Brandon Miller | 0.83 | 0.01 | 0.8735 | 0.8575 | Not listed | allowed | STD | 2 |
| 16 | KXNBAREB-26DEC26CHAATL-ATLCKISPERT24-2 | YES | Corey Kispert | 0.83 | 0.01 | 0.8444 | 0.8419 | Not listed | allowed | STD | 2 |
| 17 | KXNBAPTS-26DEC26CHAATL-ATLNALEXANDERWALKER7-30 | NO | Nickeil Alexander-Walker | 0.83 | 0.01 | 0.8677 | 0.8518 | Not listed | allowed | STD | 2 |
| 18 | KXNBAAST-26DEC26DETCHI-DETDJENKINS24-8 | NO | Daniss Jenkins | 0.83 | 0.01 | 0.9106 | 0.8767 | Not listed | allowed | STD | 2 |
| 19 | KXNBAREB-26DEC26DETCHI-CHIMBUZELIS14-8 | NO | Matas Buzelis | 0.82 | 0.01 | 0.8691 | 0.8660 | Not listed | allowed | STD | 2 |
| 20 | KXNBAREB-26DEC26DETCHI-CHINCLAXTON9-10 | NO | Nic Claxton | 0.84 | 0.01 | 0.8921 | 0.8890 | Not listed | allowed | STD | 2 |
| 21 | KXNBAAST-26DEC26MEMLAC-LACKSANDERS4-4 | NO | Kobe Sanders | 0.83 | 0.01 | 0.9160 | 0.8819 | Not listed | allowed | STD | 2 |
| 22 | KXNBAREB-26DEC26TORORL-ORLDBANE3-6 | NO | Desmond Bane | 0.84 | 0.01 | 0.8598 | 0.8568 | Not listed | allowed | STD | 2 |
| 23 | KXNBAREB-26DEC26TORORL-TORJWALTER14-6 | NO | Ja'Kobe Walter | 0.84 | 0.01 | 0.8616 | 0.8586 | Not listed | allowed | STD | 2 |
| 24 | KXNBAPTS-26DEC26DETCHI-CHINPOWELL24-30 | NO | Norman Powell | 0.84 | 0.02 | 0.8786 | 0.8625 | Not listed | allowed | STD | 2 |
| 25 | KXNBAREB-26DEC26MEMLAC-LACKWAGLER1-6 | NO | Keaton Wagler | 0.74 | 0.01 | 0.8341 | 0.8311 | Not listed | allowed | STD | 2 |
| 26 | KXNBAPTS-26DEC26PHXDAL-PHXDMURRAY5-20 | NO | Dejounte Murray | 0.79 | 0.04 | 0.8963 | 0.8799 | Not listed | allowed | STD | 2 |
| 27 | KXNBAPTS-26DEC26PORWAS-WASTYOUNG3-25 | NO | Trae Young | 0.78 | 0.01 | 0.8470 | 0.8314 | Not listed | allowed | STD | 2 |

## D26_80_500X

24 legs; stake USD 5.00; target 500.00x; fair multiple from live asks 610.42x; calibrated-model fair multiple 102.84x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | p_cal | Injury | Provenance | CoS-094 | Wave exposure |
|---:|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| 1 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-10 | NO | Ryan Kalkbrenner | 0.70 | 0.01 | 0.8211 | 0.8182 | Not listed | allowed | STD | 2 |
| 2 | KXNBAPTS-26DEC26MEMLAC-LACKWAGLER1-20 | NO | Keaton Wagler | 0.73 | 0.01 | 0.8914 | 0.8751 | Not listed | allowed | STD | 2 |
| 3 | KXNBAAST-26DEC26PHXDAL-PHXDMURRAY5-6 | NO | Dejounte Murray | 0.74 | 0.01 | 0.8395 | 0.8083 | Not listed | allowed | STD | 2 |
| 4 | KXNBAREB-26DEC26PORWAS-PORDCLINGAN23-14 | NO | Donovan Clingan | 0.76 | 0.01 | 0.8251 | 0.8222 | Not listed | allowed | STD | 2 |
| 5 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-10 | NO | Josh Giddey | 0.76 | 0.02 | 0.8594 | 0.8564 | Not listed | allowed | STD | 2 |
| 6 | KXNBA3PT-26DEC26NOPBKN-BKNDWOLF2-1 | YES | Danny Wolf | 0.77 | 0.01 | 0.8032 | 0.8032 | Not listed | allowed | STD | 2 |
| 7 | KXNBAAST-26DEC26NOPBKN-NOPDQUEEN22-4 | NO | Derik Queen | 0.76 | 0.01 | 0.8655 | 0.8333 | Not listed | allowed | STD | 2 |
| 8 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-25 | NO | RJ Barrett | 0.76 | 0.01 | 0.8387 | 0.8233 | Not listed | allowed | STD | 2 |
| 9 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-2 | YES | Tristan da Silva | 0.76 | 0.01 | 0.8161 | 0.8161 | Not listed | allowed | STD | 2 |
| 10 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-10 | NO | Onyeka Okongwu | 0.77 | 0.01 | 0.8181 | 0.8153 | Not listed | allowed | STD | 2 |
| 11 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-12 | NO | Day'Ron Sharpe | 0.78 | 0.02 | 0.8265 | 0.8236 | Not listed | allowed | STD | 2 |
| 12 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-10 | NO | Morez Johnson Jr. | 0.77 | 0.01 | 0.8293 | 0.8264 | Not listed | allowed | STD | 2 |
| 13 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-25 | NO | Immanuel Quickley | 0.77 | 0.01 | 0.8605 | 0.8448 | Not listed | allowed | STD | 2 |
| 14 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-15 | NO | Ja'Kobe Walter | 0.77 | 0.02 | 0.8199 | 0.8048 | Not listed | allowed | STD | 2 |
| 15 | KXNBA3PT-26DEC26DETCHI-DETJCOLLINS20-1 | YES | John Collins | 0.78 | 0.01 | 0.8123 | 0.8123 | Not listed | allowed | STD | 2 |
| 16 | KXNBA3PT-26DEC26INDUTA-INDKOUBRE10-1 | YES | Kelly Oubre Jr. | 0.78 | 0.01 | 0.8020 | 0.8020 | Not listed | allowed | STD | 2 |
| 17 | KXNBAREB-26DEC26INDUTA-INDPSIAKAM43-8 | NO | Pascal Siakam | 0.78 | 0.01 | 0.8050 | 0.8022 | Not listed | allowed | STD | 2 |
| 18 | KXNBA3PT-26DEC26MEMLAC-LACBLOPEZ11-1 | YES | Brook Lopez | 0.77 | 0.01 | 0.8193 | 0.8193 | Not listed | allowed | STD | 2 |
| 19 | KXNBAREB-26DEC26MEMLAC-MEMJWELLS0-2 | YES | Jaylen Wells | 0.78 | 0.02 | 0.8218 | 0.8193 | Not listed | allowed | STD | 2 |
| 20 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-25 | NO | Michael Porter Jr. | 0.78 | 0.02 | 0.8632 | 0.8474 | Not listed | allowed | STD | 2 |
| 21 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-20 | NO | Andrew Nembhard | 0.79 | 0.02 | 0.8601 | 0.8444 | Not listed | allowed | STD | 2 |
| 22 | KXNBAPTS-26DEC26PORWAS-WASADYBANTSA4-25 | NO | AJ Dybantsa | 0.72 | 0.01 | 0.8354 | 0.8201 | Not listed | allowed | STD | 2 |
| 23 | KXNBAREB-26DEC26CHAATL-ATLKFLEMINGS4-6 | NO | Kingston Flemings | 0.80 | 0.01 | 0.8201 | 0.8172 | Not listed | allowed | STD | 2 |
| 24 | KXNBAPTS-26DEC26CHAATL-CHANREID0-25 | NO | Naz Reid | 0.80 | 0.01 | 0.8516 | 0.8360 | Not listed | allowed | STD | 2 |

## D26_80_1000X

27 legs; stake USD 5.00; target 1000.00x; fair multiple from live asks 1238.47x; calibrated-model fair multiple 162.02x; preplacement gate PASS.

| # | Ticker | Side | Player | Side ask | Spread | model_p | p_cal | Injury | Provenance | CoS-094 | Wave exposure |
|---:|---|---|---|---:|---:|---:|---:|---|---|---|---:|
| 1 | KXNBAREB-26DEC26CHAATL-CHARKALKBRENNER11-10 | NO | Ryan Kalkbrenner | 0.70 | 0.01 | 0.8211 | 0.8182 | Not listed | allowed | STD | 2 |
| 2 | KXNBAPTS-26DEC26MEMLAC-LACKWAGLER1-20 | NO | Keaton Wagler | 0.73 | 0.01 | 0.8914 | 0.8751 | Not listed | allowed | STD | 2 |
| 3 | KXNBAAST-26DEC26PHXDAL-PHXDMURRAY5-6 | NO | Dejounte Murray | 0.74 | 0.01 | 0.8395 | 0.8083 | Not listed | allowed | STD | 2 |
| 4 | KXNBAREB-26DEC26PORWAS-PORDCLINGAN23-14 | NO | Donovan Clingan | 0.76 | 0.01 | 0.8251 | 0.8222 | Not listed | allowed | STD | 2 |
| 5 | KXNBAREB-26DEC26DETCHI-CHIJGIDDEY3-10 | NO | Josh Giddey | 0.76 | 0.02 | 0.8594 | 0.8564 | Not listed | allowed | STD | 2 |
| 6 | KXNBA3PT-26DEC26NOPBKN-BKNDWOLF2-1 | YES | Danny Wolf | 0.77 | 0.01 | 0.8032 | 0.8032 | Not listed | allowed | STD | 2 |
| 7 | KXNBAAST-26DEC26NOPBKN-NOPDQUEEN22-4 | NO | Derik Queen | 0.76 | 0.01 | 0.8655 | 0.8333 | Not listed | allowed | STD | 2 |
| 8 | KXNBAPTS-26DEC26TORORL-TORRBARRETT9-25 | NO | RJ Barrett | 0.76 | 0.01 | 0.8387 | 0.8233 | Not listed | allowed | STD | 2 |
| 9 | KXNBA3PT-26DEC26TORORL-ORLTDASILVA23-2 | YES | Tristan da Silva | 0.76 | 0.01 | 0.8161 | 0.8161 | Not listed | allowed | STD | 2 |
| 10 | KXNBAREB-26DEC26CHAATL-ATLOOKONGWU17-10 | NO | Onyeka Okongwu | 0.77 | 0.01 | 0.8181 | 0.8153 | Not listed | allowed | STD | 2 |
| 11 | KXNBAREB-26DEC26NOPBKN-BKNDSHARPE20-12 | NO | Day'Ron Sharpe | 0.78 | 0.02 | 0.8265 | 0.8236 | Not listed | allowed | STD | 2 |
| 12 | KXNBAREB-26DEC26PHXDAL-DALMJOHNSON14-10 | NO | Morez Johnson Jr. | 0.77 | 0.01 | 0.8293 | 0.8264 | Not listed | allowed | STD | 2 |
| 13 | KXNBAPTS-26DEC26TORORL-TORIQUICKLEY5-25 | NO | Immanuel Quickley | 0.77 | 0.01 | 0.8605 | 0.8448 | Not listed | allowed | STD | 2 |
| 14 | KXNBAPTS-26DEC26TORORL-TORJWALTER14-15 | NO | Ja'Kobe Walter | 0.77 | 0.02 | 0.8199 | 0.8048 | Not listed | allowed | STD | 2 |
| 15 | KXNBA3PT-26DEC26DETCHI-DETJCOLLINS20-1 | YES | John Collins | 0.78 | 0.01 | 0.8123 | 0.8123 | Not listed | allowed | STD | 2 |
| 16 | KXNBA3PT-26DEC26INDUTA-INDKOUBRE10-1 | YES | Kelly Oubre Jr. | 0.78 | 0.01 | 0.8020 | 0.8020 | Not listed | allowed | STD | 2 |
| 17 | KXNBAREB-26DEC26INDUTA-INDPSIAKAM43-8 | NO | Pascal Siakam | 0.78 | 0.01 | 0.8050 | 0.8022 | Not listed | allowed | STD | 2 |
| 18 | KXNBA3PT-26DEC26MEMLAC-LACBLOPEZ11-1 | YES | Brook Lopez | 0.77 | 0.01 | 0.8193 | 0.8193 | Not listed | allowed | STD | 2 |
| 19 | KXNBAREB-26DEC26MEMLAC-MEMJWELLS0-2 | YES | Jaylen Wells | 0.78 | 0.02 | 0.8218 | 0.8193 | Not listed | allowed | STD | 2 |
| 20 | KXNBAPTS-26DEC26NOPBKN-NOPMPORTER17-25 | NO | Michael Porter Jr. | 0.78 | 0.02 | 0.8632 | 0.8474 | Not listed | allowed | STD | 2 |
| 21 | KXNBAPTS-26DEC26INDUTA-INDANEMBHARD2-20 | NO | Andrew Nembhard | 0.79 | 0.02 | 0.8601 | 0.8444 | Not listed | allowed | STD | 2 |
| 22 | KXNBAPTS-26DEC26MEMLAC-LACBINGRAM7-25 | NO | Brandon Ingram | 0.79 | 0.02 | 0.9048 | 0.8882 | Not listed | allowed | STD | 2 |
| 23 | KXNBA3PT-26DEC26MEMLAC-MEMJGRANT9-1 | YES | Jerami Grant | 0.79 | 0.01 | 0.8254 | 0.8254 | Not listed | allowed | STD | 2 |
| 24 | KXNBAPTS-26DEC26PORWAS-WASADYBANTSA4-25 | NO | AJ Dybantsa | 0.72 | 0.01 | 0.8354 | 0.8201 | Not listed | allowed | STD | 2 |
| 25 | KXNBAPTS-26DEC26CHAATL-CHANREID0-25 | NO | Naz Reid | 0.80 | 0.01 | 0.8516 | 0.8360 | Not listed | allowed | STD | 2 |
| 26 | KXNBAPTS-26DEC26PORWAS-WASTYOUNG3-25 | NO | Trae Young | 0.78 | 0.01 | 0.8470 | 0.8314 | Not listed | allowed | STD | 2 |
| 27 | KXNBAPTS-26DEC26INDUTA-UTAJJACKSON20-20 | NO | Jaren Jackson Jr. | 0.81 | 0.03 | 0.8669 | 0.8510 | Not listed | allowed | STD | 2 |
