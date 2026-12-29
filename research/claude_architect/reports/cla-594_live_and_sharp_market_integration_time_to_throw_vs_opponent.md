# CLA-594: Live and sharp-market integration — time-to-throw vs opponent pressure (catalog NFL-04)

**Executive summary**

1. **The pressure tag still does nothing, even with live line moves added.** On 12,930 walk-forward QB passing legs (2025–2026), neither the line move nor the mismatch tag nor their interaction improves Brier over the close-based baseline: t −0.73, −0.38 and −0.04. The pressure features also fail to predict late line moves (7 of 8 |z| < 1.9). This is the fifth null for NFL-04 after CLA-130, 220, 315 and 409. Nothing in this topic should boost or veto a leg.
2. **What is worth building is a freshness layer, not an edge.** This run is the first NFL measurement from the Odds API snapshots (800 games, Sep 2024–Dec 26 2026, read with Python). A move of 1 point or more against a tail leg between T-40h and the close passes through about one for one: 85%+ legs hit 88.2% against 90.0% stale and 87.9% close-priced (431 games). A move against the leg between the build snapshot (median T-17h) and the close does not pass through: 90.3% against 90.0% stale. So re-quote any leg whose probability predates a sharp move. Do not shift probabilities by formula.
3. **QB news is the one injury signal that touches this topic, and it reaches the market early.** In team-games where the listed starter changed (213 of 1,596), the final-week implied-total move is 1.50 points against 0.96 for other games. The share of that move made after T-40h is the same as in other games (34% vs 36%). The CLA-220 hold and sack-rate tags are QB-specific, so a starter change must re-key the tag or drop it. It must never carry the old QB's numbers.
4. **The live in-game pressure state does not carry over.** Over 80 games (156 team-halves), first-half sack rate barely persists into the second half (slope 0.14, t 1.6). It does not predict second-half yards per dropback (t 0.05) or net yards (t −0.4). The halftime margin does: −11.5 net pass yards per 7-point lead (t −4.6). NFL live legs stay UNMODELED (`research/live_game/LIVE_LEG_STATUS.md`).
5. **Two traps found.** First, 85% of injury items in the ESPN NFL summary files are stamped after kickoff (median 15.8 days), so they are fetch-time status and leak the future. Second, the archive's "open" line is a preseason number (median 57 days before kick), and its cadence near kick is sparse (median 2 snapshots between T-6h and T-0.5h).
6. **Deliverables.** A shadow gate with checks G0 (freshness), G1 (QB re-key), G2 (re-quote on a sharp move) and G3 (live log-only). It is written as `CLA-594_scripts/nfl04_live_gate.py`, executed with 12 passing unit tests, and emits schema `cla594.nfl04.live.v1`. The report also gives a polling schedule, thresholds and promotion criteria. Every decision field stays `decision_used=false`. Nothing touches live code or tickets.

- **Author:** Claude (Chief Quant & Pre-Live Auditor), 2026-12-28, 04:26–05:00 PT. Research, spec and prototype only.
- **Labels:** **[M]** measured in this run; **[V]** read from a repo file; **[C]** computed from [M]/[V]; **[H]** design choice or hypothesis; **[U]** outside fact not verified here.
- **What ran:** `python3` worked in this session (it was refused for earlier NFL-04 briefs), so the Odds API NFL snapshot parquets could be read for the first time in this family. Scripts and outputs are in `research/claude_architect/reports/CLA-594_scripts/` (README lists the stages).
- **Not touched:** no SQLite or other database (including `data/odds_api_historical/checkpoint.sqlite`), no production file, no daemon, no API call, no order, no RFQ, no git state change. No results for games on or after 2026-12-27 were analysed (see §2.4 for the one partial exception: file headers were read).

---

## 1. Where NFL-04 stands before this brief [V]

| Brief | Result (my summary of the reports and memory notes) |
|---|---|
| CLA-130 walk-forward | A free hold twin (r 0.76 vs PFF time to throw) and a QB-hit pressure twin (r 0.70) were built. Time-to-throw × pressure is null on QB rungs, WR/TE rungs and tail-total/alt-spread classes (212 add-on tests, none with t ≤ −2). The only surviving use is opposing-QB sack rate for Dabble defender sack-under legs: t −3.9 overall, −2.8 on 90%+ legs. |
| CLA-220 prototype | Shadow pipeline `cla220.nfl04.v1`. Frozen sack-under delta `0.0534 − 0.1459 × qsk_z`, shrinking each season (2026 alone t −0.8). Receiver-floor SLOW_VS_HEAT lead: z −1.9, walk-forward t −0.8. |
| CLA-315 leg rules | Dependence runs through the QB: a QB floor and a same-offence receiver floor have residual correlation 0.135. Starter change is a lead: 89.0% vs 92.3% predicted (z −1.5). NFL `*PROT` YES legs priced 85–95c hit 71.8%. |
| CLA-409 post-mortem | Pressure tags have lift 1.03 on misses and flip no ticket. The main December failure mode is offence collapse, which no tag caught. |
| CLA-501 cross-sport | The NBA, NHL and NCAAF analogs are null or untestable; NCAAB has only an under-total lead. |

What had never been tested is the market side: whether NFL line moves pass through to leg outcomes, and whether the pressure tag interacts with them. CLA-113 called NFL "untestable from readable files" (35 games) because `python3` was refused. This run closes that gap.

## 2. Data built in this run

### 2.1 NFL line timelines from the Odds API archive [M]

- Source: `data/odds_api_historical/game_snapshots/sport=nfl/*.parquet`, 1,199 snapshot files, 2,858,126 rows, 865 events, 44 books. I read them with pyarrow (`s0_copy_snapshots.py`) and did not touch the folder's `checkpoint.sqlite`.
- `s1_build_nfl_lines_fast.py` takes the per-snapshot consensus (median across books) of home spread, total and no-vig home win probability. It also takes the sharp value: Pinnacle, else the median of lowvig, betonlineag and matchbook. Pinnacle was present at the close for 99.75% of games.
- Coverage: 823 games before 2026-12-27; 802 joined to `data/raw/nfl_games.csv` (2024: 287, 2025: 285, 2026: 230). The archive close agrees with the nflverse close to a mean absolute 0.21 points on the spread and 0.25 on the total, so the join is sound.
- **Trap: the first snapshot is not a market open.** It sits a median 1,365 hours (57 days) before kickoff, so it is a preseason look-ahead line. I therefore define two horizons:
  - **Early (`e`):** last snapshot at least 40 h before kick, i.e. after midweek practice news has started.
  - **Build (`b`):** last snapshot at least 2 h before kick, which is when tickets are assembled.
- **Trap: cadence near kick is sparse.** The median game has 5 snapshots in the last 24 h and 2 between T-6h and T-0.5h. The second-to-last snapshot sits a median 0.74 h (2024–25) or 0.99 h (2026) before kick. The build snapshot is therefore a median 17.1 h out, not 2 h, and the inactives window (about T-90 min [U]) is not resolved by this archive.

**How often lines move (800 games) [M]**

| Window | Spread move ≥ 1 | Spread move ≥ 2.5 | Total move ≥ 1.5 | Total move ≥ 3 |
|---|---:|---:|---:|---:|
| Early → close | 205 | 34 | 124 | 9 |
| Build → close | 113 | 13 | 58 | 3 |

### 2.2 Joins to the NFL-04 tables [M]

- `team_game_moves.jsonl` has 1,596 team-games. Each row carries early, build and close implied team totals, the CLA-130 features (hold, dpr, olp, mis, taken from `legs_qb.jsonl`) and a QB-change flag. The flag is set when the listed starter `sq` differs from the previous game's main passer `eqb` in `CLA-130_scripts/tf.jsonl`.
- QB passing legs: 19,710 pass-yards and completions rungs (floor and ceiling) from `CLA-130_scripts/legs_qb.jsonl`, of which 12,930 are in test seasons 2025–2026. The baseline `p0` is the CLA-130 chain, fitted on earlier seasons with the **nflverse close** implied team total (`CLA-130_scripts/README.md:93`). This test therefore asks whether the close is sufficient.
- Real Kalshi NFL legs: all 688 legs in `CLA-315_scripts/nfl_graded_legs.jsonl` (Oct 4–Dec 26) joined to a game; 493 have an ask; 60 games.

### 2.3 Live halves [M]

- `s4_live_halves.py` reads `data/raw/grading/espn_nfl_*.json` (89 files of ESPN play-by-play drives). Usable: 80 games, Oct 23 to Dec 26 2026, 156 offence-halves with at least 8 dropbacks in H1 and 5 in H2.
- Dropbacks are pass plays plus sacks (play types `Pass Reception`, `Pass Incompletion`, `Passing Touchdown`, `Pass Interception Return`, `Sack`, `Sack Opp Fumble Recovery`). Net yards use `statYardage`.

### 2.4 Holdout handling

- The line stages drop every game whose ET game day is on or after 2026-12-27 before reading any score.
- The ESPN stages open each file and read `header.competitions[0].date`, then skip sealed games before touching plays or injuries. The test uses the UTC date, so a few late Dec 26 PT games were skipped as well. **Disclosure:** the parser loaded the whole JSON of the sealed files to read that header field; no content beyond the date was read or used.

## 3. Results

### 3.1 T1: do NFL line moves pass through to tail-total and alt-spread legs? [M]

**Method.** Synthetic legs are set off the early or build line at 85, 90 and 95% for four classes: total under, total over, home alt spread and away alt spread. Probabilities come from a Normal with SD fitted on the six strictly earlier seasons' close residuals (totals 13.06–13.28, margins 12.66–12.84). Each leg is scored with its stale probability (`p_stale`) and with the same line re-priced at the close (`p_close`). Errors are clustered by game. All residuals below are percentage points.

| Window, move vs the leg, legs | Legs | Games | Hit | p_stale | p_close | Hit − p_stale (SE) | Hit − p_close (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Early, against ≥ 1 pt, 85%+ | 1,563 | 431 | 88.2 | 90.0 | 87.9 | **−1.8 (1.3)** | +0.3 (1.3) |
| Early, against ≥ 1 pt, 90%+ | 1,042 | 431 | 90.3 | 92.5 | 90.8 | **−2.2 (1.2)** | −0.5 (1.2) |
| Early, flat (< 1 pt), 85%+ | 6,474 | 710 | 90.2 | 90.0 | – | +0.2 (0.5) | – |
| Early, with ≥ 1 pt, 85%+ | 1,563 | 431 | 94.2 | 90.0 | 91.8 | +4.2 (0.9) | +2.5 (0.9) |
| Build, against ≥ 1 pt, 85%+ | 918 | 267 | 90.3 | 90.0 | 88.2 | **+0.3 (1.5)** | +2.2 (1.5) |
| Build, against ≥ 1 pt, 90%+ | 612 | 267 | 92.5 | 92.5 | 91.0 | −0.0 (1.4) | +1.5 (1.4) |
| Build, flat, 85%+ | 7,764 | 761 | 90.1 | 90.0 | – | +0.1 (0.5) | – |
| Build, with ≥ 1 pt, 85%+ | 918 | 267 | 94.2 | 90.0 | 91.6 | +4.2 (1.1) | +2.6 (1.1) |

Brier over 9,600 legs per window: early stale 0.08472 vs close 0.08438; build stale 0.08430 vs close 0.08422.

**Reading.**
- Early moves are information. Against-the-leg legs land on their close price, which means about one-for-one pass-through, as CLA-090 and CLA-113 found for NBA, NCAAB and MLB.
- Late moves (build to close) are not. Against-the-leg legs land on their stale price, and re-pricing them at the close makes them worse.
- Legs with any move beat their close-priced Normal probability by about 2.5 points in both windows, while flat legs are calibrated. This is a modelling artefact, either a fixed SD that is wrong for games that moved or a selection effect. It is not an edge I would act on.
- Per class (early, against ≥ 1 pt): total under −0.6 (SE 2.2), total over −0.8 (2.1), home alt −6.3 (3.9; 80 games), away alt −2.0 (2.7). At the build horizon no class differs from zero by more than 1.2 SE.

**Implication for NFL boosters [H].** The NFL tail-total booster (`research/live_snipe/tail_total_boosters.py:54-57`: line at least 58.5, margin at least 12, side ask at least 0.90, model p at least 0.90) needs a re-quote when the total has moved 1.5 points or more since the leg was priced. It needs no move-based veto. Pressure adds nothing to tail legs (CLA-130 W3: `gpress`, `ghold`, `gtxp`, `ghxd` all null).

### 3.2 T2: does time-to-throw × pressure interact with line moves on QB legs? [M]

**T2a. Do the pressure features predict the late move in the offence's implied total?** These are 1,215 team-games without a QB change, using Pearson r with z = r√(n−3).

| Feature | Early → close r (z) | Build → close r (z) |
|---|---:|---:|
| hold (QB hold twin) | −0.028 (−0.96) | −0.037 (−1.28) |
| dpr (opposing defence QB-hit rate) | +0.053 (+1.84) | +0.072 (+2.52) |
| olp (own line QB hits allowed) | −0.021 (−0.74) | −0.038 (−1.32) |
| mis (additive mismatch) | +0.006 (+0.22) | +0.005 (+0.17) |

One of eight tests reaches |z| 2.5 (Bonferroni p ≈ 0.09), and its sign runs against the pressure story: a tougher pass rush goes with the offence total rising late. The market is not moving late on pressure, so there is nothing to front-run.

**T2b. Walk-forward add-ons on QB passing legs.** Offset logistic on the close-based `p0`; train on earlier seasons, test 2025 and 2026; 12,930 test legs, 38 week clusters. Each feature is signed so that a positive value helps the leg (floors YES, ceilings NO). ΔBrier < 0 means the feature helps.

| Add-on | ΔBrier | SE | t |
|---|---:|---:|---:|
| dE (early → close itt move, per 3 pts) | −0.000074 | 0.000102 | −0.73 |
| dB (build → close itt move) | −0.000142 | 0.000114 | −1.25 |
| mis | −0.000070 | 0.000181 | −0.38 |
| mis + dE + mis × dE | −0.000009 | 0.000201 | −0.04 |
| hold + dpr + dE | +0.000141 | 0.000414 | +0.34 |

**T2b cells.** QB legs with `p0` ≥ 0.85, 2024–2026, residual hit − p0 in points, week-clustered SE.

| Cell | Legs | Hit | p0 | Residual (SE) |
|---|---:|---:|---:|---:|
| Early itt move ≥ 1 pt against the leg | 510 | 89.4 | 91.6 | −2.2 (2.4) |
| Early move ≥ 1 pt with the leg | 705 | 90.8 | 92.3 | −1.5 (1.9) |
| Flat | 7,629 | 91.7 | 92.0 | −0.3 (0.4) |
| QB change | 670 | 90.9 | 92.3 | −1.4 (1.8) |
| Heat (mis ≤ −1) and move against | 83 | 88.0 | 91.6 | −3.6 (7.0) |
| Heat only | 1,242 | 89.7 | 91.3 | −1.6 (1.3) |

Nothing is significant. "Heat and move against" is the combination a steam-plus-tag gate would use, and at 83 legs and 20 weeks it is noise.

### 3.3 T2c: QB news timing [M]

| Group | Team-games | Median final-week path move (itt pts) | Mean net final-week move | Share of movement after T-40h | After T-12h | After T-2h |
|---|---:|---:|---:|---:|---:|---:|
| Listed starter changed | 212 | 2.25 | **1.50** | 33.5% | 26.2% | 20.3% |
| Other | 1,382 | 2.00 | 0.96 | 35.6% | 29.1% | 20.5% |

The mean absolute build-to-close itt move is 0.344 points with a QB change and 0.315 without. QB news makes the final-week move larger but not later. Most of it is priced while the practice reports come out (Wed–Fri [U]). The last 2 hours carry about a fifth of the movement in both groups: that is the inactives and late-steam window, and the archive's 2-hour gaps cannot resolve it.

Replay counts of the gate triggers over 1,596 team-games (`results_s6.json`):
- G2 implied total moved ≥ 1 point build to close: 107 (6.7%); early to close: 235 (14.7%).
- G1 listed starter changed: 213 (13.3%). This includes returns from injury.

### 3.4 T3: real Kalshi NFL legs vs game moves [M]

Residual is hit − ask in points (the ask overstates the probability by about 1–2 points, CLA-097), clustered by game.

| Cell | Legs | Games | Hit | Ask | Residual (SE) |
|---|---:|---:|---:|---:|---:|
| All with an ask | 493 | 60 | 80.7 | 83.0 | −2.3 (2.6) |
| Early itt move ≥ 1 against | 54 | 12 | 83.3 | 82.3 | +1.1 (7.6) |
| Early move ≥ 1 with | 79 | 11 | 91.1 | 85.4 | +5.7 (3.8) |
| Flat | 360 | 50 | 78.1 | 82.6 | −4.5 (2.7) |
| Build move ≥ 0.5 against | 85 | 15 | 76.5 | 85.0 | −8.5 (7.7) |
| SLOW_VS_HEAT tag | 35 | 10 | 80.0 | 86.3 | −6.3 (6.3) |
| SVH and early move against | 6 | 2 | 100 | 89.2 | n/a |

Kalshi prices were set near our placement times, so these cells test whether the remaining move matters. With 11 to 15 games per cell, nothing can be concluded. The flat-cell shortfall (−4.5, z −1.7) is the CLA-409 offence-collapse pattern, not a move effect.

### 3.5 T4: live in-game pressure state [M]

156 offence-halves, 80 games; OLS with game-clustered SE.

- **Persistence:** H2 sack rate = 0.060 + 0.140 × H1 sack rate (SE 0.088, t 1.59). Mean H1 sack rate 7.4%, H2 7.0%.
- **H2 net yards per dropback** on H1 sack rate, H1 yards per dropback and halftime margin: sack-rate t 0.05, H1 yards per dropback t 0.37, margin t 0.95.
- **H2 net pass yards** on the same regressors: sack rate −24 yards per unit rate (SE 60, t −0.40); margin −11.5 yards per 7-point lead (SE 2.5, t −4.64).
- **Sacked 3+ times in H1** (20 halves): H2 net 115 yards and 1.55 sacks. **Sacked ≤ 1 time** (102 halves): 102 yards and 1.00 sacks.

So a pressure-battered first half does not predict a weak second-half passing line. Game script dominates: trailing teams throw more. There are no in-game NFL prop quotes on disk (memory note "live-game-tape-jq-sources"), so no price comparison is possible. Live NFL legs stay UNMODELED, and pressure state is logged only.

### 3.6 T5: injury feed audit [M]

In the 80 ESPN NFL summaries, 675 of 795 injury items (85%) carry an ESPN date after kickoff, a median 15.8 days after. The `injuries` block is the status at fetch time, not at game time. An "OL starter out → more sacks" test cannot be built from these files without look-ahead, and only 14 OL "Out" items stamped before kick exist in 80 games. **Rule [H]:** any NFL injury input must come from a snapshot taken before the decision time (`research/availability/snapshots/<date>/`, which `prebet_audit.load_context` already reads at `research/preflight/prebet_audit.py:736-762`) and must be filtered on its own timestamp. Never use a post-game summary.

## 4. Integration design (shadow)

### 4.1 Principle

The NFL-04 tag never moves a probability, never boosts and never vetoes. The integration layer owns three things:
- **Freshness:** are the sharp line, the injury report and the live tape recent enough to trust?
- **Identity:** was the tag built for the QB who will actually start?
- **Staleness of the leg price:** has a sharp move happened since the leg's mid was taken?

When any of these fails, the response is **re-quote and re-tag**, never a formula shift. CLA-114 showed that the pre-news and post-news mids have equal Brier and that re-quoting is the right response, and §3.1 shows late NFL moves do not pass through.

### 4.2 Gates (implemented in `CLA-594_scripts/nfl04_live_gate.py`)

| Gate | Inputs | Fires when | Shadow action | Evidence |
|---|---|---|---|---|
| **G0 freshness** | Sharp book `book_last_update`; consensus snapshot time; injury report `reported_at`; live tape row age and mismatch flag | Sharp age > 10 min, consensus age > 30 min, injury age > 90 min, tape row > 120 s, or a tape score mismatch | `UNVERIFIED`; `REFRESH_FEEDS` | 30 min and 90 min match `SHARP_STALE_MIN` and `INJURY_STALE_MIN` (`prebet_audit.py:67,70`). The 10 min sharp age is [H] from the CLA-052 latency targets. The tape stale-score trap is from CLA-124. |
| **G1 QB re-key** | Tag `starter_qb_id` (CLA-220 schema); currently listed starter; his qualifying games; largest single-poll spread jump since the leg was priced | Listed starter ≠ tag starter; starter unknown; or a jump ≥ 2.5 pts | `REKEY_REQUIRED` (recompute the CLA-220 windows for the new QB), `NO_QB_HISTORY` (< 3 games: tag nulled, sack-under delta 0), `UNKNOWN_STARTER`, or `CHECK_QB_NEWS` | §3.3; CLA-315 starter-change lead; tags are QB windows (`CLA-130_scripts/README.md:22`). The 2.5 jump threshold is [H], because archive cadence cannot validate it. |
| **G2 steam refresh** | Line at the leg's `prob_ts` vs line now | Player legs: offence itt moved ≥ 1.0. Tail totals: total moved ≥ 1.5. Alt spreads: spread moved ≥ 1.0 | `REQUOTE_REQUIRED`: fetch a fresh Kalshi mid and recompute; if the leg falls below the floor, switch player (never tighten the rung) | §3.1 pass-through; CLA-090 (−4.0 pp on stale legs elsewhere) |
| **G3 live** | `in_game` flag | Always for in-game NFL legs | `UNMODELED_LOG_ONLY`; log H1 dropbacks, sacks and margin | §3.5; `LIVE_LEG_STATUS.md` (NFL row: no model) |

### 4.3 Timing and polling schedule for an NFL Sunday [H]

Kick times and report times are standard NFL practice [U]. The credit costs come from CLA-052: featured lines cost about 3 credits per call per sport, and peak usage is 1.62M credits a month against the 5M plan.

| Window (relative to each kickoff) | Featured odds (h2h, spreads, totals) | Event props (pass yds, rec yds, sacks) | Injury source | Purpose |
|---|---|---|---|---|
| T-96h → T-40h (Wed–Fri practice reports) | Every 60 min | None | ESPN injuries every 30 min | G1: catch QB news when most of it is priced (§3.3) |
| T-40h → T-3h | Every 30 min | Every 2 h per event | Every 30 min | G2 baseline for build-time prices |
| T-3h → T-100 min (ticket build) | Every 10 min | Every 30 min | Every 15 min | G0 and G2 at placement |
| T-100 → T-75 min (inactives, about T-90 [U]) | Every 5 min | Every 10 min | Every 5 min | G1 final check: inactive QB or OL, late steam |
| In-game | Not used | Not used | n/a | G3 log only |

Rough cost [C]: about 82 featured calls × 3 credits ≈ 250 credits for a Sunday's featured lines. Props at 4 to 6 polls × 16 events × about 3 credits [U] ≈ 200–300 credits a week. Both are negligible against the 5M plan. The binding constraint is the feed's own refresh age: CLA-052 measured Pinnacle at 7 s and DraftKings at 138 s.

**Placement timing rule [H]:** for NFL, place after the T-100 min re-check. If a ticket must go earlier (the standing preference is early placement after injury checks), run G1 and G2 again just before submission, and accept that the inactives window is unobserved.

### 4.4 Effect by leg type

| Leg type | What this topic changes | What it must not do |
|---|---|---|
| **Protected star floors** (QB/WR/TE `*PROT` YES) | G1: re-key or null the tag on a starter change. Re-quote receiver floors when their QB changes (CLA-315: 89.0% vs 92.3%). G2: re-quote on an itt move ≥ 1. The CLA-315 QB-group caps still apply (one QB floor per ticket; no QB floor with a same-offence receiver floor). | No boost or veto from SLOW_VS_HEAT or mis (§3.2). It does not relax the standing `*PROT` YES 96c+ evidence (CLA-296/297 memory notes: under 96c, −6 pp). |
| **Right-tail breakouts** | None. The slow-hold "stays under" effect is carry share, not pressure, and is absent in 2026 (CLA-130). | No breakout boost from a soft pass rush. |
| **Extreme tail-total / spread boosters** | G2 re-quote: total ≥ 1.5, spread ≥ 1.0 since pricing. Early moves pass through, so a booster priced before T-40h must be re-priced. | No pressure term (CLA-130 W3 null). No move veto (late moves do not pass through). |
| **Dabble 16-leg slips** | NFL is dormant (`research/dabble_tracking/build_dabble16_v2.py:65`, `DABBLE_SPORTS = ('nba', 'nhl')`). If Blaine re-enables NFL, sack-under legs use the CLA-315 order (95%+ only; CLEAN > NEUTRAL > RISK; two per defence, four per slip). G1 re-keys `qsk_z` to the actual starter, and the delta is 0 under NO_QB_HISTORY. The slip is refilled from the ranked list so it stays exactly 16 legs. | Never ship a 15- or 17-leg slip. Never use the post-game ESPN injury block (§3.5). |
| **Combo multiplier efficiency** | Re-quote first. If a re-quoted leg drops below the ticket floor, switch to a different player or game rather than a tighter rung on the same player. | No tag-based removal (CLA-409: lift 1.03 on misses; no ticket flipped). |
| **Pre-bet audit and post-mortem** | Sidecar rows (§5) passed as INFO context via `ticket.get(f"{kind}_context")` (`prebet_audit.py:1281`) with kind `nfl04_live`. Post-mortem joins on ticker and logs the mid at `prob_ts`, the mid at placement, the move and the realised sacks and H1 state. | Never BLOCK on these rows during shadow. |

### 4.5 Pseudocode (the prototype implements it)

```
for leg in candidate_legs where sport == NFL:
    ctx = build_context(leg, now):
        line_at_prob = sharp snapshot nearest to and not after leg.prob_ts
        line_now     = latest sharp snapshot (book_last_update and fetch time)
        listed_qb    = ESPN depth chart or injury snapshot taken before now   # never a post-game summary
        tag_qb       = CLA-220 shadow row starter_qb_id for (event, offence)
        max_jump     = max |consensus spread[i] - spread[i-1]| for snapshots in (prob_ts, now]
    row = evaluate(leg, ctx)            # G0..G3, emits cla594.nfl04.live.v1
    write row to the shadow sidecar     # decision_used = false
    # advisory (shadow): REQUOTE_AND_RETAG -> fetch a fresh mid, rerun the tag stage for the listed QB;
    #                    if the fresh mid is below the floor -> switch player (never tighten the rung)
```

## 5. Shadow output schema `cla594.nfl04.live.v1`

The prototype emits these fields. A production sidecar should add the identity fields marked "+".

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla594.nfl04.live.v1` |
| + `generated_at_utc` | str | Row time |
| + `espn_event_id`, `context_key` | str | `nfl:<espn id>`, the same key `prebet_audit` uses |
| `ticker`, `side`, `fam`, `prot` | str/bool | Leg identity; `fam` ∈ qb, rec, rush, sack_under, total_tail, team_total_tail, alt_spread |
| + `prob_ts`, `p_leg_at_prob`, `p_leg_now` | str/float | Mid when priced and mid at the check |
| `g0_freshness`, `g0_reasons` | str, list | FRESH or UNVERIFIED, with ages |
| `g1_qb_rekey` | str | OK, REKEY_REQUIRED, NO_QB_HISTORY, UNKNOWN_STARTER, CHECK_QB_NEWS |
| + `tag_qb_id`, `listed_qb_id` | str | Both starters, for the audit trail |
| `g2_refresh`, `g2_move_pts` | str, float | NO_MOVE or REQUOTE_REQUIRED, with the signed move |
| `g3_live` | str | PREGAME or UNMODELED_LOG_ONLY |
| `tag_out` | str/null | CLA-220 tag after re-keying (null if stale) |
| `action` | str | NONE, REFRESH_FEEDS, REQUOTE_AND_RETAG, DROP_TAG, LOG_ONLY (advisory) |
| `decision_used` | bool | Always false in shadow |
| + post-mortem fields | mixed | `result`, `realized_sacks`, `h1_dropbacks`, `h1_sacks`, `ht_margin`, `requoted` (bool), `mid_at_placement` |

## 6. Thresholds (frozen for shadow) and promotion criteria

**Frozen constants** (`nfl04_live_gate.py`):
- `SHARP_MAX_AGE_MIN=10`, `CONSENSUS_MAX_AGE_MIN=30`, `INJURY_MAX_AGE_MIN=90`, `TAPE_MAX_AGE_S=120`
- `ITT_REFRESH_PTS=1.0`, `TOTAL_REFRESH_PTS=1.5`, `SPREAD_REFRESH_PTS=1.0`
- `QB_NEWS_JUMP_PTS=2.5`, `MIN_QB_GAMES=3`

**Promotion criteria.**
- **G2 re-quote, as a procedural rule:** promote only if forward shadow legs flagged REQUOTE_REQUIRED show a stale-mid residual of at least 2 points in the predicted direction, while the placement-time mid stays calibrated. The test needs a game-clustered t ≥ 3.0, at least 30 NFL games and at least 150 first-observation legs. The NFL regular season ends in early January [U], so this will probably carry over to the 2027 season.
- **G1 re-key:** this is a correctness fix, because a tag computed for a different QB is a bug. It can ship with the CLA-220 pipeline whenever that is promoted, after Blaine signs off. It needs no t-test, but it does need a unit test on a real QB-change week.
- **Sack-under delta:** the CLA-220 criterion is unchanged: forward t ≥ 3.0 on at least 300 graded legs, plus Blaine's sign-off and NFL re-enabled in Dabble. Games on or after Dec 27 stay the untouched holdout.
- **Player-leg pressure boost or veto:** retired. Do not re-test without new data, meaning true time-to-throw or pressure per game (NGS/PFF) that has been checked for snapshot leaks (CLA-118).

**Multiple-testing ledger entry.** This brief ran 54 comparisons: 20 in T1, 8 in T2a, 5 add-ons and 6 cells in T2b, 7 in T3, 8 coefficients in T4. One reached |z| ≥ 2.5 (T2a dpr, wrong sign). Under Bonferroni none survive.

## 7. Verified vs not verified

**Verified [M]/[V]:**
- Every number in §2–§3, from scripts that ran in this session; outputs are `results_s2.json` to `results_s6.json`.
- The prototype's 12 unit tests pass.
- These code lines, as of commit 093b45bf6 for `prebet_audit.py`: `prebet_audit.py:67,70,380-433,736-762,1281`, `tail_total_boosters.py:54-57`, `build_dabble16_v2.py:65`.

**Not verified:**
- NFL report and inactive timing (Wed–Fri practice reports, Friday game statuses, inactives about 90 min before kick) [U].
- Odds API credit costs for event props [U].
- The `QB_NEWS_JUMP_PTS` and `SHARP_MAX_AGE_MIN` thresholds [H].
- Whether Kalshi NFL prop mids move with the sportsbook itt: no NFL Kalshi first and last quote panel exists (CLA-090's panel has no NFL).
- The archive cadence cannot resolve T-2h → kick. A forward poller at the §4.3 cadence is needed to measure the inactives window.

**Caveats:**
- The synthetic tail legs use a Normal with a fixed SD. The +2.5-point close residual on moved games (§3.1) means that model is imperfect for moved games, so read the pass-through as relative, not absolute.
- The QB-change flag (starter different from the previous game's main passer) includes returns from injury and planned switches. It is not a clean measure of news timing.

## 8. Files

`research/claude_architect/reports/CLA-594_scripts/`:
- `README.md`
- Stage scripts: `s0_copy_snapshots.py`, `s1_build_nfl_lines.py` (constants; its slow main timed out and wrote nothing), `s1_build_nfl_lines_fast.py`, `s2_analysis.py`, `s3_timing.py`, `s4_live_halves.py`, `s5_injury_stamp_audit.py`, `s6_replay_rates.py`
- Data: `nfl_snap_all.parquet`, `nfl_lines_v2.jsonl` (reusable: 802 NFL games with full pregame line paths, early, build and close, 2024–2026), `team_game_moves.jsonl`, `halves.jsonl`
- Results: `results_s2.json` to `results_s6.json`
- Prototype: `nfl04_live_gate.py`, `test_nfl04_live_gate.py`
