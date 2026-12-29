# CLA-501 — Cross-sport transfer: time to throw vs opponent pressure

**Worker:** Claude Architect (Worker 3) · **Written:** 2026-12-27/28 (PT, 23:50–00:35) · **Status:** research and shadow spec only. Nothing promoted. No bets, RFQs, production edits, daemon restarts, commits or pushes.
**Scope:** the six core sports only (NFL, NCAAF, NBA, NCAAB, NHL, MLB). No soccer, tennis or UFC.
**Holdout:** every test uses games dated 2026-12-26 or earlier. I opened no Dec 27+ results.
**Evidence tags:** [M] measured in this session · [P] from a prior report (cited) · [J] my judgment.
**Personas:** Devon (builder) proposes each analog and its test. Maya (red team) checks it: walk-forward, confounders and multiple testing. Sora's open-exploration note is in section 9.

---

## 1. Bottom line

The NFL idea is that a quarterback who holds the ball long, facing a defence that generates pressure, under-performs his line. It does not work in the NFL: four earlier briefs found it null and retired it. **It does not transfer to any other core sport as a leg-selection signal either.**

| Sport | Analog tested | Data | Result | Verdict |
|---|---|---|---|---|
| **NFL** | QB hold time × opponent pressure (source) | Free twins on disk; PFF snapshot leaks | [P] CLA-130: 212 add-on tests, none at t ≤ −2. CLA-409: tagged misses lift 1.03, 0 tickets flipped. Only opposing-QB sack rate on Dabble sack-unders helps, and that effect shrinks every season | **Retired.** Sack-under delta stays shadow |
| **NCAAF** | QB sack-proneness × opponent sack rate | 311 ESPN summaries (Oct 27–Dec 26, 143 teams, about 4 games each); team box has no sacks | Not testable: too few as-of games per team | **Plan only.** Needs a CFBD season pull |
| **NBA** | Ball-handler turnover rate × opponent forced-turnover rate | 344 ESPN box scores; 13,215 real graded Kalshi NBA legs (Dec 3–25) | [M] Opponent pressure barely persists (as-of vs realised r = 0.06). Tag cells null. Walk-forward cell shifts all *worsen* Brier against the mid; the heat cell is worst (t +2.4) | **Null.** Do not build |
| **NCAAB** | Turnover-prone offence × pressure defence (both teams) | CLA-061 as-of four-factor table, 1,234 lined games | [M] In December the combined exposure predicts the total going under the DraftKings close by about 1.5 points per SD (t −3.9 to −4.1 with controls). But November's slope had the **opposite sign**, and the honest expanding walk-forward gains only t −1.0 | **Lead only**, for tail-total NO Over boosters. NCAAB is excluded from live tickets |
| **NHL** | Puck-carrier looseness × opponent forecheck (D-zone giveaways and O-zone takeaways) | 600 games of play-by-play; 113,535 production rung legs; 2,136 real Kalshi points legs | [M] Shots floors: the walk-forward gain from the tag is t −1.8, below the bar. Points 1+: the in-sample mirror cell (+10.4 pp) reverses walk-forward (t +0.6). Real Kalshi points legs: null. [P] The release-vs-shot-blocking analog was null four times (CLA-150/240/335/429) | **Null.** Do not build |
| **MLB** | Hitter swing time × pitcher velocity and extension ("time to react"); pitcher time to plate × running game | One day of Statcast on disk; offseason | Not testable now | **Plan only**, for spring |

**What this means for winning legs [J]:**
1. **Protected star floors:** there is no pressure-based veto or haircut in any sport. Keep Protected Picks on every ticket and `*PROT` on every YES player prop. The rule that does separate `*PROT` winners from losers is still the price line (96c+), not pressure [P].
2. **Right-tail breakouts:** nothing transfers. The NHL "forecheck edge" right-tail cell (+3.0 pp vs +1.2 pp baseline) is the same volume artefact that fails walk-forward on points 1+.
3. **Independent tail-total boosters:** the only surviving lead is NCAAB combined turnover exposure → under. It is research-only (no NCAAB on live tickets), and it needs a second season before anyone looks at it again.
4. **Dabble 16-leg accuracy:** no change. The NFL sack-under delta stays dormant (NFL is not in `DABBLE_SPORTS`) [P].
5. **Combo multiplier efficiency:** no pressure rule saves misses at a better rate than removing legs at random [P]. The fixes that do are the per-offence and per-game caps (CLA-315 K4) and the 96c `*PROT` line.
6. **Auditing:** log the tags in this report as post-mortem context only (section 7), so the null can be re-checked as forward data builds up.

---

## 2. The mechanism, stated so it can transfer

Abstracted from NFL-04, the hypothesis has three parts:
- **Actor exposure (A):** how long the ball-carrier or decision-maker holds the ball before releasing it. NFL: time to throw, with the free twin `hold_z`.
- **Opponent disruption (D):** how often the defence disrupts that holding window. NFL: pressure rate, with the free twin of QB hits per dropback.
- **Claim:** the leg outcome depends on A × D beyond what the market or model already prices. Slow actors facing disruptive defences under-hit their floors. The mirror case, quick actors facing passive defences, over-hits.

For this to be useful on a leg, three things must all be true:
1. **D must persist** game to game. Otherwise its as-of value cannot forecast anything.
2. **A × D must move the realised stat**, beyond the leg's own price.
3. **The price must not already include it.** The mid is the leg probability to beat (CLA-184/274/281) [P].

In the NFL, (1) holds moderately: QB-hit rate tracks PFF pressure at r = 0.70 [P]. (2) and (3) fail. The cross-sport tests below check all three for each analog, in that order.

---

## 3. Sport by sport

### 3.1 NFL (source sport) [P]

- **Analog:** QB `hold_z` (0.5·z carry share + 0.3·z sack rate + 0.2·z air-yard depth; r = 0.76 with PFF time to throw over 37 QBs) × opponent `def_qbhit_z` (r = 0.70 with PFF pressure rate). `SLOW_VS_HEAT` = both ≥ 0.5.
- **Data:** weekly nflverse CSVs (jq-readable). NGS weekly time to throw and the participation parquet are not readable here. The PFF snapshot leaks future weeks.
- **Effect on hit probability:**
  - CLA-130: QB rungs, receiver rungs and tail-total/alt-spread classes are all null.
  - CLA-220: 90%+ receiver floors tagged `SLOW_VS_HEAT` hit 89.6% vs 93.0% predicted (412 legs, z −1.9), but the walk-forward t is only −0.8.
  - CLA-409, real tickets:
    - Pressure-tagged legs make up the same share of misses as of all legs (lift 1.03).
    - Tagged legs hit 83.0% against an 83.7% ask.
    - No pressure rule flips a ticket.
    - The December failure mode was whole-offence collapse (KC Dec 21, CHI Dec 25, CIN Dec 26), and none of those offences was tagged.
- **One survivor:** in Dabble, opposing-QB sack rate improves defender sack-under legs: frozen delta `0.0534 − 0.1459 × qsk_z`, Brier t −3.2 over 2023–2026. It shrinks every season (2026 alone t −0.8), and NFL is dormant in the Dabble builder.
- **Verdict:** retired as a QB/receiver veto. Nothing new to test.

### 3.2 NCAAF

- **Analog:** QB sacks taken per dropback × the opponent's sacks made per opponent dropback. The college game has wider pass-protection gaps than the NFL. Bowl and playoff games also bring opt-outs and long layoffs, which may scramble both terms.
- **Data on disk:**
  - `data/raw/cfb/summary/*[0-9].json`: 311 ESPN summaries covering Oct 27–Dec 26, 143 teams, about 4 games per team. The team box has no sacks (`turnovers`, `possessionTime` and so on only). Sacks are in the defensive player group.
  - `CLA-062_scripts/gx.jsonl`: the game table, with DraftKings open and close.
  - With roughly 2–3 prior games per team, an as-of rate cannot be estimated. **Not testable now.**
- **What is needed:** a full-season team box (CFBD `games/teams`, free key), giving sacks, dropbacks (pass attempts + sacks) and QB hurries where charted.
- **Expected effect [J]:** small, and mostly through the total and the spread rather than QB props. Kalshi NCAAF QB prop depth is thin, and bowl opt-outs dominate variance.
- **Test plan:** section 6, T-NCAAF.

### 3.3 NBA [M]

- **Analog:**
  - Actor exposure (A): the ball-handler's turnover rate `tovr` = TO / (FGA + 0.44·FTA + AST + TO), using strictly earlier games.
  - Opponent disruption (D): the opponent's forced-turnover rate `odtor` = turnovers committed by the opponent's earlier opponents / those opponents' possessions (FGA + 0.44·FTA − OREB + TOV).
  - The expected channel is that a turnover ends a possession before the player can shoot or assist, so his points and assists floors should suffer.
  - The mirror is the pressuring team's transition points: its own `odtor` should help its scorers' points YES legs.
- **Data:**
  - `data/raw/nba_v2/summary/*.json` (344 games of 2026-27). Extracted to `CLA-501_scripts/nba_box501.jsonl`.
  - As-of features in `nba_feat501.jsonl`.
  - Joined to the real graded Kalshi legs of `CLA-053_scripts/nba_panel_box.jsonl` (13,215 legs, Dec 3–25), giving `nba_legs501.jsonl`. 10,685 legs have a heat score and 10,410 a handler score. 2,530 sit in games without a summary.
- **z scale:** frozen on rows before Dec 3.
  - `odtor`: mean 0.1534, SD 0.0172 (286 team-games).
  - `tovr`: mean 0.1051, SD 0.0361 (1,684 player-games with ≥ 5 prior games and ≥ 20 mpg).

**Persistence (condition 1) [M].** On 252 December team-games, the opponent's as-of forced-turnover rate correlates **0.06** with the turnover rate it actually forced. The offence's own as-of rate correlates 0.33. In the NBA, turnovers belong to the offence; defensive "pressure" barely persists. The player-level as-of `tovr` correlates 0.16 with his realised turnovers per normalised minute (1,493 rows).

**Leg cells, ask ≥ 80c, against the mid (game-clustered z) [M].**

| Cell | n | Games | Hit | Mid | Gap (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| Assists YES, all | 480 | 88 | 86.9 | 87.8 | −0.9 | −0.63 |
| Assists YES, handler-vs-heat (both z ≥ 0.5) | 16 | 15 | 75.0 | 88.6 | −13.6 | −1.20 |
| Assists YES, heat (opp z ≥ 1) | 46 | 16 | 93.5 | 88.7 | +4.8 | +1.28 |
| Assists YES, sloppy handler (z ≥ 1) | 45 | 35 | 84.4 | 86.8 | −2.4 | −0.45 |
| Points YES, all | 537 | 88 | 85.5 | 84.8 | +0.7 | +0.48 |
| Points YES, heat | 47 | 16 | 91.5 | 86.2 | +5.3 | +1.46 |
| Points YES, own defence forces turnovers (mirror) | 45 | 16 | 82.2 | 83.8 | −1.5 | −0.24 |
| Threes YES, heat | 49 | 16 | 79.6 | 84.3 | −4.7 | −0.73 |
| Rebounds YES, heat | 79 | 16 | 88.6 | 87.3 | +1.3 | +0.37 |
| All YES, handler-vs-heat | 67 | 19 | 79.1 | 86.8 | −7.7 | −1.16 |
| All YES, not handler-vs-heat | 2,220 | 88 | 86.8 | 86.1 | +0.6 | +0.81 |
| All YES, heat | 221 | 16 | 88.2 | 86.7 | +1.5 | +0.75 |
| All YES, cool (opp z ≤ −1) | 382 | 26 | 91.4 | 86.4 | +4.9 | +2.21 |
| All YES 90c+, handler-vs-heat | 18 | 12 | 83.3 | 92.1 | −8.8 | −0.79 |
| All YES 90c+, all scored | 614 | 88 | 92.5 | 92.4 | +0.1 | +0.07 |
| Assists NO, all | 998 | 88 | 87.0 | 88.3 | −1.4 | −1.40 |
| Points NO, handler-vs-heat | 45 | 20 | 91.1 | 87.1 | +4.0 | +1.05 |

Full output: `nba_cells501.jsonl`. The NBA panel holds no `*PROT` tickers, so the `*PROT` cells are empty.

**Reading [J]:**
- The handler-vs-heat cell leans the hypothesised way (−7.7 pp on all YES), much like the NFL `SLOW_VS_HEAT` lead. It rests on 67 legs from 19 games and is not significant.
- The heat-only cells lean the *other* way: legs facing a pressure defence beat the mid.
- The one cell with |z| > 2 is "cool" (+4.9 pp, z 2.2), which is not the hypothesis. It is consistent with the December tracker's game-level clusters, not with a mechanism.

**Walk-forward [M]** (`nba_wf501.json`). YES legs at 80c+ with both scores, 1,938 legs, 74 games, 11 test dates.
- Design: for each date with ≥ 200 earlier legs, p = clamp(mid + Σ(y − mid)/(n + 20)) within the leg's cell, using only earlier dates. The comparison is a paired Brier difference against the mid, game-clustered t.

| Model | ΔBrier vs mid | t |
|---|---:|---:|
| m1 global shift | +0.00040 | +1.81 |
| m2 handler-vs-heat cell | +0.00034 | +1.42 |
| m3 heat cell | +0.00060 | +2.44 |
| m4 sloppy-handler cell | +0.00043 | +1.90 |
| m5 cool cell | +0.00015 | +0.37 |

Every model is worse than the raw mid (baseline Brier 0.1175). **NBA verdict: null.** The mid already prices whatever matters.

### 3.4 NCAAB [M]

- **Analog:** the same turnover mechanism at game level, where the effect is larger: college pressure defences force turnovers on more than 20% of possessions. Using the CLA-061 as-of table (shrunk four-factor rates; L = league as-of):
  - favourite exposure `mF` = (F.tor − L.tor) + (D.dtor − L.tor)
  - underdog exposure `mD` = (D.tor − L.tor) + (F.dtor − L.tor)
  - `net` = mD − mF: positive means the favourite should win the turnover battle, which is the alt-spread mirror
  - `tot2` = mF + mD: the game's combined turnover exposure, which is the tail-total channel
- **Data:** `CLA-061_scripts/feat.jsonl` (DraftKings close spread and total; realised margin and total). Rows need ≥ 5 as-of games for each team and a game date before Dec 27: 1,234 games (311 in November, 923 from Dec 1 to Dec 26).

**OLS slopes, date-clustered t** (`ncaab_ols501.json`, `ncaab_ctrl501.json`):

| Outcome ~ feature | Sample | Slope | t | Per SD of feature |
|---|---|---:|---:|---:|
| Cover residual (margin − spread) ~ `net` | all | +10.9 | +0.81 | +0.27 pts |
| Cover residual ~ `net` | Dec | +9.6 | +0.68 | +0.25 pts |
| \|cover residual\| ~ `net` | all | −4.8 | −0.66 | — |
| Total residual (total − close) ~ `tot2` | all | −44.4 | −2.77 | −1.03 pts |
| Total residual ~ `tot2` | Dec | −60.6 | **−4.14** | −1.44 pts |
| … controlling for the close total | Dec | −64.4 | −3.87 | |
| … controlling for as-of tempo | Dec | −60.3 | −4.12 | |
| … controlling for the spread | Dec | −58.8 | −4.00 | |
| Own-offence half only, controlling for the total | Dec | −60.4 | −2.96 | |
| Defence half only, controlling for the total | Dec | −46.6 | −2.23 | |

`tot2` correlates −0.26 with the close total, so the market partly prices it. The December residual effect survives the total, tempo and spread controls.

**Maya's checks:**
1. **The sign is not stable.** On November alone the slope is **+16.6**, the opposite sign. In an expanding walk-forward (fit on all games before each date, predict each date's total residual, from Nov 27; 1,068 games, 27 dates), mean squared error falls from 276.44 to 275.82: −0.62, t −1.0 (`ncaab_wf501.json`). The fitted slope drifts from −8.5 to −47.1 over the window. The December t −4.1 is an in-sample look.
2. **Tail translation, using terciles frozen on November** (q1 = −0.0089, q2 = +0.0101; `ncaab_tails501.json`). Over the 923 December games:

| Tercile of `tot2` | Games | Mean total residual | Over by > 15 | Under by > 15 |
|---|---:|---:|---:|---:|
| Low exposure | 330 | +1.02 | 60 (18.2%) | 58 (17.6%) |
| Mid | 281 | +0.20 | 50 (17.8%) | 51 (18.1%) |
| High exposure | 312 | −2.21 | 38 (12.2%) | 65 (20.8%) |

   A "NO Over (close + 15)" booster would have hit 87.8% in the high tercile vs 82.0% elsewhere: −5.8 pp in over-tail frequency, z −2.3 unclustered. This direction agrees with CLA-344's whistle NO-Over tail lead (z 2.4) [P]. Both point to low-efficiency, high-friction NCAAB games under-shooting extreme overs.
3. **Live relevance:** none today. NCAAB legs are excluded from live tickets, and the Dabble builder carries only NBA and NHL.

**NCAAB verdict: lead only.** Log `tot2` as a shadow booster feature. Re-test on 2025-26 (season box rebuild) and on post-Dec-26 forward games once the holdout is opened. Nothing goes on a ticket.

### 3.5 NHL [M]

- **Analog:**
  - Actor exposure (A): **looseness** — a team's own defensive-zone giveaways plus the opponent's offensive-zone takeaways against it, per game. That is, how often it loses the puck in its own end.
  - Opponent disruption (D): **forecheck pressure** — the opponent's own O-zone takeaways plus the D-zone giveaways it induces, per game.
  - `LVF` (loose vs forecheck): own looseness z ≥ 0.5 and opponent forecheck z ≥ 0.5.
  - `EDGE` (mirror): own forecheck z ≥ 0.5 and opponent looseness z ≥ 0.5.
  - The z scale is frozen on games before Dec 3. As-of means need ≥ 5 earlier games for both teams.
- **Related prior analog [P]:** shot release vs opponent shot-blocking (CLA-150/240/335/429). Null at 90%+, failed the forward day, failed walk-forward at 85c+ and 90c+, and block vetoes rescued 4–7 of 255 lost tickets. Retired.
- **Data:**
  - `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` (600 games to Dec 22), giving `nhl_gt501.jsonl` and `nhl_tf501.jsonl`.
  - Production rung legs `CLA-150_scripts/legs150.jsonl` (113,535 legs with v3 probabilities `py`), giving `nhl_legs501.jsonl`.
  - Real Kalshi points legs `CLA-150_scripts/kl150.jsonl` (2,136, Dec 3–21).
- **Scorer caveat [J]:** giveaway and takeaway counts come from the home arena's scorer and vary by building. Part of any "persistence" is arena, not team.

**Persistence [M]** (550 team-games from Nov 15 with ≥ 8 prior games each):
- The opponent's as-of forecheck correlates 0.14 with the looseness the team actually suffered.
- The team's own as-of looseness correlates 0.16.
- Combined, they correlate 0.21.
- Realised looseness correlates **−0.07** with goals against: teams that hold the puck more also give it away more.
- As-of exposure correlates +0.09 with goals against and −0.09 with goals for. The direction is right, but the effect is tiny.

**Production-leg cells** (y − py; game-clustered z; `nhl_cells501.jsonl`). Production under-predicts points across the board, so compare each tag with its "all" row.

| Cell | n | Games | Hit | Model p | Gap (pp) | z |
|---|---:|---:|---:|---:|---:|---:|
| Shots floor (py 85–99%), all | 2,523 | 355 | 90.3 | 89.6 | +0.8 | +1.28 |
| Shots floor, `LVF` | 125 | 41 | 87.2 | 89.4 | −2.2 | −0.70 |
| Shots floor, opp forecheck z ≥ 1 | 282 | 83 | 87.6 | 89.6 | −2.0 | −0.92 |
| Shots floor, `EDGE` | 198 | 39 | 87.9 | 89.6 | −1.7 | −0.71 |
| Points floor (py ≥ 60%), all | 701 | 284 | 71.6 | 64.9 | +6.7 | +3.60 |
| Points floor, `LVF` | 33 | 19 | 87.9 | 65.4 | +22.5 | +2.45 |
| Points floor, `EDGE` | 62 | 27 | 83.9 | 65.5 | +18.3 | +2.58 |
| Points 1+ (py 40–85%), all | 3,915 | 356 | 55.4 | 51.8 | +3.6 | +3.40 |
| Points 1+ (py 40–85%), `EDGE` | 255 | 41 | 63.9 | 53.6 | +10.4 | +2.49 |
| Points right tail (py 1–15%), all | 15,692 | 357 | 6.5 | 5.3 | +1.2 | +3.91 |
| Points right tail, `EDGE` | 964 | 43 | 8.6 | 5.6 | +3.0 | +2.32 |
| Shots right tail, `LVF` | 1,714 | 44 | 7.4 | 5.8 | +1.6 | +1.66 |

Both `LVF` and `EDGE` lift points, which contradicts the mechanism: `LVF` should *hurt* the loose team's points. The more likely reading is that both tags mark high-event games or generous scorers.

**Walk-forward [M]**, cell shift with shrinkage n + 50, from Nov 15, compared with a global shift (m1), because production is miscalibrated on points:

| Leg set | n / games | m1 vs model (t) | Tag cell vs m1 (ΔBrier, t) |
|---|---|---|---|
| Shots floors (k = 1–2, py 80–99%) | 2,754 / 226 | +0.00009 (t +0.57) | opp forecheck z ≥ 1: +0.00005 (t +0.44); `LVF`: −0.00006 (**t −1.83**); combined volume z-sum ≥ 2: +0.00005 (t +1.20) |
| Points 1+ (py 20–99%) | 6,587 / 226 | −0.00033 (t −0.89) | `EDGE`: +0.00009 (t +0.63); `LVF`: 0.00000 (t −0.01); volume: +0.00001 (t +0.42) |

`LVF` on shots floors is the only cell pointing the hypothesised way out of sample. At t −1.83 with a Brier gain of 6 × 10⁻⁵, it is far below the t ≥ 3.0 bar. Kalshi lists no NHL shots market to use it on anyway (CLA-150) [P].

**Real Kalshi points legs [M]** (`nhl_real501.json`; all 2,136 joined on date + team + opponent):

| Cell | n | Games | Hit | Mid | z |
|---|---:|---:|---:|---:|---:|
| NO 80c+, all | 1,352 | 198 | 89.2 | 87.7 | +1.26 |
| NO 80c+, `LVF` | 63 | 9 | 88.9 | 86.7 | +0.30 |
| NO 80c+, `EDGE` | 66 | 9 | 86.4 | 88.6 | −0.53 |
| YES (1+), all | 54 | 39 | 72.2 | 69.2 | +0.52 |

**NHL verdict: null.** Together with the four shot-block nulls, there is no NHL release-vs-pressure signal worth wiring.

### 3.6 MLB (plan only)

- **Analogs:**
  1. *Time to react*: the hitter's swing time (swing length ÷ bat speed, from Statcast bat tracking) × the pitcher's perceived velocity (release speed adjusted for extension). The question is whether slow-swing hitters facing high-perceived-velocity starters under-hit hits and total-bases floors, and whether starters' strikeout floors over-hit, beyond the market.
  2. *Time to plate*: pitcher time to plate × the opponent's stolen-base attempt rate. This affects stolen-base props, which we do not use, so it gets low priority.
- **Data:** `research/mlb_specialist/samples/sc.csv` (one day) holds `bat_speed`, `swing_length`, `release_speed`, `release_extension`, `arm_angle` and the intercept fields. There is no season of pitch-level data on disk. The specialist's K and outs walk-forward (`research/mlb_specialist/backtests/k_outs_results*.json`) is the baseline a new feature would have to beat.
- **Expected effect [J]:** small on strikeout ladders, because K% and whiff rates already carry most of the reaction-time signal. The best hope is the interaction on **hits floors for slow-swing hitters vs top-decile perceived velocity**, which K% does not capture directly. It is offseason, so nothing can reach a live leg before late March 2027.
- **Test plan:** section 6, T-MLB.

---

## 4. Why the transfer fails: a common pattern [J]

1. **Defensive disruption is a weak trait in every sport we can measure:**
   - NBA forced turnovers persist at r = 0.06.
   - NHL forecheck persists at 0.14.
   - NHL block rate persists at 0.16 [P].
   - NFL QB-hit rate tracks PFF pressure at 0.70 within a season, but its game-to-game effect on legs is null [P].
   - The offence's own rate is always the more persistent half (NBA 0.33), and markets price offences well.
2. **Disruption shows up in volume, not in floors.** An NHL forecheck that wins pucks also creates events for both teams, so in-sample cells lift *both* sides' points. In the NBA, legs facing pressure defences beat the mid.
3. **Where an effect survives, it is at game level and on the tail.** NCAAB total residuals and NFL Dabble sack-unders are examples. Neither is on a live product, and both decay or flip between periods.
4. **Price beats micro-stats on 85%+ legs.** The mid is calibrated at 90%+ (CLA-103/273) [P], and every walk-forward here loses to it or ties it.

---

## 5. Feature definitions (frozen, for shadow logging)

All windows use strictly earlier games (game date < the leg's game date). z scales are frozen on pre-Dec-3 rows and must not be refit on the forward window without a ledger entry.

| Sport | Feature | Definition | Frozen scale |
|---|---|---|---|
| NFL | `hold_z`, `def_qbhit_z`, `slow_vs_heat` | As CLA-220 schema `cla220.nfl04.v1`; flag = both ≥ 0.5 | CLA-220 |
| NFL | `qsk_z` (Dabble sack-under) | Opposing QB sacks taken per dropback, last 8, z | CLA-220 delta `0.0534 − 0.1459·qsk_z` |
| NCAAF | `qb_sk_rate`, `opp_sk_made` | Sacks taken / (pass att + sacks); defence sacks / opponent dropbacks; last 6 games, shrunk 4 games to league | to be frozen on Weeks 1–8 |
| NBA | `tovr` | Σ TO / Σ (FGA + 0.44·FTA + AST + TO), earlier games with min > 0, ≥ 5 games | mean 0.10505, SD 0.03611 (≥ 20 mpg) |
| NBA | `odtor` | For the opponent O: Σ turnovers by O's earlier opponents / Σ their possessions (FGA + 0.44·FTA − OREB + TOV), ≥ 5 games | mean 0.15338, SD 0.01723 |
| NBA | `nba_hvh` | z(`tovr`) ≥ 0.5 and z(`odtor`) ≥ 0.5 | — |
| NCAAB | `tot2` | (F.tor − L.tor) + (D.dtor − L.tor) + (D.tor − L.tor) + (F.dtor − L.tor), CLA-061 shrunk as-of rates, both teams ≥ 5 games | terciles q1 = −0.008865, q2 = +0.010122 (November) |
| NHL | `ls` (looseness), `pa` (forecheck) | Per game: `ls` = own D-zone giveaways + opponent O-zone takeaways; `pa` = opponent D-zone giveaways + own O-zone takeaways; as-of means, ≥ 5 games | frozen from pre-Dec-3 team-games (`nhl_tf501.jsonl`) |
| NHL | `nhl_lvf`, `nhl_edge` | `lvf`: z(own `ls`) ≥ 0.5 and z(opp `pa`) ≥ 0.5; `edge`: z(own `pa`) ≥ 0.5 and z(opp `ls`) ≥ 0.5 | — |
| MLB | `swing_time`, `perc_velo` | Hitter median swing_length / bat_speed over the last 300 swings; pitcher mean release_speed × (60.5 / (60.5 − extension)) over the last 3 starts | to be frozen on April 2027 |

---

## 6. Test plans for what is still open

All test plans follow the same rules:
- chronological walk-forward only
- the comparator is the mid (or the global-shift model where the base model is miscalibrated)
- paired Brier with game-clustered t
- report hit rate, calibration by decile, Brier and n
- every look goes into the multiple-testing ledger

- **T-NCAAB (lead):**
  1. Rebuild `tot2` for 2025-26 from the cbb season box (same CLA-061 recipe) and run the exact expanding walk-forward from `ncaab_wf501.json`.
  2. Score the frozen-tercile tail table on 2025-26 and on the first 300 post-Dec-26 games once Blaine opens them.
  - Pass only if forward t ≤ −3.0 on the total residual **and** the high-tercile over-15 rate is ≥ 4 pp below the rest in both periods.
  - Even then, NCAAB stays off live tickets unless Blaine changes that rule.
- **T-NCAAF:**
  1. Pull a season of team box data from CFBD.
  2. Build `qb_sk_rate` × `opp_sk_made`.
  3. Test on QB passing-yard rungs (book alt lines as the price), on total residuals, and on bowl games separately (opt-out flag).
  - Bowls give about 40 games a year, so expect no verdict before a second season.
- **T-MLB:**
  1. Pull 2024–2026 Statcast pitch-level data with bat tracking (pybaseball, free).
  2. Join to the specialist's batter hits/TB and pitcher K walk-forward.
  3. Add `swing_time × perc_velo` as one offset term.
  - Pass bar: walk-forward Brier gain with t ≤ −3.0 on hits 1+ floors at 80%+ against the Kalshi mid, in at least 2 of 3 seasons.
- **T-NHL / T-NBA:** closed. Re-check only through the shadow post-mortem rows (section 7) once 300+ forward legs per tag exist.

---

## 7. Shadow output (log only; never read by a live decision)

### 7.1 Schema `cla501.xsport_pressure.v1` (one row per candidate or placed leg)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla501.xsport_pressure.v1"` |
| `built_at_utc` | str | Writer time; must be before the game starts |
| `sport` | str | one of `nfl`, `ncaaf`, `nba`, `ncaab`, `nhl`, `mlb` |
| `event_id`, `team`, `opp` | str | ESPN or NHL event id, team codes (Kalshi→league map: `LA`→`LAK`, `NJ`→`NJD`, `SJ`→`SJS`, `TB`→`TBL`, `UTAH`→`UTA`; NFL `JAX`→`JAC`, `LA`→`LAR`) |
| `leg_ticker`, `side`, `family`, `prot`, `ask`, `bid`, `mid` | | Leg facts at build time |
| `actor_z` | float or null | NFL `hold_z`; NBA z(`tovr`); NHL z(own `ls`); NCAAF z(`qb_sk_rate`); MLB z(`swing_time`) |
| `disrupt_z` | float or null | NFL `def_qbhit_z`; NBA z(`odtor`); NHL z(opp `pa`); NCAAF z(`opp_sk_made`); MLB z(`perc_velo`) |
| `mirror_z` | float or null | NBA own-defence z(`odtor`); NHL `edge` z-sum; else null |
| `game_tot2` | float or null | NCAAB only |
| `tag` | str | `HVH` (both z ≥ 0.5), `HEAT` (disrupt_z ≥ 1), `MIRROR`, `NONE` |
| `n_prior_actor`, `n_prior_opp` | int | Games in each window |
| `outcome` | int or null | Filled only after settlement, by the post-mortem writer |
| `promoted`, `decision_used` | bool | Always `false` |

### 7.2 Pseudocode

```
FROZEN = load("cla501_scales.json")           # section 5 values; never refit silently
for leg in candidate_pool(sport in CORE6):
    g = game(leg); t, o = teams(leg)
    if g.start_utc <= now_utc: continue        # pre-game only
    A = actor_window(sport, leg.player or t, before=g.date)    # strictly earlier games
    D = disrupt_window(sport, o, before=g.date)
    if A.n < MIN_N[sport] or D.n < MIN_N[sport]:
        emit(row(leg, tag="NONE", actor_z=None, disrupt_z=None)); continue
    az = (A.rate - FROZEN[sport].actor_mean) / FROZEN[sport].actor_sd
    dz = (D.rate - FROZEN[sport].disrupt_mean) / FROZEN[sport].disrupt_sd
    tag = "HVH" if az >= 0.5 and dz >= 0.5 else "HEAT" if dz >= 1 else (
          "MIRROR" if mirror(sport, t, o) >= 0.5 else "NONE")
    emit(row(leg, az, dz, tag, promoted=False, decision_used=False))
# post-settlement: join outcome by leg_ticker; recompute cells and the walk-forward in 3.3/3.5
```

### 7.3 Prototype Python (standard library; **not executed** — `python3` is refused in this runner)

```python
import json, math

MIN_N = {"nba": 5, "nhl": 5, "ncaab": 5, "nfl": 4, "ncaaf": 4, "mlb": 3}
SCALES = {  # frozen pre-Dec-3 2026 (section 5)
    "nba": {"actor": (0.10505, 0.03611), "disrupt": (0.15338, 0.01723)},
}

def nba_poss(fga, fta, orb, tov):
    return fga + 0.44 * fta - orb + tov

def nba_tovr(prior_games):
    """prior_games: player box rows strictly before the leg's game, min > 0."""
    load = sum(r["fga"] + 0.44 * r["fta"] + r["ast"] + r["to"] for r in prior_games)
    return (sum(r["to"] for r in prior_games) / load) if load > 0 else None

def nba_odtor(opp_prior_team_games):
    """opp_prior_team_games: rows for the opponent team, each with the box of ITS opponent ('o')."""
    poss = sum(nba_poss(r["o"]["fga"], r["o"]["fta"], r["o"]["orb"], r["o"]["tov"]) for r in opp_prior_team_games)
    return (sum(r["o"]["tov"] for r in opp_prior_team_games) / poss) if poss > 0 else None

def tag(az, dz, mz=None):
    if az is not None and dz is not None and az >= 0.5 and dz >= 0.5:
        return "HVH"
    if dz is not None and dz >= 1.0:
        return "HEAT"
    if mz is not None and mz >= 0.5:
        return "MIRROR"
    return "NONE"

def shadow_row(leg, az, dz, mz=None, tot2=None):
    return {"schema": "cla501.xsport_pressure.v1", "sport": leg["sport"],
            "event_id": leg["event_id"], "team": leg["team"], "opp": leg["opp"],
            "leg_ticker": leg["ticker"], "side": leg["side"], "prot": "PROT" in leg["ticker"],
            "ask": leg.get("ask"), "bid": leg.get("bid"),
            "mid": (leg["ask"] + leg["bid"]) / 2 if leg.get("ask") is not None and leg.get("bid") is not None else None,
            "actor_z": az, "disrupt_z": dz, "mirror_z": mz, "game_tot2": tot2,
            "tag": tag(az, dz, mz), "outcome": None, "promoted": False, "decision_used": False}

def clustered_brier_t(rows, f_new, f_base):
    """Paired Brier difference, clustered by event_id. Negative t means f_new is better."""
    by = {}
    for r in rows:
        d = (r["y"] - f_new(r)) ** 2 - (r["y"] - f_base(r)) ** 2
        by[r["event_id"]] = by.get(r["event_id"], 0.0) + d
    s = sum(by.values()); v = sum(x * x for x in by.values())
    return s / math.sqrt(v) if v > 0 else float("nan")
```

---

## 8. Promotion criteria (none met)

An analog from this brief may go to Blaine for review only when **all** of these hold:
1. **Forward t ≥ 3.0** in absolute value, from paired Brier against the mid (or against the global-shift model where the base model is miscalibrated), clustered by game, on games after the sealed holdout opens.
2. At least 300 unique forward legs from at least 40 games, with the same sign in at least three of four forward fortnights **and** in a second season where one exists. That second-season condition is what kills the NCAAB lead today.
3. On real tickets, the flagged legs' hit rate is at least 5 pp below their mean ask, and passed winners per saved miss is at least 1.0 lower than random removal (CLA-409 design).
4. The look is counted in the multiple-testing ledger and survives Holm across this brief's looks. It is then paper-tested on single contracts (for example $1.00 per contract) with one untouched holdout, before any ticket use.

Live rules this brief does not touch:
- Protected Picks on every Kalshi ticket and `*PROT` on every YES player prop.
- Dabble slips exactly 16 legs.
- When a safer rung is at its exposure cap, switch to another player rather than drop to a tighter rung.
- No NCAAB legs on live tickets.

---

## 9. Multiple-testing ledger and Sora note

**Ledger entry (CLA-501):** 78 tested looks.

| Sport | Looks |
|---|---|
| NBA | 25 non-empty calibration cells + 5 walk-forward models = 30 |
| NCAAB | 6 slope looks + 6 controlled slopes + 1 walk-forward + 1 frozen-tercile tail contrast = 14 |
| NHL | 19 production cells + 4 shots walk-forward + 4 points walk-forward + 7 real-leg cells (the table in 3.5 shows 4; YES × `LVF` and YES × `EDGE` hold 3 legs each) = 34 |

Persistence correlations (8) are descriptive and not counted. The Holm threshold for the smallest p at α = 0.05 is about |z| ≥ 3.2.
- Only the in-sample NCAAB December total-residual slope clears it (t −4.1). It is post hoc, and its walk-forward version does not clear it (t −1.0).
- No other look clears |z| ≥ 3.2 except the base-rate rows ("all" points cells), which describe known production under-prediction rather than this topic.

**Sora (open exploration, 3 bullets) [J]:**
- Hypothesis for Maya: NCAAB "friction" games (high combined turnover exposure plus a whistle-heavy crew, CLA-344) under-shoot extreme overs more than either feature alone. Test it as a single pre-registered tail cell on 2025-26 before any forward look.
- Dead end: defence-side disruption is a weak, volume-confounded trait in the NBA and NHL. Stop spending cycles on "opponent pressure" micro-stats for player floors in those sports.
- Open question: the NHL `LVF` shots-floor cell is the only player-level cell that points the hypothesised way out of sample (t −1.8). Kalshi lists no NHL shots market, so it matters only if a Dabble NHL shots leg type appears.

---

## 10. Reproduction

- **Location:** every file is in `research/claude_architect/reports/CLA-501_scripts/`.
- **Programs:** `README.md` holds the jq programs verbatim.
- **Extracts:** `nba_box501.jsonl`, `nba_feat501.jsonl`, `nba_legs501.jsonl`, `nhl_gt501.jsonl`, `nhl_tf501.jsonl`, `nhl_legs501.jsonl`.
- **Results:** `nba_cells501.jsonl`, `nba_wf501.json`, `ncaab_ols501.json`, `ncaab_ctrl501.json`, `ncaab_wf501.json`, `ncaab_tails501.json`, `nhl_cells501.jsonl`, `nhl_wf_sog501.json`, `nhl_wf_pts501.json`, `nhl_real501.json`.
- **Inputs (read-only, no SQLite opened):** `data/raw/nba_v2/summary/*.json`, `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json`, `CLA-053_scripts/nba_panel_box.jsonl`, `CLA-061_scripts/feat.jsonl`, `CLA-150_scripts/legs150.jsonl` and `kl150.jsonl`, `CLA-062_scripts/gx.jsonl`.

Known gaps:
1. The NBA summaries cover 344 of the season's games, so 2,530 of the 13,215 NBA legs could not be scored.
2. The NHL play-by-play ends Dec 22.
3. NHL giveaway and takeaway counts carry home-scorer bias.
4. The NCAAB walk-forward spans one season.
5. The Python prototype is unexecuted; all numbers come from inline jq.
6. The first NHL points walk-forward was stopped by its background time cap. The rerun with running sums is the one reported.
