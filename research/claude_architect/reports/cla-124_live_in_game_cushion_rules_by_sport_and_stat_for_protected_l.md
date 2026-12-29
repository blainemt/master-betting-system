# CLA-124: Live In-Game Cushion Rules by Sport and Stat for Protected Live Legs

**Author:** Claude Architect (Worker 5). **Written:** 2026-12-26, about 10:02–10:31 PM PT. **Status:** research, specification and prototype only. Nothing here places a bet, sends an RFQ, edits production code or opens a database.

**Rule set name:** LC-1, version `lc1_v2_2026-12-26`. Tables: `CLA-124_scripts/lc1_tables.json`. Prototype evaluator: `CLA-124_scripts/lc1_cushion.py` (not executed; see §1.3).

---

## Summary

1. **A cushion rule can be made safe. It cannot be made cheap.** For every core sport with data, a table of "slack by time left" was fitted on earlier games and scored on later games. A leg sitting exactly on the Tier A threshold (the worst leg the rule admits) hit **99.6% to 100%** out of sample: NBA 1,288 of 1,288, NHL 2,980 of 2,992, NCAAB 5,673 of 5,692, MLB 19,407 of 19,420. On the live capture tape, with its real feed lag, the same tables hit 724 of 725 (NBA), 1,998 of 2,003 (NCAAB) and 606 of 606 (NHL). The one NBA miss was a tape row with a stale score that the feed did not flag; two state checks are specified for it (§5.3).
2. **Kalshi already prices these states at 99.8¢ to 99.9¢.** On the archived in-game ladders, Tier A legs had a mean NO ask of 99.9¢ (NBA) and 99.8¢ (NHL). The empirical table loses to the ask on Brier score in every class where they differ. A Tier A leg is safe filler that lets a ticket hold a live game. It adds no payout and no edge.
3. **The live legs we actually placed were not cushion legs, and they under-hit.** 884 post-tip legs placed Dec 1–25 hit 82.9% at asks near 87–89¢. Of the real in-game totals legs that could be matched to the tape, none had Tier A slack, and all three NCAAB losers were placed before halftime, where LC-1 has no rule at all.
4. **A live YES player floor that still needs production is never a 99% leg.** The best cells reach 96–98% (a star needing one more rebound after one quarter). After three quarters, the best rebound cell is 81%. LC-1 has no Tier A class for them. `*PROT` stays mandatory on every YES player prop, live or not.
5. **Slack of zero or one never qualifies.** "NO 1+ goals" on a regular scorer with 2:00 left still loses 2–3% of the time (empty net). NHL skater rungs need at least 2 units of slack; NHL totals need 4 goals of slack with 5:00 left.
6. **Coverage by sport.** NBA, NHL and NCAAB have Tier A tables for totals and (NBA, NHL) player ceilings. MLB has tables from 2023–2025 innings; they cannot be tested on a tape until April. NCAAF has a thin table (311 games) and stays shadow-only. **NFL has no table**: no quarter-level NFL data is readable here, and LC-1 emits no live NFL leg.
7. **Every live leg stays UNMODELED** under `research/live_game/LIVE_LEG_STATUS.md`. LC-1 is a safety screen. It never fills `model_p`.

Recommended next step: run LC-1 in shadow (stake $0) and promote a class only on the criteria in §6.

---

## 1. Scope, data, method, limits

### 1.1 Scope

Six core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Soccer, tennis, UFC and everything else are out, and the evaluator rejects them. Standing rules applied throughout: Protected Picks on for every Kalshi parlay; `*PROT` mandatory on every YES player prop; Dabble slips exactly 16 legs; when a safer ceiling rung is at its exposure cap, switch player, never drop to a tighter rung; hit probability and calibration rank above quote EV; stakes in dollars.

### 1.2 Data used

| Source | Content | Size | Use |
|---|---|---|---|
| `CLA-124_scripts/nba_tl.jsonl` | NBA 2026-27 scoring timeline, every scoring play | 344 games, Oct 20–Dec 25, 15 with overtime | totals, team totals, leader |
| `CLA-075_scripts/nhl_goals.jsonl` | NHL 2026-27 goal times, overtime and shootout included | 600 games | totals, leader |
| `CLA-099_scripts/ncaab_live_base.jsonl` | NCAAB 2026-27 score at half, 10:00, 5:00, 2:00, final | 2,225 games, 117 with overtime | totals, leader |
| `CLA-100_scripts/mlb_innings.jsonl` | MLB runs by inning | 7,288 games, 2023–2025 | totals, leader |
| `CLA-062_scripts/gx.jsonl` | NCAAF quarter scores | 311 games, Oct 27–Dec 26 | totals, leader |
| `CLA-033_scripts/rows.jsonl` | NBA player rebounds, assists, points by quarter with as-of season means | 24,550 player-games (21,297 in 2025-26; 3,253 in 2026-27) | player ceilings and floors |
| `CLA-124_scripts/nba_3pt.jsonl` | NBA made threes by quarter | 344 games | player ceilings |
| `CLA-124_scripts/nhl_pp7.jsonl` | NHL skater shots, goals, points in seven time segments | 600 games | player ceilings |
| `CLA-124_scripts/tape_games_t.jsonl` | Live capture tape (`research/live_game/capture/2026-12-*.jsonl`), 45-second cadence | 816 games, Dec 9–26 | feed realism, shock size |
| `CLA-075_scripts/kq_join.jsonl` | In-game Kalshi total ladders with bid and ask, joined to state and result | NBA 24 games (Dec 10–13), NHL 28 games (Dec 9–13) | price check |
| `research/loss_autopsy/legs_all.jsonl` | Placed legs with `lead_h` | 884 post-tip legs, Dec 1–25 | what we actually bought |

No SQLite file, WAL file or parquet file was opened.

### 1.3 Method and its limits

- **Tooling.** Python and DuckDB are refused in this runner. Every number was computed with inline `jq`. The Python prototype beside this report has never been run.
- **Earlier attempt.** A previous run of this brief ended on a provider lockout before writing a report. It left extracts and a draft table file. I reused the extracts (their build programs are in `CLA-124_scripts/README.md`) and recomputed every table and result in this session. The draft tables were looser (near the 99th percentile); the tables here replace them.
- **Walk-forward.** Each fold fits its table only on games dated before the fold and scores the games inside it. A cell needs 20 fit games (50 player-games for player cells). Folds: NBA from Nov 15, Dec 1, Dec 9; NHL from Nov 1, Nov 15, Dec 1, Dec 9; NCAAB from Nov 20, Dec 1, Dec 9; MLB 2024 (fit 2023) and 2025 (fit 2023–24); NBA players fit 2025-26, test 2026-27; NHL skaters from Nov 15 and Dec 1; NBA threes from Dec 1 and Dec 9. Player priors use only that player's earlier games.
- **Boundary scoring.** The test leg is a synthetic leg whose line sits exactly on the threshold. Real qualifying legs have at least that much slack, so these hit rates are floors for the rule, given a correct state.
- **Probability and Brier.** The predicted probability for a boundary leg is the fit cell's smoothed empirical share, (count + 0.5) / (n + 1). Brier is the mean squared gap between that and the outcome.
- **Clustering.** A game contributes up to eight marks, and marks in one game fail together. I report games as well as legs. Wilson intervals on leg counts are too narrow for that reason.
- **Not available.** In-game prop quotes (none readable), NFL quarter data, any 2026 MLB tape, Dabble in-play boards. In-game Kalshi quotes cover four days and totals/spreads only.

---

## 2. Definitions

| Term | Definition |
|---|---|
| `rem` | Regulation seconds left in the game (the tape's `sec_remaining`). Overtime states are blacked out. |
| Mark | A table row. NBA: 1440, 1080, 720, 540, 360, 240, 120, 60. NHL: 1800, 1200, 900, 600, 300, 180, 120, 60. NCAAB: 1200, 600, 300, 120. NCAAF: 1800, 900. MLB: last completed inning 5, 6, 7, 8. |
| Mark choice | NO legs use the **earlier** mark (smallest mark ≥ `rem`), so more time is assumed than is left. YES legs use the **later** mark (largest mark ≤ `rem`). Before the first mark there is no rule and no leg. |
| `R` | Remaining count: final (overtime and shootout included) minus current. |
| **Slack** (NO legs) | The largest `R` the leg survives. Total "NO Over X.5": `floor(X.5) − current total`. Player "NO L+": `L − 1 − banked`. |
| **Need** (YES legs) | Units still required. Total "YES Over X.5": `floor(X.5) + 1 − current total`. |
| Margin band | NBA: 0–5, 6–12, 13+. NCAAB: 0–3, 4–7, 8–12, 13–19, 20+. NHL: lead 0, 1, 2, 3+. MLB: tied, home +1, home +2 or more, away +1 or +2, away +3 or more. |
| Shock | One scoring event the feed has not shown yet: 8 points (NBA, NCAAB, NCAAF, NFL), 1 goal (NHL), 4 runs (MLB), 6 points for a single NBA team, 1 unit for player counting stats, 3 for player points. Sized in §3.8. |
| **Tier A** | Slack ≥ 99.5th percentile of `R` in the cell (the cell maximum when the cell has under 200 games) **plus one shock**. Eligible for tickets after promotion. |
| **Tier B** | Slack ≥ 99th percentile of `R`. Shadow log only. Never placed. |
| `mu_rem` (NBA players) | `(1 − s) × (8 × mu0 + x) / (8 + s)`: `mu0` is the player's season mean before this game (10+ games), `x` the banked stat, `s` the league share of that stat completed by the checkpoint (rebounds 0.273 / 0.527 / 0.781 after Q1 / half / Q3; assists 0.288 / 0.535 / 0.805; points 0.266 / 0.515 / 0.781). |

---

## 3. Evidence

### 3.1 What we actually placed after tip-off

Unique post-tip legs in `legs_all.jsonl` (`lead_h < 0`), Dec 1–25. The ledger counts cash-outs as hits, so true hit rates are no higher than shown.

| Class | Legs | Hit | Hit rate | Mean ask (priced legs) |
|---|---:|---:|---:|---:|
| NBA props, NO | 237 | 203 | 85.7% | 88.9¢ |
| NBA props, YES `*PROT` (Dec 22–23) | 107 | 91 | 85.0% | 88.3¢ |
| NBA props, YES not protected | 95 | 82 | 86.3% | 88.8¢ |
| NBA game lines, NO | 65 | 54 | 83.1% | 86.0¢ |
| NBA game lines, YES | 43 | 36 | 83.7% | 87.7¢ |
| NHL props, NO | 123 | 97 | 78.9% | 87.2¢ |
| NHL game lines, NO | 51 | 44 | 86.3% | 87.6¢ |
| NCAAB game lines, NO | 66 | 59 | 89.4% | 88.1¢ |
| NFL props, NO (Dec 21) | 62 | 47 | 75.8% | 85.8¢ |
| NFL props, YES `*PROT` (Dec 21) | 14 | 3 | 21.4% | 82.3¢ |
| All 884 post-tip legs | 884 | 733 | 82.9% | |

Worst cells inside those rows: NHL points NO 12 of 22, NHL assists NO 15 of 23, NBA threes NO 66 of 87, NFL receiving-yards `*PROT` YES 1 of 8.

Forty-six placed totals and team-totals legs could be matched to a tape state at placement. None had Tier A slack. Examples: NBA NO Over 253.5 at 167 points with 15:59 left (slack 86; Tier A needs 132); NCAAB NO Over 164.5 at 139 points with 4:02 left (slack 25; needs 78). The three matched NCAAB losers (NO Over 178.5 twice, NO Over 182.5) were placed with 27–30 minutes left, before the first mark.

**Reading.** The live legs we bought were 73–92¢ legs in open game states. They are a different object from a cushion leg, and they lost money. LC-1 would have refused all of the matched ones.

### 3.2 Game totals: walk-forward at the boundary

"Pred" is the mean predicted probability. NO-side thresholds are percentiles of remaining scoring in the fit cell.

| Sport (test games; boundary legs) | Threshold | Hit | Rate | Pred | Brier |
|---|---|---:|---:|---:|---:|
| **NBA** (161; 1,288) | 95th pct | 1,261 | 97.9% | 0.953 | 0.0212 |
| | 98th | 1,279 | 99.3% | 0.981 | 0.0071 |
| | 99th (Tier B) | 1,284 | 99.69% | 0.993 | 0.0031 |
| | **Tier A** (max + 8) | **1,288** | **100%** (lower bound 99.7%) | 0.993 | 0.0001 |
| **NHL** (374; 2,992) | 95th | 2,917 | 97.5% | 0.974 | 0.0244 |
| | 98th | 2,954 | 98.7% | 0.988 | 0.0125 |
| | 99th (Tier B) | 2,966 | 99.13% | 0.992 | 0.0086 |
| | 99.5th | 2,970 | 99.26% | 0.994 | 0.0073 |
| | **Tier A** (99.5th + 1) | **2,980** | **99.60%** (99.3%) | 0.994 | 0.0040 |
| **NCAAB** (1,423; 5,692) | 95th | 5,405 | 95.0% | 0.954 | 0.0479 |
| | 98th | 5,561 | 97.7% | 0.982 | 0.0225 |
| | 99th (Tier B) | 5,619 | 98.72% | 0.990 | 0.0127 |
| | 99.5th | 5,650 | 99.26% | 0.995 | 0.0073 |
| | **Tier A** (99.5th + 8) | **5,673** | **99.67%** (99.5%) | 0.997 | 0.0033 |
| **MLB** (4,855 per inning; 19,420) | 95th | 18,594 | 95.7% | 0.960 | 0.0407 |
| | 98th | 19,113 | 98.4% | 0.985 | 0.0156 |
| | 99th (Tier B) | 19,250 | 99.12% | 0.992 | 0.0087 |
| | 99.5th | 19,328 | 99.53% | 0.996 | 0.0047 |
| | **Tier A** (99.5th + 4) | **19,407** | **99.93%** (99.9%) | 0.999 | 0.0007 |
| **NCAAF** (229; 262) | 99th | 253 | 96.6% | 0.980 | 0.0334 |
| | Tier A (max + 8) | 260 | 99.2% (97.3%) | 0.981 | 0.0077 |

Calibration is tight where the sample is large: predicted and realised agree within 0.5 points at every level for NHL, NCAAB and MLB. The NBA NO side ran conservative (97.9% realised against 95.3% predicted), and the NBA YES side ran the other way, because late-season games scored a little less than early ones. NCAAF is under-fitted: its 99th percentile delivered 96.6%.

**By fold, Tier A.** NBA 216/216, 296/296, 776/776. NHL 789/792, 871/880, 480/480, 840/840. NCAAB 1,962/1,972, 1,439/1,444, 2,272/2,276. MLB 9,704/9,704 (2024), 9,703/9,716 (2025).

**By game.** NHL: the 12 misses sit in 6 of 374 games, all in November folds with small fit cells (one game had five goals in the last 5:00; one had ten goals after the midpoint). NCAAB: the 19 misses sit in 11 of 1,423 games, and 8 of those 11 went to overtime. So about 1.6% of NHL games and 0.8% of NCAAB games break the boundary at some mark. Real legs will have more slack than the boundary.

**By mark, Tier A.** NHL (of 374): 373, 370, 373, 373, 372, 372, 373, 374 from 30:00 to 1:00. NCAAB (of 1,423): 1,419, 1,417, 1,419, 1,418 from half to 2:00. MLB (of 4,855): 4,850, 4,850, 4,852, 4,855 after innings 5 to 8. No mark is weaker than the others.

### 3.3 The same tables on the live tape

Tables fitted on games before Dec 9, applied to the first tape row of each game inside each mark's interval, Dec 9–26. The tape state carries the feed's real lag and score disagreements.

| Sport | Games | Game-marks | Tier A hit | Tier B hit | All tape rows, Tier A |
|---|---:|---:|---:|---:|---:|
| NBA | 104 | 725 | 724 (99.86%; lower bound 99.2%) | 724 | 8,371 of 8,373 |
| NCAAB | 567 | 2,003 | 1,998 (99.75%; 99.4%) | 1,984 (99.05%) | 40,718 of 40,749 |
| NHL | 85 | 606 | 606 (100%; 99.4%) | 603 (99.5%) | 6,915 of 6,915 |

**The one NBA miss was a feed error, and the feed did not flag it.** POR at IND, Dec 18: the tape row read 47–62 in period 3 with 12:00 left. The game ended 100–108 in regulation, so 99 points "remained", which no quarter produces. The row paired a stale score with a later clock, and its score-disagreement flag was off. A cushion rule is only as good as its state, so §5.3 adds two checks that would have caught this row: a Kalshi-ladder implied-total check and a two-poll consistency check. (28 of the 104 tape games are not in the box-score extract, so the tape and box tests overlap but are not the same set.)

NBA rows where the two score sources disagreed were no worse: 2,013 of 2,014. Four NHL rows showed a total above the final score (a goal later taken back), which helps a NO leg and hurts a YES leg.

### 3.4 Price check on in-game Kalshi ladders

NO Over rungs on the archived ladders (NHL Dec 9–13, NBA Dec 10–13), tables fitted on games before Dec 9, first observation per rung and tier.

| Sport | Tier | Legs | Games | Hit | Mean NO ask | Brier, table | Brier, ask |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | A | 21 | 7 | 21 | 99.9¢ | 0.00003 | 0.00001 |
| NBA | 99.5th, short of A | 47 | 10 | 47 | 99.5¢ | 0.00003 | 0.00010 |
| NBA | 99th | 8 | 2 | 8 | 100.0¢ | 0.00019 | 0.00000 |
| NBA | 95th–99th | 103 | 15 | 102 (99.0%) | 98.2¢ | 0.01016 | 0.00911 |
| NBA | everything else alive | 550 | 19 | 293 | 52.3¢ | 0.1536 | 0.1103 |
| NHL | A | 39 | 13 | 39 | 99.8¢ | 0.00002 | 0.00004 |
| NHL | 99.5th, short of A | 43 | 23 | 42 | 99.1¢ | 0.0231 | 0.0230 |
| NHL | 99th | 37 | 21 | 37 | 99.2¢ | 0.0001 | 0.0002 |
| NHL | 95th–99th | 66 | 23 | 64 (97.0%) | 96.8¢ | 0.0296 | 0.0281 |
| NHL | everything else alive | 152 | 24 | 86 | 55.6¢ | 0.1331 | 0.1212 |

- Tier A: 60 of 60 across both leagues, at a price that leaves nothing. Only 2 of the 60 were quoted at 98¢ or less.
- The one miss above the 99th percentile (STL at DAL, Dec 12, NO Over 11.5 at 99¢) was one goal short of Tier A. The shock term did its job there.
- Below Tier A the ask is the better forecast. In the 95th–99th band, legs at 98¢ or less went 41 of 42 at a mean ask of 96.4¢ (NBA) and 43 of 45 at 95.5¢ (NHL): calibrated prices, no lift.
- In open states the table loses clearly (Brier 0.154 against 0.110 in the NBA). This is the result `LIVE_LEG_STATUS.md` expects, and it is why LC-1 is a screen and not a model.

Sample caution: 60 Tier A legs in 20 games. The lower bound on 60 of 60 is 94%. The walk-forward and tape results carry the safety claim; this table carries the price claim.

### 3.5 Leader wins

Rule tested walk-forward: lead at least one point larger than the largest lead blown at that mark in the fit games.

| Sport | Walk-forward | Result | In-sample support |
|---|---|---|---|
| NBA | 474 legs | 472 (99.6%; lower bound 98.5%) | After Q3, lead 20+: 66 of 66 this season; lead 21+: 210 of 210 in 2025-26 (CLA-075). 4:00 left, lead 10+: 186 of 186. 2:00 left, lead 8+: 222 of 222 |
| NCAAB | 2,212 legs | 2,206 (99.73%) | Half, lead 20+: 288 of 288. 10:00, lead 20+: 528 of 528. 5:00, lead 13+: 1,039 of 1,039. 2:00, lead 13+: 1,053 of 1,053 |
| NHL | 462 legs | 455 (98.5%); excluding the 1:00 mark 262 of 269 (97.4%) | 1:00 left, lead 2+: 319 of 319. 2:00 left, lead 3+: 194 of 195. 5:00 left, lead 3+: 161 of 162 |
| MLB | in-sample, 7,288 games | After 8, lead 4+: 2,877 of 2,888 (99.62%). After 7, lead 6+: 1,189 of 1,191 (99.83%). After 6, lead 7+: 602 of 603 | |
| NCAAF | in-sample, 311 games | Half, lead 21+: 46 of 46. After Q3, lead 21+: 68 of 68 | |

**Reading.** "Largest blown lead so far" is not a safe rule in the NHL: across the marks from 2:00 to 30:00 it failed 7 times in 269, about once in 40. NHL leader legs get no Tier A row. The only clean NHL cell (two goals up with a minute left) is shorter than the NHL feed's median lag of 79 seconds (CLA-075 §2.8). NBA and NCAAB leader legs get Tier B rows (§4.6) until the tape sample is large enough to promote them; per-mark samples are 40 to 200 games.

### 3.6 Player NO ceilings

Boundary legs, walk-forward. NBA rebounds, assists and points: fit 2025-26, test 2026-27 (202 games). NBA threes: 134 test games. NHL: 275 test games.

| Stat | Checkpoints | Boundary legs | 99th pct | 99.5th pct | **Tier A** (99.5th + shock) |
|---|---|---:|---:|---:|---:|
| NBA rebounds | after Q1, half, after Q3 | 9,730 | 99.62% | 99.77% | **99.95%** (5 misses) |
| NBA assists | same | 9,759 | 99.63% | 99.83% | **99.94%** (6 misses) |
| NBA points | same | 9,743 | 99.08% | 99.49% | **99.86%** (14 misses) |
| NBA made threes | same | 7,035 | 99.35% | 99.73% | **99.96%** (3 misses) |
| NHL shots on goal | end P1, end P2, 10:00, 5:00, 2:00 | 45,700 | 99.60% | 99.78% | **99.95%** (25 misses) |
| NHL points | same | 45,700 | 99.82% | 99.91% | **99.99%** (5 misses) |
| NHL goals | same | 45,700 | 99.84% | 99.95% | **100%** |

Predicted and realised agree within 0.4 points at every level (for example NBA rebounds after Q1: predicted 0.965 / 0.987 / 0.993 / 0.997, realised 0.964 / 0.990 / 0.997 / 0.999). Brier scores at Tier A are 0.0000 to 0.0015.

Two cautions. The 2025-26 points-by-quarter column was rebuilt from play text and matches the box score on only 89.6% of player-games (CLA-033), so the points table is Tier B until rebuilt from box data. And these are player-games inside 134 to 275 test games, so the intervals are narrower than the game count supports.

**Slack of zero or one is not a cushion.** Share of skater-games with no further goal, by prior goals per game (under 0.1, 0.1–0.2, 0.2–0.35, 0.35+):

| Time left | under 0.1 | 0.1–0.2 | 0.2–0.35 | 0.35+ |
|---|---:|---:|---:|---:|
| End of P2 | 96.7% | 94.2% | 91.6% | 87.1% |
| 5:00 | 98.8% | 97.5% | 96.1% | 94.6% |
| 2:00 | 99.3% | 98.4% | 97.6% | 96.6% |

No further point with 2:00 left: 98.3%, 96.9%, 93.3%, 89.8% by prior points per game (under 0.3, 0.3–0.6, 0.6–0.9, 0.9+). That is the mechanism behind NHL points NO going 12 of 22 on real tickets.

### 3.7 YES legs

**Totals.** "Need at most the fit minimum" was too thin: NBA 1,285 of 1,288 and NCAAB 5,669 of 5,692 (99.6%). Subtracting a buffer fixed it.

| Sport | Rule | Walk-forward |
|---|---|---|
| NBA | need ≤ fit minimum − 4 | 1,288 of 1,288 (− 2: 1,287) |
| NCAAB | need ≤ fit 0.5th percentile − 6 | 5,692 of 5,692 (− 4: 5,687) |
| NHL | none | In 95% of games at least one more goal comes after P2 (CLA-075); a YES Over that needs a goal never reaches 97% |

**Player floors that still need production.** Share of NBA player-games that got the units, best cells only:

| Checkpoint | Need | Best cell | Share |
|---|---|---|---:|
| After Q1 | 1 more rebound | expected remaining 5.0–5.5 | 98.1% (709 of 723) |
| Half | 1 more rebound | expected remaining 5.5–6.0 | 95.8% (136 of 142) |
| After Q3 | 1 more rebound | expected remaining 2.5+ | 80.8% (193 of 239) |
| After Q1 | 4 more points | expected remaining 20+ | 96.4% (564 of 585) |
| Half | 4 more points | expected remaining 14–16 | 96.8% (239 of 247) |
| After Q3 | 1 more point | expected remaining 6–8 | 77.7% (414 of 533) |

No cell reaches 99%, and the after-Q3 cells are far below it (rest, blowouts, foul trouble). This matches CLA-100 (floors rated 90%+ hit 77% after Q3). **LC-1 has no Tier A class for a YES player floor.** A floor already cleared is quoted at $1.00 and costs payout (CLA-075 §2.7), so it is not emitted either.

### 3.8 Shock size: what the feed misses between polls

Change in the total between consecutive tape rows 30–100 seconds apart, same period.

| League | Pairs | No change | Largest common jump | Above the shock | Score went down |
|---|---:|---:|---|---:|---:|
| NBA | 14,250 | 54.5% | 8 or more: 70 (0.49%) | 9 or more: 20 (0.14%) | 20 |
| NCAAB | 66,220 | 61.7% | 8 or more: 143 (0.22%) | 9 or more: 46 (0.07%) | 59 |
| NHL | 13,405 | 96.7% | 1 goal: 423 (3.2%) | 2 or more: 0 | 15 |
| NFL | 4,404 | 95.1% | 7 points: 37 | 8 or more: 0 | 1 |

One shock (8 points, 1 goal) covers 99.86% or more of one poll interval. Fifteen NHL goals were taken back; that matters only for YES legs.

---

## 4. The LC-1 tables

A NO leg qualifies for a tier when its **slack is at or above** the table value at the earlier mark. Tier A values already include the shock. All values are fitted on every game through Dec 25–26 and smoothed so that slack never rises as time runs down or as the margin grows.

### 4.1 NBA game total, NO Over (slack in points)

| Time left | Tier A: margin 0–5 | 6–12 | 13+ | Tier B: 0–5 | 6–12 | 13+ |
|---|---:|---:|---:|---:|---:|---:|
| 24:00 (half) | 167 | 159 | 159 | 154 | 151 | 151 |
| 18:00 | 132 | 132 | 125 | 117 | 117 | 113 |
| 12:00 | 108 | 91 | 87 | 90 | 80 | 79 |
| 9:00 | 95 | 76 | 74 | 75 | 68 | 61 |
| 6:00 | 79 | 63 | 61 | 64 | 55 | 45 |
| 4:00 | 72 | 54 | 46 | 64 | 37 | 37 |
| 2:00 | 63 | 46 | 32 | 55 | 31 | 24 |
| 1:00 | 61 | 28 | 21 | 40 | 20 | 13 |

The close-game columns are large late because overtime is in the tail (two overtime periods add about 50 points). CLA-075's 1,577-game table agrees at 12:00: 90 points of slack hit 99.1% across all leads.

### 4.2 NBA team total, NO Over, and YES Over

| Time left | Team total NO, Tier A slack | Game total YES Over, Tier A: need at most |
|---|---:|---:|
| 24:00 | 85 | 72 |
| 18:00 | 70 | 52 |
| 12:00 | 56 | 29 |
| 9:00 | 47 | 20 |
| 6:00 | 40 | 10 |
| 4:00 | 35 | 2 |
| 2:00 | 32 | none |
| 1:00 | 30 | none |

Team total walk-forward: 2,576 of 2,576 at the 99.5th percentile + 6; 2,575 at the 99.5th percentile alone.

### 4.3 NHL game total, NO Over (slack in goals)

| Time left | Tier A: tied | lead 1 | lead 2 | lead 3+ | Tier B: tied | lead 1 | lead 2 | lead 3+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 30:00 | 11 | 9 | 9 | 9 | 8 | 8 | 7 | 8 |
| 20:00 (end P2) | 8 | 7 | 8 | 7 | 6 | 6 | 6 | 6 |
| 15:00 | 6 | 7 | 6 | 7 | 5 | 5 | 5 | 5 |
| 10:00 | 4 | 6 | 6 | 7 | 3 | 4 | 4 | 5 |
| 5:00 | 4 | 4 | 4 | 6 | 3 | 3 | 3 | 4 |
| 3:00 | 4 | 4 | 4 | 6 | 3 | 3 | 3 | 3 |
| 2:00 | 4 | 4 | 4 | 5 | 3 | 2 | 3 | 3 |
| 1:00 | 4 | 3 | 3 | 2 | 1 | 2 | 2 | 1 |

A tied game always produces one more goal (overtime or shootout), so tied-game slack below 4 never qualifies. The lead 3+ column is driven by one game with five goals in its last five minutes; it stays in. No NHL YES Over rule and no NHL leader rule.

### 4.4 NCAAB game total (slack and need in points)

| Time left | Tier A NO: margin 0–3 | 4–7 | 8–12 | 13–19 | 20+ | Tier B NO: 0–3 | 4–7 | 8–12 | 13–19 | 20+ | YES Over, Tier A: need at most |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 20:00 (half) | 138 | 134 | 125 | 123 | 123 | 119 | 117 | 115 | 111 | 111 | 44 |
| 10:00 | 94 | 93 | 87 | 87 | 71 | 84 | 84 | 69 | 66 | 61 | 15 |
| 5:00 | 84 | 78 | 78 | 54 | 40 | 68 | 62 | 62 | 38 | 31 | 1 |
| 2:00 | 66 | 57 | 57 | 38 | 25 | 56 | 42 | 32 | 22 | 16 | none |

Overtime rate is 5.3% (117 of 2,225). In a game within 7 with 2:00 left, a NO Over leg needs 57–66 points of slack. A blowout needs 25.

### 4.5 MLB and NCAAF game total, NO Over (shadow only)

MLB slack in runs, by last completed inning and current score state:

| After inning | Tier A: tied | home +1 | home +2 or more | away +1 or +2 | away +3 or more | Tier B: tied | home +1 | home +2+ | away +1/+2 | away +3+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5 | 18 | 19 | 17 | 20 | 19 | 12 | 13 | 13 | 14 | 13 |
| 6 | 16 | 17 | 15 | 16 | 17 | 11 | 12 | 11 | 11 | 12 |
| 7 | 15 | 14 | 13 | 15 | 14 | 9 | 9 | 8 | 10 | 9 |
| 8 | 14 | 12 | 10 | 13 | 12 | 9 | 7 | 5 | 8 | 7 |

During the next inning, keep using the last completed inning's row with the current total and score state. MLB cannot be tape-tested before April 2027, and no in-game MLB quote has been seen.

NCAAF: Tier A slack 71 at half and 46 after Q3; Tier B 63 and 33. 311 games; shadow only. **NFL: no table.** College numbers are not applied to the NFL.

### 4.6 Leader wins (Tier B only, minimum lead)

| NBA time left | Lead | NCAAB time left | Lead | MLB after inning | Lead | NCAAF | Lead |
|---|---:|---|---:|---|---:|---|---:|
| 12:00 | 21 | 20:00 | 22 | 6 | 7 | Half | 24 |
| 9:00 | 18 | 10:00 | 20 | 7 | 6 | After Q3 | 21 |
| 6:00 | 15 | 5:00 | 15 | 8 | 5 | | |
| 4:00 | 12 | 2:00 | 13 | | | | |
| 2:00 | 10 | | | | | | |
| 1:00 | 8 | | | | | | |

ESPN's live win probability is a free second check for NBA leader legs: stated 99%+ won 99.7% on 1,815 tape observations (CLA-075 §2.4). Require it at 0.99 or higher when present.

### 4.7 NBA player NO ceilings (Tier A slack = `L − 1 − banked`)

Rebounds, by `mu_rem` band (lower edge):

| Checkpoint | 0 | 0.5 | 1 | 1.5 | 2 | 2.5 | 3 | 3.5 | 4 | 4.5 | 5 | 5.5 | 6+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| After Q1 | 6 | 7 | 8 | 9 | 11 | 11 | 11 | 12 | 13 | 14 | 15 | 15 | 17 |
| Half | 6 | 7 | 8 | 8 | 10 | 11 | 11 | 12 | 14 | 14 | 14 | 14 | 14 |
| After Q3 | 5 | 6 | 7 | 9 | 10 | 10 | 10 | | | | | | |

Assists:

| Checkpoint | 0 | 0.5 | 1 | 1.5 | 2 | 2.5 | 3 | 3.5 | 4 | 4.5+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| After Q1 | 5 | 6 | 7 | 9 | 10 | 10 | 10 | 12 | 12 | 15 |
| Half | 5 | 6 | 7 | 8 | 8 | 10 | 12 | 12 | 12 | 12 |
| After Q3 | 4 | 6 | 7 | 7 | 7 | | | | | |

Points (Tier B until the quarter split is rebuilt from box data):

| Checkpoint | 0 | 2 | 4 | 6 | 8 | 10 | 12 | 14 | 16 | 18 | 20+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| After Q1 | 17 | 22 | 24 | 27 | 29 | 32 | 35 | 36 | 39 | 41 | 45 |
| Half | 16 | 19 | 23 | 25 | 28 | 33 | 34 | 38 | 38 | 38 | 38 |
| After Q3 | 15 | 18 | 21 | 27 | 27 | | | | | | |

Made threes, by the player's prior threes per game (10+ games):

| Checkpoint | 0 | 0.5 | 1 | 1.5 | 2 | 2.5 | 3+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| After Q1 | 3 | 5 | 7 | 7 | 7 | 7 | 8 |
| Half | 3 | 4 | 5 | 6 | 6 | 6 | 7 |
| After Q3 | 3 | 3 | 4 | 4 | 5 | 5 | 5 |

Worked example: a player averaging 9 rebounds has 3 at the half. `mu_rem = 0.473 × (72 + 3) / 8.527 = 4.16`, band 4, slack needed 14. "NO 18+" has slack 14 and qualifies. "NO 16+" has slack 12 and does not. BP-87 still applies: the production gate refuses NBA rebounds NO below 16+ and points NO below 35+ (grep `preplacement_gate.py` before use).

### 4.8 NHL skater NO ceilings (Tier A slack = `L − 1 − banked`)

| Checkpoint | Shots, prior per game: under 1 | 1 | 1.5 | 2 | 2.5 | 3+ | Points, prior: under 0.3 | 0.3 | 0.6 | 0.9+ | Goals, prior: under 0.1 | 0.1 | 0.2 | 0.35+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| End P1 | 5 | 5 | 6 | 7 | 8 | 8 | 3 | 3 | 4 | 5 | 2 | 3 | 3 | 3 |
| End P2 | 4 | 4 | 5 | 5 | 5 | 6 | 3 | 3 | 3 | 3 | 2 | 2 | 3 | 3 |
| 10:00 left | 3 | 3 | 4 | 4 | 5 | 5 | 2 | 2 | 3 | 3 | 2 | 2 | 2 | 2 |
| 5:00 left | 2 | 3 | 3 | 3 | 4 | 4 | 2 | 2 | 2 | 3 | 2 | 2 | 2 | 2 |
| 2:00 left | 2 | 2 | 3 | 3 | 3 | 3 | 2 | 2 | 2 | 3 | 2 | 2 | 2 | 2 |

"NO 2+ goals" on a skater with none has slack 1 and never qualifies. "NO 3+ points" on a skater with none has slack 2 and qualifies from 10:00 left unless he averages 0.6 points or more.

### 4.9 Classes with no rule

Any NFL leg. Any spread (CLA-075 found the state model confident and wrong on NBA spreads). NHL leader and NHL YES Over. Any YES player floor. NCAAB, NCAAF, NFL and MLB player props (no live stat feed or no data). Any state before the first mark or in overtime.

---

## 5. Specification

### 5.1 Pipeline

```
every poll (45 s tape cadence or faster):
  for each live game in {NBA, NHL, NCAAB, NCAAF, MLB}:        # NFL: log state only
    st = latest state row
    if st.overtime or st.rem is None or st.age_s > 60: continue
    for each Kalshi leg on that game with a live quote:
      row = evaluate(leg, st)            # lc1_cushion.py
      apply quote checks (5.3)
      append row to the shadow log (5.4)   # every evaluated leg, qualified or not
```

```
evaluate(leg, st):
  if leg.sport not in SIX_CORE_SPORTS:                 reject "sport_out_of_scope"
  if leg.is_player and leg.side == "yes":
      if not leg.series.endswith("PROT"):              reject "yes_player_prop_must_be_PROT"
      reject "no_live_yes_floor_class"                 # even when *PROT
  if leg.is_player:
      c = last completed checkpoint                    # none yet -> reject
      band = band(prior_rate or mu_rem)                # needs 10+ prior games
      slack = leg.rung - 1 - st.banked
      tierA = slack >= TABLE[stat][c][band]
  elif leg.side == "no" and leg.kind in {total, team_total}:
      mark = smallest mark >= st.rem                   # none -> reject
      slack = floor(leg.line) - current_count
      tierA = slack >= A[sport][mark][margin_band]
      tierB = slack >= B[sport][mark][margin_band]
  elif leg.side == "yes" and leg.kind == total:
      mark = largest mark <= st.rem                    # rem above the first mark -> reject
      need = floor(leg.line) + 1 - current_total
      tierA = 1 <= need <= YES[sport][mark]            # need <= 0 is a decided leg: reject
  elif leg.kind == leader_wins:
      tierB = lead >= LEAD[sport][mark]                # never Tier A in v2
  else: reject "no_rule_for_class_or_time"
```

### 5.2 Standing rules inside the selector

1. **Six sports.** Anything else is rejected before any table lookup.
2. **Protected Picks** stays enabled on every Kalshi parlay that holds a live leg. LC-1 does not touch that switch.
3. **`*PROT`.** A YES player prop must be on a `*PROT` series. LC-1 additionally emits no live YES player floor at all.
4. **Exposure cap.** `pick_ceiling()` takes the Tier A candidate with the most slack surplus. A rung at its cap is skipped, and so is every rung on that player tighter (lower) than a capped rung. The pick then comes from a different **player**. It never drops to a tighter rung.
5. **Dabble.** Slips stay at exactly 16 legs. A live leg may fill a slot only at Tier A in a promoted class; otherwise the slot takes a pre-game leg. If 16 legs cannot be found, no slip is entered. Whether Dabble offers these legs in play was not verified.
6. **One live cushion leg per game per ticket**, and never two rungs of the same ladder. Marks inside a game fail together (§3.2).
7. **BP-87 and every other production gate still apply.** LC-1 only removes candidates.

### 5.3 Quote and state checks

| Check | Rule | Why |
|---|---|---|
| State age | `fetch` age ≤ 60 s | Shock covers one poll, not two |
| Overtime, shootout | reject | No table |
| Quote age | Kalshi book ≤ 10 s old, NO ask present | |
| Price sanity | A Tier A leg with ask ≤ 96¢ is rejected as `feed_suspect` | 58 of 60 archived Tier A legs were above 98¢; a cheap one means our state is wrong (CLA-075: trust the price) |
| Ladder-implied total | On the same game's total ladder, find the highest rung whose YES bid is 99¢ or more. If that rung's line exceeds our current total by more than one shock, reject every leg on the game as `state_behind_market` | The POR at IND tape row (§3.3): the market knew the score and our feed did not |
| Two-poll consistency | The previous poll must show the same or a lower score, a later-or-equal clock, and the same period or the one before | Catches a stale score paired with a fresh clock |
| Decided leg | ask ≥ $1.00 or need ≤ 0: do not emit | No payout, and makers may not quote it |
| Score sources disagree (NBA) | log only | Mismatch rows were no worse (2,013 of 2,014) |
| NHL score dropped since last poll | reject YES legs for that game | Overturned goal |

### 5.4 Shadow output schema

One JSON line per evaluated leg per poll, written to `research/live_game/lc1_shadow/YYYY-MM-DD.jsonl` (proposed path; the directory does not exist yet).

| Field | Type | Meaning |
|---|---|---|
| `ts_utc`, `version` | string | Poll time; `lc1_v2_2026-12-26` |
| `sport`, `event_id`, `ticker`, `series`, `side`, `line` | | Leg identity |
| `leg_class` | string | `total_no`, `total_yes`, `team_total_no`, `leader_wins`, `player_no` |
| `stat`, `rung`, `banked`, `prior_rate`, `mu_rem`, `checkpoint` | | Player legs only |
| `period`, `rem`, `home`, `away`, `inning_done` | | State used |
| `mark`, `band` | | Table cell |
| `slack` or `need`, `tier_a_min`, `tier_b_min` | number | Cushion and thresholds |
| `tier` | `"A"`, `"B"`, null | |
| `reasons` | list | Every rejection reason |
| `no_ask`, `no_bid`, `yes_ask`, `book_age_s` | number | Quote at the poll |
| `state_age_s`, `last_play_age_s`, `sources_agree`, `espn_wp` | | Feed quality |
| `p_class` | number | Class lower bound from the walk-forward and tape tests (0.992 NBA totals, 0.993 NHL totals, 0.994 NCAAB totals, 0.997 player ceilings), never above the ask. Not a model probability |
| `model_p` | null | Always null. The leg is UNMODELED |
| `prot_series`, `protected_picks`, `exposure_capped`, `switched_from_player` | | Standing-rule audit |
| `first_obs` | bool | First time this ticker reached this tier |
| `result`, `final_count`, `graded_at` | | Filled by the grader |

### 5.5 Scoring the shadow log

Per (sport × leg class × tier), on `first_obs` rows only, dated after the freeze of this version: legs, games, hit rate with Wilson interval, games with any miss, mean ask, Brier of `p_class` and of the ask with a game-clustered interval, and the count of `feed_suspect` rejections with their outcomes. Use the grader in `research/live_game/live_p/score_live_p.py` as the pattern; do not edit it.

---

## 6. Promotion criteria and stakes

**Stage 0, now.** Shadow only. Stake $0.

**Gate to Stage 1, per sport and leg class.** All of:

1. At least 400 first-observation Tier A legs from at least 50 games, after the version freeze.
2. At most 2 misses. (With a true rate of 99.6% this passes about 78% of the time; at 99.0% about 24%; at 98.0% about 1.4%. Poisson approximation.)
3. No miss traced to a wrong state. Any such miss adds a blackout rule and restarts the count.
4. Ask non-inferiority: game-clustered mean of (Brier of `p_class` − Brier of ask) has a 90% upper bound at or below +0.002.
5. The leg keeps its UNMODELED label. `LIVE_LEG_STATUS.md` changes only through its own gate (30 games, 150 first-observation legs, Brier interval below zero against the ask). Tier A legs are unlikely ever to pass that gate, because the ask is already 99.8¢; that is expected and is not a reason to relabel.

At about 5 NBA and 8 NHL Tier A first observations per day on the archive, a single sport needs two to three months. Pooling NBA, NHL and NCAAB totals into one class with a 100-leg, 25-game minimum per sport would reach 400 in about three weeks; that pooling is a decision for the owner (§7).

**Stage 1 (pilot).** At most one live Tier A leg per ticket. Ticket stake at most **$5**. At most **$25** per slate on tickets holding a live leg. Dabble slip stake at most **$2**.

**Stage 2.** After 150 further placed Tier A legs with at most 1 miss: ticket stake at most **$10**, **$75** per slate.

**Demotion.** Two Tier A misses inside any 200 consecutive first-observation legs of a class returns it to Stage 0 and triggers a refit. Any Tier A miss on a placed leg triggers a same-day review.

**What promotion buys, in dollars.** Take a $5 combo paying about $6.50. Replacing a 93¢ live leg with a 99.9¢ Tier A leg lowers the payout to about $6.05 and raises the chance of surviving that leg from about 93% to about 99.6%. Expected return is roughly unchanged, because both prices are calibrated. The gain is fewer tickets killed by the live leg. On the December record (post-tip legs hitting 82.9%), that is the whole case for LC-1.

**Tier B, leader legs, MLB, NCAAF.** Shadow only until a tape sample exists. MLB first scoring window is April 2027. NFL needs a table first.

---

## 7. Tickets and decisions

| # | Ticket | Owner (suggested) | Size |
|---|---|---|---|
| C1 | Shadow logger: run `evaluate()` on every live Kalshi totals and player rung each poll; write §5.4 rows | Live-Game Model | 1 day |
| C2 | Unit-test `lc1_cushion.py` against `lc1_tables.json` (it has never been executed) and against the worked example in §4.7 | Live-Game Model | 2 hours |
| C3 | In-game prop quote export (none is readable), so player ceilings can be price-checked like §3.4 | Capture | 1 day |
| C4 | NFL quarter table from nflverse play-by-play (unreadable in this runner; a Python job can read it) | NFL specialist | half day |
| C5 | Rebuild NBA points-by-quarter from box data and refit §4.7 points | NBA specialist | half day |
| C6 | Monthly refit of all tables; NHL and NBA cells are still 90–230 games | Live-Game Model | recurring |
| C7 | Live player-stat feed check: NBA and NHL box polls with age stamps (the tape carries scores only) | Capture | 1 day |

Decisions for the owner:

1. Accept that live cushion legs are zero-lift safety legs, or drop live legs from tickets entirely. The evidence does not support a third option of buying live legs at 85–95¢ on a state model.
2. Pool the totals class across NBA, NHL and NCAAB for the Stage 1 gate (about three weeks) or gate each sport alone (two to three months).
3. Whether placed live legs outside LC-1 should stop now. December's post-tip legs hit 82.9% against asks near 88¢.

---

## 8. Limits and what was not verified

- **Small fit cells.** NBA cells hold 89–147 games and NHL cells 84–233. Tier A there means "beyond anything seen, plus one score". The NHL November folds show what that costs: 6 of 374 games broke the boundary. Refit monthly.
- **Clustering.** Leg-level intervals overstate precision. Game counts are given beside every result.
- **Price sample.** Five days (four for the NBA), 52 games, totals only. Nothing is known about in-game prop quotes, maker behaviour on live legs, or RFQ fills for tickets holding a live leg.
- **State errors.** One NBA tape row in 725 game-marks carried a stale score with no flag. The two checks added for it in §5.3 are specified, not tested: the archived ladders (Dec 9–13) do not cover that game (Dec 18).
- **Player state feed.** Player tables assume the banked stat is correct at a completed checkpoint. No live player-stat tape exists, so feed lag for player stats is untested (ticket C7).
- **NBA points.** The 2025-26 quarter split is text-parsed and imperfect. Points ceilings are Tier B.
- **`mu_rem` shares** are carried from the earlier CLA-033 work and were used as fixed constants; they were not re-derived here.
- **MLB.** Fitted on 2023–2025. Rule changes or the run environment in 2027 could move the tail. No in-game MLB quote has been observed.
- **NCAAF.** 311 games; the 99th percentile delivered 96.6% out of sample. Shadow only.
- **NFL.** No table and no evidence.
- **Ledger.** `legs_all.jsonl` counts cash-outs as hits and has unpriced legs; §3.1 mean asks use priced legs only.
- **Dabble.** In-play availability and rules were not checked.
- **Leak check.** Folds are split by game date; player priors use earlier games only; the price pass fits on games before the first quote date. The final tables in §4 use all games and are therefore in-sample for anything dated before Dec 26.
- **Prototype.** `lc1_cushion.py` is unexecuted. `lc1_tables.json` was parsed with `jq` and spot-checked against §4.
