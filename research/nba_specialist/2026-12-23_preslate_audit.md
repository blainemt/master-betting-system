# NBA Pre-Slate Audit — 2026-12-23 (Wed, PT)

**Run:** 12:54 PM PT (`2026-12-23T12:54:15-08:00`, routine "Daily NBA Pre-Slate Audit & Forward Logger").  
**Mode:** Paper only — no live bets, no DB touches (`audit.db_touches = 0`), no git-tracked source edits.  
**Official injury source:** NBA Official Injury Report `Injury-Report_2026-12-23_03_45PM.pdf` (3:45 PM ET / **12:45 PM PT**, 152 rows) + NBA.com daily lineups (`2026-12-23T15:45:33` ET) + RotoWire + ESPN.

---

## 1. Slate Summary (15 Games, 4:00 PM – 7:30 PM PT)

Yesterday's (Dec 22 PT) 3-game slate was `TOR@WSH`, `DET@OKC`, and `DAL@GS`, putting **6 teams on the 2nd night of a back-to-back** today: **DET, WSH, TOR, OKC, DAL, GS**.

| Tip (PT) | Matchup | DK Spread (Home) / Total | Kalshi-Implied 50% | B2B | Blowout / Game-Script Risk |
|---|---|---|---|---|---|
| 4:00 PM | CHA@ORL | ORL -3.5 / 208.5 | -3.79 / 208.7 | — | Low total (208.5); ORL missing 7 (Banchero, Franz, Bitadze) |
| 4:00 PM | CLE@WSH | WSH +8.5 / 224.5 | +8.88 / 224.5 | **WSH** | **Moderate blowout (8.5)**; AD Q on B2B |
| 4:00 PM | DET@ATL | ATL -2.5 / 219.5 | -2.38 / 219.3 | **DET** | Both skeleton rosters (ATL 6 OUT, DET 5 OUT incl. Cade/Duren) |
| 4:30 PM | CHI@MIA | MIA -8.5 / 236.5 | -8.88 / 236.3 | — | **Moderate blowout (8.5)**; highest total on slate (236.5) |
| 4:30 PM | HOU@PHI | PHI +5.5 / 224.5 | +5.40 / 226.2 | — | PHI missing Embiid + LeBron (massive usage/frontcourt shift) |
| 4:30 PM | POR@BOS | BOS -10.5 / 215.5 | -10.00 / 217.3 | — | **HIGH BLOWOUT (-10.5)**; POR missing Morant, Lillard, Sharpe |
| 4:30 PM | SA@BKN | BKN +11.5 / 215.5 | +11.12 / 215.5 | — | **HIGH BLOWOUT (-11.5)**; SA starter garbage-time risk (Wemby) |
| 4:30 PM | UTAH@NY | NY -6.5 / 224.5 | -6.38 / 224.1 | — | Brunson Q (36.2m); UTAH 5 OUT |
| 5:00 PM | MIN@MIL | MIL +11.5 / 226.5 | +11.38 / 226.8 | — | **HIGH BLOWOUT (-11.5)**; MIL missing Herro, Turner, Jaquez |
| 5:00 PM | OKC@NO | NO +2.5 / 226.5 | +2.28 / 226.2 | **OKC** | Dual skeleton rosters (**OKC 7 OUT, NO 7 OUT incl. Zion**) |
| 5:00 PM | TOR@MEM | MEM -6.5 / 218.5 | -6.72 / 218.8 | **TOR** | TOR missing Kawhi/Barnes, Poeltl Q; MEM 5 OUT, Coward/Wells Q |
| 6:00 PM | IND@PHX | PHX -2.5 / 223.5 | -2.12 / 223.1 | — | Heavy Q cluster: Zubac/Oubre/McConnell (IND), Miles Bridges/Gillespie (PHX) |
| 7:00 PM | DAL@SAC | SAC +7.5 / 228.5 | +7.67 / 227.8 | **DAL** | DAL 5 OUT (Kyrie/PJW/Lively) on B2B; Sabonis Q (SAC) |
| 7:00 PM | DEN@LAL | LAL -3.5 / 234.5 | -3.40 / 234.3 | — | 2nd-highest total (234.5); cleanest injury profiles on slate |
| 7:30 PM | GS@LAC | LAC +4.5 / 229.5 | +4.60 / 229.8 | **GS** | GS B2B; Curry & Draymond upgraded OUT -> Q; Butler/Melton/Moody/KP OUT |

---

## 2. Forward Pregame Logger Run (`12:50 PM PT` Slot)

Command: `python3 log_pregame.py --date 2026-12-23`  
Status: **PASS** — exit `0`, `errors: []`, `audit.db_touches: 0`, `games_in_scope: 15 / 15`.  
Prediction file consumed: `data/predictions/nba_2026-12-23.json` (`generated: 2026-12-23T06:34:41-08:00`).

| File (`forward_logger/logs/2026-12-23/`) | Rows | Size | Notes |
|---|---|---|---|
| `injuries.jsonl` | 397 | 210 KB | 152 official PDF rows (12:45 PM PT edition) + NBA.com + RotoWire + ESPN |
| `lineups.jsonl` | 530 | 319 KB | 150 `expected` starters (all 30 teams), 380 `bench`; 0 confirmed yet |
| `lines.jsonl` | 30 | 12 KB | 15 DraftKings (ESPN) + 15 Kalshi 50%-implied |
| `cond_proj.jsonl` | 1,268 | 901 KB | Share-redistribution proxy (`rho=0.5`) for all Q/DTD teammates |
| `ladder.jsonl` | 5,446 | 9.5 MB | 5,410 raw-modeled, 4,946 calibrated (`cal_p` non-null), 438 prior games in history store |

**Ladder price bands & paper forward-test flags:**
- Bands: `mid_40_60`: **876** | `alt_70_85`: **790** | `alt_85_95`: **742** (`alt_70_95` total: **1,532**) | `alt_95_plus`: **362** | `other`: **2,658** | `no_quote`: **18**.
- `flag_drop_lowalt_yes_miss15`: **91** flagged out of **322** `is_low_alt_yes` legs (`ask >= .85`, `hist_miss_rate >= 15%`, `n >= 5`).
- `cal_p_blend40` (`blend40_used_hist`): **4,932** legs.
- `model_below_ask`: **2,737** | `raw_below_ask`: **2,737**.
- `flag_trap_miss_gt15`: **4,292**.
- **Watch cohort (`NO 85–95c with a Q/DTD teammate`):** **197 legs** captured in this slot (cumulative graded cohort was `n=0` through Dec 22).

**Still needed today:** T-90/T-60/T-30/T-5 capture loop (`--max-minutes-to-tip 100` starting ~2:20 PM PT) and `grade_slate.py --date 2026-12-23` after `GS@LAC` goes final. Logs are gitignored under `forward_logger/logs/2026-12-23/`.

---

## 3. Injury & Lineup Snapshot + Stale-Prediction Discrepancies

Consensus injury counts across the 15 games: **107 OUT**, **32 QUESTIONABLE**, **2 DOUBTFUL**, **2 DTD**, **3 PROBABLE**, **9 AVAILABLE**.

### Critical Stale-Prediction Finding (`nba_2026-12-23.json` @ 6:34 AM PT vs 12:45 PM PT Official PDF)
Comparing `data/predictions/nba_2026-12-23.json` (generated 6:34 AM PT) against the 12:45 PM PT official NBA injury report reveals **62 status discrepancies**, including major star flips:

1. **Flipped to OUT (were ACTIVE / DTD / Q at 6:34 AM PT):**
   - **Zion Williamson (NO, 34.5m):** `ACTIVE -> OUT` — NO now has 7 OUT; stale 6:34 AM model severely under-projects remaining Pelicans (`Derik Queen`, `Michael Porter Jr.`, `Saddiq Bey`, `Jalen Green`).
   - **Tyler Herro (MIL, 31.8m):** `Q -> OUT` — MIL also missing Myles Turner, Jaime Jaquez Jr., Caris LeVert (MIN -11.5).
   - **Ja Morant (POR, 30.5m):** `DTD -> OUT` — POR also missing Lillard, Sharpe, Krejci (BOS -10.5).
   - **Terrence Shannon Jr. (MIN, 26.2m):** `DTD -> OUT` | **Jaylon Tyson (CLE, 21.6m):** `DTD -> OUT`.
   - **Karlo Matkovic (NO)**, **Dereck Lively II (DAL)**, **Jimmy Butler III (GS)**: `Q -> OUT`.
2. **Upgraded OUT -> QUESTIONABLE (stale file priced teammates assuming they sit!):**
   - **Stephen Curry (GS, 28.7m)** and **Draymond Green (GS, 26.0m)**: `OUT -> QUESTIONABLE` (plus **Al Horford** `OUT -> Q` on RotoWire). If Curry plays, GS teammate usage (`Podziemski`, `Lendeborg`, `Santos`) in the 6:34 AM file is overstated.
   - **Jakob Poeltl (TOR, 26.8m):** `OUT -> QUESTIONABLE` (TOR B2B). If Poeltl plays, `Collin Murray-Boyles` minutes/rebounds drop sharply from last night's 35m spike.
3. **Newly added QUESTIONABLE (were ACTIVE at 6:34 AM PT):**
   - **Anthony Davis (WSH, 35.1m)** (B2B!), **Miles Bridges (PHX, 30.8m)**, **Kelly Oubre Jr. (IND, 27.6m)**, **Naji Marshall (DAL, 22.1m)** (B2B), **Jamison Battle (TOR, 22.1m)** (B2B), **Patrick Williams (CHI, 20.2m)**.
4. **Open Kalshi ladder markets on QUESTIONABLE players (7 players, 208 legs — 0 OUT players have open markets):**
   - `Jalen Brunson` (NY, 32 legs), `Anthony Davis` (WSH, 26), `Domantas Sabonis` (SAC, 26), `Stephen Curry` (GS, 36), `Miles Bridges` (PHX, 32), `Patrick Williams` (CHI, 30), `Jamison Battle` (TOR, 26).

**Safeguard status:** `research/slate_planner/2026-12-23_leg_pool.csv` is currently **empty (0 NBA legs)** because Slate Planner excludes NBA legs until the fresh `nba_injury_scheduler` run at **2:45 PM PT** (hard deadline **3:45 PM PT** for 4:00 PM PT tips). No calibrated tickets have been placed using the stale 6:34 AM file.

### Conditional "If Ruled Out" Highlights (`cond_proj.jsonl`, `rho = 0.5`)
- **If Jalen Brunson (NY, Q) sits:** `Karl-Anthony Towns` +3.0 pts (to 24.2), `OG Anunoby` +2.2 (18.4), `Mikal Bridges` +2.0 (16.7).
- **If Anthony Davis (WSH, Q, B2B) sits:** `Trae Young` +2.0 pts (18.8), `AJ Dybantsa` +2.0 (18.3), `Kyshawn George` +1.9 (17.3).
- **If Miles Bridges (PHX, Q) sits:** `Devin Booker` +2.5 pts (32.2), `Dejounte Murray` +1.1 (14.0).
- **If Stephen Curry (GS, Q, B2B) sits:** `Yaxel Lendeborg` +2.7 pts (20.5), `Brandin Podziemski` +2.4 (18.5), `Charles Bassey` +1.6 (12.1).
- **If Domantas Sabonis (SAC, Q) sits:** `Darius Acuff Jr.` +1.4 pts (24.1), `Zach LaVine` +1.0 (17.0).
- **If Cedric Coward (MEM, Q) sits:** `Cam Spencer` +1.5 pts (18.1), `Cameron Boozer` +1.3 (16.6).
- **If Kelly Oubre Jr. / Ivica Zubac (IND, Q) sit:** `Pascal Siakam` +1.1 to +1.2 pts (22.5), `Aaron Nesmith` +0.8 (15.3).
- **If Jakob Poeltl (TOR, Q, B2B) sits:** `RJ Barrett` +0.9 pts (19.6), `Immanuel Quickley` +0.8 (16.7), plus major frontcourt minutes bump for `Collin Murray-Boyles`.

### Skeleton-Roster Alert (5+ OUT; High Tail-Inflation Risk — Repeat of Dec 22 Regime)
Ten teams have **5–7 players OUT**: **ORL (7)**, **NO (7)**, **OKC (7)**, **ATL (6)**, **DET (5)**, **CLE (5)**, **DAL (5)**, **POR (5)**, **MEM (5)**, **UTAH (5)**, plus **PHI** missing both **Embiid (32m) and LeBron (33m)**. On Dec 22, skeleton rosters caused healthy starters/fill-ins to play +6 to +12 extra minutes and blow past 80–95c NO thresholds simultaneously (`Quickley`, `Podziemski`, `Murray-Boyles`, `Morez Johnson Jr.`, `Bassey`, `Gafford`).

---

## 4. Model vs Market Audit (>10 Percentage Point Gaps)

- **Calibrated `cal_p` vs Kalshi `ask`:** **0 gaps > 10 pts** (and **0 gaps > 5 pts**) across all 4,946 calibrated legs. Calibration tracks the market tightly.
- **Raw `raw_model_p` vs Kalshi `ask`:** **761 total gaps > 10 pts** across the full ladder:
  - **236 high-rated legs** (`ask >= .70` or `cal_p >= .75` or `raw >= .75`): **43 where `raw > ask + 10 pts`** and **193 where `raw < ask - 10 pts`**.
  - **198 mid-band legs** (`ask .40–.60`): 87 `raw > ask + 10`, 111 `raw < ask - 10`.

### A. High-Rated `raw_model_p > ask + 10 pts` (43 Legs — Model MORE Bullish Than Market)
**41 of 43 are NO legs** — and nearly every large gap is a **stale-injury or skeleton-roster minutes-expansion trap** where Kalshi already repriced vacated usage/minutes while the 6:34 AM raw PMF lagged:

| Game | Player & Leg | Ask | Raw | Cal | Gap | Hist Miss (n) | Root Cause / Context | Verdict |
|---|---|---|---|---|---|---|---|---|
| OKC@NO | Derik Queen `PTS 15 NO` / `AST 4 NO` | .57 / .69 | .82 / .87 | .60 / .71 | +25 / +18 | 23% / 16% (31) | **Zion flipped ACTIVE->OUT**; 7 NO OUT; stale 6:34 AM model | **DROP** |
| OKC@NO | Michael Porter Jr. `PTS 25 NO` | .66 | .83 | .68 | +17 | 29% (28) | Same: **Zion OUT** -> MPJ primary scorer | **DROP** |
| OKC@NO | Saddiq Bey `AST 4 NO` / `PTS 20 NO` | .74 / .78 | .87 / .90 | .76 / .80 | +13 / +12 | 19% / 26% (31) | Same: **Zion OUT** + 7 NO OUT | **DROP** |
| HOU@PHI | Jaylen Brown `PTS 25 NO` / `30 NO` | .58 / .80 | .80 / .91 | .61 / .81 | +22 / +11 | 39% / 17% (18) | **Embiid & LeBron OUT** -> Brown primary wing scorer | **DROP** |
| HOU@PHI | Adem Bona `REB 8 NO` / `10 NO` / `PTS 10 NO` | .68 / .85 / .81 | .88 / .96 / .91 | .71 / — / .82 | +20 / +11 / +10 | 10% / 10% / 5% (21) | **Embiid OUT** -> Bona starting C; raw uses 14.5m baseline! | **DROP** |
| HOU@PHI | Tyrese Maxey `3PT 4 NO` / `PTS 30 NO` | .74 / .69 | .86 / .80 | .76 / .70 | +12 / +11 | 18% / 14% (28) | **Embiid & LeBron OUT** -> Maxey massive usage spike | **DROP** |
| HOU@PHI | Anfernee Simons `PTS 15 NO` | .78 | .89 | .79 | +11 | 28% (29) | Embiid/LeBron OUT + 28% hist miss | **DROP** |
| CHA@ORL | Nikola Vučević `3PT 2 NO` / `PTS 15 NO` / `REB 10 NO` | .66 / .78 / .75 | .85 / .92 / .87 | .68 / .80 / .77 | +19 / +14 / +12 | 8% / 12% / 4% (25) | **7 ORL OUT** (Banchero/Franz/Bitadze); starting C vs 17.9m raw baseline | **DROP** |
| CHA@ORL | Kevin Porter Jr. `AST 4 NO` | .59 | .80 | .62 | +21 | 11% (9) | **7 ORL OUT**; small n=9; bench creation expansion | **DROP** |
| DAL@SAC | Morez Johnson Jr. `REB 8 NO` / `PTS 15 NO` / `REB 10 NO` | .61 / .74 / .80 | .78 / .89 / .90 | .63 / .76 / .81 | +17 / +15 / +10 | 26% / 4% / 11% (27) | **Exact repeat of Dec 22** (played 31m starter, 16p/13r); raw still 20.3m | **DROP** |
| TOR@MEM | Collin Murray-Boyles `REB 8 NO` / `PTS 20 NO` | .63 / .76 | .77 / .89 | .65 / .78 | +14 / +13 | 22% / 9% (23) | **Exact repeat of Dec 22** (35m, 22p/11r); wait on Poeltl Q | **DROP** (re-check if Poeltl IN) |
| GS@LAC | Brandon Ingram `PTS 20 NO` / `25 NO` | .53 / .78 | .78 / .91 | .56 / .80 | +25 / +13 | 25% / 8% (12) | Small n=12; LAC starter in 229.5 total | **DROP** |
| GS@LAC | Aaron Gordon `PTS 15 NO` / `3PT 2 NO` | .61 / .67 | .79 / .79 | .63 / .69 | +18 / +12 | 25% / 17% (24) | High total (229.5); 25% hist miss on 15+ | **DROP** |
| DEN@LAL | Nikola Jokić `REB 12 NO` | .64 | .77 | .66 | +13 | 33% (27) | 234.5 total, 33% miss rate; coin-flip tail | **DROP** |
| POR@BOS | Donovan Clingan `3PT 2 NO` | .79 | .92 | .81 | +13 | 21% (29) | 21% hist miss matches .79 ask; no real edge | **DROP** |
| HOU@PHI | Amen Thompson `PTS 20 NO` | .63 | .76 | .65 | +13 | 32% (28) | Jabari Smith Jr. OUT + Eason Q -> usage up | **DROP** |
| CHI@MIA | Nic Claxton `REB 8 NO` / `AST 4 NO` | .62 / .82 | .75 / .92 | .64 / .83 | +13 / +10 | 5% / 5% (19) | CHI missing Jalen Smith/Caleb Wilson; MIA -8.5 blowout; Patrick Williams Q | **DROP** (thin `cal_p` edge; wait on Williams) |
| SA@BKN | **Jordan Poole `3PT 1+ YES`** | .71 | .83 | .73 | +12 | **8% (25)** | Bench shooter in **SA -11.5 blowout** (garbage time *helps* bench volume); hist 92% vs .71 ask | **KEEP (paper watch)** |
| POR@BOS | **Sam Hauser `3PT 1+ YES`** | .77 | .87 | .78 | +10 | **10% (30)** | Bench shooter in **BOS -10.5 blowout** (garbage time *helps* bench volume); hist 90% vs .77 ask | **KEEP (paper watch)** |

*(Remaining 11 high-raw NO legs — `Kispert PTS 15 NO`, `Dort PTS 15 NO`, `Dejounte Murray PTS 20 NO`, `Brayden Burries REB 8/PTS 20 NO`, `Achiuwa REB 10 NO`, `Craig Porter Jr. AST 4 NO`, `Gobert REB 14 NO`, `Kobe Sanders REB 4 NO`, `Alex Sarr PTS 15 NO` — all have 16–29% historical miss rates or Q teammates and are **DROP**.)*

### B. High-Rated `raw_model_p < ask - 10 pts` (193 Legs — Model LESS Bullish Than Market)
Pattern is the known raw-model shrink (122 YES / 71 NO across PTS/REB/AST/3PT). **87 legs** have empirical history strongly agreeing with the raw model (`hist_miss_rate > implied_miss + 8 pts`, `n >= 10`). Key representative traps:

| Game | Player & Leg | Ask | Raw | Cal | Gap | Hist Miss (n) vs Imp | Why / Flags | Verdict |
|---|---|---|---|---|---|---|---|---|
| CHA@ORL | Nikola Vučević `PTS 5 YES` / `REB 4 YES` / `REB 6 YES` | .89 / .92 / .72 | .65 / .78 / .51 | .86 / .90 / .69 | -24 / -14 / -21 | 56% / 44% / 72% (25) | `flag_drop_lowalt_yes_miss15`; hist inflated by prior bench role, still overpriced at .89–.92 | **DROP** |
| HOU@PHI | Adem Bona `REB 4 YES` | .82 | .58 | .79 | -24 | 62% (21) vs 18% | Starting C w/ Embiid OUT, but .82 ask leaves no cushion for foul trouble | **DROP** |
| CHA@ORL | Jalen Suggs `PTS 10 YES` / `15 YES` | .90 / .70 | .78 / .51 | .88 / .68 | -12 / -19 | 40% / 70% (20) | `flag_drop_lowalt_yes_miss15`; 208.5 low total | **DROP** |
| DAL@SAC | Morez Johnson Jr. `REB 4 YES` / `PTS 5 YES` | .89 / .90 | .73 / .70 | .87 / .87 | -16 / -20 | 48% / 37% (27) | `flag_drop_lowalt_yes_miss15`; DAL B2B fatigue risk | **DROP** |
| TOR@MEM | Collin Murray-Boyles `PTS 10 YES` | .82 | .57 | .79 | -25 | 48% (23) vs 18% | TOR B2B + Poeltl Q; fragile if Poeltl plays | **DROP** |
| GS@LAC | Brandon Ingram `PTS 10 YES` | .92 | .72 | .89 | -20 | 25% (12) vs 8% | `flag_drop_lowalt_yes_miss15`; .92 ask too steep | **DROP** |
| IND@PHX | Dejounte Murray `PTS 10 YES` | .85 | .65 | .82 | -20 | 38% (16) vs 15% | `flag_drop_lowalt_yes_miss15`; 38% miss rate | **DROP** |
| SA@BKN | Victor Wembanyama `PTS 40 NO` | .90 | .71 | .88 | -19 | 28% (29) vs 10% | Blowout (-11.5) caps Q4 mins, but 28% 40+ rate is too hot for .90 | **DROP / SWAP** to non-star |
| DEN@LAL | DeMar DeRozan `REB 4 NO` | .89 | .69 | .86 | -20 | 32% (25) vs 11% | `flag_trap_miss_gt15`; 234.5 pace | **DROP** |
| DEN@LAL | Derrick Jones Jr. `REB 6 NO` | .86 | .70 | .84 | -16 | 35% (26) vs 14% | `flag_trap_miss_gt15`; 234.5 pace | **DROP** |
| DEN@LAL | Quentin Grimes `PTS 20 NO` / `AST 4 NO` | .95 / .76 | .84 / .65 | .94 / .75 | -11 / -11 | 22% / 44% (27) | `flag_trap_miss_gt15`; 30.1m role in 234.5 total | **DROP** |
| TOR@MEM | Cameron Boozer `REB 10 NO` | .87 | .75 | .85 | -12 | 41% (17) vs 13% | Starting big; 41% miss rate vs 13% implied | **DROP** |
| DEN@LAL | Kris Dunn `REB 4 NO` | .80 | .64 | .78 | -16 | 52% (27) vs 20% | 52% hist miss rate | **DROP** |
| POR@BOS | Sam Hauser `PTS 10 NO` / `3PT 3 NO` | .80 / .75 | .61 / .58 | .78 / .73 | -19 / -17 | 37% / 47% (30) | BOS -10.5 blowout gives Hauser *more* garbage-time shots | **DROP** |
| CHA@ORL | Dennis Schröder `REB 4 NO` | .87 | .75 | .85 | -12 | 35% (17) vs 13% | 35% hist miss rate | **DROP** |

---

## 5. Pre-Slate Verdicts & 2:45 PM PT Fresh-Run Checklist

1. **No verified actionable calibrated edge today** (`|cal_p - ask| > 5 pts` is **0**; cumulative paper scorecard through Dec 22 is `27/100` clean blowout / `28/100` clean Q/DTD games with all CIs crossing 0). Only paper-watch bright spots are bench-shooter 1+ 3PT YES legs in double-digit blowout games (`Jordan Poole 3PT 1+ YES` @ .71, `Sam Hauser 3PT 1+ YES` @ .77).
2. **No urgent alert / no bug:** Forward logger ran cleanly (`errors: []`, `db_touches: 0`). Slate Planner already holds `2026-12-23_leg_pool.csv` empty until the **2:45 PM PT** fresh `nba_injury_scheduler` run.
3. **2:45 PM PT fresh-run watchlist (must verify before any 3:45 PM PT placement):**
   - Confirm **Zion Williamson (NO)**, **Tyler Herro (MIL)**, **Ja Morant (POR)** are OUT in the fresh forecast (do NOT touch stale NO props on Pelicans/Bucks/Blazers).
   - Track late Q decisions: **Jalen Brunson (NY)**, **Anthony Davis (WSH, B2B)**, **Stephen Curry & Draymond Green (GS, B2B)**, **Domantas Sabonis (SAC)**, **Jakob Poeltl (TOR, B2B)**, **Miles Bridges (PHX)**, **Ivica Zubac & Kelly Oubre Jr. (IND)**, **Cedric Coward (MEM)**.
   - Apply Dec 22 skeleton-roster discipline: avoid 75–92c NO props on remaining healthy starters/fill-ins for **ORL, NO, PHI, DAL, TOR, OKC, ATL, DET, MIL**.
   - Shave starter overs in **3 double-digit blowout games** (`POR@BOS -10.5`, `SA@BKN -11.5`, `MIN@MIL -11.5`) and on **6 B2B teams** (`DET, WSH, TOR, OKC, DAL, GS`).

*Files:* `research/nba_specialist/forward_logger/logs/2026-12-23/*.jsonl` (gitignored), `research/nba_specialist/2026-12-23_preslate_audit.md`.
