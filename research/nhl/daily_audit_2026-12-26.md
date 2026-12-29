# Daily NHL Specialist Audit — Saturday, 2026-12-26 (PT)

Run timestamp: 2026-12-26 ~12:00 PM PT (first puck drop TBL @ FLA at 3:00 PM PT).
Hard-rule compliance: zero live DB access, zero protected process / `:8787` touches, zero edits outside `research/nhl/`, zero recursive scans over `data/` or `*.db`.

## Executive Summary
1. **Post-slate refresh (Dec 25):** 0 NHL games on Dec 25 (holiday break). `python3 research/nhl/refresh_forward.py --since 2026-12-25` exited 0 (no-op); caches remain current through **2026-12-22** (600 games; 1,272 goalie rows; 21,599 skater rows; 6,448 team-games).
2. **Pre-slate return from break (11 games, 22 teams):**
   - **Forecast freshness:** `data/predictions/nhl_2026-12-26.json` (generated **7:33 PM PT Dec 25**, 491 players / 982 market rows) has **`features_asof: 2026-12-22` on 100% of rows** — resolving the Dec 15 staleness watch from Dec 21. Note `split_toi_fallback_used: true` on 966/982 rows because PP TOI remains NaN since Dec 9.
   - **Starting goalies (DFO 12:00 PM PT):** **12 Confirmed, 7 Likely, 3 Projected (Unconfirmed)**. Key injury confirmations: **BUF G Ukko-Pekka Luukkonen OUT** (-> Colten Ellis [Likely]), **NYI G Ilya Sorokin OUT** (-> Semyon Varlamov [Confirmed]), **SJS G Yaroslav Askarov IR** (-> Alex Nedeljkovic [Confirmed]). Only **UTA @ LAK** (7:00 PM PT) still has both starters unconfirmed (Vejmelka / Forsberg).
   - **B2B flags:** **0 teams** on a B2B today (3-day holiday break). **5 teams** play Dec 26 & Dec 27 (second night of B2B tomorrow): **BOS, CBJ, MTL, NJD, NYI**.
   - **Key Dec 26 skater injury shifts (vs Dec 25):** Returned from IR/DTD: **TBL LW Brandon Hagel**, **LAK LW Kevin Fiala**, **TOR D Chris Tanev**, **SJS LW Ivar Stenberg**, **WPG D Elias Salomonsson**. Newly ruled **OUT**: **MTL RW Ivan Demidov**, **NJD C Cody Glass**, **BUF C Jiri Kulich**, **BOS D Will Borgen**, **CGY D Zayne Parekh**, **SJS C Michael Misa**, **WSH RW Jordan Kyrou**, **WPG LW Cole Koepke** (and **WPG C Gabriel Vilardi** to IR).
3. **Active NHL Leg Grades (13 Kalshi + 7 Dabble + 2 Dabble backups):**
   - **Kalshi (13 unique legs across 8 filled tickets):** **11 KEEP / 2 DEMOTE / 0 DROP**. All 13 are already filled; do not expand exposure on **Artemi Panarin 3+ pts NO** (L10 1.60 pts/gm, 20% 3+ pts L10 / 16% season vs 94.0% model, Fiala returning) or **Mavrik Bourque 2+ pts NO** (L10 1.10 pts/gm, 40% 2+ pts L10 vs 90.8% model; mitigated by DET Postava .936 SV%).
   - **Dabble 16 (`2026-12-26_dabble16_1029.md`, HELD FOR REVIEW — actionable live-leg flag):** **4 KEEP / 2 DEMOTE / 1 DROP** (+ backups: **Stamkos KEEP/PROMOTE**, **Boeser DROP**).
     - **DROP Leg 3 — Josh Doan (BUF) SOG Less 2.5** and **swap in Backup 1 — Steven Stamkos (NSH) SOG Less 2.5** before submitting: Doan's TOI surged from 15.9m season -> 18.2m L10 -> **19.6m L5 (+3.7 min)** with **L10 SOG 3.20 / L5 SOG 4.40** (vs model 2.19) and BUF C Jiri Kulich just ruled OUT. Stamkos is trending down (**L5 SOG 1.40**, 70% under 2.5 in L10, facing DET Postava .936 SV%) at nearly identical gap (+6.6pt vs +6.8pt).
4. **OOS Research Checkpoint (`research/nhl/oos_dabble_recency_2026-12-26/`):** Tested Dabble-band `[0.50, 0.70]` calibration, L5 SOG recency gap (`L5_sog - model_sog_mean`), and D vs F splits across all 49 canonical completed slates. **Nothing promoted.** Notable watch candidate: **SOG Under 1.5 `[0.50, 0.70]`** shows significant Dec overconfidence in both holdout (**−4.01 pts**, CI −6.56 to −1.54) and forward (**−5.87 pts**, CI −11.24 to −0.30), while discovery was +0.14 (coinciding with the Dec 9 `split_toi_fallback_used` shift).

---

## 1. Post-Slate Refresh & Calibration (2026-12-25)
- **Completed NHL games on 2026-12-25:** 0 (NHL Christmas break; confirmed via `pregame_2026-12-26/score_1225.json`).
- **Refresh command:** `python3 research/nhl/refresh_forward.py --since 2026-12-25` -> exit 0 (42.3s; logged to `pregame_2026-12-26/refresh_run_1226.json` and `refresh_forward_lastrun.json`).
  - `goalie_games_20262027.json`: 1,272 rows / 600 games through 2026-12-22 (`completed_games_without_goalie_rows: []`).
  - `nhl_games.pkl`: 21,599 rows / 600 games through 2026-12-22 (100% `pts` coverage Dec 5–22).
  - `team_goalie_flags.pkl`: 6,448 team-games / 3,224 games through 2026-12-22.
- **Yesterday's settled NHL legs:** 0 (no games).

---

## 2. Today's NHL Pre-Slate Audit (2026-12-26, 11 Games)

### 2.1 Schedule, B2B Flags, and Starting Goalies (DFO 12:00 PM PT + 2026-27 Cache)
| Start (PT) | Matchup | Away Goalie (Status) | Away Ssn / L5 SV% (GA/g) | Home Goalie (Status) | Home Ssn / L5 SV% (GA/g) | B2B Note |
|---|---|---|---|---|---|---|
| 3:00 PM | TBL @ FLA | Andrei Vasilevskiy (Likely) | .900 / .910 (2.35 / 2.00) | Jacob Markstrom (Confirmed) | .901 / .906 (2.57 / 3.00) | None |
| 4:00 PM | NYI @ BOS | Semyon Varlamov (Confirmed) | .895 / .898 (2.57 / 2.40) | Michael DiPietro (Confirmed) | .920 / .917 (2.17 / 2.40) | Both B2B Dec 27 |
| 4:00 PM | NJD @ BUF | Connor Hellebuyck (Confirmed) | .909 / .893 (2.24 / 2.60) | Colten Ellis (Likely) | .879 / .883 (2.93 / 3.20) | NJD B2B Dec 27 |
| 4:00 PM | TOR @ MTL | Anthony Stolarz (Likely) | .907 / .906 (2.74 / 3.20) | Jakub Dobes (Confirmed) | .873 / .882 (3.20 / 2.80) | MTL B2B Dec 27 |
| 4:00 PM | PIT @ CAR | Arturs Silovs (Confirmed) | .880 / .899 (3.14 / 2.80) | Pyotr Kochetkov (Likely) | .913 / .918 (1.81 / 1.80) | None |
| 4:00 PM | DET @ NSH | Michal Postava (Projected) | .936 / .952 (1.29 / 1.00) | Juuse Saros (Likely) | .910 / .906 (2.57 / 2.60) | None |
| 4:00 PM | WPG @ MIN | Stuart Skinner (Confirmed) | .895 / .920 (2.88 / 2.40) | Jesper Wallstedt (Confirmed) | .904 / .841 (2.38 / 2.60) | None |
| 5:00 PM | CBJ @ WSH | Jet Greaves (Likely) | .887 / .871 (3.00 / 3.60) | Logan Thompson (Confirmed) | .893 / .940 (2.59 / 1.40) | CBJ B2B Dec 27 |
| 7:00 PM | VAN @ CGY | Leevi Merilainen (Likely) | .879 / .841 (3.43 / 4.20) | Dustin Wolf (Confirmed) | .880 / .903 (3.35 / 3.20) | None |
| 7:00 PM | UTA @ LAK | Karel Vejmelka (Projected) | .885 / .912 (2.81 / 2.00) | Anton Forsberg (Projected) | .903 / .911 (2.53 / 2.40) | None |
| 7:00 PM | VGK @ SJS | Adin Hill (Likely) | .904 / .914 (2.42 / 2.40) | Alex Nedeljkovic (Confirmed) | .886 / .893 (3.31 / 3.31) | None |

### 2.2 ESPN NHL Injuries (Dec 26 Pull vs Dec 25)
- **Totals:** 111 entries (82 IR / 19 Out / 10 DTD). Diff vs Dec 25: **+4 added, −7 removed, ~13 changed**.
- **Active slate OUT / DTD watchlist (Dec 26 teams):**
  - **OUT:** BOS D Will Borgen; BUF C Jiri Kulich, G Ukko-Pekka Luukkonen; CGY D Zayne Parekh; MTL RW Ivan Demidov; NJD C Cody Glass; NYI G Ilya Sorokin, RW Mitchell Chaffee; PIT D Owen Pickering; SJS C Michael Misa; TBL C Yanni Gourde; VAN C Elias Pettersson; WSH RW Jordan Kyrou; WPG LW Cole Koepke.
  - **DTD:** CBJ C Adam Fantilli, LW Dmitri Voronkov; DET D Ben Chiarot; PIT C Evgeni Malkin; VGK D Rasmus Andersson, LW Victor Olofsson.
  - **Returned (removed from IR/DTD):** TBL LW Brandon Hagel, LAK LW Kevin Fiala, TOR D Chris Tanev, SJS LW Ivar Stenberg, WPG D Elias Salomonsson.

### 2.3 Active Kalshi NHL Legs (13 Unique Legs Across 8 Filled Tickets)
All 13 legs are already filled in `data/real_kalshi_combos.jsonl`. Grades apply to holding/monitoring and any follow-up waves:

| Player (Team) | Market | Model p / p_cal / Ask | L10 PTS / Hit% (Ssn Hit%) | L10 TOI (L5 / Ssn) | Matchup / Context | Grade |
|---|---|---|---|---|---|---|
| Jean-Gabriel Pageau (NYI) | 2+ pts NO | .948 / .936 / .93 | 0.40 / 0% (0%, 0/34) | 15.8 (14.9 / 15.5) | vs BOS DiPietro (Conf, .920 SV%); 0.3m PP | **KEEP** |
| Jordan Staal (CAR) | 2+ pts NO | .918 / .906 / .90 | 0.40 / 0% (0%, 0/22) | 15.6 (16.5 / 15.5) | vs PIT Silovs (Conf, .880 SV%); checking role | **KEEP** |
| Brandt Clarke (LAK) | 2+ pts NO | .913 / .911 / .91 | 0.50 / 0% (3%, 1/35) | 21.4 (21.4 / 20.4) | Defenseman; vs UTA Vejmelka (Proj, .885) | **KEEP** |
| Nick Suzuki (MTL) | 3+ pts NO | .947 / .929 / .92 | 1.40 / 0% (3%, 1/32) | 19.9 (19.2 / 20.3) | MTL RW Demidov OUT; vs TOR Stolarz (Likely, .907) | **KEEP** |
| Auston Matthews (TOR) | 3+ pts NO | .945 / .929 / .92 | 0.40 / 0% (5%, 2/39) | 20.3 (20.2 / 20.7) | Cold pts stretch; watch MTL Dobes (Conf, .873) | **KEEP** |
| Mitch Marner (VGK) | 3+ pts NO | .925 / .912 / .91 | 1.20 / 0% (3%, 1/36) | 21.8 (21.7 / 21.0) | Watch L5 SOG 4.0 vs SJS Nedeljkovic (Conf, .886) | **KEEP** |
| Tyler Toffoli (SJS) | 2+ pts NO | .937 / .924 / .91 | 0.50 / 10% (8%, 3/39) | 13.8 (13.8 / 13.2) | Low TOI/SOG (1.2 L10); vs VGK Hill (Likely, .904) | **KEEP** |
| Mats Zuccarello (LAK) | 2+ pts NO | .908 / .903 / .90 | 0.50 / 10% (8%, 2/26) | 17.1 (17.5 / 16.2) | Low L10 SOG 1.1; Fiala returning | **KEEP** |
| Fraser Minten (BOS) | 2+ pts NO | .927 / .923 / .92 | 0.50 / 20% (8%, 3/37) | 16.3 (16.4 / 16.5) | Low SOG (1.1 L10, 1.0 L5), 20% 1+ pt L10 | **KEEP** |
| Casey Mittelstadt (BOS) | 2+ pts NO | .901 / .900 / .90 | 0.70 / 0% (8%, 3/37) | 16.6 (15.6 / 15.0) | Low SOG (1.2 L10); vs NYI Varlamov (Conf, .895) | **KEEP** |
| Mikael Backlund (CGY) | 2+ pts NO | .918 / .913 / .91 | 0.50 / 10% (3%, 1/36) | 17.8 (17.1 / 18.5) | 0.1m PP; watch VAN Merilainen (Likely, L5 .841) | **KEEP** |
| Mavrik Bourque (NSH) | 2+ pts NO | .908 / .903 / .90 | **1.10 / 40%** (12%, 4/32) | 15.6 (15.4 / 15.7) | Hot L10 (40% 2+ pts); mitigated by DET Postava (.936) | **DEMOTE** |
| Artemi Panarin (LAK) | 3+ pts NO | .940 / .928 / .91 | **1.60 / 20%** (16%, 5/31) | 19.5 (19.5 / 20.5) | Empirical NO rate only 80% L10 / 84% ssn; Fiala back | **DEMOTE** |

### 2.4 Held Dabble 16 Slip NHL Legs (`2026-12-26_dabble16_1029.md` — HELD FOR REVIEW)
| Slot | Player (Team) | Market | Model / Mkt (Gap) | L10 / L5 Stat | TOI (L5 / L10 / Ssn) | Context | Grade |
|---|---|---|---|---|---|---|---|
| Leg 1 | Seth Jones (FLA) | SOG More 1.5 | 59.0% / 56.6% (+2.4) | 2.30 / 2.60 (80% 2+) | 26.0 / 24.8 / 24.5 | Heavy TOI & PP1 volume | **KEEP** |
| Leg 2 | Anthony Cirelli (TBL) | SOG Less 1.5 | 63.9% / 56.6% (+7.3) | 1.00 / 0.80 (60% <=1) | 16.5 / 17.5 / 17.2 | Hagel back from IR; watch SOG U1.5 Dec drift | **KEEP** |
| Leg 3 | Josh Doan (BUF) | SOG Less 2.5 | 62.8% / 56.0% (+6.8) | **3.20 / 4.40** (50% <=2) | **19.6 / 18.2 / 15.9** | **+3.7m L5 TOI surge, L5 4.4 SOG vs 2.19 model, Kulich OUT** | **DROP -> Swap Stamkos** |
| Leg 4 | Luke Evangelista (NJD) | SOG More 1.5 | 61.5% / 55.2% (+6.3) | 1.90 / 2.00 (70% 2+) | 17.7 / 17.2 / 17.1 | Cody Glass OUT; vs BUF Ellis (Likely, .879) | **KEEP** |
| Leg 5 | Taylor Hall (CAR) | SOG More 1.5 | 55.6% / 56.6% (−1.0) | 2.00 / **1.00** (60% 2+) | 15.2 / 15.8 / 14.2 | Negative model-market gap (−1.0pt), L5 SOG dip | **DEMOTE** |
| Leg 6 | Quinn Hughes (MIN) | SOG More 2.5 | 56.4% / 56.6% (−0.2) | 2.70 / **3.40** (50% 3+) | 28.9 / 28.3 / 28.1 | Near-zero gap (−0.2pt), strong L5 volume (3.4) | **KEEP** |
| Leg 7 | Zach Werenski (CBJ) | Pts More 0.5 | 56.5% / 56.4% (+0.1) | 0.80 (50% 1+ pt) | 25.4 / 26.0 / 27.4 | Zero edge (+0.1pt), Fantilli/Voronkov DTD, WSH Thompson L5 .940 | **DEMOTE** |
| Bkp 1 | Steven Stamkos (NSH) | SOG Less 2.5 | 62.3% / 55.7% (+6.6) | 2.20 / **1.40** (70% <=2) | 17.8 / 17.1 / 18.2 | Downward SOG trend, vs DET Postava (.936) | **KEEP / PROMOTE** |
| Bkp 2 | Brock Boeser (VAN) | Pts More 0.5 | 56.4% / 56.0% (+0.4) | **0.30** (30% 1+ pt) | 18.4 / 19.1 / 19.6 | Cold L10 + VAN C Elias Pettersson OUT | **DROP** |

---

## 3. OOS Research Checkpoint: `research/nhl/oos_dabble_recency_2026-12-26/`
Script `run.py`, results `results.json`. Same 49 canonical completed slates (discovery 33 Oct 21–Nov 30, holdout 13 Dec 1–16, forward 3 Dec 17/18/21), game-clustered bootstrap (1,000 reps, seed 26), bias = `(hit_rate - mean_model_p) * 100`. Promotion bar: consistent sign across all 3 periods, `|metric| >= 1.5` pts in all 3 periods, 95% CI excluding 0 in BOTH holdout and forward, >= 5 forward games/arm.

### Part A — Dabble-Band `[0.50, 0.70]` Calibration
| Market / Side / Line | Discovery bias (95% CI) | Holdout bias (95% CI) | Forward bias (95% CI) |
|---|---|---|---|
| SOG Over 1.5 | +1.81 (−0.62, +4.21) | +2.57 (−1.06, +6.24) | +1.42 (−5.09, +7.48) |
| SOG Under 1.5 | +0.14 (−1.55, +1.71) | **−4.01 (−6.56, −1.54)** | **−5.87 (−11.24, −0.30)** |
| SOG Over 2.5 | −1.05 (−6.10, +3.77) | −4.75 (−14.08, +5.34) | +7.28 (−16.45, +35.05) |
| SOG Under 2.5 | +0.32 (−2.05, +2.70) | −3.26 (−7.10, +0.68) | −3.83 (−12.09, +5.15) |
| Points Over 0.5 | +0.38 (−2.76, +3.62) | **+4.69 (+0.06, +9.18)** | +6.25 (−6.76, +18.25) |

**Result: NOT PROMOTED.** Strong Dec drift watch candidate: **SOG Under 1.5 `[0.50, 0.70]`** is significantly overconfident in both holdout (−4.01) and forward (−5.87), with CIs excluding 0 in both, but was flat in discovery (+0.14). This tracks the Dec 9 onset of `split_toi_fallback_used` and warrants monitoring as Dec 26+ slates settle.

### Part B — L5 SOG Recency Gap (`L5_sog - model_sog_mean`, Q75 `>= +0.3466` vs Q25 `<= -0.3363`)
| Market / Band | Discovery diff (95% CI) | Holdout diff (95% CI) | Forward diff (95% CI) |
|---|---|---|---|
| SOG Under `[0.50, 0.70]` | +0.09 (−4.05, +4.29) | −1.95 (−6.98, +3.69) | −3.51 (−17.61, +8.34) |
| SOG Over `[0.50, 0.70]` | +0.31 (−4.71, +5.72) | −1.67 (−8.87, +5.33) | −0.93 (−11.81, +12.01) |
| SOG Under `[0.80, 0.97]` | −1.40 (−3.69, +0.98) | −1.49 (−4.98, +1.99) | −4.23 (−11.93, +2.62) |

**Result: NOT PROMOTED.** SOG Under `[0.80, 0.97]` is consistently negative across all 3 periods (−1.40 / −1.49 / −4.23), consistent with hot shooters out-shooting the model, but no CI excludes 0.

### Part C — Defensemen vs Forwards Split (`bias(D) - bias(F)`)
| Market / Band | Discovery diff (95% CI) | Holdout diff (95% CI) | Forward diff (95% CI) |
|---|---|---|---|
| Points-NO `[0.80, 0.97]` | −0.75 (−1.99, +0.45) | +0.49 (−1.82, +3.17) | +2.29 (−1.32, +5.77) |
| SOG Under `[0.50, 0.70]` | +1.21 (−1.91, +4.11) | −2.92 (−8.31, +2.13) | −3.43 (−12.07, +4.51) |
| SOG Over `[0.50, 0.70]` | −0.98 (−5.48, +3.46) | +1.50 (−7.08, +10.37) | +1.16 (−16.61, +17.14) |

**Result: NOT PROMOTED.** All contrasts flip sign across periods and CIs cross 0.

Nothing promoted. No production source changed.

---

## Files (this commit)
- `research/nhl/daily_audit_2026-12-26.md`
- `research/nhl/refresh_forward_lastrun.json`
- `research/nhl/pregame_2026-12-26/*`
- `research/nhl/oos_dabble_recency_2026-12-26/*` (`run.py`, `results.json`)
