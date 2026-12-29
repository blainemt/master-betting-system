# CLA-219 — Implementation Prototype: Catchable Target Rate (catalog NFL-03)

**Author:** Claude Architect, Worker 3 · **Written:** 2026-12-27, 05:26–05:52 PT · **Status:** research and shadow prototype only. No production file was edited, no bet or RFQ was placed, no database was opened.

**Evidence labels:** [M] measured in this session from files on disk · [C] cited from an earlier report · [P] proposed · [U] not verified.

---

## Decision

**Ship the feed as shadow context. Promote nothing. Use it today for one thing only: when two receiving-yards NO ceilings are otherwise equal, prefer the player with no note.**

1. **The charted statistic is still unreadable.** FTN's `is_catchable_ball` sits outside the repository and reads there are blocked. The prototype defines the charted tier and its label contract, and it will switch to that tier when a file is supplied. Until then it runs on two stand-ins.
2. **Stand-in 1, new: a play-text twin.** Every pass in 81 ESPN summaries (weeks 7–16 of 2026) is classed completion, defended, clean incompletion, quarterback hit, interception or untargeted. Target attribution is sound: text targets equal box targets in 1,218 of 1,226 receiver-games [M]. The rate itself does not persist (team as-of rate against the next game: r = −0.02 over 83 team-games) and shows no leg signal in 12 contrasts [M]. It is written to the feed as description and post-mortem context, with no note attached.
3. **Stand-in 2: the box twin from CLA-129**, now a tested implementation. Its notes behave like this on 30,564 walk-forward legs, 2023–2026 [M]:

| Note | Leg | Flagged legs hit | Unflagged hit | Both rated | t | As a probability haircut |
|---|---|---:|---:|---:|---:|---|
| `CEIL_DEEP_PROFILE` | Receiving-yards NO, rated 0.90–0.95 | 91.0% of 1,468 | 93.5% of 2,944 | 92.8–92.9% | −3.1 | No Brier gain (t 0.4) |
| `CEIL_COLD_STREAK` | Receiving-yards NO, rated 0.90–0.95 | 91.4% of 1,576 | 93.4% of 2,836 | 92.8% | −2.4 | No gain (t −0.5) |
| `CEIL_COLD_STREAK` | Receptions NO, rated 0.90–0.95 | 91.8% of 1,563 | 93.1% of 2,933 | 92.6% | −1.8 | No gain (t −1.2) |
| `BREAKOUT_HOT_STREAK_OVERRATED` | 100+ yards YES | 13.8% of 860 | 18.9% of 1,820 | 16.5% / 17.4% | −3.2 | No gain (t 0.5) |
| `BREAKOUT_HOT_STREAK_OVERRATED` | 8+ receptions YES | 13.0% of 795 | 18.4% of 1,632 | 17.6% / 18.1% | −4.3 | Gain not significant (t 1.3) |
| `FLOOR_QB_CHANGE` | Receiving-yards YES floor, rated 0.90+ | 88.7% of 150 | 93.4% of 1,477 | 93.1–93.2% | −1.7 | No gain (t 0.4) |

   Every note points the same way in at least three of four seasons, and none of them improves Brier when applied as a walk-forward haircut. The gap to the *unflagged* legs is stable; the gap to the *rating* is not (cold-streak yards ceilings: −3.4, −1.7, −0.8, +0.3 points in 2023 to 2026). That is the profile of a ranking signal, not a calibration fix.
4. **The notes are broad, not rare.** In 2026, 608 of 1,007 receiving-yards NO legs rated 0.90–0.95 carry one of the two ceiling notes [M]. Read them as "prefer the other 40%", which hit 94.2% against a 92.8% rating over four seasons (1,938 legs) [M].
5. **Real money, small sample.** Of 137 placed Kalshi NFL receiving legs (Dec 14–25), 111 join. NO legs with a ceiling note hit 20 of 23; NO legs with none hit 28 of 28, at the same mean ask (0.875 and 0.882) [M]. That is 22 player-games. It agrees with the backtest and proves nothing yet.
6. **What I changed from the CLA-129 spec.** The hot-streak note now fires only at the top rung (100+ yards, 8+ receptions); at 75+ yards and 6+ receptions it is null (t −0.7 and −0.9) and a haircut there makes Brier worse (t −3.5) [M].

**Delivered** (all under `research/claude_architect/reports/CLA-219_scripts/`):

| File | What |
|---|---|
| `catchable_target_rate.py` | Prototype module and CLI (`text`, `build`, `shadow`), standard library only, `PROMOTED = False` |
| `test_catchable_target_rate.py` | 20 unit tests with golden values |
| `shadow_nfl03_week16.jsonl` | 146 shadow rows for the 10 week-16 games not yet kicked off at 13:36 UTC today |
| `README.md` | Every `jq` program that produced a number here, golden values, reproduction checks, traps |
| `wf_legs_v2.jsonl`, `wf_flag_cells.jsonl`, `feat_v2.jsonl`, `tx_*_v2.jsonl`, `tx_twin_tests.json`, `real_legs_flags.json`, `gm_v2.jsonl` | Extracts and result tables |

**One limit you should weigh before using the Python.** The runner refused `python3` in this session, so the Python module and its tests **have not been executed**. Everything measured here was computed by single-line `jq` programs that did run, and the Python restates them one for one with the `jq` values as test expectations. The shadow file on disk was written by `jq`. First step for whoever picks this up: run the 20 tests (§3.3).

---

## 1. What is on disk [M]

| Source | Path | Use here | State |
|---|---|---|---|
| FTN charting (`is_catchable_ball`, `is_throw_away`, `is_drop`, `is_contested_ball`) | `/workspace/nfl_cos050_051/raw/ftn_charting_*.csv` [C: CLA-129] | Charted tier | Outside the allowed directory; not retried |
| ESPN game summaries with play text | `data/raw/grading/espn_nfl_*.json` | Text twin | 81 games, weeks 7–16 of 2026 only |
| nflverse weekly player file | `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` and the 2025 file, as extracted by the earlier attempt into `pg219.jsonl` (9,678 rows) | Box twin | Through week 15, part of week 16. I did not re-extract it; see §8 |
| nflverse games file | `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | Schedule, kickoff, starter ids | Starter ids blank for unplayed games |
| CLA-129 walk-forward table | `CLA-129_scripts/j3.jsonl` | Rung probabilities and outcomes, 2022–2026 | 9,366 player-games per market |
| Placed tickets | `research/loss_autopsy/legs_all.jsonl` | Real-leg check | 137 unique NFL receiving legs |
| PFF receiving snapshot | `data/_guardian_paid_feeds/pff/2026-12-26/` | Not used | One snapshot; leaks into any same-season backtest [C: CLA-118, CLA-129] |

An earlier run of this brief stopped after writing extracts, with no report and no programs. I rebuilt each extract from a recorded program and compared (README, "Reproduction checks"): the game table, the 30,564 legs and their note counts, and the 2,741 feature rows all reproduce exactly. The features also match CLA-129's independent build to 7e-18 on 1,634 player-games. No reported number rests on a file without a program.

---

## 2. Feature definitions

### 2.1 Charted tier (the catalog definition; inactive today) [P]

Join FTN charting to play-by-play on `(game_id, play_id)`. Per receiver and per quarterback:

```
charted_targets = plays with a receiver id, excluding is_throw_away and qb_spike
catchable_rate  = sum(is_catchable_ball) / charted_targets
shrunk rate     = (catchable + K * league_rate) / (charted_targets + K)        K = 60 targets, placeholder
expected catchable targets = projected targets * shrunk catchable_rate
```

FTN stores `False` on plays with no target, so rows without a receiver never enter the denominator. `charted_counts()` implements this and is unit-tested on synthetic rows. `K = 60` is a placeholder [U]; it must be re-estimated from split-half reliability once the file is readable.

How much room is there for it? CLA-129 measured wide-receiver catch rate at split-half r 0.35 over 46 targets, and 0.17 once depth of target is removed [C]. The charted flag removes drop noise from the receiver side and puts the quarterback's miss in the numerator, so it could be more stable than that. It has not been tested.

### 2.2 Text twin (new) [M]

One class per pass, from the official play description:

| Class | Rule | Count (81 games) | Share of targeted |
|---|---|---:|---:|
| `CMP` | completion to a named receiver | 3,213 | 65.8% |
| `PD` | incomplete, defender credited in parentheses right after the target | 594 | 12.2% |
| `CLEAN` | incomplete to a named target, nobody credited | 787 | 16.1% |
| `HIT` | incomplete, no defender, passer hit as he threw (square brackets) | 152 | 3.1% |
| `INT` | intercepted, target is the "intended for" name | 140 (+1 with no target) | 2.9% |
| `NOTGT` | incomplete, no target named (throwaway or batted at the line) | 190 | excluded |
| dropped | "No Play" penalties, spikes, two-point tries, sacks | — | excluded |

```
targeted            = CMP + PD + CLEAN + HIT + INT          (4,886 plays)
uncatchable-like    = CLEAN + HIT                           (939 plays, 19.2%)
receiver uncatch_dev = (clean + hit + 40 * L) / (n + 40) - L        if n >= 15 prior text targets, else null
team uncatch_dev     = (u + 100 * L) / (n + 100) - L                if n >= 60 prior text targets, else null
catchable_twin       = 1 - L - (receiver uncatch_dev or 0)          L = league rate over prior weeks
exp_catchable_tgts   = vol4 * catchable_twin                        vol4 = mean targets, last 4 games
```

By depth the uncatchable-like share is 33.7% on deep passes (317 of 941) and 15.8% on short ones (622 of 3,945).

What it is not. A `CLEAN` incompletion is an off-target throw, a drop or a miscommunication; the text cannot tell them apart. A defended or intercepted ball may have been uncatchable. So the twin counts drops as uncatchable (biasing it down by roughly the league drop rate) and counts broken-up bad throws as catchable. Its agreement with FTN's flag is unmeasured [U].

What is solid: target attribution. Joined to the box by week, team and short name, the text target count equals the box count in 1,218 of 1,226 receiver-games and completions agree in 1,217; totals are 4,744 against 4,744 [M]. The 56 unjoined receiver-games are mostly week-16 games played after the weekly file was pulled (35).

### 2.3 Box twin (CLA-129 definitions, re-implemented) [M]

Over a receiver's last N games strictly before the game, seasons `s−1` and `s`:

```
x_WR(adot) = 0.83742 - 0.017987 * adot        expected catch rate by depth (2020-2021 player-seasons)
x_TE(adot) = 0.76237 - 0.011489 * adot
croe_N     = (rec - tgt * x_pos(air / tgt)) / (tgt + k_pos)         k_WR = 234, k_TE = 92
catch_heat = croe_8 - croe_16
cr8        = (rec_8 + kb * pi_pos) / (tgt_8 + kb)                   kb 47 / 195, pi 0.6424 / 0.6799
```

| Label | Rule |
|---|---|
| `catch_heat_third` | WR cold ≤ −0.0025, hot ≥ +0.0035 · TE cold ≤ −0.0084, hot ≥ +0.0027 (both inclusive) |
| `profile_cold_catch` | `cr8` < 0.619 (WR) or < 0.680 (TE). CLA-129 showed this marks deep, high-volume roles, not catch skill [C] |
| `qb_change` | 1 if the announced starter differs from the main passer of the team's previous game; null if no announced starter is supplied |
| Eligibility | 4+ prior games in the window and 3+ targets a game over the last 4. Otherwise `status` is `NO_HISTORY` or `LOW_VOLUME` and every label is null |

The fixed cuts were fitted on 2022–2025 [C], so they are in sample for three of the four test seasons. Section 5 therefore reports cuts refitted on prior seasons only, and shows the fixed cuts beside them.

### 2.4 Notes (shadow, never a number)

| Note | Fires when | Tested band |
|---|---|---|
| `CEIL_COLD_STREAK` | NO side, receiving yards or receptions, consumer's probability 0.90 to under 0.95, cold third | §5.3 |
| `CEIL_DEEP_PROFILE` | NO side, receiving yards only, same band, `profile_cold_catch` | §5.3 |
| `BREAKOUT_HOT_STREAK_OVERRATED` | YES side, rung 100+ yards or 8+ receptions, probability ≤ 0.45, hot third | §5.3 |
| `FLOOR_QB_CHANGE` | YES side, probability ≥ 0.90, `qb_change` = 1 | §5.3 |
| `FLOOR_QB_UNCONFIRMED` | YES side, probability ≥ 0.90, no announced starter supplied | bookkeeping only |

### 2.5 Timing rules

- A feature row for game week `w` uses rows with `season·100 + week` strictly below it. `feature_max_week` is written on every row and `validate_state_row()` refuses a row where it is not below the game week.
- Text counts use weeks before the game week; the league rate `L` is recomputed from those weeks only.
- A row is never written for a game that has kicked off (`kickoff_utc` must be after `generated_at`).
- `qb_change` in the backtest uses the games-file starter, which is the player who actually started. That is slightly better information than a pre-game announcement [M]. Live, the announced starter must be passed in.

---

## 3. The prototype

### 3.1 Layout

| Function | Purpose |
|---|---|
| `classify_pass_text(text)` | Play description → class, target, passer, depth |
| `espn_plays(summary)`, `text_counts(plays)`, `text_state(recv, team, L)` | Text twin from ESPN summaries |
| `charted_counts(rows)` | Charted tier on FTN rows joined to play-by-play |
| `box_features(hist, pos, season, week)` | As-of box twin, eligibility, labels |
| `notes_by_leg(state)`, `leg_notes(state, market, side, p, rung)` | Notes per leg family; consumer passes its own probability |
| `make_state_row(...)`, `validate_state_row(row)` | One shadow row and its invariants |
| `build_states(weekly, games, generated_at, week, plays, announced)` | All rows for games not yet kicked off |
| `cell_stats(legs)`, `contrast(legs, flag)` | Hit rate, calibration gap, Brier, week-clustered SE |

CLI: `text` (ESPN summaries → classified plays), `build` (every player-game of a season with features and outcomes), `shadow` (upcoming games). No command opens a database, calls a network or touches a trading path.

### 3.2 Execution status

| Piece | Ran in this session? | Check |
|---|---|---|
| `jq` classifier | Yes | 13 of 13 fixtures; 5,077 plays; box reconciliation in §2.2 |
| `jq` feature build | Yes | Equal to the earlier attempt on 2,741 rows and to CLA-129 on 1,634 |
| `jq` shadow rows | Yes | 146 rows; equal to the earlier attempt's slate rows on all 146 |
| `jq` backtest | Yes | Leg and note counts equal to the earlier attempt's file |
| Python module and tests | **No** | Refused by the runner. Written against the `jq` values |

### 3.3 Unit tests (20)

```
python3 -m pytest -q research/claude_architect/reports/CLA-219_scripts/test_catchable_target_rate.py
python3 research/claude_architect/reports/CLA-219_scripts/test_catchable_target_rate.py
```

| Group | Examples |
|---|---|
| Text | The 13 fixtures (untargeted, defended, defended and hit, hit only, interception, "No Play", spike, touchdown with a failed two-point try, `A.St. Brown`, hyphenated names); untargeted plays never enter a count |
| Charted | Rows without a receiver, throwaways and spikes are skipped; rate is 2 of 3 on the synthetic set |
| Box, golden | A wide receiver with last-8 sums 34 / 22 / 185 and last-16 sums 70 / 54 / 337 gives croe8 −0.01173, croe16 0.00474, heat −0.01648, cr8 0.64437, cold (the real week-16 Chris Godwin Jr. row). A tight end case to nine decimals |
| No look-ahead | Adding a same-week or future row, or a row two seasons back, changes nothing |
| Labels | Thirds are inclusive at both cuts; ineligible players carry no label and no note |
| Notes | Each rule fires only in its band; the hot note only at the top rung; the profile note only on yards; other markets get nothing |
| Row invariants | `promoted` false, zero advice, refuses a kicked-off game, refuses look-ahead, refuses any non-zero adjustment; Eastern kickoff converts correctly in both standard and daylight time |
| Evaluation | Hand-computed hit rate, gap, Brier (0.21) and clustered SE (0.25) |

---

## 4. Shadow-output schema (`cla219.nfl03.v1`)

One JSON object per line. One row per WR or TE per upcoming game.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `generated_at`, `sport` | string | `cla219.nfl03.v1`, UTC build time, always `NFL` |
| `promoted` | bool | Always `false` in this version |
| `game_id`, `season`, `week`, `kickoff_utc`, `team`, `opp` | | nflverse ids and codes |
| `player_id`, `player`, `pos` | | GSIS id, display name, `WR` or `TE` |
| `status` | string | `OK`, `LOW_VOLUME`, `NO_HISTORY` |
| `tier` | string | `box_twin` today; `charted` once a label file is supplied |
| `feature_max_week` | int | Last `season·100 + week` used. Always below the game week |
| `box` | object | `n_prior`, `vol4`, `tgt8`, `rec8`, `air8`, `tgt16`, `rec16`, `air16`, `croe8`, `croe16`, `catch_heat`, `catch_heat_third`, `cr8`, `profile_cold_catch` |
| `text` | object or null | `league_uncatch`, `n_tgt`, `cmp`, `pd`, `clean`, `hit`, `itc`, `uncatch_dev`, `team_n`, `team_uncatch_dev`, `catchable_twin` |
| `charted` | object | `catchable_rate`, `charted_targets`, `src` (null, 0, null today) |
| `exp_catchable_tgts` | float or null | `vol4 × catchable_twin`. Informational: CLA-129 found it carries nothing beyond projected targets [C] |
| `qb` | object | `prev_game_passer_id`, `prev_game_passer`, `announced_qb_id`, `qb_change` |
| `notes_by_leg` | object or null | Four keys: `NO|rec_yards|0.90-0.95`, `NO|receptions|0.90-0.95`, `YES|top_rung|le0.45`, `YES|floor|ge0.90`; each a list of notes. Null when not eligible |
| `advice` | object | Always `{"p_adjust": 0, "stake_adjust_usd": 0, "veto": false}` |
| `result` | null | Filled by the post-mortem |

Sample from today's file [M]:

```json
{"schema":"cla219.nfl03.v1","generated_at":"2026-12-27T13:36:00Z","promoted":false,"sport":"NFL",
 "game_id":"2026_16_TB_ATL","season":2026,"week":16,"kickoff_utc":"2026-12-27T18:00:00Z",
 "team":"TB","opp":"ATL","player_id":"00-0033921","player":"Chris Godwin Jr.","pos":"WR",
 "status":"OK","tier":"box_twin","feature_max_week":202615,
 "box":{"n_prior":22,"vol4":4.25,"tgt8":34,"rec8":22,"air8":185,"tgt16":70,"rec16":54,"air16":337,
        "croe8":-0.01173,"croe16":0.00474,"catch_heat":-0.01648,"catch_heat_third":"cold",
        "cr8":0.64437,"profile_cold_catch":false},
 "text":{"league_uncatch":0.19311,"n_tgt":17,"cmp":12,"pd":0,"clean":2,"hit":1,"itc":2,
         "uncatch_dev":-0.00496,"team_n":104,"team_uncatch_dev":-0.00041,"catchable_twin":0.81185},
 "charted":{"catchable_rate":null,"charted_targets":0,"src":null},"exp_catchable_tgts":3.45036,
 "qb":{"prev_game_passer_id":"00-0034855","prev_game_passer":"Baker Mayfield","announced_qb_id":null,"qb_change":null},
 "notes_by_leg":{"NO|rec_yards|0.90-0.95":["CEIL_COLD_STREAK"],"NO|receptions|0.90-0.95":["CEIL_COLD_STREAK"],
                 "YES|top_rung|le0.45":[],"YES|floor|ge0.90":["FLOOR_QB_UNCONFIRMED"]},
 "advice":{"p_adjust":0,"stake_adjust_usd":0,"veto":false},"result":null}
```

Today's file: 146 rows across 10 games (nine on Dec 27, one on Dec 28). 81 eligible, 58 low volume, 7 no history. Thirds: 28 cold, 29 mid, 24 hot. 31 carry the profile flag and 13 carry both ceiling notes: Rashod Bateman, Greg Dulcich, Caleb Douglas, Juwan Johnson, Chris Olave, Eli Raridon, Tre Tucker, George Kittle, Jakobi Meyers, Parker Washington, George Pickens, Isaiah Likely, Sam LaPorta. Every row's `feature_max_week` is 202615 or lower. `qb_change` is null on all rows because no announced-starter source is on disk.

### 4.1 How each consumer reads it

File facts checked today: `research/preflight/prebet_audit.py` (1,567 lines; status rank at line 76, NFL receiving series at line 97, `is_prot_leg` at 232, `load_context` at 736, `_lookup_game_state` at 767) and `research/dabble_tracking/build_dabble16_v2.py` (1,335 lines; `DABBLE_SPORTS = ('nba', 'nhl')` at line 65, `N_LEGS = 16` at 79, `N_BACKUPS = 6` at 80) [M].

| Consumer | Join | Contract while `promoted` is false |
|---|---|---|
| **Kalshi parlay builder** | `player_id` (or player name) + `game_id` | Call `leg_notes(row, market, side, p, rung)` with the builder's own probability and copy the list into the leg's metadata. **Tie-break only:** among candidate receiving NO ceilings whose probabilities are within one point of each other, order the ones with an empty note list first. No change to any probability, price, multiplier or stake. Protected Picks stays on; every YES player prop stays a *PROT ticker. The schema has no field that could say otherwise |
| **Dabble 16-leg builder** | Player name through its `norm()` and team [C: CLA-218] | Dormant: NFL props are off in that builder (line 65), so no row is read. If NFL props return, log notes only. The slip stays exactly 16 legs; a leg dropped for any reason is refilled from the six backups |
| **Pre-bet audit** | From the ticker: game date + first initial + surname (letters only), the join README program P9 runs on real tickers | Write `status`, `tier`, `catch_heat_third`, the note list and `qb.qb_change` into the receipt. The feed never raises a leg above `PASS`. A missing or stale file is not `UNVERIFIED`; the feed is optional. `FLOOR_QB_UNCONFIRMED` only records that no announced starter was supplied |
| **Post-mortem** | Same keys, after grading | Tag `COLD_CATCH_CEILING_BREAK` on a lost NO receiving leg whose row was cold, `HOT_STREAK_TOP_RUNG_MISS` on a lost flagged breakout, and copy the game's text counts (`clean`, `hit`, `pd`) for the receiver so a floor miss can be split into volume, defended and off-target |

The ticker join is tested on real legs: it matched every placed WR/TE receiving leg except two on one wide receiver with no weekly row for that game (§5.7). Rows carry nflverse team codes; a consumer that joins on the Kalshi game string instead must map the codes that differ (`JAX`→`JAC`, `LA`→`LAR` [C: CLA-218]).

Rules that hold now and after any promotion:

- A note can only reorder or remove a candidate. It never adds a leg and never moves a rung.
- **Exposure cap.** If the preferred ceiling rung is at its cap, the builder takes a different player. This feed ranks the alternatives (empty note list first). It never suggests a tighter rung on the same player, and the data agree: a cold-streak receiver's 0.95+ yards rung also runs short, 94.5% against a 96.0% rating over 851 legs (§5.4).
- Stakes are in dollars. This feed's stake change is $0.

---

## 5. Walk-forward backtest

### 5.1 Design [M]

- **Legs.** CLA-129's table of 9,366 eligible WR/TE player-games per market, whose rung probabilities come from CLA-081's models refitted each season on earlier seasons [C]. One leg per player-game per region:
  - `F90`: YES at the highest rung rated 0.90 or more (protected-floor stand-in).
  - `C90`: NO at the lowest rung, 40+ yards or 4+ receptions upward, rated 0.10 or less (ceiling).
  - `B4` / `B5`: YES at 75+ yards or 6+ receptions / 100+ yards or 8+ receptions, rated up to 0.45 (breakout).
- **Splits.** Test seasons 2023, 2024, 2025, 2026 (through week 16). Label cuts for a test season are the tercile points of all earlier seasons. Features use only games before the leg's game.
- **Errors.** Clustered by season-week (70 clusters).
- **No market prices.** These are model-rated legs. Whether a book already prices any of this is not tested here; §5.7 has the only real-price evidence.

### 5.2 Baseline: hit rate, calibration, Brier

| Region | Market | Legs | Rated | Hit | Gap (SE) | Brier |
|---|---|---:|---:|---:|---:|---:|
| Floor YES 0.90+ | Receiving yards | 1,627 | 93.07% | 92.93% | −0.14 (0.58) | 0.0659 |
| Floor YES 0.90+ | Receptions | 1,666 | 91.47% | 91.66% | +0.18 (0.73) | 0.0767 |
| Ceiling NO 0.90–0.95 | Receiving yards | 4,412 | 92.83% | 92.66% | −0.17 (0.40) | 0.0679 |
| Ceiling NO 0.95+ | Receiving yards | 2,471 | 96.05% | 95.67% | −0.38 (0.36) | 0.0414 |
| Ceiling NO 0.90–0.95 | Receptions | 4,496 | 92.60% | 92.66% | +0.06 (0.37) | 0.0677 |
| Ceiling NO 0.95+ | Receptions | 2,501 | 96.37% | 95.96% | −0.40 (0.43) | 0.0388 |
| Breakout 75+ yards | Receiving yards | 4,305 | 23.01% | 23.07% | +0.06 (0.66) | 0.1682 |
| Breakout 100+ yards | Receiving yards | 2,680 | 17.12% | 17.24% | +0.12 (0.73) | 0.1381 |
| Breakout 6+ | Receptions | 3,979 | 23.55% | 24.70% | +1.15 (0.81) | 0.1786 |
| Breakout 8+ | Receptions | 2,427 | 17.93% | 16.65% | −1.28 (0.76) | 0.1316 |

The baseline is calibrated in every region. Any note has to find structure inside a calibrated band.

### 5.3 The notes as written (cuts from prior seasons only)

Difference = flagged residual minus unflagged residual (hit minus rated), in points.

| Note | Leg set | Flagged n | Hit | Rated | Brier | Rest n | Hit | Rated | Brier | Diff (SE) | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `CEIL_COLD_STREAK` | Yards NO 0.90–0.95 | 1,576 | 91.37 | 92.81 | 0.0787 | 2,836 | 93.37 | 92.84 | 0.0619 | −1.97 (0.82) | −2.40 |
| `CEIL_COLD_STREAK` | Receptions NO 0.90–0.95 | 1,563 | 91.81 | 92.59 | 0.0751 | 2,933 | 93.11 | 92.60 | 0.0638 | −1.29 (0.72) | −1.80 |
| `CEIL_DEEP_PROFILE` | Yards NO 0.90–0.95 | 1,468 | 91.01 | 92.88 | 0.0819 | 2,944 | 93.48 | 92.80 | 0.0609 | −2.55 (0.83) | −3.06 |
| (profile, not a note) | Receptions NO 0.90–0.95 | 1,496 | 92.18 | 92.64 | 0.0719 | 3,000 | 92.90 | 92.58 | 0.0656 | −0.78 (0.83) | −0.94 |
| `BREAKOUT_HOT…` | 100+ yards YES | 860 | 13.84 | 16.50 | 0.1192 | 1,820 | 18.85 | 17.41 | 0.1470 | −4.09 (1.28) | −3.19 |
| `BREAKOUT_HOT…` | 8+ receptions YES | 795 | 12.96 | 17.61 | 0.1107 | 1,632 | 18.44 | 18.08 | 0.1417 | −5.01 (1.17) | −4.28 |
| (hot, dropped) | 75+ yards YES | 1,434 | 22.66 | 23.19 | 0.1635 | 2,871 | 23.27 | 22.91 | 0.1705 | −0.89 (1.32) | −0.67 |
| (hot, dropped) | 6+ receptions YES | 1,297 | 23.98 | 23.69 | 0.1752 | 2,682 | 25.06 | 23.49 | 0.1803 | −1.28 (1.37) | −0.93 |
| `FLOOR_QB_CHANGE` | Yards YES 0.90+ | 150 | 88.67 | 93.16 | 0.1029 | 1,477 | 93.36 | 93.06 | 0.0621 | −4.80 (2.82) | −1.70 |
| `FLOOR_QB_CHANGE` | Receptions YES 0.90+ | 164 | 89.02 | 91.59 | 0.0986 | 1,502 | 91.94 | 91.46 | 0.0743 | −3.04 (2.60) | −1.17 |

With the fixed shipping cuts the same rows read: cold yards −2.15 (t −2.61), cold receptions −1.64 (t −2.19), profile yards −2.19 (t −2.81), hot 100+ yards −3.78 (t −2.87), hot 8+ receptions −4.93 (t −4.02). The fixed cuts are not flattering the result.

### 5.4 Season by season, other bands, overlap

Hit rate of flagged legs against unflagged legs, by test season:

| Note | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|
| Cold, yards NO | 89.3 vs 92.3 | 91.0 vs 93.2 | 92.1 vs 94.1 | 93.2 vs 93.7 |
| Cold, receptions NO | 92.0 vs 92.1 | 88.7 vs 92.9 | 93.7 vs 94.5 | 92.5 vs 92.9 |
| Profile, yards NO | 89.8 vs 91.8 | 91.2 vs 93.0 | 91.5 vs 94.3 | 91.4 vs 94.9 |
| Hot, 100+ yards | 13.0 vs 22.3 | 14.9 vs 16.9 | 10.4 vs 16.2 | 17.9 vs 20.4 |
| Hot, 8+ receptions | 12.1 vs 20.3 | 16.2 vs 20.6 | 9.7 vs 15.9 | 14.3 vs 16.5 |
| QB change, yards floor | 90.9 vs 94.4 | 93.9 vs 93.2 | 77.8 vs 93.0 | 90.5 vs 92.7 |
| QB change, receptions floor | 85.4 vs 91.4 | 93.6 vs 94.3 | 88.5 vs 90.9 | 87.5 vs 90.9 |

All five ceiling and breakout notes go the same way in four of four seasons. The quarterback-change note misses in 2024 on yards and rests on 21 to 52 legs a season.

Other cells:

| Question | Result |
|---|---|
| Either ceiling note, yards NO 0.90–0.95 | 2,474 flagged hit 91.47%; 1,938 unflagged hit 94.17%; both rated 92.8%; diff −2.69 (0.81), t −3.33 |
| Both ceiling notes | 570 legs hit 90.0% against a 92.9% rating |
| Cold at 0.95+, yards NO | 851 legs hit 94.48% against 95.98%; rest 96.30% against 96.08%; diff −1.73 (0.93), t −1.86 |
| Cold at 0.95+, receptions NO | Null (diff −0.13, t −0.15) |
| Profile at 0.95+, yards NO | Null (diff +0.18, t 0.23) |
| Catch heat on YES floors | Null in four cells: hot yards +1.73 (t 1.40), hot receptions −0.22, cold yards −1.43 (t −1.25), cold receptions −0.79 |
| Post-game label (expected starter was not the main passer) | Yards floor 87.65% of 162 against 93.52%; diff −6.02 (2.58), t −2.33. Larger than the pre-game flag because it includes in-game injuries |

Two readings matter for the builder. Catch heat says nothing about protected floors. And the cold-streak shortfall follows the player up to the 0.95+ yards rung, which is why the remedy is a different player and not a safer rung.

### 5.5 Does acting on a note improve calibration?

For each test season 2024–2026, shift the rated probability of flagged legs by the mean residual of flagged legs in the earlier test seasons, then compare Brier on the flagged legs (positive = the haircut helps; ×10⁻⁴; 52 week clusters).

| Note | Flagged test legs | Shifts applied (points) | Δ Brier (SE) | t |
|---|---:|---|---:|---:|
| Cold, yards NO | 1,182 | −3.4, −2.6, −2.0 | −2.30 (4.31) | −0.53 |
| Cold, receptions NO | 1,099 | −0.5, −2.0, −0.9 | −2.23 (1.80) | −1.24 |
| Profile, yards NO | 1,134 | −2.9, −2.3, −2.0 | +1.66 (4.36) | 0.38 |
| Both ceiling notes, yards NO | 414 | −4.5, −4.1, −3.6 | +3.41 (11.65) | 0.29 |
| Hot, 100+ yards | 667 | −3.1, −2.5, −3.6 | +3.55 (7.69) | 0.46 |
| Hot, 8+ receptions | 621 | −5.5, −3.8, −5.2 | +15.08 (11.47) | 1.32 |
| Hot, 75+ yards | 1,078 | −0.9, +1.2, −1.1 | −8.53 (2.46) | −3.47 |
| Hot, 6+ receptions | 983 | +0.7, +2.6, +0.2 | −8.11 (4.59) | −1.77 |
| QB change, yards floor | 106 | −1.8, −0.7, −4.8 | +5.04 (13.42) | 0.38 |
| QB change, receptions floor | 123 | −6.2, −1.5, −2.2 | −20.75 (26.18) | −0.79 |

No haircut clears t = 2. The reason is visible in the cold-streak row: flagged legs ran 3.4 points under their rating in 2023 and 0.3 over it in 2026, while staying below the unflagged legs every year. A fixed haircut chases a moving target; an ordering does not. This is why the consumer contract in §4.1 is a tie-break and `p_adjust` is pinned at zero.

### 5.6 The text twin

| Test | Result |
|---|---|
| Persistence: team as-of uncatchable-like rate (60+ prior targeted passes, shrunk) against the same team's next game | r = −0.02 over 83 team-games |
| 2026 legs, weeks 9–16: 1,562 player-game rows, 1,014 with a team value, 628 with a receiver value | 12 contrasts (three regions × two markets × team or receiver, split at the league rate) |
| Largest | Receptions NO by team value, +2.56 points (t 1.65), the opposite sign to yards NO by team value, −2.35 (t −1.58) |
| Yards NO by receiver value | High-uncatchable receivers 90.9% of 132 against 96.4% of 137; diff −5.5 (3.6), t −1.53 |
| Floors | 41 to 59 legs a cell; all |t| under 0.6 |

Nothing here is distinguishable from noise, and with five text games a team on average it could not be. The twin's use today is the post-mortem: it says whether a missed floor's incompletions were defended, hit or clean. CLA-137 found that 63–78% of missed 0.90+ receiving floors are volume failures, not catch failures [C]; the text counts let the post-mortem say which for each ticket.

### 5.7 Real placed legs

137 unique placed Kalshi NFL receiving legs (Dec 14: 3, Dec 17: 4, Dec 21: 59, Dec 25: 71). 111 join to a 2026 feature row by date and name; the other 26 are 24 running-back legs and 2 legs on one wide receiver with no weekly row for that game. 14 of the 111 are on players below the eligibility bar, so they carry no label and appear only in the "All joined" rows. The outcome was regraded from the box score and matches the ledger on 111 of 111 [M].

| Side | Cell | Legs | Player-games | Hits | Mean ask |
|---|---|---:|---:|---:|---:|
| NO | All joined | 64 | 23 | 61 (95.3%) | 0.882 |
| NO | Cold third | 15 | 4 | 13 | 0.881 |
| NO | Not cold | 36 | 14 | 35 | 0.878 |
| NO | Either ceiling note | 23 | 9 | 20 | 0.875 |
| NO | No ceiling note | 28 | 13 | 28 | 0.882 |
| YES | All joined | 47 | 20 | 39 (83.0%) | 0.815 (33 with an ask) |
| YES | Hot third | 33 | 12 | 25 | 0.805 |
| YES | Not hot | 13 | 7 | 13 | 0.863 |

- All three NO misses sit in flagged cells, at asks no different from the unflagged legs. Encouraging, and 22 player-games.
- The eight YES misses among hot-streak receivers come from 4 of 12 player-games; none of the 7 other player-games had a miss. The four-season backtest says catch heat does not move floors (§5.4), so I read this as a small-sample coincidence until more legs are graded. No note is attached to it.
- No placed leg had a quarterback change, so that note has no real-leg evidence at all.
- 20 of the 47 joined YES legs were on non-PROT series (`KXNFLREC`, `KXNFLRECYDS`), against the standing rule that every YES player prop is a *PROT ticker. CLA-137 reported 16 such legs [C]. I did not establish why; it needs its own check.

### 5.8 Multiplicity

About 55 tests were run: 10 primary note contrasts, their 10 fixed-cut versions, 4 post-game-label cells, 8 extra cells in §5.4, 10 haircut tests, 12 text contrasts and one persistence correlation. A Bonferroni bar for the 10 primary contrasts is |t| ≈ 2.81. Three clear it: the profile note on yards ceilings (−3.06), and the hot note at 100+ yards (−3.19) and 8+ receptions (−4.28). The cold-streak note (−2.40) does not on its own; the either-note contrast (−3.33) was formed after seeing the cells. CLA-129 reported the same directions on the same seasons with different shrinkage [C], so this is a confirmation of an implementation, not independent evidence.

### 5.9 What this means for each priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | Catch heat is null on 0.90+ floors. A starter change costs 3–5 points on 150–164 legs, not significant | Audit note only. *PROT and Protected Picks unchanged |
| Right-tail breakouts | Hot-streak receivers reach 100+ yards and 8+ receptions 4–5 points less often than rated | Do not tilt toward a hot streak at the top rung. Shadow note |
| Receiving NO ceilings | Unflagged yards ceilings hit 94.2%, flagged 91.5%, same rating | Tie-break toward the unflagged player. Three unflagged legs together: 0.942³ = 83.5% against 0.915³ = 76.5% for three flagged ones, on model ratings, before any price |
| Extreme tail totals and spreads | Not re-tested. CLA-129 found quarterback completion twins do not move NFL tail totals [C] | None |
| Dabble 16-leg accuracy | NFL props are off in the builder | None. Feed is ready if they return |
| Combo multiplier efficiency | No price data for these legs beyond 111 placed | None |
| Pre-bet audit and post-mortem | Text counts split a missed floor into volume, defended and off-target; notes are logged before the bet | Wire as context (tickets T2, T3) |

---

## 6. Charted label contract [P]

When FTN charting becomes readable, supply a CSV with one row per charted play:

| Column | Type | Notes |
|---|---|---|
| `game_id`, `play_id` | string, int | nflverse keys |
| `receiver_player_id`, `passer_player_id` | string | From play-by-play; blank receiver = not a target |
| `is_catchable_ball`, `is_throw_away`, `is_drop`, `is_contested_ball` | bool | FTN |
| `qb_spike` | bool | Play-by-play |
| `charted_at` | date | When the charting was published. A play may be used for a game only if `charted_at` is before that game's kickoff |

First measurements to make, in this order: split-half reliability of receiver and quarterback catchable rate (to set `K`); agreement between the text twin's `CLEAN + HIT` share and one minus the charted rate, per quarterback; then the §5.3 contrasts with a charted third in place of the box third.

---

## 7. Promotion criteria [P]

The tie-break (prefer the unflagged receiving-yards NO ceiling) moves from a shadow ordering to a builder rule only if all of these hold on legs logged after 2026-12-27:

1. At least 300 graded shadow receiving NO legs with a quote under 5 cents wide, at least 100 flagged and 100 unflagged, across at least 6 game weeks and 60 player-games on each side. Count player-games, not legs.
2. Flagged legs hit at least 2.0 points below unflagged legs **relative to the ask**, with a player-game-clustered t of 2 or more.
3. The gap has the same sign in at least 5 of the 6 weeks' pooled halves (first three weeks, last three weeks: both negative).
4. Preferring unflagged legs does not lower the mean ask of the selected legs by more than 0.5 cents. If it does, the market already prices the note.
5. The Python tests pass and a `shadow` run reproduces `shadow_nfl03_week16.jsonl` to five decimals on `box`.
6. The non-PROT YES legs in §5.7 have been explained by their own review.

The hot-streak note at the top rung needs the same sample on breakout YES legs (300 graded, 100 flagged) and a 3-point gap to the ask. The quarterback-change note needs 100 graded flagged floors before it is looked at again.

**Kill rules.** Drop a note if, after 300 graded legs, its gap to the ask is inside ±0.5 points, or if the sign reverses in two consecutive months. Drop the text twin from the feed if charted data arrives and correlates with it below 0.5 per quarterback.

**Never promoted by this path:** a probability haircut (§5.5 says it does not help), any stake change, any change to rung choice on the same player.

---

## 8. Verified, hypothesised, not verified

**Verified [M]**
- Classifier: 13 of 13 fixtures; text targets equal box targets in 1,218 of 1,226 receiver-games.
- Feature build equal to two earlier builds on every overlapping row.
- Note behaviour on 30,564 walk-forward legs, with prior-season cuts and with the fixed cuts.
- No note improves Brier as a walk-forward haircut.
- Text twin: no persistence, no leg signal at current sample.
- 111 real legs regraded; flagged NO legs 20 of 23, unflagged 28 of 28.
- Shadow file: 146 rows, no look-ahead, no row for a kicked-off game.

**Hypothesised**
- The notes mark role volatility (deep, high-variance usage and recent form swings) and not catchability. CLA-129's depth controls point that way [C].
- The cold-streak gap to the rating has faded because the baseline model has more data each season; the ordering has not faded.

**Not verified [U]**
- The Python module and tests (never executed).
- The charted statistic, and the text twin's agreement with it.
- Whether Kalshi asks already price the notes (22 player-games only).
- The Kalshi builder's leg loader; the join keys in §4.1 are the audit's.
- Why 20 placed YES receiving legs were on non-PROT series.
- `pg219.jsonl` was left by the earlier attempt without a program; it is checked only through the agreement of its features with CLA-129's.

---

## 9. Tickets [P]

| # | Ticket | Size | Depends on |
|---|---|---|---|
| T1 | Run the 20 tests; fix any difference between Python and the `jq` golden values; regenerate the week-16 file with `shadow --week 16` and diff | Small | Python access |
| T2 | Pre-bet audit: read the newest `shadow_nfl03_*.jsonl`, write note list and `qb_change` into the receipt as context; never above `PASS` | Small | T1 |
| T3 | Post-mortem: grade shadow rows, add the two tags in §4.1 and the receiver's text counts for the game | Small | T1 |
| T4 | Supply the announced starter per team to `build_states(announced=…)` so `qb_change` is not null | Small | A starter source |
| T5 | Kalshi builder: tie-break ordering behind a flag that defaults off; log both orderings | Medium | §7 criteria |
| T6 | Make FTN charting readable (copy into the repository or allow the path), then run the §6 measurements | Medium | Access decision |
| T7 | Weekly job: `text` over new ESPN summaries, `shadow` for the next slate, 48 hours before the first kickoff and again at 90 minutes | Small | T1 |
| T8 | Review the non-PROT YES NFL receiving legs (20 joined here) | Small | — |
