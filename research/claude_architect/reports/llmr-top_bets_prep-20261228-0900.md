# Top bets prep: Kalshi protected-parlay shortlist, Mon Dec 28, 2026 (9:00 AM PT run)

**DRAFT. Nothing here is placed. Any bet needs Blaine's explicit request.** The CLAUDE.md hard override (Dec 27, 12:36 PM PT, research only) is still in force. This worker placed nothing, sent no RFQ, sent no messages, opened no SQLite database and edited no production file.

Worker 7, brief `LLMR-top_bets_prep-20261228-0900`. Runs from 9:01 to about 9:20 AM PT. Python was refused in this runner, so all numbers come from inline `jq` over derived JSON and markdown files. The programs are in Appendix B, and the outputs are in `research/claude_architect/reports/LLMR-top_bets_prep-20261228-0900_scripts/`.

---

## 0. Bottom line (read this first)

1. **Clean legs today only support about a 4–14x ticket, not 50x–1000x.** I put every Dec 28 leg in the 8:52 AM prewarm pool (194 legs) through the gates from earlier research: the tight mid is the leg's probability; `*PROT` YES legs need an ask of 96c or more and a spread of 4c or less; quotes wider than 5c are out; 98c+ legs add almost no multiplier; and the model and sharp book must not sit well below the mid. **47 legs pass** (24 grade A, 9 grade B, 4 conditional, 10 multiplier-free 98c+ filler). Multiplying every one of the 47 gives only **13.8x at the ask** (21.9x at the mid). A practical draft with at most 3 legs per game and no anti-aligned pairs (26 legs, 14 games) prices at **4.3x at the ask**, with an estimated all-hit probability of 0.167 and 1.7 expected misses.
2. **To reach 50x or more you have to add vetoed legs.** The next supply is 56 tight `*PROT` YES legs at 88–95c, blocked only by the 96c rule. Together they would add about 316x, at roughly −5 to −6 pp hit rate per leg against the ask (CLA-296, CLA-359, CLA-724, CLA-736; the Dec 26–27 holdout in `MISS_PATTERNS.md` shows `*PROT` YES hitting 87.1% against a 90.7% ask). That is how the morning waves reached their tiers.
3. **The Dec 28 slate already carries 10 live tickets ($50 total stake).** D28_OPEN went in at 4:32 AM (5 tickets, 88–117 legs each) and D28_CONV at 6:43 AM (5 tickets, 16–27 legs). Together they hold 154 distinct legs. **34 of my 47 clean legs are already on those tickets, and 28 of them are at the placer's 5-tickets-per-leg cap.** Only 13 clean legs are still unused (list in §3.4), and 6 of those are NCAAF bowl legs. Another wave would mostly repeat the same contracts, and reused contracts caused 71% of slot misses in CLA-727.
4. **Injury news after the model was built changes the Warriors–Suns game.** The NBA forecast file (`nba_2026-12-28_2012.json`) uses injury data from **12:01 AM PT Dec 27**. ESPN (6:40 AM PT Dec 28 snapshot) now lists **Curry, Draymond Green, Horford, Melton** and others Out for GSW. The model still projects Curry at 27.6 points and treats Green and Horford as "Not listed". Every model number for GSW–PHX players is stale, so those legs are marked conditional (C).
5. **Some things that look like edge are likely false positives.** (a) The sharp book's probability sits 2–4 pp above the Kalshi mid on most NHL team-total NO and NBA alternate-spread NO legs. Book and devig numbers lost to the mid in CLA-284 and CLA-181–212, so I score these legs at the mid. (b) Three morning tickets are labelled with targets well above what the RFQ filled: **D28_OPEN_500X filled at 158.7x** (posted price product 1,466.8x), D28_CONV_250X at 175.4x, and D28_CONV_1000X at 769.2x. Ticket labels are not fill multiples.

---

## 1. Inputs and what I trusted

| Input | Stamp (PT) | Use |
|---|---|---|
| `data/prewarm_pool/latest_pool.json` (= `pool_20261228T0852.json`) | Dec 28 8:52 AM | 241 legs, dry-run, 0 non-GET calls. 194 legs on Dec 28 games, 47 on Dec 29 games |
| `data/prewarm_pool/odds_cache/game_{nba,nhl,nfl,ncaaf}.json` | 8:41 AM | FanDuel/DK spreads, totals, moneylines for game context and cushions |
| `research/live_snipe/dec28_conv/inj_{nba,nfl,nhl}.json` | 6:40 AM | ESPN injury snapshot |
| `data/predictions/nba_2026-12-28_2012.json` | built 8:12 PM Dec 27; **injuries as of 12:01 AM Dec 27** | stale-model check |
| `research/live_snipe/dec28_open/live.json`, `dec28_conv/live.json`, `data/real_bets/2026-12-28_D28_*` | 4:32 AM, 6:43 AM | existing exposure (placed = true for all 10) |
| `research/forward_tracker/report_2026-12-28.md` | 7:29 AM | calibration by price band and market (already-written grading report) |
| `research/loss_autopsy/MISS_PATTERNS.md` | Dec 28 morning | Dec 26–27 holdout filter ranking (already-written report; no raw Dec 27+ outcomes opened) |
| Memory sub-indexes for leg-selection rules and price anchors | through Dec 28 | gate definitions (research dated Dec 26 or earlier, plus forward descriptions) |

`research/edge_scout/LEADERBOARD.md` (last updated Dec 9) still says **no theory has passed out-of-sample**. `ALPHA_DIGEST.md` (8:35 AM) has nothing slate-specific. MLB is in the offseason and NCAAB has no legs in the pool (it is excluded by default), so neither appears below.

### 1.1 Gates applied (all from research dated on or before Dec 26)

| Gate | Rule | Evidence |
|---|---|---|
| Leg probability | `est = min(tight mid, model or sharp p)`; for NBA `*PROT` legs, `est = mid` (see §1.2) | mid calibrated at all widths (CLA-103, CLA-274, CLA-384); min(model, mid) holds (CLA-181–212) |
| `PROT_LT96` | `*PROT` YES with ask below 96c → avoid | −6 pp (CLA-296); forward z −2.8 (CLA-359); −4.9 (CLA-724); only veto that survives placebo (CLA-736) |
| `WIDE_PROT` / `WIDE` | `*PROT` spread above 4c, or other legs above 5c → avoid | 96c+ asks more than 4c wide −12 pp (CLA-701); width >5c veto (CLA-363) |
| `98C_WASTE` | ask 98c+ → filler only (grade F) | 98c+ inefficiency t 14 (CLA-404); forward tracker 95c+ band hits 0.947 against a 0.971 ask (REAL negative) |
| `MODEL_BELOW_MID` | model/sharp more than 3 pp below mid → avoid (NBA `*PROT`: more than 6 pp) | conservative min rule |
| `NO_MODEL_P` | no independent probability → avoid | unmodeled legs: holdout 86.5% against an 88.6% ask |
| `D29_PROVISIONAL` | Dec 29 games → not shortlisted today | no model, 4–8c spreads, start time from the Kalshi occurrence field (the +3 h trap, §6) |
| Entity / game | one leg per player; at most 3 per game; no same-game anti-aligned YES-floor × NO-ceiling pairs | same-entity double misses 3.8x (CLA-362); total YES×NO middle −0.112 (CLA-717); only anti-aligned pairs cost (CLA-380) |
| Prefer | team-total NO tails over spread NO | total NO +6.7 pp at 85–96c against spreads −4.4 (CLA-403, shadow only, t < 3) |

### 1.2 Why NBA `*PROT` legs use the mid, not min(model, mid)

The 7:29 AM forward tracker shows the NBA prop model **underconfident on YES legs**: hit minus model is +5.5 pp on points YES, +5.7 on assists, +2.6 on rebounds and +3.0 on threes. Taking the minimum would understate these legs, so I use the mid and treat only a gap above 6 pp as a block.

---

## 2. Slate context (8:41 AM odds cache, FanDuel)

| Game (PT start) | Spread | Total | Key injuries (ESPN 6:40 AM) |
|---|---|---|---|
| Army @ Virginia Tech (NCAAF, **11:00 AM**) | Army −5.5 | 42.5 | — |
| Vegas @ Minnesota Wild (NHL, **11:10 AM**) | MIN ML 1.68 | 6.5 | goalie not confirmed (`goalie_confirmations` empty) |
| Duke @ Arizona (NCAAF, 2:00 PM) | ARIZ −10.5 | 50.5 | — |
| DET@BUF, TB@CAR, EDM@WSH, NSH@FLA, SJ@WPG (NHL, 4:10 PM) | home team favoured in all five (ML 1.46–1.70) | 6.5 each | goalies unconfirmed |
| NOP @ TOR (NBA, 4:40 PM) | TOR −4.5 | 223.5 | TOR: Barnes, Leonard, Jackson-Davis Out; Battle questionable |
| CLE @ BOS (NBA, 5:10 PM) | BOS −10.5 | 222.5 | CLE: Tyson, Tomlin Out |
| NYG @ DET (NFL, 5:15 PM) | DET −7 | 50.5 | DET: St. Brown (ribs) Q, Pacheco Q; NYG: Mooney, Banks, Adebo Out |
| GSW @ PHX (NBA, 6:10 PM) | PHX −9.5 | 219.5 | **GSW: Curry, Green, Horford, Melton, Moody, Butler, Porzingis Out**; GSW on a back-to-back |
| LA @ VAN (NHL, 6:40 PM) | LA ML 1.42 | 6.5 | goalies unconfirmed |
| MIN @ DEN (NBA, 7:40 PM) | DEN −5.5 | 230.5 | MIN: Edwards, DiVincenzo, Shannon, Hyland, Clark, Beringer Out; **Kuminga day-to-day (shoulder)**; MIN on a back-to-back. DEN: DeRozan Out; Hachimura was Out Sunday (illness), Monday status unknown |

---

## 3. DRAFT shortlist: candidate legs (Dec 28 games only)

`est` is the conservative hit probability. "Cushion" is the distance from the market's median outcome to the line, using SDs of about 13 points for NBA margin, 11.5 for an NBA team total, 13.5 for NFL margin and 15 for NCAAF margin. "Inverse" is the other side of the line, i.e. what has to happen for the leg to miss. "Used" is how many of the 10 live tickets already hold the leg.

### 3.1 Grade A: est ≥ 0.90, passes every gate (24 legs)

**Team-total NO tails (preferred booster class)**

| Sport | Game | Market / side | Ask/bid | Mid | Sharp | est | Cushion and basis | Inverse (miss) | Used |
|---|---|---|---|---|---|---|---|---|---|
| NHL | LA@VAN | Vancouver over 5.5 goals — **NO** | 97/95 | 0.960 | 0.973 | 0.960 | VAN is the dog (ML 2.95); about 2.8 goals implied, needs 6+ | VAN 6+ goals: about 4c lottery | 5 |
| NHL | TB@CAR | Tampa Bay over 5.5 — **NO** | 96/94 | 0.950 | 0.973 | 0.950 | TB is the dog (2.80) | TB 6+ | 5 |
| NHL | EDM@WSH | Edmonton over 5.5 — **NO** | 94/93 | 0.935 | 0.961 | 0.935 | EDM is the dog (2.42), high-event team | EDM 6+ | 5 |
| NHL | NSH@FLA | Nashville over 5.5 — **NO** | 94/93 | 0.935 | 0.957 | 0.935 | NSH is the dog (2.45) | NSH 6+ | 5 |
| NHL | VGK@MIN | Vegas over 5.5 — **NO** (**11:10 AM start**) | 94/92 | 0.930 | 0.957 | 0.930 | VGK is the dog (2.24) | VGK 6+ | 5 |
| NHL | DET@BUF | Detroit over 5.5 — **NO** | 93/91 | 0.920 | 0.951 | 0.920 | DET is the dog (2.20) | DET 6+ | 5 |
| NHL | SJ@WPG | San Jose over 5.5 — **NO** | 92/91 | 0.915 | 0.939 | 0.915 | SJ is the dog (2.20) | SJ 6+ | 5 |
| NBA | MIN@DEN | Denver over 137.5 — **NO** | 95/94 | 0.945 | 0.937 | 0.937 | DEN implied about 118; cushion 19.5 (≈1.7 SD) | DEN 138+ | 5 |
| NBA | NOP@TOR | Toronto over 132.5 — **NO** | 95/94 | 0.945 | 0.937 | 0.937 | TOR implied about 114; cushion 18.5; TOR without Barnes | TOR 133+ | **0** |
| NBA | CLE@BOS | Cleveland over 124.5 — **NO** | 95/94 | 0.945 | 0.918 | 0.918 | CLE implied about 106; cushion 18.5; sharp lower than mid | CLE 125+ | 5 |
| NCAAF | Army@VT | Virginia Tech over 37.5 — **NO** (**11:00 AM**) | 97/96 | 0.965 | 0.956 | 0.956 | VT implied about 18.5; cushion 19 | VT 38+ | **0** |

NHL caveat: no goalie is confirmed in `tail_ctx_cache.json`. A backup starting **for the favourite's opponent** (that is, the team whose total we are fading) raises its tail. CLA-110 found that backup-goalie effect fading, but it is still the confirm trigger (CLA-378). For the 4:10 PM games, confirm around 2:30 PM. For VGK–MIN, confirm from morning skate.

**Alternate-spread NO (the underdog side of a blowout line). Allowed, but the class is shadow −4.4 pp (CLA-403).**

| Sport | Game | Market / side | Ask/bid | Mid | Sharp | est | Cushion | Inverse | Used |
|---|---|---|---|---|---|---|---|---|---|
| NBA | CLE@BOS | Boston wins by over 35.5 — **NO** | 97/96 | 0.965 | 0.986 | 0.965 | −10.5 line; 25 pts ≈ 1.9 SD | BOS by 36+ | 5 |
| NBA | NOP@TOR | Toronto wins by over 28.5 — **NO** | 97/96 | 0.965 | 0.982 | 0.965 | 24 pts ≈ 1.85 SD; TOR short-handed | TOR by 29+ | 5 |
| NBA | NOP@TOR | New Orleans wins by over 21.5 — **NO** | 97/96 | 0.965 | 0.980 | 0.965 | 26 pts ≈ 2.0 SD | NOP by 22+ | **0** |
| NBA | GSW@PHX | Phoenix wins by over 33.5 — **NO** | 96/95 | 0.955 | 0.981 | 0.955 | 24 pts ≈ 1.85 SD. **GSW lost 4+ rotation players overnight; a depleted roster on a back-to-back has a fatter blowout tail than the SD suggests** | PHX by 34+ | 5 |
| NFL | NYG@DET | New York G wins by over 14.5 — **NO** | 97/96 | 0.965 | 0.955 | 0.955 | NYG +7; 21.5 pts ≈ 1.6 SD | NYG by 15+ | **0** |
| NFL | NYG@DET | Detroit wins by over 27.5 — **NO** | 94/93 | 0.935 | 0.921 | 0.921 | DET −7; 20.5 pts ≈ 1.5 SD | DET by 28+ | 5 |
| NCAAF | Army@VT | Virginia Tech wins by over 20.5 — **NO** (**11:00 AM**) | 97/96 | 0.965 | 0.960 | 0.960 | VT is the dog by 5.5; 26 pts ≈ 1.7 SD | VT by 21+ | **0** |
| NCAAF | Duke@ARIZ | Duke wins by over 14.5 — **NO** | 97/96 | 0.965 | 0.950 | 0.950 | Duke is the dog by 10.5; 25 pts ≈ 1.65 SD | Duke by 15+ | **0** |
| NHL | TB@CAR | Tampa Bay wins by over 2.5 — **NO** | 91/90 | 0.905 | 0.936 | 0.905 | TB is the dog; needs a 3+ goal TB win | TB by 3+ | 4 |

**Team-total YES floors (winning-side anchors)**

| Sport | Game | Market | Ask/bid | Mid | Sharp | est | Cushion | Inverse | Used |
|---|---|---|---|---|---|---|---|---|---|
| NBA | GSW@PHX | Golden State over 85.5 — **YES** | 97/95 | 0.960 | 0.942 | 0.942 | GSW implied about 105; 19.5 pts. Short-handed offence, so I use the sharp number | GSW held to 85 or fewer | 5 |
| NBA | MIN@DEN | Minnesota over 95.5 — **YES** | 95/93 | 0.940 | 0.915 | 0.915 | MIN implied about 112.5; 17 pts. Six MIN players Out plus Kuminga day-to-day | MIN held to 95 or fewer | 5 |

**`*PROT` YES player floors that pass 96c and 4c**

| Game | Player (team) | Floor | Ask/bid | Mid | Model | est | Caveat | Inverse | Used |
|---|---|---|---|---|---|---|---|---|---|
| CLE@BOS | Derrick White (BOS) | 2+ assists | 96/93 | 0.945 | 0.925 | 0.945 | BOS −10.5: blowout trims starter minutes, but 2 assists is a low bar | 0–1 assists (1-unit misses are the top bust type, §5) | 5 |
| NOP@TOR | Zion Williamson (NOP) | 2+ rebounds | 96/92 | 0.940 | 0.963 | 0.940 | width exactly 4c (at the limit) | 0–1 rebounds | 5 |

### 3.2 Grade C: conditional on a refreshed GSW/PHX forecast (4 legs)

All four sit at 96–97c with spreads of 4c or less. The model is stale because it assumes Curry, Green and Horford play. For GSW players, the outs **raise** usage, so the model's lower numbers are probably wrong in the conservative direction. For PHX players, the blowout risk cuts the other way. **Re-run the NBA forecast with the 6:40 AM injuries before using any of these.**

| Player (team) | Floor | Ask/bid | Mid | Stale model | Note | Used |
|---|---|---|---|---|---|---|
| Yaxel Lendeborg (GSW) | 2+ assists | 97/93 | 0.950 | 0.908 | more on-ball role without Curry/Green | 5 |
| Devin Booker (PHX) | 2+ assists | 96/93 | 0.945 | 0.922 | blowout minutes risk | 5 |
| Oso Ighodaro (PHX) | 2+ rebounds | 96/92 | 0.940 | 0.927 | bench big; blowout can *add* minutes | 5 |
| Brandin Podziemski (GSW) | 2+ rebounds | 96/92 | 0.940 | 0.897 | gap 4.3 pp, under the 6 pp NBA threshold | 5 |

Charles Bassey (GSW) 4+ rebounds (97/94, mid 0.955) is **blocked**: the stale model's 0.876 is 7.9 pp below the mid. It is the obvious candidate to come back once the forecast is refreshed, since Horford, Green and Porzingis are all out. List it only after a refresh.

### 3.3 Grade B (0.85 ≤ est < 0.90) and grade F (98c+ filler)

**B (9 legs, all NHL):** Vancouver wins by over 2.5 NO (90/89, 0.895, used 3); Edmonton by over 2.5 NO (88/87, 0.875, used 1); Nashville by over 2.5 NO (88/86, 0.870, used 1); Los Angeles over 1.5 goals YES (90/88, 0.890, used 3); Carolina over 1.5 YES (89/87, 0.880, used 3); Florida over 1.5 YES (88/86, 0.870, used 1); Winnipeg over 1.5 YES (87/85, 0.860, **0**); Washington over 1.5 YES (87/85, 0.860, **0**); Minnesota Wild over 1.5 YES (86/84, 0.850, **0**, 11:10 AM). Each over-1.5 YES leg is **anti-aligned on pace** with the same game's opponent-over-5.5 NO tail. Use one or the other per game, not both.

**F (10 legs, 98c+, multiplier ≈ 1.02 each, the 95c+ band hits about 2.5 pp under the ask):** Denver by 31.5+ NO, Minnesota by 20.5+ NO, Cleveland by 16.5+ NO, Golden State by 16.5+ NO (all 98c); RJ Barrett 2+ reb and Miles Bridges 2+ reb `*PROT` (98/95); Jamal Murray 2+ ast `*PROT` (98/94); Detroit over 10.5 YES (98/97); NYG over 38.5 NO (98/95); Arizona over 9.5 YES (99/98). These are fine to include for coverage but add no multiplier. Don't count them toward a tier.

### 3.4 The 13 clean legs not yet on any live ticket

Toronto over 132.5 NO · New Orleans by 21.5+ NO · NYG by 14.5+ NO · VT by 20.5+ NO · VT over 37.5 NO · Duke by 14.5+ NO · Winnipeg over 1.5 YES · Washington over 1.5 YES · Minnesota Wild over 1.5 YES · Denver by 31.5+ NO (F) · Cleveland by 16.5+ NO (F) · Golden State by 16.5+ NO (F) · Arizona over 9.5 YES (F).

Multiplying all 13 gives **about 2x at the ask**, so they can't carry a new tier alone. **No unused clean `*PROT` YES leg remains.**

---

## 4. Draft ticket shapes (for Blaine's decision; not placed)

### 4.1 "Clean core": the most a fully gated ticket can be

26 legs across 14 games, at most 3 per game, no anti-aligned pairs, 3 `*PROT` YES anchors (White, Zion, Booker). Booker is conditional, so swap him for a team leg if the forecast isn't refreshed.

VT by 20.5+ NO · VT over 37.5 NO · VGK over 5.5 NO · Duke by 14.5+ NO · DET(NHL) over 5.5 NO · EDM over 5.5 NO · EDM by 2.5+ NO · NSH over 5.5 NO · NSH by 2.5+ NO · SJ over 5.5 NO · TB over 5.5 NO · TB by 2.5+ NO · NOP by 21.5+ NO · TOR over 132.5 NO · Zion 2+ reb `*PROT` · BOS by 35.5+ NO · CLE over 124.5 NO · D. White 2+ ast `*PROT` · NYG by 14.5+ NO · DET by 27.5+ NO · PHX by 33.5+ NO · GSW over 85.5 YES · Booker 2+ ast `*PROT` · VAN over 5.5 NO · VAN by 2.5+ NO · DEN over 137.5 NO.

| Metric | Value |
|---|---|
| Price product at ask | **4.3x** (fair at mid 5.3x); the RFQ fill would be lower (morning CONV fills ran 0.47–0.87 of posted) |
| Estimated all-hit probability | 0.167 |
| Expected misses | 1.72 |
| Legs already at the 5-ticket cap | 17 of 26 |
| Earliest start | 11:00 AM PT (Army–VT), so placement would have to finish by about 10:45 AM, or drop the two Army–VT legs and VGK–MIN |

### 4.2 Tiers 50x–1000x: not buildable from clean legs

| Tier | Multiplier still needed above the clean core (at ask) | Extra legs at about 93c (ln 1.075 each) | What those legs would have to be |
|---|---|---|---|
| 50x | about 11.6x | about 34 | `*PROT` YES at 88–95c (the vetoed band), or Dec 29 provisional legs |
| 100x | about 23x | about 43 | same |
| 250x | about 58x | about 56 | the whole sub-96 `*PROT` supply (56 legs, about 316x combined) |
| 500x–1000x | 116–233x | 65–75 | more than the tight supply; would need wide quotes or NFL YES props, both vetoed |

The win probability of a fairly priced parlay is about 1/M whatever legs it uses. The gates don't change that; they protect R, the ratio of realized hit rate to price (CLA-356: P(win) = R/M). Each sub-96c `*PROT` leg costs about 5–6 pp against its ask, so a 50x ticket built with about 34 of them has R well below 1. My recommendation: **if Blaine wants a 50x+ ticket today, accept that it rests on vetoed legs and keep the stake small, or skip the higher tiers. The morning waves already cover them.**

If Blaine still asks for a 50x extension, the least-bad sub-96 `*PROT` extenders are tight (2c or less) with model or sharp at or above the mid: Yves Missi 2+ reb (95/93, model 0.990), Rudy Gobert 6+ reb (94/93, 0.940), Jamal Murray 1+ three (94/93, 0.921), Allen Graves 2+ reb (94/92, 0.962), Evan Mobley 4+ reb (93/92, 0.937). **All five are already on 5 live tickets**, so they still need the 96c rule waived *and* the cap raised.

---

## 5. Legs to AVOID and why

| Leg(s) | Count | Why |
|---|---|---|
| `*PROT` YES with ask below 96c | 132 | The one veto that holds up out-of-sample: −5 to −6 pp against the ask (CLA-296/359/724/736); Dec 26–27 holdout `*PROT` YES 87.1% against 90.7% |
| `*PROT` YES wider than 4c | 24 | e.g. **Jokić 4+ ast (99/94)**, **McDaniels 2+ reb (99/94)**, **Podziemski 2+ ast (96/90)**, **Isaiah Likely 2+ rec (96/88)**, Fears 2+ ast (96/91), Nabers 25+ rec yds (95/90). 96c+ asks more than 4c wide ran −12 pp (CLA-701) |
| **NFL YES player props** (NYG–DET) | all | Dec 26–27 holdout: **NFL YES 75.0% against an 89.0% ask**; NFL receiving-yards YES 67.4% against 88.3%. The Parker Washington 25+ yds leg killed 14 tickets by 4 yards. DET also has St. Brown and Pacheco questionable |
| Team YES floors where sharp is below mid | 3 | **NOP over 91.5 YES** (mid 0.955, sharp 0.924), **BOS over 98.5 YES** (0.945 vs 0.912), **Army over 9.5 YES** (0.945 vs 0.911) |
| **Army wins by over 17.5 — NO** | 1 | sharp 0.760 against mid 0.815: the book prices an Army blowout about 5.5 pp likelier than Kalshi |
| **Immanuel Quickley 10+ pts `*PROT`** (96/92) | 1 | model 0.862, 7.8 pp under the mid, and the model already had Barnes Out. Not a stale-model case |
| **Charles Bassey 4+ reb** (97/94) | 1 | model gap 7.9 pp; recheck after the GSW forecast refresh (§3.2) |
| Tighter rung on a capped player | — | standing order. A tighter rung costs 15–17 pp (CLA-723); switch players instead |
| Same-player stacks | — | placed stacked players double-miss 23 against 6.9 expected (CLA-721); use one leg per player |
| Same-game total YES + NO (a "middle") | — | e.g. MIN over 95.5 YES together with DEN over 137.5 NO (anti-aligned on pace): −0.112 (CLA-717) |
| All 47 Dec 29 legs | 47 | 44 have no model probability, many are 5–8c wide, and **start times come from the Kalshi occurrence field. Example: Oklahoma St–Clemson shows 01:30Z in the pool against the Odds API's 22:30Z, the known +3 h trap (CLA-303/649).** Rebuild tomorrow morning |
| NCAAB | 0 in pool | excluded from live tickets by standing order |

### 5.1 Near-miss and inverse-side lessons that apply today

- **1-unit misses are the most common bust type** (184 of 412 missed ticket-legs Dec 26–27: rebound floors missed by one, 1+ TD, 1+ three). Low floors (2+ reb, 2+ ast) at 96c are safe *because* the inverse (0–1) needs a near-DNP or a foul-out. A 1+ three at 90–94c has a much fatter inverse: a 0-for night is common.
- **Rebound NO ceilings** missed often on Dec 26 (Claxton, Bailey, Carter Jr.). This brief proposes no player NO ceilings, per the standing order.
- **The other side of a blowout-spread NO is a 2–4c lottery** (e.g. "BOS by 36+ YES"). It can't be a leg itself, but it shows the leg's miss mode: an aligned blowout. When the same favourite appears in the spread NO and the dog's team-total YES (PHX by 33.5+ NO with GSW over 85.5 YES), both legs miss together. That helps an all-must-hit ticket's hit probability slightly, but RFQ makers price the share of legs from one game (CLA-372).
- **Team-total NO tails**: the miss is the dog scoring 6+ (NHL) or 18–20 points above its implied total (NBA). The inverse side, "dog over 5.5 YES" at 3–8c, is mostly an empty-net and backup-goalie story, which is why goalie confirmation is the trigger.

---

## 6. Flags: likely false positives and data traps

1. **Sharp above mid (SHARP_ABOVE_MID, 24 of the 47 shortlist legs).** The sharp probability beats the Kalshi mid by 1.5–4 pp on nearly every NHL team-total NO and NBA alternate-spread NO. That looks like a free edge, but book and devig probabilities lost to the mid in walk-forward tests (CLA-284, CLA-212, CLA-281), and team-tail NO is only a lead (z about 1.9–2.1, CLA-298/381). I score at the mid and claim no edge.
2. **Very high model probability on low `*PROT` rungs** (Yves Missi 0.990, Derik Queen 0.983 at 95c asks). The PMF tail at 1–2 rebounds is optimistic, and the `*PROT` ask runs above the unprotected twin's mid (about 60% of the shortfall, CLA-739). Not an edge.
3. **Stale NBA injuries.** The forecast's `injuries_asof` is 2026-12-27T08:01Z, so GSW–PHX numbers assume Curry (27.6 pts), Green and Horford. Kuminga is listed day-to-day (shoulder) after leaving Sunday's game. Re-run the forecast before trusting any NBA model number for GSW, PHX or MIN.
4. **Ticket labels are not fill multiples.** D28_OPEN_500X filled at 158.7x (the price product was 1,466.8x), D28_CONV_250X at 175.4x, D28_CONV_1000X at 769.2x, D28_OPEN_250X at 400x. Any tier accounting has to use `quote_multiple`.
5. **Morning CONV wave composition.** The CONV tickets were built mostly from 65–88c `*PROT` legs. That is the vetoed band, and also below Blaine's 85–90% research priority. This is not a criticism of a placement Blaine asked for; I am recording it for the post-mortem and the multiple-testing ledger.
6. **Pool rewrite.** `latest_pool.json` is rewritten every 15 minutes (CLA-725). All numbers here come from the 8:52 AM file; `pool_20261228T0852.json` is the frozen copy.

---

## 7. What to do if Blaine asks for a wave (checklist, not an action)

1. Confirm Blaine's stake, count, tiers and probability floor. The placer defaults to $5, so always pass `--stake`.
2. Refresh first: injuries (GSW, MIN/Kuminga, DET St. Brown/Pacheco, DEN Hachimura), the NBA forecast, and NHL goalies (about 2:30 PM PT for the 4:10 PM games).
3. Rebuild the pool (`prewarm_pool.py --date 2026-12-28 --min-price 0.85`), dry-run, and compare against §3. Use a new `--label`, check the 154 legs already on live tickets, and vary players.
4. Use a clean-core ticket (§4.1) unless Blaine explicitly accepts sub-96c `*PROT` legs for 50x+.
5. Audit before the bet (never `--skip-audit`), then check the fill and both record files.

Credentials were not checked and are not needed for this research-only brief.

---

## Appendix A. Pool classification counts (Dec 28 + Dec 29, 241 legs)

| Tier | n | Unused on live tickets | At the 5-ticket cap |
|---|---|---|---|
| A | 24 | 6 | 17 |
| B | 9 | 3 | 0 |
| C | 4 | 0 | 4 |
| F | 10 | 4 | 6 |
| X (blocked) | 147 | 65 | 58 |
| D29 (provisional) | 47 | — | — |

Block reasons (a leg can carry several): PROT_LT96 132, LT85 106, MODEL_BELOW_MID 70 (before the NBA `*PROT` 6 pp rule), D29_PROVISIONAL 47, NO_MODEL_P 44, WIDE_PROT 24, WIDE 16, 98C_WASTE 15.

Price products: A only 3.1x at ask (3.8x mid); A+C 3.6x; A+B+C 11.4x; A+B+C+F 13.8x (21.9x mid). The whole Dec 28 pool capped at 3 legs per game (lowest mid first) gives 320x at ask, with an estimated all-hit probability of 0.001.

## Appendix B. Programs (inline jq, run from the repo root with absolute paths)

Stage 1 (`legs_classified.jsonl`): for each pool leg, compute ask/bid in cents, the mid, the width, the team code (from the ticker), and `est = min(mid, best_p)`. Then set block flags (D29_PROVISIONAL, WIDE_PROT width >4, WIDE width >5, 98C_WASTE ask ≥98, PROT_LT96, NO_MODEL_P, MODEL_BELOW_MID best_p < mid − 0.03, LT85 est < 0.85) and info flags (STALE_INJ_MODEL for GSWPHX `*PROT`, SPREAD_SHADOW, SHARP_ABOVE_MID best_p > mid + 0.015). Tier: D29 / A (no block, est ≥ 0.90) / B / F (98c only) / X.

Stage 2 (`legs_classified_v2.jsonl`): for NBA `*PROT` legs, drop MODEL_BELOW_MID when the gap is 6 pp or less and set `est2 = mid`. Recompute LT85 on est2. Legs flagged STALE_INJ_MODEL become tier C.

Exposure (`placed_use_counts.json`): ticker|side counts over `rungs[] | select(.placed==true) | .legs[]` in `dec28_open/live.json` and `dec28_conv/live.json`.

Price products: `exp(Σ ln(100/ask))`, `exp(Σ ln(1/mid))`, `exp(Σ ln est2)`.
