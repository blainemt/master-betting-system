# CLA-236 — Implementation Prototype: Foul-trouble rate (catalog NBA-09)

Claude Architect, Worker 3. Written 2026-12-27 (session started 6:24 AM PT). Research, specification and prototype only: no production file was read or changed, no database opened, no bet, RFQ, daemon restart, commit or push.

Values marked **[V]** were produced in this session by an executed `jq` program on files on disk. Nothing marked [V] comes from Python: `python3` and `jq -f` are refused in this worker session, so the Python port and its test file were written but **never run**.

## 0. Verdict

**The prototype works as a feed and should ship as a shadow log and a post-mortem tag. It should not change any leg's probability, selection or stake.** That is the same decision CLA-146 reached; this brief turns it into running code, tests and a schema, and re-checks it with the prototype's own features.

1. **What was built.** Four stages, saved in `research/claude_architect/reports/CLA-236_scripts/`:
   - A: realised foul states for every player-game, straight from the ESPN summaries on disk (7,578 player-games, 344 games) [V].
   - B: strictly-earlier features for every player-game and for tonight's slate.
   - C: a shadow file for the Dec 27 slate, 424 rows, schema `cla236.nba09.v1` [V].
   - D: a post-mortem tagger for graded legs, schema `cla236.nba09.pm.v1`, run on 328 real missed 90¢+ legs [V].
2. **It is correct.** On the 5,221 player-games it shares with the CLA-146 table, the foul-trouble event, the history count and fouls per 36 agree on every row [V]. Forty fixture assertions pass, and a negative control (four goldens deliberately altered) fails the five assertions it should [V].
3. **It predicts the event.** Walk-forward on 4,460 player-games over 34 slates, the fitted probability has Brier 0.0911 against 0.0931 for the league rate (difference −0.0020, slate-clustered SE 0.0004) and is calibrated in every bucket [V].
4. **It does not help pick legs.** On 2,965 real Kalshi legs at 90¢+ with quotes under 5¢ wide (15 dates):
   - YES floors on foul-prone players hit 93.7% against 91.1% for the rest, at the same ask. A veto would have removed the better legs.
   - None of 14 flag contrasts beats the ask in a usable direction.
   - All six expanding walk-forward rules make Brier worse than the ask alone [V].
5. **Why.** A foul-trouble game costs a regular starter about 1.3 minutes against his own baseline (1.6 against a game without one). Flagged players have the event about 10 points more often, and the event costs a 90¢+ YES leg about 2.7 points. The expected effect of the flag is therefore about 0.3 points of hit rate: roughly $0.29 per $100 staked on a 92¢ leg, against a standard error of 2.3 points.
6. **What to do.** Run the feed in shadow, write its line into the pre-bet audit log, and let the loss autopsy attach its tag. Re-test when about 80 leg dates exist (section 8).

Two caveats that qualify everything above. Almost all the leg evidence is the same 15 dates CLA-146 used, so it is a replication with independently built features. The one new sample is a single forward day (Dec 26, 94 YES legs at 90¢+, section 6.10); it points the same way (flagged floors +3.0 points, SE 5.7) but is far too small to add weight. And the Python port has not run once.

**Standing rules, unchanged by this feed.** Scope is the six core sports; this feed is NBA only. Every Kalshi parlay keeps Protected Picks enabled and `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than a tighter rung. Hit probability and calibration come before quote EV. Stakes are in dollars.

## 1. Scope, inputs and limits

| Input | Used for | Size [V] |
|---|---|---|
| `data/raw/nba_v2/summary/4019*.json` | box scores and play-by-play, 2026-27 | 344 completed games, slates Oct 20 to Dec 25, 49 slate dates |
| `CLA-033_scripts/pq_2025_26.jsonl` | prior-season foul-trouble rate per player | 592 players, 26,821 player-games, 2,441 events (9.10%) |
| `data/raw/nba_v2/scoreboard/2026-12-27.json`, `data/predictions/nba_2026-12-27.json` | tonight's games, players, injury status, projected minutes | 12 games, 424 players; forecast built 12:01 AM PT |
| `CLA-053_scripts/nba_panel_box.jsonl` | real Kalshi NBA player legs with ask, bid and result | 13,215 legs, Dec 3 to Dec 25, 17 dates, every quote before tip |
| `CLA-102_scripts/prot_yes_joined.jsonl` | placed `*PROT` YES legs | 371 graded |
| `CLA-088_scripts/legs_u.jsonl` | graded Dabble legs | 476 NBA legs |
| `CLA-085_scripts/nba_wf_legs.jsonl` | tail-total walk-forward legs | 2,352 legs, 147 games |
| `CLA-146_scripts/fg.jsonl` | parity reference | 6,667 rows, 5,221 played |

Limits:

- **One season.** The event model is tested on 34 slates; real legs join on 15 dates (Dec 3–8, 10–13, 16–18, 21, 25). Summaries are missing for the Dec 22, 23, 24 and 26 slates.
- **Mostly the same evidence as CLA-146.** No game summaries have arrived since it ran. The only new legs are the graded Dec 26 ticket legs in `data/real_kalshi_combos.jsonl` (section 6.10).
- **Python not executed.** The reference implementation is the inline `jq` that ran. The saved `.jq` files are re-typed copies with line breaks and were not run as files.
- **Consumers not read.** I did not open the parlay builder, the Dabble builder or the pre-bet audit this session. Section 5 is a contract for them, not a diff.
- **Other core sports.** NFL, NHL, NCAAF and MLB have no foul-trouble mechanism. An NCAAB twin (five-foul limit) is plausible from `data/cbb/summaries` but was not built here (ticket T6).

## 2. Feature definitions

### 2.1 Stage A — realised foul states (never a feature for the same game)

One row per player with minutes in a completed game.

| Field | Definition |
|---|---|
| personal foul | a play whose type contains `Foul` and neither `Technical` nor `Turnover`. Counts Personal, Shooting, Offensive, Loose Ball, Personal Take, Transition Take, Away from Play, Clear Path, Flagrant 1 and 2. A Double Personal Foul credits every listed player. `Offensive Foul Turnover` is ESPN's duplicate of the offensive foul and is excluded |
| `q` | personal fouls by period `[Q1, Q2, Q3, Q4, OT]` |
| `hq` | `q` sums to the box-score fouls |
| `ev.q1`, `ev.h1` | 2+ fouls in Q1; 3+ fouls by halftime |
| `ev.f` | `ev.q1 or ev.h1`: the catalog NBA-09 foul-trouble game |
| `ev.q3`, `ev.p5`, `ev.fo` | 4+ fouls through Q3; 5+ box fouls; 6 box fouls |
| `tb` | elapsed second of the trigger foul: the second foul if it came in Q1, else the third if it came before the half. Period membership uses the play's period number, so a foul at 0.0 of Q1 is a Q1 foul |
| `sot`, `o120` | first substitution out at or after `tb` and before the half; whether it came within 120 seconds |
| `bsec` | first-half seconds on the bench after `sot` (to the next logged entry, else to the half). Upper bound: ESPN does not log period-start returns |
| `h.p`, `h.r`, `h.a` | points, rebounds and assists in the first half and after it, from play-by-play |

Checks on the real run [V]:

| Check | Value |
|---|---|
| Rows / games / slates | 7,578 / 344 / 49 |
| Play-by-play fouls equal the box | 7,374 rows (97.3%); 14,640 of 14,849 fouls found |
| Play-by-play points / rebounds / assists equal the box | 7,576 / 7,520 / 7,543 rows |
| Foul-trouble games | 792 (10.5% of player-games): 493 with 2 in Q1, 501 with 3 by half |
| 4+ through Q3 / 5+ fouls / foul-outs | 447 / 456 / 94 |
| Pulled within 120 s of the trigger | 620 of 792 (78%); starters 386 of 471 (82%) |

### 2.2 Stage B — strictly-earlier features

A row sees only:

- its own player's and both teams' games with an **earlier tip** (`dt < this dt`), and
- league sums and the fitted line from **earlier slates** (`slate < this slate`).

A target placed at the tip of an existing game gets exactly that game's own as-of features (fixture-tested). Targets never enter the history.

| Field (schema name) | Definition |
|---|---|
| `n` (`n_games`) | earlier games with minutes this season |
| `b10` (`min10`) | mean minutes of the last 10 played; null with fewer than 5 |
| `sr10` (`start_rate10`) | share started of the last 10 played |
| `pf36` | `36 × (Σ fouls + 100 × L) / (Σ minutes + 100)`; `L` = league fouls per minute on earlier slates |
| `p0` (`prior_rate`) | `(prior-season events + 20 × 0.0910) / (prior-season games + 20)`; 0.0910 is the 2025-26 league rate |
| `ftr` | `(earlier foul-trouble games + 10 × p0) / (n + 10)` |
| `ftrl` (`ftr_league_prior`) | the same with the current-season league rate in place of `p0` |
| `f10` (`ft_last10`) | foul-trouble games in the last 10 played |
| `p5r` (`p5_rate`) | `(earlier 5+ foul games + 10 × league 5+ rate) / (n + 10)` |
| `bc` (`bench_cost_min`) | (mean of `minutes − min10` in earlier foul-trouble games) − (the same in earlier other games), times `k / (k + 4)`, `k` = earlier foul-trouble games with a baseline (`bench_cost_n`) |
| `pullr` (`pull_rate`) | `(earlier triggers pulled within 120 s + 4 × league starter pull rate) / (earlier triggers + 4)` |
| `T`, `O` (`team_ctx`, `opp_ctx`) | team and opponent, earlier games: fouls committed, fouls drawn (the other side's fouls) and free-throw attempts per game |
| `pft` (`p_ft_tonight`) | `clip(a0 + b × ftr; 0.02; 0.40)`. `a0`, `b` are least squares of the event on `ftr` over earlier-slate rows with 5+ games and `min10 ≥ 15`; until 500 such rows exist, `a0 = 0`, `b = 1` |

Before the Dec 27 slate the line is `0.0398 + 0.641 × ftr` on 4,203 rows [V]. League values at that point: 0.0895 fouls per minute, event rate 10.45%, 5+ rate 6.02%, starter pull rate 82.0% [V].

Fallback constants (0.0895 fouls per minute, 0.06, 0.80) apply only before 200 player-games and 30 starter triggers exist. They were set from this season's totals, so they are not strictly out of sample; no tested row uses them (tested rows need 500 fit rows, which arrive weeks later).

### 2.3 Stage C — status and flags

Status, first match wins: `NO_HISTORY` (`n = 0`), `THIN_SAMPLE` (`n < 8`), `OK_STALE` (player's or opponent's last game more than 4 days before tip), `OK`.

| Flag | Rule | Count on Dec 27 [V] |
|---|---|---:|
| `FT_HI` | `n ≥ 8` and `ftr ≥ 0.15` | 62 |
| `FT_LO` | `n ≥ 8` and `ftr < 0.08` | 146 |
| `BIG_FT_HI` | `FT_HI` and position C | 16 |
| `PF36_HI` | `n ≥ 8` and `pf36 ≥ 3.5` | 117 |
| `P5_HI` | `n ≥ 8` and `p5_rate ≥ 0.12` | 40 |
| `LEASH_SHORT` | 3+ earlier triggers and `pull_rate ≥ 0.85` | 42 |
| `BENCH_COST_HI` | 3+ earlier foul-trouble games and `bench_cost_min ≤ −3.0` | 3 |
| `OPP_DRAW_HI` | opponent 5+ games and fouls drawn per game ≥ league + 1.5 | 89 |
| `WHISTLE_HI` | both teams 5+ games and game whistle index ≥ +1.5 | 144 |
| `LISTED_OUT`, `LISTED_UNCERTAIN` | forecast injury status Out; Questionable, Doubtful or Day-To-Day | 72, 24 |
| `POS_DEFAULTED`, `TEAM_CHANGED` | no earlier row to take position from; last team differs | 32, 2 |
| `STALE_PLAYER_WINDOW`, `STALE_OPP_WINDOW` | last game more than 4 days before tip | 353, 354 |

League fouls per team-game = `240 × L`. Game whistle index = `(team fouls + team drawn + opponent fouls + opponent drawn) / 2 − 480 × L`. The cuts 0.15 and 0.08 are CLA-146's terciles; 3.5 is its upper `pf36` cut. The other cuts are mine and were set before the leg tests.

### 2.4 Stage D — post-mortem tag

Joins a graded leg to its player-game on game id and letters-only lower-case name. `any_event = ev.f or ev.q3 or ev.fo`; `min_short = minutes < 0.8 × min10` (false without a baseline).

| `pm_tag` | Rule, first match wins |
|---|---|
| `unmatched` | no player-game row |
| `hit` | leg hit |
| `no_side_miss` | missed NO leg (foul trouble cannot explain a ceiling that was passed) |
| `foul_trouble` | missed YES leg, `any_event` and `min_short` |
| `foul_event_no_minutes_loss` | missed YES leg, `any_event`, minutes held |
| `minutes_short_no_foul` | missed YES leg, `min_short`, no event |
| `other_miss` | everything else |

## 3. The prototype

Files (all under `research/claude_architect/reports/CLA-236_scripts/`; the README there has every command and filter):

| File | Role | Ran? |
|---|---|---|
| `stage_a_foul_states.jq` | summaries → player-game foul states | inline, yes |
| `stage_b_asof.jq` | history + targets + prior table → as-of features | inline, yes |
| `stage_c_shadow.jq` | targets → shadow rows | inline, yes |
| `stage_d_postmortem.jq` | as-of rows + graded legs → tags | inline, yes |
| `foul_trouble_rate.py` | port of the four stages, `validate_shadow_row`, `load_shadow`, `audit_note`, `live_foul_state`, `--selftest` | **no** |
| `test_foul_trouble_rate.py` | 35 unittest methods against the jq goldens | **no** |
| `tests/` | fixtures, goldens, `assertions.jq`, `gen_fixture_rows.jq` | inline, yes |

Daily shadow run, in order:

```
1. stage A over data/raw/nba_v2/summary/*.json            -> stage_a_pg.jsonl
2. target builder: scoreboard + forecast for the slate     -> targets_<slate>.jsonl
3. stage B over stage A rows + targets + prior_2025_26     -> stage_b_asof.jsonl
4. stage C over stage B targets; validate every row        -> shadow_nba09_<slate>.jsonl
5. after grading: stage D over stage B rows + graded legs  -> postmortem_nba09_<range>.jsonl
```

Core logic in pseudocode:

```
for each player, games in tip order:
    emit features from the running state            # before the game is added
    if the row is a played game: add it to the state  # targets never are
ftr      = (foul_trouble_games + 10 * p0) / (n + 10)
p0       = (prior_events + 20 * 0.0910) / (prior_games + 20)
p_ft     = clip(a0 + b * ftr, 0.02, 0.40)           # a0, b from earlier slates only
shadow row: prob_adjustment = 0, shadow_only = true, leak_ok = (latest history tip < this tip)
refuse to write the file if any row fails validate_shadow_row
```

Port details that matter for equality with jq: sums are a plain left fold (Python 3.12+ `sum` compensates floating-point error, jq `add` does not); rounding to four places is half away from zero (Python `round` is banker's rounding).

## 4. Unit tests

### 4.1 Fixtures

- `fixture_summary.json`: one synthetic game, 30 plays, ten box lines. One play per branch: ten of the eleven counted foul types (no Flagrant 2; the Python tests cover it by type name); the turnover duplicate; three technical types; a double personal and a double technical; a foul at the Q1 horn; an overtime foul with a sub-minute clock; a did-not-play line; a zero-minute line; a team rebound.
- `fixture_summary_live.json`: an unfinished game (must produce nothing).
- `fixture_stage_a_rows.jsonl`: 26 synthetic games, 30 players, 728 rows from a deterministic generator (`gen_fixture_rows.jq`), with gaps for deep-bench players.
- `fixture_targets.jsonl`: nine targets: a foul-prone centre with a prior season; a low-foul guard; a player listed Out; a deep-bench player; a traded player; a player with no history; a target at the tip of an existing game; a target nine days after the last game.
- `fixture_pm.jsonl`: five player-games and eight legs, one per tag, including a name that differs only in punctuation.

### 4.2 Assertions executed against the jq pipeline [V]

40 of 40 pass. By stage:

| Stage | Assertions | Examples |
|---|---:|---|
| A | 13 | two fouls in Q1 → trigger at 420 s, out at 450 s, 630 s on the bench; a foul at 0.0 of Q1 is a Q1 foul (trigger 720); third foul with no substitution → `o120` false, bench null; 4 by Q3 and a foul-out are not the catalog event; overtime foul lands in the OT slot; technicals and the turnover duplicate excluded; unfinished game, did-not-play and zero-minute lines dropped |
| B | 14 | prior-season shrinkage equals the hand value (`p0` 0.17275, `ftr` 9.7275 / 36); a no-history player gets `ftr = p0 = 0.091`; a target at a game's tip equals that game's own row; history count equals the index of the game; no row's last-seen tip is at or after its own; both fit paths (fallback at 410 rows, fitted at 578); league sums use earlier slates only |
| C | 7 | nine rows, all `shadow_only`, `prob_adjustment = 0`, consumers `ignore`; status and each flag on the row built for it; leak guard; four-place rounding; 30 keys and 16 feature keys; no rate flag under 8 games |
| D | 6 | the eight tags in order; punctuation-insensitive name match; `min_short` false without a baseline; flag needs 8 games; unmatched rows carry no realised fields |

Negative control [V]: with four goldens altered (a trigger second, a foul-trouble count, a tag, one `prob_adjustment`), the five assertions that cover them fail and an untouched control passes. The assertions are not vacuous.

### 4.3 Python tests (not executed)

`test_foul_trouble_rate.py` has 35 methods in six classes. Four compare whole stage outputs with the jq goldens; the rest restate the hand-checked cases above, check the validator against six kinds of tampering, and (when the real files are present) re-derive all 8,002 stage B rows and all 424 shadow rows. First command to run where Python is available:

```
python3 research/claude_architect/reports/CLA-236_scripts/foul_trouble_rate.py --selftest research/claude_architect/reports/CLA-236_scripts/tests
```

Until that prints five `true` values, treat the port as unverified.

## 5. Shadow-output schema

### 5.1 `cla236.nba09.v1` — one row per player per scheduled game

Written once per slate after the forecast build. Status names and the housekeeping flags (`LISTED_OUT`, `POS_DEFAULTED`, `TEAM_CHANGED`, `STALE_PLAYER_WINDOW`, `STALE_OPP_WINDOW`) match the sibling rebound feed `cla229.nba02.v1`, so one reader can handle both. I did not check the other sibling schemas.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `feed`, `sport` | string | `cla236.nba09.v1`, `NBA-09`, `NBA` |
| `shadow_only` | bool | always `true` |
| `slate`, `game_id`, `tip_utc` | string | slate date (tip − 10 h), ESPN event id, tip |
| `asof_utc` | string | forecast build time the targets came from |
| `source_max_game_utc`, `leak_ok` | string, bool | latest tip among all history used; `true` only if it is before `tip_utc` |
| `team`, `opp`, `home_away`, `player_id`, `player`, `name_key`, `pos` | string | join keys: ESPN athlete id, and letters-only lower-case name |
| `inj_status`, `proj_min` | string, number | copied from the forecast |
| `status` | enum | `OK`, `OK_STALE`, `THIN_SAMPLE`, `NO_HISTORY` |
| `flags` | string[] | section 2.3 |
| `p_ft_tonight` | number | probability of a foul-trouble game, 0.02 to 0.40 |
| `prob_adjustment` | number | always `0`; the validator rejects anything else |
| `features` | object, 16 keys | `n_games`, `min10`, `start_rate10`, `pf36`, `ftr`, `ftr_league_prior`, `ft_games`, `ft_last10`, `p5_rate`, `bench_cost_min`, `bench_cost_n`, `trigger_games`, `pull_rate`, `prior_season_games`, `prior_rate`, `days_since_last` |
| `team_ctx`, `opp_ctx` | object | `n`, `pf_pg`, `fd_pg`, `fta_pg`; `opp_ctx` adds `draw_idx`, `days_since_last` |
| `game_whistle_idx` | number | expected fouls in the game minus the league norm |
| `league`, `fit` | object | league rates and the fitted line used, for audit |
| `consumer` | object | `parlay_builder: ignore`, `dabble_builder: ignore`, `prebet_audit: log`, `postmortem: tag` |

A real row from tonight's file [V], shortened:

```json
{"schema":"cla236.nba09.v1","feed":"NBA-09","sport":"NBA","shadow_only":true,"slate":"2026-12-27","game_id":"401910200",
 "tip_utc":"2026-12-27T23:00Z","asof_utc":"2026-12-27T08:01:08.753852+00:00","source_max_game_utc":"2026-12-22T00:00Z","leak_ok":true,
 "team":"SAC","opp":"UTAH","player_id":"3155942","player":"Domantas Sabonis","name_key":"domantassabonis","pos":"F",
 "inj_status":"Not listed","proj_min":29.9744,"status":"OK_STALE",
 "flags":["FT_HI","PF36_HI","P5_HI","LEASH_SHORT","BENCH_COST_HI","OPP_DRAW_HI","WHISTLE_HI","STALE_PLAYER_WINDOW","STALE_OPP_WINDOW"],
 "p_ft_tonight":0.2267,"prob_adjustment":0,
 "features":{"n_games":20,"min10":29.1,"pf36":3.6708,"ftr":0.2916,"ft_games":7,"ft_last10":4,"bench_cost_min":-3.6497,"trigger_games":7,"pull_rate":0.9344,"days_since_last":5.9583},
 "opp_ctx":{"n":24,"fd_pg":23.2083,"draw_idx":1.738},"game_whistle_idx":1.6426,"fit":{"n":4203,"a0":0.0398,"b":0.641},
 "consumer":{"parlay_builder":"ignore","dabble_builder":"ignore","prebet_audit":"log","postmortem":"tag"}}
```

Tonight's file [V]: 424 rows, 12 games, no leak failures. Status: OK 18, OK_STALE 305, THIN_SAMPLE 69, NO_HISTORY 32. `p_ft_tonight` runs from 0.045 to 0.301, mean 0.101. Most rows are stale because no summaries exist for four of the last five slates.

### 5.2 `cla236.nba09.pm.v1` — one row per graded leg

`schema, ticker, slate, game_id, player_id, player, market, threshold, side, ask, hit, matched`, then realised checkpoints `pf_q1, pf_h1, pf_q3, pf_final, pbp_matches_box, ev_ft, ev_q3_4, fouled_out, trigger_sec, out_within_120s, bench_sec_h1_ub, min, min10, min_short`, the pre-game values `pre_p_ft, pre_ftr, pre_flag_ft_hi`, and `pm_tag`. Unmatched rows stop at `matched: false, pm_tag: "unmatched"`.

A real row [V]: Domantas Sabonis, Dec 13, assists 2+ YES at 95¢, missed. Three fouls by half (trigger at 1,296 s, out within 120 s), six by the end, 19 minutes against a 31.5 baseline; pre-game `p_ft` 0.199, flagged. Tag `foul_trouble`.

### 5.3 How each consumer reads it

| Consumer | Reads | Does | Must not |
|---|---|---|---|
| Parlay builder | nothing for selection (`consumer.parlay_builder = "ignore"`) | may copy `status`, `flags`, `p_ft_tonight` into its leg log | change a probability, drop a leg, relax `*PROT` on a YES player prop, or disable Protected Picks |
| Dabble 16-leg builder | nothing for selection | may log the same three fields per leg | change a rank or leave the slip at anything but 16 legs |
| Pre-bet audit | `load_shadow`, then `audit_note(row)` per player leg | writes one log line; a missing or invalid row logs "no shadow row" | veto or warn |
| Loss autopsy | `cla236.nba09.pm.v1` joined on `ticker` | attaches `pm_tag` and the checkpoints to the leg's record | count `foul_trouble` as a model fault |

If a flag is ever promoted (section 8), the only permitted action is to **replace the flagged player with a different player** in the same leg class. It may never move to a tighter rung, and if the safer ceiling rung is at its exposure cap the builder switches player. A Dabble swap keeps the slip at 16 legs.

`live_foul_state` in the port returns a label (`TWO_IN_Q1`, `THREE_BY_HALF`, `FOUR_BY_HALF`, `FOUR_BY_Q3`, `FIVE_FOULS`, `FOULED_OUT`) for the in-game board. Section 6.3 shows why it is a label and not a rule.

## 6. Walk-forward backtest

Every feature below is the as-of value from stage B. Standard errors are clustered on slate date (player-games) or leg date (legs) unless stated.

### 6.1 Parity with CLA-146 [V]

CLA-146 built its table from five other reports' extracts; stage A and B here start from the raw summaries. On the 5,221 played rows both hold:

| Quantity | Agreement |
|---|---|
| Foul-trouble event | 5,221 of 5,221 |
| Earlier-games count | 5,221 of 5,221 |
| Fouls per 36, minutes baseline | 5,221 of 5,221 (largest gap 9e-16) |
| Shrunk rate `ftr` | largest gap 7.2e-6 (this build rounds the league constant to 0.0910) |
| Fouls by period | 5,214 of 5,221 |
| Trigger second / pulled within 120 s | 5,220 / 5,221 |

### 6.2 Does the feed predict tonight's event? Yes [V]

Test rows: played games with 5+ earlier games on slates where the fitted line exists (Nov 5 to Dec 25, 34 slates). The line and every league value come from earlier slates.

| Group | n | Event rate | Brier, league rate | Brier, `ftr` | Brier, `p_ft` | `p_ft` − league (SE) |
|---|---:|---:|---:|---:|---:|---:|
| All | 4,460 | 10.4% | 0.0931 | 0.0916 | 0.0911 | −0.0020 (0.0004) |
| Rotation (`min10 ≥ 20`) | 2,734 | 11.3% | 0.1006 | 0.0989 | 0.0983 | −0.0023 (0.0006) |
| Stars (`min10 ≥ 28`, start rate ≥ 0.7) | 1,349 | 11.4% | 0.1013 | 0.0997 | 0.0991 | −0.0022 (0.0008) |
| Centres (`min10 ≥ 20`) | 334 | 13.2% | 0.1152 | 0.1171 | 0.1147 | −0.0005 (0.0021) |

Log loss, all rows: 0.3237 against 0.3335.

Calibration, all rows:

| `p_ft` bucket | n | Mean predicted | Observed |
|---|---:|---:|---:|
| under 0.07 | 927 | 6.0% | 5.3% |
| 0.07–0.10 | 1,401 | 8.5% | 8.6% |
| 0.10–0.13 | 995 | 11.3% | 9.7% |
| 0.13–0.17 | 649 | 14.7% | 14.8% |
| 0.17–0.22 | 388 | 19.1% | 20.1% |
| 0.22 and up | 100 | 24.0% | 22.0% |

By chronological quarter of the test slates, `p_ft` beats the league rate in all four:

| Block | n | Brier `p_ft` | Brier league | Observed at `p_ft ≥ 0.17` (predicted) | Observed at `p_ft < 0.07` (predicted) |
|---|---:|---:|---:|---|---|
| Nov 5–13 | 1,215 | 0.0889 | 0.0904 | 19.5% (20.0%), n 128 | 4.9% (6.4%), n 123 |
| Nov 14–Dec 4 | 993 | 0.0865 | 0.0890 | 22.4% (20.5%), n 125 | 5.3% (6.1%), n 189 |
| Dec 5–14 | 1,103 | 0.0902 | 0.0920 | 18.0% (19.6%), n 111 | 5.0% (6.0%), n 298 |
| Dec 15–25 | 1,149 | 0.0981 | 0.1004 | 21.8% (20.4%), n 124 | 5.7% (5.7%), n 317 |

`FT_HI` players had the event in 18.6% of 926 games; `FT_LO` players in 7.5% of 1,713. For centres the feed adds nothing beyond the league rate. Above 0.20 it over-predicts slightly (22.4% predicted, 19.3% observed, n 212).

The pull-rate feature also persists. Among regular starters with 3+ earlier triggers, `LEASH_SHORT` players were pulled within 120 seconds in 41 of 47 trigger games (87%), the others in 25 of 37 (68%). That gap is about 2.2 unclustered standard errors on 84 games; treat it as a lead.

### 6.3 What an event costs, and why prediction does not carry over [V]

Regular starters (`min10 ≥ 24`, started tonight, start rate ≥ 0.7; 1,977 player-games).

| Realised state | n | Minutes | Minutes − baseline | Under 80% of baseline | Points | Rebounds | Assists |
|---|---:|---:|---:|---:|---:|---:|---:|
| No event | 1,646 | 31.4 | +0.3 | 10.3% | 17.3 | 5.7 | 4.1 |
| 2 fouls in Q1 | 132 | 29.4 | −1.3 | 15.2% | 15.0 | 5.3 | 3.5 |
| 3 by half (not 2 in Q1) | 104 | 29.1 | −1.4 | 14.4% | 14.8 | 5.5 | 3.1 |
| 4 through Q3 only | 78 | 30.5 | −0.1 | 14.1% | 14.4 | 5.4 | 3.9 |
| Fouled out | 34 | 29.8 | −0.8 | 14.7% | 14.6 | 6.0 | 3.3 |

The points and assists columns mix players of different quality, so read the minutes columns as the effect. An event costs about 1.6 minutes relative to a no-event game.

By fouls at halftime, the same starters:

| Fouls at half | n | Minutes − baseline | Second-half points | Second-half rebounds |
|---|---:|---:|---:|---:|
| 0 | 646 | +0.4 | 8.5 | 2.8 |
| 1 | 739 | +0.1 | 8.7 | 2.6 |
| 2 | 435 | +0.4 | 7.8 | 2.8 |
| 3 | 148 | −1.7 | 7.7 | 2.8 |
| 4+ | 9 | −4.6 | 6.6 | 1.7 |

Three fouls at the half leaves second-half rebounds unchanged and second-half points within the range of the other rows. Only four or more matters, and that is 9 games in 1,977. So an in-game foul label is not a basis for a live rule.

By the pre-game flag (starters with 8+ games):

| Flag | n | Minutes − baseline | Under 80% of baseline |
|---|---:|---:|---:|
| `FT_HI` | 504 | +0.25 | 9.7% |
| middle | 551 | −0.02 | 12.7% |
| `FT_LO` | 541 | +0.14 | 9.1% |

Flagged starters lose no minutes relative to their own baseline. The baseline already contains their foul-trouble games.

**Size of the possible effect.** On real 90¢+ YES legs a realised event moved hit rate from 91.9% to 89.2% (section 6.9). The flag raises the event rate by about 10 points (18.6% against 8.2% for everyone else). Expected gap from this channel: `0.10 × 2.7 ≈ 0.3` points, or about $0.29 per $100 staked on a 92¢ leg. For rebounds floors the realised gap is 7.0 points on 43 legs, giving about 0.7 points ($0.76 per $100). Both are far inside the noise of any test available today.

### 6.4 Real Kalshi legs at 90¢+ against the ask [V]

Of 13,215 legs, 10,685 join a player-game (15 dates). Filter: joined, ask ≥ 0.90, ask − bid < 0.05, player has 8+ earlier games. That leaves 804 YES legs (hit 91.8%, mean ask 92.4%) and 2,161 NO legs (hit 93.3%, ask 93.7%). "Diff" is flagged minus unflagged `hit − ask`.

YES legs (floors):

| Flag | Flagged n | Hit | Ask | Rest n | Hit | Ask | Diff (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `FT_HI` | 207 | 93.7% | 92.6% | 597 | 91.1% | 92.4% | +2.4 (2.3) |
| `PF36_HI` | 152 | 93.4% | 92.3% | 652 | 91.4% | 92.5% | +2.2 (2.2) |
| `BIG_FT_HI` | 34 | 97.1% | 92.1% | 770 | 91.6% | 92.4% | +5.9 (2.9) |
| `P5_HI` | 202 | 93.6% | 92.3% | 602 | 91.2% | 92.5% | +2.6 (2.5) |
| `LEASH_SHORT` | 126 | 92.1% | 92.5% | 678 | 91.7% | 92.4% | +0.2 (2.0) |
| `OPP_DRAW_HI` | 171 | 89.5% | 92.4% | 633 | 92.4% | 92.4% | −2.9 (2.0) |
| `p_ft ≥ 0.17` | 116 | 94.0% | 92.8% | 688 | 91.4% | 92.4% | +2.1 (2.3) |

NO legs (ceilings):

| Flag | Flagged n | Hit | Ask | Rest n | Hit | Ask | Diff (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `FT_HI` | 568 | 92.8% | 93.8% | 1,593 | 93.5% | 93.7% | −0.8 (1.3) |
| `PF36_HI` | 616 | 92.5% | 93.9% | 1,545 | 93.6% | 93.7% | −1.3 (0.9) |
| `BIG_FT_HI` | 111 | 90.1% | 94.0% | 2,050 | 93.5% | 93.7% | −3.7 (2.4) |
| `P5_HI` | 394 | 91.6% | 93.5% | 1,767 | 93.7% | 93.8% | −1.7 (1.5) |
| `LEASH_SHORT` | 293 | 92.8% | 93.8% | 1,868 | 93.4% | 93.7% | −0.6 (0.9) |
| `OPP_DRAW_HI` | 514 | 93.8% | 94.0% | 1,647 | 93.1% | 93.7% | +0.3 (1.4) |
| `p_ft ≥ 0.17` | 266 | 93.2% | 93.6% | 1,895 | 93.3% | 93.8% | +0.1 (1.2) |

By market, the cells a veto would care about:

| Cell | Flagged n | Hit (ask) | Rest n | Hit (ask) | Diff (SE) |
|---|---:|---|---:|---|---:|
| YES rebounds, `FT_HI` | 100 | 95.0% (92.6%) | 225 | 90.7% (92.3%) | +4.1 (3.3) |
| YES points, `FT_HI` | 29 | 89.7% (91.9%) | 101 | 88.1% (91.6%) | +1.3 (8.0) |
| YES assists, `FT_HI` | 46 | 89.1% (93.8%) | 176 | 93.2% (93.5%) | −4.4 (4.3) |
| YES rebounds, `OPP_DRAW_HI` | 73 | 87.7% (92.4%) | 252 | 93.3% (92.4%) | −5.6 (3.7) |
| YES points, `OPP_DRAW_HI` | 26 | 80.8% (91.7%) | 104 | 90.4% (91.7%) | −9.7 (7.2) |
| NO rebounds, `FT_HI` | 120 | 91.7% (93.9%) | 394 | 94.7% (93.9%) | −3.0 (2.6) |
| NO points, `FT_HI` | 159 | 93.7% (93.5%) | 381 | 91.9% (93.2%) | +1.6 (2.3) |

Reading:

- **No veto.** The four player-level foul flags all point the wrong way for a YES veto: flagged floors hit more often, by 2 to 6 points. The largest (`BIG_FT_HI`, 34 legs, 2.0 standard errors) would be a reason to *keep* those legs if it were real; I read it as noise.
- **No ceiling edge.** Flagged NO legs hit 1 to 4 points less often, the opposite of "foul trouble caps the ceiling". None reaches two standard errors.
- **One lead, not a finding.** YES floors against opponents that draw many fouls hit 2.9 points less often (1.5 standard errors), concentrated in rebounds and points. With 14 contrasts on this page, one at 1.5 is expected by chance. It is logged in shadow and listed in section 8.

### 6.5 Does a rule built only from earlier dates beat the ask? No [V]

For each leg date the rule shifts the ask of flagged legs by the log-odds gap seen on flagged legs of earlier dates (zero until 20 exist).

| Rule | Legs | Flagged, rule live | Brier, ask | Brier, rule | Difference (SE) |
|---|---:|---:|---:|---:|---:|
| YES, `FT_HI` | 804 | 177 | 0.07499 | 0.07511 | +0.00012 (0.00005) |
| YES, `PF36_HI` | 804 | 130 | 0.07499 | 0.07511 | +0.00012 (0.00014) |
| YES, `P5_HI` | 804 | 177 | 0.07499 | 0.07548 | +0.00048 (0.00019) |
| NO, `FT_HI` | 2,161 | 541 | 0.06205 | 0.06234 | +0.00029 (0.00016) |
| NO, `PF36_HI` | 2,161 | 585 | 0.06205 | 0.06222 | +0.00017 (0.00025) |
| YES rebounds, `FT_HI` | 325 | 80 | 0.07311 | 0.07338 | +0.00027 (0.00050) |

All six are worse than the ask alone. The shift learned on early dates had the wrong sign for the later ones.

### 6.6 Placed `*PROT` YES legs [V]

Of 371 graded protected legs, 217 join (Dec 21 and Dec 25 only). At ask ≥ 0.90: 88 legs, hit 86.4% against a mean ask of 92.7%.

| Group | n | Hit | Ask |
|---|---:|---:|---:|
| `FT_HI` | 22 | 95.5% | 92.5% |
| Other players with 8+ games | 63 | 85.7% | 92.8% |
| `OPP_DRAW_HI` | 12 | 91.7% | 93.4% |
| Not `OPP_DRAW_HI` | 76 | 85.5% | 92.6% |
| Realised event | 12 | 83.3% | 92.3% |
| No event | 76 | 86.8% | 92.8% |

Two dates and 22 flagged legs settle nothing, but the direction again argues against a veto. The opponent-draw lead from 6.4 does not appear here.

### 6.7 Dabble legs [V]

476 graded NBA legs; 344 join over 23 dates; 184 have 8+ earlier games.

| Side | `FT_HI` n | Hit (model p) | Rest n | Hit (model p) |
|---|---:|---|---:|---|
| More | 12 | 58.3% (55.0%) | 56 | 62.5% (57.5%) |
| Less | 31 | 51.6% (62.8%) | 85 | 60.0% (62.0%) |

Too few legs to read. Nothing here supports changing a rank on a 16-leg slip.

### 6.8 Tail-total boosters [V]

The game whistle index (as-of, relative to the league) against CLA-085's walk-forward tail legs, 147 games, clustered on game. "Diff" is flagged minus unflagged `outcome − model p`.

| Family | High whistle (≥ +1.5), 156 legs: diff (SE) | Low whistle (≤ −1.5), 92 legs: diff (SE) |
|---|---:|---:|
| YES over | −1.7 (3.6) | −1.9 (4.5) |
| NO over | +1.3 (2.8) | +3.6 (2.7) |
| NO favourite | +3.8 (3.2) | +4.2 (2.4) |
| NO underdog | +0.1 (3.8) | +2.9 (2.7) |

No family moves with the whistle index in a consistent direction. The boosters should not read this feed.

### 6.9 What a realised event did to real legs [V]

Narrow 90¢+ legs with a minutes baseline: 819 YES, 2,207 NO.

| Side | Realised event | n | Hit | Ask |
|---|---|---:|---:|---:|
| YES | any event | 111 | 89.2% | 92.2% |
| YES | none | 708 | 91.9% | 92.5% |
| NO | any event | 334 | 95.2% | 93.7% |
| NO | none | 1,873 | 92.9% | 93.7% |

YES by market, catalog event against none: rebounds 86.0% (n 43) against 93.0% (n 287); points 84.6% (13) against 88.4% (121); assists 93.3% (15) against 91.5% (213); threes 100% (12) against 93.0% (115).

### 6.10 Forward day: Dec 26 legs, unseen by any earlier test [V]

This is the only evidence in the report that CLA-146 did not have. `data/real_kalshi_combos.jsonl` holds graded legs of tickets placed for the Dec 26 slate. No Dec 26 game is in the history, so every feature below predates every one of these games (latest history tip used: Dec 22, 03:30 UTC; no leak failures).

- 328 unique graded NBA player legs; 265 match one player and one of 8 games; 248 have 8+ earlier games and an ask.
- The ask is the median `side_ask` over the tickets holding the leg. There is no bid, so no quote-width filter, and no placement time, so some may have been placed in play. These are legs the production builder chose, not the whole board.
- One date. Standard errors are clustered on player (58 players at 90¢+).

YES legs at ask ≥ 0.90: 94 legs, hit 92.6%, mean ask 94.7%.

| Flag | Flagged n | Hit | Ask | Rest n | Hit | Ask | Diff (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `FT_HI` | 21 | 95.2% | 95.0% | 73 | 91.8% | 94.6% | +3.0 (5.7) |
| `PF36_HI` | 19 | 89.5% | 94.9% | 75 | 93.3% | 94.7% | −4.2 (7.2) |
| `P5_HI` | 22 | 95.5% | 94.5% | 72 | 91.7% | 94.8% | +4.1 (5.7) |
| `LEASH_SHORT` | 12 | 100% | 95.3% | 82 | 91.5% | 94.6% | +7.8 (3.5) |
| `OPP_DRAW_HI` | 32 | 93.8% | 95.4% | 62 | 91.9% | 94.3% | +0.7 (5.8) |

Other cuts:

| Cut | Flag | Flagged n | Hit (ask) | Rest n | Hit (ask) | Diff (SE) |
|---|---|---:|---|---:|---|---:|
| Protected YES, ask ≥ 0.90 (88 legs) | `FT_HI` | 19 | 94.7% (95.3%) | 69 | 91.3% (94.7%) | +2.8 (6.1) |
| Protected YES, ask ≥ 0.90 | `OPP_DRAW_HI` | 30 | 93.3% (95.6%) | 58 | 91.4% (94.4%) | +0.8 (6.1) |
| All YES asks (170 legs) | `FT_HI` | 35 | 91.4% (90.7%) | 135 | 85.2% (89.6%) | +5.1 (6.2) |
| All YES asks | `OPP_DRAW_HI` | 50 | 94.0% (91.1%) | 120 | 83.3% (89.3%) | +8.9 (5.6) |
| All NO asks (78 legs) | `FT_HI` | 26 | 80.8% (85.3%) | 52 | 88.5% (84.0%) | −9.0 (8.7) |

All 23 NO legs at 90¢+ hit, so that cell says nothing.

Reading: on unseen legs the foul-prone floors again hit at least as often as the rest (+3.0 points), the third sample in a row with that sign (6.4, 6.6, here). The opponent-draw lead from 6.4 (−2.9) did not repeat: +0.7 at 90¢+ and +8.9 across all asks. One date cannot confirm or kill anything, but nothing here argues for a veto.

Files: `fwd26_raw.jsonl` (ticket-legs), `fwd26_legs.jsonl` (328 unique legs with player and game), `fwd26_targets.jsonl`, `fwd26_asof.jsonl` (81 players' as-of rows).

### 6.11 Post-mortem tagger on the real misses [V]

Tags on the 69 missed YES legs of section 6.9 (Dec 3–25, narrow 90¢+):

| Tag | Legs |
|---|---:|
| `foul_trouble` | 3 |
| `foul_event_no_minutes_loss` | 9 |
| `minutes_short_no_foul` | 20 |
| `other_miss` | 37 |

Twelve of 69 misses came with an event. At the no-event miss rate (8.1%) the 111 event legs would have produced about 9, so roughly 3 misses in 15 dates are attributable to fouls. Minutes shortfalls without any foul event account for 20: nearly seven times the `foul_trouble` count.

Across all quote widths the saved file holds 328 missed 90¢+ legs: 82 matched YES misses (3 `foul_trouble`, 10 `foul_event_no_minutes_loss`, 23 `minutes_short_no_foul`, 46 `other_miss`), 175 NO-side misses and 71 unmatched. One of the three `foul_trouble` tags (a reserve who played 3 minutes with 2 fouls) may be an injury exit; the tag describes, it does not diagnose.

## 7. What this means for each priority

| Priority | Result | Action |
|---|---|---|
| Protected star floors | Flagged stars have the event 18% of the time against 6% for low-rate stars, yet flagged 90¢+ floors hit 93.7% against 91.1% | No veto, no haircut. `*PROT` stays mandatory on every YES player prop |
| Right-tail breakouts (NO ceilings) | Flagged NO legs hit 0.8 points less (SE 1.3); a realised event helps a NO leg by 2.3 points but cannot be predicted well enough to matter (about 0.2 points) | No ceiling preference from this feed |
| Tail-total and spread boosters | Whistle index null in all four families | Boosters do not read it |
| Dabble 16-leg accuracy | 43 flagged legs, no pattern | No rank change; slips stay at 16 legs |
| Combo multiplier efficiency | The feed adds or removes no leg, so no multiplier changes | None |
| Pre-bet and post-mortem audit | One log line per leg; a tag that separates foul misses (3) from plain minutes misses (20) | **Ship in shadow** |

## 8. Promotion criteria

Nothing is promoted today. A flag may move from `ignore` to a player-swap rule only if all of these hold on legs dated after 2026-12-27:

1. At least 60 new leg dates and at least 1,000 flagged narrow 90¢+ legs on the side in question. The YES `FT_HI` contrast has a standard error of 2.3 points on 207 flagged legs; a 2-point effect needs about 1,100 flagged and 3,200 unflagged legs, roughly 80 dates at the current 54 narrow YES legs a date.
2. Flagged minus unflagged `hit − ask` at least 2.0 points in the direction of the rule, at least 2.5 date-clustered standard errors from zero.
3. The same sign in each chronological half and in at least two of the four markets.
4. The expanding rule of section 6.5 lowers Brier against `min(model, mid)` (the anchor CLA-184 found to hold), not just against the ask.
5. A continuous control for projected minutes and the spread leaves the effect above 1.5 standard errors (CLA-069 saw a tercile contrast fall from 5 to 1.5 that way).
6. The Python port has passed its self-test and unittest file, and stage C has written a valid file on at least 20 consecutive slates with fewer than 10% of rows `OK_STALE`.

Pre-registered candidates, so that only these are tested: `OPP_DRAW_HI` against YES rebounds and points floors (direction: fewer hits); `BIG_FT_HI` against NO legs (direction: fewer hits). The first already failed to repeat on the Dec 26 forward day (section 6.10), so it starts from a weak position. Kill rule: if after 60 dates neither reaches 1.5 standard errors, close NBA-09 as a pre-game input for good and keep only stage A and stage D.

## 9. Tickets

| ID | Size | Work | Done when |
|---|---|---|---|
| T1 | S | Run `--selftest` and the unittest file where Python is allowed; fix any mismatch in the port, never in the goldens | five `true` values; 35 tests pass |
| T2 | S | Backfill ESPN summaries for the missing slates (Dec 22, 23, 24, 26) | stage A row count rises; fewer than 10% of shadow rows stale |
| T3 | S | Daily shadow job after the forecast build: stages A–C into a shadow folder, validator on | 20 consecutive valid files |
| T4 | S | Pre-bet audit writes `audit_note` per NBA player leg | log line present; no decision changed |
| T5 | S | Loss autopsy joins `cla236.nba09.pm.v1` on `ticker` and stores `pm_tag` | tags on every graded NBA player-leg miss |
| T6 | M | Separate brief: NCAAB twin from `data/cbb/summaries` (five-foul limit, two-foul first-half benching) | its own walk-forward report |
| T7 | S | Re-run sections 6.4–6.5 at 60 new leg dates under the criteria of section 8 | promote, or close |

## 10. Limitations and traps

- One season, 34 test slates, 15 leg dates, plus one forward day of placed legs with no bid and no placement time.
- The Python port and its tests have not run. The `.jq` files were not run as files.
- Twenty-one flag contrasts are reported in section 6.4. The largest are in the direction opposite to a veto; the one in the veto direction is 1.5 standard errors.
- The pull-rate comparison in 6.2 is not cluster-adjusted and rests on 84 trigger games.
- Play-by-play misses 1.4% of box fouls; 2.7% of rows have a period vector that does not sum to the box. Events that depend on one early foul can be missed on those rows.
- Bench seconds are an upper bound, and a benching that starts at a period break is invisible.
- Today's shadow file is mostly stale (353 of 424 player windows older than four days).
- Traps met while building, all recorded in the scripts README: the leg panel's key is `ticker`, not `tk`; a fixed whistle cut flags nothing late in the season; a foul at 0.0 of Q1 has the elapsed time of Q2's first second; the offensive-foul turnover play double counts.

## 11. Files

`research/claude_architect/reports/CLA-236_scripts/`:

- Programs: `stage_a_foul_states.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq`, `stage_d_postmortem.jq`, `foul_trouble_rate.py` (not run), `test_foul_trouble_rate.py` (not run).
- Outputs: `stage_a_pg.jsonl` (7,578), `prior_2025_26.jsonl` (592), `targets_2026-12-27.jsonl` (424), `stage_b_asof.jsonl` (8,002), `shadow_nba09_2026-12-27.jsonl` (424), `postmortem_nba09_misses_dec03_dec25.jsonl` (328), `legs236.jsonl` (13,215), and the forward-day files `fwd26_raw.jsonl`, `fwd26_legs.jsonl` (328), `fwd26_targets.jsonl`, `fwd26_asof.jsonl`.
- Tests: `tests/fixture_*.json[l]`, `tests/out_stage_{a,b,c,d}.jsonl`, `tests/assertions.jq`, `tests/gen_fixture_rows.jq`.
- `README.md`: field guides, run order, golden values, scoring helpers and the filter behind every table in section 6.
