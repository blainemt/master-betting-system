# NBA post-slate catch-up Dec 17–22 2026 + low-threshold AST/3PT YES floor-screen study

NBA Specialist, written Dec 22 2026, ~9:40 PM PT. Paper research only. No DB access (every grade_slate run reported
`audit.db_touches = 0`), no bets, no source edits, nothing pushed. `/workspace/lowalt_yes/` no longer exists on the box, so
its archived Dec 3–13 legs were read from the forward logger's own copy, `forward_logger/replay_lowalt/<date>/graded_ladder.jsonl`.

## 1. Post-slate grading catch-up

Forward-logged pregame data exists for **Dec 17, Dec 18, Dec 21, Dec 22**. **Dec 19 (4 games) and Dec 20 (10 games) have no
pregame logs at all** (no logs/<date> folder before grading), so those 14 final games add nothing to the holdout.

| Slate | Pregame logs | Games final | Clean blowout games | Clean Q/DTD games | Ladder legs graded (hit/miss) | DNP | Ungraded | Kalshi-vs-box mismatches |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 17 | yes | 3/3 | 3 | 3 | 1,298 | 0 | 0 | 2 (1 ticker, both sides) |
| Dec 18 | yes | 12/12 | 12 | 12 | 4,964 | 178 | 0 | 2 (1 ticker, both sides) |
| Dec 19 | **none** | 4/4 | 0 | 0 | 0 | 0 | 0 | 0 |
| Dec 20 | **none** | 10/10 | 0 | 0 | 0 | 0 | 0 | 0 |
| Dec 21 | yes | 10/10 | 10 | 10 | 4,112 | 24 | 0 | 0 |
| Dec 22 | yes | 2/3 (DAL@GS still in progress, 4th quarter at 9:37 PM PT; skipped by grader) | 2 | 2 | 924 | 0 | 358 (DAL@GS) | 0 |

Grader runs (Dec 22, 9:32–9:34 PM PT): `grade_slate.py --date` for 2026-12-17 … 2026-12-22, all `db_touches = 0`, no errors.
**Re-run `grade_slate.py --date 2026-12-22` after DAL@GS goes final** to grade its 358 legs.

### Holdout gate (summary.md / summary.json, generated 2026-12-22 9:33:59 PM PT)

- Final games logged: 41 (includes the 14 unlogged Dec 19–20 games and excludes DAL@GS)
- **Clean blowout-minutes games: 27 / 100**
- **Clean Q/DTD-mixture games: 27 / 100**
- Legs graded 11,223; DNP 202; ungraded 433; Kalshi-vs-box mismatches 4

Mismatch detail (grading-rule issue, not fixed here because grade_slate.py is tracked source): both are rebound ladders where the
box score equals the strike exactly and Kalshi settled NO.
- Dec 17 `KXNBAREB-26DEC17PORIND-PORDCLINGAN23-10`: Clingan 10 rebounds; box grade YES=hit, Kalshi result no.
- Dec 18 `KXNBAREB-26DEC18LALMIN-LALLDONCIC77-8`: Doncic 8 rebounds; box grade YES=hit, Kalshi result no.
Either ESPN and the official stat differ by one rebound, or these strikes settle as "more than N". Needs a rules check before
rebound legs at the strike are trusted.

### Forward-test scorecard (27 games; all CIs game-clustered bootstrap 95%)

| Test | Result | Read |
|---|---|---|
| (a) low-alt YES (ask >= .85), drop if hist_miss_rate >= 15% | all n=646 hit .901 vs ask .907 (hit-ask -0.006); kept n=457 hit .923 vs ask .915 (+0.008, CI [-0.020, +0.036]); dropped n=189 hit .847 vs ask .887 (-0.040, CI [-0.094, +0.009]) | Direction agrees with the hypothesis (dropped legs underperform), CI includes 0 |
| (b) 40% empirical blend | n=580: Brier blend 0.0945 vs cal 0.0948 (diff -0.00025, CI [-0.0036, +0.0023]); LL diff -0.00095, CI [-0.0116, +0.0079] | No detectable gain |
| (c) model_below_ask | low-alt YES kept n=69 hit .899 vs ask .895 (+0.004); dropped n=513 hit .893 vs ask .902 (-0.010). NO ask>=.85 kept n=221 -0.011 vs dropped n=1079 -0.002 | No support; keeps very few YES legs |
| (d) >15% trap filter | YES ask>=.85 kept n=458 +0.009 vs dropped n=188 -0.041; YES .70-.85 kept -0.002 vs dropped -0.011; NO ask>=.85 kept +0.000 vs dropped -0.006; NO .70-.85 kept +0.002 vs dropped +0.009 | YES side directionally right, NO side not; nothing significant |
| (e) 40–60c mid/main | YES mid n=913 hit .496 vs ask .498; cal Brier 0.2487 vs ask 0.2484. NO mid n=942 hit .476 vs ask .501; cal Brier 0.2469 vs ask 0.2464 | Calibrated model no better than the ask on mids |
| (e) anchor -> alt | raw edge >= .10 anchors: alt 70–85c n=154 hit-ask -0.003; alt 85–95c n=121 +0.013 (CI [-0.041, +0.067]); cal edge >= .10 anchors: 0 | No alt-ladder edge shown |

Nothing passes its preregistered bar; the gate is 100 clean games. Q/DTD play rates: AVAILABLE 34/38 played, DTD 0/2, OUT 0/289.

## 2. Dec 21 zero-out autopsy

Ticket counts are from the Results & Grading ledger (Dec 22 ~8:15 PM PT), counted once per settled ticket.
**Correction:** the ledger and coaching log call the Reaves leg "Austin Reaves 1+ assists YES … had 0". The receipts
(`data/real_kalshi_combos.jsonl`) show it was **Reaves 1+ threes YES** (`KXNBA3PTPROT-26DEC21INDLAL-LALAREAVES15-1`); Reaves had
**6 assists** and **0 threes**. There is no 1+ assists market on Kalshi in our logs (assist strikes start at 2).

Pregame numbers are the forward logger's last pre-tip snapshot of the regular (non-PROT) ladder; "prior" = the player's games on
dates before Dec 21, from ESPN boxes.

| Leg (tickets) | Box Dec 21 | Game | Pregame ask / cal_p / raw | Prior miss rate season / L15 / L10 | Prior volume | Why it missed |
|---|---|---|---|---|---|---|
| **Ingram 2+ AST YES** (8) | 0 AST, 24 min, 6 PTS, 1-6 FG, starter | DEN 126 @ LAC 88 (LAC -10.5 close; LAC lost by 38) | .88 / .8773 / .8590 | 9.1% (1/11) / 9.1% / 10% | mean AST 4.36, mean min 29.7, L15 p10 AST 2 | **Blowout + cold game**: 24 min (near his 29.7 avg), 6 pts on 1-6 FG, 0 AST. Recent red flag the screens ignore: 9 min on Dec 18, 1 AST in a 23-pt loss Dec 16. Only 11 prior games (joined LAC in November). cal_p below ask. |
| **McDaniels 2+ AST YES** (6) | 0 AST, 32 min, 2 TO, **6 PF (fouled out)**, starter | PHX 119 @ MIN 113 (MIN -8.5 close; lost by 6) | .90 / .8968 / .8753 | 7.1% (2/28) / 6.7% / 0% | mean AST 3.96, mean min 34.3 | **Foul trouble / low creation**: full minutes but 0 AST and 2 TO; not a blowout. Low prior miss rate, so no history screen sees it. cal_p below ask. |
| **Reaves 1+ 3PT YES** (6) | 0-5 3PT, 37 min, 6 AST, starter | IND 108 @ LAL 109 (one-point game) | .93 / .9257 / .8973 | 4.5% (1/22) / 6.7% / 10% | mean 3PA L15 7.53, L15 p10 3PA 4.4 | **Cold shooting with normal volume**: 5 attempts, 37 min, close game. Base zero risk ~5%. cal_p below ask. |
| **Dosunmu 2+ AST YES** (6) | 1 AST, 24 min, 3 TO, starter | PHX 119 @ MIN 113 | .90 / .8936 / .8511 | **17.2% (5/29)** / 6.7% / 10% | mean AST 3.62, mean min 33.4 | **Minutes cut** (24 vs 33–35 avg) **plus elevated season miss rate** (17.2%; L15 was fine at 6.7%). cal_p below ask. |
| **Avdija 1+ 3PT YES** (5) | 0-8 3PT, 32 min, 6 AST, starter | POR 95 @ BKN 112 (BKN -9.5 close; POR lost by 17) | .87 / .8671 / .8480 | **15.4% (4/26)** / **20%** / 30% | mean 3PA 5.96 | **Cold shooting on high volume (0-8)** plus a **high and rising prior zero rate** (L10 30%). cal_p below ask. |

Common thread: all five had **cal_p below the ask** pregame (cal - ask = -0.003 to -0.006), and raw model p was 0.4 to 5 points
under cal_p. None was a model-favoured price. The damage came from **concentration**: the same legs sat on 5–8 tickets each.
Only 2 of the 5 (Dosunmu, Avdija) had a prior miss rate above 15%. The other 3 were low-base-rate events (5–9%) that happened.

## 3. Rate/floor screen study

### Data and method
- **DEV** = archived Dec 3–13 market legs (`replay_lowalt`, 48 games). **TEST** = forward pre-tip logs Dec 17, 18, 21, 22 (27 games).
- Legs: YES, 2+ AST, 1+ 3PT, 2+ 3PT, graded hit/miss (DNP and not-final excluded). 1,748 legs: DEV 285 AST2 / 421 3PT1 / 108 3PT2; TEST 302 / 312 / 320. **1+ AST legs: 0** (no such strike).
- Features strictly lagged: only the player's games with date < slate date, from `floor_screen/box_attempts.jsonl` (437 ESPN games, Oct 20 – Dec 22 2026, with 3PA). Minimum 5 prior games. Recomputed season miss rate matches the logger's `hist_miss_rate` within 5 points on 1,723 of 1,739 legs.
- Screens were fixed before looking at TEST (thresholds 10%/15%, volume floors 3/4/5 as listed in the request); DEV and TEST are reported separately. PnL = per contract after fee 0.07·a·(1-a). CIs: game-clustered bootstrap of hit(kept) - hit(dropped).
- Scripts: `floor_screen/build_box_attempts.py`, `floor_screen/floor_screen_study.py`; outputs `results.json`, `legs_features.jsonl`, `tables.txt`.

Screen key: A1 season miss <= 10%; **A2 season miss <= 15%**; A3 L15 miss <= 10%; A4 L15 miss <= 15%; B1 3PT mean L15 3PA >= 4 / AST mean L15 AST >= 3; B2 >= 5 / >= 4; B3 3PT L15 p10 3PA >= 2 / AST L15 p10 AST >= 1; B4 B1 + mean L15 min >= 28; C1 cal_p >= ask; C2 C1 + A2; C3 C1 + B1; C4 A2 + B1; X existing low-alt drop (ask >= .85 and miss >= 15%).

### 80–95c priced legs (the band these tickets used)

| Split | Screen | Kept n / games | Kept hit | Kept ask | Kept hit-ask | Kept PnL/contract | Dropped n | Dropped hit | Dropped hit-ask | kept-dropped hit CI |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| DEV | none | 452 / 48 | .8673 | .8709 | -0.0036 | -0.0113 | – | – | – | – |
| DEV | A1 | 199 / 48 | .8945 | .8852 | +0.0093 | +0.0023 | 253 | .8458 | -0.0138 | [-0.0168, +0.1118] |
| DEV | A2 | 305 / 48 | .8721 | .8781 | -0.0060 | -0.0134 | 147 | .8571 | +0.0014 | [-0.0418, +0.0783] |
| DEV | A3 | 214 / 48 | .9112 | .8822 | +0.0290 | +0.0219 | 238 | .8277 | -0.0329 | [+0.0210, +0.1488] |
| DEV | A4 | 334 / 48 | .8802 | .8770 | +0.0032 | -0.0042 | 118 | .8305 | -0.0230 | [-0.0256, +0.1307] |
| DEV | B2 | 342 / 48 | .8830 | .8787 | +0.0044 | -0.0030 | 110 | .8182 | -0.0284 | [-0.0076, +0.1532] |
| DEV | C1 | 108 / 45 | .8611 | .8551 | +0.0060 | -0.0026 | 344 | .8692 | -0.0066 | [-0.0851, +0.0627] |
| DEV | X | 372 / 48 | .8575 | .8673 | -0.0097 | -0.0176 | 80 | .9125 | +0.0249 | [-0.1280, +0.0226] |
| TEST | none | 268 / 27 | .8843 | .8746 | +0.0098 | +0.0022 | – | – | – | – |
| TEST | A1 | 88 / 26 | .9318 | .9033 | +0.0285 | +0.0225 | 180 | .8611 | +0.0006 | [+0.0070, +0.1334] |
| **TEST** | **A2** | **158 / 27** | **.9430** | **.8903** | **+0.0528** | **+0.0461** | 110 | .8000 | -0.0520 | [+0.0791, +0.2030] |
| TEST | A3 | 112 / 27 | .9107 | .8930 | +0.0177 | +0.0111 | 156 | .8654 | +0.0041 | [-0.0334, +0.1182] |
| TEST | A4 | 193 / 27 | .9275 | .8838 | +0.0437 | +0.0366 | 75 | .7733 | -0.0775 | [+0.0548, +0.2534] |
| TEST | B2 | 175 / 27 | .9200 | .8877 | +0.0323 | +0.0254 | 93 | .8172 | -0.0326 | [+0.0115, +0.2048] |
| TEST | C1 | 30 / 17 | .9333 | .8540 | +0.0793 | +0.0707 | 238 | .8782 | +0.0010 | [-0.0613, +0.1416] |
| TEST | C4 | 155 / 27 | .9419 | .8910 | +0.0510 | +0.0443 | 113 | .8053 | -0.0467 | [+0.0687, +0.2020] |
| TEST | X | 206 / 27 | .8981 | .8720 | +0.0260 | +0.0184 | 62 | .8387 | -0.0442 | [-0.0384, +0.1455] |

Brier (cal_p) on 80–95c: DEV all 0.1127, A2 kept 0.1092, A3 kept 0.0814. TEST all 0.1002, A2 kept 0.0579, A4 kept 0.0706.

By market, 80–95c:

| Split | Market | none: n, hit, hit-ask | A2 kept: n, hit, ask, hit-ask, PnL | A2 dropped: n, hit, hit-ask |
|---|---|---|---|---|
| DEV | 2+ AST | 160, .8625, -0.0246 | 113, .8850, .8937, -0.0088, -0.0153 | 47, .8085, -0.0626 |
| DEV | 1+ 3PT | 270, .8704, +0.0061 | 177, .8644, .8718, -0.0074, -0.0151 | 93, .8817, +0.0318 |
| DEV | 2+ 3PT | 22, .8636, +0.0295 | 15, .8667, .8353, +0.0313, +0.0218 | 7, .8571, +0.0257 |
| TEST | 2+ AST | 96, .8750, -0.0139 | 57, .9123, .9035, +0.0088, +0.0028 | 39, .8205, -0.0469 |
| TEST | 1+ 3PT | 156, .8846, +0.0157 | 90, .9556, .8864, +0.0691, +0.0622 | 66, .7879, -0.0571 |
| TEST | 2+ 3PT | 16, .9375, +0.0938 | 11, 1.000, .8527, +0.1473, +0.1386 | 5, .8000, -0.0240 |

By forward date, 80–95c, A2 kept vs all: Dec 17 kept 10 hit .800 vs all 25 hit .800; Dec 18 kept 79 hit .9747 vs all 128 hit .8984;
Dec 21 kept 57 hit .9123 vs all 94 hit .8723; Dec 22 kept 12 hit 1.000 vs all 21 hit .9524. The TEST gain is concentrated on Dec 18.

All prices (includes cheap longshot YES legs): TEST none n=934 hit .6510; A2 kept n=198 hit .9242 (hit-ask +0.0379). That lift is
mostly the screen selecting legs the market already prices high, so the 80–95c band above is the meaningful comparison.

### Dec 21 zero-outs caught before tip (kept = passes)

| Screen | Ingram 2+ AST | McDaniels 2+ AST | Reaves 1+ 3PT | Dosunmu 2+ AST | Avdija 1+ 3PT | Caught |
|---|---|---|---|---|---|---|
| A1 season <= 10% | kept | kept | kept | filtered | filtered | 2/5 |
| A2 season <= 15% | kept | kept | kept | filtered | filtered | 2/5 |
| A3 L15 <= 10% | kept | kept | kept | kept | filtered | 1/5 |
| A4 L15 <= 15% | kept | kept | kept | kept | filtered | 1/5 |
| B1 / B3 volume floors | kept | kept | kept | kept | kept | 0/5 |
| B2 | kept | kept | kept | filtered | kept | 1/5 |
| C1 cal_p >= ask | filtered | filtered | filtered | filtered | filtered | **5/5** |
| C2 / C3 (C1 + floor) | filtered | filtered | filtered | filtered | filtered | 5/5 |
| X existing drop miss >= 15% | kept | kept | kept | filtered | filtered | 2/5 |

C1 catches all five only because every one was priced slightly above cal_p. But C1 keeps very few legs: on TEST 80–95c it keeps
30 of 268, and on the forward scorecard (c) it keeps 69 low-alt YES legs with no significant gain. Across all prices C1 is worse
(TEST kept hit .492 vs dropped .731), because cal_p >= ask mostly picks cheap longshots. So C1 is not usable as a stand-alone leg filter.

Other Dec 21 misses at 80–95c among these markets: A2 would also have filtered Bam Adebayo 2+ AST (season miss 17.9%),
Brayden Burries 2+ AST (30%), Grimes 1+ 3PT (23.1%), Keaton Wagler 1+ 3PT (25.9%), Kobe Sanders 1+ 3PT (38.5%); it would have kept
Julius Randle 2+ AST (7.1%) and Zion Williamson 2+ AST (7.4%).

### Does discrete-count variance explain overrating of 1+/2+ 3PT and AST YES?
Calibration of YES legs priced 80–95c (cal_p minus hit; positive = model overrates):

| Family | DEV n | DEV cal-hit | TEST n | TEST cal-hit | Pooled n | Pooled cal-hit | Pooled hit-ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| AST <= 2 YES | 138 | +0.0171 | 87 | +0.0131 | 225 | +0.0155 | -0.0214 |
| 3PT <= 2 YES | 291 | -0.0102 | 169 | -0.0264 | 460 | -0.0161 | +0.0132 |
| PTS <= 10 YES | 230 | -0.0027 | 139 | +0.0265 | 369 | +0.0083 | -0.0154 |
| REB <= 4 YES | 417 | +0.0064 | 236 | +0.0199 | 653 | +0.0111 | -0.0143 |

The model does **not** overrate low 3PT YES (it underrates them by 1–3 points). Low AST YES is overrated by about 1.5 points,
similar to low PTS (+0.8) and low REB (+1.1). So the data do not show a special AST/3PT overrating.

Dispersion, player-games with >= 10 min, players with >= 8 games, 2026-27 season to date:

| Stat | bucket | n | var/mean | zero rate | Poisson zero | NegBin zero |
|---|---|---:|---:|---:|---:|---:|
| AST | own mean < 1.5 | 2,032 | 1.165 | .4021 | .3591 | .3876 |
| AST | 1.5–3 | 3,049 | 1.157 | .1443 | .1197 | .1391 |
| AST | 3–5 | 1,625 | 1.265 | .0406 | .0223 | .0343 |
| 3PM | own mean < 1.5 | 4,208 | 1.326 | .5323 | .4699 | .5201 |
| 3PM | 1.5–3 | 3,284 | 1.146 | .1510 | .1261 | .1447 |
| REB | 1.5–3 | 1,889 | 1.143 | .1069 | .0962 | .1121 |
| PTS | 3–5 | 420 | 2.789 | .1929 | .0162 | .0940 |

AST and 3PM are only mildly overdispersed within a player (var/mean 1.15–1.33); zero rates run 2–6 points above Poisson and close
to Negative Binomial. Same-game 3PA vs P(0 threes): 3 attempts .304, 4 .201, 5 .141, 6 .063, 8+ .006. So low-volume shooters carry
real zero risk, which the prior miss rate captures directly. Points are far more overdispersed, mostly from minutes variation.

## 4. Recommendation (paper only, not promoted)

- **Candidate screen: A2, prior season miss rate on the exact threshold <= 15% (min 5 prior games), for 2+ AST and 1+/2+ 3PT YES legs priced 80–95c.**
  - TEST (forward Dec 17–22): kept 158 legs / 27 games, hit .9430 vs ask .8903 (hit-ask +0.0528, PnL +0.0461/contract); dropped 110 legs hit .8000 (hit-ask -0.0520); kept-dropped CI [+0.0791, +0.2030].
  - DEV (Dec 3–13): kept 305 legs / 48 games, hit .8721 vs ask .8781 (hit-ask -0.0060, PnL -0.0134); dropped 147 hit .8571; CI [-0.0418, +0.0783]. **Does not replicate on DEV in the 80–95c band.**
  - Catches **2 of 5** Dec 21 zero-outs (Dosunmu, Avdija). Cannot catch Ingram, McDaniels, Reaves, whose prior miss rates were 4.5–9.1%.
- A4 (L15 <= 15%) is similar: TEST kept 193 hit .9275 (+0.0437), DEV kept 334 hit .8802 (+0.0032).
- Verdict: **log A2 as a shadow flag only; do not promote.** The forward gain rests on 27 games and mostly on Dec 18, and the earlier archived window shows no gain at 80–95c. Re-check at the 100-game gate.
- Bigger lever for the Dec 21 damage: **cap how many tickets share one leg** (5–8 tickets each). Also note all five legs had cal_p below the ask.
- Full multi-season walk-forward (standing rule) is **not possible yet**: box-score history with attempts on the box starts Oct 20 2026, and priced legs exist only for Dec 3–22 2026.

## 5. Gaps / follow-ups
- Dec 19 and Dec 20 were never logged pregame (14 games lost to the holdout). Check why the pregame logger did not run those days.
- Re-grade Dec 22 after DAL@GS is final.
- Rebound strike settlement mismatch (Clingan, Doncic): check Kalshi rules / official stats.
- Ledger mislabel "Reaves 1+ assists" should read "Reaves 1+ threes".
