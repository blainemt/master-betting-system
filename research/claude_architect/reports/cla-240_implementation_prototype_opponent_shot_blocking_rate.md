# CLA-240 — Implementation prototype: opponent shot-blocking rate (NHL-02)

Claude Architect, Worker 6. Written 2026-12-27, 7:20 AM PT.

**Status:** research / shadow prototype. No production file was edited, no database was opened, no bet or RFQ was placed, nothing was committed or pushed. Stake change proposed: **$0.00**.

Prototype folder: `research/claude_architect/reports/CLA-240_scripts/` (called `S/` below). Its `README.md` has the file table, run commands and golden values.

## 1. Verdict

**The prototype works and wrote today's shadow file. It should run as a log-only feed. Nothing in it should change a leg, a rung, a price or a stake, and the first forward data argues against both rules it was built to watch.**

1. **What was built.** Three jq stages turn NHL play-by-play into (A) shot-attempt and block counts per game and per skater, (B) strictly-prior opponent block features for every team and date, and (C) shadow rows under schema `cla240.nhl02.v1`. Today's file, `S/shadow_nhl02_2026-12-27.jsonl`, has 323 player rows for the 7 games of the December 27 slate. A Python port and a unittest file sit beside it.
2. **What ran and what did not.** The jq stages ran, on real data and on fixtures (36 of 36 assertions pass). Python is refused in this runner, so `opp_block_rate.py` and its tests were **written but not executed**. Run its `--selftest` in a Python session before anything depends on it (ticket T1).
3. **It reproduces the earlier study exactly.** Stage A matches CLA-150's game table on 600 of 600 games and stage B matches its as-of sums on 1,200 of 1,200 defence-games (index difference 0).
4. **One real improvement to the feature.** The block index over-states differences between teams at the shrinkage CLA-150 used (calibration slope 0.72). Doubling the shrinkage to 1,200 pseudo-attempts gives the best out-of-sample log loss in both halves of the season and a slope of 0.93 to 0.97. The feed carries both versions.
5. **The feature still moves no 90%+ leg.** On 783 replayed production shots floors at 90%+, the tilt changes the Brier score by −0.00002 ± 0.00008. On NO ceilings at 90–97% (n 9,857) by −0.00003 ± 0.00002.
6. **Forward evidence, day one (December 26), went against both shadow items.**
   - S1 (leaky low-block opponent, Kalshi points NO at 90c+): the 19 flagged legs all won at a 92.5c ask. The flagged group had hit 83.2% in the December 3–21 sample that suggested the flag. Since December 16 flagged legs are 52 of 53.
   - S2 (block tilt on the shots pmf): the tilt made the Brier score worse in all six probability bands on 394 graded players (two bands at z = +2.0), and the low-versus-high block gap reversed sign in the three mid and tail bands.
7. **Placed legs show no S1 deficit either.** On 741 placed NHL points, goals and assists NO legs (October 29–December 26), flagged legs hit 91.6% at a 90.3c ask and unflagged legs 91.1% at 89.7c.

| Priority in the brief | Result | Decision |
|---|---|---|
| Protected star floors | NHL has no skater YES class at 90% in any panel (1 YES leg among 742 placed). The feed writes `prot_yes_effect: "none"` | No change |
| Right-tail breakouts | Tilt gains 0.00008 Brier on 19,032 replayed 3–25% shots legs (z −1.7), loses 0.00042 on the forward day (z +2.0). No Kalshi NHL shots market exists | Log only (S2) |
| Tail-total and spread boosters | Not re-tested; CLA-150 found nothing on 324 games and the prototype adds no game-level signal | No change |
| Dabble 16-leg accuracy | 141 graded shots legs: legs that agree with the block lean hit 60.0%, legs that oppose it 64.8% | Log only |
| Combo multiplier efficiency | No leg is re-priced | No change |
| Pre-bet and post-mortem audit | Five fields per NHL leg, plus two forward ledgers with retirement dates (§9) | Build as shadow |

## 2. Scope, standing rules and tools

- Topic: catalog item NHL-02 (`research/discovery/niche_micro_stats_catalog.md:72`). The statistic exists only for hockey among the six core sports. CLA-150 tested a basketball analogue and found nothing, so the prototype is NHL only. Nothing outside NBA, NFL, NHL, NCAAB, NCAAF and MLB was read.
- Protected Picks stay on for every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. The schema has no field that could express a departure from either.
- Exposure-cap rule: when a safer ceiling rung is at its cap, the answer is a different player, never a tighter rung. The only action the schema names for a future promotion of S1 is `switch_to_player_in_other_game`.
- Hit probability and calibration come first. Quote EV ranks nothing here.
- Tools: `python3`, DuckDB and `jq -f` are refused in this runner. Every number comes from single-line inline `jq` programs over JSON files. No parquet file and no SQLite file was opened. Saved outputs are the `res_*` files in `S/`.

## 3. Data and freshness

| Source | Content | Use |
|---|---|---|
| `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 NHL games, Sep 29–Dec 22, full play-by-play | Stage A |
| `data/raw/nhl_box/*.json` | 493 box scores, Oct 16–Dec 26 | Box tier for the 11 games of Dec 26; forward-day grading |
| `data/raw/nhl_v2/schedule/<date>.json`, `data/predictions/nhl_<date>.json` | Slate games; production v3 shots and points pmfs per player | Targets for Dec 26 and Dec 27 |
| `CLA-150_scripts/pl150.jsonl`, `tg150.jsonl`, `gf150.jsonl`, `kl150.jsonl` | Production pmfs with outcomes (Oct 21–Dec 21); the earlier study's game, as-of and Kalshi leg tables | Replay and parity |
| `research/forward_tracker/log.jsonl` | 299 Kalshi `KXNHLPTS` legs for Dec 26, last quote before puck drop | Forward day |
| `CLA-212_scripts/legs_depth.jsonl` | 742 placed NHL points, goals and assists legs at 85–99c | Placed-leg audit |
| `CLA-088_scripts/legs_u.jsonl` | 446 graded Dabble NHL legs, Oct 28–Dec 17 | Dabble |

Limits that matter:

- **One season, one forward day.** Earlier play-by-play is archived off disk. The league was off December 23–25, so December 26 is the only slate after the window CLA-150 analysed.
- **The play-by-play folder is a one-off research pull that ends December 22.** For today's slate the 22 teams that played on December 26 are one game stale on the block sums: 117 of 323 rows carry `OK_STALE`. The box score keeps the shots-allowed index current.
- **No Kalshi NHL shots market** appears in the tracker or the placed ledger. Shots results are model-side or Dabble.
- **Blocked-shot coordinates are the block location,** so a split by shot origin cannot be built. Shooter position stands in.

## 4. Feature definitions

### 4.1 Counting (stage A)

For each game, with shootout plays dropped:

- An attempt is a `shot-on-goal`, `goal`, `missed-shot` or `blocked-shot` event.
- The shooting side is the roster team of `shootingPlayerId` (else `scoringPlayerId`). The event owner is never used. An attempt whose shooter is not on the roster sheet is counted in `unk` and in neither side (0 in 600 real games).
- A `blocked-shot` with `details.reason == "teammate-blocked"` is type `tb`, not an opponent block. It stays in the attempt denominator. There are 1,485 of these among 17,955 blocked events.
- Strength comes from `situationCode` (away goalie, away skaters, home skaters, home goalie): `ot` if either net is empty, else `pp`, `sh` or `ev` from the shooter's side.
- Each attempt is counted under strength, shooter position (F, D, G), even-strength score state before the event (L, T, R) and periods 1–2.
- Per skater: `s`, `m`, `b`, `tb` as a shooter, and `bm`, opponent attempts he blocked (credited only if the blocker is on the roster; 16,466 of 16,470).

Season totals: 32,948 shots on goal, 17,106 misses, 16,470 opponent blocks. League opponent-block share 24.2%.

### 4.2 As-of features (stage B)

All sums come from games on strictly earlier dates. A game enters the state only after every row for its date has been written.

```
b_lg                = league opponent blocks / league attempts faced
opp_block_idx       = ((blocks_T + 600  * b_lg) / (att_faced_T + 600 )) / b_lg     frozen CLA-150 definition
opp_block_idx_cal   = ((blocks_T + 1200 * b_lg) / (att_faced_T + 1200)) / b_lg     calibrated (§8.2)
opp_block_idx_ev    = same on even-strength sums, 500 pseudo-attempts
opp_block_idx_pos   = same on attempts by the player's position: 250 (D) or 400 (F)
opp_block_idx_l10   = same on the defence's last ten games, 300
opp_sog_allowed_idx = ((sog_faced_T + 10 * s_lg) / (games_T + 10)) / s_lg          control; includes box-only games
opp_att_allowed_idx = ((att_faced_T + 10 * a_lg) / (games_T + 10)) / a_lg          play-by-play games only
```

The shots-allowed index is the same construction production already uses (`models/v2/nhl/v3_features.py:53`, `sog_p0_opp_log`). That file has no block term.

Labels and flags, frozen at the cuts CLA-150 learned on player-games before December 3:

```
block_label      = low_block  if opp_block_idx <  0.981
                   high_block if opp_block_idx >= 1.027
                   mid        otherwise
leaky_low_block  = opp_block_idx < 0.981 and opp_sog_allowed_idx >= 1.020          S1
```

A defence needs 10 play-by-play games before it gets a label or a tilt.

### 4.3 Shots tilt (stage C)

With position priors for the blocked and missed shares of a shooter's attempts, (b, m) = (0.2205, 0.2690) for forwards and (0.365, 0.2261) for defencemen:

```
sog_tilt      = (1 - b * opp_block_idx     - m) / (1 - b - m)
sog_tilt_cal  = (1 - b * opp_block_idx_cal - m) / (1 - b - m)
p'(x)         = p(x) * F^x / Z                 p = production shots pmf, strength fixed at 1
sog_lean      = "less" if sog_tilt_cal <= 0.97, "more" if >= 1.03, else "none"
```

On today's slate `sog_tilt` runs from 0.955 to 1.082 and `sog_tilt_cal` from 0.964 to 1.067. For a forward with a 26.5% chance of 2+ shots against Chicago (index 0.909), the tilt gives 28.0% at K = 600.

The player's own shrunk blocked and missed shares are logged (`own_block_share`, `own_miss_share`, 60 pseudo-attempts toward the position prior) but not used: CLA-149 found they add nothing.

## 5. The prototype

```
play-by-play/*.json ──► stage_a_block_events.jq ──► stage_a_games.jsonl      (1 row per game)
box/*.json ───────────► box builder ──────────────► box_lite.jsonl           (used only where play-by-play is missing)
schedule + forecast ──► target builder ───────────► targets_<slate>.jsonl    (1 row per forecast player)
            all three ─► stage_b_asof.jq ─────────► stage_b_asof.jsonl       (td, def and pl rows)
                         stage_c_shadow.jq ───────► shadow_nhl02_<slate>.jsonl   (cla240.nhl02.v1)
```

| File in `S/` | Executed here? |
|---|---|
| `stage_a_block_events.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq` | Yes, pasted inline (`jq -f` is refused). Each saved file has the same md5 as the text that ran |
| `tests/assertions.jq` | Yes, inline: 36 of 36 |
| `opp_block_rate.py`, 704 lines (`stage_a`, `box_lite`, `build_targets`, `stage_b`, `stage_c`, `validate_shadow_row`, `--stage`, `--selftest`) | **No** |
| `test_opp_block_rate.py`, 474 lines, 49 test methods (golden parity plus hand-computed cases) | **No** |

The port is stdlib only, reads JSON and writes to stdout, and refuses any path ending in `.db`, `.sqlite`, `-wal` or `-shm`.

Pseudocode for stage B, the part that has to be leak-free:

```
state = {teams: {}, league: zeros, players: {}}
for date in sorted(all game dates and target dates):
    for team in state.teams:            write td row (team, date, features(team, league))
    for game on date (play-by-play):    write two def rows: as-of features of each defence + this game's realised counts
    for target on date:                 write pl row: target + own player sums + features of target.opp
    # only now does this date's information enter the state
    for game on date (play-by-play):    add shooters' counts to the other team's defence sums, to the league, to each skater
    for game on date (box only):        add shots faced and blocks made to the box-tier counters (nb, sfb, bkb)
```

A box row for a game that also has play-by-play is ignored, so a game is never counted twice.

Runtime: stage A under a minute for 600 games, stage B about ten seconds, stage C about one.

## 6. Shadow-output schema `cla240.nhl02.v1`

One JSON object per forecast player per scheduled game. Proposed home once scheduled: `data/shadow_feeds/nhl_opp_block/<slate_date>.jsonl` (a new directory of plain JSONL; not the SQLite shadow ledger).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla240.nhl02.v1` |
| `sport`, `catalog_id` | string | `NHL`, `NHL-02` |
| `slate_date` | date | Game date; only earlier dates feed the state |
| `game_id`, `start_utc` | string | NHL game id and start time |
| `player_id`, `player`, `team`, `opp`, `home_away` | string | League ids and codes (`LAK`, `NJD`, `SJS`, `TBL`, `UTA`) |
| `pos`, `pos_known` | string, bool | `F` or `D` from the latest roster sheet; `F` with `pos_known: false` if never seen |
| `status` | string | `OK`, `OK_STALE`, `THIN_OPP_SAMPLE`, `NO_OPP_HISTORY` |
| `action` | string | Always `log_only` |
| `forecast_generated`, `forecast_features_asof` | string | Provenance of the production pmf used |
| `opp_def.games_pbp`, `.games_box_only`, `.last_game` | int, int, date | Sample and staleness of the opposing defence |
| `opp_def.att_faced`, `.blocks`, `.teammate_blocks_excluded` | int | Raw sums, so the index can be rebuilt |
| `opp_def.league_block_share` | float | As-of league rate |
| `opp_def.opp_block_idx`, `.opp_block_idx_cal` | float | §4.2, K = 600 and K = 1,200 |
| `opp_def.opp_block_idx_ev`, `.opp_block_idx_pos`, `.opp_block_idx_l10` | float | Variants |
| `opp_def.opp_sog_allowed_idx`, `.opp_att_allowed_idx` | float | Controls |
| `opp_def.block_label`, `.leaky_low_block` | string, bool | §4.2; null and false when the sample is thin |
| `player_profile.games`, `.games_box_only`, `.last_game` | int, int, date | The player's sample |
| `player_profile.att_pg`, `.sog_pg`, `.own_block_share`, `.own_miss_share`, `.blocks_made_pg` | float | Audit context only |
| `sog_tilt`, `sog_tilt_cal`, `sog_tilt_pos` | float | §4.3; null unless status is `OK` or `OK_STALE` |
| `sog.mean_prod`, `.mean_tilt`, `.mean_tilt_cal` | float | Production and tilted shots means |
| `sog.rungs[]` | array | For k = 1..6: `p_prod`, `p_tilt`, `p_tilt_cal` = P(shots ≥ k) |
| `flags[]` | array | `LOW_BLOCK_OPP`, `HIGH_BLOCK_OPP`, `S1_LEAKY_LOW_BLOCK`, `STALE_OPP_WINDOW`, `THIN_OPP_SAMPLE`, `NO_OPP_HISTORY`, `NO_PLAYER_HISTORY`, `POS_DEFAULTED`, `TEAM_CHANGED`, `STALE_PLAYER_WINDOW`, `FORECAST_MISSING` |
| `consumers.parlay_builder` | object | `use`, `applies_to`, `s1_watch`, `prot_yes_effect`, `if_promoted` |
| `consumers.dabble16` | object | `use`, `sog_lean`, `sog_2plus_shift` |
| `consumers.prebet_audit` | object | `block_label`, `leaky_low_block`, `opp_block_idx`, `opp_sog_allowed_idx`, `sog_tilt_cal` |

Example (first row of today's file, abridged):

```json
{"schema": "cla240.nhl02.v1", "sport": "NHL", "catalog_id": "NHL-02", "slate_date": "2026-12-27",
 "game_id": "2026020612", "player_id": "8478569", "player": "Noel Acciari", "team": "PHI", "opp": "CHI",
 "home_away": "away", "pos": "F", "pos_known": true, "status": "OK", "action": "log_only",
 "opp_def": {"games_pbp": 36, "games_box_only": 0, "last_game": "2026-12-20", "att_faced": 2128, "blocks": 455,
             "teammate_blocks_excluded": 41, "league_block_share": 0.2422, "opp_block_idx": 0.9087,
             "opp_block_idx_cal": 0.9251, "opp_sog_allowed_idx": 1.0732, "block_label": "low_block",
             "leaky_low_block": true},
 "sog_tilt": 1.0395, "sog": {"mean_prod": 1.0013, "mean_tilt": 1.0434,
             "rungs": [{"k": 1, "p_prod": 0.6213, "p_tilt": 0.6359}, {"k": 2, "p_prod": 0.2646, "p_tilt": 0.2796}]},
 "flags": ["LOW_BLOCK_OPP", "S1_LEAKY_LOW_BLOCK"],
 "consumers": {"parlay_builder": {"use": "log_only", "applies_to": "KXNHLPTS NO at ask 0.90+", "s1_watch": true,
                                  "prot_yes_effect": "none", "if_promoted": "switch_to_player_in_other_game"},
               "dabble16": {"use": "log_only", "sog_lean": "more"},
               "prebet_audit": {"block_label": "low_block", "leaky_low_block": true, "opp_block_idx": 0.9087}}}
```

### 6.1 How each consumer reads it

| Consumer | Join | Contract while `action == "log_only"` |
|---|---|---|
| Parlay builder (`research/live_snipe/select_combo.py`, `fast_parlay_placer.py`) | Kalshi ticker → date, team code (map `LA`, `NJ`, `SJ`, `TB`), player name with letters only, lower case → `(slate_date, team, player)`. This join matched 299 of 299 tracker legs on December 26 | Copy `consumers.parlay_builder` to the ticket log. Read nothing for selection, rung or price. Protected Picks and `*PROT` untouched |
| Dabble 16-leg builder (`research/dabble16_daily/`) | `(slate_date, team, player)`; team is missing on a few Dabble rows, then name alone | Log `sog_lean` and `sog_2plus_shift` beside each NHL shots candidate. Ranking and the 16-leg count do not change |
| Pre-bet audit (`research/live_snipe/preplacement_gate.py`, `preplacement_check.py`) | Same key as the builder | Copy `consumers.prebet_audit` onto the leg's audit row. Never refuse or warn on it |
| Post-mortem (`research/loss_autopsy/`) | Ticket-leg → audit row | Weekly counts of legs and misses by `block_label` and `leaky_low_block`; these feed the ledgers in §9 |

A consumer that sees a `schema` it does not know, a `status` outside the four values or an `action` other than `log_only` should ignore the row.

Today's slate at a glance (opponent faced → index, shots-allowed index, label):

| Opponent | Index | Shots allowed | Label | S1 |
|---|---:|---:|---|---|
| CHI | 0.909 | 1.073 | low | yes |
| STL | 0.922 | 1.085 | low | yes |
| NYI | 0.953 | 1.051 | low | yes |
| CBJ | 0.965 | 1.027 | low | yes |
| NJD | 0.958 | 0.954 | low | no |
| EDM | 0.968 | 0.976 | low | no |
| NYR, BOS | 1.010, 1.013 | 1.010, 1.031 | mid | no |
| PHI, MTL, ANA, OTT, COL, DAL | 1.030 to 1.050 | 0.905 to 0.999 | high | no |

Row counts: 323 rows, 206 `OK`, 117 `OK_STALE`; 95 rows carry the S1 flag; lean `more` 46, `less` 7, `none` 270.

## 7. Unit-test examples

Fixtures are in `S/tests/`. The jq stages produced the `out_stage_*.jsonl` files there, and `assertions.jq` checks 36 statements against values worked out by hand. The Python tests compare against the same files and the same hand values.

**Stage A, one synthetic game of 12 plays** (`fixture_pbp.json`), one play per branch:

| Play | Expected |
|---|---|
| Shootout shot | Dropped |
| Shot by a player not on the roster | `unk` = 1, no side credited |
| Goal with the shooter's team up a skater (`1541`, away shooter) | `pp_s` for the away side; the score moves after the event is classified |
| Block with `reason: "teammate-blocked"` | `ev_tb`, never `ev_b`; no block credited to anyone |
| Block with no `blockingPlayerId` | `ev_b` for the shooter's side; no `bm` credit |
| Shot with the shooter's own net empty (`0651`) | `ot_s` |
| Short-handed defenceman blocked (`1451`, away shooter) | `sh_b`, `D_b`; blocker credited |
| Dressed skater with no event | Present in `P` with zeros; idle goalies absent |

Totals: nine attempts on both the team and the player side.

**Stages B and C, twelve identical games AAA (home) v BBB.** Per game AAA's defence faces 60 attempts and blocks 20; BBB's faces 60 and blocks 12. League share 32 / 120 = 0.2667.

| Case | Hand value | Stage output |
|---|---|---|
| AAA after 10 games, K = 600 | ((200 + 160) / 1200) / 0.2667 = 1.125 | 1.125 |
| AAA, K = 1,200 | ((200 + 320) / 1800) / 0.2667 = 1.0833 | 1.0833 |
| BBB after 10 games | ((120 + 160) / 1200) / 0.2667 = 0.875 | 0.875 |
| BBB shots-allowed index | ((300 + 270) / 20) / 27 = 1.0556 | 1.0556 |
| Forward tilt v AAA | (1 − 0.2205 × 1.125 − 0.269) / 0.5105 = 0.9460 | 0.946 |
| Defenceman tilt v AAA | (1 − 0.365 × 1.125 − 0.2261) / 0.4089 = 0.8884 | 0.8884 |
| Tilted P(1+) for pmf [0.2, 0.3, 0.3, 0.2], F = 0.9460 | 1 − 0.2 / 0.9216 = 0.7830 | 0.783 |
| Target dated the day of game 12 | Sees 11 games, 660 attempts | 11, 660 |
| Target dated game 10's day | 9 games → `THIN_OPP_SAMPLE`, no label, no tilt | as expected |
| Target after a box-only game 13, with a duplicate box row for game 12 | `games_box_only` = 1, block sums unchanged at 720 / 144, shots-allowed index (360 + 33 + 270) / 23 / 27 = 1.0676, status `OK_STALE` | as expected |
| Forward facing BBB | `low_block`, `leaky_low_block` true, flags `LOW_BLOCK_OPP`, `S1_LEAKY_LOW_BLOCK` | as expected |
| Unknown player v unknown opponent | `NO_OPP_HISTORY`, `NO_PLAYER_HISTORY`, `POS_DEFAULTED`, `FORECAST_MISSING`; `pos` F | as expected |
| Player listed on a new team | `TEAM_CHANGED` | as expected |

The first assertion run reported one failure. The stage was right: my assertion expected ten attempts where the fixture has nine. After correcting the assertion, 36 of 36 pass (`tests/assertions_result.json`).

## 8. Validation and backtests

Conventions: q is the probability a leg wins and y whether it won; gap = hit rate minus mean q, in points. Replay results are clustered by date, forward-day and real-leg results by game. Nothing below was fitted on the rows it is scored on: the index and the tilt have fixed constants, and the two rules that learn (the K choice, the shift rule) are scored only on later dates.

### 8.1 Parity and reconciliation

| Check | Result |
|---|---|
| Stage A team maps against `CLA-150_scripts/tg150.jsonl` | Identical on 600 of 600 games |
| Stage B defence sums against `gf150.jsonl` | Identical on 1,200 of 1,200 defence-games; index difference 0 on the 1,168 with history |
| Index on the 2,136 Kalshi legs against `kl150.jsonl` | Maximum absolute difference 0 |
| Box blocks against play-by-play opponent blocks, 964 team-games | Identical on 932, within one on 960; 13,031 against 13,064 in total |
| Box team shots against play-by-play | Identical on 915 of 964; never off by more than 2 |

The box credits a block to the blocker and agrees with the opponent-block count, so it confirms the teammate-block rule. It has no missed shots, so it cannot update the attempt denominator. That is why the box tier moves only the shots-allowed index.

### 8.2 Is the index calibrated? Choosing the shrinkage

880 defence-games in which the defence had 10 earlier games (49,707 attempts). Each predicted share uses only earlier dates. K was chosen on the first half and checked on the second.

| K (pseudo-attempts) | Log loss per attempt, Oct 19–Nov 30 (550 defence-games) | Log loss, Dec 1–22 (330) | Calibration slope, all | r with realised share |
|---:|---:|---:|---:|---:|
| 0 (raw rate) | 0.551774 | 0.547484 | 0.48 | 0.162 |
| 300 | 0.551533 | 0.547409 | 0.61 | 0.161 |
| 600 (CLA-150) | 0.551460 | 0.547375 | 0.72 | 0.159 |
| 900 | 0.551438 | 0.547362 | 0.83 | 0.157 |
| **1,200** | **0.551436** | **0.547360** | **0.93** | 0.156 |
| 2,400 | 0.551472 | 0.547385 | 1.28 | 0.150 |
| league rate only | 0.551687 | 0.547646 | — | — |

- K = 1,200 is best in both halves, with a slope of 0.89 in the first and 0.97 in the second. K = 600 over-states team differences by about a quarter.
- The whole trait is worth 0.0003 nats per attempt over the league rate. It is real and small, as CLA-150 said.
- Decision: the feed keeps `opp_block_idx` (K = 600) because the frozen label cuts refer to it, and adds `opp_block_idx_cal` (K = 1,200) as the value any future probability shift should use.

### 8.3 Model-side shots legs: production pmf against the tilt

Replay: 9,592 player-games on 36 dates, November 9–December 21, rungs 1+ to 6+ (57,552 legs). Forward day: 394 dressed skaters in the 11 games of December 26, forecast written the evening before, outcomes from the box (2,364 legs). Tilt strength is fixed at 1. "Δ Brier" is tilted (K = 1,200) minus production; negative is better.

| Band (leg side, production probability) | Set | n | Hit | Mean q | Brier production | Brier tilt K=600 | Brier tilt K=1,200 | Δ Brier ± SE (z) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| YES floor 90%+ | replay | 783 | 92.7% | 92.8% | 0.06696 | 0.06694 | 0.06694 | −0.00002 ± 0.00008 (−0.3) |
| | forward | 41 | 90.2% | 92.3% | 0.08705 | 0.08777 | 0.08763 | +0.00057 ± 0.00044 (+1.3) |
| NO ceiling 90–97% | replay | 9,857 | 93.4% | 94.0% | 0.06102 | 0.06098 | 0.06098 | −0.00003 ± 0.00002 (−1.6) |
| | forward | 406 | 93.1% | 94.0% | 0.06326 | 0.06338 | 0.06335 | +0.00010 ± 0.00010 (+1.0) |
| NO ceiling 97%+ | replay | 17,308 | 98.9% | 99.1% | 0.01088 | 0.01088 | 0.01088 | −0.000002 ± 0.000003 (−0.5) |
| | forward | 706 | 99.6% | 99.1% | 0.00421 | 0.00422 | 0.00422 | +0.000007 ± 0.000011 (+0.6) |
| YES 60–90% | replay | 8,862 | 74.1% | 73.7% | 0.18415 | 0.18404 | 0.18403 | −0.00012 ± 0.00013 (−1.0) |
| | forward | 355 | 70.4% | 73.4% | 0.19937 | 0.20080 | 0.20051 | +0.00113 ± 0.00058 (+2.0) |
| NO 60–90% | replay | 14,988 | 76.4% | 77.5% | 0.17260 | 0.17237 | 0.17238 | −0.00022 ± 0.00009 (−2.5) |
| | forward | 611 | 73.2% | 77.7% | 0.18918 | 0.18963 | 0.18952 | +0.00034 ± 0.00048 (+0.7) |
| YES tail 3–25% | replay | 19,032 | 12.0% | 11.1% | 0.10100 | 0.10092 | 0.10092 | −0.00008 ± 0.00005 (−1.7) |
| | forward | 784 | 13.8% | 11.1% | 0.11279 | 0.11332 | 0.11321 | +0.00042 ± 0.00021 (+2.0) |

Gap against production by opponent block label (points):

| Band | Set | Low block | High block | High minus low |
|---|---|---:|---:|---:|
| YES floor 90%+ | replay | +0.7 ± 1.8 (278) | +1.0 ± 1.6 (213) | +0.3 ± 2.4 |
| NO ceiling 90–97% | replay | −1.2 ± 0.4 (3,223) | −0.1 ± 0.4 (3,147) | +1.1 ± 0.6 |
| YES 60–90% | replay | +1.7 ± 0.9 (2,948) | −1.8 ± 1.3 (2,753) | −3.5 ± 1.6 |
| | forward | −8.2 ± 3.7 (134) | +2.8 ± 4.8 (102) | +11.1 ± 6.1 |
| NO 60–90% | replay | −3.2 ± 0.7 (4,964) | +1.0 ± 0.7 (4,696) | +4.2 ± 1.0 |
| | forward | −3.3 ± 2.9 (219) | −7.0 ± 4.3 (198) | −3.7 ± 5.2 |
| YES tail 3–25% | replay | +2.0 ± 0.5 (6,238) | −0.1 ± 0.5 (6,031) | −2.1 ± 0.7 |
| | forward | +0.5 ± 2.5 (288) | +5.9 ± 2.3 (245) | +5.4 ± 3.4 |

Reading:

- **90%+ legs: nothing.** Floors and both ceiling bands move by less than 0.00004 Brier in replay, and the floor gap by label is +0.3 ± 2.4. This repeats CLA-150 with an independently rebuilt feature.
- **Mid and tail bands lean the expected way in replay** (NO 60–90%: z = −2.5), and the better-calibrated tilt keeps the gain with a smaller standard error. The gain is about one part in a thousand of the Brier score.
- **The forward day went the other way in every band.** Players facing high-block defences out-shot the forecast on December 26. One date with 11 games cannot overturn 36, but it is the only out-of-window evidence there is, and it gives no reason to act on S2.
- The K = 600 and K = 1,200 tilts are indistinguishable on Brier in every band. The reason to prefer 1,200 is calibration of the index, not a leg result.

### 8.4 Tracked Kalshi points NO legs at an ask of 90c or more

Universe: 722 graded `KXNHLPTS` NO legs with the last quote before puck drop: 622 on 14 dates (December 3–21, the sample CLA-150 read) and 100 on the December 26 forward day, graded here from box points. Seven December 26 legs across all prices were left ungraded because the player did not dress.

| Set | S1 flag | n | Games | Hit | Mean ask | Mean mid | Brier at ask | Brier at mid | Gap v ask ± SE |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 3–21 | flagged | 167 | 39 | 83.2% | 92.6c | 90.0c | 0.1504 | 0.1461 | −9.3 ± 3.3 |
| Dec 3–21 | not flagged | 455 | 92 | 93.2% | 92.7c | 91.0c | 0.0644 | 0.0606 | +0.5 ± 1.2 |
| **Dec 26 (forward)** | **flagged** | **19** | 5 | **100%** | 92.5c | 91.4c | 0.0062 | 0.0080 | +7.5 |
| Dec 26 (forward) | not flagged | 81 | 11 | 96.3% | 93.2c | 92.0c | 0.0352 | 0.0365 | +3.1 ± 1.9 |

By label alone:

| Set | Low block | Mid | High block |
|---|---:|---:|---:|
| Dec 3–21 | 86.0% at 92.6c (n 221) | 92.0% at 92.6c (249) | 94.7% at 92.7c (152) |
| Dec 26 | 96.9% at 93.2c (32) | 97.3% at 93.2c (37) | 96.8% at 92.9c (31) |

Time path of the flagged legs:

| Dates | Flagged legs | Won | Hit | Mean ask |
|---|---:|---:|---:|---:|
| Dec 3–12 | 133 | 106 | 79.7% | 92.5c |
| Dec 16–26 | 53 | 52 | 98.1% | 92.7c |

Walk-forward rule. For each date, flagged legs get a logit shift learned only from flagged legs on earlier dates (zero until 20 exist), applied to the mid:

| Legs scored | Hit | Mean mid | Mean shifted p | Brier at mid | Brier shifted | Difference ± SE (z) |
|---:|---:|---:|---:|---:|---:|---:|
| 186 (147 with a shift) | 84.9% | 90.1% | 80.3% | 0.1319 | 0.1407 | +0.0088 ± 0.0054 (+1.6) |

Reading:

- The in-sample S1 deficit is large (−9.3 ± 3.3) and belongs entirely to December 3–12.
- **On the forward day the 19 flagged legs all won.** If flagged legs truly hit 83.2%, 19 of 19 has a probability of 3%. If they hit at the ask, 23%. The flagged legs came from five games (opponents WPG 7, NYI 4, CBJ 3, VAN 3, SJS 2).
- **A rule that had acted on the flag would have lost to the mid** by 0.0088 Brier, because it kept haircutting legs after the effect had gone.
- This is the fading leaky-defence pattern CLA-120 and CLA-150 both recorded. It is not a blocking effect and it is not a rule.

### 8.5 Placed NHL legs (the audit view)

741 placed NO legs on points (496), goals (178) and assists (67) at asks of 85–99c, 16 dates from October 29 to December 26, with team and opponent parsed from the ticker (742 of 742 resolved; the one YES leg is left out).

| Cut | S1 flag | n | Games | Hit | Mean ask | Brier at ask | Gap ± SE |
|---|---|---:|---:|---:|---:|---:|---:|
| All | flagged | 237 | 41 | 91.6% | 90.3c | 0.0772 | +1.2 ± 1.9 |
| All | not flagged | 504 | 91 | 91.1% | 89.7c | 0.0812 | +1.4 ± 1.7 |
| Ask 90c+ | flagged | 131 | 23 | 93.1% | 92.8c | 0.0641 | +0.4 ± 2.0 |
| Ask 90c+ | not flagged | 247 | 63 | 93.9% | 92.3c | 0.0581 | +1.7 ± 2.1 |
| To Dec 2 | flagged | 68 | 19 | 94.1% | 89.4c | 0.0582 | +4.7 ± 2.2 |
| To Dec 2 | not flagged | 220 | 47 | 92.7% | 89.5c | 0.0687 | +3.2 ± 1.7 |
| Dec 3–21 | flagged | 158 | 18 | 89.9% | 90.6c | 0.0904 | −0.7 ± 2.6 |
| Dec 3–21 | not flagged | 252 | 34 | 89.3% | 89.5c | 0.0958 | −0.2 ± 3.0 |
| Dec 22–26 | flagged | 11 | 4 | 100% | 92.8c | 0.0054 | +7.2 |
| Dec 22–26 | not flagged | 32 | 10 | 93.8% | 91.5c | 0.0529 | +2.2 ± 3.2 |

By label: low block 89.9% at 90.0c (n 316, −0.1 ± 1.8), mid 91.6% at 89.8c (215, +1.8 ± 2.2), high block 92.9% at 89.7c (210, +3.1 ± 2.0). High minus low is +3.2 ± 2.7, the same direction as the tracked legs and not significant.

Dropping any one of the nine flagged opponents leaves the flagged gap between +0.5 and +2.6.

Reading: on the legs we actually placed, the flag separates nothing. Flagged and unflagged legs both ran about one point over their ask.

One side observation, unrelated to blocking: the 67 placed assists NO legs hit 85.1% at about a 91.8c ask (−6.7 in both the flagged and unflagged halves). The sample is small; it belongs to whoever next audits `KXNHLAST`.

### 8.6 Graded Dabble NHL legs

438 of 446 graded legs joined to an opponent (October 28–December 17, 32 dates). "Engine" is the slip engine's stored probability.

| Group | n | Hit | Engine |
|---|---:|---:|---:|
| Shots legs whose side agrees with the block lean (Less v high block, More v low block) | 45 | 60.0% | 64.0% |
| Shots legs v a mid-label defence | 42 | 52.4% | 63.6% |
| Shots legs whose side opposes the lean | 54 | 64.8% | 65.0% |
| All Less legs v low / mid / high block | 122 / 122 / 105 | 73.0% / 65.6% / 69.5% | 72.3% / 72.6% / 73.6% |
| All More legs v low / mid / high block | 33 / 34 / 22 | 63.6% / 73.5% / 59.1% | 59.5% / 61.3% / 56.5% |
| Less legs on points, goals, assists: S1 flagged / not | 47 / 190 | 80.9% / 72.6% | 76.5% / 76.4% |

Legs that agree with the lean did 4.8 points worse than legs that oppose it. The samples are small and the legs were chosen by a model, so this is not a clean test, but it gives no support for letting the lean rank a Dabble shots leg. Slips stay at 16 legs whatever this feed says.

### 8.7 What the evidence does not cover

- About 12 model-side cells on two sets, 10 tracked-leg cells, 16 placed-leg cells and 8 Dabble cells were read here. One or two results at |z| ≥ 2 are expected by chance.
- Rungs of one player-game are nested, and blocking is a team trait with 32 units, so date-clustered errors on the replay are somewhat too small.
- Tail totals and spreads were not re-tested. CLA-150's null on 324 games stands.

## 9. Promotion criteria and retirement rules

### 9.1 The feed (prototype → scheduled shadow job)

All must hold:

1. `opp_block_rate.py --selftest` and `test_opp_block_rate.py` pass in a Python session, and the Python shadow file for one real slate equals the jq file on every field.
2. A nightly play-by-play pull exists, so that `OK_STALE` rows are under 10% of a slate on 9 slates of 10. Today the share is 36%.
3. Stage A reports zero unknown shooters and season opponent blocks within 1% of box blocks (today 0.25%).
4. `validate_shadow_row` is clean on 14 consecutive slates and the row count equals the forecast player count.
5. No consumer reads a field for a decision while `action == "log_only"`.

### 9.2 S1 — leaky low-block opponent (Kalshi points NO at 90c+)

Definition frozen: `opp_block_idx < 0.981 and opp_sog_allowed_idx >= 1.020`, `KXNHLPTS` NO, last ask before puck drop ≥ 0.90. Forward ledger opened December 26: 19 flagged legs, 19 won.

Promote to a pre-bet rule only if, on forward legs:

1. At least 360 flagged legs over at least 30 dates.
2. Flagged legs under-hit the ask by 4 points or more with a game-clustered z of −2 or lower, and unflagged legs do not under-hit.
3. Dropping any single opponent leaves the sign unchanged.
4. The flag beats the plain "shots allowed ≥ 1.020" flag and CLA-120's expected-goals-against label on the same legs.
5. Placed legs agree in sign.

Retire the flag (keep the raw fields) at the first of:

- 150 flagged forward legs with a hit rate at or above the mean ask minus 1 point. If the true deficit were 6 points, this would happen less than one time in ten (game-clustered standard error about 3.5 points at that count).
- 360 flagged forward legs without meeting the promotion test.

If it is ever promoted, the action is to **switch to a player in a different game**. It must not move the same player to a tighter rung, drop a leg from the ticket count, or touch Protected Picks or `*PROT`.

### 9.3 S2 — block tilt on the shots pmf

Definition frozen: `opp_block_idx_cal` (K = 1,200), position priors of §4.3, strength 1, no refit. Forward ledger, day one: 611 legs in the 10–40% YES band, Brier 0.18918 production against 0.18952 tilted.

Promote into the Dabble probability engine only if:

1. At least 5,000 forward production shots legs in the 10–40% YES band over at least 30 dates, and at least 300 graded Dabble shots legs.
2. Tilted Brier below production with a date-clustered z of −2 or lower on the first set, and not worse on the second.
3. The high-minus-low label gap has the replay sign in at least three of four consecutive two-week blocks.
4. The gain remains with the shots-allowed tercile held fixed.

Retire the `sog` tilt fields after 30 forward dates if the pooled 10–40% band Brier difference is zero or positive.

If promoted, the tilt replaces the engine probability used to rank NHL shots candidates. The slip stays at exactly 16 legs.

## 10. Implementation tickets

| # | Ticket | Owner | Done when |
|---|---|---|---|
| T1 | Run the Python selftest and unittest; diff the Python shadow file for December 27 against `S/shadow_nhl02_2026-12-27.jsonl` | Whoever has a Python session | Both pass; diff empty |
| T2 | Nightly pull of `gamecenter/{id}/play-by-play` into a dated folder (the current copy is a one-off research pull ending December 22) | Data / infra | Folder current each morning |
| T3 | Schedule stages A–C after games are final and again two hours before first puck drop with the latest forecast file; write `data/shadow_feeds/nhl_opp_block/<slate>.jsonl` | Bet Placer / infra | File present daily, validator clean |
| T4 | Pre-bet audit and ticket log copy the `consumers` blocks (join of §6.1); no decision reads them | Bet Placer | Fields present on NHL leg rows |
| T5 | Post-mortem keeps the S1 and S2 forward ledgers and applies the retirement rules of §9 | Loss autopsy | Weekly table; retirement dates on the calendar |
| T6 | Dabble builder logs `sog_lean` and `sog_2plus_shift` beside NHL shots candidates | Dabble | Fields present; ranking unchanged |

## 11. What I am unsure about

- **The Python port has never run.** It was written by a helper agent against the jq programs. I checked its outline, constants and file-access guard, not every line. The helper listed six places where jq and Python semantics could part (row order, a missing period number, half rounding, null team codes, the forward-date parameter, two extra validator rules); they are in `S/README.md`. The jq stages are the reference until T1 passes.
- **One forward day.** December 26 was also the first slate after a three-day break, with forecasts built on features from December 22. Its direction may not repeat.
- **The S1 universe here is slightly wider than CLA-150's** (622 legs against its 597 at 90c+); I could not see which filter differs. The low-block row agrees in size (−6.7 ± 2.7 here, −5.7 ± 2.9 there).
- **Position defaults.** Seven forecast players on today's slate have never appeared on a 2026-27 roster sheet and get forward priors.
- **Scorer effects by arena** (CLA-150 measured under one point) are not removed.
- **Production line references** are to the files as read at 7:10 AM PT on December 27: `models/v2/nhl/v3_features.py` (121 lines, shots-allowed term at line 53, no block term), `research/live_snipe/preplacement_gate.py` (4,060 lines), `research/live_snipe/tail_total_boosters.py` (1,281 lines). `git diff --stat` showed no uncommitted change in any of the three. Other agents edit these files during the day.

## Appendix. Files in `S/`

| File | Content |
|---|---|
| `README.md` | File table, run commands, builders, definitions, golden values, traps |
| `stage_a_block_events.jq`, `stage_b_asof.jq`, `stage_c_shadow.jq` | The three stage programs as executed (one line each) |
| `opp_block_rate.py`, `test_opp_block_rate.py` | Python port and tests, not executed |
| `shadow_nhl02_2026-12-27.jsonl`, `shadow_nhl02_2026-12-26.jsonl` | Today's shadow file (323 rows) and the forward-day file (491 rows) |
| `stage_a_games.jsonl`, `box_lite.jsonl`, `targets_*.jsonl`, `stage_b_asof.jsonl` | Stage outputs |
| `legs240.jsonl`, `kl240.jsonl`, `placed240.jsonl`, `ft_dec26.jsonl` | Leg panels behind §8.3–8.5 |
| `res_*.json`, `res_model_side.jsonl` | Saved outputs of every analysis pass quoted above |
| `tests/` | Fixtures, jq goldens, `assertions.jq`, `assertions_result.json` |
