# Missed shared legs, signals, and concentration (Correlation Analyst, Dec 8 2026 PT)

Paper analysis from local files only (`ticket_legs.csv`, Forward Tracker log, local ESPN/NHL box scores in `data/raw/nba_box` and `nhl_box`, `data/cbb/games.parquet`). Real tickets exist for slates placed Dec 1–4 and Dec 8 (66 tickets); there are no real tickets placed Dec 5–7, so the leg history here covers games Dec 2–4. Anything not in those files is marked unknown.

## 1. The Dec 3 claim: verified
Each of the six legs missed in every ticket that carried it: McDavid points 3+ NO 13 of 13, the other five 12 of 12.

| Leg | Tickets (all missed) | Model p / calibrated p / price at entry | Actual line | Most likely reason (from data) |
|---|---|---|---|---|
| NHLPTS-26DEC03WSHEDM-EDMCMCDAVID97-3:no | 13 of 13 | 0.877 / 0.745 / 0.76 | pts actual 3 vs line 3+ (no); TOI 23.4 | Ordinary variance: 3 points in 23.4 min TOI (5-game avg 25.3), exactly on the line. Ask drifted .87 -> .75 during the day (market moved toward YES); unknown what news drove it. |
| NBAAST-26DEC03UTAPOR-UTAKGEORGE3-4:yes | 12 of 12 | 0.793 / 0.739 / 0.76 | ast actual 3.0 vs line 4+ (yes); min 40.0 | Ordinary variance: 3 assists in 40 min (projected 35.0), one short of the line. No injury flag (tracker: "Not listed"). |
| NBAPTS-26DEC03UTAPOR-PORSCISSOKO91-5:yes | 12 of 12 | 0.821 / 0.72 / 0.75 | pts actual 2.0 vs line 5+ (yes); min 28.0 | Shooting variance: 2 points in 28 min (projected 27.2), 0 threes; no minutes problem. |
| NBAREB-26DEC03CLECHI-CHIIOKORO35-2:yes | 12 of 12 | 0.829 / 0.749 / 0.77 | reb actual 0.0 vs line 2+ (yes); min 18.0 | Minutes shortfall: 18 min vs projected 27.2 (5-game avg 30.2), 0 rebounds. Cause unknown (final margin 12; this does not establish a blowout effect). Tracker injury field "Not listed". |
| NBAREB-26DEC03CLECHI-CHIPWILLIAMS44-2:yes | 12 of 12 | 0.787 / 0.73 / 0.75 | reb actual 1.0 vs line 2+ (yes); min 14.0 | Low minutes plus one short: 14 min vs projected 19.6 (5-game avg 18.2), 1 rebound vs 2+. Cause of the short minutes unknown. |
| NHLPTS-26DEC03CHINSH-NSHROREILLY90-2:no | 12 of 12 | 0.798 / 0.725 / 0.74 | pts actual 3 vs line 2+ (no); TOI 14.7 | Scoring variance against a low-TOI role: 3 points in 14.7 min TOI (5-game avg 19.8), line was 2+ NO. Why TOI was low is unknown (no lineup data). |

For all six, the raw model p was 3–12 points above the price, but the calibrated p was 1.5–3 points **below** the price (McDavid .745 vs .76, George .739 vs .76, Cissoko .72 vs .75, Okoro .749 vs .77, Williams .73 vs .75, O'Reilly .725 vs .74). Calibrated, none of the six had an edge over its ask.

This is not specific to the six: across the 982 unique ticket legs that have both a calibrated p and an entry price, calibrated p averaged 1.4 points below the ask and was below it for 78% of them; the 790 graded ones hit 0.829 vs 0.831 priced and 0.823 calibrated. Legs on these tickets were priced about fairly, so single legs carry no cushion and any multi-leg stack depends on concentration control.

## 2. Every leg that sank 2+ real tickets (Dec 2–4 games)
`price` = ticket side ask at entry; where a Dec 2 ticket did not log it, the tracker last pre-tip ask is used (marked unknown if neither exists). Reason text is limited to what the files show.

| Leg | Sunk / carried | Model p | Cal p | Price | Stat line | Likely reason |
|---|---|---|---|---|---|---|
| NHLPTS-26DEC03WSHEDM-EDMCMCDAVID97-3:no | 13/13 | 0.877 | 0.745 | 0.76 | pts actual 3 vs line 3+ (no); TOI 23.4 | landed within 1 of the line (actual 3 vs 3.0+) |
| NBAAST-26DEC03UTAPOR-UTAKGEORGE3-4:yes | 12/12 | 0.793 | 0.739 | 0.76 | ast actual 3.0 vs line 4+ (yes); min 40.0 | landed within 1 of the line (actual 3.0 vs 4.0+) |
| NBAPTS-26DEC03UTAPOR-PORSCISSOKO91-5:yes | 12/12 | 0.821 | 0.72 | 0.75 | pts actual 2.0 vs line 5+ (yes); min 28.0 | played normal minutes/TOI: outcome variance |
| NBAREB-26DEC03CLECHI-CHIIOKORO35-2:yes | 12/12 | 0.829 | 0.749 | 0.77 | reb actual 0.0 vs line 2+ (yes); min 18.0 | minutes shortfall (18 vs projected 27.2); cause unknown (final margin 12.0) |
| NBAREB-26DEC03CLECHI-CHIPWILLIAMS44-2:yes | 12/12 | 0.787 | 0.73 | 0.75 | reb actual 1.0 vs line 2+ (yes); min 14.0 | landed within 1 of the line (actual 1.0 vs 2.0+) |
| NHLPTS-26DEC03CHINSH-NSHROREILLY90-2:no | 12/12 | 0.798 | 0.725 | 0.74 | pts actual 3 vs line 2+ (no); TOI 14.7 | landed within 1 of the line (actual 3 vs 2.0+); low TOI (14.7 vs 5-game avg 19.8); cause unknown |
| NBAREB-26DEC03UTAPOR-UTAABAILEY19-8:no | 8/8 | 0.801 | 0.785 | 0.8 | reb actual 8.0 vs line 8+ (no); min 38.0 | landed within 1 of the line (actual 8.0 vs 8.0+) |
| NHLPTS-26DEC03CHINSH-NSHMBOURQUE22-2:no | 6/6 | 0.898 | 0.865 | 0.88 | pts actual 2 vs line 2+ (no); TOI 14.5 | landed within 1 of the line (actual 2 vs 2.0+) |
| NHLPTS-26DEC03DALSEA-SEAVDUNN29-2:no | 6/6 | 0.919 | 0.865 | 0.88 | pts actual 2 vs line 2+ (no); TOI 21.1 | landed within 1 of the line (actual 2 vs 2.0+) |
| NCAAMBGAME-26DEC03UCSBCSB-UCSB:yes | 5/5 | 0.876 | 0.8 | 0.8 | UCSB 67.0 @ CSUB 72.0 (total 139.0); leg ml yes  | game result vs line, drivers not examined |
| NCAAMBTOTAL-26DEC04HARVDUKE-130:yes | 4/4 | 0.724 | 0.71 | 0.78 | HARV 46.0 @ DUKE 78.0 (total 124.0); leg total yes 129.5 | total 124.0 vs line 129.5: under landed; pace/score drivers not examined |
| NCAAMBTOTAL-26DEC04HAWLMU-123:yes | 4/4 | 0.934 | 0.907 | 0.94 | HAW 61.0 @ LMU 56.0 (total 117.0); leg total yes 122.5 | total 117.0 vs line 122.5: under landed; pace/score drivers not examined |
| NCAAMBTOTAL-26DEC04KSUHALL-134:yes | 4/4 | 0.839 | 0.75 | 0.77 | KSU 57.0 @ HALL 72.0 (total 129.0); leg total yes 133.5 | total 129.0 vs line 133.5: under landed; pace/score drivers not examined |
| NCAAMBTOTAL-26DEC04SHUMRST-131:yes | 4/4 | 0.855 | 0.78 | 0.8 | SHU 63.0 @ MRST 54.0 (total 117.0); leg total yes 130.5 | total 117.0 vs line 130.5: under landed; pace/score drivers not examined |
| NCAAMBTOTAL-26DEC04TNSTGRAM-145:yes | 4/4 | 0.814 | 0.71 | 0.73 | GRAM 56.0 @ TNST 64.0 (total 120.0); leg total yes 144.5 | total 120.0 vs line 144.5: under landed; pace/score drivers not examined |
| NCAAMBTOTAL-26DEC04WAGHP-127:yes | 4/4 | 0.849 | 0.76 | 0.78 | WAG 46.0 @ HPU 79.0 (total 125.0); leg total yes 126.5 | total 125.0 vs line 126.5: under landed; pace/score drivers not examined |
| NHLPTS-26DEC03WSHEDM-WSHCHUTSON44-2:no | 4/4 | 0.887 | 0.805 | 0.82 | pts actual 2 vs line 2+ (no); TOI 24.1 | landed within 1 of the line (actual 2 vs 2.0+) |
| NBAAST-26DEC02BKNOKC-OKCBSTIRTZ14-2:yes | 3/3 | 0.571 | 0.561 | unknown | ast actual 1.0 vs line 2+ (yes); min 20.0 | landed within 1 of the line (actual 1.0 vs 2.0+) |
| NBAAST-26DEC02LALNOP-LALWKESSLER14-2:yes | 3/3 | 0.617 | 0.53 | unknown | ast actual 0.0 vs line 2+ (yes); min 32.0 | played normal minutes/TOI: outcome variance |
| NBAAST-26DEC02MEMDET-DETPREED7-2:yes | 3/3 | 0.591 | 0.599 | unknown | ast actual 1.0 vs line 2+ (yes); min 25.0 | landed within 1 of the line (actual 1.0 vs 2.0+) |
| NBAAST-26DEC02ORLDAL-DALDGAFFORD21-2:yes | 3/3 | 0.605 | 0.54 | unknown | ast actual 0.0 vs line 2+ (yes); min 33.0 | played normal minutes/TOI: outcome variance |
| NBAAST-26DEC02CHABOS-BOSNQUETA88-2:yes | 2/2 | 0.592 | 0.555 | unknown | ast actual 0.0 vs line 2+ (yes); min 24.0 | played normal minutes/TOI: outcome variance |
| NCAAMBSPREAD-26DEC04SHUMRST-SHU8:no | 2/2 | 0.85 | 0.77 | 0.79 | SHU 63.0 @ MRST 54.0 (total 117.0); leg spread no 7.5 | game result vs line, drivers not examined |
| NCAAMBTOTAL-26DEC03SDAKUNF-148:yes | 2/2 | 0.859 | 0.82 | 0.82 | SDAK 78.0 @ UNF 67.0 (total 145.0); leg total yes 147.5 | total 145.0 vs line 147.5: under landed; pace/score drivers not examined |
| NHLPTS-26DEC04CHISTL-STLJSNUGGERUD21-2:no | 2/2 | 0.816 | 0.705 | 0.72 | pts actual 3 vs line 2+ (no); TOI 18.7 | landed within 1 of the line (actual 3 vs 2.0+) |
| NHLPTS-26DEC04SJNYI-NYIMBARZAL13-2:no | 2/2 | 0.835 | 0.695 | 0.71 | pts actual 2 vs line 2+ (no); TOI 16.9 | landed within 1 of the line (actual 2 vs 2.0+) |
| NHLPTS-26DEC04SJNYI-SJLCAGNONI42-1:no | 2/2 | 0.822 | 0.605 | 0.62 | pts actual 1 vs line 1+ (no); TOI 17.7 | landed within 1 of the line (actual 1 vs 1.0+) |

Patterns visible in the table: (a) every missed NHL points NO leg finished exactly on the line or one above it (McDavid, O'Reilly, Bourque, Dunn, Hutson, Snuggerud, Barzal, Cagnoni) with TOI from 14.5 to 24.1 minutes: outcome variance on thin margins, no pre-game signal identified; (b) six NCAAB total-over legs on Dec 4 (4 tickets each) all finished under their lines; across the whole Dec 4 slate the tracker's NCAAB total-YES legs hit 62 of 96 (0.646) vs 0.853 calibrated, a slate-wide same-direction miss; (c) four Dec 2 NBA assists YES legs at 2+ with model ~.57–.62 (calibrated .53–.60) missed together on 3 tickets, all with 0–1 assists in 20–33 min.

## 3. Pre-game signals tested on the other graded legs
Unit: unique graded NBA/NHL prop legs with tracker snapshots (3,209 legs). Metric: excess = actual hit rate minus the leg's calibrated p (negative = signal catches overrated legs). CIs resample games. Chronological split: fit Dec 2–4, test Dec 5–7. The Dec 3 case sits inside "fit".

| Signal (flag) | Split | Flagged n / games | Excess hit vs cal_p (95% CI) |
|---|---|---|---|
| C_recent5_side_rate<=0.4 | fit Dec2-4 | 79 / 27 | 0.033 (-0.047 to 0.107) |
| C_recent5_side_rate<=0.4 | test Dec5-7 | 119 / 27 | -0.134 (-0.234 to -0.015) |
| C2_recent5_side_rate<=0.2 | fit Dec2-4 | 11 / 9 | -0.1 (-0.405 to 0.158) |
| C2_recent5_side_rate<=0.2 | test Dec5-7 | 30 / 11 | -0.388 (-0.48 to -0.139) |
| D_NBA_YES_proj_min<28 | fit Dec2-4 | 91 / 5 | -0.062 (-0.125 to -0.015) |
| D_NBA_YES_proj_min<28 | test Dec5-7 | 235 / 13 | -0.034 (-0.093 to 0.019) |
| B_ask_fell>=0.04_since_first_snap | fit Dec2-4 | 290 / 21 | -0.037 (-0.09 to 0.022) |
| B_ask_fell>=0.04_since_first_snap | test Dec5-7 | 446 / 35 | 0.019 (-0.019 to 0.057) |
| A_model_minus_ask>=0.05 | fit Dec2-4 | 139 / 20 | -0.021 (-0.104 to 0.053) |
| A_model_minus_ask>=0.05 | test Dec5-7 | 294 / 34 | -0.003 (-0.077 to 0.07) |

Verdicts:
- Raw model p minus ask >= 0.05 and ask fell >= 0.04 since the first snapshot fired on several of the six legs, but across all other legs they show no excess misses (about 0.00 to -0.04 with CIs covering 0, OOS +0.02/-0.00): they fit this one slate, not a pattern. Do not use as filters.
- Last-5-games side rate <= 0.4 (player cleared our side in at most 2 of 5): fit +0.03 (not negative), test -0.13 [-0.23, -0.02], n 119 in 27 games; <= 0.2 test -0.39 on n = 30. Direction is inconsistent between fit and test, so it is a candidate for forward testing only. **It flagged none of the six** (their last-5 side rates were 0.6–1.0), so it would not have changed Dec 3.
- NBA YES legs with projected minutes < 28: excess -0.06 (fit, 5 games) and -0.03 (test, 13 games, CI covers 0). Weak and from few games; it flags Cissoko, Williams and Okoro but not George or McDavid.
- Net: no pre-game signal tested explains the six misses or reliably predicts misses elsewhere. Unknowns: lineup/rotation news, NHL projected TOI (tracker has none), opponent defense, and line-move cause were not available in the files.

## 4. Shared-leg concentration
`effective tickets` = n^2 / sum_ij (|legs_i ∩ legs_j| / min(|legs_i|,|legs_j|)); identical tickets count as 1.

| Placed | Tickets | Distinct legs | Mean legs/ticket | Max tickets on one leg | Effective tickets | Max tickets killed by one miss |
|---|---|---|---|---|---|---|
| 2026-12-01 | 3 | 31 | 10.3 | 1 | 3.0 | 1 |
| 2026-12-02 | 18 | 371 | 23.1 | 3 | 12.9 | 3 |
| 2026-12-03 | 30 | 390 | 28.1 | 13 | 5.11 | 13 |
| 2026-12-04 | 7 | 97 | 28.3 | 4 | 2.14 | 4 |
| 2026-12-08 | 8 | 190 | 39.2 | 3 | 3.94 | 0 |

Dec 3 detail (30 tickets, all settled and lost): 16 tickets carried at least one of the six legs (11 carried all six, 1 carried three, 4 carried one); 14 carried none of the six and still lost to other misses; 26 of 30 had at least one miss outside the six. Only four tickets lost solely because of the six legs (PBa, QAa, RDa, RHa; 19–21 legs each, every other leg graded as a hit, posted multiples 132.9x, 144.3x, 146.0x, 168.1x; actual fill multiples may differ).

Calibration check on the reused legs: Dec 3 legs on 6+ tickets hit 31 of 40 vs 32.3 expected from calibrated p; legs on 2+ tickets hit 93 of 105 vs 87.1 expected; all 709 tracker legs that day hit 0.817 vs 0.829 calibrated. The legs were not worse than priced; what made the day costly is that nine of the 40 reused legs missed, each in 6–13 tickets.

### Proposed cap
**At most 3 tickets per distinct leg per slate** (about 10% of a 30-ticket day). If the distinct-leg pool runs out, build fewer tickets or shorter tickets rather than reuse (the Dec 8 log records `REUSE=1: distinct-leg pool exhausted`). Simulation on the real Dec 1–8 tickets, keeping tickets in placement order and dropping any that would exceed the cap:

| Day | Tickets placed | Kept at cap 3 | Effective tickets actual -> capped | Kept at cap 4 | Effective capped |
|---|---|---|---|---|---|
| 2026-12-01 | 3 | 3 | 3.0 -> 3.0 | 3 | 3.0 |
| 2026-12-02 | 18 | 18 | 12.9 -> 12.9 | 18 | 12.9 |
| 2026-12-03 | 30 | 17 | 5.1 -> 11.2 | 19 | 9.8 |
| 2026-12-04 | 7 | 6 | 2.1 -> 2.4 | 7 | 2.1 |
| 2026-12-08 | 8 | 8 | 3.9 -> 3.9 | 8 | 3.9 |

On Dec 3 a cap of 3 keeps 17 of 30 tickets and raises effective tickets from 5.1 to 11.2; the worst single miss would kill 3 tickets instead of 13. A tiered cap by calibrated p (3 below .85, 5 for .85–.95, 8 at .95+) gives the same Dec 1–8 result. Limits: this is a drop-tickets simulation, a real builder would substitute legs; Dec 2 and Dec 8 were already at or below 3 per leg.

## Data caveats
- Box-score matching by jersey and name matched 2,719 of 3,521 tracker prop legs (the rest have no box in the local files or no unique match); 19 matches contradicted the graded result and were discarded; all six Dec 3 legs match their graded result.
- Tracker `injury` is the NBA forecast status ("Not listed" for all six NBA legs); no NHL lineup, goalie or TOI projection exists in the tracker (`proj_min` is empty for NHL).
- 58 settled tickets over about 5 slates: too small to say anything about edge.
