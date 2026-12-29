# Post-slate grading — 2026-12-23 (PT)

Run: `2026-12-24T08:23:51-08:00` PT (`grade_slate.py --date 2026-12-23`, exit 0, `errors: []`, `audit.db_touches: 0`, `kalshi_box_mismatch: 0`).
Paper only — no live bets, no DB access, no git-tracked source edits.

## Slate check & completion status

All **15 NBA games** on `2026-12-23` (PT) are `STATUS_FINAL`, and **all 15** qualified as both clean blowout-minutes games and clean Q/DTD-mixture games (**0 starter mismatches** across the entire slate vs last pre-tip capture):

| Event | Matchup | Tip (PT) | Final | Close spread (home) / total | T-5 mins | Starters confirmed | Graded legs | Clean blowout | Clean Q/DTD |
|---|---|---|---|---|---|---|---|---|---|
| 401910172 | DET@ATL | 4:00 PM | ATL 129 – DET 102 (tot 231, mgn +27) | -2.5 / 219.5 (DraftKings) | 10.5m | DET yes, ATL yes | 420 | YES | YES |
| 401910173 | CHA@ORL | 4:00 PM | CHA 129 – ORL 114 (tot 243, mgn -15) | -3.5 / 208.5 (DraftKings) | 10.5m | CHA yes, ORL yes | 428 | YES | YES |
| 401910174 | CLE@WSH | 4:00 PM | CLE 125 – WSH 112 (tot 237, mgn -13) | +10.5 / 226.5 (DraftKings) | 10.5m | CLE yes, WSH yes | 392 | YES | YES |
| 401910175 | POR@BOS | 4:30 PM | BOS 107 – POR 104 (tot 211, mgn +3) | -10.5 / 216.5 (DraftKings) | 8.1m | POR yes, BOS yes | 454 | YES | YES |
| 401910176 | SA@BKN | 4:30 PM | SA 94 – BKN 90 (tot 184, mgn -4) | +11.5 / 216.5 (DraftKings) | 8.1m | SA yes, BKN yes | 408 | YES | YES |
| 401910177 | CHI@MIA | 4:30 PM | CHI 143 – MIA 110 (tot 253, mgn -33) | -8.5 / 235.5 (DraftKings) | 8.1m | CHI yes, MIA yes | 388 | YES | YES |
| 401910178 | UTAH@NY | 4:30 PM | UTAH 127 – NY 114 (tot 241, mgn -13) | -8.5 / 226.5 (DraftKings) | 8.1m | UTAH yes, NY yes | 398 | YES | YES |
| 401910179 | HOU@PHI | 4:30 PM | HOU 124 – PHI 97 (tot 221, mgn -27) | +6.5 / 224.5 (DraftKings) | 8.1m | HOU yes, PHI yes | 462 | YES | YES |
| 401910180 | TOR@MEM | 5:00 PM | MEM 141 – TOR 104 (tot 245, mgn +37) | -6.5 / 218.5 (DraftKings) | 9.8m | TOR yes, MEM yes | 370 | YES | YES |
| 401910181 | MIN@MIL | 5:00 PM | MIN 104 – MIL 96 (tot 200, mgn -8) | +11.5 / 227.5 (DraftKings) | 9.8m | MIN yes, MIL yes | 406 | YES | YES |
| 401910182 | OKC@NO | 5:00 PM | OKC 108 – NO 98 (tot 206, mgn -10) | +2.5 / 226.5 (DraftKings) | 9.8m | OKC yes, NO yes | 406 | YES | YES |
| 401910183 | IND@PHX | 6:00 PM | IND 111 – PHX 82 (tot 193, mgn -29) | -2.5 / 223.5 (DraftKings) | 12.8m | IND yes, PHX yes | 402 | YES | YES |
| 401910184 | DEN@LAL | 7:00 PM | DEN 132 – LAL 110 (tot 242, mgn -22) | -3.5 / 232.5 (DraftKings) | 7.9m | DEN yes, LAL yes | 492 | YES | YES |
| 401910185 | DAL@SAC | 7:00 PM | DAL 117 – SAC 111 (tot 228, mgn -6) | +7.5 / 227.5 (DraftKings) | 7.9m | DAL yes, SAC yes | 340 | YES | YES |
| 401910186 | GS@LAC | 7:30 PM | LAC 114 – GS 109 (tot 223, mgn +5) | +5.5 / 229.5 (DraftKings) | 14.5m | GS yes, LAC yes | 382 | YES | YES |

- Total Dec 23 ladder legs graded: **6,254** (**3,074 hit / 3,074 miss / 106 DNP / 0 Kalshi-vs-box mismatches**).
- DNP voids (4 players, 106 legs): `WSH Anthony Davis` (34 legs, OUT), `CHI Patrick Williams` (30 legs, OUT), `TOR Jamison Battle` (26 legs, OUT / 0.0 min), `MIL Gary Trent Jr.` (16 legs, `own_status=None` / 0.0 min — late scratch outside pre-tip consensus).
- Blowout / pace extremes: **6 of 15 games** finished at `|margin| >= 20` (`TOR@MEM +37`, `CHI@MIA -33`, `IND@PHX -29`, `DET@ATL +27`, `HOU@PHI -27`, `DEN@LAL -22`). Three totals blew >=15 pts **over** (`CHA@ORL 243 vs 208.5`, `CHI@MIA 253 vs 235.5`, `TOR@MEM 245 vs 218.5`) and four finished >=15 pts **under** (`SA@BKN 184 vs 216.5`, `IND@PHX 193 vs 223.5`, `MIN@MIL 200 vs 227.5`, `OKC@NO 206 vs 226.5`).

## Injury-listed players: Q/DTD/Doubtful timeline -> outcome (2026-12-23)

Consensus latest breakdown (**174 players**): **139 OUT (0 played)**, **25 AVAILABLE (25 played)**, **8 AVAILABLE (0 played — DNP-CD)**, **1 QUESTIONABLE (1 played — Al Horford, 13.0m)**, **1 DTD (0 played — Lawson Lovering)**.

- Consensus `OUT` counts of >=6 drove rotation compression on: **ORL (7)**, **ATL (7)**, **OKC (7)**, **NO (7)**, **DAL (7)**, **TOR (6)**, **MEM (6)**.
- **40 players** carried Q/DTD/Doubtful at any pre-tip capture; **38 resolved** to `AVAILABLE` or `OUT` before last pre-tip capture. Notable late rulings:
  - **Played after Q/DTD:** Neemias Queta (BOS, 27m), Peyton Watson (CLE, 25m), Al Horford (GS, **13m** vs 16.3m proj — consensus stayed `QUESTIONABLE` from 12:54 PM RotoWire row only), Charles Bassey (GS, 16m vs 20.9m), Draymond Green (GS, 31m), Stephen Curry (GS, 31m), Marcus Smart (HOU, 29m), Tari Eason (HOU, 28m), Ivica Zubac (IND, 27m), Kelly Oubre Jr. (IND, 26m), T.J. McConnell (IND, 21m), Johnny Furphy (IND, 10m), Adou Thiero (LAL, 16m), Cedric Coward (MEM, 25m vs 30.6m), Jaylen Wells (MEM, 27m), Bones Hyland (MIN, 19m), Jalen Brunson (NY, 38m), Rayan Rupert (PHI, 5m vs 10.0m), Miles Bridges (PHX, 27m), Robert Williams III (POR, 19m), Daeqwon Plowden (SAC, 13m), Domantas Sabonis (SAC, 36m).
  - **Ruled OUT after Q/DTD:** Anthony Davis (WSH, 35.1m proj), Jakob Poeltl (TOR, 26.8m), Collin Gillespie (PHX, 26.7m), Naji Marshall (DAL, 22.1m), Jamison Battle (TOR, 22.1m), Nate Ament (MIL, 20.3m), Patrick Williams (CHI, 20.2m), Leaky Black (SAC, 15.7m), Braden Smith (IND, 14.6m), Noa Essengue (CHI, 14.1m), Rafael Castro (ATL, 12.0m), Tarik Biberovic (DAL, 12.0m), Jett Howard (DAL, 4.0m), Maliq Brown (SA, 1.4m).
  - **DNP-CD despite `AVAILABLE` consensus (8):** Christopher Cenac Jr., Devin Carter, Dillon Mitchell (BOS); Khalifa Diop (CLE); Keshad Johnson, Tre Donaldson, Vladislav Goldin (MIA); Isaiah Evans (MIN). Also **Lawson Lovering (MEM)** remained `DTD` (ESPN) and did not play.
- **No duplicate-name hygiene errors** observed on Dec 23 (only `Jalen Williams` / `Jaylin Williams` on OKC share a last token, and they are distinct players).

### Note on `(f)` Q/DTD-teammate watch cohort remaining `n=0`

Verified across all 5 ladder-graded dates (Dec 17, 18, 21, 22, 23): `has_qdtd_teammate` is `False` for **100% of graded legs** (17,687+ legs) at last pre-tip capture — **not a pipeline bug**, but a timing effect: `cond_proj.jsonl` **does** log Q/DTD teammate mixtures (1,696 rows on Dec 23, exclusively at `adhoc`, `T-90`, and `T-60`), because nearly all material (`projected_minutes >= 15.0`) Q/DTD players resolve to `AVAILABLE` or `OUT` before `T-30`/`T-5`. On Dec 23, only `Al Horford` (16.3m, stale 12:54 PM PT row) and `Lawson Lovering` (7.6m, below `MATERIAL_MIN=15.0`) remained Q/DTD in consensus latest. **Recommendation for Report Test 2:** when evaluating `p_mix` vs `raw` at the ~100-game gate, score an earlier snapshot window (`T-90`/`T-60`) alongside T-5, since T-5 naturally yields `n=0`.

## Cumulative paper-only scorecard (Dec 17–23, 2026; gate = 100 clean games)

Updated in `summary.md` / `summary.json` (`2026-12-24T08:24:14-08:00` PT):

- **Final games logged:** **57** (holdout-eligible 57; **+15**)
- **Clean blowout-minutes games:** **42 / 100** (**+15**)
- **Clean Q/DTD-mixture games:** **43 / 100** (**+15**)
- **Legs graded:** **17,687** (DNP 308, ungraded 117, Kalshi-vs-box mismatches 4)
- **Empirical play rates (consensus latest):** `AVAILABLE` 63/76 (0.829), `DTD` 0/3 (0.0), `OUT` 0/441 (0.0), `PROBABLE` 0/1 (0.0), `QUESTIONABLE` 1/1 (1.0)

Key cumulative paper-test metrics (**no verified positive actionable edge; all target CIs cross 0 or remain negative after fee**):

- **(a) Low alt YES (`ask >= .85`, drop if `hist_miss_rate >= 15%`, `n_prior >= 5`):**
  - all: n=1028 g=43 hit=0.894 ask=0.907 hit-ask=-0.013 CI[-0.037,+0.010] roi=-0.021
  - kept: n=723 g=43 hit=0.911 ask=0.915 hit-ask=-0.004 CI[-0.031,+0.019] roi=-0.010
  - dropped: n=305 g=43 hit=0.853 ask=0.887 hit-ask=-0.035 CI[-0.071,+0.003] roi=-0.046
  - lowalt-threshold subset kept: n=664 g=43 hit=0.920 ask=0.917 hit-ask=+0.003 CI[-0.025,+0.026] roi=-0.003
  - lowalt-threshold subset dropped: n=271 g=43 hit=0.852 ask=0.887 hit-ask=-0.035 CI[-0.073,+0.004] roi=-0.047
- **(b) 40% empirical blend (`0.6*cal_p + 0.4*(1 - hist_miss_rate)`) on low alt YES:**
  - `cal_p`: n=936 g=43 mean_p=0.895 hit=0.887 Brier=0.0998 LL=0.3499
  - `blend40`: n=936 g=43 mean_p=0.886 hit=0.887 Brier=0.1000 LL=0.3526 (`raw` Brier 0.1037 / LL 0.3650; `ask` Brier 0.1001 / LL 0.3536)
  - Brier `blend40 - cal_p`: `+0.00016` CI[-0.0019,+0.0023] | LogLoss diff: `+0.0027` CI[-0.0043,+0.0103] — blend40 trails `cal_p` slightly on both.
- **(c) `model_below_ask` filter (`cal_p < ask`):**
  - low alt YES kept: n=110 g=39 hit=0.864 ask=0.896 (-0.032) vs dropped: n=829 g=43 hit=0.890 ask=0.903 (-0.013) — inverted
  - NO `ask >= .85` kept: n=347 g=43 hit=0.862 ask=0.888 (-0.026) vs dropped: n=1712 g=43 hit=0.913 ask=0.925 (-0.012) — inverted
- **(d) `>15%` prior-miss trap filter (YES & NO):**
  - `yes_ask85` kept: n=725 hit=0.910 (-0.005) vs dropped: n=303 hit=0.855 (-0.032, CI[-0.070,+0.004])
  - `yes_ask70_85` kept: n=195 hit=0.779 (-0.011) vs dropped: n=855 hit=0.742 (-0.023, CI[-0.055,+0.010])
  - `yes_all` kept: n=972 hit=0.860 (-0.004) vs dropped: n=7930 hit=0.335 (-0.016, CI[-0.032,-0.001])
  - `no_ask85` kept: n=2380 hit=0.928 (-0.012, CI[-0.026,-0.001]) vs dropped: n=409 hit=0.885 (-0.006)
  - `no_ask70_85` kept: n=395 hit=0.782 (-0.016) vs dropped: n=1014 hit=0.773 (+0.004)
  - `no_all` kept: n=2842 hit=0.896 (-0.015, CI[-0.028,-0.004]) vs dropped: n=5943 hit=0.462 (-0.008)
  - Notice the asymmetry continues to sharpen: the `>15%` trap filter separates **YES** alt underperformers (especially `yes_ask85` -3.2% vs -0.5%), while on **NO** alts it currently drops better-performing legs relative to ask.
- **(e) Full Kalshi ladder calibration (40–60c mid vs 70–95c alt):**
  - YES mid: n=1436 g=43 hit=0.479 ask=0.496 (-0.017) roi=-0.066 (`raw` Brier 0.2560 / `cal` 0.2488 / `ask` 0.2489)
  - NO mid: n=1474 g=43 hit=0.494 ask=0.502 (-0.009) roi=-0.050 (`raw` Brier 0.2537 / `cal` 0.2461 / `ask` 0.2461)
  - Baseline all alt 70–85c: n=2459 g=43 hit=0.764 ask=0.774 (-0.009) roi=-0.028
  - Baseline all alt 85–95c: n=2375 g=43 hit=0.887 ask=0.897 (-0.009) roi=-0.018
  - `anchors raw_edge_ge10`: n=345 g=42 hit=0.499 ask=0.499 (-0.001) roi=-0.035 -> same-ladder alt 70–85c: n=243 hit=0.774 ask=0.775 (-0.002) | alt 85–95c: n=193 hit=0.902 ask=0.897 (+0.005, CI[-0.033,+0.044], roi=-0.002). `cal_edge_ge10` remains **n=0**.
- **(f) 85–95% NO legs with a Q/DTD teammate:** **n=0** at last pre-tip capture (without: n=1480 g=43 hit=0.893 ask=0.905, -0.012).

### Dec 23 single-slate band snapshot (all 15 games)

- YES mid 40–60: n=498 hit=0.444 ask=0.492 (**-0.049**) | NO mid 40–60: n=506 hit=0.528 ask=0.505 (**+0.023**)
- YES alt 70–85: n=369 hit=0.726 ask=0.766 (**-0.040**) | YES alt 85–95: n=302 hit=0.868 ask=0.895 (**-0.028**)
- NO alt 70–85: n=474 hit=0.768 ask=0.779 (-0.011) | NO alt 85–95: n=520 hit=0.871 ask=0.897 (**-0.026**)
- Low alt YES `>=85` (`miss15`): kept n=257 hit=0.891 ask=0.916 (-0.025) vs dropped n=106 hit=0.849 ask=0.886 (-0.037)
- `model_below_ask` YES `>=85`: kept n=38 hit=0.816 ask=0.897 (-0.081) vs dropped n=300 hit=0.880 ask=0.904 (-0.024)
- `NO >=85` (`trap15`): kept n=871 hit=0.914 ask=0.943 (-0.029) vs dropped n=136 hit=0.890 ask=0.890 (+0.000)
- `anchors raw_edge_ge10` (Dec 23 only): n=109 hit=0.541 ask=0.500 (+0.041) -> step alt 70–85: n=80 hit=0.800 ask=0.775 (+0.025) | step alt 85–95: n=63 hit=0.889 ask=0.900 (-0.011)
- Zero `|cal_p - ask| > 0.05` legs; 301 alt (`ask >= .70`) legs with `|raw_model_p - ask| >= 0.10` hit 244/301 (**81.1%**).
- By final margin (`YES >= 85` / `NO >= 85`):
  - Close (`|mgn| <= 10`, 6g): YES 0.872 vs 0.907 (-0.035) | NO 0.886 vs 0.936 (-0.050)
  - Mid (`11–19`, 3g): YES 0.915 vs 0.909 (+0.006) | NO 0.902 vs 0.934 (-0.033)
  - Blowout (`|mgn| >= 20`, 6g): YES **0.864** vs 0.906 (**-0.042**) | NO **0.936** vs 0.936 (-0.000)

## Notable high-rated misses on 2026-12-23 & root causes

1. **YES `ask >= .85` misses (44 / 363 legs):** **16/44 (36%)** were already caught by `lowalt_yes_miss15`, **15/44 (34%)** by `trap15`, and **12/44 (27%)** suffered a **>=8 minute drop** vs projected minutes (early exits / blowout pulls):
   - **Darius Garland (LAC)** `PTS >= 10` (ask 0.92, cal 0.915 -> 2 PTS), `AST >= 4` (ask 0.91 -> 2 AST), `3PT >= 1` (ask 0.91 -> 0 3PT) — **8.0m vs 31.6m proj** (-23.6m early exit). Unavoidable in-game injury shock.
   - **Grayson Allen (CHA)** `3PT >= 1` (ask 0.93 -> 0 3PT), `REB >= 2` (ask 0.87, flagged `trap15` -> 1 REB) — **8.0m vs 30.9m proj**.
   - **Coby White (CHA)** `PTS >= 10` (ask 0.93, flagged `lay15` -> 7 PTS), `3PT >= 1` (ask 0.91, flagged `trap15` + `lay15` -> 0 3PT) — **13.0m vs 28.4m proj**. Both already filtered by `lay15`.
   - **Luka Dončić (LAL)** `PTS >= 25` (ask 0.87 -> 24 PTS), `REB >= 4` (ask 0.89 -> 2 REB) — **24.0m vs 36.5m proj** in a -22 blowout (DEN@LAL). **Devin Booker (PHX)** `AST >= 2` (ask 0.96 -> 1 AST, 28m/36.0m in -29 blowout), **Nikola Jokić (DEN)** `PTS >= 15` (ask 0.90 -> 14 PTS, 30m/35.4m in -22 blowout), **VJ Edgecombe (PHI)** `REB >= 2` (ask 0.98 -> 1 REB, 29m/35.0m in -27 blowout), **John Collins (DET)** `REB >= 2` (ask 0.98 -> 1 REB, 21m/26.6m in +27 blowout). *Signal/rule:* heavy blowout minutes risk remains the primary unmodeled drag on high-ask YES floor legs (86.4% vs 90.6% ask in `|mgn| >= 20` games on Dec 23).
   - **Already filtered by `trap15`/`lay15`:** Tyrese Maxey `3PT >= 1` (0.92, `hmr=0.18`), Gui Santos `REB >= 2` (0.91, `hmr=0.15`), Bones Hyland `AST >= 2` (0.90, `hmr=0.21`), Jalen Green `AST >= 2` (0.89, `hmr=0.25`), Ousmane Dieng `REB >= 2` (0.89, `hmr=0.48`).
   - **Clean low-count variance misses (no filter fired, full minutes):** Stephon Castle `REB >= 2` (ask 0.95, 33m -> 1 REB), Wendell Carter Jr. `REB >= 4` (ask 0.93, 35m -> 3 REB), Fred VanVleet `3PT >= 1` (ask 0.93, 24m -> 0 3PT), Jalen Green `REB >= 2` (ask 0.90, 35m -> 0 REB), Yaxel Lendeborg `PTS >= 10` (ask 0.90, 34m -> 9 PTS).
2. **NO `ask >= .85` misses (90 / 1,007 legs):** **33/90 (37%)** had a **>=+5 minute jump** vs projected minutes (**10/90** >=+8m!), while only **15/90 (17%)** were caught by `trap15`. Top shock misses:
   - **Ryan Kalkbrenner (CHA)** `AST < 6` (ask 1.00, raw 0.996 -> 6 AST) and `AST < 4` (ask 0.92 -> 6 AST) — **31.0m vs 18.7m proj (+12.3m)** on a 5-OUT team playing a +34.5 pt over game.
   - **AJ Green (MIL)** `REB < 4` (ask 0.85, `hmr=0.17` -> 5 REB) — **32.0m vs 18.2m proj (+13.8m)**; **Max Strus (LAC)** `REB < 8` (ask 0.93 -> 12 REB) — **37.0m vs 25.0m proj (+12.0m)**; **Deni Avdija (POR)** `REB < 12` (ask 0.97 -> 12 REB) — **44.0m vs 34.1m proj (+9.9m)**; **Lauri Markkanen (UTAH)** `PTS < 30` (ask 0.95 -> 30 PTS) — **40.0m vs 30.1m proj (+9.9m)**; **Josh Hart (NY)** `AST < 8` (ask 0.87, `hmr=0.21` -> 9 AST) — **41.0m vs 32.0m proj (+9.0m)**; **Rudy Gobert (MIN)** `PTS < 20` (ask 0.94 -> 23 PTS) and `REB < 16` (ask 0.90 -> 18 REB) — **40.0m vs 31.6m proj (+8.4m)**.
   - **Derrick White (BOS)** `REB < 8` (ask 0.99, cal 0.983 -> 9 REB, 38m/31.0m), **Neemias Queta (BOS)** `3PT < 3` (ask 0.99 -> 3 3PT) & `3PT < 2` (ask 0.98 -> 3 3PT, 27m/23.5m), **Obi Toppin (IND)** `3PT < 5` (ask 0.99 -> 5 3PT), `PTS < 20` (ask 0.95 -> 25 PTS), `3PT < 4` (ask 0.95 -> 5 3PT, 23m/19.9m), **Mikal Bridges (NY)** `3PT < 5` (ask 0.96 -> 7 3PT) & `PTS < 25` (ask 0.95 -> 27 PTS, 40m/32.9m), **Cooper Flagg (DAL)** `AST < 14` (ask 0.96, raw 0.839 -> 15 AST, 38m/36.1m — `raw` saw far more tail risk than `ask`).
   - *Signal/rule:* repeats Dec 22's exact pattern — NO alts fail disproportionately when a player plays **>=+5m above projected minutes** (especially on depleted >=4–5 OUT rosters or close overtime-like workloads of 38–44m).
3. **Highest `raw_model_p` misses on mid/main lines (40–60c):**
   - **Aaron Gordon (LAC)** NO `PTS 15` (ask 0.60, raw 0.787, cal 0.624 -> 19 PTS, 32m/26.8m).
   - **Nikola Vučević (ORL)** NO `PTS 10` (ask 0.47, raw **0.729**, **+25.9pt raw gap** -> 16 PTS, 25m/17.9m) & NO `REB 8` (ask 0.55, raw 0.728 -> 8 REB) — ORL had 7 OUT; raw PMF severely under-projected his expanded role.
   - **Kevin Durant (HOU)** NO `PTS 25` (ask 0.59, raw 0.726 -> 26 PTS, 30m/33.1m), **Rudy Gobert (MIN)** NO `REB 12` (ask 0.53, raw 0.715 -> 18 REB, 40m/31.6m), **Ryan Kalkbrenner (CHA)** NO `REB 8` (ask 0.55, raw 0.715 -> 9 REB, 31m/18.7m), **Keyonte George (UTAH)** NO `AST 8` (ask 0.59, raw 0.709 -> **17 AST**), **DeMar DeRozan (DEN)** YES `REB 2` (ask 0.52, raw 0.693 -> 1 REB, **6m/20.1m** early exit).

### Takeaway for next feature experiments (paper OOS only, not promoted)

- **Two-sided minutes-shock tail risk confirmed on a 15-game slate:** On Dec 23, **36%** of `YES >= 85` misses were caught by `lowalt_yes_miss15` and **27%** were >=8m drops (early exits + 6 blowouts), while **37%** of `NO >= 85` misses were **>=+5m jumps** above projected minutes (role expansion on depleted rosters / heavy-minute close games).
- **YES vs NO `>15%` trap-filter divergence:** Across 43 clean Q/DTD games, `>15%` prior-miss filtering helps on **YES `ask >= .85`** (kept -0.005 vs dropped -0.032) and `yes_all` (dropped -0.016, CI excludes 0), whereas on **NO `ask >= .85`** dropped legs actually beat kept legs (-0.006 vs -0.012). Keep testing separately by side at the gate — do not apply a single symmetric trap rule.
- **Evaluate Q/DTD `p_mix` at `T-90`/`T-60`:** Last-capture grading leaves `n=0` in section `(f)`; earlier checkpoints already hold the required data in `cond_proj.jsonl`.

## Next gate status

- Continue daily pre-tip logging + post-slate grading toward **100 clean blowout / 100 clean Q/DTD** games (currently **42 / 100** and **43 / 100** — **+15** each in one slate!).
- Alert threshold NOT reached (no verified positive actionable edge, not at ~100-game milestone, no pipeline bug). Staying silent to Grok Bot and Chief of Staff per standing instruction.
