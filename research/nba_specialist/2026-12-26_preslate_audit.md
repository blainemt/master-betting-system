# NBA Pre-Slate Audit — 2026-12-26 (Sat, PT)

**Run:** 12:51–1:05 PM PT (routine "Daily NBA Pre-Slate Audit & Forward Logger").
**Mode:** Paper only. No bets, no DB touches (`audit.db_touches = 0`), no git-tracked source edits, nothing placed or sent.
**Sources:** NBA Official Injury Report 3:45 PM ET edition (**12:45 PM PT**), NBA.com daily lineups, RotoWire, ESPN. Forecast `data/predictions/nba_2026-12-26.json` (generated **12:45:09 PM PT**; versions 19:33 Dec 25, 08:45, 11:15, 12:45 compared). Candidate pool `research/slate_planner/2026-12-26_leg_pool.csv` (built 8:55 AM PT) + today's filled tickets in `data/real_kalshi_combos.jsonl` (read-only).

---

## 1. Slate summary (8 games; 2 already tipped)

| Tip (PT) | Matchup | DK home spread / total | Kalshi 50%-implied | Blowout / script risk |
|---|---|---|---|---|
| 10:00 AM | POR @ WSH | — | — | Tipped before audit |
| 12:30 PM | CHA @ ATL | — | — | Tipped before audit |
| 2:00 PM | IND @ UTAH | UTAH +2.5 / 232.5 | +2.88 / 232.1 | Low; highest total. UTAH Markkanen + Nurkic **Q** (both expected starters) |
| 3:00 PM | NO @ BKN | BKN -1.5 / 223.5 | -1.88 / 223.65 | Low |
| 4:00 PM | TOR @ ORL | ORL -3.5 / 216.5 | -3.88 / 216.25 | Low; both short-handed (TOR no Kawhi/Barnes, Poeltl Q; ORL no Banchero/Franz) |
| 5:00 PM | DET @ CHI | CHI +4.5 / 225.5 | +4.5 / 225.9 | Low-moderate; **DET without Cade + Duren** |
| 5:00 PM | PHX @ DAL | DAL -2.5 / 220.5 | -2.62 / 220.3 | Low; DAL no Kyrie/PJW/Lively |
| 7:30 PM | MEM @ LAC | LAC +9.5 / 221.5 | +9.12 / 221.67 | **High** — LAC without Beal + Garland; MEM -9.5 road fav. Garbage-time risk for both starting units (helps NO, hurts YES/overs) |

**Back-to-backs:** none. None of today's 16 teams played Dec 25 (Christmas slate was SA, NY, MIA, BOS, PHI, LAL, OKC, MIN, DEN, GS) and there were no NBA games Dec 24, so every team is on 2 days' rest.

## 2. Forward pregame logger (12:50 PM PT slot)

`python3 log_pregame.py --date 2026-12-26` → **PASS**: `errors: []`, `db_touches: 0`, 6/8 games in scope (2 tipped excluded by design). Checkpoints: IND@UTAH **T-60**, others adhoc.

| File (`forward_logger/logs/2026-12-26/`) | Rows |
|---|---|
| injuries.jsonl | 158 (91 official PDF rows, all dates) |
| lineups.jsonl | 215 (60 expected starters, 0 confirmed yet) |
| lines.jsonl | 12 (6 DK via ESPN + 6 Kalshi 50%-implied) |
| cond_proj.jsonl | 252 (Q mates: Markkanen, Nurkic, Poeltl, Battle, Gillespie) |
| ladder.jsonl | 2,324 (all raw-modeled; 2,096 calibrated; 458 games in history store) |

Ladder bands: mid_40_60 **392**, alt_70_85 **341**, alt_85_95 **323** (alt_70_95 = 664), alt_95+ 155, other 1,099, no_quote 14. Sides 1,162 YES / 1,162 NO.
Paper flags: low-alt-YES legs **125**, `flag_drop_lowalt_yes_miss15` **36** (MEM@LAC 8, NO@BKN 7, PHX@DAL 7, IND@UTAH 6, TOR@ORL 5, DET@CHI 3) · `cal_p_blend40` 2,096 · `model_below_ask` 1,148 · `flag_trap_miss_gt15` 1,813 · legs with a Q/DTD teammate 534.
Full-ladder gaps: raw vs ask >10 pts on **266** legs (110 raw above, 156 below); **calibrated cal_p vs ask >10 pts: 0**.

**Still needed today:** T-90/T-60/T-30/T-5 loop (`--max-minutes-to-tip 100`) for each remaining tip; `grade_slate.py --date 2026-12-26` after MEM@LAC is final. POR@WSH and CHA@ATL have no pre-tip capture (no morning run today).

## 3. Injuries, lineups and forecast drift

**Official 12:45 PM PT OUT (in-scope teams):** IND Haliburton, Sheppard, Q. Jackson · UTAH Peterson, J. Green, Ingram, Aidoo, Bufkin · NO AJ Johnson, Pierre Jr., Reese, Dia · BKN Traore, Saraf, C. Johnson, Powell · TOR **Kawhi**, **Barnes**, Jackson-Davis, Bradley · ORL **Banchero**, **F. Wagner**, Isaac, Bitadze, Penda, J. Richardson, I. Nelson · DET **Cunningham**, **Duren**, Prince, I. Jones, Harkless, Onyenso · CHI P. Williams, J. Smith · PHX Brooks, M. Williams, Peat · DAL **Kyrie**, P.J. Washington, Lively II, J. Howard · MEM Jerome, Post, GG Jackson, K. Lopez, Saunders · LAC **Beal**, **Garland**, I. Jackson, J. Miller.
**Questionable:** Markkanen, Nurkic (UTAH); Poeltl, Battle (TOR); Gillespie (PHX). **Doubtful:** Tobi Lawal (DAL). **Probable:** Caleb Wilson, Essengue (CHI); Marshall, Biberovic (DAL).
**Source conflicts:** ESPN lists Poeltl, Gillespie, Caleb Wilson, Biberovic as OUT while official says Q/probable — trust official, recheck ~3:45 PM PT report. Forecast 12:45 has **Josh Green Questionable**, official says OUT (no candidate legs on Green).
**Forecast status flips today:** P. Williams DTD→Out (11:15), J. Richardson DTD→Out (11:15), Mathurin + Matkovic Q→cleared (11:15). The 8:55 AM pool predates these.

**Expected starters (NBA.com, none confirmed):** IND Nembhard, Nesmith, Siakam, Slawson, Zubac · UTAH Bailey, George, JJJ, Markkanen (Q), Nurkic (Q) · NO Fears, J. Green, Missi, MPJ, Zion · BKN Mikel Brown Jr., Murphy III, Randle, Sharpe, Wolf · TOR Barrett, Graves, Poeltl (Q), Quickley, Shead · ORL Bane, Carter, da Silva, Suggs, Vucevic · DET Collins, Jenkins, Joe, Robinson, A. Thompson · CHI Buzelis, Claxton, Giddey, Okoro, Powell · PHX Booker, Bridges, Dunn, Maluach, D. Murray · DAL Flagg, Gafford, Morez Johnson Jr., C. Martin, Risacher · MEM Coward, Edey, K. Murray, Spencer, Wells · LAC Gordon, Ingram, Lopez, K. Sanders, Wagler.

**Conditional "if ruled out" (cond_proj, PTS mean base → if out):**
- Markkanen sits: George 19.0→20.5, Bailey 15.6→16.8, Sensabaugh 12.3→13.3, JJJ 12.2→13.2.
- Nurkic sits: George 19.0→19.6, Markkanen 17.3→17.9 (small).
- Poeltl / Battle sit: Barrett 17.1→17.9, Quickley 16.4→17.1, Murray-Boyles 12.5→13.1.
- Gillespie sits: Booker 27.9→29.5, Bridges 15.4→16.3.
22 KEEP legs become WATCH (p_if_mate_out more than 5 pts under ask), mostly UTAH/PHX/TOR NO legs (e.g. George AST 12+/REB 8+/3PT 5+ NO, Booker AST 8+/REB 6+/REB 8+ NO, Bailey PTS 25+ NO). List in appendix.

## 4. Candidate leg audit

**Universe: 460 NBA candidate legs** (all 460 NBA pool legs; 111 of them also sit on today's filled tickets). 360 have a current logger quote; 100 are on tipped games (POR@WSH 48, CHA@ATL 52) → N/A.
**Verdicts:** **KEEP 310 · DROP 47 · SWAP 3 · N/A 100.** DROP reasons: low-alt-YES drop flag 22, current cal under the 80% floor 19, >10-pt gap 6.
No candidate is on an official OUT/Doubtful player.

### >10-pt model-vs-market gaps (10 live legs + 2 tipped)
| Game | Leg | Ask | Raw | Cal (logger) | Cal (pool) | Hist miss (n) | Why | Verdict |
|---|---|---|---|---|---|---|---|---|
| IND@UTAH | Brice Sensabaugh AST 4+ NO (**filled** D26W2_80_250X, D26_80_250X, D26_COS089_20) | .81 | .92 | .82 | .89 | 10% (31) | Bench role (23.5 proj min); Markkanen/Nurkic Q could bump on-ball role; market prices more creation than raw | **DROP** (no qualifying safer rung; already filled) |
| MEM@LAC | Brandon Ingram PTS 25+ NO (**filled** D26_80_1000X, D26_COS089_20) | .79 | .90 | .80 | .89 | 8% (13) | LAC without Beal + Garland → Ingram is the #1 option; market prices the usage bump, model mean 14.7 looks stale vs role. Blowout risk partly offsets | **SWAP** → Ingram PTS 30+ NO @ .93 (raw .96) |
| MEM@LAC | Keaton Wagler PTS 20+ NO (**filled** D26_80_1000X, D26_80_500X) | .73 | .89 | .75 | .88 | 11% (28) | Same Beal/Garland usage vacuum; starter | **SWAP** → Wagler PTS 25+ NO @ .91 (raw .96) |
| MEM@LAC | Brook Lopez REB 8+ NO | .93 | .83 | .92 | .82 | 14% (29) | Raw under market; logger cal agrees with market | DROP (raw gap) |
| MEM@LAC | Cameron Boozer AST 8+ NO | .98 | .87 | .97 | .84 | 11% (18) | 98c ask, no value | DROP |
| PHX@DAL | Dejounte Murray PTS 20+ NO (**filled** D26_80_250X, D26_COS089_20) | .79 | .90 | .80 | .88 | 18% (17) | Brooks OUT, Gillespie Q → more guard usage; small sample (17) | **SWAP** → Murray PTS 25+ NO @ .93 (raw .96, hist miss 0%) |
| NO@BKN | Michael Porter Jr. PTS 10+ YES | .92 | .80 | .90 | .80 | 3% (29) | Model mean 16.3 vs season 19.3; raw under market | DROP (raw gap) |
| TOR@ORL | Immanuel Quickley PTS 10+ YES | .92 | .81 | .91 | .81 | 7% (27) | Kawhi + Barnes OUT; raw under market | DROP (raw gap) |
| DET@CHI | Josh Giddey REB 4+ YES | .91 | .80 | .90 | .80 | 18% (28) | Raw under market + low-alt drop flag | DROP |
| CHA@ATL / POR@WSH | Kalkbrenner REB 10+ NO (filled), S. Henderson 3PT 5+ NO, Trae 3PT 5+ NO | — | — | — | — | — | Tipped | N/A |

**Pattern:** every gap is raw/pool-cal vs ask. The logger's alt-ladder `cal_p` sits within 5 pts of the market on all of them, so these are calibration-layer differences, **not a verified edge**. NO-side raw gaps cluster on players whose usage rises with stars OUT (LAC: Beal/Garland; PHX: Brooks) — same "vacated usage not redistributed" pattern as Dec 25 (Luka/LAL).

### Filled-ticket legs now rated DROP/SWAP (informational; cannot be changed)
25 filled legs: 19 are under the 80% current-cal floor (mostly the D26_80_500X/1000X morning tickets at 73–79c asks), plus **Ivica Zubac REB 6+ YES (10 tickets, ask .92, hist miss 24%, n=25)** and **Kris Murray REB 2+ YES (10 tickets, ask .89)** — both carry the low-alt-YES ≥15% miss drop flag. Zubac and K. Murray are the biggest single-leg concentration risks across today's fills.

Full 460-row table: `audit_2026-12-26/appendix_legs.md`. Scripts: `audit_2026-12-26/{join_candidates,verdicts,summarize,make_appendix}.py` (read-only inputs).

## 5. Action items (for Grok Bot / Slate Planner, no messages sent)
1. Any new wave: skip LAC primary-option NO legs at 73–80c (Ingram 25+, Wagler 20+); use the 30+/25+ rungs if needed.
2. Avoid adding more Zubac REB 6+ YES / K. Murray REB 2+ YES exposure (low-alt drop flag).
3. Recheck Markkanen, Nurkic (1:45 PM deadline), Poeltl/Battle, Gillespie at the ~1:30/3:45 PM PT reports; UTAH/PHX/TOR WATCH legs lose edge if the mate sits.
4. MEM@LAC: high blowout risk. Prefer NO/under on starters over YES/overs.
5. No verified actionable edge (0 calibrated gaps >10 pts) and no urgent injury swap on a live leg, so no agent message was sent.
