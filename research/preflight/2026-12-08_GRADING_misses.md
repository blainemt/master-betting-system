# Dec 8 2026 grading: missed legs vs pre-flight verdicts (written 2026-12-09 12:54 AM PT)

Leg results: `row_type: leg_grades` rows in data/real_kalshi_combos.jsonl (Results & Grading, latest row per ticket, graded 9:56-10:19 PM PT Dec 8); cross-checked with research/results_grading/preflight_audit_2026-12-08.md (10:25 PM PT final update).
Pre-flight verdicts: research/preflight/2026-12-08_<ticket>.md (BAa-HAa; written ~3:41 PM PT, AFTER those tickets filled) and 2026-12-08_<ticket>_RETRO.md (QBa, FW1-3, FX1-3; run Dec 9 ~12:53 AM PT; current Dec 9 injury/goalie snapshots, so retro only).

'Flagged' = pre-flight verdict CAUTION or DROP. PASS* = passed but some check UNVERIFIED (mostly 'NCAAB: no injury/lineup feed'). NCAAB legs are labelled by game code (e.g. UTRGVTXST = UT Rio Grande Valley @ Texas State).

| Ticket | Leg | Side | Ask | Cal | Outcome | Pre-flight flagged? | Pre-flight verdict/reason |
|---|---|---|---|---|---|---|---|
| BAa | Robert Thomas | no | 0.73 | 0.715 | miss | flagged | UNVERIFIED: opp goalie Scott Wedgewood only 'Likely' (DailyFaceoff); INFO: cal_use 0.715 < floor 0.75; CAUTION: raw model 0.844 vs cal 0.715 (>10 pt shrink) |
| BAa | Seth Jarvis | no | 0.76 | 0.745 | miss | not flagged (PASS) | INFO: cal_use 0.745 < floor 0.75 |
| BAa | EVANBALL: NCAAB Evansville wins by over 5.5 points | no | 0.77 | 0.75 | miss | flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.853 vs cal 0.750 (>10 pt shrink) |
| BAa | SDAKMONT: NCAAB Over 127.5 points | yes | 0.78 | 0.76 | miss | flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.888 vs cal 0.760 (>10 pt shrink) |
| BAa | Mark Stone | no | 0.8 | 0.775 | miss | flagged | CAUTION: raw model 0.886 vs cal 0.775 (>10 pt shrink) |
| BAa | Brady Tkachuk | no | 0.79 | 0.775 | miss | not flagged (PASS) |  |
| BAa | Gabriel Vilardi | no | 0.8 | 0.785 | miss | flagged | CAUTION: points-NO vs weak opp goalie Joseph Woll (sv% 0.889, Confirmed) |
| BAa | UGADUKE: NCAAB Over 141.5 points | yes | 0.81 | 0.79 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BBa | Joel Farabee | no | 0.82 | 0.805 | miss | not flagged (PASS*) | UNVERIFIED: opp goalie Juuse Saros only 'Likely' (DailyFaceoff) |
| BBa | UTRGVTXST: NCAAB Over 125.5 points | yes | 0.82 | 0.8 | miss | flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.914 vs cal 0.800 (>10 pt shrink) |
| BBa | BRYUK: NCAAB Over 128.5 points | yes | 0.86 | 0.802 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BBa | BUCKUMBC: NCAAB Over 122.5 points | yes | 0.88 | 0.86 | miss | not flagged (PASS*) | INFO: game already tipped 42 min ago; NCAAB: no injury/lineup feed |
| BCb | Will Smith | no | 0.8 | 0.795 | miss | not flagged (PASS*) | UNVERIFIED: opp goalie Nikke Kokko only 'Likely' (DailyFaceoff) |
| BCb | Macklin Celebrini | no | 0.82 | 0.805 | miss | not flagged (PASS*) | UNVERIFIED: opp goalie Nikke Kokko only 'Likely' (DailyFaceoff) |
| BCb | BUCKUMBC: NCAAB Over 120.5 points | yes | 0.9 | 0.88 | miss | not flagged (PASS*) | INFO: game already tipped 42 min ago; NCAAB: no injury/lineup feed |
| BCb | JKSTTEX: NCAAB Over 133.5 points | yes | 0.92 | 0.9 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BCb | HAMPWAKE: NCAAB Wake Forest wins by over 41.5 points | no | 0.94 | 0.846 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BCb | Robert Thomas | no | 0.73 | 0.715 | miss | flagged | UNVERIFIED: opp goalie Scott Wedgewood only 'Likely' (DailyFaceoff); INFO: cal_use 0.715 < floor 0.75; CAUTION: raw model 0.844 vs cal 0.715 (>10 pt shrink) |
| BCb | SDAKMONT: NCAAB Over 127.5 points | yes | 0.78 | 0.76 | miss | flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.888 vs cal 0.760 (>10 pt shrink) |
| BCb | Mark Stone | no | 0.79 | 0.775 | miss | flagged | CAUTION: raw model 0.886 vs cal 0.775 (>10 pt shrink) |
| BCb | UGADUKE: NCAAB Over 141.5 points | yes | 0.81 | 0.79 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BCb | UTRGVTXST: NCAAB Over 125.5 points | yes | 0.82 | 0.8 | miss | flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.914 vs cal 0.800 (>10 pt shrink) |
| BFa | Luca Cagnoni | no | 0.58 | 0.555 | miss | flagged | UNVERIFIED: opp goalie Nikke Kokko only 'Likely' (DailyFaceoff); INFO: cal_use 0.555 < floor 0.7; CAUTION: raw model 0.755 vs cal 0.555 (>10 pt shrink) |
| BFa | Jacob Trouba | no | 0.7 | 0.685 | miss | not flagged (PASS*) | UNVERIFIED: opp goalie Nikke Kokko only 'Likely' (DailyFaceoff); INFO: cal_use 0.685 < floor 0.7 |
| BFa | UGADUKE: NCAAB Over 144.5 points | yes | 0.74 | 0.73 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BFa | GBBRAD: NCAAB Green Bay wins by over 5.5 points | no | 0.75 | 0.714 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BFa | UTRGVTXST: NCAAB Over 128.5 points | yes | 0.76 | 0.74 | miss | flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.882 vs cal 0.740 (>10 pt shrink) |
| BFa | COLGSYR: NCAAB Syracuse wins by over 22.5 points | no | 0.8 | 0.78 | miss | flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.948 vs cal 0.780 (>10 pt shrink) |
| BFa | NEOMTTU: NCAAB Over 130.5 points | yes | 0.81 | 0.71 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BFa | BUCKUMBC: NCAAB Over 119.5 points | yes | 0.92 | 0.9 | miss | not flagged (PASS*) | INFO: game already tipped 42 min ago; NCAAB: no injury/lineup feed |
| BFa | COOKUVA: NCAAB Over 141.5 points | yes | 0.78 | 0.757 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BGa | Tyler Toffoli | no | 0.85 | 0.835 | miss | not flagged (PASS*) | UNVERIFIED: opp goalie Nikke Kokko only 'Likely' (DailyFaceoff) |
| BGa | COOKUVA: NCAAB Over 141.5 points | yes | 0.78 | 0.757 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BGa | COLGSYR: NCAAB Syracuse wins by over 22.5 points | no | 0.8 | 0.78 | miss | flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.948 vs cal 0.780 (>10 pt shrink) |
| BGa | BRYUK: NCAAB Over 128.5 points | yes | 0.86 | 0.802 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BGa | BUCKUMBC: NCAAB Over 119.5 points | yes | 0.92 | 0.9 | miss | not flagged (PASS*) | INFO: game already tipped 42 min ago; NCAAB: no injury/lineup feed |
| BGa | JKSTTEX: NCAAB Over 133.5 points | yes | 0.92 | 0.9 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| BGa | HAMPWAKE: NCAAB Wake Forest wins by over 41.5 points | no | 0.94 | 0.846 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CBa | BRYUK: NCAAB Over 121.5 points | yes | 0.94 | 0.907 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CBa | COOKUVA: NCAAB Over 133.5 points | yes | 0.92 | 0.9 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CBa | UTRGVTXST: NCAAB Over 120.5 points | yes | 0.89 | 0.87 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CBa | NEOMTTU: NCAAB Over 121.5 points | yes | 0.94 | 0.86 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CBa | BINGDSU: NCAAB Delaware St. wins by over 12.5 points | no | 0.86 | 0.84 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CBa | JKSTTEX: NCAAB Over 141.5 points | yes | 0.82 | 0.8 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CCa | UTRGVTXST: NCAAB Over 118.5 points | yes | 0.93 | 0.91 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CCa | Porter Martone | no | 0.88 | 0.865 | void | flagged | DROP: ESPN Out: out (already placed: keep, log for Loss Autopsy); CAUTION: market status inactive |
| CCa | HOFCLMB: NCAAB Hofstra wins by over 6.5 points | no | 0.86 | 0.84 | miss | flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.947 vs cal 0.840 (>10 pt shrink) |
| CCa | IUINKSU: NCAAB Over 150.5 points | yes | 0.83 | 0.802 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CCa | NWSTGC: NCAAB Over 133.5 points | yes | 0.77 | 0.75 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CCa | BRYUK: NCAAB Over 121.5 points | yes | 0.94 | 0.907 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CCa | NEOMTTU: NCAAB Over 121.5 points | yes | 0.94 | 0.86 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| CCa | HAMPWAKE: NCAAB Wake Forest wins by over 41.5 points | no | 0.94 | 0.846 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| DAa | BRYUK: NCAAB Over 121.5 points | yes | 0.94 | 0.907 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| DAa | UTRGVTXST: NCAAB Over 120.5 points | yes | 0.89 | 0.87 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| DAa | NEOMTTU: NCAAB Over 121.5 points | yes | 0.94 | 0.86 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| DAa | BINGDSU: NCAAB Delaware St. wins by over 12.5 points | no | 0.86 | 0.84 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| DAa | IUINKSU: NCAAB Over 150.5 points | yes | 0.83 | 0.802 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| DAa | JKSTTEX: NCAAB Over 141.5 points | yes | 0.82 | 0.8 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| DAa | UGADUKE: NCAAB Over 141.5 points | yes | 0.81 | 0.79 | miss | not flagged (PASS*) | NCAAB: no injury/lineup feed |
| HAa | Dylan Harper | yes | 0.92 | 0.895 | miss | flagged | CAUTION: teammates OUT shift role/usage (model p may be stale): SA Harris/Kornet/Quaintance out; CAUTION: NBA YES prop: CLV LOSES to close (-0.56 pts, n=751) |
| HAa | Dylan Harper | yes | 0.9 | 0.876 | miss | flagged | CAUTION: teammates OUT shift role/usage (model p may be stale): SA Harris/Kornet/Quaintance out; CAUTION: NBA YES prop: CLV LOSES to close (-0.56 pts, n=751) |
| HAa | Paul George | yes | 0.91 | 0.876 | miss | flagged | CAUTION: NBA YES prop: CLV LOSES to close (-0.56 pts, n=751) |
| HAa | Victor Olofsson | no | 0.88 | 0.865 | miss | not flagged (PASS) |  |
| HAa | Nick Suzuki | no | 0.74 | 0.725 | miss | not flagged (PASS) |  |
| HAa | Jack Drury | no | 0.73 | 0.715 | miss | not flagged (PASS) |  |
| HAa | Matthew Tkachuk | no | 0.72 | 0.705 | miss | not flagged (PASS) |  |
| QBa | UTRGVTXST: NCAAB Over 116.5 points | yes | 0.93 | 0.91 | miss | RETRO-only: not flagged | NCAAB: no injury/lineup feed |
| QBa | JKSTTEX: NCAAB Over 144.5 points | yes | 0.76 | 0.74 | miss | RETRO-only: not flagged | NCAAB: no injury/lineup feed |
| QBa | PURWIS: NCAAB Over 130.5 points | yes | 0.73 | 0.71 | miss | RETRO-only: not flagged | NCAAB: no injury/lineup feed |
| QBa | USCUSD: NCAAB Over 139.5 points | yes | 0.72 | 0.7 | miss | RETRO-only: not flagged | NCAAB: no injury/lineup feed |
| QBa | IUINKSU: NCAAB Over 160.5 points | yes | 0.63 | 0.61 | miss | RETRO-only: not flagged | NCAAB: no injury/lineup feed |
| QBa | UTSASMU: NCAAB Over 155.5 points | yes | 0.61 | 0.59 | miss | RETRO-only: not flagged | NCAAB: no injury/lineup feed |
| QBa | GBBRAD: NCAAB Bradley wins by over 1.5 points | yes | 0.52 | 0.5 | miss | RETRO-only: flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.614 vs cal 0.500 (>10 pt shrink) |
| QBa | SDAKMONT: NCAAB Over 127.5 points | yes | 0.79 | 0.77 | miss | RETRO-only: flagged | NCAAB: no injury/lineup feed; CAUTION: raw model 0.888 vs cal 0.770 (>10 pt shrink) |
| QBa | NWSTGC: NCAAB Over 133.5 points | yes | 0.77 | 0.75 | miss | RETRO-only: not flagged | NCAAB: no injury/lineup feed |
| FW1 | Devin Vassell: 3+ | no | 0.86 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FW1 | Jacob Melanson: 1+ | no | 0.93 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FW2 | Devin Vassell: 3+ | no | 0.86 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FW3 | Vince Dunn: 1+ | no | 0.85 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FW3 | Devin Vassell: 3+ | no | 0.86 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX1 | Collin Graf: 2+ | no | 0.97 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX1 | Macklin Celebrini: 3+ | no | 0.95 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX1 | Jacob Melanson: 1+ | no | 0.93 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX1 | Over 7.5 goals scored [CHI @ PIT {'PIT': 3, 'CHI': 0} P2 0:00] | no | 0.93 | None | miss | UNMODELED (not checked) | live_ingame leg: no pre-flight model; UNVERIFIED, not a KEEP |
| FX1 | OAKARK: Arkansas wins by over 25.5 points [OAK @ ARK {'ARK': 12, 'OAK': 19} P1 | no | 0.86 | None | miss | UNMODELED (not checked) | live_ingame leg: no pre-flight model; UNVERIFIED, not a KEEP |
| FX1 | Victor Wembanyama: 2+ | yes | 0.82 | None | miss | RETRO-only: flagged | CAUTION: NBA YES prop: CLV LOSES to close (-0.56 pts, n=751); UNVERIFIED: no calibrated p |
| FX2 | Collin Graf: 2+ | no | 0.96 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX2 | Macklin Celebrini: 3+ | no | 0.96 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX2 | Jacob Melanson: 1+ | no | 0.93 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX2 | MEDEP: DePaul wins by over 20.5 points [ME @ DEP ME28-DEP23 P1 0:00; margin - | no | 0.89 | None | miss | UNMODELED (not checked) | live_ingame leg: no pre-flight model; UNVERIFIED, not a KEEP |
| FX2 | Vince Dunn: 1+ | no | 0.85 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX3 | Collin Graf: 2+ | no | 0.96 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX3 | Macklin Celebrini: 3+ | no | 0.96 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |
| FX3 | MEDEP: DePaul wins by over 20.5 points [ME @ DEP ME28-DEP23 P1 0:00; margin - | no | 0.88 | None | miss | UNMODELED (not checked) | live_ingame leg: no pre-flight model; UNVERIFIED, not a KEEP |
| FX3 | Vince Dunn: 1+ | no | 0.85 | None | miss | RETRO-only: not flagged | UNVERIFIED: no calibrated p: market_fallback leg (price-only, no model) |

## Summary
94 missed leg-slots + 1 void (CCa Porter Martone NO, DROP by pre-flight; void is not a miss).

Miss slots by type (all 16 tickets): NCAAB total Over 43; NHL pts NO 17; NCAAB spread 14; NHL goal/assist NO 12; NBA prop 7; NHL total 1.
Pre-flight status of the 94 misses: 18 flagged (CAUTION) in the ~3:41 PM PT after-fill checks of BAa-HAa; 47 not flagged in those checks (41 PASS*, 6 plain PASS); 29 on never-sent tickets (QBa/FW/FX): 3 retro CAUTION, 22 retro not flagged, 4 UNMODELED live_ingame.

Base rates across all leg-slots of the 16 tickets (Results & Grading leg_grades):
- NCAAB total YES (Over): 43 miss / 136 slots = 32% miss. NCAAB total NO (Under): 0 miss / 40.
- NHL pts NO: 17 miss / 65 = 26% miss.
- NCAAB spread NO: 13 / 140 = 9%. NBA YES props: 4 / 29 = 14%. NBA NO props: 3 / 58 = 5%. NHL goal/assist NO: 12 / 87 = 14%.
Repeated NCAAB over-losing games (miss slots): UTRGV@Texas State 7 (all slots, 7 tickets), Bryant@Kentucky 5, Jackson St@Texas 5, Bucknell@UMBC 4, Omaha@Texas Tech 4, Georgia@Duke 4.

Swap audit (REJECT_LOG swapped_out_leg_result): Dabble C/D original slips removed 6 legs: 5 would have missed (Wiggins pts L14.5, Tatum PRA L41.5, NAW pts L19.5, Kispert PRA L12.5, Pritchard pts L13.5); Ejiofor rebounds less 3.5 (1 reb) would have HIT = false swap. Replacement legs: C Josi SOG less 2.5 LOST (Gauthier, Zacha hit); D Neighbours points more 0.5 LOST (Montour, M. Tkachuk hit).

## Blind spots / patterns
1. NCAAB overs are the biggest leak: 43 of 94 misses; Over legs missed 32% of the time vs 0% for NCAAB Unders (0/40). Pre-flight has no NCAAB feed, so these legs were PASS* (UNVERIFIED) unless the raw-vs-cal shrink tripped CAUTION (only 5 NCAAB total misses flagged).
2. NHL points NO: 17 misses, 26% miss rate; 6 were plain PASS (BAa Brady Tkachuk, BAa S. Jarvis, HAa M. Tkachuk, HAa Drury, HAa Suzuki, HAa Olofsson). No pre-flight signal for "skater records a point" risk beyond goalie sv%.
3. Market_fallback legs (FW/FX: price-only, no calibrated p) all read KEEP [PASS*]; 12 NHL goal/assist NO misses there. Gate should treat "no calibrated p" as UNMODELED-like, not KEEP.
4. Live_ingame legs (4 misses) = UNMODELED by CoS-030.
5. Process: all 9 checked tickets were checked after fill; 7 tickets (QBa, FW1-3, FX1-3) were never sent. CoS-030 before-fill gate fixes this only if Bet Placer sends candidates before fill.
6. REJECT_LOG hygiene: two early retro runs appended 46 RETRO rows (unwanted); removed (backup /workspace/pf_work/REJECT_LOG.before_retro_cleanup.jsonl). Code now skips the log for RETRO tags.
