# CLA-091: Injury-Cascade Scanner: teammate-out usage redistribution and late-scratch propagation

Claude (Chief Quant & Pre-Live Auditor) · written Sat 2026-12-26 PT · research, spec and prototype only.
No SQLite file opened, no production code edited, no daemon touched, no order or RFQ, nothing committed or pushed.

## Executive summary

1. **Build the scanner as a re-audit trigger, not as a probability engine.** Status facts are reliable enough to act on today; redistribution effects are real but small against the production probabilities, so they should flag legs, not re-price or veto them.
2. **Status layer (NBA, Dec 2–25, 105 games):** a rotation player listed Out about an hour before tip who played his team's previous game sat in 86 of 86 cases. Not listed: 5 of 936 core players sat (0.5%). Day-To-Day: 10 of 30 sat.
3. **One trap in that layer:** a player listed Out who had already missed games still played in 9 of 193 cases (Stephen Curry and Jaylen Brown among them). ESPN lags returns, so the Out list overstates vacated minutes on return nights.
4. **Timing:** of 72 newly absent core players, 79% were listed Out at the last snapshot before T-30, 14% were still Day-To-Day and 7% were never listed. At T-90 only 65% were listed Out. A scan that stops at T-90 misses about one late scratch in three.
5. **Redistribution is real:** with 24+ baseline minutes of newly-out teammates known before tip, survivors played +1.3 minutes and scored +1.3 points over their own baseline; points floors hit 93.4% against 86.5%, and points "ceiling breaks" rose from 18.8% to 26.3%.
6. **It does not improve calibration yet:** a two-fold walk-forward logistic adjustment moved Brier by −0.0002 to −0.0004 on points rungs (about one standard error) and by nothing or the wrong way on rebounds and assists.
7. **On 10,532 real Kalshi legs the production probability is already close inside every cascade class** (all within about one standard error). The largest gap is NO points legs with teammates out: 85.4% hit against 88.3% calibrated (−2.9 ± 2.7 points, 226 legs).
8. **The production minutes projection under-projects survivors by 1.85 minutes** when 24+ newly-out minutes were visible before tip (222 player-games). That is a model-input fix, separate from the scanner.
9. **Deliverables here:** on-disk source inventory for all six sports, event taxonomy, exact features, cascade output schema for the pre-bet audit, untested reference Python, shadow plan and promotion criteria. Extracts and programs are in `research/claude_architect/reports/CLA-091_scripts/`.
10. **Not done:** only NBA has enough saved history to backtest. NFL, NHL, NCAAB, NCAAF and MLB sections are specifications with event-detection demos or priors, labelled as such.

**Evidence labels.** [M] measured this session from the files named. [R] reported by a repo document, not re-run. [D] arithmetic on [M] or [R]. [V] read in code this session. [H] design proposal or hypothesis. [P] prior to be fitted. [U] not verified (general knowledge; web access is withheld in this runner).

**Tooling.** Python and DuckDB are refused in this runner, so every [M] number comes from single-line `jq` programs. Parquet and gzip files were not read. The Python in §7 is therefore untested.

---

## 1. What exists today and where the gap is

### 1.1 Production code that already touches injuries [V]

Line numbers refer to `research/live_snipe/preplacement_gate.py` at 4,060 lines and `research/preflight/prebet_audit.py` at 1,567 lines, as read at about 7:15 PM PT on Dec 26. Other agents edit both files, so re-grep the symbol names before relying on a line number.

| Component | Where | What it does | What it does not do |
|---|---|---|---|
| BP-85 late-news gate | `preplacement_gate.py:3176-3532` (`validate_late_news_gate` at `:3416`) | Fail-closed. Placement only inside T-90 (`LATE_NEWS_WINDOW_MIN = 90.0`, `:3182`), newest saved report must be late and at most 120 minutes old (`:3183`), NHL needs both goalies CONFIRMED (`:3404-3413`) | Checks that a report file exists and is fresh. It never reads who is in the report. Covers `("nba", "nfl", "nhl")` only (`:3184`) |
| Report loader | `load_repo_injury_reports`, `:3272-3311` | Newest NBA official edition or ESPN snapshot per sport from `research/availability/snapshots/<date>/` | Returns a timestamp and a path, no player rows |
| Goalie loader | `load_repo_nhl_goalies`, `:3314-3382` | DailyFaceoff page and near-tip sidecar, newest observation wins | No record of a change since the leg was priced |
| Pre-bet audit, pillar 3 | `prebet_audit.py:1161-1242` | Report freshness (`INJURY_STALE_MIN = 90.0`, `:67`); own-player status: `HARD_OUT` → BLOCK, `QUESTIONABLE` → FLAG (`:104-105`, `:1218-1242`); goalies (`:1243` onward) | Only the leg's own player. Nothing about teammates, opponents, totals or spreads |
| Status index | `load_injury_index`, `:625-685`; `_players_from_espn`, `:561-568` | Newest report at or before the audit time, `{normalized name: status}` | Keyed by name only, no team (same collision class as CLA-003 defect D5). No diff between snapshots, so no notion of an event or of when it happened |
| Audit entry point | `fast_parlay_placer.py:449` (`run_prebet_audit`), `preplacement_gate.py:4045` (`audit_ticket_prebet`) | Runs the 4-pillar audit per ticket and writes a receipt | — |

**Gap.** Nothing on disk turns two snapshots into an event, propagates that event to other legs in the same game, or checks whether a leg's probability was computed before the event. I found no queue object in `fast_parlay_placer.py` (no match for "queue"), so in this report a **queued leg** means any leg on a built ticket that has not yet passed `run_prebet_audit` and been placed [H].

### 1.2 What earlier reports already settled [R]

| Report | Finding used here |
|---|---|
| CLA-024 §2.1 | Seven priced tests of teammate-out information found no edge against the close. Redistribution is real and prices include it. §2.3 F1: the paper scanner's allocator passes through at most 5.4 of 30 vacated minutes |
| CLA-003 §1.1 | Out news moves the YES price 3.5 points within 15 minutes (GH-021); late-to-out legs hit 0.810 against 0.901 (GH-011). Official report governs over ESPN (D3) |
| CLA-058 | Shock flags predicted minutes shocks, yet flagged YES legs still out-hit their ask, so minutes signals must not become vetoes without a leg-level test. With a clean status in the last forecast, 0.6% of 24+ minute players sat |
| CLA-039 | NBA rotation players not on the ESPN feed an hour before tip sat 1.9% (36/1,854); NFL regulars listed Questionable were inactive 32% (28/87) |
| CLA-060 | At about T-55 the DailyFaceoff label named the starter in 59 of 60 cases; a goalie swap moves a skater 2+ points leg −0.5 ± 1.5 points; both goalies Confirmed in only 16 of 38 games at T-55 |
| CLA-059 | NFL team passing 175+ yards: 82.5% with a regular QB in calm weather, 58.2% with a backup QB in 10+ mph wind. Reception floors barely move (89.7–91.4%) |

Design consequence: the stated prior for this scanner is **no gain against the price** [H]. Its job is to stop stale legs and to keep our own probabilities honest, which is what the standing rule "true leg hit probability and calibration over quote EV" asks for.

---

## 2. News sources already on disk

All counts [M] unless tagged.

| Sport | Path | Coverage | Content | Limits |
|---|---|---|---|---|
| NBA, NFL | `data/_guardian_injury_archive/` + `index.csv` | Index has 155 rows (122 from `data/raw/nba_v2/injuries`, 6 backfill, the rest NFL). Twelve day-folders on disk, Dec 4–23 | ESPN injury JSON: team, athlete, status, item date, short and long comment, `details.fantasyStatus`, `details.type`, `details.returnDate` | The working tree shows the Nov 25–Dec 1 archive files as deleted. A `cat` over the NBA archive stops with a parse error after 32 files (snapshots Dec 4 → Dec 19 read) |
| NBA | `data/raw/nba_v2/injuries/*.json` | 167 non-temporary files, Nov 25 → Dec 26 | Same ESPN layout | One a day until Dec 1; dense only on some days. `2026-12-20.json` is 290,816 bytes against about 1.39 MB for its neighbours and was skipped as truncated. Many `.tmp` leftovers from Dec 19–20 |
| NBA | `research/availability/snapshots/<date>/nba_inj_<HHMM>PT.json` | 88 snapshots, Dec 21 → Dec 26, 11 to 18 a day | Same ESPN layout, capture time in the name and in `timestamp` | Unofficial. The Dec 8–18 folders hold only the official PDFs |
| NBA | `research/availability/snapshots/<date>/nba_official_<edition>_<capture>PT.pdf/.txt` | From Dec 8. On Dec 26 the editions run 9:00 AM, 10:00, 10:30, 11:00 ET and then every 15 minutes to 5:00 PM ET | Official report including the reason text [R CLA-003 §1.3] | Most editions are PDF only; a `.txt` exists for a few |
| NFL | `data/raw/nfl_v4/injuries_current_<UTC>.json` | 22 distinct snapshots, Nov 25 → Dec 26, about 800 rows each | ESPN layout; statuses Active, Questionable, Doubtful, Out, Injured Reserve, Suspension; fantasy tags such as `PUP-R`, `NFI-R`, `IR-R` | About one snapshot a day or fewer. No snapshot is timed to the inactive list |
| NFL | `research/availability/snapshots/<date>/nfl_inj_<HHMM>PT.json` | 24 files, Dec 23 → Dec 26 | Same | Four days only |
| NFL | `data/raw/nfl_v4/roster_weekly_2026.csv` | Weekly | `status` (for example `ACT`), `status_description_abbr`, `week`, `depth_chart_position` | Ground truth for who was active, after the fact |
| NHL | `research/availability/snapshots/<date>/nhl_inj_<HHMM>PT.json` | 88 files, Dec 21 → Dec 26, mean 112 rows | Out, Injured Reserve, Day-To-Day | Six days only |
| NHL goalies | `research/nhl/near_tip/nhl_near_tip_<date>.json` | Dec 16, 17, 18, 21, 22, 26 | Per game: goalie name, status, `status_updated_utc`, `goalie_flips`, `late_goalie_flip`, `windows_refreshed` (T-90 and T-30) | Six dates |
| NHL goalies | `research/nhl/pregame_<date>/dfo_goalies_*.html`, `data/raw/lineups/dailyfaceoff/<date>/` | 21 dated folders under `data/raw/lineups/dailyfaceoff` | DailyFaceoff pages | The dated folders are gzip and were not readable here [R, memory note from CLA-060] |
| NCAAB | `research/availability/snapshots/<date>/ncaab_inj_*PT.json` | Files exist from Dec 21 | **Empty.** Of 94 college files (NCAAB and NCAAF together) 88 hold zero rows and the rest at most 3; the NCAAB file inspected was empty | There is no structured college-basketball injury feed on disk |
| NCAAF | `ncaaf_inj_*PT.json`; `reports/CLA-062_scripts/gx.jsonl` | Bowl season | At most 3 rows per file; CLA-062 has who-sat labels from box scores [R] | Opt-outs are not in the ESPN feed |
| MLB | none (off-season) | — | Probable pitchers are in `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json` [R, CLA-063] | No lineup or injured-list feed on disk |
| NBA lineups | `data/raw/lineups/rotowire/<date>/` | 19 dated folders | Not inspected | [U] |

**Source ranking for the scanner** [H]: official league report or inactive list first, then team-confirmed lineups (starting five, goalie Confirmed, batting order), then ESPN status, then beat notes. A lower source can raise a flag; only the top two can clear one.

---

## 3. Prototype on archived injury data (NBA)

### 3.1 What was built [M]

1. **Status rows.** One row per snapshot × listed player from the three NBA ESPN stores in §2 (`inj_a.jsonl`, `inj_b.jsonl`, `inj_c.jsonl`): snapshot time, team, athlete id, status, item date, fantasy tag, injury type, return date. The first two stores give 16,637 rows from 142 distinct snapshots for 293 players; the availability store adds 9,931 rows from 88 snapshots on Dec 21–26. Coverage is therefore densest in the last week and thin before Dec 9 (one to six snapshots a day).
2. **Point-in-time join** (`casc.jsonl`, 6,667 player-game rows). Each team-game in CLA-058's `pg2.jsonl` gets the newest snapshot at or before T-30, T-90 and T-6h, plus the age of that snapshot. A row counts as covered only when the snapshot is at most 6 hours older than the horizon. Covered games: 105, Dec 2–25. The median T-30 snapshot was taken 34 minutes before the horizon, so about 64 minutes before tip.
3. **Features per player-game**, all from information before the horizon:
   - `own30`, `own90`, `own360`: the player himself is listed Out.
   - `dtd30`, `dtd90`: listed with any other status (in practice Day-To-Day).
   - `pv30`, `pv90`, `pv360`: **newly vacated minutes** = sum of `b10` over teammates listed Out who played the team's previous game (`gap = 0`) and have `b10 ≥ 15`.
   - `po30`: all vacated minutes (any `gap`). `sm30`: largest `b10` among newly-out teammates.
   - `opv30`, `opo30`: the same two sums for the opponent.
   - `b10` is the mean minutes of the previous 10 games played; `gap` is the count of consecutive team games missed just before this one (both from CLA-058, strictly earlier games).
4. **Outcomes** from the same table: minutes, points, rebounds, assists, rolling floor rungs (10th and 25th percentile of the previous 20 games) and a synthetic ceiling rung (§3.5).

No look-ahead enters a feature. The only post-tip quantity used on the feature side is in the *training* folds of §3.6, where realized absences from earlier games stand in for the status feed that did not exist before Nov 25; that is information available before every test prediction.

### 3.2 How far can a status be trusted? [M]

Players with `b10 ≥ 24` who played the previous team game, covered games (1,023 player-games):

| Status at the T-30 snapshot | Player-games | Did not play | Rate |
|---|---|---|---|
| Out | 57 | 57 | 100% |
| Day-To-Day | 30 | 10 | 33% |
| Not listed | 936 | 5 | 0.53% (Wilson 95% about 0.2–1.2%) [D] |

Same at the T-90 snapshot: Out 37/37, Day-To-Day 15/31 (48%), not listed 5/786 (0.64%).

Widening to `b10 ≥ 15`:

| Group at T-30 | Listed | Played anyway |
|---|---|---|
| Out, played the previous game | 86 | 0 (lower Wilson bound on "sits": 95.7%) [D] |
| Out, already missing games (`gap ≥ 1`) | 193 | **9** (4.7%), 228 baseline minutes in total |
| Day-To-Day, played the previous game | 41 | 29 |
| Day-To-Day, already missing games | 19 | 10 |
| Not listed, already missing games | 136 | 98 (72%) |

The nine "Out but played" cases include Stephen Curry (Dec 7, 31 minutes after 3 missed games), Jaylen Brown (Dec 17, 25 minutes after 6) and RJ Barrett (Dec 10, 23 minutes after 3). Two consequences:

- A **new** Out is a hard fact. An **old** Out is a stale-return risk: ESPN had not yet cleared the player about an hour before tip.
- Dropping off the list after missing games is itself a return signal (72% played).

On the leg panel, 46 real legs sat on 4 player-games whose player was listed Out at the T-30 snapshot; all four played. Those are the same stale-return cases. A BLOCK there costs a leg, never a ticket, so the fail-closed direction is right, but the scanner should label it `OWN_OUT_STALE_RETURN_RISK` and let the official report override, as CLA-003 D3 already prescribes.

### 3.3 When does the news arrive? [M]

72 core players (`b10 ≥ 24`) who played the previous game and then sat, covered games:

| Horizon | Cases with a snapshot | Listed Out | Day-To-Day | Not listed |
|---|---|---|---|---|
| T-6h | 17 | 6 (35%) | not split | not split |
| T-90 | 57 | 37 (65%) | 15 (26%) | 5 (9%) |
| T-30 (snapshot about 64 minutes before tip) | 72 | 57 (79%) | 10 (14%) | 5 (7%) |

Reading: a third of new absences are not yet "Out" at T-90, and a fifth are still unresolved an hour before tip. T-6h coverage is too thin to trust (17 cases). BP-85 already forces placement inside T-90; this table says the last scan has to be as close to placement as possible, and that a Day-To-Day tag on a teammate must itself be carried as a pending cascade.

### 3.4 What happens to the teammates? [M]

Survivors: played tonight, played the previous game, `b10 ≥ 18`, at least 10 earlier games, covered games. Buckets are newly vacated minutes known at the T-30 snapshot (`pv30`).

| `pv30` | Player-games (team-games) | Minutes − `b10` | Points − mean | Rebounds − mean | Assists − mean |
|---|---|---|---|---|---|
| 0 | 903 (139) | −0.43 | −0.08 | +0.02 | +0.04 |
| 1–24 | 122 (20) | +0.76 | +0.04 | −0.08 | +0.04 |
| 24–48 | 235 (43) | +1.30 | +1.26 | +0.12 | +0.39 |
| 48+ | 37 (8) | +2.52 | +3.19 | +0.86 | +0.46 |

| `pv30` | Points floor P10 | Points floor P25 | Rebounds floor P25 | Assists floor P25 | Points ceiling break | Rebounds ceiling break | Assists ceiling break |
|---|---|---|---|---|---|---|---|
| 0 | 86.5% | 75.0% | 78.4% | 78.8% | 18.8% (n=754) | 15.6% (705) | 14.4% (582) |
| 1–24 | 84.6% | 69.4% | 75.9% | 70.9% | 19.0% (105) | 17.6% (102) | 12.0% (83) |
| 24–48 | 93.4% | 78.5% | 78.1% | 87.5% | 26.3% (190) | 16.3% (190) | 21.1% (147) |
| 48+ | 94.7% | 96.6% | 85.7% | 88.9% | 30.0% (30) | 17.9% (28) | 8.7% (23) |

Floor rungs are kept only at 4+ points, 2+ rebounds, 2+ assists. A **ceiling break** is points ≥ ⌈1.4 × mean⌉ (mean ≥ 8), rebounds ≥ ⌈1.5 × mean⌉ (mean ≥ 3), assists ≥ ⌈1.6 × mean⌉ (mean ≥ 2); it is the event that kills a NO leg at that rung.

- The effect is in **points and assists**, not rebounds. Below 24 vacated minutes there is nothing.
- Points P10 floor +6.9 points and points ceiling break +7.5 points at 24–48 minutes; unclustered standard errors are roughly 2.5 and 3.5 points [D, the floor count is approximate], so about z = 2.8 and z = 2.1 before allowing for players sharing a game.
- Minutes rise by only 1.3 per survivor because the vacated minutes spread over eight or nine players.

**Returning teammates** (realized, whole table, not point-in-time): with 24+ baseline minutes of teammates back tonight, survivors played −0.40 minutes and the points P10 floor hit 83.7% (n=337) against 88.5% with no return (n=763). This is the mirror cascade, and §3.2 shows the status feed is weakest exactly there.

### 3.5 Opponent effects [M]

On real legs whose **opponent** had 24+ newly vacated minutes: NO legs 84.8% hit against 84.3% calibrated (+0.5 ± 1.3 points, 1,471 legs), YES legs 80.8% against 81.8% (−1.1 ± 1.9, 811 legs). No opponent or pace effect is visible at leg level. Team totals and spreads could not be tested: the forward tracker holds player props only [R, memory note from CLA-077].

### 3.6 Walk-forward test of a cascade adjustment [M]

- **Model.** `logit P(event) = a + b · x`, with `x = clip(newly vacated minutes / 30, 0, 2)`; Newton fit, ridge 0.5 on `b`.
- **Folds (expanding).** Fold 1: train on games before Dec 1, test Dec 1–12. Fold 2: train before Dec 13, test Dec 13–25.
- **Training feature:** realized newly vacated minutes in past games. **Test feature:** `pv30` only, covered games only.
- **Baseline:** the training base rate. **Oracle:** the same model fed realized absences (not available before tip).
- Standard errors are clustered by game (105 test games).

| Target | Test rows | Hit rate | Brier baseline | Brier model | Brier oracle | Model − baseline | `b` (fold 1, fold 2) |
|---|---|---|---|---|---|---|---|
| Points floor P10 | 819 | 87.7% | 0.1083 | 0.1081 | 0.1080 | −0.0002 ± 0.0002 | 0.15, 0.13 |
| Points floor P25 | 1,129 | 75.6% | 0.1846 | 0.1842 | 0.1840 | −0.0004 ± 0.0003 | 0.15, 0.11 |
| Rebounds floor P25 | 1,046 | 78.3% | 0.1703 | 0.1703 | 0.1705 | +0.0001 ± 0.0001 | 0.03, −0.06 |
| Assists floor P25 | 565 | 79.8% | 0.1643 | 0.1647 | 0.1636 | +0.0004 ± 0.0007 | 0.14, 0.28 |
| Points ceiling break | 1,079 | 20.5% | 0.1630 | 0.1626 | 0.1621 | −0.0004 ± 0.0009 | 0.48, 0.34 |
| Rebounds ceiling break | 1,025 | 16.0% | 0.1345 | 0.1345 | 0.1344 | 0.0000 ± 0.0003 | 0.31, 0.13 |
| Assists ceiling break | 835 | 15.2% | 0.1291 | 0.1299 | 0.1297 | +0.0008 ± 0.0010 | 0.61, 0.51 |

Calibration inside the flagged group (`pv30 ≥ 24`):

| Target | Rows | Predicted | Realized | Unflagged predicted / realized |
|---|---|---|---|---|
| Points floor P10 | 155 | 87.3% | 93.5% | 85.4% / 86.5% |
| Points floor P25 | 234 | 77.1% | 80.8% | 74.6% / 75.0% |
| Assists floor P25 | 114 | 77.4% | 87.7% | 72.1% / 78.8% |
| Points ceiling break | 220 | 24.4% | 26.8% | 16.7% / 18.8% |
| Assists ceiling break | 170 | 21.4% | 19.4% | 12.4% / 14.4% |

Reading:

- Direction is right on points, on both sides, in both folds. The gain is about one standard error and cannot be called an improvement.
- The model **under-adjusts points floors** (87.3% predicted, 93.5% realized) and tracks points ceilings.
- Rebounds carry no signal. Assists ceilings over-adjust out of sample.
- The oracle is barely better than the point-in-time version, so status timing is not what limits this; the effect is simply small next to player-level noise.

### 3.7 Real Kalshi legs by cascade class [M]

Panel: `CLA-053_scripts/nba_panel_box.jsonl`, 13,215 graded tracker legs, Dec 3–25; 10,532 join to a covered game. `cp` is the production calibrated probability at the last pre-tip quote (median 52 minutes before tip). Standard errors are clustered by game.

| Side | Class by `pv30` | Legs | Player-games | Games | Hit | `cp` | Ask | Hit − `cp` |
|---|---|---|---|---|---|---|---|---|
| NO | none | 4,722 | 733 | 81 | 83.8% | 84.3% | 84.7% | −0.5 ± 0.8 |
| NO | under 24 | 681 | 103 | 17 | 84.7% | 84.2% | 84.5% | +0.6 ± 1.5 |
| NO | 24+ | 1,387 | 222 | 36 | 81.0% | 81.8% | 81.6% | −0.8 ± 1.5 |
| YES | none | 2,563 | 727 | 81 | 80.6% | 81.3% | 81.7% | −0.7 ± 0.9 |
| YES | under 24 | 383 | 103 | 17 | 82.0% | 82.2% | 82.7% | −0.2 ± 1.9 |
| YES | 24+ | 796 | 218 | 36 | 83.3% | 82.4% | 83.4% | +0.9 ± 2.2 |

Ask ≥ 0.80 only: NO 24+ 86.3% against 88.4% (−2.1 ± 1.6, 859 legs); YES 24+ 87.5% against 86.9% (+0.6 ± 2.1, 521 legs).

Class 24+ by market:

| Leg | Legs | Hit | `cp` | Hit − `cp` |
|---|---|---|---|---|
| NO points | 381 | 77.7% | 80.8% | −3.1 ± 2.7 |
| NO points, ask ≥ 0.80 | 226 | 85.4% | 88.3% | −2.9 ± 2.7 |
| NO points, ask ≥ 0.80, **no** vacated minutes (control) | 863 | 88.4% | 88.6% | −0.2 ± 1.0 |
| NO rebounds | 357 | 82.6% | 81.6% | +1.1 ± 2.4 |
| NO assists | 271 | 81.9% | 82.1% | −0.1 ± 2.4 |
| NO threes | 378 | 82.3% | 82.8% | −0.5 ± 2.6 |
| YES points | 203 | 79.3% | 80.3% | −1.0 ± 3.4 |
| YES rebounds | 267 | 81.6% | 83.8% | −2.1 ± 2.7 |
| YES assists | 151 | 85.4% | 83.9% | +1.5 ± 3.0 |
| YES threes | 175 | 88.6% | 81.6% | +7.0 ± 2.7 |

Reading:

- The production probability is close to calibrated in every class. Nothing here supports a veto.
- The one cell that agrees in sign with §3.4 and §3.6 is **NO points with teammates out** (about −3 points, a little over one standard error). It is the natural first flag.
- YES threes +7.0 ± 2.7 is the largest cell but it is one of ten I looked at and threes were not in the synthetic test; treat it as a hypothesis for the shadow log, not a finding.
- Day-To-Day players who had legs (14 player-games) hit above `cp` on both sides (+2.9 ± 3.8 NO, +5.8 ± 4.6 YES). Those legs exist only for players who went on to be priced, so the sample is selected on playing.

### 3.8 Does the production forecast already know? [M]

| Class | Player-games with legs | Actual − projected minutes |
|---|---|---|
| No vacated minutes | 733 | −0.33 |
| Under 24 | 103 | +0.38 |
| 24+ | 222 | **+1.85** |

- The projection misses the survivor bump almost entirely when the absence was visible about an hour before tip. This agrees with CLA-024 F1 (the allocator passes through at most 5.4 of 30 vacated minutes) [R].
- The panel's `vac` field is zero on all 13,215 legs. Its `ut` field is zero on 185 of the 222 player-games in the 24+ class. I could not find a definition of `ut` or `vac`, so I do not know whether these are "vacated minutes" inputs that never fire or something else [U]. Worth one look by the owner of the forecast code.
- Despite the minutes miss, `cp` is close (§3.7). The calibration layer and the small size of the effect absorb it.

### 3.9 Event detection on the other feeds [M]

- **NFL.** Diffing the 22 saved snapshots per player gives 467 Questionable → Active, 344 Active → Questionable, 142 Questionable → Out (46 at QB/RB/WR/TE), 126 Active → Out (46 skill), 118 Out → Active, 22 Doubtful → Out. The differ works on this feed unchanged. With about one snapshot a day the timing of each transition is unknown to within a day, so no lead-time or leg test is possible.
- **NHL goalies.** 41 games in the six near-tip files had both goalie records, captured a median 55 minutes before puck drop: both CONFIRMED in 16 (39%); team-sides CONFIRMED 53, LIKELY 21, UNCONFIRMED 8; 6 games with at least one recorded flip, 2 flagged as late flips. This matches CLA-060 (16 of 38).
- **NCAAB, NCAAF, MLB.** No usable status history on disk (§2). Nothing was measured.

### 3.10 Limits of the prototype

- One sport, 24 days, 105 covered games. Several legs share a player-game and several players share a game; only the tables that say so use game-clustered errors. §3.2–3.4 use plain counts.
- "T-30" means the newest snapshot at or before T-30, in practice about an hour before tip. On days with one snapshot the join has no coverage at all.
- ESPN status, not the official report. The official PDFs were not parsed.
- The buckets (24 and 48 minutes) and the ceiling multipliers (1.4, 1.5, 1.6) were chosen before looking at outcomes and were not tuned, but the market cells in §3.7 were read after the fact.
- No team total, spread, pace or closing-line test.

---

## 4. Scanner architecture

```
 feeds (§2)  →  normalize  →  status store (append-only, point-in-time)
                                   │ diff against the previous snapshot per (sport, team, player)
                                   ▼
                              EVENTS  (cascade_events_v1)
                                   │ impact graph: event → team, opponent, game
                                   ▼
 built tickets (unplaced legs) → LEG MATCHER → LEG IMPACTS (cascade_leg_impacts_v1)
                                   │
                 ┌─────────────────┼──────────────────────┐
                 ▼                 ▼                      ▼
        pre-bet audit pillar 3   model refresh request   shadow log (graded next day)
```

Five rules hold everywhere [H]:

1. **Events come from diffs, not from snapshots.** An event has a `first_seen` time. A leg's probability is trusted only if it was computed after the newest event touching its game.
2. **Fail closed on status, log only on redistribution.** Own-player Out blocks. Teammate and opponent effects flag.
3. **Never raise a probability.** "Safer" is recorded for calibration, not used to admit a leg that would otherwise fail a floor.
4. **Official beats unofficial** when they disagree; an unofficial source can raise a flag but cannot clear one.
5. **Six core sports only** (`CORE_SPORTS`, `prebet_audit.py:64`). Any other sport key is rejected at ingest.

### 4.1 Event taxonomy

| Event type | Trigger | Sports |
|---|---|---|
| `OUT_NEW` | Not Out → Out, player was in the last game's rotation | all |
| `OUT_CONTINUING` | Out in both snapshots | all |
| `DOWNGRADE` | Not listed or Probable → Questionable, Doubtful or Day-To-Day; Questionable → Doubtful | all |
| `UPGRADE` | Out, Doubtful or Questionable → Probable, Available or Active | all |
| `RETURN_SILENT` | Listed Out with `gap ≥ 1` and then absent from the list, or named in a confirmed lineup | NBA, NHL |
| `INACTIVE_CONFIRMED` | Named on the game-day inactive list | NFL |
| `STARTER_CONFIRMED` / `STARTER_CHANGED` | Goalie Confirmed, or goalie name differs from the previous observation; probable pitcher changed; QB1 changed | NHL, MLB, NFL, NCAAF |
| `LINEUP_SCRATCH` | Expected starter missing from a confirmed lineup or batting order | NBA, NHL, MLB, NCAAB |
| `OPT_OUT` | Bowl opt-out or portal entry | NCAAF |

Severity uses the absent player's role, from strictly earlier games:

| Tier | NBA / NCAAB | NFL / NCAAF | NHL | MLB |
|---|---|---|---|---|
| S1 | `b10 ≥ 28` or top-2 usage | QB1 | starting goalie; top-line centre | starting pitcher |
| S2 | `b10 ≥ 20` | WR1, WR2, RB1, TE1, left tackle | top-6 forward, top-pair defence, first power-play unit | hitters 1–5 in the order, catcher, closer |
| S3 | `b10 ≥ 15` | other skill starters | other regulars | others |

### 4.2 Feature definitions

All use games strictly before the decision time `T`.

**NBA (measured in §3; NCAAB uses the same definitions with 40-minute games [P])**

- `b10(i)`: mean minutes over the previous 10 games played, minimum 5.
- `gap(i)`: consecutive team games missed immediately before this one.
- `V_new(team, T) = Σ b10(j)` over teammates `j` with status Out at `T`, `gap(j) = 0`, `b10(j) ≥ 15`.
- `V_out(team, T)`: the same without the `gap` condition. `V_pending(team, T)`: the same sum over Day-To-Day, Questionable and Doubtful teammates, weighted by the measured sit rates 0.33, 0.33 [P], 0.75 [P].
- `V_ret(team, T) = Σ b10(j)` over teammates with `gap(j) ≥ 1` who are not listed, or are upgraded, at `T`.
- Per-leg exposure excludes the leg's own player from each sum.
- **Class:** `C2` if `V_new ≥ 24`, `C1` if `0 < V_new < 24`, `C0` otherwise. `R2` if `V_ret ≥ 24`.
- **Expected minutes shift** for a survivor (measured means, §3.4): +1.3 at 24–48, +2.5 at 48+, 0 below 24; −0.4 for `R2`. Position-specific allocation is CLA-024 §4.3 and is not re-derived here.
- **Logit shift for the shadow probability** (fold-2 fits, §3.6): points floor `+0.13·x`, points ceiling break `+0.34·x`, with `x = clip(V_new/30, 0, 2)`. Rebounds 0. Assists 0 until the out-of-sample sign is stable.

**NFL [P unless tagged]**

- `QB_CHANGE`: QB1 by snaps over the previous 4 games is Out or inactive. Effect prior from CLA-059 [R]: team passing-yard floors lose about 15–25 points of hit rate when combined with wind; reception floors move 1–2 points.
- `TGT_VAC = Σ` target share over the previous 4 games of inactive WR/TE/RB with share ≥ 0.12. `CARRY_VAC` likewise for rush share ≥ 0.25.
- `OL_OUT`: count of starting offensive linemen inactive (from `depth_chart_position` in `roster_weekly_2026.csv`).
- Survivor target-share shift: `+0.5 · TGT_VAC ·` own share / remaining share [P]. CLA-003 §1.1 quotes a teammate-out shift of +8.0 NFL receiving yards from the FBQ-014/198/345 group [R].

**NHL [P unless tagged]**

- `G_CHANGE`: named starter differs from the starter the leg was priced with. `G_Q`: pre-game save-quality percentile of the new starter, from earlier games only (CLA-060 trap: never whole-season labels).
- Measured skater effect of a swap: −0.5 ± 1.5 points on 2+ points legs [R]. So skater legs get an informational impact; **team-total, game-total, moneyline and spread legs get a FLAG**.
- `TOI_VAC`: summed time on ice of scratched top-6 forwards and top-pair defencemen; `PP1_VAC`: count of first-unit power-play skaters scratched. Linemates and the replacement on the first unit are the survivors.

**NCAAF [P]**: `QB_CHANGE`, `OPT_OUT` count by tier (CLA-062 extracts), same receiving-share logic as NFL with half the weight because depth charts are noisier.

**MLB [P]**: `SP_CHANGE` (voids every pitcher prop on that starter and flags totals, run lines and first-five legs); `LINEUP_SCRATCH` for a hitter (own legs BLOCK); `ORDER_SHIFT` (a hitter moved by two or more slots changes plate-appearance expectation by about 0.11 per slot [U]); catcher change flags stolen-base and strikeout legs.

### 4.3 Leg impact rules

| Situation | Leg type | Direction | Audit status | Evidence |
|---|---|---|---|---|
| Own player `OUT_NEW` / `INACTIVE_CONFIRMED` / `LINEUP_SCRATCH` | any | dead or void | **BLOCK** | 86/86 [M] |
| Own player Out with `gap ≥ 1` (stale-return risk) | any | unknown | **BLOCK**, labelled `OWN_OUT_STALE_RETURN_RISK`; official report may clear | 9/193 played [M] |
| Own player Day-To-Day / Questionable / Doubtful | any | fragile | **FLAG** (already pillar 3) | 33% sat [M] |
| Own player first game back (`gap ≥ 1`, cleared) | YES floor | fragile (ramp) | **FLAG** | CLA-003, CLA-058 [R] |
| Teammate S1/S2 `OUT_NEW`, class C2 | YES floor, points or assists | safer | PASS, impact logged `FLOOR_SAFER` | +6.9 points P10 [M] |
| same | NO ceiling, points | dangerous | **FLAG** `CEILING_DANGEROUS` | +7.5 points break rate; −2.9 ± 2.7 on real legs [M] |
| same | NO ceiling, assists or threes | uncertain | PASS, logged | no stable sign [M] |
| same | rebounds, either side | none | PASS | no effect [M] |
| Teammate pending (Day-To-Day and so on), `V_pending ≥ 8` | NO ceiling, points | may become dangerous | **FLAG** `CEILING_PENDING` | timing table §3.3 [M] |
| Teammates returning, class R2 | YES floor | crowded | **FLAG** `FLOOR_CROWDED` | 83.7% vs 88.5% [M] |
| Any S1 event on either team | game total, team total, spread, moneyline | line moves | **FLAG** `LINE_STALE` if the leg's price time is before the event, else PASS | GH-021: −3.5 points in 15 minutes [R] |
| Opponent S1/S2 out | player props | none seen | PASS, logged | §3.5 [M] |
| NHL `G_CHANGE` after the leg was priced | team and game lines | re-price | **FLAG** | CLA-060 [R] |
| NHL `G_CHANGE` | skater props | negligible | PASS, logged | −0.5 ± 1.5 [R] |
| NFL `QB_CHANGE` | team total, passing and receiving yards | lower | **FLAG**; **BLOCK** if priced before the event | CLA-059 [R] |
| NFL `QB_CHANGE` | reception-count floors | about unchanged | PASS, logged | CLA-059 [R] |
| MLB `SP_CHANGE` | that pitcher's props | void | **BLOCK** | rule [U] |
| Any event with `first_seen` later than the leg's `model_p` time | any leg in that game | unknown | **UNVERIFIED** `MODEL_P_PREDATES_EVENT` until the forecast is refreshed | logic |

The last row is the core of late-scratch propagation. It needs no effect estimate: it only compares two timestamps.

### 4.4 Timing

| Sport | Scan schedule relative to start [H] | Publication facts |
|---|---|---|
| NBA | T-24h, T-6h, every 15 minutes from T-3h, every 5 minutes from T-60 to placement, and once more inside the pre-bet audit | Official editions arrive every 15 minutes on game day (file names, §2) [M]. 21% of new absences are unresolved an hour before tip [M] |
| NHL | Morning-skate pass, T-3h, T-90, T-30 (the two windows the near-tip sidecar already refreshes) | 39% of games have both goalies Confirmed at about T-55 [M] |
| NFL | Friday and Saturday status passes, then every 2 minutes from T-95 to T-75, then T-60 | Inactive lists are published about 90 minutes before kickoff [U]. No saved snapshot is timed to them [M] |
| NCAAB | T-3h and T-30 (starting lineups) | No structured feed on disk [M]; conference availability reports exist for some leagues [U] |
| NCAAF | Daily in bowl season, T-3h, T-60 | Opt-outs arrive days ahead; CLA-062 has the history [R] |
| MLB | T-4h (lineups), T-60, T-15 | Lineups post 2–4 hours before first pitch [U] |

BP-85 stays as written. The scanner adds one requirement inside the T-90 window: the newest scan must be newer than the ticket's newest `model_p`, and at most 10 minutes old at placement [H].

---

## 5. Cascade output schema (consumed by the pre-bet audit)

Two append-only JSONL files per slate under `research/preflight/cascade/<slate_date>/` [H]. Times are UTC ISO strings. Stakes are dollars. The values in both examples are illustrative, not taken from a real event or ticket.

**`cascade_events_v1`** (one row per event)

```json
{
  "schema": "cascade_events_v1",
  "event_id": "nba|401909100|MIN|3032976|OUT_NEW|2026-12-26T00:15:23Z",
  "sport": "nba",
  "game_id": "401909100",
  "kalshi_event_code": "26DEC25MINDEN",
  "start_utc": "2026-12-26T01:00:00Z",
  "team": "MIN", "opponent": "DEN",
  "player": "Rudy Gobert", "player_id": "3032976", "position": "C",
  "event_type": "OUT_NEW",
  "status_from": "Day-To-Day", "status_to": "Out",
  "first_seen_utc": "2026-12-26T00:15:23Z",
  "prev_snapshot_utc": "2026-12-25T23:45:10Z",
  "minutes_to_start": 44.6,
  "source": "espn_injuries", "source_rank": 3, "official": false,
  "source_path": "research/availability/snapshots/2026-12-25/nba_inj_1615PT.json",
  "role": {"tier": "S1", "b10": 31.6, "gap": 0, "start_share_10": 1.0},
  "team_state": {"V_new": 31.6, "V_out": 72.7, "V_pending": 0.0, "V_ret": 0.0, "class": "C2"},
  "stale_return_risk": false
}
```

**`cascade_leg_impacts_v1`** (one row per leg per scan; the audit reads the newest row per leg)

```json
{
  "schema": "cascade_leg_impacts_v1",
  "scan_utc": "2026-12-26T00:20:02Z",
  "ticket_id": "bp_1226_500x_03", "leg_index": 4,
  "venue": "kalshi",
  "ticker": "KXNBAPTS-26DEC25MINDEN-MINAEDWARDS5-35",
  "side": "no", "is_prot": false,
  "sport": "nba", "game_id": "401909100",
  "leg_player": "Anthony Edwards", "leg_team": "MIN", "market": "player_points", "line": 35,
  "model_p": 0.93, "model_p_utc": "2026-12-25T23:30:00Z", "side_ask": 0.93,
  "relation": "TEAMMATE",
  "event_ids": ["nba|401909100|MIN|3032976|OUT_NEW|2026-12-26T00:15:23Z"],
  "impact_codes": ["CEILING_DANGEROUS", "MODEL_P_PREDATES_EVENT"],
  "direction": "worse",
  "audit_status": "UNVERIFIED",
  "shadow": {"x": 1.05, "logit_shift": 0.36, "p_shadow": 0.905, "minutes_shift": 1.3},
  "action": "REFRESH_MODEL_P",
  "replacement_hint": {"needed": false, "rule": "different_player_same_class"},
  "stake_dollars": 1.00,
  "standing": {"core_sport": true, "protected_picks": true, "prot_required": false}
}
```

Field rules:

- `relation` ∈ `OWN`, `TEAMMATE`, `OPPONENT`, `GAME`.
- `impact_codes` come from §4.3. `audit_status` is the worst of the leg's codes on the audit's own scale (`PASS < UNVERIFIED < FLAG < BLOCK`, `prebet_audit.py:76`).
- `direction` ∈ `safer`, `worse`, `void`, `unknown`, `none`.
- `shadow.p_shadow` is logged, never used for selection, until §8 passes.
- `action` ∈ `NONE`, `REFRESH_MODEL_P`, `REPLACE_LEG`, `HOLD_UNTIL_OFFICIAL`.
- `standing.prot_required` is true for every YES player prop; a row with `side = "yes"`, a player market and `is_prot = false` is itself a BLOCK under the standing rules, independent of any injury.

**Consumption in the audit** [H]. Add one check to pillar 3, next to `player_availability` (`prebet_audit.py:1218-1242`):

```
ck.add(P3, "injury_cascade", <audit_status>, "<impact_codes>; events=<n>; scan age <m> min", leg_index=i, ticker=tk)
row["checks"]["injury_cascade"] = <audit_status>
row["cascade"] = {"impact_codes": [...], "event_ids": [...], "p_shadow": ..., "scan_utc": ...}
```

- No cascade file, or the newest scan older than 10 minutes: `UNVERIFIED` (the audit already treats UNVERIFIED as not-PASS).
- The receipt then carries the cascade state of every leg at placement, which is what the next-day grader needs.

**Replacement policy under the standing rules** [H]:

- A blocked leg on a **Dabble** slip must be replaced; the slip is always exactly 16 legs (`DABBLE_REQUIRED_LEGS = 16`, `prebet_audit.py:65`). The scanner never emits a 15-leg slip.
- A blocked or flagged ceiling leg is replaced by a leg on a **different player**, never by a tighter rung on the same player. The same applies when the safer rung is at its exposure cap.
- Every Kalshi parlay keeps Protected Picks enabled and every YES player prop stays on its *PROT ticker. The cascade never proposes a standard-ticker YES prop as a replacement.
- The cascade never proposes a NO leg that BP-87 refuses (`KXNBAREB` below 16+, `KXNBAPTS` below 35+, ask and model below 0.92; `BP87_EXTREME_TAIL_NO_MIN_RUNG`, `preplacement_gate.py:3561-3563`), and it respects the one-ticket-per-slate NO cap (`:3551`).

**Dollar scale** [D]. Default stake is $1.00 per ticket (`DEFAULT_MAX_STAKE`, `preplacement_gate.py:83`). If a NO points leg priced at 0.883 is really 0.854, the ticket's win probability falls by the factor 0.967. On a ticket whose expected return equals its $1.00 stake, that is about $0.03 of expected value per ticket carrying one such leg. A blocked own-player leg on a 500x ticket is the full $1.00.

---

## 6. Per-sport summary

| Sport | Status source ready? | Cascade model ready? | What ships first |
|---|---|---|---|
| NBA | Yes: ESPN several times an hour since Dec 21, plus official editions | Measured (§3); small | Event differ, timestamp rule, `CEILING_DANGEROUS` and `FLOOR_CROWDED` flags, shadow probabilities |
| NHL | Goalies yes (near-tip sidecar); skater injuries from Dec 21 | Goalie effect measured by CLA-060; skater scratches not | Goalie-change events with the timestamp rule; flags on team and game lines |
| NFL | ESPN daily; **no inactive-list capture** | Priors from CLA-059 and FBQ-345 | Add a T-90 capture first; until then every NFL leg is UNVERIFIED on the cascade check after T-95 |
| NCAAB | **No feed** | None | Box-score absence history from `data/cbb/summaries` to build role tiers; lineup capture at T-30; market-move proxy |
| NCAAF | Three rows a day | CLA-062 opt-out labels | Opt-out and QB-change events entered from the availability logs |
| MLB | None until the season | None | Probable-pitcher and lineup differ specified now, built before Opening Day 2027 |

---

## 7. Reference implementation (untested; Python is refused in this runner)

```python
# research/preflight/injury_cascade.py  (proposed; read-only on feeds, writes only cascade JSONL)
from __future__ import annotations
import json, math
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path

CORE_SPORTS = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")
OUT = {"out", "injured reserve", "suspension", "inactive", "scratched"}
PENDING_W = {"day-to-day": 0.33, "questionable": 0.33, "doubtful": 0.75}
C2_MIN, ROLE_MIN, MAX_SCAN_AGE_MIN = 24.0, 15.0, 10.0
LOGIT_SHIFT = {("player_points", "floor"): 0.13, ("player_points", "ceiling"): 0.34}  # per x = V_new/30

def load_espn(path: Path) -> tuple[datetime, dict]:
    d = json.loads(path.read_text(encoding="utf-8"))
    ts = datetime.fromisoformat(d["timestamp"].replace("Z", "+00:00"))
    rows = {}
    for team in d.get("injuries") or []:
        for it in team.get("injuries") or []:
            a = it.get("athlete") or {}
            href = ((a.get("links") or [{}])[0]).get("href", "")
            pid = href.split("/id/")[1].split("/")[0] if "/id/" in href else None
            tm = (a.get("team") or {}).get("abbreviation")
            if pid and tm:
                rows[(tm, pid)] = {"name": a.get("displayName"), "status": str(it.get("status") or "").strip(),
                                   "pos": (a.get("position") or {}).get("abbreviation")}
    return ts, rows                                   # keyed by (team, athlete id), never by name alone

def diff_events(sport, prev, cur, prev_ts, cur_ts, roles) -> list[dict]:
    """roles[(team, pid)] = {"b10": float, "gap": int} built from games strictly before cur_ts."""
    ev = []
    for key in set(prev) | set(cur):
        a, b = prev.get(key, {}).get("status", ""), cur.get(key, {}).get("status", "")
        if a == b:
            continue
        role = roles.get(key, {})
        was_out, is_out = a.lower() in OUT, b.lower() in OUT
        if is_out and not was_out:
            typ = "OUT_NEW"
        elif was_out and not is_out:
            typ = "RETURN_SILENT" if b == "" else "UPGRADE"
        elif b == "":
            typ = "UPGRADE"
        else:
            typ = "DOWNGRADE" if a == "" else "STATUS_CHANGE"
        ev.append({"sport": sport, "team": key[0], "player_id": key[1], "event_type": typ,
                   "status_from": a or "Not listed", "status_to": b or "Not listed",
                   "first_seen_utc": cur_ts.isoformat(), "prev_snapshot_utc": prev_ts.isoformat(),
                   "role": role, "stale_return_risk": bool(is_out and role.get("gap", 0) >= 1)})
    return ev

def team_state(team, cur, roles, exclude_pid=None) -> dict:
    v_new = v_out = v_pend = 0.0
    for (tm, pid), row in cur.items():
        if tm != team or pid == exclude_pid:
            continue
        r = roles.get((tm, pid), {})
        b10, st = float(r.get("b10") or 0.0), row["status"].lower()
        if b10 < ROLE_MIN:
            continue
        if st in OUT:
            v_out += b10
            if r.get("gap", 0) == 0:
                v_new += b10
        elif st in PENDING_W:
            v_pend += PENDING_W[st] * b10
    return {"V_new": v_new, "V_out": v_out, "V_pending": v_pend,
            "class": "C2" if v_new >= C2_MIN else ("C1" if v_new > 0 else "C0")}

def leg_impact(leg, cur, roles, events, scan_ts) -> dict:
    """leg: sport, team, player_id, market, side, kind ('floor'|'ceiling'|'line'), model_p, model_p_utc."""
    codes, status = [], "PASS"
    def bump(code, st):
        nonlocal status
        codes.append(code)
        order = {"PASS": 0, "UNVERIFIED": 1, "FLAG": 2, "BLOCK": 3}
        status = st if order[st] > order[status] else status
    own = cur.get((leg["team"], leg.get("player_id")))
    if own:
        st = own["status"].lower()
        if st in OUT:
            gap = roles.get((leg["team"], leg["player_id"]), {}).get("gap", 0)
            bump("OWN_OUT_STALE_RETURN_RISK" if gap >= 1 else "OWN_OUT", "BLOCK")
        elif st in PENDING_W:
            bump("OWN_PENDING", "FLAG")
    ts = team_state(leg["team"], cur, roles, exclude_pid=leg.get("player_id"))
    kind = leg["kind"]
    if ts["class"] == "C2" and leg["market"] == "player_points":
        bump("CEILING_DANGEROUS", "FLAG") if kind == "ceiling" else codes.append("FLOOR_SAFER")
    if ts["V_pending"] >= 8.0 and kind == "ceiling" and leg["market"] == "player_points":
        bump("CEILING_PENDING", "FLAG")
    mp_ts = datetime.fromisoformat(leg["model_p_utc"].replace("Z", "+00:00"))
    game_events = [e for e in events if e["team"] in (leg["team"], leg.get("opponent"))]
    if any(datetime.fromisoformat(e["first_seen_utc"]) > mp_ts for e in game_events):
        bump("MODEL_P_PREDATES_EVENT", "UNVERIFIED")
    x = min(2.0, ts["V_new"] / 30.0)
    b = LOGIT_SHIFT.get((leg["market"], kind), 0.0)
    p = min(max(float(leg["model_p"]), 1e-6), 1 - 1e-6)
    sign = 1.0 if (kind == "floor") == (leg["side"] == "yes") else -1.0   # floor YES gains, ceiling NO loses
    p_shadow = 1 / (1 + math.exp(-(math.log(p / (1 - p)) + sign * b * x)))
    return {"schema": "cascade_leg_impacts_v1", "scan_utc": scan_ts.isoformat(), "impact_codes": codes,
            "audit_status": status, "shadow": {"x": x, "logit_shift": sign * b * x, "p_shadow": p_shadow},
            "team_state": ts}
```

Notes on the sketch:

- `kind` must be assigned per leg before the call: a YES leg at or below the player's P25 rung is a floor; a NO leg at or above ⌈1.4 × mean⌉ is a ceiling; game and team lines are `line`.
- `roles` must be rebuilt from box scores before each slate. For NBA, `CLA-058_scripts/pg1.jsonl` shows the exact construction; ESPN boxes list only players who dressed, so absences have to be rebuilt from the team schedule.
- The NFL, NHL and MLB differs reuse `diff_events`; only `team_state` and the impact rules change per §4.2–4.3.

The `jq` equivalents that produced §3 are in `CLA-091_scripts/README.md`.

---

## 8. Shadow plan and promotion criteria

**Stage 0, can ship on logic alone** (no statistical gate; review by the owner):

- The event differ and both JSONL files, written in shadow.
- `MODEL_P_PREDATES_EVENT` as UNVERIFIED in the audit.
- `OWN_OUT` keyed by (team, athlete id) instead of name.
- Acceptance: on 10 consecutive slates the differ emits an `OUT_NEW` for every core player who sat after playing the previous game and was listed Out before tip, and emits none for a player who was already Out in the previous snapshot. In the archive that is 57 of 72 achievable at the T-30 snapshot; the other 15 were never listed Out before the last capture.

**Stage 1, shadow log (now → at least 60 slate dates)**

Per graded leg store: cascade class, impact codes, `model_p`, `p_shadow`, ask, result, event lead minutes, source rank. Report weekly, by code and by sport:

- hit rate, mean `model_p`, mean `p_shadow`, hit − `model_p` with game-clustered standard error;
- Brier of `model_p` and of `p_shadow`, and the paired difference with game-clustered standard error;
- reliability in 5-point bins for each;
- sample sizes as legs, player-games and games.

**Stage 2, promotion tests (pre-registered)**

| Change | Promote when | Kill when |
|---|---|---|
| `CEILING_DANGEROUS` becomes a BLOCK for NO points legs | At least 150 class-C2 games and hit − `model_p` ≤ −3.0 points with a game-clustered z ≤ −2.5, and the same sign in each half of the sample | After 150 games the gap is inside ±1.5 points: keep as an informational code |
| `p_shadow` replaces `model_p` on flagged points legs | Paired Brier difference negative with z ≤ −2.5 over at least 150 C2 games, and flagged-bin reliability within 2 points | Brier difference positive after 150 games |
| `FLOOR_CROWDED` becomes a haircut | Point-in-time `V_ret` built first (needs official-report parsing); then the same test as row 1 on YES floors | — |
| `FLOOR_SAFER` used to admit legs | **Not proposed.** The scanner never raises a probability | — |
| NHL goalie-change FLAG on team lines | Needs priced team-line legs, which the tracker does not hold; log only | — |

Sample-size arithmetic [D]: the NO points cell has a clustered standard error of 2.7 points on 36 games. A standard error of 1.2 points, enough to call a 3-point gap at z = 2.5, needs about 5 times the games, roughly 180 class-C2 games. December produced 36 in 23 days, so that is about 115 slate days, into the last weeks of the regular season. A second season of official-report history (CLA-003's 884,284-row table, parquet, not readable here) would shorten this to an afternoon of work in a Python-enabled session.

---

## 9. Defects and tickets

| # | Item | Evidence | Action |
|---|---|---|---|
| T1 | Truncated snapshot `data/raw/nba_v2/injuries/2026-12-20.json` (290,816 bytes) and a matching unreadable file in the archive stream | §2 [M] | Quarantine; make the archiver validate JSON before indexing |
| T2 | Archive index lists files the working tree no longer has (Nov 25–Dec 1) | git status at session start | Decide whether `index.csv` or the tree is the record; the scanner should read the live folders, not the archive |
| T3 | Status index keyed by name only (`prebet_audit.py:561-568`) | [V] | Key by (team, athlete id); same fix as CLA-003 D5 |
| T4 | Production minutes projection misses the survivor bump (+1.85 minutes in class C2) and `vac` is zero on every panel leg | §3.8 [M] | Owner of the forecast code to check whether the vacated-minutes input is wired; CLA-024 F1 names the allocator |
| T5 | No NFL inactive-list capture | §2 [M] | Add a capture at T-90 to T-75; until then the NFL cascade check is UNVERIFIED |
| T6 | No NCAAB status source | §2 [M] | Capture starting lineups at T-30; build absence history from `data/cbb/summaries` |
| T7 | Stale returns: 9 of 193 listed-Out players played | §3.2 [M] | Parse the official NBA report text so Available and Probable can clear an ESPN Out |
| T8 | Build `research/preflight/injury_cascade.py` from §7, shadow only | — | After T3 |
| T9 | Replicate §3 on 2023–26 official-report history in a Python session | §8 | Needed for every Stage 2 test |

---

## 10. Not verified

- The meaning of the panel fields `ut`, `uo` and `vac`.
- Whether `2026-12-20.json` is truncated (inferred from its size; not parsed) and which archive file breaks the stream.
- Official NBA report contents; only ESPN statuses were scored.
- Every timing statement tagged [U] in §4.4, and all NFL, NCAAF and MLB rule details.
- Every prior tagged [P]. The NFL, NHL, NCAAB, NCAAF and MLB cascades have no backtest.
- Team totals, spreads and pace: no priced legs of those types exist in the files this runner can read.
- The Python in §7 was not executed.
- Production files may have changed after about 7:15 PM PT; line numbers refer to the lengths stated in §1.1.

## Appendix: files written

`research/claude_architect/reports/CLA-091_scripts/`

| File | Content |
|---|---|
| `inj_a.jsonl`, `inj_b.jsonl` | Status rows from `data/raw/nba_v2/injuries` (Nov 25 → Dec 19; Dec 20 → Dec 26) |
| `inj_c.jsonl` | Status rows from `research/availability/snapshots/*/nba_inj_*PT.json` |
| `casc.jsonl` | 6,667 player-game rows with point-in-time cascade features and outcomes |
| `README.md` | The `jq` programs for each table |
