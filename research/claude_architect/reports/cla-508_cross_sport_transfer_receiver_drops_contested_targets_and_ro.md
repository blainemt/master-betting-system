# CLA-508: Cross-sport transfer of receiver drops, contested targets and route role (NFL-11)

**Brief:** CLA-508 (research only). **Written:** 2026-12-28, 00:09–00:35 PT, Claude Architect Worker 4. **Runner:** Claude Code with inline `jq` only (`python3` and DuckDB are refused in this runner, so the Python prototype is **not executed**). **Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. **Data rules:** no SQLite database was opened. Every input is a saved JSONL extract under `research/claude_architect/reports/` or a JSON backtest file. No game dated 2026-12-27 or later was read (the NBA box ends 2026-12-26T03:30Z, i.e. Dec 25 PT; NHL games end Dec 22; NCAAB and NCAAF are filtered to `< 2026-12-27`). Scripts and outputs: `research/claude_architect/reports/CLA-508_scripts/` (see its README).

Persona split used in this report: **Devon** proposes each analog and test, **Maya** red-teams it (leakage, sample size, multiple testing, price traps), and **Sora** logs the cross-domain angle and the open leads.

---

## 0. Verdict (read this first)

1. **The idea transfers as a rule for building ratings, not as a way to pick legs.** NFL-11 splits a receiver's count into three parts. *Route role* is how much he is on the field and running routes. *Targets per route* is how much of the ball he gets while out there. *Drops and contested catches* are how well he converts the ball he gets. All six core sports have the same split: participation × usage per unit of participation × conversion. In every sport the first two parts are stable and the third is noise:

   | Sport | Participation or role (split-half r) | Usage rate (r) | Own conversion (r) | Conversion by others or contest (r) |
   |---|---|---|---|---|
   | NFL WR/TE 2025 (119) | aDOT 0.78 | targets/game 0.78 | catch rate 0.49; YAC/rec 0.39 | PFF drops/contested: snapshot only, no split possible |
   | NCAAF receivers (143) | – | targets/game 0.43 | catch rate 0.31; catch rate on undefended balls 0.28 | **pass-defended share 0.05** |
   | NBA (197) | minutes/game 0.93 | shot attempts/min 0.91; assists/min 0.86 | points per shot attempt 0.41 | **teammates' points per shot attempt 0.22** |
   | NHL skaters (226) | attempts/game F 0.82, D 0.81 | SOG/game 0.70; points/game 0.67 | shooting % 0.32 | **teammates' shooting % 0.15**; blocked share 0.35 F / 0.30 D (0.66 pooled, which is only the F/D split) |
   | MLB | PA and lineup slot rank as the batter model's top gains (`exp_pa` 0.262, `l15_pa_pg` 0.148, `slot` 0.055 for hits) | – | – | BABIP/xBA gap: not on disk (season archived) |
   | NCAAB | not measured here (ESPN play-by-play has no contest or defender field) | – | – | – |

2. **No conversion or contest feature beats the Kalshi price in any sport measured.** The panels are 9,567 priced NBA legs (Dec 3–25, 88 games) and 2,069 priced NHL points legs (Dec 3–21, 99 games). Across 28 walk-forward logistic offsets on top of the price, **none improved out-of-sample Brier at t ≥ 1.96**. The best was t 1.65. Two hurt: NBA teammate-luck on assists NO at t −2.89, and NHL shot volume on points NO at t −1.94. The pre-registered direction tests were all null:
   - **NBA points legs and own scoring luck.** YES legs of hot scorers ran −0.1 ± 2.3 pp against the price (295 legs).
   - **NBA assists legs and teammates' shooting luck** (the "drops by others" analog). YES legs with hot teammates ran −1.3 ± 2.7 pp (212).
   - **NBA minutes volatility** (route-role instability). YES legs of the most volatile third ran −3.9 to +1.0 pp across markets, all inside 2 SE.
   - **NHL points NO legs and teammates' shooting luck.** The hot-teammate minus cold-teammate contrast was +1.9 pp. That is the predicted sign, at z ≈ 0.6.
   - **NHL blocked share** (the contested analog). The most-blocked third ran −2.2 ± 1.7 pp on NO legs.
   - **NCAAB totals and three-point luck.** The test-window means were −1.91 / −2.01 / −0.38 points. That is the opposite order from the prediction.
3. **One shadow lead, below the bar.** I found it after the fact, so it is a lead and not a result. On NBA YES legs priced at 90c or more, all four markets pooled, the price did worse when the player's teammates had been shooting hot over the last 8 games:
   - Hot teammates (top third): 88.7% hit vs the price, −4.1 ± 2.6 pp (186 legs).
   - Cold teammates (bottom third): 96.4% hit, +3.7 ± 1.2 pp (224 legs).
   - The sign holds in all four markets. But the hot-teammate shortfall is −8.3 pp in Dec 3–13 and −0.1 pp in Dec 14–25, so the contrast shrinks from z −2.9 to z −0.9. This brief made about 244 hypothesis looks, which puts the Holm threshold near z 3.7. The lead is logged for a forward check (§6.3) and changes nothing.
4. **NFL, the source sport, stays null after five briefs.** In order: CLA-137 rejected it (0 of 36 tests better inside the 0.90+ YES floor region); CLA-227's skip rule was null; CLA-322 wrote leg rules that came to nothing; CLA-416's post-mortem found 37 of 46 YES misses were volume and 2 were catches. Only 6 of 2,210 quoted receiving rungs reached a 96c YES ask. The two old NO-ceiling shadow flags (deep-role receivers and part-time snap share) still lose to the quote half-spread (CLA-227).
5. **Decision for live use: no change in any sport.** Nothing goes into live parlays, Dabble slips or live model code. The research hold of Dec 27 12:36 PM PT is in force, and any promotion needs Blaine's yes and a forward t ≥ 3.0. Two things are worth wiring into the **shadow** layer only:
   - (a) a *role-stability-first* lint that sorts pool candidates by how stable their volume is, not by recent conversion;
   - (b) a cross-sport **VOLUME / ROLE / CONVERSION / CONVERSION-BY-OTHERS** class for post-mortems.

   The schema is `cla508.rolecv.v1` (§7), with an unexecuted prototype in `CLA-508_scripts/`.

---

## 1. What NFL-11 claims and what transfers

The catalog entry (`research/discovery/niche_micro_stats_catalog.md:49`, NFL-11) proposes PFF `routes`, `route_rate`, `targets`, `contested_targets`, `contested_catch_rate`, `drops`, `drop_rate` and `slot_rate`, plus NGS separation. They feed targets per route, drop rate and contested-target share, aimed at the 90%+ Protected YES floor, the Blow-Up Veto and Dabble prop edge.

Devon's decomposition of any player count leg is:

```
count = participation × usage_rate × conversion
NFL   = routes run    × targets per route × catches per target (1 − drops − contested losses)
```

Here is the analog in each sport, and why each part matters for winning a leg:

| Sport | Participation (route role) | Usage rate (targets per route) | Own conversion (drops) | Contest / conversion by others (contested targets) |
|---|---|---|---|---|
| NFL | routes run; snap share; slot/wide alignment; aDOT | targets per route; target share | catch rate over expected; drops | contested-target share; separation; for QB legs the receivers' drops |
| NCAAF | snap share (not on disk); receiver-game appearances | targets per game | catch rate | pass-defended share (play text "broken up / defended") |
| NBA | minutes; minutes stability | shot attempts per minute; assists per minute; rebound chances | points per shot attempt (TS) | **teammates' finishing** (assists need teammates to make shots); contested shots and rebounds need tracking (`leaguedashptstats`, not on disk) |
| NHL | TOI and PP unit (TOI not in `games.jsonl`; PP share in CLA-340) | attempts and SOG per game | shooting %; on-net share | **teammates' shooting %** (assists); blocked share (the shot is contested at release) |
| NCAAB | minutes | shot attempts per minute | FG%/3P% | teammates' finishing; no contest field in ESPN play-by-play |
| MLB | PA (lineup slot, team implied runs) | balls in play per PA (1 − K% − BB%) | hit rate on balls in play (BABIP), xBA gap | defence and park on balls in play; for pitcher outs legs, the fielders' conversion |

**What kind of leg each part matters for:**

- **Protected star floors (YES, `*PROT`, 96c+)** fail on participation: minutes, snaps, TOI, early exit, blowout. That is CLA-416's 80% volume share in NFL and CLA-111/CLA-117 in NBA. Conversion noise is real but cannot be foreseen before the game. Players whose role is stable are the right candidates to anchor tickets.
- **Right-tail breakouts** need a participation spike (an injury elsewhere, a role change) more than a conversion spike. Conversion spikes are what the raw rate overrates.
- **Tail-total boosters** (NHL NO Over 9.5, NCAAB extreme totals): the team-level conversion analog is team shooting %. The question is whether the market overrates recent hot team shooting. CLA-500 tested NHL; this brief tests NCAAB three-point luck (§3.5).
- **Dabble 16-leg accuracy** depends on every leg, so a lint that removes legs priced off conversion luck would matter. But that only pays off if the market itself misprices them, and §3 says it does not.
- **Combo multiplier efficiency** suffers when legs are correlated. Conversion-by-others ties legs together: teammates who get assists on each other's shots succeed or fail together. That is a dependence effect, not a probability edge. It agrees with CLA-505's finding that "the part that transfers is dependence".
- **Pre-bet and post-mortem auditing** gain a four-way miss label.

---

## 2. Data and methods

### 2.1 Inputs (all read-only extracts; no database)

| Panel | Source file | Rows |
|---|---|---|
| NBA box, 2026-27 | `CLA-501_scripts/nba_box501.jsonl` (ESPN box: minutes, pts, ast, fga, fta per player; team fga/fta) | 344 games, Oct 20 – Dec 25 PT |
| NBA priced legs | `CLA-504_scripts/nba_legs_rank504.jsonl` (Kalshi `KXNBAPTS/AST/REB/3PT` legs with `cp` price probability, `hit`, and the box-name join `nm`) | 10,685, of which **9,567 joined** to as-of features (89.5%; the rest are tickers without a matched name, or players with fewer than 11 prior games) |
| NHL games | `CLA-068_scripts/games.jsonl` (per skater: SOG `s`, missed `m`, blocked `b`, goals, assists) | 600 games; regular season only |
| NHL priced legs | `CLA-340_scripts/legs340.jsonl` (`KXNHLPTS`, ask/bid/`cp`, win `w`) | 2,427, of which **2,069 joined** (2,015 NO, 54 YES), Dec 3–21 |
| NCAAF receivers | `CLA-500_scripts/cfb_rg.jsonl` (receiver-game targets, catches, passes defended, from play text) | 5,220 receiver-games |
| NFL receivers | `CLA-137_scripts/rp.jsonl` (weekly WR/TE/RB lines incl. air yards, YAC) | season 2025 used for reliability |
| NCAAB games | `CLA-061_scripts/feat.jsonl` (as-of four factors with shrunk 3P%, DraftKings close total `ou`, realised total `tot`) | 1,169 eligible games |
| MLB | `research/mlb_specialist/backtests/batter_results_v1.json` (feature gains only) | – |

### 2.2 Feature definitions (exact; all strictly before the game)

**NBA** (`nba_feat508.jsonl`). Rows are the player's games with minutes > 0, sorted by tip time. A row needs at least 11 earlier games. `L8` is the previous 8 games played; `E` is all earlier games before `L8`.
- `tsa` = FGA + 0.44·FTA (true shooting attempts).
- `effS` = (Σ_E pts + 1.13·150) / (Σ_E tsa + 150). This is the player's conversion, shrunk toward the league's 1.13 points per TSA with k = 150 TSA.
- `luck` = (Σ_L8 pts − Σ_L8 tsa · effS) / 8: points per game above what his volume predicts. Tercile cuts (Dec 3–13 legs): −0.193 and 0.991.
- `tm8` = Σ_L8 teammates' points / Σ_L8 teammates' TSA. Teammate values are the team total minus the player, over the same 8 games.
- `tmS` = the same over `E`, shrunk toward 1.13 with k = 600.
- `tmluck` = `tm8 − tmS`. Cuts: −0.006 and 0.034.
- `m8` = mean minutes over L8; `mcv` = SD/mean of L8 minutes. Cuts: 0.132 and 0.196.

**NHL** (`nhl_feat508.jsonl`). Regular-season games only (game-id digits 5–6 = `02`). A row needs at least 13 earlier games. `L10` is the previous 10 games; `E` is all earlier games before that.
- `s10` = SOG per game; `pt10` = points per game.
- `fluck` = (Σ_L10 goals − Σ_L10 SOG · shS) / 10, with shS = (Σ_E g + 0.10·60)/(Σ_E s + 60).
- `bsh` = Σ blocked / Σ (SOG + missed + blocked) over L10.
- `tsh10` = the team's goals excluding the player / the team's SOG excluding the player, over L10.
- `tshS` = the same over `E`, shrunk to 0.10 with k = 400.
- `tmluck` = `tsh10 − tshS`.
- Cuts are taken from legs dated before Dec 13.

**NCAAF.** Per receiver: targets, catches and `pd` (passes defended, broken up, deflected or batted, parsed from ESPN play text; CLA-500 P5). Defended share = pd / targets.

**NCAAB.** `lk` = mean(fav 3P%, dog 3P%, fav allowed 3P%, dog allowed 3P%) − league 3P%. All four are CLA-061's as-of shrunk values; games need at least 5 prior games per team; overtime games are excluded.

### 2.3 Tests

- **Reliability.** Split-half Pearson r between odd- and even-numbered games of each player. Minimums: NBA 8 games and 60 TSA per half; NHL 12 games and 25 SOG per half; NCAAF 12 targets per half; NFL 20 targets per half.
- **Leg tests.** The quantity is hit − `cp` (realised minus price-implied probability), with SE clustered by game. Cuts come from the first window only. Windows are A (NBA Dec 3–13, NHL Dec 3–12) and B (the rest). Results are reported for all legs and for legs with `cp` ≥ 0.80.
- **Walk-forward offset.** On window A, fit a one-parameter logistic offset P = σ(log-odds(cp) + b·z), where z is the feature standardised on A. Apply it unchanged to window B. Report the per-leg Brier gain and a game-clustered paired t.
- **Multiple testing.** I count about 244 hypothesis looks: 144 NBA cells, 24 NHL cells, 28 walk-forward fits, 18 + 24 pooled 90c+ cells and their follow-up, and 6 NCAAB cells. The 26 reliability coefficients are descriptive. Holm at α 0.05 gives a first threshold of p = 0.05/244 = 2.0e-4, about z 3.7. Add all of these to the multiple-testing ledger under NFL-11 (sixth brief).

---

## 3. Results

### 3.1 Reliability ladder (the part that transfers)

| Sport | n players | Metric | Split-half r | Reading |
|---|---|---|---|---|
| NFL 2025 WR/TE | 119 | targets per game | **0.78** | route role and usage are stable |
| | | aDOT (air yards per target) | **0.78** | depth role is stable (CLA-137: aDOT tracks PFF slot/wide at ±0.56–0.58) |
| | | catch rate | 0.49 | partly role (aDOT), partly noise |
| | | YAC per reception | 0.39 | |
| NCAAF | 143 | targets per game | 0.43 | volume is less stable than in the NFL (shorter sample, rotations) |
| | | catch rate | 0.31 | |
| | | catch rate on undefended targets | 0.28 | |
| | | **defended share** (mean 10.8%) | **0.05** | pure noise; half-1 defended share vs half-2 catch rate r −0.08 |
| NBA | 197 | minutes per game | **0.93** | |
| | | TSA per minute | **0.91** | |
| | | assists per minute | **0.86** | |
| | | points per TSA | 0.41 | |
| | | teammates' points per TSA (over the player's games) | **0.22** | |
| NHL | 226 | shot attempts per game (F / D) | **0.82 / 0.81** | |
| | | SOG per game | 0.70 | |
| | | points per game | 0.67 | |
| | | assists per game | 0.57 | |
| | | blocked share, pooled | 0.66 | position artifact |
| | | blocked share, F (180) / D (46) | 0.35 / 0.30 | |
| | | missed share, F / D | 0.26 / 0.15 | matches CLA-498's 0.16 |
| | | shooting % | 0.32 | |
| | | teammates' shooting % | **0.15** | |

**Maya's check.** The implied shrinkage weight is k = n_half·(1 − r)/r. NCAAF defended share has about 20 targets per half and r 0.05, so k is about 380 targets. A receiver would need about two full seasons of targets before his own defended share deserved half weight. The NBA teammate conversion has a median of about 116 TSA per half for the player, but the teammates' TSA is about 4× that and r is still 0.22. It is a team-level shooting streak, and streaks like that regress almost fully. The NHL blocked share looks reliable (0.66) only because defencemen get about 35% of their attempts blocked and forwards about 22%. Within position it is 0.30–0.35, the same as shooting %.

**What transfers:** the stable parts (participation, usage) should carry the rating, and conversion (own or others') should be shrunk hard. CLA-500 already showed that raw per-game counts are biased by conversion luck: NCAAF receptions ran +12% / −16% by catch-rate tercile, and NBA threes +24% / −7%.

### 3.2 NBA priced legs (9,567 Kalshi legs, Dec 3–25)

**Baseline calibration (hit vs price, Brier against the outcome):**

| Market | Side | Band | n | games | hit % | price % | Brier |
|---|---|---|---|---|---|---|---|
| points | YES | 90+ | 91 | 63 | 89.0 | 91.8 | 0.0987 |
| points | YES | 80–90 | 346 | 88 | 85.8 | 84.6 | 0.1206 |
| points | NO | 90+ | 434 | 87 | 94.2 | 93.5 | 0.0537 |
| assists | YES | 90+ | 176 | 85 | 94.3 | 93.8 | 0.0529 |
| assists | NO | 90+ | 410 | 88 | 94.1 | 94.3 | 0.0546 |
| rebounds | YES | 90+ | 263 | 86 | 94.3 | 92.7 | 0.0545 |
| rebounds | NO | 90+ | 444 | 88 | 94.6 | 93.8 | 0.0511 |
| threes | YES | 90+ | 88 | 58 | 92.0 | 91.7 | 0.0743 |
| threes | NO | 90+ | 542 | 88 | 94.5 | 93.6 | 0.0517 |

The full table (including the 80–90 and under-80 bands) is in `res_nba_panel.jsonl`. The price is calibrated to within about 2 pp in every 90c+ cell. That agrees with CLA-103/CLA-274 ("the mid is the leg probability").

**Pre-registered tests (hit − price, pp, game-clustered SE; tercile 3 = high):**

| Hypothesis (Devon) | Cell | n | All legs | cp ≥ 0.80 | A / B windows | Verdict |
|---|---|---|---|---|---|---|
| H1: the market chases own hot scoring, so hot-scorer points YES under-hits | points YES T3 `luck` | 295 / 165 | −0.1 ± 2.3 | +1.8 ± 2.7 | +1.6 / −2.4 | null (wrong sign at 80+) |
| H1b: mirror, cold-scorer points NO under-hits | points NO T1 | 596 | −1.1 ± 1.9 | −0.6 ± 1.7 | −1.5 / −0.7 | null |
| H2: teammates' hot finishing inflates the assists price ("drops by others") | assists YES T3 `tmluck` | 212 / 130 | −1.3 ± 2.7 | −1.7 ± 2.8 | −1.5 / −1.1 | null |
| H2b: mirror, assists NO with hot teammates over-hits | assists NO T3 | 405 / 293 | +1.5 ± 1.5 | +1.8 ± 1.5 | +1.6 / +1.3 | right sign, z 1.2 |
| H3: unstable minutes (route-role volatility) hurt YES floors | YES T3 `mcv`, by market | 123 / 272 / 374 / 185 | ast −3.9 ± 3.3; pts +1.0 ± 2.4; reb −1.4 ± 2.0; 3s +0.2 ± 3.1 | ast −7.5 ± 4.5 (58); reb −2.0 ± 2.2 | ast 80+: −12.2 / −0.9 | null (CLA-161 found the same) |

**Exploratory cells over |z| 1.9** (in `res_nba_cells.jsonl`; 144 cells in all):
- Rebounds YES, 80+, own-scoring-luck T3: −4.5 ± 2.3 (232 legs; A −2.9, B −6.6).
- Rebounds NO, all legs, teammate-luck T1, window B only: +5.0 ± 1.9.
- Assists YES, all legs, teammate-luck T2: +4.7 ± 2.1.

With 144 cells, about 7 would pass |z| 1.96 by chance alone. None is near z 3.7.

**Walk-forward offsets on top of the price (24 fits; `res_nba_wf.jsonl`).**
- None of the 24 improves window-B Brier at t ≥ 1.96.
- The largest gains are own luck on assists NO (t 1.65) and own luck on assists YES (t 1.55).
- One fit hurts: teammate luck on assists NO, b = +0.244 fitted on A, t −2.89 on B.

The mean gain is at most 0.0011 Brier per leg. The window-B baseline Brier is 0.11–0.16.

### 3.3 NBA YES legs at 90c+: the teammate-heat shadow lead

These cells were found after the fact while scanning the 90c+ region pooled over markets (`res_nba_cells.jsonl` plus the follow-up programs in the README):

| `tmluck` tercile | n | hit % | hit − price, pp | Window A (Dec 3–13) | Window B (Dec 14–25) |
|---|---|---|---|---|---|
| T1 (teammates cold) | 224 | 96.4 | **+3.7 ± 1.2** | +4.5 ± 1.6 (109) | +3.0 ± 1.9 (115) |
| T2 | 208 | 93.8 | +1.0 ± 1.6 | +2.9 ± 1.8 (114) | −1.2 ± 2.7 (94) |
| T3 (teammates hot) | 186 | 88.7 | **−4.1 ± 2.6** | −8.3 ± 4.1 (91) | −0.1 ± 2.8 (95) |

By market, T3 < T1 everywhere: assists +2.4 / −3.3, points +2.8 / −9.5, rebounds +4.2 / −3.1, threes +5.8 / −3.1. At 85–90c the pattern is not monotone (A: −0.9 / +4.7 / +3.4; B: +3.6 / +3.7 / −1.2). The NO side at 90c+ is flat (+1.2 / −1.2 / +1.7).

**Maya's red-team.**
- The lead was found after the fact, inside one price band.
- Its window-B contrast is z −0.9.
- The NBA 90c+ YES region as a whole runs slightly over price (rebounds +1.6 pp), so T1's gain is partly the general level.
- The mechanism is inconsistent for rebounds. Hot teammate shooting should *lower* a player's recent rebounds and so his price, which predicts the opposite sign.
- This is the same shape as CLA-504's NBA usage-rank r6+ cell: strong in early December, gone by late December.

**Verdict:** shadow tag only. It is pre-registered in §6.3 with a sunset date.

### 3.4 NHL priced points legs (2,069 Kalshi `KXNHLPTS` legs, Dec 3–21)

**Calibration.**

| Side | Band | Legs | Hit % | Price % | Brier |
|---|---|---|---|---|---|
| NO | 90+ | 613 | 90.9 | 92.6 | 0.0831 |
| NO | 80–90 | 826 | 85.8 | 85.6 | 0.1214 |
| NO | < 80 | 576 | 69.4 | 72.9 | 0.2102 |
| YES | all | 54 | – | – | too thin to use |

There are 99 games in all.

**NO-leg terciles (hit − price, pp, game-clustered SE):**

| Feature | T1 | T2 | T3 | Prediction | Verdict |
|---|---|---|---|---|---|
| teammates' shooting luck `tmluck` (cuts −0.001, 0.019) | −2.2 ± 2.1 | −1.7 ± 2.0 | −0.3 ± 2.2 | T3 > T1 (inflated points regress) | right sign, contrast +1.9, z ≈ 0.6 |
| own finishing luck `fluck` | −1.3 ± 1.6 | −1.6 ± 1.7 | −1.3 ± 1.9 | T3 > T1 | flat |
| blocked share `bsh` (contested analog) | −1.4 ± 1.8 | −0.6 ± 1.7 | −2.2 ± 1.7 | none | flat |
| SOG per game `s10` | −1.7 ± 1.7 | −0.6 ± 1.5 | −1.8 ± 2.0 | none | flat |

**Walk-forward offsets (4 fits):** best t 0.87 (`fluck`). `s10` hurts (t −1.94). Window B has only 422 legs, so this panel can detect only effects of about 4 pp or more.

### 3.5 NCAAB tail totals and team three-point luck (booster angle)

1,169 games (no OT, at least 5 prior games per team, before Dec 27). The mean total residual (final − DraftKings close) is −1.07 ± 0.46. 14.8% of games finished 15+ over the close and 19.4% finished 15+ under.

| Window | Tercile (combined 3P% luck) | Games | Mean residual | 15+ over % | 15+ under % |
|---|---|---|---|---|---|
| A (Nov) | T1 / T2 / T3 | 97 / 99 / 98 | −1.27 / +0.88 / −0.39 | 14.4 / 18.2 / 18.4 | 23.7 / 15.2 / 18.4 |
| B (Dec 1–26) | T1 / T2 / T3 | 285 / 252 / 338 | −1.91 / −2.01 / −0.38 | 11.9 / 13.1 / 16.6 | 19.6 / 20.6 / 18.6 |

The prediction was that hot shooting is overpriced, so T3 should run most under. The data show the opposite order, within 1.3 SE. **Caveat:** CLA-061's as-of 3P% is heavily shrunk (SD of `lk` 0.003), so this is a weak feature. Testing raw recent 3P% luck needs a new extract from `data/cbb/summaries` (test plan in §5). The general under-lean (−1.07 points; under tail 19.4% vs over tail 14.8%) is already known from CLA-085/CLA-344. It is not new here.

### 3.6 NFL and NCAAF (source sport and nearest twin)

- **NFL** (CLA-137, CLA-227, CLA-322, CLA-416). Everything below is cited from those reports, not re-run:
  - PFF `route_rate` is routes per pass snap the player was on the field for, not route participation. `routes / games` is the participation signal, and it tracks snap share at 0.83.
  - PFF drop rate shares only 6–8% of its variance with the box catch twin.
  - Contested share is null even with the snapshot leak.
  - Walk-forward: 0 of 36 tests better inside 0.90+ YES floors.
  - 37 of 46 real YES misses were volume; 2 were catches.
  - Deep-role (aDOT ≥ 12.0 WR / ≥ 7.4 TE) NO ceilings hit 92.6% vs 94.0% rated over 4 of 4 seasons, but that gap is smaller than the 2.8c quote half-spread.
- **NCAAF.** Defended share is noise (r 0.05), and catch rate (0.31) is weaker than target volume (0.43). CLA-500 showed that NCAAF catch-rate terciles bias raw receptions by +12% / −16% but are flat once volume × shrunk catch rate is used. NCAAF is in its bowl window and has no priced leg panel on disk, so there is no price test.

### 3.7 MLB (design only; offseason)

The specialist batter model's top feature gains for hits are `exp_pa` (0.262), `l15_pa_pg` (0.148), recent hits, team implied total (0.071) and lineup slot (0.055). For home runs, barrel and exit-velocity rates come next. So the MLB model is already a participation-first model, which is what NFL-11's route-role idea asks for. The "drops" analog (BABIP minus xBA, i.e. hits lost to defence or luck) needs season Statcast, which is archived. Only one day is on disk (`research/mlb_specialist/samples/sc.csv`). There are no MLB markets until spring.

---

## 4. Expected effect on leg hit probability, by sport

Effect sizes are for the leg types we play. "Priced" means the Kalshi price already contains it.

| Sport | Analog | Data on disk | Expected effect on true leg hit probability | Where it could matter |
|---|---|---|---|---|
| NFL | routes, targets per route, drops, contested | weekly box, snaps, PFF snapshot (leaky), FTN outside the repo | Floors: 0 (priced; misses are volume). NO ceilings: −1.4 pp for deep role / part-time, which is under the spread | post-mortem labels; tie-breaks between equally priced legs |
| NCAAF | targets, catch rate, defended share | play text (`cfb_rg.jsonl`) | defended share: 0. Catch rate: only through bias in raw ratings | lint on in-house ratings |
| NBA | minutes × usage × TS; teammates' TS for assists | ESPN box, priced legs | 0 ± 2 pp against the price in every market; possible −4 pp on 90c+ YES with hot teammates (shadow lead) | role-stability sort for `*PROT` anchors; dependence between assist and teammate-points legs |
| NHL | attempts × on-net × SH%; teammates' SH%; blocked share | box per game, priced points legs | 0 ± 2 pp against the price; teammate-SH% has the predicted sign but is far below detection | tail-total NO boosters via team SH% (CLA-500: null) |
| NCAAB | minutes × usage × FG%; team 3P% luck for totals | ESPN summaries with play-by-play | totals: null with the shrunk feature; raw-luck version untested | research only; NCAAB legs stay off live tickets |
| MLB | PA × BIP rate × BABIP; defence conversion | backtest gains only | the model is already participation-first; BABIP luck is untested | spring forward test |

---

## 5. Test plans for the gaps (none run today)

1. **NBA raw teammate-heat forward test (pre-registered, §6.3).** Universe: Kalshi NBA YES legs with `cp` ≥ 0.90 from Dec 29, 2026 to Feb 28, 2027. Tag: `tmluck` ≥ 0.034, with cuts frozen as above. Metric: hit − price for tagged vs untagged legs, game-clustered. Promotion bar: z ≥ 3.0 on at least 300 tagged legs, and the same sign in both halves. Without that, the lead is retired.
2. **NCAAB raw three-point luck.** Rebuild as-of team 3P% *unshrunk* over the last 5 and last 10 games from `data/cbb/summaries/*.json`, using `cat … | jq`. Set luck = L5 3P% − season-prior 3P% (k = 300 attempts). Test the total residual and the ±15 tails against the DK close in chronological thirds. Bar: a monotone pattern across terciles in every third, and z ≥ 3.0 on the tail rate.
3. **NBA contested-shot and contested-rebound shares** (NBA-02, `leaguedashptstats`). This needs a pre-tip snapshot scraper and two months of history before it can be judged. Until then, a season-to-date snapshot leaks exactly as PFF did (CLA-118: 4× inflation).
4. **MLB BABIP–xBA gap.** In spring, pull Statcast season-to-date as of each slate and test batter hits/TB floors against Kalshi prices by xBA-gap tercile. Expect the null that the shooting and catch analogs gave, unless the market prices from raw batting average.
5. **NHL TOI-based route role.** `games.jsonl` has no TOI. If a TOI extract appears, test the TOI-stability tercile (CV over the last 10 games) on `*PROT` points/SOG YES floors. This is the closest NHL twin of route-role stability.

---

## 6. Recommendations

### 6.1 Live (unchanged)
- No new veto, haircut or leg-probability change in any sport. Price stays the leg probability. `*PROT` YES stays at 96c+. NCAAB stays off live tickets.
- If a safer ceiling rung is at its cap, switch players, as before. No result here touches that rule.

### 6.2 Shadow-only wiring (needs Blaine's sign-off before any live use)
- **Role-stability lint.** For any in-house rating (Dabble picks, booster builder, pool `model_p`), compute `rating_vol` = participation × usage × *shrunk* conversion. Flag the leg if the in-house rating exceeds `rating_vol` by more than 10%. This extends CLA-500's lint to teammates' conversion for assists and points.
- **Four-way miss label** for post-mortems: VOLUME (participation short), ROLE (usage per minute, route or TOI short), CONVERSION (own), CONVERSION_BY_OTHERS (teammates' finishing, assists only). Thresholds are in §7.

### 6.3 Pre-registered forward cell
- `cla508_nba_tmheat_yes90`. Window Dec 29, 2026 – Feb 28, 2027. Prediction: tagged legs run under the price by at least 2 pp. Bar: z ≥ 3.0. Sunset: Feb 28, 2027.

---

## 7. Shadow-output schema and prototype

**Schema `cla508.rolecv.v1`** (one JSON row per candidate player leg; written only to `research/claude_architect/reports/CLA-508_scripts/shadow/`, never to a live path):

```json
{
  "schema": "cla508.rolecv.v1",
  "asof_utc": "2026-12-29T18:00:00Z",
  "sport": "NBA",
  "ticker": "KXNBAAST-…",
  "side": "yes",
  "player": "…",
  "team": "…",
  "price_cp": 0.92,
  "participation": {"m8": 34.1, "mcv": 0.11},
  "usage": {"tsa_per_min": 0.52, "ast_per_min": 0.21},
  "conversion": {"eff8": 1.21, "effS": 1.14, "luck": 0.9},
  "conversion_by_others": {"tm8": 1.19, "tmS": 1.13, "tmluck": 0.06},
  "contest": {"bsh": null, "pd_share": null},
  "tags": ["TMHEAT_YES90"],
  "rating_vol": 0.905,
  "lint_gap": 0.017,
  "miss_label": null,
  "notes": "shadow only; price is the leg probability"
}
```

**Tag thresholds.** All are frozen from window A, and all are computed strictly before 12:00 UTC on the slate date.

| Tag | Sport | Rule |
|---|---|---|
| `TMHEAT_YES90` | NBA | side YES, `cp` ≥ 0.90, `tmluck` ≥ 0.034 |
| `ROLE_VOLATILE` | NBA | `mcv` ≥ 0.196 |
| `ROLE_VOLATILE` | NHL | the same rule on TOI when TOI exists |
| `HOT_CONVERSION` | NBA | `luck` ≥ 0.991 pts/game |
| `HOT_CONVERSION` | NHL | `fluck` ≥ 0.108 goals/game |
| `HOT_TEAMMATES` | NHL | `tmluck` ≥ 0.019 |
| `CONTESTED_HIGH` | NHL | blocked share ≥ 0.273 (forwards and defence together; position-adjusted cuts are preferable) |
| `CONTESTED_HIGH` | NCAAF | defended share: do not use (r 0.05) |

**Post-mortem miss label** (after settlement; outcome data used only for labelling):
- **VOLUME** if participation fell below 0.8 × the as-of mean: minutes, routes or TOI. Otherwise:
- **ROLE** if usage per unit fell below 0.8 × the as-of rate. Otherwise:
- **CONVERSION_BY_OTHERS** for assists legs where teammates' conversion that game was below 0.85 × `tmS`. Otherwise:
- **CONVERSION**.

**Prototype.** `CLA-508_scripts/cla508_rolecv_shadow.py`, pure-Python standard library, **not executed** (Python is refused in this runner). It builds the NBA and NHL as-of features from the same extracts and emits schema rows and tags. The jq programs in the README are the executed reference; its golden values are listed there. Run the module's self-test before any use: `python3 cla508_rolecv_shadow.py --selftest`.

**Promotion criteria** (all required; none met):
1. Forward window of at least 300 tagged legs after Dec 28, 2026.
2. Game-clustered z ≥ 3.0 for the tag against the price.
3. The same sign in each half of the forward window.
4. A walk-forward Brier gain over the price with t ≥ 3.0.
5. Counted in the multiple-testing ledger; one untouched holdout month.
6. Blaine's explicit yes.

---

## 8. Sora: cross-domain notes and exploration log

- **Psychometrics analogy.** The split-half table is a test-retest reliability study. Under classical test theory the optimal shrinkage is r/(r + (1 − r)·n₀/n), so the per-sport k values above are the "measurement error" priors. That is the one thing to reuse across all props.
- **Network angle.** Conversion-by-others (r 0.15–0.22) is a *team-level* shock that all teammates share. It adds nothing to a single leg's probability, but it is a common factor across same-team assist and points legs. This matches the same-team co-miss phi of 0.28 in CLA-416 and CLA-505's dependence finding. A ticket-level exposure check on same-team assist plus teammate-points stacks is the right home for it, not a leg veto.
- **Dead end logged.** Contested share has no reliable signal in any measured sport: NCAAF defended share r 0.05, NHL blocked share within position 0.30–0.35, NFL PFF contested null. Retire the "contested" leg of NFL-11 from future cross-sport briefs unless tracking data (NGS separation, NBA defender distance) is captured pre-tip.

---

## 9. Reproducibility

Every number above comes from one-line jq programs run on Dec 28, 2026 between 00:09 and 00:17 PT. `CLA-508_scripts/README.md` describes their steps and gives golden values; the programs themselves are not copied there. Output files:
- `nba_feat508.jsonl` (2,791 player-game feature rows)
- `nba_legs508.jsonl` (9,567)
- `nhl_feat508.jsonl` (12,045)
- `nhl_legs508.jsonl` (2,069)
- `res_nba_cells.jsonl`, `res_nba_wf.jsonl`, `res_nba_panel.jsonl`
- `res_nhl_cells.jsonl`, `res_nhl_wf.jsonl`

Reliability, NCAAB and the 90c+ follow-up were printed to the console only; their programs are in the README. No database, protected file or live code was touched, and no bets, RFQs, daemon restarts or git commits were made.
