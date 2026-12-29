# NBA Pre-Slate Audit — 2026-12-25 (Fri, Christmas Day, PT)

**Run:** 12:49–12:55 PM PT (routine "Daily NBA Pre-Slate Audit & Forward Logger").  
**Mode:** Paper only. No bets, no DB touches (`audit.db_touches = 0`), no git-tracked source edits, nothing placed or sent.  
**Official injury source:** NBA Official Injury Report `Injury-Report_2026-12-25_03_45PM.pdf` (3:45 PM ET / **12:45 PM PT**) + NBA.com daily lineups + RotoWire + ESPN. Forecast used: `data/predictions/nba_2026-12-25.json` = `nba_2026-12-25_1245.json` (generated **12:45:10 PM PT**, `injuries_asof` 12:45:12 PM PT).

---

## 1. Slate Summary (5 games, 9:00 AM – 7:30 PM PT)

| Tip (PT) | Matchup | Status at ~12:50 PM PT | DK Spread (Home) / Total | Kalshi-Implied 50% | Rest | Blowout / Game-Script Risk |
|---|---|---|---|---|---|---|
| 9:00 AM | SA @ NY | **FINAL** — SA 93, NY 91 | — | — | 1 day | Done |
| 11:30 AM | MIA @ BOS | **IN PROGRESS** (halftime, BOS 60–41) | — | — | 1 day | In progress |
| 2:00 PM | PHI @ LAL | Upcoming (T-71 min at logger run) | LAL -1.5 / 218.5 | -1.62 / 218.83 | 1 day | Low blowout risk; low total; **LAL without Luka Doncic (OUT)**; PHI without Embiid, LeBron probable |
| 5:00 PM | OKC @ MIN | Upcoming | MIN -4.5 / 223.5 | -4.38 / 223.5 | 1 day | Low; both short-handed (OKC 6 OUT, MIN 5 OUT incl. Edwards + Kuminga) |
| 7:30 PM | DEN @ GS | Upcoming | DEN -4.5 / 235.5 | +4.38 / 236.3 | 1 day | Low; highest total; **DEN adds Rui Hachimura OUT**; GS Curry Q, Draymond probable |

**Back-to-backs / rest:** ESPN's Dec 24 scoreboard has **no NBA games**, and every Christmas team played on Dec 23 (SA @ BKN, UTAH @ NY, CHI @ MIA, POR @ BOS, HOU @ PHI, DEN @ LAL, MIN @ MIL, OKC @ NO, GS @ LAC). So **no team is on a back-to-back today**. All 10 teams have one day of rest. Fatigue is not a factor. The rest edge is even.

**Already tipped:** SA @ NY (final) and MIA @ BOS (in progress). **Upcoming:** PHI @ LAL 2:00 PM, OKC @ MIN 5:00 PM, DEN @ GS 7:30 PM PT. Hard placement deadlines are 1:45 PM, 4:45 PM and 7:15 PM PT.

---

## 2. Forward Pregame Logger Run (12:45 PM PT slot)

Command: `python3 log_pregame.py --date 2026-12-25` (from `forward_logger/`)  
Status: **PASS**. Exit `0`, `errors: []`, `audit.db_touches: 0`, `games_in_scope: 3 / 5` on the slate. The 2 tipped games are excluded by design (`--include-started` is dry-run only). Checkpoints: PHI@LAL, OKC@MIN and DEN@GS all `adhoc`. No earlier Dec 25 run existed, and no scheduled loop had created `logs/2026-12-25/` before this run.

| File (`forward_logger/logs/2026-12-25/`) | Rows | Size | Notes |
|---|---|---|---|
| `injuries.jsonl` | 81 | 44 KB | 29 official PDF rows (12:45 PM PT edition) + RotoWire 26 + ESPN 26. 29 distinct players: 22 OUT, 2 QUESTIONABLE, 2 PROBABLE, 3 AVAILABLE |
| `lineups.jsonl` | 107 | 66 KB | 30 `expected` starters (6 teams × 5), 77 bench, 0 confirmed. Source: nba.com_daily_lineups |
| `lines.jsonl` | 6 | 2 KB | 3 DraftKings (ESPN) + 3 Kalshi 50%-implied |
| `cond_proj.jsonl` | 52 | 38 KB | Only Q/DTD teammate in scope: **Stephen Curry (GS, Q)**. 13 teammates × 4 markets |
| `ladder.jsonl` | 1,256 | 2.1 MB | 1,224 raw-modeled, 1,103 calibrated (`cal_p` non-null), 32 `player_out` (Rui). 42 players. 453 prior games in the history store |

**Ladder price bands & paper forward-test flags:**
- Bands: `mid_40_60`: **212** (YES 107 / NO 105) | `alt_70_85`: **188** | `alt_85_95`: **169** (`alt_70_95` total: **357**) | `alt_95_plus`: **83** | `other`: **597** | `no_quote`: **7**. Sides: 628 YES / 628 NO.
- `flag_drop_lowalt_yes_miss15`: **22** flagged out of **70** `is_low_alt_yes` legs (OKC@MIN 10, PHI@LAL 7, DEN@GS 5).
- `cal_p_blend40` (`blend40_used_hist`): **1,103** legs.
- `model_below_ask`: **611** | `raw_below_ask`: **611**.
- `flag_trap_miss_gt15`: **981** (YES 566 / NO 415).
- Watch cohort (NO 85–95c with a Q/DTD teammate): **13** legs. Legs with a Q/DTD teammate: 132, all GS (Curry Q).
- Full ladder gaps: raw vs ask >10 pts on **282** legs (119 raw above, 163 raw below). Logger calibrated `cal_p` vs ask >10 pts: **0**. >5 pts: 1 (Strawther AST 4+ YES, wide quote).

No script errors and no missing streams. Limits: `cond_proj` covers only Curry, because the logger counts only Q/DTD/Doubtful teammates. LeBron (DTD in the forecast, **probable** on the official report) and Draymond (Q in the forecast, **probable** officially) are not in it. The started games SA@NY and MIA@BOS have no pregame capture in `logs/`, because no Dec 25 morning run happened.

**Still needed today:** T-90/T-60/T-30/T-5 captures (`--max-minutes-to-tip 100`) for OKC@MIN from ~3:20 PM PT and DEN@GS from ~5:50 PM PT. PHI@LAL is already inside T-75. Run `grade_slate.py --date 2026-12-25` after DEN@GS is final. Logs are gitignored.

---

## 3. Injury & Lineup Snapshot + Forecast Discrepancies

### Official 12:45 PM PT report vs forecast `nba_2026-12-25_1245.json`
| Team | Official 12:45 PM PT | Forecast 12:45 PM PT | Note |
|---|---|---|---|
| LAL | Luka Doncic OUT (right quad contusion; NBA.com Dec 24 9 PM) | Out | Teammate projections **unchanged** since the 3:00 AM PT file, when Luka was DTD (see §4) |
| PHI | Embiid OUT, Hukporti OUT (season), **LeBron James PROBABLE**, Adem Bona AVAILABLE | LeBron **Day-To-Day** (pts mean 17.0), Bona not listed | LeBron upgraded to probable. The forecast still carries a DTD discount |
| DEN | DeRozan, Spencer Jones, Brazile OUT, **Rui Hachimura OUT (new)** | Out | **Rui flipped to OUT between the 10:15 AM and 12:45 PM PT forecasts** (ESPN stamp 12:34 PM PT) |
| GS | Melton, Moody, Porzingis, **Butler OUT**, **Curry QUESTIONABLE**, **Draymond PROBABLE** | Curry DTD, Draymond Q, **Butler Q** | Butler is OUT officially but still Q in the forecast (no open Butler markets). Draymond: ESPN says OUT, official says probable |
| MIN | Edwards, Hyland, Beringer, Shannon Jr., **Kuminga OUT**, DiVincenzo Q | Kuminga Out, DiVincenzo Q | Kuminga went DTD → OUT at 12:45. DiVincenzo: ESPN says OUT. He is listed as an *expected starter* with a 12-min projection |
| OKC | Holmgren, J. Williams, Jaylin Williams, Cason Wallace, Ajay Mitchell, Sorber OUT | same | Caruso, OUT in the 3:00 AM file, is available now |

**Expected starters (NBA.com):** PHI Bona, Brown, Edgecombe, LeBron, Maxey · LAL Grimes, Kessler, LaRavia, Reaves, Thybulle · OKC Caruso, SGA, Hartenstein, McCain, K. Williams · MIN LaMelo, DiVincenzo (Q), Dosunmu, Gobert, McDaniels · DEN Braun, C. Johnson, Jokic, D. Jones Jr., Murray · GS Curry (Q), Draymond, Lendeborg, Podziemski, Santos.

### Conditional "if ruled out" (`cond_proj.jsonl`, rho = 0.5)
- **If Stephen Curry (GS, Q) sits:** Podziemski +2.4 pts (20.6) and +0.66 3PM, Lendeborg +2.4 pts (20.1), Bassey +1.5, Brandon Williams +1.4, Gui Santos +1.4. GS NO legs on these players get weaker if Curry is ruled out. Re-check at the ~6:15 PM PT report.

### Forecast staleness in the candidate pool
`research/slate_planner/2026-12-25_leg_pool.csv` (174 legs, built **11:55 AM PT** from the **10:15 AM PT** forecast) has **not been rebuilt** since the 12:45 PM PT refresh (checked 12:53 PM PT). It still contains **4 Rui Hachimura legs**: AST 4+ NO, PTS 25+ NO, 3PT 5+ NO, 3PT 1+ YES. Rui is OUT.

---

## 4. Candidate Leg Audit

**Universe: 244 distinct candidate legs** = 174 legs in the 11:55 AM PT slate-planner pool ∪ 101 distinct legs on the 12 Dec 25 filled combo tickets (`data/real_kalshi_combos.jsonl` rows 1785–1796, read-only). 31 legs are in both.
- 179 legs have a current 12:49 PM PT ladder quote: PHI@LAL 68, OKC@MIN 59, DEN@GS 52.
- 65 filled legs are not on the logger ladder: 27 MIA@BOS legs (game already tipped) and 38 protected (`*PROT`) / PRA (`KXNBAPRA`) legs. These were checked against their placement cal_p and side_ask, plus live public Kalshi quotes for the PRA legs.

**Verdicts (244):** **KEEP 179** · **DROP 32** · **SWAP 6** · **N/A 27** (MIA@BOS, already tipped).  
Of the 217 legs on untipped games: KEEP 179, DROP 32, SWAP 6.  
Pool legs (174): KEEP 140, DROP 28, SWAP 6.

### >10-pt model-vs-market gaps (14 legs)
"Cal (pool)" is the slate planner's `family_table_shrink` `model_p_cal`, which rated the pool. "Cal (logger)" is the forward logger's `alt_ladder_v1` `cal_p`. Ask is the 12:49 PM PT ladder ask, or the placement ask for PRA legs.

| Game | Leg | Ask | Raw | Cal (logger) | Cal (pool) | Hist miss (n) | Why | Verdict |
|---|---|---|---|---|---|---|---|---|
| PHI@LAL | Quentin Grimes PTS 20+ NO | .64 | .89 | .67 | .87 | 21% (28) | Luka OUT. Grimes starts. LAL usage projections not redistributed | **DROP** |
| PHI@LAL | Quentin Grimes PTS 25+ NO (filled D25A_50/500, D25B_100/50, D25C_MAX) | .82 | .96 | — | fill .94 | 7% (28) | Same Luka-OUT usage shift. Placement cal .94 vs ask .82 | **DROP** (already filled) |
| PHI@LAL | Quentin Grimes AST 6+ NO | .77 | .92 | .79 | .89 | 11% (28) | Luka OUT → Grimes handles more | **SWAP** → Grimes AST 8+ NO @ .93 (raw .98, hist miss 4%) |
| PHI@LAL | Quentin Grimes REB 6+ NO | .78 | .88 | .79 | .88 | 18% (28) | Luka OUT, more minutes | **SWAP** → Grimes REB 8+ NO @ .93 (raw .97, hist miss 7%) |
| PHI@LAL | Collin Sexton PTS 15+ NO | .61 | .84 | .64 | .82 | 17% (29) | Luka OUT → bench scoring usage up | **DROP** |
| PHI@LAL | Collin Sexton PTS 20+ NO | .84 | .95 | .85 | .93 | 3% (29) | Same. Raw is 11 pts above the ask, pool cal 9 pts above | **DROP** |
| PHI@LAL | Collin Sexton AST 4+ NO | .63 | .84 | .66 | .81 | 24% (29) | Luka OUT → secondary creation | **SWAP** → Sexton AST 6+ NO @ .90 (raw .97, hist miss 3%) |
| PHI@LAL | Austin Reaves PTS 35+ NO (filled D25A_100, D25B_100, D25B_50) | .75 | .88 | .77 | .86 | 12% (24) | Luka OUT → Reaves is the primary option (25.1 ppg). Market .75 vs raw .88 | **DROP** (already filled) |
| PHI@LAL | Austin Reaves PRA 45+ NO (filled D25A_250/50/500) | .69 | — | — | fill .82 | — | Luka OUT. PRA NO ask .69 vs cal .82. Live quote unchanged at 12:51 PM PT | **DROP** (already filled) |
| PHI@LAL | Sandro Mamukelashvili REB 6+ NO | .72 | .82 | .73 | .82 | 30% (30) | Luka OUT, plus 30% hist miss | **SWAP** → Mamukelashvili REB 8+ NO @ .89 (cal .90, hist miss 10%) |
| PHI@LAL | Jaylen Brown PRA 35+ NO (filled D25A_250/50/500) | .68 | — | — | fill .84 | — | Embiid OUT, LeBron probable. PRA NO ask .68 vs cal .84. Live quote unchanged | **DROP** (already filled) |
| OKC@MIN | Trey Lyles REB 8+ NO (filled D25A_50/500) | .67 | .85 | .69 | .85 | 13% (31) | MIN without Edwards + Kuminga. Lyles projections unchanged since 3:00 AM | **SWAP** → Lyles REB 10+ NO @ .86 (cal .87) |
| OKC@MIN | Trey Lyles PTS 15+ NO | .77 | .88 | .78 | .87 | 6% (31) | Same | **SWAP** → Lyles PTS 20+ NO @ .94 (raw .97, hist miss 3%) |
| DEN@GS | Julian Strawther AST 4+ NO | .96 (bid .41) | .85 | .95 | .82 | 17% (12) | Wide/illiquid quote. Gap is vs a stale ask. DEN without Rui | **DROP** |

**Calibration-method gaps, flagged but KEEP (3):** Bennett Stirtz 3PT 5+ NO (pool cal .84 vs ask .96), Anfernee Simons 3PT 4+ NO (.80 vs .91) and Kentavious Caldwell-Pope 3PT 3+ NO (.81 vs .91). In each case the pool's family-shrink cal is >10 pts *below* the ask, but the logger's alt-ladder cal (.95 / .90 / .90) agrees with the market. The model is less bullish than the market here, not more, so these are not traps.

**Root cause of the LAL/MIN gaps:** the raw model and the pool calibration still price LAL players (Grimes, Sexton, Reaves, Mamukelashvili) and Trey Lyles as if the vacated star usage were not redistributed. LAL teammate means are identical in the 3:00 AM, 7:45 AM, 10:15 AM and 12:45 PM PT forecast files, even though Luka went DTD → OUT. `vacated_adj` = 0.0 on every checked player. The market has repriced: Grimes PTS 20+ NO is .64, Sexton PTS 15+ NO is .61. The logger's alt-ladder calibration follows the market (gaps ≤ 4 pts), so the gap shows up in the raw model and in the pool's family-shrink calibration, which is what rated these legs ≥ 80%.

### Other DROPs (not gap-driven)
- **Rui Hachimura OUT (5 legs):** AST 4+ NO, PTS 25+ NO (filled D25A_250, D25B_100, D25C_MAX), 3PT 5+ NO, 3PT 1+ YES, and 3PT 1+ YES protected (filled D25A_100, D25A_500). Drop from the pool. Filled legs can't be changed. Kalshi settles DNP player props as scalar, so this is exposure, not a certain loss.
- **Low-alt-YES drop flag (9):** Gui Santos REB 2+ YES, Yaxel Lendeborg PTS 10+ YES, Ayo Dosunmu AST 2+ / PTS 10+ / 3PT 1+ YES, LaMelo Ball AST 4+ / 3PT 2+ YES, Isaiah Hartenstein PTS 5+ YES, Dean Wade REB 2+ YES, Quentin Grimes 3PT 1+ YES.
- **Wide quote (2):** Julian Strawther PTS 20+ NO (bid .86 / ask .98), Nique Clifford REB 6+ NO (bid .53 / ask .92).
- **Now under the 80% floor on current logger cal (6):** Yaxel Lendeborg PTS 25+ NO (.776, filled), Ayo Dosunmu PTS 25+ NO (.796, filled), Jaden McDaniels PTS 25+ NO (.7998, filled), Jaylen Brown REB 8+ NO (.796, filled), Tyrese Maxey PTS 30+ NO (.741, filled), Anfernee Simons 3PT 1+ YES (.749), Quentin Grimes 3PT 4+ NO (.799).

### Filled-ticket exposure (already placed; nothing can be changed now)
| Ticket | Flagged legs |
|---|---|
| D25A_50 | 8: Lendeborg PTS 25 NO, Dosunmu PTS 25 NO, McDaniels PTS 25 NO, Lyles REB 8 NO, Maxey PTS 30 NO, Brown PRA 35 NO, Reaves PRA 45 NO, Grimes PTS 25 NO |
| D25A_500 | 9: the same 8 + Rui 3PT 1+ YES (prot) |
| D25A_250 | 7: Rui PTS 25 NO, Lendeborg PTS 25 NO, Dosunmu PTS 25 NO, McDaniels PTS 25 NO, Maxey PTS 30 NO, Brown PRA 35 NO, Reaves PRA 45 NO |
| D25A_100 | 3: Reaves PTS 35 NO, Brown REB 8 NO, Rui 3PT 1+ YES (prot) |
| D25B_100 | 3: Rui PTS 25 NO, Reaves PTS 35 NO, Grimes PTS 25 NO |
| D25B_50 | 2: Reaves PTS 35 NO, Grimes PTS 25 NO |
| D25C_MAX | 2: Rui PTS 25 NO, Grimes PTS 25 NO |
| D25_* (Wave 1) | 0 flagged |

---

## 5. Pre-Slate Verdicts & Checklist

1. **No verified actionable calibrated edge.** Logger `cal_p` vs ask is >10 pts on 0 legs and >5 pts on 1 leg (a wide quote). No leg has cal_p > ask + 5 pts with ask ≥ .50. The >10-pt gaps are raw / pool-calibration overconfidence on NO legs where a star is out, and the market is the better estimate there.
2. **Urgent lineup/injury item: Rui Hachimura (DEN) OUT** since the 12:45 PM PT refresh. He is still in the 11:55 AM PT pool (4 legs). He is on filled D25A_250, D25B_100, D25C_MAX (PTS 25+ NO) and D25A_100, D25A_500 (3PT 1+ YES prot). Rebuild the pool from `nba_2026-12-25_1245.json` before any further wave. Also, DEN teammates (Strawther, C. Johnson, Braun) get a mild minutes bump.
3. **Do not reuse these pool legs:** the LAL NO legs listed in §4 (Grimes, Sexton, Reaves, Mamukelashvili) and Trey Lyles NO. Use the SWAP rungs where given.
4. **Watch before later tips:** Curry (Q) and Draymond (probable) for GS at 7:30 PM PT. LeBron (probable) for PHI at 2:00 PM PT. DiVincenzo (Q officially, OUT on ESPN) for MIN.
5. **Logger bug/gap:** none blocking. Note that no Dec 25 morning logger run happened, so SA@NY and MIA@BOS have no pregame capture. The pool calibration (`family_table_shrink`) diverges from the logger calibration (`alt_ladder_v1`) by more than 10 pts on the Luka-OUT legs. Treat pool cal ≥ 80% as unreliable there.

---

## Appendix — Every audited leg (244)
Flags: L = flag_drop_lowalt_yes_miss15, B = model_below_ask, T = flag_trap_miss_gt15, Q = Q/DTD teammate. Sorted DROP → SWAP → KEEP → N/A.

| Game | Leg | Source | Ask | Raw | Cal (logger) | Cal (pool 11:55) | Cal (fill) | Hist miss (n) | Flags | Verdict | Swap to / reason |
|---|---|---|---|---|---|---|---|---|---|---|---|
| DEN@GS | Gui Santos REB 2+ YES | pool A85 | 0.88 | 0.86 | 0.88 | 0.86 | — | 19% (27) | LBTQ | **DROP** | low-alt-YES drop flag (hist miss 19%, n=27); Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; trap flag hist miss 19% (n=27); model_below_ask |
| DEN@GS | Julian Strawther AST 4+ NO | pool B80 | 0.96 | 0.85 | 0.95 | 0.82 | — | 17% (12) | BT | **DROP** | >10-pt model-vs-market gap (raw -11, cal_pool -14 pts); DEN without Rui Hachimura (OUT); Strawther quote wide; wide/illiquid quote (bid 0.41 / ask 0.96); trap flag hist miss 17% (n=12); model_below_ask |
| DEN@GS | Julian Strawther PTS 20+ NO | pool A85 | 0.98 | 0.94 | 0.97 | 0.92 | — | 0% (12) | B | **DROP** | wide/illiquid quote (bid 0.86 / ask 0.98); DEN without Rui: Strawther bench role likely up; model_below_ask |
| DEN@GS | Rui Hachimura 3PT 1+ YES | pool B80 | 0.90 | — | — | 0.85 | — | 4% (25) | — | **DROP** | Rui Hachimura OUT (12:45 PM PT official report, ESPN 12:34 PM PT, 12:45 PM PT forecast zeroes him); still in the 11:55 AM PT pool |
| DEN@GS | Rui Hachimura 3PT 1+ YES (prot) | filled D25A_100,D25A_500 | 0.88 | — | — | — | 0.85 | — | — | **DROP** | Rui Hachimura OUT (12:45 PM PT official report, ESPN 12:34 PM PT, 12:45 PM PT forecast zeroes him); still in the 11:55 AM PT pool; already on filled D25A_100,D25A_500 (DNP props settle scalar on Kalshi) |
| DEN@GS | Rui Hachimura 3PT 5+ NO | pool A85 | 0.92 | — | — | 0.85 | — | 0% (25) | — | **DROP** | Rui Hachimura OUT (12:45 PM PT official report, ESPN 12:34 PM PT, 12:45 PM PT forecast zeroes him); still in the 11:55 AM PT pool |
| DEN@GS | Rui Hachimura AST 4+ NO | pool A85 | 0.95 | — | — | 0.88 | — | 12% (25) | — | **DROP** | Rui Hachimura OUT (12:45 PM PT official report, ESPN 12:34 PM PT, 12:45 PM PT forecast zeroes him); still in the 11:55 AM PT pool |
| DEN@GS | Rui Hachimura PTS 25+ NO | pool A85; filled D25A_250,D25B_100,D25C_MAX | 0.94 | — | — | 0.91 | 0.91 | 0% (25) | — | **DROP** | Rui Hachimura OUT (12:45 PM PT official report, ESPN 12:34 PM PT, 12:45 PM PT forecast zeroes him); still in the 11:55 AM PT pool; already on filled D25A_250,D25B_100,D25C_MAX (DNP props settle scalar on Kalshi) |
| DEN@GS | Yaxel Lendeborg PTS 10+ YES | pool A85 | 0.92 | 0.86 | 0.91 | 0.86 | — | 17% (30) | LBTQ | **DROP** | low-alt-YES drop flag (hist miss 17%, n=30); Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; trap flag hist miss 17% (n=30); model_below_ask |
| DEN@GS | Yaxel Lendeborg PTS 25+ NO | pool B80; filled D25A_250,D25A_50,D25A_500 | 0.77 | 0.82 | 0.78 | 0.80 | 0.80 | 33% (30) | TQ | **DROP** | current calibrated p 0.776 is under the 80% leg floor; Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; trap flag hist miss 33% (n=30) |
| OKC@MIN | Ayo Dosunmu 3PT 1+ YES | pool B80 | 0.86 | 0.82 | 0.86 | 0.82 | — | 16% (31) | LBT | **DROP** | low-alt-YES drop flag (hist miss 16%, n=31); MIN without Edwards + Kuminga; trap flag hist miss 16% (n=31); model_below_ask |
| OKC@MIN | Ayo Dosunmu AST 2+ YES | pool B80 | 0.89 | 0.82 | 0.88 | 0.82 | — | 19% (31) | LBT | **DROP** | low-alt-YES drop flag (hist miss 19%, n=31); MIN without Edwards + Kuminga; trap flag hist miss 19% (n=31); model_below_ask |
| OKC@MIN | Ayo Dosunmu PTS 10+ YES | pool B80 | 0.92 | 0.83 | 0.91 | 0.83 | — | 19% (31) | LBT | **DROP** | low-alt-YES drop flag (hist miss 19%, n=31); MIN without Edwards + Kuminga; trap flag hist miss 19% (n=31); model_below_ask |
| OKC@MIN | Ayo Dosunmu PTS 25+ NO | pool B80; filled D25A_250,D25A_50,D25A_500 | 0.79 | 0.84 | 0.80 | 0.82 | 0.82 | 23% (31) | T | **DROP** | current calibrated p 0.796 is under the 80% leg floor; MIN without Edwards + Kuminga; trap flag hist miss 23% (n=31) |
| OKC@MIN | Isaiah Hartenstein PTS 5+ YES | pool B80 | 0.85 | 0.82 | 0.85 | 0.82 | — | 29% (28) | LBT | **DROP** | low-alt-YES drop flag (hist miss 29%, n=28); trap flag hist miss 29% (n=28); model_below_ask |
| OKC@MIN | Jaden McDaniels PTS 25+ NO | pool B80; filled D25A_250,D25A_50,D25A_500 | 0.79 | 0.87 | 0.80 | 0.85 | 0.85 | 10% (30) | — | **DROP** | current calibrated p 0.800 is under the 80% leg floor; MIN without Edwards + Kuminga |
| OKC@MIN | LaMelo Ball 3PT 2+ YES | pool B80 | 0.89 | 0.82 | 0.88 | 0.82 | — | 17% (24) | LBT | **DROP** | low-alt-YES drop flag (hist miss 17%, n=24); MIN without Edwards + Kuminga; trap flag hist miss 17% (n=24); model_below_ask |
| OKC@MIN | LaMelo Ball AST 4+ YES | pool A85 | 0.92 | 0.85 | 0.91 | 0.85 | — | 17% (24) | LBT | **DROP** | low-alt-YES drop flag (hist miss 17%, n=24); MIN without Edwards + Kuminga; trap flag hist miss 17% (n=24); model_below_ask |
| OKC@MIN | Nique Clifford REB 6+ NO | pool A85 | 0.92 | 0.91 | 0.92 | 0.91 | — | 7% (27) | B | **DROP** | wide/illiquid quote (bid 0.53 / ask 0.92); model_below_ask |
| PHI@LAL | Anfernee Simons 3PT 1+ YES | pool B80 | 0.74 | 0.81 | 0.75 | 0.81 | — | 23% (30) | T | **DROP** | current calibrated p 0.749 is under the 80% leg floor; LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 23% (n=30) |
| PHI@LAL | Austin Reaves PRA 45+ NO | filled D25A_250,D25A_50,D25A_500 | 0.69 | — | — | — | 0.82 | — | — | **DROP** | >10-pt model-vs-market gap (cal_fill +13 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage |
| PHI@LAL | Austin Reaves PTS 35+ NO | pool A85; filled D25A_100,D25B_100,D25B_50 | 0.75 | 0.88 | 0.77 | 0.86 | 0.86 | 12% (24) | — | **DROP** | >10-pt model-vs-market gap (raw +13, cal_pool +11 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage |
| PHI@LAL | Collin Sexton PTS 15+ NO | pool B80 | 0.61 | 0.84 | 0.64 | 0.82 | — | 17% (29) | T | **DROP** | >10-pt model-vs-market gap (raw +23, cal_pool +21 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage; trap flag hist miss 17% (n=29) |
| PHI@LAL | Collin Sexton PTS 20+ NO | pool A85 | 0.84 | 0.95 | 0.85 | 0.93 | — | 3% (29) | — | **DROP** | >10-pt model-vs-market gap (raw +11 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage |
| PHI@LAL | Dean Wade REB 2+ YES | pool A85 | 0.85 | 0.87 | 0.85 | 0.87 | — | 17% (18) | LT | **DROP** | low-alt-YES drop flag (hist miss 17%, n=18); LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 17% (n=18) |
| PHI@LAL | Jaylen Brown PRA 35+ NO | filled D25A_250,D25A_50,D25A_500 | 0.68 | — | — | — | 0.84 | — | — | **DROP** | >10-pt model-vs-market gap (cal_fill +16 pts); LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | Jaylen Brown REB 8+ NO | pool B80; filled D25A_100 | 0.79 | 0.84 | 0.80 | 0.84 | 0.84 | 26% (19) | T | **DROP** | current calibrated p 0.796 is under the 80% leg floor; LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 26% (n=19) |
| PHI@LAL | Quentin Grimes 3PT 1+ YES | pool B80 | 0.87 | 0.81 | 0.86 | 0.81 | — | 29% (28) | LBT | **DROP** | low-alt-YES drop flag (hist miss 29%, n=28); Luka OUT context: LAL usage up (rung under the floor anyway); trap flag hist miss 29% (n=28); model_below_ask |
| PHI@LAL | Quentin Grimes 3PT 4+ NO | pool B80 | 0.79 | 0.86 | 0.80 | 0.81 | — | 14% (28) | — | **DROP** | current calibrated p 0.799 is under the 80% leg floor; Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Quentin Grimes PTS 20+ NO | pool A85 | 0.64 | 0.89 | 0.67 | 0.87 | — | 21% (28) | T | **DROP** | >10-pt model-vs-market gap (raw +25, cal_pool +23 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage; trap flag hist miss 21% (n=28) |
| PHI@LAL | Quentin Grimes PTS 25+ NO | filled D25A_50,D25A_500,D25B_100,D25B_50,D25C_MAX | 0.82 | 0.96 | — | — | 0.94 | 7% (28) | — | **DROP** | >10-pt model-vs-market gap (raw +14 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage |
| PHI@LAL | Tyrese Maxey PTS 30+ NO | pool B80; filled D25A_250,D25A_50,D25A_500 | 0.73 | 0.82 | 0.74 | 0.80 | 0.80 | 14% (29) | — | **DROP** | current calibrated p 0.741 is under the 80% leg floor; LeBron probable (official) though forecast has DTD; Embiid OUT |
| OKC@MIN | Trey Lyles PTS 15+ NO | pool A85 | 0.77 | 0.88 | 0.78 | 0.87 | — | 6% (31) | — | **SWAP** | → PTS 20+ NO @ 0.94 (raw 0.97, hist miss 3%); >10-pt model-vs-market gap (raw +11 pts); MIN without Edwards and Kuminga (both OUT); Lyles projections unchanged since 3:00 AM PT, market prices a bigger bench role |
| OKC@MIN | Trey Lyles REB 8+ NO | pool B80; filled D25A_50,D25A_500 | 0.67 | 0.85 | 0.69 | 0.85 | 0.85 | 13% (31) | — | **SWAP** | → REB 10+ NO @ 0.86 (raw 0.94, cal 0.87, hist miss 10%); >10-pt model-vs-market gap (raw +18, cal_pool +18 pts); MIN without Edwards and Kuminga (both OUT); Lyles projections unchanged since 3:00 AM PT, market prices a bigger bench role |
| PHI@LAL | Collin Sexton AST 4+ NO | pool B80 | 0.63 | 0.84 | 0.66 | 0.81 | — | 24% (29) | T | **SWAP** | → AST 6+ NO @ 0.90 (raw 0.97, hist miss 3%); >10-pt model-vs-market gap (raw +21, cal_pool +18 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage; trap flag hist miss 24% (n=29) |
| PHI@LAL | Quentin Grimes AST 6+ NO | pool A85 | 0.77 | 0.92 | 0.79 | 0.89 | — | 11% (28) | — | **SWAP** | → AST 8+ NO @ 0.93 (raw 0.98, hist miss 4%); >10-pt model-vs-market gap (raw +15, cal_pool +12 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage |
| PHI@LAL | Quentin Grimes REB 6+ NO | pool A85 | 0.78 | 0.88 | 0.79 | 0.88 | — | 18% (28) | T | **SWAP** | → REB 8+ NO @ 0.93 (raw 0.97, hist miss 7%); >10-pt model-vs-market gap (raw +10, cal_pool +10 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage; trap flag hist miss 18% (n=28) |
| PHI@LAL | Sandro Mamukelashvili REB 6+ NO | pool B80 | 0.72 | 0.82 | 0.73 | 0.82 | — | 30% (30) | T | **SWAP** | → REB 8+ NO @ 0.89 (raw 0.94, cal 0.90, hist miss 10%); >10-pt model-vs-market gap (raw +10, cal_pool +10 pts); Luka Doncic OUT; LAL teammate projections identical to the 3:00 AM PT file when Luka was DTD (vacated usage not redistributed), market prices higher LAL usage; trap flag hist miss 30% (n=30) |
| DEN@GS | Brandin Podziemski 3PT 1+ YES | pool A85 | 0.91 | 0.92 | 0.91 | 0.92 | — | 11% (28) | Q | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Brandin Podziemski 3PT 1+ YES (prot) | filled D25C_MAX | 0.93 | — | — | — | 0.92 | — | — | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Brandin Podziemski AST 2+ YES | pool A85 | 0.89 | 0.88 | 0.89 | 0.88 | — | 14% (28) | BQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; model_below_ask |
| DEN@GS | Brandin Podziemski AST 8+ NO | pool A85 | 0.94 | 0.90 | 0.93 | 0.86 | — | 7% (28) | BQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; model_below_ask |
| DEN@GS | Brandin Podziemski PTS 10+ YES | pool A85 | 0.84 | 0.87 | 0.84 | 0.87 | — | 14% (28) | Q | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Brandin Podziemski PTS 10+ YES (prot) | filled D25A_100,D25B_100,D25B_50,D25_1000 | 0.85 | — | — | — | 0.85 | — | — | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Brandin Podziemski REB 8+ NO | pool B80; filled D25A_250,D25A_50,D25A_500 | 0.82 | 0.85 | 0.82 | 0.85 | 0.85 | 7% (28) | Q | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Cameron Johnson 3PT 4+ NO | pool B80 | 0.83 | 0.87 | 0.84 | 0.82 | — | 16% (25) | T | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; trap flag hist miss 16% (n=25) |
| DEN@GS | Cameron Johnson 3PT 5+ NO | pool A85 | 0.93 | 0.95 | 0.93 | 0.89 | — | 0% (25) | — | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates |
| DEN@GS | Cameron Johnson PTS 20+ NO | pool A85 | 0.85 | 0.89 | 0.85 | 0.87 | — | 4% (25) | — | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates |
| DEN@GS | Cameron Johnson REB 2+ YES | pool B80 | 0.86 | 0.84 | 0.86 | 0.83 | — | 8% (25) | B | **KEEP** | model_below_ask |
| DEN@GS | Cameron Johnson REB 2+ YES (prot) | filled D25A_50,D25A_500 | 0.83 | — | — | — | 0.83 | — | — | **KEEP** |  |
| DEN@GS | Cameron Johnson REB 8+ NO | pool A85; filled D25A_250,D25B_100,D25C_MAX | 0.95 | 0.92 | 0.95 | 0.92 | 0.92 | 4% (25) | B | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; model_below_ask |
| DEN@GS | Christian Braun 3PT 4+ NO | pool A85 | 0.95 | 0.94 | 0.95 | 0.89 | — | 4% (27) | B | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; model_below_ask |
| DEN@GS | Christian Braun AST 6+ NO | pool A85 | 0.96 | 0.95 | 0.96 | 0.91 | — | 0% (27) | B | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; model_below_ask |
| DEN@GS | Christian Braun PRA 10+ YES (prot) | filled D25A_100 | 0.90 | — | — | — | 0.80 | — | — | **KEEP** |  |
| DEN@GS | Christian Braun PTS 20+ NO | pool A85 | 0.93 | 0.91 | 0.93 | 0.90 | — | 11% (27) | B | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; model_below_ask |
| DEN@GS | Christian Braun REB 2+ YES | pool B80 | 0.90 | 0.82 | 0.89 | 0.82 | — | 4% (27) | B | **KEEP** | model_below_ask |
| DEN@GS | Christian Braun REB 8+ NO | pool A85; filled D25A_250,D25B_100,D25C_MAX,D25_100,D25_1000,D25_250,D25_500 | 0.93 | 0.93 | 0.93 | 0.93 | 0.92 | 11% (27) | B | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; model_below_ask |
| DEN@GS | Derrick Jones Jr. 3PT 3+ NO | pool B80 | 0.83 | 0.87 | 0.83 | 0.82 | — | 26% (27) | T | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; trap flag hist miss 26% (n=27) |
| DEN@GS | Derrick Jones Jr. PTS 5+ YES | pool A85 | 0.91 | 0.85 | 0.90 | 0.85 | — | 7% (27) | B | **KEEP** | model_below_ask |
| DEN@GS | Derrick Jones Jr. PTS 5+ YES (prot) | filled D25A_50,D25A_500,D25B_100,D25B_50 | 0.80 | — | — | — | 0.85 | — | — | **KEEP** |  |
| DEN@GS | Derrick Jones Jr. REB 2+ YES | pool A85 | 0.93 | 0.91 | 0.93 | 0.91 | — | 7% (27) | B | **KEEP** | model_below_ask |
| DEN@GS | Derrick Jones Jr. REB 2+ YES (prot) | filled D25A_100,D25C_MAX | 0.85 | — | — | — | 0.91 | — | — | **KEEP** |  |
| DEN@GS | Derrick Jones Jr. REB 8+ NO | pool A85; filled D25A_250 | 0.86 | 0.86 | 0.86 | 0.85 | 0.85 | 7% (27) | B | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; model_below_ask |
| DEN@GS | Gui Santos 3PT 3+ NO | pool B80 | 0.89 | 0.87 | 0.89 | 0.81 | — | 11% (27) | BQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; model_below_ask |
| DEN@GS | Gui Santos AST 6+ NO | pool A85 | 0.95 | 0.93 | 0.95 | 0.90 | — | 7% (27) | BQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; model_below_ask |
| DEN@GS | Gui Santos PTS 20+ NO | pool A85 | 0.96 | 0.92 | 0.95 | 0.90 | — | 4% (27) | BQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; model_below_ask |
| DEN@GS | Gui Santos PTS 5+ YES | pool B80 | 0.83 | 0.83 | 0.83 | 0.83 | — | 30% (27) | TQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; trap flag hist miss 30% (n=27) |
| DEN@GS | Gui Santos PTS 5+ YES (prot) | filled D25A_100,D25A_250,D25A_500 | 0.84 | — | — | — | 0.83 | — | — | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Gui Santos REB 2+ YES (prot) | filled D25B_100,D25B_50 | 0.90 | — | — | — | 0.86 | — | — | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Gui Santos REB 8+ NO | pool A85 | 0.94 | 0.90 | 0.94 | 0.90 | — | 4% (27) | BQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; model_below_ask |
| DEN@GS | Jamal Murray 3PT 1+ YES | pool A85 | 0.93 | 0.92 | 0.93 | 0.92 | — | 11% (27) | B | **KEEP** | model_below_ask |
| DEN@GS | Jamal Murray 3PT 1+ YES (prot) | filled D25C_MAX | 0.94 | — | — | — | 0.92 | — | — | **KEEP** |  |
| DEN@GS | Jamal Murray AST 10+ NO | pool A85; filled D25A_100,D25A_250,D25A_500,D25B_100,D25B_50,D25_1000,D25_500 | 0.85 | 0.91 | 0.86 | 0.88 | 0.86 | 7% (27) | — | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates |
| DEN@GS | Jamal Murray PTS 15+ YES | pool A85 | 0.90 | 0.88 | 0.90 | 0.88 | — | 11% (27) | B | **KEEP** | model_below_ask |
| DEN@GS | Jamal Murray REB 2+ YES | pool A85 | 0.90 | 0.88 | 0.90 | 0.87 | — | 4% (27) | B | **KEEP** | model_below_ask |
| DEN@GS | Jamal Murray REB 8+ NO | pool A85 | 0.92 | 0.89 | 0.92 | 0.89 | — | 7% (27) | B | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; model_below_ask |
| DEN@GS | Julian Strawther 3PT 4+ NO | pool A85 | 0.93 | 0.92 | 0.93 | 0.87 | — | 8% (12) | B | **KEEP** | DEN without Rui: Strawther bench role likely up; model_below_ask |
| DEN@GS | Julian Strawther REB 6+ NO | pool A85 | 0.93 | 0.88 | 0.92 | 0.88 | — | 17% (12) | BT | **KEEP** | DEN without Rui: Strawther bench role likely up; trap flag hist miss 17% (n=12); model_below_ask |
| DEN@GS | Kris Dunn 3PT 3+ NO | pool A85 | 0.96 | 0.94 | 0.96 | 0.88 | — | 4% (28) | B | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; model_below_ask |
| DEN@GS | Kris Dunn AST 6+ NO | pool B80 | 0.79 | 0.87 | 0.80 | 0.84 | — | 18% (28) | T | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; trap flag hist miss 18% (n=28) |
| DEN@GS | Kris Dunn AST 8+ NO | filled D25A_250,D25B_100,D25C_MAX | 0.96 | 0.97 | — | — | 0.94 | 0% (28) | — | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates |
| DEN@GS | Kris Dunn PTS 15+ NO | pool A85 | 0.97 | 0.95 | 0.97 | 0.93 | — | 4% (28) | B | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates; model_below_ask |
| DEN@GS | Kris Dunn REB 6+ NO | pool A85 | 0.86 | 0.88 | 0.86 | 0.88 | — | 14% (28) | — | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates |
| DEN@GS | Nikola Jokić REB 16+ NO | filled D25_100,D25_1000,D25_250,D25_50,D25_500 | 0.89 | 0.95 | 0.90 | — | 0.91 | 11% (28) | — | **KEEP** | DEN without Rui (OUT): mild upward minutes risk for DEN teammates |
| DEN@GS | Yaxel Lendeborg 3PT 4+ NO | pool B80 | 0.90 | 0.90 | 0.90 | 0.85 | — | 13% (30) | Q | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Yaxel Lendeborg AST 2+ YES | pool A85 | 0.91 | 0.91 | 0.91 | 0.91 | — | 13% (30) | Q | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Yaxel Lendeborg AST 2+ YES (prot) | filled D25B_100,D25B_50,D25C_MAX,D25_1000,D25_250,D25_500 | 0.91 | — | — | — | 0.91 | — | — | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| DEN@GS | Yaxel Lendeborg AST 8+ NO | pool B80 | 0.91 | 0.85 | 0.90 | 0.82 | — | 10% (30) | BQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; model_below_ask |
| DEN@GS | Yaxel Lendeborg PTS 30+ NO | pool A85 | 0.93 | 0.92 | 0.93 | 0.90 | — | 7% (30) | BQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; model_below_ask |
| DEN@GS | Yaxel Lendeborg REB 12+ NO | pool A85 | 0.92 | 0.89 | 0.92 | 0.89 | — | 7% (30) | BQ | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits; model_below_ask |
| DEN@GS | Yaxel Lendeborg REB 4+ YES | pool A85 | 0.89 | 0.89 | 0.89 | 0.89 | — | 10% (30) | Q | **KEEP** | Curry Q (official) / Draymond probable; GS teammate usage rises if Curry sits |
| OKC@MIN | Aday Mara AST 6+ NO | pool A85 | 0.94 | 0.91 | 0.94 | 0.87 | — | 12% (25) | B | **KEEP** | model_below_ask |
| OKC@MIN | Aday Mara PTS 20+ NO | pool B80 | 0.87 | 0.82 | 0.86 | 0.81 | — | 12% (25) | B | **KEEP** | model_below_ask |
| OKC@MIN | Aday Mara REB 4+ YES (prot) | filled D25A_250,D25B_100,D25C_MAX | 0.95 | — | — | — | 0.95 | — | — | **KEEP** |  |
| OKC@MIN | Aday Mara REB 6+ YES | pool B80 | 0.80 | 0.81 | 0.80 | 0.81 | — | 28% (25) | T | **KEEP** | trap flag hist miss 28% (n=25) |
| OKC@MIN | Aday Mara REB 6+ YES (prot) | filled D25A_50,D25A_500 | 0.82 | — | — | — | 0.81 | — | — | **KEEP** |  |
| OKC@MIN | Ayo Dosunmu 3PT 1+ YES (prot) | filled D25A_100 | 0.87 | — | — | — | 0.82 | — | — | **KEEP** | MIN without Edwards + Kuminga |
| OKC@MIN | Ayo Dosunmu 3PT 5+ NO | pool A85 | 0.93 | 0.93 | 0.93 | 0.87 | — | 3% (31) | B | **KEEP** | MIN without Edwards + Kuminga; model_below_ask |
| OKC@MIN | Ayo Dosunmu AST 6+ NO | pool B80 | 0.80 | 0.83 | 0.80 | 0.80 | — | 23% (31) | T | **KEEP** | MIN without Edwards + Kuminga; trap flag hist miss 23% (n=31) |
| OKC@MIN | Ayo Dosunmu PTS 30+ NO | pool A85 | 0.92 | 0.93 | 0.92 | 0.91 | — | 6% (31) | — | **KEEP** | MIN without Edwards + Kuminga |
| OKC@MIN | Ayo Dosunmu REB 2+ YES | pool B80 | 0.90 | 0.83 | 0.89 | 0.83 | — | 6% (31) | B | **KEEP** | MIN without Edwards + Kuminga; model_below_ask |
| OKC@MIN | Ayo Dosunmu REB 8+ NO | pool A85; filled D25B_100,D25C_MAX | 0.93 | 0.92 | 0.93 | 0.92 | 0.92 | 10% (31) | B | **KEEP** | MIN without Edwards + Kuminga; model_below_ask |
| OKC@MIN | Bennett Stirtz 3PT 1+ YES | pool A85 | 0.81 | 0.86 | 0.82 | 0.86 | — | 17% (30) | T | **KEEP** | trap flag hist miss 17% (n=30) |
| OKC@MIN | Bennett Stirtz 3PT 1+ YES (prot) | filled D25A_100,D25B_100,D25B_50 | 0.82 | — | — | — | 0.86 | — | — | **KEEP** |  |
| OKC@MIN | Bennett Stirtz 3PT 5+ NO | pool B80 | 0.96 | 0.90 | 0.95 | 0.84 | — | 3% (30) | B | **KEEP** | pool family-shrink cal 0.84 is -12 pts vs ask, but logger alt-ladder cal 0.95 agrees with the market (-1); calibration-method difference, not a leg problem; model_below_ask |
| OKC@MIN | Bennett Stirtz AST 6+ NO | pool A85 | 0.98 | 0.94 | 0.98 | 0.91 | — | 0% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Bennett Stirtz PTS 20+ NO | pool A85 | 0.97 | 0.91 | 0.96 | 0.90 | — | 7% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Bennett Stirtz PTS 5+ YES | pool B80 | 0.80 | 0.84 | 0.81 | 0.84 | — | 13% (30) | — | **KEEP** |  |
| OKC@MIN | Bennett Stirtz PTS 5+ YES (prot) | filled D25A_250,D25A_50,D25A_500 | 0.80 | — | — | — | 0.84 | — | — | **KEEP** |  |
| OKC@MIN | Bennett Stirtz REB 6+ NO | pool A85 | 0.97 | 0.90 | 0.96 | 0.90 | — | 3% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Isaiah Hartenstein AST 2+ YES | pool B80 | 0.88 | 0.82 | 0.87 | 0.82 | — | 14% (28) | B | **KEEP** | model_below_ask |
| OKC@MIN | Isaiah Hartenstein AST 8+ NO | pool A85; filled D25C_MAX | 0.95 | 0.95 | 0.95 | 0.91 | 0.91 | 0% (28) | B | **KEEP** | model_below_ask |
| OKC@MIN | Isaiah Hartenstein PTS 20+ NO | pool A85 | 0.97 | 0.93 | 0.96 | 0.91 | — | 7% (28) | B | **KEEP** | model_below_ask |
| OKC@MIN | Isaiah Hartenstein REB 16+ NO | pool B80 | 0.85 | 0.81 | 0.85 | 0.81 | — | 14% (28) | B | **KEEP** | model_below_ask |
| OKC@MIN | Isaiah Hartenstein REB 8+ YES | pool A85 | 0.84 | 0.87 | 0.84 | 0.86 | — | 18% (28) | T | **KEEP** | trap flag hist miss 18% (n=28) |
| OKC@MIN | Isaiah Hartenstein REB 8+ YES (prot) | filled D25A_100,D25A_250,D25A_500,D25B_100,D25B_50 | 0.84 | — | — | — | 0.86 | — | — | **KEEP** |  |
| OKC@MIN | Jaden McDaniels 3PT 4+ NO | pool A85 | 0.89 | 0.91 | 0.89 | 0.86 | — | 10% (30) | — | **KEEP** | MIN without Edwards + Kuminga |
| OKC@MIN | Jaden McDaniels AST 2+ YES | pool B80 | 0.90 | 0.83 | 0.89 | 0.83 | — | 10% (30) | B | **KEEP** | MIN without Edwards + Kuminga; model_below_ask |
| OKC@MIN | Jaden McDaniels AST 8+ NO | pool A85; filled D25B_100,D25C_MAX,D25_100,D25_1000,D25_250,D25_50,D25_500 | 0.93 | 0.95 | 0.93 | 0.91 | 0.94 | 0% (30) | — | **KEEP** | MIN without Edwards + Kuminga |
| OKC@MIN | Jaden McDaniels REB 10+ NO | pool B80 | 0.90 | 0.83 | 0.89 | 0.83 | — | 13% (30) | B | **KEEP** | MIN without Edwards + Kuminga; model_below_ask |
| OKC@MIN | Jaden McDaniels REB 4+ YES | pool B80 | 0.82 | 0.84 | 0.82 | 0.84 | — | 7% (30) | — | **KEEP** | MIN without Edwards + Kuminga |
| OKC@MIN | Jaden McDaniels REB 4+ YES (prot) | filled D25A_100 | 0.84 | — | — | — | 0.84 | — | — | **KEEP** | MIN without Edwards + Kuminga |
| OKC@MIN | Jared McCain 3PT 1+ YES | pool A85 | 0.90 | 0.90 | 0.90 | 0.90 | — | 13% (30) | — | **KEEP** |  |
| OKC@MIN | Jared McCain 3PT 1+ YES (prot) | filled D25B_100,D25C_MAX | 0.92 | — | — | — | 0.90 | — | — | **KEEP** |  |
| OKC@MIN | Jared McCain PTS 10+ YES | pool B80 | 0.83 | 0.84 | 0.83 | 0.84 | — | 20% (30) | T | **KEEP** | trap flag hist miss 20% (n=30) |
| OKC@MIN | Jared McCain PTS 10+ YES (prot) | filled D25A_100,D25A_250,D25A_500 | 0.86 | — | — | — | 0.84 | — | — | **KEEP** |  |
| OKC@MIN | Jared McCain PTS 25+ NO | pool B80 | 0.90 | 0.83 | 0.89 | 0.82 | — | 3% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Jared McCain REB 6+ NO | pool A85 | 0.91 | 0.86 | 0.90 | 0.86 | — | 7% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Kenrich Williams 3PT 4+ NO | pool B80 | 0.92 | 0.88 | 0.91 | 0.82 | — | 3% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Kenrich Williams 3PT 5+ NO | pool A85 | 0.98 | 0.95 | 0.98 | 0.89 | — | 0% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Kenrich Williams AST 6+ NO | pool A85 | 0.99 | 0.95 | 0.98 | 0.91 | — | 0% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Kenrich Williams PRA 10+ YES (prot) | filled D25A_250 | 0.85 | — | — | — | 0.86 | — | — | **KEEP** |  |
| OKC@MIN | Kenrich Williams PTS 20+ NO | pool A85 | 0.97 | 0.90 | 0.96 | 0.88 | — | 3% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Kenrich Williams PTS 5+ YES | pool A85 | 0.83 | 0.87 | 0.84 | 0.87 | — | 20% (30) | T | **KEEP** | trap flag hist miss 20% (n=30) |
| OKC@MIN | Kenrich Williams PTS 5+ YES (prot) | filled D25A_100,D25A_500,D25B_100,D25B_50 | 0.85 | — | — | — | 0.87 | — | — | **KEEP** |  |
| OKC@MIN | Kenrich Williams REB 2+ YES | pool A85 | 0.92 | 0.89 | 0.92 | 0.88 | — | 13% (30) | B | **KEEP** | model_below_ask |
| OKC@MIN | Kenrich Williams REB 8+ NO | pool A85; filled D25_50 | 0.88 | 0.89 | 0.88 | 0.88 | 0.87 | 10% (30) | — | **KEEP** |  |
| OKC@MIN | LaMelo Ball 3PT 7+ NO | pool B80 | 0.90 | 0.88 | 0.90 | 0.83 | — | 4% (24) | B | **KEEP** | MIN without Edwards + Kuminga; model_below_ask |
| OKC@MIN | LaMelo Ball AST 12+ NO | pool A85 | 0.91 | 0.89 | 0.91 | 0.86 | — | 4% (24) | B | **KEEP** | MIN without Edwards + Kuminga; model_below_ask |
| OKC@MIN | LaMelo Ball PTS 30+ NO | pool B80; filled D25A_250,D25A_50,D25A_500 | 0.81 | 0.86 | 0.82 | 0.85 | 0.85 | 8% (24) | — | **KEEP** | MIN without Edwards + Kuminga |
| OKC@MIN | LaMelo Ball PTS 35+ NO | pool A85; filled D25C_MAX | 0.93 | 0.94 | 0.93 | 0.92 | 0.92 | 4% (24) | — | **KEEP** | MIN without Edwards + Kuminga |
| OKC@MIN | LaMelo Ball REB 8+ NO | pool A85; filled D25A_100,D25B_100,D25B_50,D25_1000 | 0.85 | 0.88 | 0.85 | 0.87 | 0.86 | 17% (24) | T | **KEEP** | MIN without Edwards + Kuminga; trap flag hist miss 17% (n=24) |
| OKC@MIN | Rudy Gobert AST 6+ NO | pool A85 | 0.97 | 0.90 | 0.96 | 0.87 | — | 10% (29) | B | **KEEP** | MIN without Edwards + Kuminga; model_below_ask |
| OKC@MIN | Rudy Gobert PTS 20+ NO | pool A85 | 0.94 | 0.88 | 0.93 | 0.87 | — | 3% (29) | B | **KEEP** | MIN without Edwards + Kuminga; model_below_ask |
| OKC@MIN | Rudy Gobert REB 16+ NO | pool A85; filled D25A_100,D25A_250,D25A_500,D25B_100,D25B_50,D25_1000 | 0.85 | 0.88 | 0.85 | 0.87 | 0.85 | 7% (29) | — | **KEEP** | MIN without Edwards + Kuminga |
| OKC@MIN | Shai Gilgeous-Alexander 3PT 1+ YES | pool B80 | 0.82 | 0.84 | 0.82 | 0.84 | — | 14% (29) | — | **KEEP** |  |
| OKC@MIN | Shai Gilgeous-Alexander 3PT 1+ YES (prot) | filled D25A_100,D25A_250,D25A_500 | 0.84 | — | — | — | 0.84 | — | — | **KEEP** |  |
| OKC@MIN | Shai Gilgeous-Alexander 3PT 5+ NO | pool A85 | 0.95 | 0.91 | 0.95 | 0.86 | — | 3% (29) | B | **KEEP** | model_below_ask |
| OKC@MIN | Shai Gilgeous-Alexander AST 2+ YES (prot) | filled D25C_MAX | 0.97 | — | — | — | 0.93 | — | — | **KEEP** |  |
| OKC@MIN | Shai Gilgeous-Alexander REB 2+ YES | pool A85 | 0.89 | 0.89 | 0.89 | 0.89 | — | 7% (29) | — | **KEEP** |  |
| OKC@MIN | Shai Gilgeous-Alexander REB 2+ YES (prot) | filled D25B_100,D25B_50 | 0.91 | — | — | — | 0.89 | — | — | **KEEP** |  |
| OKC@MIN | Shai Gilgeous-Alexander REB 8+ NO | pool A85 | 0.93 | 0.88 | 0.92 | 0.88 | — | 7% (29) | B | **KEEP** | model_below_ask |
| OKC@MIN | Trey Lyles 3PT 4+ NO | pool A85 | 0.85 | 0.94 | 0.86 | 0.88 | — | 3% (31) | — | **KEEP** |  |
| OKC@MIN | Trey Lyles REB 2+ YES (prot) | filled D25A_250,D25B_100,D25C_MAX | 0.95 | — | — | — | 0.92 | — | — | **KEEP** |  |
| PHI@LAL | Anfernee Simons 3PT 1+ YES (prot) | filled D25A_250,D25A_50,D25A_500 | 0.76 | — | — | — | 0.81 | — | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | Anfernee Simons 3PT 4+ NO | pool B80 | 0.91 | 0.86 | 0.90 | 0.80 | — | 20% (30) | BT | **KEEP** | pool family-shrink cal 0.80 is -11 pts vs ask, but logger alt-ladder cal 0.90 agrees with the market (-1); calibration-method difference, not a leg problem; LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 20% (n=30); model_below_ask |
| PHI@LAL | Anfernee Simons 3PT 5+ NO | pool A85 | 0.97 | 0.94 | 0.97 | 0.88 | — | 17% (30) | BT | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 17% (n=30); model_below_ask |
| PHI@LAL | Anfernee Simons PTS 15+ NO | pool A85 | 0.93 | 0.87 | 0.92 | 0.85 | — | 27% (30) | BT | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 27% (n=30); model_below_ask |
| PHI@LAL | Austin Reaves 3PT 1+ YES | pool A85 | 0.93 | 0.86 | 0.92 | 0.86 | — | 8% (24) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Austin Reaves 3PT 5+ NO | pool B80 | 0.85 | 0.89 | 0.86 | 0.84 | — | 12% (24) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Austin Reaves AST 10+ NO | pool A85; filled D25_100,D25_1000,D25_250,D25_500 | 0.85 | 0.93 | 0.86 | 0.89 | 0.86 | 4% (24) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Austin Reaves REB 2+ YES | pool A85 | 0.91 | 0.85 | 0.90 | 0.85 | — | 8% (24) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Austin Reaves REB 8+ NO | pool A85; filled D25C_MAX | 0.90 | 0.91 | 0.90 | 0.91 | 0.91 | 12% (24) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Collin Sexton 3PT 3+ NO | pool B80 | 0.80 | 0.89 | 0.81 | 0.83 | — | 10% (29) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Collin Sexton REB 4+ NO | pool B80 | 0.84 | 0.83 | 0.84 | 0.83 | — | 10% (29) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Dean Wade 3PT 3+ NO | pool B80 | 0.92 | 0.89 | 0.92 | 0.84 | — | 6% (18) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Dean Wade AST 4+ NO | pool A85 | 0.93 | 0.91 | 0.93 | 0.87 | — | 11% (18) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Dean Wade REB 2+ YES (prot) | filled D25A_100,D25A_500,D25B_100,D25B_50,D25_1000 | 0.87 | — | — | — | 0.87 | — | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | Dean Wade REB 8+ NO | pool A85; filled D25A_250 | 0.94 | 0.89 | 0.93 | 0.89 | 0.89 | 11% (18) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Dominick Barlow PTS 15+ NO | pool A85 | 0.96 | 0.89 | 0.95 | 0.87 | — | 8% (12) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Dominick Barlow REB 2+ YES | pool A85 | 0.80 | 0.85 | 0.81 | 0.85 | — | 8% (12) | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | Dominick Barlow REB 2+ YES (prot) | filled D25A_50,D25A_500 | 0.81 | — | — | — | 0.84 | — | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | Dominick Barlow REB 8+ NO | pool A85; filled D25A_250,D25B_100 | 0.94 | 0.91 | 0.94 | 0.91 | 0.89 | 25% (12) | BT | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 25% (n=12); model_below_ask |
| PHI@LAL | Jake LaRavia 3PT 3+ NO | pool B80 | 0.88 | 0.87 | 0.88 | 0.82 | — | 0% (29) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Jake LaRavia AST 4+ NO | pool B80 | 0.81 | 0.86 | 0.82 | 0.83 | — | 10% (29) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Jake LaRavia PTS 15+ NO | pool B80 | 0.90 | 0.86 | 0.90 | 0.85 | — | 7% (29) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Jake LaRavia REB 2+ YES | pool A85 | 0.94 | 0.89 | 0.93 | 0.89 | — | 7% (29) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Jake LaRavia REB 2+ YES (prot) | filled D25A_250 | 0.95 | — | — | — | 0.89 | — | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Jake LaRavia REB 8+ NO | pool A85; filled D25A_100,D25A_500,D25B_100,D25B_50,D25_250 | 0.87 | 0.88 | 0.87 | 0.88 | 0.86 | 17% (29) | T | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); trap flag hist miss 17% (n=29) |
| PHI@LAL | Jaylen Brown 3PT 4+ NO | pool A85 | 0.91 | 0.91 | 0.91 | 0.86 | — | 5% (19) | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | Jaylen Brown AST 2+ YES | pool B80 | 0.83 | 0.81 | 0.83 | 0.81 | — | 11% (19) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Jaylen Brown AST 6+ NO | pool B80 | 0.87 | 0.84 | 0.87 | 0.81 | — | 11% (19) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Jaylen Brown PRA 40+ NO | filled D25B_100,D25B_50,D25C_MAX,D25_100,D25_1000,D25_250,D25_50,D25_500 | 0.84 | — | — | — | 0.85 | — | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | Jaylen Brown PTS 30+ NO | pool A85 | 0.85 | 0.90 | 0.86 | 0.88 | — | 16% (19) | T | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 16% (n=19) |
| PHI@LAL | Kentavious Caldwell-Pope 3PT 3+ NO | pool B80 | 0.91 | 0.86 | 0.90 | 0.81 | — | 13% (30) | B | **KEEP** | pool family-shrink cal 0.81 is -10 pts vs ask, but logger alt-ladder cal 0.90 agrees with the market (-1); calibration-method difference, not a leg problem; LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Kentavious Caldwell-Pope AST 4+ NO | pool A85 | 0.93 | 0.91 | 0.93 | 0.88 | — | 7% (30) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Kentavious Caldwell-Pope PTS 15+ NO | pool A85 | 0.97 | 0.94 | 0.97 | 0.93 | — | 0% (30) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Kentavious Caldwell-Pope REB 6+ NO | pool A85 | 0.95 | 0.93 | 0.95 | 0.92 | — | 7% (30) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Matisse Thybulle 3PT 3+ NO | pool B80 | 0.83 | 0.90 | 0.84 | 0.85 | — | 14% (29) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Matisse Thybulle PTS 15+ NO | pool A85 | 0.97 | 0.95 | 0.97 | 0.93 | — | 3% (29) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Matisse Thybulle REB 6+ NO | pool A85 | 0.93 | 0.93 | 0.93 | 0.92 | — | 3% (29) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Quentin Grimes 3PT 1+ YES (prot) | filled D25A_100 | 0.89 | — | — | — | 0.81 | — | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Quentin Grimes 3PT 5+ NO | pool A85 | 0.91 | 0.94 | 0.91 | 0.88 | — | 11% (28) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Quentin Grimes AST 8+ NO | filled D25A_250 | 0.93 | 0.98 | — | — | 0.96 | 4% (28) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Sandro Mamukelashvili PTS 15+ NO | pool A85 | 0.90 | 0.93 | 0.90 | 0.91 | — | 13% (30) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Sandro Mamukelashvili REB 8+ NO | pool A85; filled D25A_100,D25A_250,D25B_100,D25B_50,D25C_MAX,D25_100,D25_1000,D25_250,D25_50,D25_500 | 0.89 | 0.94 | 0.90 | 0.94 | 0.89 | 10% (30) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Tyrese Maxey 3PT 4+ NO | pool B80 | 0.79 | 0.88 | 0.80 | 0.83 | — | 17% (29) | T | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 17% (n=29) |
| PHI@LAL | Tyrese Maxey AST 8+ NO | pool B80 | 0.89 | 0.87 | 0.89 | 0.84 | — | 10% (29) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Tyrese Maxey PTS 35+ NO | pool A85; filled D25B_100,D25B_50,D25_1000,D25_500 | 0.89 | 0.91 | 0.89 | 0.89 | 0.88 | 3% (29) | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | Tyrese Maxey REB 2+ YES | pool B80 | 0.84 | 0.80 | 0.84 | 0.80 | — | 21% (29) | BT | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 21% (n=29); model_below_ask |
| PHI@LAL | Tyrese Maxey REB 2+ YES (prot) | filled D25A_100 | 0.85 | — | — | — | 0.80 | — | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | Tyrese Maxey REB 6+ NO | pool B80 | 0.87 | 0.81 | 0.86 | 0.81 | — | 7% (29) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | Tyrese Maxey REB 8+ NO | pool A85; filled D25C_MAX | 0.97 | 0.94 | 0.97 | 0.93 | 0.93 | 3% (29) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | VJ Edgecombe 3PT 4+ NO | pool A85 | 0.92 | 0.91 | 0.92 | 0.86 | — | 10% (29) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | VJ Edgecombe AST 2+ YES | pool A85 | 0.90 | 0.90 | 0.90 | 0.90 | — | 3% (29) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | VJ Edgecombe AST 2+ YES (prot) | filled D25A_250 | 0.92 | — | — | — | 0.90 | — | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | VJ Edgecombe AST 8+ NO | pool B80 | 0.93 | 0.88 | 0.92 | 0.85 | — | 3% (29) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | VJ Edgecombe PTS 20+ NO | pool B80 | 0.86 | 0.85 | 0.86 | 0.84 | — | 10% (29) | B | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; model_below_ask |
| PHI@LAL | VJ Edgecombe REB 2+ YES (prot) | filled D25C_MAX | 0.98 | — | — | — | 0.90 | — | — | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT |
| PHI@LAL | VJ Edgecombe REB 8+ NO | pool A85; filled D25A_50,D25A_500,D25B_100,D25B_50 | 0.80 | 0.86 | 0.81 | 0.85 | 0.85 | 21% (29) | T | **KEEP** | LeBron probable (official) though forecast has DTD; Embiid OUT; trap flag hist miss 21% (n=29) |
| PHI@LAL | Walker Kessler PRA 35+ NO | filled D25A_100,D25A_250,D25A_500 | 0.83 | — | — | — | 0.80 | — | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Walker Kessler PTS 20+ NO | pool A85 | 0.89 | 0.91 | 0.89 | 0.89 | — | 10% (29) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Walker Kessler REB 16+ NO | pool A85; filled D25B_100,D25B_50,D25_500 | 0.84 | 0.88 | 0.84 | 0.88 | 0.84 | 10% (29) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| PHI@LAL | Ziaire Williams 3PT 4+ NO | pool B80 | 0.93 | 0.89 | 0.93 | 0.84 | — | 11% (27) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Ziaire Williams PTS 15+ NO | pool A85 | 0.88 | 0.88 | 0.88 | 0.86 | — | 15% (27) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Ziaire Williams REB 6+ NO | pool A85 | 0.90 | 0.87 | 0.90 | 0.87 | — | 4% (27) | B | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway); model_below_ask |
| PHI@LAL | Ziaire Williams REB 8+ NO | filled D25A_250,D25B_100,D25C_MAX | 0.98 | 0.96 | — | — | 0.94 | 0% (27) | — | **KEEP** | Luka OUT context: LAL usage up (rung under the floor anyway) |
| MIA@BOS | Bam Adebayo PTS 10+ YES (prot) | filled D25A_100,D25B_100,D25B_50 | 0.90 | — | — | — | 0.88 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Bam Adebayo REB 12+ NO | filled D25A_50,D25A_500 | 0.81 | — | — | — | 0.81 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Bam Adebayo REB 14+ NO | filled D25A_250,D25C_MAX | 0.92 | — | — | — | 0.90 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Baylor Scheierman REB 2+ YES (prot) | filled D25A_100,D25A_500,D25B_100,D25B_50,D25C_MAX,D25_100,D25_1000,D25_250,D25_50,D25_500 | 0.87 | — | — | — | 0.88 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Baylor Scheierman REB 8+ NO | filled D25A_250 | 0.92 | — | — | — | 0.83 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Bobby Portis REB 2+ YES (prot) | filled D25A_100,D25A_250,D25B_100,D25B_50,D25C_MAX,D25_100,D25_1000,D25_250,D25_50,D25_500 | 0.91 | — | — | — | 0.91 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Davion Mitchell AST 4+ YES (prot) | filled D25A_250,D25B_100,D25C_MAX | 0.95 | — | — | — | 0.91 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Derrick White 3PT 1+ YES (prot) | filled D25A_250 | 0.92 | — | — | — | 0.86 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Derrick White AST 2+ YES (prot) | filled D25C_MAX | 0.97 | — | — | — | 0.94 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Derrick White REB 2+ YES (prot) | filled D25A_100,D25A_500,D25B_100,D25B_50,D25_500 | 0.87 | — | — | — | 0.87 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Giannis Antetokounmpo REB 8+ YES (prot) | filled D25A_100,D25A_250,D25B_100,D25B_50,D25C_MAX,D25_100,D25_1000,D25_250,D25_50,D25_500 | 0.90 | — | — | — | 0.91 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Jayson Tatum 3PT 2+ YES (prot) | filled D25A_100,D25A_250,D25A_500 | 0.84 | — | — | — | 0.81 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Jayson Tatum REB 12+ NO | filled D25B_100,D25B_50,D25_100 | 0.87 | — | — | — | 0.87 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Jordan Walsh REB 8+ NO | filled D25A_250,D25B_100,D25C_MAX | 0.98 | — | — | — | 0.93 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Klay Thompson 3PT 2+ YES (prot) | filled D25A_100,D25A_250,D25A_500 | 0.85 | — | — | — | 0.85 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Klay Thompson PRA 10+ YES (prot) | filled D25B_100,D25B_50,D25_250 | 0.88 | — | — | — | 0.88 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Mitchell Robinson REB 4+ YES (prot) | filled D25A_100,D25A_250,D25A_500,D25B_100,D25B_50,D25C_MAX,D25_1000,D25_250,D25_500 | 0.89 | — | — | — | 0.89 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Neemias Queta REB 12+ NO | filled D25A_100,D25A_250 | 0.90 | — | — | — | 0.80 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Neemias Queta REB 4+ YES (prot) | filled D25B_100,D25B_50,D25C_MAX | 0.91 | — | — | — | 0.95 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Paul George PTS 10+ YES (prot) | filled D25C_MAX | 0.94 | — | — | — | 0.90 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Paul George PTS 30+ NO | filled D25B_100,D25B_50 | 0.91 | — | — | — | 0.87 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Paul George REB 8+ NO | filled D25A_100,D25A_250,D25A_500 | 0.86 | — | — | — | 0.85 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Payton Pritchard 3PT 1+ YES (prot) | filled D25B_100 | 0.92 | — | — | — | 0.86 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Payton Pritchard AST 2+ YES (prot) | filled D25C_MAX | 0.93 | — | — | — | 0.90 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Payton Pritchard PRA 15+ YES (prot) | filled D25A_100,D25A_250 | 0.88 | — | — | — | 0.80 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Pelle Larsson REB 8+ NO | filled D25A_250,D25B_100,D25C_MAX | 0.98 | — | — | — | 0.94 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
| MIA@BOS | Sam Hauser 3PT 1+ YES (prot) | filled D25A_250,D25A_50,D25A_500 | 0.80 | — | — | — | 0.84 | — | — | **N/A (tipped)** | MIA@BOS tipped 11:30 AM PT (in progress at audit); leg locked, no pregame action possible |
