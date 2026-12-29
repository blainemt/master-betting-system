# CLA-432 — Failure-mode and post-mortem review: pregame projected PP1 unit changes (NHL-05)

Claude Architect, Worker 4. Written December 27, 2026, 10:05–10:30 PM PT. Research only: no bet, RFQ, stake change, production edit, daemon action, commit or push. No SQLite database, parquet file, protected app or network source was opened. No result for a game on or after December 27 was opened; every graded row is from December 3 to December 26.

Personas: **Devon** proposes the vetoes in section 5. **Maya** red-teams each one in section 6. **Sora's** notes are in section 9.

This is the fourth brief on catalog row NHL-05:
- CLA-153: walk-forward labels.
- CLA-243: prototype, which decoded the DailyFaceoff pages.
- CLA-338: leg rules.
- CLA-432 (this brief): the first audit of **placed tickets**, not tracked legs.

Programs, extracts and the shadow output are in `research/claude_architect/reports/CLA-432_scripts/`. Its `README.md` holds every jq body as run, plus golden values. Python was refused in this runner, so all numbers come from inline jq.

---

## 0. Answer first

| Question | Answer |
|---|---|
| Did projected PP1 changes cause placed-ticket failures? | **No.** 1,597 placed NHL player ticket-legs hit **86.4%** against an average ask of **86.5%** (game-clustered SE 2.5, 57 games). Every projected class sits within 2.6 points of its ask on unique legs: `STAY` +1.7 ± 3.2, `PROMOTED` +2.6 ± 6.6, `DEMOTED` +1.3 ± 7.9, `OFF` 0.0 ± 2.5. |
| What did fail? | **Player NO ceilings on NHL power-play incumbents, reused across waves.** 655 of 656 unique placed NHL player legs were NO ceilings, which the standing order now bans. Half of the missed points ceilings came from a power-play point (22 of 44, against 14% of the hits). 58 multi-copy legs make up **77%** of the 284 missed NHL ticket-legs: McDavid NO 3+ points was on 13 of 29 NHL tickets on Dec 3, and O'Reilly NO 2+ points on 12. |
| Would a PP1-class veto have rescued tickets? | **Not beyond chance.** The best topic rule (T1, drop PTS/AST NO legs on projected PP1 members) rescues 3 of 145 losing tickets. Random drops of the same number of legs rescue 1.75 on average, with a maximum of 2 over 40 draws. T1 also removed *fewer* misses than random (92 against 95.8) and passed up 443 winning legs. |
| Two-sided check: what did we pass up? | Unplaced tracked NO legs hit their ask in every class: 1,892 legs, −0.3 ± 1.2. The one placed cell that looked strong, "promoted last game" (`UPL`, +11.2 ± 3.2 on 46 placed legs), is +2.3 ± 2.7 on 157 unplaced legs. On 49 October–November placed legs it is +4.4 ± 4.7, below the `NONE` class's +5.2. It is a selection artifact. |
| Changed players at 85c+? | −5.2 ± 3.7 pooled (90 legs), but the sign flips: −10.5 ± 4.7 on Dec 3–10 and +6.3 ± 3.4 on Dec 11–26. **Dead.** |
| Walk-forward | On 263 placed test legs over 5 dates and 29 games, class offsets lose to the ask. Brier: ask 0.12722, one global offset 0.12736, class offsets 0.12775. |
| Same-unit stacks | 198 same-unit NO pairs on 58 tickets: both missed 5 times against 5.5 expected under independence. Stacking did not hurt here. |
| Tail totals and spreads | 54 game-line legs had a pregame page. Games with any projected change hit 8 of 10; games with none hit 37 of 44. Null, as in CLA-338. |
| Dabble | 50 slips with NHL legs over 32 dates. Skipping changed players rescues **0** slips. PP1 incumbents' "more 0.5 points" floors hit only 24 of 38 (63%); the line, not the class, is the failure (CLA-338's PP-D-1 rung rule). |
| Promote anything? | **No.** All rules stay `LOG_ONLY`. The shadow stage `cla432.nhl05.pm.v1` (section 7) records the four ticket-level failure flags this audit did find. |

**Fixes that would have raised ticket hit rates.** None of these is a PP1 fix, and all are already in force or proposed elsewhere:
1. The standing ban on player NO ceilings removes 225 of the 232 NHL player-prop misses on these tickets. The other 7 were plain-series YES legs, which the `*PROT` rule now blocks.
2. A per-leg wave share cap (CLA-410's R3: no leg on more than 40% of a wave) would have spread the McDavid and O'Reilly exposure.
3. NHL player YES legs cannot be placed at all, because Kalshi lists no NHL `*PROT` player series. The 30 plain `KXNHLPTS` YES legs on four Dec 22 tickets would be blocked today.

---

## 1. Data and joins

| Source | Rows used | Role |
|---|---:|---|
| `CLA-269_scripts/audit_legs_replay.jsonl` | 10,953 legs of 277 placed Kalshi tickets (Dec 3–26); 2,018 NHL | ticket truth: every leg, its result `y`, ask `a`, stake |
| `CLA-338_scripts/panel338.jsonl` | 2,656 NHL legs (710 placed, 1,647 tracked, 299 Dec 26 tracked) | projected class `chg`, whether the player is projected on PP1 (`proj`), on the realised unit (`inow`) |
| `CLA-153_scripts/pj.jsonl` | 11,412 skater-games | realised last-game unit class `c153` |
| `CLA-338_scripts/pt338.jsonl` | 634 team-games | projected promotions and demotions per team-game |
| `CLA-340_scripts/elig340.jsonl` | 14,215 skater-games | realised power-play points |
| `CLA-242_scripts/slip_in_dabble.jsonl` | 1,089 Dabble slip legs | Dabble slip audit |

**Join coverage.** 1,689 of 1,734 NHL player ticket-legs (PTS 832, AST 261, GOAL 641) join to the panel. 1,028 of them carry a projected class. The pregame DailyFaceoff page exists only for some dates, so Dec 15, 18, 21 and 22 have no class (`NOPAGE`), and Dec 26 has class on 21 legs. The panel's grade `w` agrees with the audit's `y` on all joined rows. 180 NHL ticket-legs have no ask (mostly Dec 15, Dec 22 and game lines); price cells drop them.

**Class definitions.** These follow CLA-243 and CLA-338 and are pregame:
- `chg`, from the last DailyFaceoff page captured before puck drop (within 30 hours) against the unit in the team's last game:
  - `STAY`: on last game's PP1 and on the projected PP1.
  - `PROMOTED`: on the projected PP1, not last game's.
  - `DEMOTED`: on last game's PP1, not the projected one.
  - `OFF`: on neither.
- `c153` uses ESPN power-play ice time only, with no page:
  - `STAY`: on PP1 last game and in the five-game base unit.
  - `UPL`: promoted last game.
  - `DNL`: demoted last game.
  - `INCV`: incumbent while a unit-mate is out.
  - `UPV`: vacancy promotee.
  - `RET`: returning.
  - `NONE`: otherwise.

**Shape of the placed NHL book.**
- 147 tickets carried NHL legs; $306.98 was staked on them.
- Only 2 tickets were clean and 6 had one miss. The median ticket had 34 legs and 6 misses.
- Those tickets missed 890 legs: 284 NHL, of which 232 were NHL player props.
- By class, NHL legs were 1,704 `PROP_CEILING_NO`, 102 `TAIL_TOTAL_NO`, 95 `ALT_SPREAD_NO`, 52 `TOTAL_FLOOR_YES`, 30 `MONEYLINE_YES`, 30 `STD_PROP_YES` and 5 `MONEYLINE_NO`.
- **There is no NHL `*PROT` series.** Every placed NHL player leg but one was a NO ceiling.

---

## 2. Failure ledger (what actually missed)

### 2.1 Misses by mechanism

| Miss family (NHL legs on the 147 tickets) | Missed ticket-legs | Missed unique legs | Note |
|---|---:|---:|---|
| Player NO ceilings: points, assists, goals | 225 | 94 | 50% of missed points ceilings had a power-play point |
| Player YES points on plain `KXNHLPTS` (Dec 22) | 7 | 5 | off-`*PROT` YES legs; blocked under today's standing order |
| Alt spread NO | 23 | 11 | VGK +3 NO on Dec 21 sat on 7 tickets |
| Tail totals NO and total floors YES | 13 | 8 | |
| Moneyline YES | 16 | 6 | mostly unpriced |
| **Total NHL** | **284** | **124** | 58 multi-copy legs = 218 ticket-legs (77%) |

### 2.2 Power-play attribution of ceiling misses

Placed PTS/AST NO legs joined to realised power-play points (312 of 319 unique legs):

| Market, result | Legs | With 1+ power-play point | Share |
|---|---:|---:|---:|
| PTS NO, missed | 44 | 22 | **50%** |
| PTS NO, hit | 243 | 35 | 14% |
| AST NO, missed | 5 | 3 | 60% |
| AST NO, hit | 20 | 7 | 35% |

The missed points ceilings split by projected class like this:

| Class | Missed | With a power-play point |
|---|---:|---:|
| `STAY` | 31 | 22 (71%) |
| `OFF` | 13 | 2 |
| `PROMOTED` | 3 | 1 |
| `DEMOTED` | 2 | 0 |

**Reading:** ceiling misses on PP1 incumbents are power-play breakouts. That is the mechanism the topic names. The market already prices it, though (section 3). Incumbents are quoted lower (`STAY` mean ask 82.5 against 86.4 for `OFF`), and they hit at those lower asks.

### 2.3 Leg reuse

The biggest repeated missed legs:

| Leg | Copies | Class |
|---|---:|---|
| `KXNHLPTS-26DEC03WSHEDM-EDMCMCDAVID97-3` NO | 13 of 29 Dec 3 NHL tickets | `STAY` |
| `KXNHLPTS-26DEC03CHINSH-NSHROREILLY90-2` NO | 12 | `STAY` |
| `KXNHLGOAL-26DEC11NYRDET-DETJFAULK72-1` NO | 7 of 18 | `OFF` |
| `KXNHLSPREAD-26DEC21CARVGK-VGK3` NO | 7 of 17 | game line |
| Raymond and Seider AST 2+ NO (Dec 11) | 6 each | `STAY` |
| Gavrikov goal NO (Dec 11) | 6 | `OFF` |
| Bourque PTS 2+ NO (Dec 3) | 6 | `OFF` |

This matches CLA-410 (NFL) and CLA-424 (NBA): leg reuse is the dominant ticket-level cost in every sport audited so far.

### 2.4 Tickets whose misses were all NHL player ceilings

Nine tickets missed only on NHL PTS/AST NO legs:

| Ticket | Date | Stake | Legs | Missed legs (class) |
|---|---|---:|---:|---|
| `S20262EIAILLMLZTA2VFO`, `S20265F5J3TFTA6YHW4XX`, `S2026NFNQZQKRGALVYYHU`, `S2026P37NT4QSP5GBIKLQ`, `S2026U4TGFS4ZVZ6JCY5I` | Dec 3 | $1.06 each | 33–39 | the same two legs: Bourque 2+ (`OFF`) and V. Dunn 2+ (`PROMOTED`) |
| `S20266ZWBNZFC27GXCKZY` | Dec 3 | $1.05 | 23 | A. Fox 2+ and L. Hutson 2+ (both `STAY`) |
| `S20267EJDBIRETADOPK3R` | Dec 16 | $2.50 | 19 | N. Roy 2+ (`PROMOTED`) |
| `S2026GRMHYACY4WZUZCBW` | Dec 11 | $1.05 | 18 | L. Raymond AST 2+ (`STAY`) |
| `S2026YEZQQOLSVEFZY7PI` | Dec 15 | $1.00 | 34 | M. Schaefer AST 2+ (no page, no ask) |

Together they staked $10.90. Five of the nine are one leg pair copied across a wave. No single PP1 class covers both misses on those five, so no class veto rescues them.

---

## 3. Placed leg cells (did the class predict misses?)

### 3.1 By projected class

All placed NHL player legs with an ask. Errors are clustered by game.

| Class | Ticket-legs | Hit / ask | Diff ± SE | Unique legs | Hit / ask | Diff ± SE | Games |
|---|---:|---|---|---:|---|---|---:|
| `STAY` | 540 | 83.1 / 83.1 | 0.0 ± 5.4 | 215 | 84.2 / 82.5 | +1.7 ± 3.2 | 43 |
| `PROMOTED` | 67 | 86.6 / 84.4 | +2.2 ± 10.3 | 23 | 87.0 / 84.4 | +2.6 ± 6.6 | 11 |
| `DEMOTED` | 38 | 86.8 / 86.8 | +0.1 ± 7.7 | 22 | 86.4 / 85.0 | +1.3 ± 7.9 | 15 |
| `OFF` | 398 | 86.9 / 87.9 | −1.0 ± 3.5 | 147 | 86.4 / 86.4 | 0.0 ± 2.5 | 44 |
| no page | 554 | 89.2 / 89.1 | 0.0 ± 2.0 | 249 | 87.6 / 89.1 | −1.5 ± 2.4 | 18 |
| **All** | **1,597** | **86.4 / 86.5** | **−0.1 ± 2.5** | **656** | **86.1 / 86.0** | **+0.1 ± 1.8** | 57 |

Excess misses over the ask by class, on ticket-legs: `STAY` −0.1, `PROMOTED` −1.5, `DEMOTED` 0.0, `OFF` +4.0, no page −0.3. **Across 1,597 placed ticket-legs, the PP1 classes account for fewer than five misses above the ask.**

### 3.2 By realised last-game class (`c153`, no page needed)

| Class | Unique legs | Hit / ask | Diff ± SE |
|---|---:|---|---|
| `STAY` | 181 | 80.7 / 82.4 | −1.8 ± 3.9 |
| `UPL` (promoted last game) | 46 | 95.7 / 84.4 | **+11.2 ± 3.2** |
| `DNL` (demoted last game) | 40 | 87.5 / 85.1 | +2.5 ± 4.6 |
| `NONE` | 127 | 85.8 / 86.5 | −0.7 ± 2.7 |
| `INCV` | 10 | 100 / 81.4 | small |

**Maya:** the `UPL` cell is the only |z| > 3 cell in this brief. It is one of about 90 looks (section 8), and on the passed side (3.4) it is +2.3 ± 2.7 on 157 unplaced legs. CLA-153 reported +2.0 ± 2.5 on tracked legs. Read it as the placer's selection on these players, not a class effect.

### 3.3 By stat and rung

Unique placed legs, all classes:

| Stat, NO rung | Legs | Hit / ask | Diff ± SE |
|---|---:|---|---|
| PTS 1+ | 33 | 57.6 / 71.0 | **−13.4 ± 7.5** |
| PTS 2+ | 317 | 85.2 / 84.2 | +1.0 ± 2.8 |
| PTS 3+ | 48 | 93.8 / 88.9 | +4.8 ± 3.0 |
| AST 1+ | 6 | 50.0 / 85.3 | small |
| AST 2+ | 62 | 88.7 / 91.8 | −3.1 ± 4.2 |
| GOAL 1+ | 172 | 90.7 / 88.7 | +2.0 ± 2.3 |
| GOAL 2+ | 17 | 100 / 93.3 | |

Rung-1 ceilings were the worst cell. They are banned under the standing order, and CLA-340 found the same pattern (rung-1 NO at 85c+ hit 55%).

PP1 incumbents (`STAY`) on AST NO went 73.7 against 91.0 (19 legs, 5 games, −17.3 ± 10.8). That is too few legs to act on.

### 3.4 The passed side: unplaced tracked NO legs

Tracked, never placed:

| Class | Legs | Hit / ask | Diff ± SE | At 85c+: legs, hit / ask |
|---|---:|---|---|---|
| `STAY` | 939 | 82.3 / 82.1 | +0.2 ± 1.8 | 396, 88.4 / 89.6 |
| `PROMOTED` | 81 | 84.0 / 82.4 | +1.6 ± 4.1 | 39, 89.7 / 88.7 |
| `DEMOTED` | 73 | 83.6 / 85.7 | −2.2 ± 4.4 | 46, **80.4 / 90.4** (−10.0 ± 6.0) |
| `OFF` | 799 | 83.2 / 84.1 | −0.9 ± 1.5 | 500, 90.4 / 91.2 |
| **All** | **1,892** | **82.8 / 83.1** | **−0.3 ± 1.2** | |

`c153` on unplaced legs: `UPL` +2.3 ± 2.7 (157), `DNL` +2.6 ± 3.1 (125), `STAY` −0.8 ± 2.0 (799), `NONE` −0.9 ± 1.6 (737).

**Passed winners.** No class was systematically underpriced on the passed side. Avoiding any class would not have cost winners, and favouring one would not have found any.

### 3.5 Changed players at 85c+ (Devon's best candidate)

Unique legs across placed and tracked sources, NO side, ask ≥ 0.85:

| Cell | Legs | Games | Hit / ask | Diff ± SE |
|---|---:|---:|---|---|
| `PROMOTED` or `DEMOTED`, all | 90 | 38 | 84.4 / 89.7 | −5.2 ± 3.7 |
| Same, Dec 3–10 | 62 | 25 | 79.0 / 89.5 | −10.5 ± 4.7 |
| Same, Dec 11–26 | 28 | 13 | 96.4 / 90.1 | **+6.3 ± 3.4** |
| `STAY`, all | 440 | 89 | 88.0 / 89.6 | −1.6 ± 2.1 |
| `OFF`, all | 561 | 89 | 90.6 / 91.1 | −0.5 ± 1.3 |

The sign flips between halves. On Dec 17 and Dec 26, changed players went 10 of 10 and 13 of 13. This matches CLA-243 (DEMOTED did not repeat on Dec 26). **Dead.**

### 3.6 Calibration of placed NHL player legs (unique)

| Ask band | Legs | Hit | Mean ask | Brier |
|---|---:|---:|---:|---:|
| under 80 | 112 | 68.8 | 72.6 | 0.2123 |
| 80–85 | 94 | 87.2 | 82.3 | 0.1127 |
| 85–90 | 201 | 86.6 | 87.3 | 0.1162 |
| 90–95 | 217 | 93.5 | 92.0 | 0.0609 |
| 95+ | 32 | 90.6 | 95.5 | 0.0877 |

At 90c+ by class:

| Class | Legs | Hit / ask |
|---|---:|---|
| `STAY` | 35 | 94.3 / 92.2 |
| `OFF` | 59 | 93.2 / 91.9 |
| no page | 147 | 93.2 / 92.8 |
| `PROMOTED` | 4 | 75 / 93 |
| `DEMOTED` | 4 | 100 / 92 |

**There is no profitable 90%+ PP1-class cell to find, and no class to fear.** The ask is calibrated within about 1.5 points in every band with 90 or more legs. The 95c+ band is 3 misses short on 32 legs.

### 3.7 Unit surprise (projected against realised)

Players projected off PP1 who then played on it: 2 legs, both hit. Projected on and realised on: 200 legs, 84.0 against 82.8, 32 misses. The pages were right often enough (CLA-243: 85.4% of realised slots) that surprises do not show up in placed misses.

### 3.8 Out-of-sample check: October–November placed legs (`c153` only)

CLA-429's extract (`CLA-429_scripts/legs429.jsonl`) holds placed NHL tickets back to Oct 13. There are no DailyFaceoff pages before December, but `c153` needs only ESPN ice time (from Oct 28). Placed player legs dated before Dec 1 were joined to `pj.jsonl` by game date, team and a name match: the ticker's initial and surname against `k`, unique matches only. 857 of 861 legs matched; 824 are NO, graded, with an ask.

| `c153` | Ticket-legs | Hit / ask | Diff ± SE | Unique legs | Hit / ask | Diff ± SE |
|---|---:|---|---|---:|---|---|
| `STAY` | 379 | 84.2 / 84.0 | +0.2 ± 3.1 | 191 | 84.8 / 84.4 | +0.4 ± 2.9 |
| `UPL` | 104 | 88.5 / 85.4 | +3.1 ± 5.8 | 49 | 89.8 / 85.4 | +4.4 ± 4.7 |
| `NONE` | 216 | 90.3 / 89.0 | +1.3 ± 5.1 | 106 | 94.3 / 89.2 | +5.2 ± 2.5 |
| `DNL` | 24 | 95.8 / 86.7 | +9.2 ± 3.9 | 15 | 93.3 / 85.9 | +7.4 ± 5.9 |
| `INCV` | 70 | 82.9 / 83.6 | −0.8 ± 6.4 | 34 | 88.2 / 84.0 | +4.2 ± 5.8 |
| All NO | 824 | 87.0 / 85.7 | +1.3 ± 2.1 | | | |

October–November NO legs ran slightly over their asks across the board. `UPL` (+4.4) sits *below* `NONE` (+5.2), so the December `UPL` contrast (+11.2 against −0.7) **does not replicate out of sample**.

At ticket level, those 106 pre-December NHL-bearing tickets (23 dates, median 26 legs, 5 misses) had 2 clean and 6 with one miss. A `c153 = STAY` PTS/AST NO veto rescues 2. The standing NO-ceiling ban (R0) rescues 17, but again only by dropping almost every NHL player leg.

---

## 4. Walk-forward (chronological, information before puck drop)

**Setup.** For each placed slate date `d`:
- Training set: every panel row (tracked, Dec 26 tracked, placed) with a class and a slate date before `d`.
- Offset per class: `b = Σ(y − ask) / (Σ ask(1 − ask) + 20)` on the log-odds scale. This is a one-step Newton estimate shrunk by 20 pseudo-observations.
- Test set: the placed unique NO legs dated `d`.
- Dates with fewer than 100 training rows are skipped.

| Arm | Test legs | Dates | Games | Brier |
|---|---:|---:|---:|---:|
| Ask | 263 | 5 (Dec 4, 8, 11, 16, 17) | 29 | **0.12722** |
| Ask + one global offset | 263 | | | 0.12736 |
| Ask + class offset | 263 | | | 0.12775 |

Test hit rate was 84.0%. By class:

| Class | Legs | Hit | Ask | Class-adjusted |
|---|---:|---:|---:|---:|
| `STAY` | 136 | 82.4 | 82.9 | 83.0 |
| `OFF` | 104 | 86.5 | 87.0 | 85.2 |
| `PROMOTED` | 11 | 81.8 | 83.5 | 83.8 |
| `DEMOTED` | 12 | 83.3 | 86.4 | 85.5 |

This replicates CLA-338 (974 tracked test legs: class 0.1382 against mid 0.1372) on placed legs. **The class makes the forecast worse.**

---

## 5. Two-sided ticket counterfactuals (Devon)

Each rule drops matching legs from the 147 NHL-bearing tickets as placed:
- A ticket is **rescued** if it had a miss and every kept leg hit.
- **Passed winners** are dropped legs that hit.
- Payouts are stake ÷ ask product of the kept legs. Unpriced legs count as 1, so these are indicative only.
- As placed, the 2 clean tickets pay $8.82 at their ask products.

| Rule | Legs dropped | Misses dropped | Winners dropped | Tickets touched | Rescued | Payout of rescued tickets |
|---|---:|---:|---:|---:|---:|---|
| R0: all NHL player NO ceilings (**the current standing order**) | 1,704 | 225 | 1,479 | 124 | 9 | $42.50 on $10.90 staked |
| T1: PTS/AST NO on projected PP1 members (`proj`) | 535 | 92 | 443 | 87 | 3 | $36.78 |
| T2: PTS/AST NO on `STAY` | 468 | 83 | 385 | 85 | 2 | $29.35 |
| T3: any NO prop on `PROMOTED` or `DEMOTED` | 106 | 14 | 92 | 46 | 1 | $19.34 |
| T4: PTS/AST NO on realised-unit incumbents (`c153 = STAY`) | 410 | 82 | 328 | 81 | 2 | $51.40 |
| T6: PTS/AST NO on `OFF` | 122 | 26 | 96 | 59 | 0 | — |
| C1: PTS/AST NO at rung 1 (control) | 88 | 34 | 54 | 26 | 0 | — |

**Placebo.** Forty hash-seeded random drops of the same number of NHL PTS/AST NO legs:

| Legs dropped | Mean rescued | Max rescued | Seeds with 3+ rescued | Mean misses dropped |
|---:|---:|---:|---:|---:|
| 535 (as T1) | 1.75 | 2 | 0 of 40 | 95.8 |
| 468 (as T2) | 1.75 | 2 | 0 of 40 | 86.6 |
| 410 (as T4) | 1.75 | 2 | 0 of 40 | 70.2 |

### Reading the table

- **T1 and T2 remove fewer misses than random** (92 against 95.8, 83 against 86.6), so they have no selection value. T1's three rescues come from three different tickets with a single cause each. Fox and Hutson were both `STAY`. N. Roy was `PROMOTED` and on the projected unit. Raymond was `STAY`. That is 1.25 tickets above the placebo mean, on one of seven rules.
- **T4 removes 11.8 more misses than random** (82 against 70.2). This is the `c153 STAY` cell at −1.8 ± 3.9 on unique legs, which is z −0.5. It passes up 328 winners to remove those misses.
- **R0 (already in force) does the most**, but only because it removes nearly every NHL player leg. The ticket it implies is a different ticket. Its value depends on what replaces those legs, and the standing order already covers that.

---

## 6. Red team (Maya)

| Claim | Attack | Verdict |
|---|---|---|
| "PP1 incumbents' ceilings fail" (71% of their misses have a PP point) | They are quoted 4 points lower and hit at the quote (`STAY` 84.2 against 82.5) | Mechanism real, already priced |
| "Promoted last game NO legs are free money" (+11.2 ± 3.2) | It does not replicate on unplaced legs (+2.3 ± 2.7), in CLA-153 (+2.0 ± 2.5), or on October–November placed legs (+4.4 ± 4.7 against +5.2 for `NONE`). It is one of about 100 looks. | Selection artifact |
| "Changed players at 85c+ fail" (−5.2) | Sign flips by half (−10.5 then +6.3) | Dead |
| "Veto PP1 members to rescue tickets" | Removes fewer misses than random, and 3 rescues against a placebo maximum of 2 is one ticket on one of seven rules | Reject |
| "Same-unit NO stacks co-miss" | 5 both-missed pairs against 5.5 expected (198 pairs) | No |
| "Unit changes move game totals" | 8 of 10 against 37 of 44; CLA-338 found nothing in 133 games | No |
| Leakage | Class comes from the page captured before puck drop (`finished_at` guard from CLA-243). `c153` uses only earlier games. The walk-forward trains on earlier dates only. No Dec 27+ outcome was read. | Clean |
| Payout figures | Ask products ignore fees and the combo tick grid (CLA-394), and unpriced legs count as 1 | Indicative only; no decision rests on them |

---

## 7. Implementable output: shadow post-mortem stage `cla432.nhl05.pm.v1`

The stage runs once a slate settles, on `tk432`-shaped ticket rows: `{ticket, d, tag, stake, n, miss, nhl, legs: [{tk, sd, sport, cls, y, a, ser, g, th, k, t, chg, c153, proj, il, inow}]}`. A pregame lint uses the same fields minus `y`. The jq body is in the README (section 6). It ran on all 147 tickets, and the output is `pm432_tickets.jsonl`.

### 7.1 Feature definitions

| Field | Definition |
|---|---|
| `nhl_player_no_ceiling_legs` / `_miss` | legs on `KXNHLPTS`, `KXNHLAST`, `KXNHLGOAL` with side `no` |
| `nhl_player_yes_legs`, `yes_not_prot_series` | YES legs on those series; the second counts legs whose **series prefix** (text before the first hyphen) lacks `PROT`. Testing the prefix avoids the Protas ticker trap. |
| `pp1_class_known_legs` | NO player legs with a pregame projected class |
| `pp1_touched_legs` / `_miss` | class `STAY`, `PROMOTED` or `DEMOTED` |
| `changed_legs` / `_miss` | class `PROMOTED` or `DEMOTED` |
| `max_players_one_proj_unit` | most distinct players on this ticket from one team's projected PP1 (PTS/AST NO legs) |
| `max_leg_copies_in_wave`, `wave_tickets`, `max_leg_share_of_wave` | highest number of same-slate tickets that hold any one of this ticket's legs; same-slate ticket count; their ratio |
| `misses_all_nhl_player_no` | every miss on this ticket was an NHL player NO ceiling |
| `rules` | codes below |
| `action`, `applied`, `stake_usd_change` | always `LOG_ONLY`, `false`, `0` |

### 7.2 Rule codes and counts on Dec 3–26

| Code | Condition | Tickets |
|---|---|---:|
| `BLOCK_STANDING_NO_PLAYER_CEILING` | any NHL player NO ceiling (standing order) | 124 |
| `BLOCK_YES_PROP_NOT_PROT_SERIES` | any NHL player YES leg off a `*PROT` series (standing order) | 4 (Dec 22, 30 legs) |
| `WARN_LEG_REUSE_OVER_40PCT_WAVE` | a leg sits on more than 40% of a wave of 5+ tickets (CLA-410 R3) | 90 |
| `LOG_THREE_PLUS_ONE_UNIT` | 3+ players from one projected PP1 unit | 15 |

There is deliberately **no PP1-class veto code.** Sections 3 to 5 show none is warranted.

### 7.3 Pseudocode (port target)

```python
def pm_row(ticket, wave_copy_counts, wave_size):
    P = [l for l in ticket.legs if l.ser in ("KXNHLPTS", "KXNHLAST", "KXNHLGOAL") and l.side == "no"]
    Y = [l for l in ticket.legs if l.ser.startswith(("KXNHLPTS", "KXNHLAST", "KXNHLGOAL")) and l.side == "yes"]
    unit = Counter((l.g, l.t) for l in {(x.k, x.g, x.t): x for x in P
                    if x.ser in ("KXNHLPTS", "KXNHLAST") and x.proj is True}.values())
    reuse = max(wave_copy_counts[(ticket.d, l.tk, l.side)] for l in unique(ticket.legs))
    rules = []
    if P: rules.append("BLOCK_STANDING_NO_PLAYER_CEILING")
    if any("PROT" not in l.tk.split("-")[0] for l in Y): rules.append("BLOCK_YES_PROP_NOT_PROT_SERIES")
    if wave_size >= 5 and reuse / wave_size > 0.40: rules.append("WARN_LEG_REUSE_OVER_40PCT_WAVE")
    if unit and max(unit.values()) >= 3: rules.append("LOG_THREE_PLUS_ONE_UNIT")
    return {..., "rules": rules, "action": "LOG_ONLY", "applied": False, "stake_usd_change": 0}
```

**Known gaps:**
- `wave_tickets` here counts only the NHL-bearing tickets in the replay. Production should count every ticket in the wave.
- `max_leg_copies_in_wave` counts any leg, including NBA legs, among those tickets.

### 7.4 Promotion criteria

These apply to any future PP1-class rule, and none meets them today:
1. A pre-registered cell, with its version counted in the multiple-testing ledger.
2. Chronological walk-forward on at least 300 unique legs at 85c+ over at least 10 dates. It must beat the mid or ask on Brier in **both** halves.
3. Forward t-stat of 3.0 or more on post-registration dates. The Dec 27+ holdout stays sealed until the rule is frozen.
4. Ticket-level rescues above the 95th percentile of a matched random-drop placebo.
5. Blaine's explicit yes before it touches live parlays, Dabble slips or model code.

---

## 8. Multiple-testing ledger entry

About 100 cells were looked at:
- Class cells on ticket-legs and unique legs.
- `c153` cells, December and October–November.
- Stat × class and rung cells.
- 85c+ and 90c+ cells.
- Unplaced cells.
- Halves.
- Seven ticket rules.
- Two walk-forward arms.
- Dabble class and line cells.

Named candidate versions for the ledger: T1, T2, T3, T4, T6, the C1 control, the class-offset arm, the global-offset arm, and the Dabble skip-changed rule. That is **9 versions, 0 promoted.** The one |z| > 3 cell (`UPL`) failed both its unplaced replication and its October–November replication.

---

## 9. Dabble 16-leg slips and Sora's notes

### 9.1 Dabble audit

- 50 slips over 32 dates held NHL legs. 33 of them have 16 legs; older slips predate the 16-leg rule. They held 451 NHL legs.
- Only 2 slips were clean and 7 had at most one miss. On 16 slips, every miss was an NHL leg.

NHL leg hit rate by class:

| Class | Hit rate |
|---|---|
| `STAY` | 60.0% (75 of 125) |
| `OFF` | 75.0% (69 of 92) |
| `PROMOTED` | 11 of 15 |
| `DEMOTED` | 3 of 6 |
| no page | 71.6% |

- Skipping changed players (CLA-338 PP-D-2) rescues **0** slips. No slip had a changed player as its only miss.
- The `STAY` shortfall is in the lines, not the class:

| Line | Hit |
|---|---|
| "more 0.5 points" | 24 of 38 |
| "less 1.5 points" | 12 of 21 |
| "less 2.5 shots" | 13 of 28 |

  All of these sit below CLA-338's first 90% rung for PP1-touched players (NO 3+ points, 5+ shots). Keep CLA-338's PP-D-1 rung rule as the Dabble proposal. It is pending Blaine's decision.

### 9.2 Sora's notes (logged in `research/alpha_scanner/EXPLORATION_LOG.md` format)

- **Hypothesis (to Maya):** the NHL ticket-level problem is concentration, not selection. McDavid and O'Reilly ceilings on 13 and 12 of 29 tickets turned one game into a wave-wide loss. A per-leg wave share cap is testable now on all four sports' placed tickets. CLA-410 R3 already proposes 40%.
- **Dead end:** projected PP1 changes. Four briefs, placed and tracked, at the ask, at 85c+, at 90c+, in totals and on Dabble: null every time. Retire NHL-05 as a selector and keep it as a log field only.
- **Lead to watch:** power-play breakouts explain half of points-ceiling misses. If Kalshi ever lists an NHL `*PROT` points series, a right-tail YES on a PP1 incumbent becomes the natural booster. Nothing can be placed today.

---

### 9.3 Consistency with the sibling NHL post-mortems written tonight

- **CLA-429 (opponent blocks)**, 259 NHL tickets from CLA-295's graded audit: NHL legs sat on their ask (425 misses against 429.9 expected). 72.8% of player NO misses came when the player's team scored 4+ goals. Wave share was the real cost.
- **CLA-428 (shot conversion)**: no shot rule rescues a ticket. Points NO misses are team scoring bursts.
- **This brief**: finds the same pattern from the PP1 side. Half of the points-ceiling misses carry a power-play point, which is the burst arriving through the unit. The PP1 class does not forecast the burst any better than the ask does.

All three briefs point at concentration (leg reuse and wave share), not selection.

---

## 10. What Blaine needs to decide

Nothing new. This brief recommends **no change**. The relevant protections are already standing orders: no player NO ceilings, YES props only on `*PROT`, and Protected Picks always on. The wave-reuse cap and Dabble rung rule remain earlier proposals (CLA-410 R3, CLA-338 PP-D-1) awaiting his yes.

Standing rules restated: Protected Picks on every Kalshi ticket; every YES player prop on a `*PROT` series; Dabble slips exactly 16 legs; when a safer ceiling rung is at its exposure cap, switch players rather than drop to a tighter rung; no NCAAB on live Kalshi tickets; research hold in force.
